# WikiScope

日本語版Wikipediaでいま読まれている記事を、**昨日・週間・月間・急上昇**のランキングで見られる個人運営のサイトです。毎日自動で更新します。

公開URL: https://daigorou-addon.github.io/wikiscope/

## 特長

- 昨日の人気記事、週間（7日）・月間（30日）の合計、前日比の急上昇の4つのランキング
- 人物・スポーツ・芸能／音楽／映像・アニメ／ゲーム・政治／社会・事件／事故・歴史・地理／地名のジャンルで絞り込み（記事のカテゴリから自動判定。ジャンル表示を押しても絞り込めます）
- 成人向けの記事はランキングから自動で除外
- 日本語・English・한국어・简体中文・繁體中文・Español に対応（ランキングの記事名は日本語版Wikipediaのまま）
- ライト／ダークの切り替え

## データと自動更新

- 閲覧数は Wikimedia Pageviews API（日本語版Wikipedia・全アクセス）から取得しています。APIキーや登録は不要で、リクエストには連絡先つきのUser-Agentを付けています。
- GitHub Actions（`.github/workflows/update.yml`）が毎日 06:30 UTC に `scripts/update.py` を実行し、`data/latest.json` を更新します。手動で実行したいときは、リポジトリの **Actions** タブで **Update ranking data** を選び **Run workflow** を押してください。
- 公開したばかりのときは `data/latest.json` が表示確認用のサンプルです（画面に注意書きが出ます）。最初に1回、上の手順で更新を実行すると実データに置き換わります。
- 日別の上位1,000記事は `data/daily/` に最大70日分だけ残します。
- ジャンルは、記事のカテゴリ名から `scripts/genre.py` のルールで判定します。
  - **人物**は、職業のカテゴリだけを手がかりに、本業のジャンルを決めます。選手・力士・騎手・監督・コーチ、漫画家・アニメーター・ゲームクリエイター、俳優・歌手・芸人などの当事者を3点とし、声優はアニメ・ゲームに1点・VTuberは2点だけ、スポーツの解説者などは手がかりにしません。点数を合計して、3点以上で、かつ最も高いジャンルの半分以上のものだけを付けるので、声優の出演が1回あるだけの俳優などはアニメ・ゲームになりません。
  - **人物以外**（作品・出来事・組織・場所など）は、カテゴリ名の「文末の名詞」で判定し、3点以上のときだけ付けます。保存するのはカテゴリ名だけ（`data/category_cache.json`、30日で取り直し）で、判定の結果は毎回つくり直すので、ルールを直せば次の更新で全記事に反映されます。
- どのカテゴリ名に当たってそのジャンルになったか、どの記事をなぜ成人向けとして除外したかは `data/genre_debug.json` で確認できます。1件ずつ調べるときは `python scripts/update.py --explain 記事名` を実行します。
- `tests/test_update.py` は、APIの応答を模擬して集計・ジャンル判定・成人向け除外を確認するテストです（更新のたびに実行されます）。

## ライセンスと出典

- 記事名などの内容は Wikipedia（CC BY-SA 4.0）、閲覧数は Wikimedia Pageviews（CC0）です。サイトのフッターに出典を表示しています。
- 個人運営のサイトで、Wikipedia・ウィキメディア財団とは関係ありません。

---

# WikiScope (English)

A personally run site that ranks the articles being read on **Japanese Wikipedia** — yesterday, weekly, monthly and rising (day-over-day). It updates automatically every day.

- Page views come from the Wikimedia Pageviews API (no key or sign-up needed; requests carry a User-Agent with contact info).
- A GitHub Actions workflow runs `scripts/update.py` daily and updates `data/latest.json`. To run it by hand, open the **Actions** tab, choose **Update ranking data** and press **Run workflow**. Until the first run the site shows sample data (a notice is displayed).
- Genres are guessed automatically from article categories; adult-oriented articles are excluded.
- UI in Japanese, English, Korean, Simplified Chinese, Traditional Chinese and Spanish.
- Text content: Wikipedia (CC BY-SA 4.0). Views: Wikimedia Pageviews (CC0). Not affiliated with Wikipedia or the Wikimedia Foundation.
