from datetime import datetime

from flask import Flask, flash, render_template, request, redirect, url_for, session

app = Flask(__name__)
app.secret_key = "kashilog-secret-key"  # セッション管理用の秘密鍵

# 教師用画面のログインパスワード（好きな文字列に変更OK）
ADMIN_PASSWORD = "admin123"

# 仮データ（後でSQLiteデータベースに置き換える）
ITEMS = [
    {"id": 1, "name": "第1スタジオ", "category": "教室", "asset_code": "RM-01", "status": "利用可能", "note": "防音・収録対応"},
    {"id": 2, "name": "Sony FX3", "category": "カメラ", "asset_code": "CAM-01", "status": "利用可能", "note": "バッテリー2個付き"},
    {"id": 3, "name": "MacBook Pro 16", "category": "PC", "asset_code": "PC-01", "status": "貸し出し中", "note": "動画編集ソフト入"},
    {"id": 4, "name": "Zoom H6 レコーダー", "category": "収録機材", "asset_code": "REC-01", "status": "メンテナンス中", "note": "マイク端子点検中"},
]
RESERVATIONS = []


def parse_reservation_period(start_value, end_value):
    if not start_value or not end_value:
        raise ValueError("利用開始日時と利用終了日時を入力してください")

    try:
        start_at = datetime.fromisoformat(start_value)
        end_at = datetime.fromisoformat(end_value)
    except ValueError:
        raise ValueError("日時の形式が正しくありません")

    if start_at.tzinfo or end_at.tzinfo:
        raise ValueError("日時は画面から選択してください")
    if start_at >= end_at:
        raise ValueError("利用終了日時は開始日時より後にしてください")
    return start_at, end_at


def is_available(item, start_at=None, end_at=None):
    if item["status"] != "利用可能":
        return False
    if start_at is None or end_at is None:
        return True

    for reservation in RESERVATIONS:
        if reservation["item_id"] != item["id"]:
            continue
        if start_at < reservation["end_at"] and end_at > reservation["start_at"]:
            return False
    return True


# ▼ 学生用画面（ログイン不要・表示と貸出/返却のみ）
@app.route("/")
def index():
    start_value = request.args.get("start_at", "")
    end_value = request.args.get("end_at", "")
    available_only = request.args.get("available_only") == "1"
    start_at = end_at = None
    error = None

    if start_value or end_value:
        try:
            start_at, end_at = parse_reservation_period(start_value, end_value)
        except ValueError as exc:
            error = str(exc)

    filtered_items = [
        dict(item, can_reserve=is_available(item, start_at, end_at))
        for item in ITEMS
        if not available_only or is_available(item, start_at, end_at)
    ]
    response = render_template(
        "index.html",
        items=filtered_items,
        start_value=start_value,
        end_value=end_value,
        available_only=available_only,
        filter_error=error,
    )
    return response, 400 if error else 200


@app.route("/reserve/<int:item_id>", methods=["POST"])
def reserve_item(item_id):
    start_value = request.form.get("start_at", "")
    end_value = request.form.get("end_at", "")
    try:
        start_at, end_at = parse_reservation_period(start_value, end_value)
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))

    item = next((item for item in ITEMS if item["id"] == item_id), None)
    if item is None:
        flash("機材が見つかりません", "error")
    elif not is_available(item, start_at, end_at):
        flash("指定した日時は予約できません", "error")
    else:
        RESERVATIONS.append({
            "item_id": item_id,
            "start_at": start_at,
            "end_at": end_at,
        })
        flash("予約を登録しました", "success")

    return redirect(url_for(
        "index",
        start_at=start_value,
        end_at=end_value,
        available_only="1",
    ))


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
    return render_template("admin.html", items=ITEMS)


# ▼ ステータス切り替え処理
@app.route("/status/<int:item_id>", methods=["POST"])
def change_status(item_id):
    new_status = request.form.get("status")
    redirect_to = request.form.get("redirect_to", "index")

    # 教師画面からの操作やメンテ切替はログイン必須にする
    if (redirect_to == "admin" or new_status == "メンテナンス中") and not session.get("is_admin"):
        return redirect(url_for("login"))

    for item in ITEMS:
        if item["id"] == item_id and new_status in ["利用可能", "貸し出し中", "メンテナンス中"]:
            item["status"] = new_status
            break

    if redirect_to == "admin":
        return redirect(url_for("admin"))
    return redirect(url_for("index"))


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