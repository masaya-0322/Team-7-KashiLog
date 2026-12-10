# KashiLog（カシログ） - 教室・機材貸し出し管理システム

Team-7 チーム制作の、学校内の教室・撮影機材・PCなどの空き状況確認および利用予約を管理するWebアプリケーションです。

---

## 主な機能

### 共通UI
- **左サイドバーナビゲーション:** 画面左側のメニューから「絞り込み検索」「一覧」「予約申請」「履歴」などの各セクションへ1クリックで移動可能（狭い画面では上部横並びメニューへ自動切り替え）

### 学生用画面（ `/` ）
- **教室・機材の絞り込み検索:** キーワード（名称・管理番号・備考）、カテゴリ、現在のステータス、および利用予定日時（空き検索）による条件絞り込み
- **教室・機材一覧の閲覧:** 現在のステータス（利用可能／貸し出し中／メンテナンス中）と備考の確認
- **利用予約の申請:** 日付・時間帯（10分単位）を指定した予約申請の送信（※確定予約との重複やメンテナンス中機材は自動ブロック）
- **予約状況の確認:** 「申請中の予約一覧（承認待ち）」と「確定済みの予約一覧」の閲覧
- **貸し出し・返却・メンテナンス履歴の確認:** 対象機材・操作種別・日付範囲を指定した履歴の絞り込み閲覧

### 教師用（管理）画面（ `/admin` ）
- **簡易パスワードログイン:** 管理者のみアクセス可能（初期パスワード： `admin123` ）
- **予約申請の承認・却下:** 学生からの予約申請を確認し、承認（予約確定）または却下を実行
- **予約の直接登録・取消:** 教師側からの直接予約登録および確定済み予約の取り消し
- **ステータス管理と履歴自動記録:** 「貸出」「返却」「メンテ」「復旧」のワンクリック切り替えと同時に操作履歴を自動記録
- **台帳管理:** 教室・機材の新規登録・内容編集・削除

---

## 使用技術

- Python / Flask
- HTML / CSS

---

## ファイル構成

```text
Team-7-KashiLog/
├── app.py              # Flaskアプリケーション本体（ルーティング・検索・予約・履歴処理）
├── requirements.txt    # 必要なPythonパッケージ一覧
├── README.md           # アプリ概要・起動方法・開発用Gitコマンド集
├── static/
│   └── style.css       # レイアウト・サイドバー・テーブル・フォームのスタイル
└── templates/
    ├── index.html      # 学生用画面
    ├── admin.html      # 教師用（管理）画面
    ├── login.html      # 教師用ログイン画面
    └── edit.html       # 教室・機材情報の編集画面


```bash
pip install -r requirements.txt
python app.py
```

```bash
git add -A
git commit -m "コメント"
git push origin ブランチ名
```

```bash
git checkout main
git pull origin main
git checkout -b feature/自分の作業内容
```

```bash
# ブランチ一覧を確認する
git branch -a

# すでにあるブランチへ移動する（-b は付けない）
git checkout ブランチ名
```

```bash
git fetch origin
git branch feature/自分の作業内容
git reset --hard origin/main
git checkout feature/自分の作業内容
git push origin feature/自分の作業内容
```

```bash
git fetch origin
git checkout main
git reset --hard origin/
```