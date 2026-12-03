from flask import Flask, render_template, request, redirect, url_for
from datetime import datetime

app = Flask(__name__)

# 仮データ（後でSQLiteデータベースに置き換える）
ITEMS = [
    {"id": 1, "name": "第1スタジオ", "category": "教室", "asset_code": "RM-01", "status": "利用可能", "note": "防音・収録対応"},
    {"id": 2, "name": "Sony FX3", "category": "カメラ", "asset_code": "CAM-01", "status": "利用可能", "note": "バッテリー2個付き"},
    {"id": 3, "name": "MacBook Pro 16", "category": "PC", "asset_code": "PC-01", "status": "貸し出し中", "note": "動画編集ソフト入"},
    {"id": 4, "name": "Zoom H6 レコーダー", "category": "収録機材", "asset_code": "REC-01", "status": "メンテナンス中", "note": "マイク端子点検中"},
]

# PBL-02：予約データ
RESERVATIONS = []

@app.route("/")
def index():
    return render_template("index.html", items=ITEMS)


# ▼ PBL-03・04: ステータス切り替え処理（貸出・返却・メンテ・復旧）
@app.route("/status/<int:item_id>", methods=["POST"])
def change_status(item_id):
    new_status = request.form.get("status")
    for item in ITEMS:
        if item["id"] == item_id and new_status in ["利用可能", "貸し出し中", "メンテナンス中"]:
            item["status"] = new_status
            break
    return redirect(url_for("index"))


# ▼ PBL-05: 教室・機材の新規登録処理
@app.route("/add", methods=["POST"])
def add_item():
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
    return redirect(url_for("index"))


# ▼ PBL-05: 教室・機材の削除処理
@app.route("/delete/<int:item_id>", methods=["POST"])
def delete_item(item_id):
    global ITEMS
    ITEMS = [item for item in ITEMS if item["id"] != item_id]
    return redirect(url_for("index"))


# TODO: [PBL-02] 予約登録の処理（POST /reserve）をここに追加

# PBL-02：予約登録・重複予約防止
@app.route("/reserve", methods=["POST"])
def reserve():
    item_id = request.form.get("item_id", type=int)
    reserve_date = request.form.get("reserve_date")
    start_time = request.form.get("start_time")
    end_time = request.form.get("end_time")

    # 選択された教室・機材を確認
    item = next((item for item in ITEMS if item["id"] == item_id), None)

    if item is None:
        return "教室・機材が見つかりません。", 400

    # 日付と時間を確認
    try:
        start = datetime.fromisoformat(f"{reserve_date}T{start_time}")
        end = datetime.fromisoformat(f"{reserve_date}T{end_time}")
    except (ValueError, TypeError):
        return "日付または時間の入力が正しくありません。", 400

    if start >= end:
        return "終了時間は開始時間より後にしてください。", 400

    # 同じ教室・機材の予約時間が重なっていないか確認
    for reservation in RESERVATIONS:
        if reservation["item_id"] == item_id:
            existing_start = datetime.fromisoformat(reservation["start"])
            existing_end = datetime.fromisoformat(reservation["end"])

            if start < existing_end and end > existing_start:
                return "この時間帯はすでに予約されています。", 400

    # 予約を登録
    RESERVATIONS.append({
        "id": len(RESERVATIONS) + 1,
        "item_id": item_id,
        "item_name": item["name"],
        "reserve_date": reserve_date,
        "start_time": start_time,
        "end_time": end_time,
        "start": start.isoformat(),
        "end": end.isoformat()
    })

    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(debug=True)