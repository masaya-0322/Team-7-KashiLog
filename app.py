from flask import Flask, render_template, request, redirect, url_for, session

app = Flask(__name__)
app.secret_key = "kashilog-secret-key"

ADMIN_PASSWORD = "admin123"

# 仮データ（後でSQLiteデータベースに置き換える）
ITEMS = [
    {"id": 1, "name": "第1スタジオ", "category": "教室", "asset_code": "RM-01", "status": "利用可能", "note": "防音・収録対応"},
    {"id": 2, "name": "Sony FX3", "category": "カメラ", "asset_code": "CAM-01", "status": "利用可能", "note": "バッテリー2個付き"},
    {"id": 3, "name": "MacBook Pro 16", "category": "PC", "asset_code": "PC-01", "status": "貸し出し中", "note": "動画編集ソフト入"},
    {"id": 4, "name": "Zoom H6 レコーダー", "category": "収録機材", "asset_code": "REC-01", "status": "メンテナンス中", "note": "マイク端子点検中"},
]


# ▼ 学生用画面（ログイン不要・表示と貸出/返却のみ）
@app.route("/")
def index():
    return render_template("index.html", items=ITEMS)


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


# ▼ PBL-05: 教室・機材の編集画面表示・更新処理（ログイン必須）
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