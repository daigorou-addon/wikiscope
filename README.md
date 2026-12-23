# WikiScope

日本語版Wikipediaでいま読まれている記事を、**昨日・週間・月間・急上昇**のランキングで見られる個人運営のサイトです。毎日自動で更新します。

公開URL: https://daigorou-addon.github.io/wikiscope/

## 特長

- 昨日の人気記事、週間（7日）・月間（30日）の合計、前日比の急上昇の4つのランキング
- 人物・スポーツ・芸能・アニメ・漫画・ゲーム・事件／事故・歴史・地理／地名のジャンルで絞り込み（記事のカテゴリから自動判定。ジャンル表示を押しても絞り込めます）
- 成人向けの記事と、自殺・自傷の方法を扱う記事はランキングから自動で除外
- 日本語・English・한국어・简体中文・繁體中文・Español に対応（ランキングの記事名は日本語版Wikipediaのまま）
- ライト／ダークの切り替え

## データと自動更新

- 閲覧数は Wikimedia Pageviews API（日本語版Wikipedia・全アクセス）から取得しています。APIキーや登録は不要で、リクエストには連絡先つきのUser-Agentを付けています。
- GitHub Actions（`.github/workflows/update.yml`）が毎日 06:30 UTC に `scripts/update.py` を実行し、`data/latest.json` を更新します。手動で実行したいときは、リポジトリの **Actions** タブで **Update ranking data** を選び **Run workflow** を押してください。
- 公開したばかりのときは `data/latest.json` が表示確認用のサンプルです（画面に注意書きが出ます）。最初に1回、上の手順で更新を実行すると実データに置き換わります。
- 日別の上位1,000記事は `data/daily/` に最大70日分だけ残します。ランキングの件数は、昨日と急上昇が上位1,000件まで、週間と月間が上位1,500件まで持ちます（週間・月間は日別を合算した母集団から取るため、事件・事故や歴史など件数の少ないジャンルでも表示件数が増えます）。画面では最初に100件を出し、「続きを表示」で100件ずつ増やして500件まで見られます（ジャンルで絞り込んだときも500件までです）（昨日だけは、元データが上位1,000記事で記事以外と除外対象を除くため、1,000件に届かないことがあります）。順位の横の▲▼は表示中の順位の変化で、「すべて」では全体順位、ジャンルで絞り込んだときはそのジャンル内の順位の移動です。NEWは前期間の圏外（昨日は上位1,000位、週間・月間は上位1,500位の外）を指します。
- ジャンルは、記事のカテゴリ名から `scripts/genre.py` のルールで判定します。
  - **人物**は、職業のカテゴリだけを手がかりに、本業の分野を原則1つ決めます。選手・力士・騎手・監督・コーチはスポーツ、俳優・歌手・芸人・声優は芸能、漫画家・アニメーター・ゲームクリエイターはアニメ・漫画・ゲームです。政治家は人物だけ、歴史上の人物は歴史です。スポーツと芸能の両方が本業級の職業カテゴリで裏付けられる人物（元選手の俳優・タレントなど）は両方付けます。芸能活動の一環のスポーツ、麻雀・将棋・囲碁、解説・ファン、一度の出演は本業級に数えません。
  - **人物以外**（作品・出来事・組織・場所など）は、カテゴリ名の「文末の名詞」で判定し、分野は1つだけ付けます。ドラマ・映画作品は芸能、アニメ・漫画・ゲーム作品はアニメ・漫画・ゲームです。保存するのはカテゴリ名だけ（`data/category_cache.json`、30日で取り直し）で、判定の結果は毎回つくり直すので、ルールを直せば次の更新で全記事に反映されます。
- どのカテゴリ名に当たってそのジャンルになったか、どの記事をなぜ除外したかは `data/genre_debug.json` で確認できます。1件ずつ調べるときは `python scripts/update.py --explain 記事名` を実行します。
- `tests/test_update.py` は、APIの応答を模擬して集計・ジャンル判定・除外を確認するテストです（更新のたびに実行されます）。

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
