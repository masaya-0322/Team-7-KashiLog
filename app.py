from flask import Flask, render_template, request, redirect, url_for, session, flash

app = Flask(__name__)
app.secret_key = "kashilog-secret-key"

ADMIN_PASSWORD = "admin123"

# 仮データ（教室・機材）
ITEMS = [
    {"id": 1, "name": "第1スタジオ", "category": "教室", "asset_code": "RM-01", "status": "利用可能", "note": "防音・収録対応"},
    {"id": 2, "name": "Sony FX3", "category": "カメラ", "asset_code": "CAM-01", "status": "利用可能", "note": "バッテリー2個付き"},
    {"id": 3, "name": "MacBook Pro 16", "category": "PC", "asset_code": "PC-01", "status": "貸し出し中", "note": "動画編集ソフト入"},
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

    # 日時指定のバリデーション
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
        # キーワード検索（名称・管理番号・備考）
        if kw_lower:
            target_text = f"{item['name']} {item['asset_code']} {item['note']}".lower()
            if kw_lower not in target_text:
                continue

        # カテゴリ絞り込み
        if category and item["category"] != category:
            continue

        # 現在のステータス絞り込み
        if status and item["status"] != status:
            continue

        # 利用予定日時による空き絞り込み（メンテ中および確定予約との重複を除外）
        if use_datetime_filter:
            if item["status"] == "メンテナンス中":
                continue
            if has_conflict(item["id"], search_date, search_start, search_end):
                continue

        filtered.append(item)

    return filtered, filters


# ▼ 学生用画面（空き状況確認・絞り込み検索・予約申請・一覧閲覧）
@app.route("/")
def index():
    filtered_items, filters = filter_items(request.args)
    sorted_requests = sorted(RESERVATION_REQUESTS, key=lambda r: (r["date"], r["start_time"]))
    sorted_reservations = sorted(RESERVATIONS, key=lambda r: (r["date"], r["start_time"]))
    return render_template(
        "index.html",
        items=filtered_items,
        all_items=ITEMS,
        filters=filters,
        requests=sorted_requests,
        reservations=sorted_reservations,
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
    sorted_requests = sorted(RESERVATION_REQUESTS, key=lambda r: (r["date"], r["start_time"]))
    sorted_reservations = sorted(RESERVATIONS, key=lambda r: (r["date"], r["start_time"]))
    return render_template(
        "admin.html",
        items=filtered_items,
        all_items=ITEMS,
        filters=filters,
        requests=sorted_requests,
        reservations=sorted_reservations,
    )


# ▼ ステータス切り替え処理（教師画面専用・ログイン必須）
@app.route("/status/<int:item_id>", methods=["POST"])
def change_status(item_id):
    if not session.get("is_admin"):
        return redirect(url_for("login"))

    new_status = request.form.get("status")
    for item in ITEMS:
        if item["id"] == item_id and new_status in ["利用可能", "貸し出し中", "メンテナンス中"]:
            item["status"] = new_status
            break

    return redirect(url_for("admin"))


# ▼ 学生用：予約申請の登録処理（承認待ちリストへ追加）
@app.route("/request_reserve", methods=["POST"])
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


# ▼ 教師用：予約申請の承認（確定予約へ移動・ログイン必須）
@app.route("/request/approve/<int:req_id>", methods=["POST"])
def approve_request(req_id):
    if not session.get("is_admin"):
        return redirect(url_for("login"))

    global RESERVATION_REQUESTS
    target_req = next((r for r in RESERVATION_REQUESTS if r["id"] == req_id), None)
    if target_req is None:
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


# ▼ 教師用：予約申請の却下（削除・ログイン必須）
@app.route("/request/reject/<int:req_id>", methods=["POST"])
def reject_request(req_id):
    if not session.get("is_admin"):
        return redirect(url_for("login"))

    global RESERVATION_REQUESTS
    RESERVATION_REQUESTS = [r for r in RESERVATION_REQUESTS if r["id"] != req_id]
    flash("予約申請を却下しました。", "success")
    return redirect(url_for("admin"))


# ▼ 教師用：直接の予約登録処理（ログイン必須）
@app.route("/reserve", methods=["POST"])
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


# ▼ 教師用：確定済み予約の取り消し処理（ログイン必須）
@app.route("/reserve/delete/<int:res_id>", methods=["POST"])
def delete_reservation(res_id):
    if not session.get("is_admin"):
        return redirect(url_for("login"))

    global RESERVATIONS
    RESERVATIONS = [r for r in RESERVATIONS if r["id"] != res_id]
    flash("確定済みの予約を取り消しました。", "success")
    return redirect(url_for("admin"))


# ▼ 教室・機材の新規登録処理（ログイン必須）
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
        ITEMS.append({
            "id": next_id,
            "name": name,
            "category": category,
            "asset_code": asset_code,
            "status": "利用可能",
            "note": note,
        })
    return redirect(url_for("admin"))


# ▼ 教室・機材の編集画面表示・更新処理（ログイン必須）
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


# ▼ 教室・機材の削除処理（ログイン必須）
@app.route("/delete/<int:item_id>", methods=["POST"])
def delete_item(item_id):
    if not session.get("is_admin"):
        return redirect(url_for("login"))

    global ITEMS
    ITEMS = [item for item in ITEMS if item["id"] != item_id]
    return redirect(url_for("admin"))


if __name__ == "__main__":
    app.run(debug=True)
