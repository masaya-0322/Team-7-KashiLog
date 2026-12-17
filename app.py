import threading
from datetime import datetime, timezone, timedelta
from functools import wraps
from itertools import chain
from threading import Lock

from flask import Flask, render_template, request, redirect, url_for, session, flash

app = Flask(__name__)
app.config["MONTHLY_RESERVATION_LIMIT"] = 3
reservation_lock = Lock()
app.secret_key = "kashilog-secret-key"

ADMIN_PASSWORD = "admin123"
JST = timezone(timedelta(hours=9))
status_lock = threading.Lock()

# 仮データ（教室・機材）
ITEMS = [
    {"id": 1, "name": "第1スタジオ", "category": "教室", "asset_code": "RM-01", "status": "利用可能", "note": "防音・収録対応"},
    {"id": 2, "name": "Sony FX3", "category": "カメラ", "asset_code": "CAM-01", "status": "利用可能", "note": "バッテリー2個付き"},
    {
        "id": 3,
        "name": "MacBook Pro 16",
        "category": "PC",
        "asset_code": "PC-01",
        "status": "貸し出し中",
        "note": "動画編集ソフト入",
        "borrower": "山田 太郎",
        "due_at": datetime(2026, 12, 10, 17, 0, tzinfo=JST),
    },
    {"id": 4, "name": "Zoom H6 レコーダー", "category": "収録機材", "asset_code": "REC-01", "status": "メンテナンス中", "note": "マイク端子点検中"},
]

# 仮データ（確定済みの予約一覧）
RESERVATIONS = [
    {
        "id": 1,
        "item_id": 1,
        "asset_code": "RM-01",
        "item_name": "第1スタジオ",
        "user_name": "佐藤 健太",
        "date": "2026-12-05",
        "start_time": "10:00",
        "end_time": "12:00",
    },
    {
        "id": 2,
        "item_id": 2,
        "asset_code": "CAM-01",
        "item_name": "Sony FX3",
        "user_name": "鈴木 美咲",
        "date": "2026-12-05",
        "start_time": "13:00",
        "end_time": "16:00",
    },
]

# 仮データ（学生からの予約申請・承認待ち）
RESERVATION_REQUESTS = [
    {
        "id": 1,
        "item_id": 1,
        "asset_code": "RM-01",
        "item_name": "第1スタジオ",
        "user_name": "高橋 翔太",
        "date": "2026-12-06",
        "start_time": "14:00",
        "end_time": "15:30",
    }
]

# 仮データ（PBL-07: 貸し出し・返却・メンテナンス履歴）
HISTORY = [
    {
        "id": 1,
        "item_id": 3,
        "asset_code": "PC-01",
        "item_name": "MacBook Pro 16",
        "action": "貸し出し",
        "detail": "ステータスを「貸し出し中」に変更",
        "timestamp": "2026-12-09 15:20",
    },
    {
        "id": 2,
        "item_id": 4,
        "asset_code": "REC-01",
        "item_name": "Zoom H6 レコーダー",
        "action": "メンテナンス開始",
        "detail": "ステータスを「メンテナンス中」に変更",
        "timestamp": "2026-12-09 11:10",
    },
    {
        "id": 3,
        "item_id": 2,
        "asset_code": "CAM-01",
        "item_name": "Sony FX3",
        "action": "返却",
        "detail": "ステータスを「利用可能」に変更",
        "timestamp": "2026-12-08 17:45",
    },
    {
        "id": 4,
        "item_id": 2,
        "asset_code": "CAM-01",
        "item_name": "Sony FX3",
        "action": "貸し出し",
        "detail": "ステータスを「貸し出し中」に変更",
        "timestamp": "2026-12-08 13:00",
    },
]


def add_history(item, action, detail):
    """機材ごとの操作履歴を追加する"""
    now_str = datetime.now(JST).strftime("%Y-%m-%d %H:%M")
    next_id = max([h["id"] for h in HISTORY], default=0) + 1
    HISTORY.insert(0, {
        "id": next_id,
        "item_id": item["id"],
        "asset_code": item["asset_code"],
        "item_name": item["name"],
        "action": action,
        "detail": detail,
        "timestamp": now_str,
    })


def is_overdue(item, now=None):
    """貸し出し中の機材が返却予定日時を超過しているか判定する"""
    due_at = item.get("due_at")
    if item["status"] != "貸し出し中" or due_at is None:
        return False
    return due_at < (now or datetime.now(JST))


def parse_due_at(value):
    """datetime-local形式の返却予定日時を日本時間のdatetimeに変換する"""
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M").replace(tzinfo=JST)
    except ValueError:
        return None


def filter_history(args):
    """機材・操作種別（ステータス）・日付範囲で履歴を絞り込む"""
    history_item_id = args.get("history_item_id", "").strip()
    history_action = args.get("history_action", "").strip()
    history_date_from = args.get("history_date_from", "").strip()
    history_date_to = args.get("history_date_to", "").strip()

    history_filters = {
        "item_id": history_item_id,
        "action": history_action,
        "date_from": history_date_from,
        "date_to": history_date_to,
        "date_error": None,
    }

    if history_date_from and history_date_to and history_date_from > history_date_to:
        history_filters["date_error"] = "履歴の終了日は開始日以降の日付を指定してください。"
        return HISTORY, history_filters

    filtered = []
    for h in HISTORY:
        # 対象機材で絞り込み
        if history_item_id.isdigit() and h["item_id"] != int(history_item_id):
            continue

        # 操作種別（ステータス）で絞り込み
        if history_action and h["action"] != history_action:
            continue

        # 日付（YYYY-MM-DD）で絞り込み
        h_date = h["timestamp"][:10]
        if history_date_from and h_date < history_date_from:
            continue
        if history_date_to and h_date > history_date_to:
            continue

        filtered.append(h)

    return filtered, history_filters


def is_ten_minute_step(time_str):
    """HH:MM形式の時刻が10分単位かどうかを判定する"""
    try:
        parts = time_str.split(":")
        if len(parts) != 2:
            return False
        minute = int(parts[1])
        return minute % 10 == 0
    except ValueError:
        return False


def reservation_update(view):
    """同時申請でも上限の確認から登録までを一度に処理する。"""
    @wraps(view)
    def wrapped(*args, **kwargs):
        with reservation_lock:
            return view(*args, **kwargs)
    return wrapped


def monthly_limit_error(user_name, date, approving=None):
    """利用月の申請と確定予約を合算し、承認対象だけは重複計上しない。"""
    try:
        if datetime.strptime(date, "%Y-%m-%d").date().isoformat() != date:
            return "利用日はYYYY-MM-DD形式で入力してください。"
    except ValueError:
        return "正しい利用日を入力してください。"

    month = date[:7]
    name = "".join(user_name.split())
    count = sum(
        1 for r in chain(RESERVATIONS, RESERVATION_REQUESTS)
        if r is not approving and r["date"][:7] == month
        and "".join(r["user_name"].split()) == name
    )
    limit = app.config["MONTHLY_RESERVATION_LIMIT"]
    if count >= limit:
        return f"{month} の予約は承認待ちを含めて1人{limit}点までです。"
    return None


def has_conflict(item_id, date, start_time, end_time):
    """確定済みの予約と時間帯が重複しているか判定する"""
    for r in RESERVATIONS:
        if r["item_id"] == item_id and r["date"] == date:
            if start_time < r["end_time"] and end_time > r["start_time"]:
                return r
    return None


def filter_items(args):
    """検索条件（キーワード・カテゴリ・ステータス・利用予定日時）で教室・機材を絞り込む"""
    keyword = args.get("keyword", "").strip()
    category = args.get("category", "").strip()
    status = args.get("status", "").strip()
    search_date = args.get("search_date", "").strip()
    search_start = args.get("search_start", "").strip()
    search_end = args.get("search_end", "").strip()

    filters = {
        "keyword": keyword,
        "category": category,
        "status": status,
        "search_date": search_date,
        "search_start": search_start,
        "search_end": search_end,
        "date_error": None,
    }

    use_datetime_filter = False
    if search_date or search_start or search_end:
        if not (search_date and search_start and search_end):
            filters["date_error"] = "日時で空き検索する場合は「利用日・開始時刻・終了時刻」をすべて指定してください。"
        elif search_start >= search_end:
            filters["date_error"] = "空き検索の終了時刻は開始時刻より後の時間を指定してください。"
        else:
            use_datetime_filter = True

    filtered = []
    kw_lower = keyword.lower()

    for item in ITEMS:
        if kw_lower:
            target_text = f"{item['name']} {item['asset_code']} {item['note']}".lower()
            if kw_lower not in target_text:
                continue

        if category and item["category"] != category:
            continue

        if status and item["status"] != status:
            continue

        if use_datetime_filter:
            if item["status"] == "メンテナンス中":
                continue
            if has_conflict(item["id"], search_date, search_start, search_end):
                continue

        filtered.append(item)

    return filtered, filters


# ▼ 学生用画面
@app.route("/")
def index():
    filtered_items, filters = filter_items(request.args)
    filtered_history, history_filters = filter_history(request.args)
    sorted_requests = sorted(RESERVATION_REQUESTS, key=lambda r: (r["date"], r["start_time"]))
    sorted_reservations = sorted(RESERVATIONS, key=lambda r: (r["date"], r["start_time"]))
    return render_template(
        "index.html",
        items=filtered_items,
        all_items=ITEMS,
        filters=filters,
        requests=sorted_requests,
        reservations=sorted_reservations,
        history=filtered_history,
        all_history=HISTORY,
        history_filters=history_filters,
    )


# ▼ 教師用ログイン画面・認証処理
@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        password = request.form.get("password", "")
        if password == ADMIN_PASSWORD:
            session["is_admin"] = True
            return redirect(url_for("admin"))
        else:
            error = "パスワードが違います"
    return render_template("login.html", error=error)


# ▼ ログアウト処理
@app.route("/logout")
def logout():
    session.pop("is_admin", None)
    return redirect(url_for("index"))


# ▼ 教師用画面（ログイン必須）
@app.route("/admin")
def admin():
    if not session.get("is_admin"):
        return redirect(url_for("login"))
    filtered_items, filters = filter_items(request.args)
    filtered_history, history_filters = filter_history(request.args)
    sorted_requests = sorted(RESERVATION_REQUESTS, key=lambda r: (r["date"], r["start_time"]))
    sorted_reservations = sorted(RESERVATIONS, key=lambda r: (r["date"], r["start_time"]))
    admin_items = [
        {**item, "is_overdue": is_overdue(item)}
        for item in filtered_items
    ]
    return render_template(
        "admin.html",
        items=admin_items,
        all_items=ITEMS,
        filters=filters,
        requests=sorted_requests,
        reservations=sorted_reservations,
        history=filtered_history,
        all_history=HISTORY,
        history_filters=history_filters,
    )


# ▼ ステータス切り替え処理（教師画面専用・履歴自動記録付き）
@app.route("/status/<int:item_id>", methods=["POST"])
def change_status(item_id):
    if not session.get("is_admin"):
        return redirect(url_for("login"))

    # 同時に送信された貸出でも、状態の確認から履歴の記録までを一括で行う。
    with status_lock:
        return update_item_status(item_id)


def update_item_status(item_id):
    new_status = request.form.get("status")
    for item in ITEMS:
        if item["id"] == item_id and new_status in ["利用可能", "貸し出し中", "メンテナンス中"]:
            old_status = item["status"]
            if new_status == "貸し出し中":
                if old_status != "利用可能":
                    flash("現在この機材は貸し出せません。最新の状態を確認してください。", "error")
                    return redirect(url_for("admin"))

                borrower = request.form.get("borrower", "").strip()
                due_at = parse_due_at(request.form.get("due_at", ""))
                if not borrower or due_at is None:
                    flash("貸出時は借用者名と有効な返却予定日時を入力してください。", "error")
                    return redirect(url_for("admin"))
                if due_at <= datetime.now(JST):
                    flash("返却予定日時は現在より後の日時を指定してください。", "error")
                    return redirect(url_for("admin"))

            item["status"] = new_status

            if new_status == "貸し出し中":
                item["borrower"] = borrower
                item["due_at"] = due_at
                action = "貸し出し"
            else:
                item["borrower"] = None
                item["due_at"] = None
                if new_status == "メンテナンス中":
                    action = "メンテナンス開始"
                elif old_status == "メンテナンス中" and new_status == "利用可能":
                    action = "メンテナンス完了"
                else:
                    action = "返却"

            add_history(item, action, f"ステータスを「{old_status}」から「{new_status}」に変更")
            flash(f"「{item['name']}」を{new_status}に変更しました（履歴に記録済み）。", "success")
            break

    return redirect(url_for("admin"))


# ▼ 学生用：予約申請の登録処理
@app.route("/request_reserve", methods=["POST"])
@reservation_update
def request_reservation():
    item_id_str = request.form.get("item_id", "")
    user_name = request.form.get("user_name", "").strip()
    date = request.form.get("date", "").strip()
    start_time = request.form.get("start_time", "").strip()
    end_time = request.form.get("end_time", "").strip()

    if not (item_id_str and user_name and date and start_time and end_time):
        flash("すべての項目を入力してください。", "error")
        return redirect(url_for("index"))

    if not (is_ten_minute_step(start_time) and is_ten_minute_step(end_time)):
        flash("時間は10分単位（00分、10分、20分、30分、40分、50分）で指定してください。", "error")
        return redirect(url_for("index"))

    if start_time >= end_time:
        flash("終了時刻は開始時刻より後の時間を指定してください。", "error")
        return redirect(url_for("index"))

    item_id = int(item_id_str)
    target_item = next((item for item in ITEMS if item["id"] == item_id), None)

    if target_item is None:
        flash("選択された教室・機材が見つかりません。", "error")
        return redirect(url_for("index"))

    if target_item["status"] == "メンテナンス中":
        flash(f"「{target_item['name']}」は現在メンテナンス中のため申請できません。", "error")
        return redirect(url_for("index"))

    error = monthly_limit_error(user_name, date)
    if error:
        flash(error, "error")
        return redirect(url_for("index"))

    conflict = has_conflict(item_id, date, start_time, end_time)
    if conflict:
        flash(
            f"申請できません：「{target_item['name']}」は {date} の {conflict['start_time']}〜{conflict['end_time']} にすでに確定済みの予約があります。",
            "error",
        )
        return redirect(url_for("index"))

    next_id = max([r["id"] for r in RESERVATION_REQUESTS], default=0) + 1
    RESERVATION_REQUESTS.append({
        "id": next_id,
        "item_id": target_item["id"],
        "asset_code": target_item["asset_code"],
        "item_name": target_item["name"],
        "user_name": user_name,
        "date": date,
        "start_time": start_time,
        "end_time": end_time,
    })
    flash(f"「{target_item['name']}」（{date} {start_time}〜{end_time}）の予約申請を送信しました。教師の承認後に確定します。", "success")
    return redirect(url_for("index"))


# ▼ 教師用：予約申請の承認
@app.route("/request/approve/<int:req_id>", methods=["POST"])
@reservation_update
def approve_request(req_id):
    if not session.get("is_admin"):
        return redirect(url_for("login"))

    global RESERVATION_REQUESTS
    target_req = next((r for r in RESERVATION_REQUESTS if r["id"] == req_id), None)
    if target_req is None:
        return redirect(url_for("admin"))

    error = monthly_limit_error(target_req["user_name"], target_req["date"], approving=target_req)
    if error:
        flash(error, "error")
        return redirect(url_for("admin"))

    conflict = has_conflict(
        target_req["item_id"],
        target_req["date"],
        target_req["start_time"],
        target_req["end_time"],
    )
    if conflict:
        flash(
            f"承認できません：{target_req['date']} の {conflict['start_time']}〜{conflict['end_time']} にすでに確定済みの予約が入っています。",
            "error",
        )
        return redirect(url_for("admin"))

    next_id = max([r["id"] for r in RESERVATIONS], default=0) + 1
    RESERVATIONS.append({
        "id": next_id,
        "item_id": target_req["item_id"],
        "asset_code": target_req["asset_code"],
        "item_name": target_req["item_name"],
        "user_name": target_req["user_name"],
        "date": target_req["date"],
        "start_time": target_req["start_time"],
        "end_time": target_req["end_time"],
    })
    RESERVATION_REQUESTS = [r for r in RESERVATION_REQUESTS if r["id"] != req_id]
    flash(f"{target_req['user_name']}さんの予約申請を承認し、予約を確定しました。", "success")
    return redirect(url_for("admin"))


# ▼ 教師用：予約申請の却下
@app.route("/request/reject/<int:req_id>", methods=["POST"])
@reservation_update
def reject_request(req_id):
    if not session.get("is_admin"):
        return redirect(url_for("login"))

    global RESERVATION_REQUESTS
    RESERVATION_REQUESTS = [r for r in RESERVATION_REQUESTS if r["id"] != req_id]
    flash("予約申請を却下しました。", "success")
    return redirect(url_for("admin"))


# ▼ 教師用：直接の予約登録処理
@app.route("/reserve", methods=["POST"])
@reservation_update
def add_reservation():
    if not session.get("is_admin"):
        return redirect(url_for("login"))

    item_id_str = request.form.get("item_id", "")
    user_name = request.form.get("user_name", "").strip()
    date = request.form.get("date", "").strip()
    start_time = request.form.get("start_time", "").strip()
    end_time = request.form.get("end_time", "").strip()

    if not (item_id_str and user_name and date and start_time and end_time):
        flash("すべての項目を入力してください。", "error")
        return redirect(url_for("admin"))

    if not (is_ten_minute_step(start_time) and is_ten_minute_step(end_time)):
        flash("予約時間は10分単位（00分、10分、20分、30分、40分、50分）で指定してください。", "error")
        return redirect(url_for("admin"))

    if start_time >= end_time:
        flash("終了時刻は開始時刻より後の時間を指定してください。", "error")
        return redirect(url_for("admin"))

    item_id = int(item_id_str)
    target_item = next((item for item in ITEMS if item["id"] == item_id), None)

    if target_item is None:
        flash("選択された教室・機材が見つかりません。", "error")
        return redirect(url_for("admin"))

    error = monthly_limit_error(user_name, date)
    if error:
        flash(error, "error")
        return redirect(url_for("admin"))

    conflict = has_conflict(item_id, date, start_time, end_time)
    if conflict:
        flash(
            f"予約できません：「{target_item['name']}」は {date} の {conflict['start_time']}〜{conflict['end_time']} にすでに予約が入っています。",
            "error",
        )
        return redirect(url_for("admin"))

    next_id = max([r["id"] for r in RESERVATIONS], default=0) + 1
    RESERVATIONS.append({
        "id": next_id,
        "item_id": target_item["id"],
        "asset_code": target_item["asset_code"],
        "item_name": target_item["name"],
        "user_name": user_name,
        "date": date,
        "start_time": start_time,
        "end_time": end_time,
    })
    flash(f"「{target_item['name']}」（{date} {start_time}〜{end_time}）の予約を確定登録しました。", "success")
    return redirect(url_for("admin"))


# ▼ 教師用：確定済み予約の取り消し処理
@app.route("/reserve/delete/<int:res_id>", methods=["POST"])
@reservation_update
def delete_reservation(res_id):
    if not session.get("is_admin"):
        return redirect(url_for("login"))

    global RESERVATIONS
    RESERVATIONS = [r for r in RESERVATIONS if r["id"] != res_id]
    flash("確定済みの予約を取り消しました。", "success")
    return redirect(url_for("admin"))


# ▼ 教室・機材の新規登録処理
@app.route("/add", methods=["POST"])
def add_item():
    if not session.get("is_admin"):
        return redirect(url_for("login"))

    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()
    asset_code = request.form.get("asset_code", "").strip()
    note = request.form.get("note", "").strip()

    if name and category and asset_code:
        next_id = max([item["id"] for item in ITEMS], default=0) + 1
        new_item = {
            "id": next_id,
            "name": name,
            "category": category,
            "asset_code": asset_code,
            "status": "利用可能",
            "note": note,
            "borrower": None,
            "due_at": None,
        }
        ITEMS.append(new_item)
        add_history(new_item, "新規登録", "台帳に新規登録")
    return redirect(url_for("admin"))


# ▼ 教室・機材の編集画面表示・更新処理
@app.route("/edit/<int:item_id>", methods=["GET", "POST"])
def edit_item(item_id):
    if not session.get("is_admin"):
        return redirect(url_for("login"))

    target = next((item for item in ITEMS if item["id"] == item_id), None)
    if target is None:
        return redirect(url_for("admin"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()
        asset_code = request.form.get("asset_code", "").strip()
        note = request.form.get("note", "").strip()

        if name and category and asset_code:
            target["name"] = name
            target["category"] = category
            target["asset_code"] = asset_code
            target["note"] = note
        return redirect(url_for("admin"))

    return render_template("edit.html", item=target)


# ▼ 教室・機材の削除処理
@app.route("/delete/<int:item_id>", methods=["POST"])
def delete_item(item_id):
    if not session.get("is_admin"):
        return redirect(url_for("login"))

    global ITEMS
    ITEMS = [item for item in ITEMS if item["id"] != item_id]
    return redirect(url_for("admin"))


if __name__ == "__main__":
    app.run(debug=True)