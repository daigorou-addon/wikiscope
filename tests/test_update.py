#!/usr/bin/env python3
"""scripts/update.py の動作確認用テスト（ネットワークは使わず、APIの応答を模擬する）。

使い方: python tests/test_update.py [出力先フォルダ]
出力先を省くと一時フォルダで実行し、結果を検証して終了する。
"""
import json
import os
import random
import sys
import tempfile
import urllib.parse
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import update  # noqa: E402

TODAY = date(2026, 12, 19)

# (記事名, 基準の閲覧数, カテゴリ)
ARTICLES = [
    ("大谷翔平", 98000, ["日本の野球選手", "存命人物", "1994年生", "ロサンゼルス・ドジャースの選手"]),
    ("藤井聡太", 61000, ["日本の将棋棋士", "存命人物", "2002年生"]),
    ("高市早苗", 54000, ["日本の内閣総理大臣", "日本の政治家", "存命人物", "1961年生"]),
    ("宇多田ヒカル", 47000, ["日本の女性歌手", "存命人物", "1983年生"]),
    ("ポケットモンスター", 44000, ["ポケットモンスター", "ゲームフリークのゲームソフト", "日本のアニメ作品"]),
    ("大相撲十二月場所", 43000, ["大相撲", "相撲の場所"]),
    ("新海誠", 41000, ["日本のアニメ監督", "存命人物", "1973年生"]),
    ("M-1グランプリ", 40500, ["漫才の賞", "日本のお笑い番組"]),
    ("2026年の日本", 39000, ["2026年の日本", "日本の年別一覧"]),
    ("三笠宮崇仁親王", 38000, ["日本の皇族", "存命人物"]),
    ("FIFAワールドカップ", 36500, ["FIFAワールドカップ", "サッカーの国際大会"]),
    ("ドラえもん", 35500, ["ドラえもん", "日本の漫画作品", "日本のアニメ作品"]),
    ("三浦春馬", 34500, ["日本の男優", "2020年没", "1990年生"]),
    ("衆議院", 33000, ["日本の国会", "日本の政治"]),
    ("ウルトラマン", 32000, ["ウルトラシリーズ", "特撮テレビ番組"]),
    ("羽生結弦", 31000, ["日本のフィギュアスケート選手", "存命人物", "1994年生"]),
    ("ワンピース (漫画)", 30500, ["ONE PIECE", "日本の漫画作品"]),
    ("福山雅治", 29800, ["日本の男性歌手", "日本の俳優", "存命人物", "1969年生"]),
    ("YOASOBI", 29000, ["日本の音楽グループ", "2019年に結成した音楽グループ"]),
    ("東京都", 28500, ["日本の都道府県", "東京都", "日本の首都圏"]),
    ("サンリオ", 27500, ["日本の企業", "キャラクター"]),
    ("北海道日本ハムファイターズ", 27000, ["日本野球機構の球団", "北海道のスポーツ"]),
    ("カラオケ", 26500, ["日本の文化", "音楽"]),
    ("宮崎駿", 26000, ["日本のアニメ監督", "存命人物", "1941年生"]),
    ("相撲", 25500, ["相撲", "日本の格闘技"]),
    ("阪神タイガース", 25000, ["日本野球機構の球団", "兵庫県のスポーツ"]),
    ("山田孝之", 24500, ["日本の男優", "存命人物", "1983年生"]),
    ("明石家さんま", 24000, ["日本のお笑いタレント", "存命人物", "1955年生"]),
    ("機動戦士ガンダム", 23500, ["ガンダムシリーズ", "日本のアニメ作品"]),
    ("日本の首相一覧", 23000, ["日本の内閣総理大臣", "日本の政治"]),
    ("関ヶ原の戦い", 22500, ["戦国時代の戦い", "1600年"]),
    ("東日本大震災", 22400, ["日本の地震", "2011年の日本", "日本の災害"]),
    ("織田信長", 22300, ["日本の戦国武将", "1534年生", "1582年没"]),
    ("ロシアのウクライナ侵攻", 22200, ["ロシア・ウクライナ戦争", "2022年の戦争"]),
    ("富士山", 22100, ["日本の山", "静岡県の地理", "山梨県の地理"]),
    ("松本人志", 22000, ["日本のお笑いタレント", "存命人物", "1963年生"]),
    ("スーパーマリオブラザーズ", 21500, ["スーパーマリオシリーズ", "任天堂のゲームソフト"]),
    ("森保一", 21000, ["日本のサッカー選手", "日本のサッカー指導者", "存命人物", "1968年生"]),
    ("中国", 20500, ["中国", "東アジア"]),
    ("あいみょん", 20000, ["日本の女性シンガーソングライター", "存命人物", "1995年生"]),
    ("ペルソナ5", 19500, ["ペルソナシリーズ", "コンピュータゲーム"]),
    ("チェンソーマン", 19000, ["日本の漫画作品", "日本のアニメ作品"]),
    ("紅白歌合戦", 18500, ["NHKの音楽番組", "年末年始の番組"]),
    ("島田紳助", 18000, ["日本のお笑いタレント", "存命人物", "1956年生"]),
    ("東京ドーム", 17500, ["日本のドーム球場", "東京都の建築物"]),
    ("ウィキペディア", 17000, ["ウィキペディア", "インターネット"]),
    # --- 本番で見つかった誤判定の再現（判定の仕組みを直したので、直っていることを確認する） ---
    ("張本勲", 16800, ["日本の野球選手", "存命人物", "1940年生", "NPBオールスターゲーム選出選手",
                      "日本プロ野球名球会の会員", "東映フライヤーズの選手"]),
    ("陸上自衛隊3等陸尉私的訓練死亡事件", 16700, ["陸上自衛隊の事件", "日本の事件", "2021年の日本"]),
    ("男性生殖器", 16600, ["男性生殖器", "生殖器", "ヒトの解剖学"]),
    ("アダルト入りの事件名", 16400, ["日本の事件", "2020年の日本"]),
    ("日本の陸上競技選手の記録", 16300, ["日本の陸上競技選手", "陸上競技の記録"]),
    ("NPBオールスターゲーム", 16200, ["NPBオールスターゲーム", "日本プロ野球のイベント"]),
    # --- 第2弾：声優・VTuberだけでアニメ・漫画・ゲームに、解説者などでスポーツになってしまう誤判定の再現 ---
    # （カテゴリ名は実物ではなく、報告内容から想定したもの。本番での確認は --explain か genre_debug.json で行う）
    ("大竹しのぶ", 16100, ["日本の女優", "日本の舞台女優", "日本の女性声優", "日本の女性歌手", "存命人物", "1957年生"]),
    ("明石家さんま", 16050, ["日本のお笑いタレント", "日本の司会者", "日本の男性声優", "存命人物", "1955年生"]),
    ("芦田愛菜", 16040, ["日本の子役", "日本の女優", "日本の女性声優", "日本の女性歌手", "存命人物", "2004年生"]),
    ("本田響矢", 16030, ["日本の男優", "日本の男性声優", "存命人物", "2000年生"]),
    ("松坂桃李", 16020, ["日本の男優", "日本の男性声優", "存命人物", "1988年生"]),
    ("上坂すみれ", 16010, ["日本の女性声優", "日本の女性歌手", "日本の野球解説者", "存命人物", "1991年生"]),
    ("みなみかわ", 16005, ["日本のお笑いタレント", "日本のVTuber", "日本の野球解説者", "存命人物", "1983年生"]),
    ("声優兼VTuberの人", 15990, ["日本の女性声優", "日本のVTuber", "存命人物"]),
    ("スポーツ解説者だけの人", 15980, ["日本の野球解説者", "日本のスポーツ解説者", "存命人物", "1960年生"]),
    ("薬屋のひとりごと", 15970, ["日本のライトノベル作品", "日本の漫画作品"]),
    ("薬屋のひとりごと (アニメ)", 15960, ["日本のテレビアニメ作品", "2023年のテレビアニメ"]),
    ("国民クイズ", 15950, ["クイズゲーム", "日本のゲームソフト"]),
    ("成人向けサンプル記事", 16500, ["アダルトビデオ", "日本のAV女優"]),
    ("自殺の方法", 16450, ["自殺の方法"]),
    ("焼身自殺", 16440, ["自殺の方法", "抗議行動の戦術"]),
    ("自傷行為の方法", 16430, ["問題行動"]),
    ("自殺", 16420, ["自殺", "社会問題"]),
    ("自傷行為", 16410, ["問題行動", "異常心理学"]),
    # --- 第3弾：チップ8個への分け直し（政治・社会なし、分野は原則1つ、スポーツ＋芸能の両立） ---
    ("赤井英和", 15940, ["日本の男子ボクサー", "日本のボクシングトレーナー", "日本の男優",
                          "日本のタレント", "日本の舞台俳優", "存命人物", "1959年生"]),
    ("板東英二", 15930, ["日本の野球選手", "中日ドラゴンズの選手", "日本のタレント",
                          "日本の男優", "存命人物", "1940年生"]),
    ("飯野めぐみ", 15920, ["日本の女優", "日本の女性タレント", "芸能人女子フットサル選手",
                            "存命人物", "1980年生"]),
    ("東城りお", 15910, ["BEAST Xの選手", "セガサミーフェニックスの選手",
                          "日本プロ麻雀連盟のMリーガー", "日本のグラビアアイドル",
                          "存命人物", "1990年生"]),
    ("徳川家康", 15900, ["江戸幕府の征夷大将軍", "戦国大名", "日本の政治家",
                          "1542年生", "1616年没"]),
]
# 当日だけ急に伸びる記事（急上昇のテスト用）と、前日は圏外だった記事（「新」のテスト用）
SPIKE = {"三笠宮崇仁親王": 6.0, "三浦春馬": 3.2, "関ヶ原の戦い": 2.1}
BRAND_NEW = ("ミャクミャク", 52000, ["大阪・関西万博", "日本のキャラクター"])
REDIRECT = {"高市 早苗": "高市早苗"}  # 別名からのアクセス（リダイレクト）のテスト


def synth_day(d):
    rnd = random.Random(d.toordinal())
    rows = [("メインページ", 900000), ("特別:検索", 300000), ("Wikipedia:メインページ", 1000)]
    for i, (title, base, _) in enumerate(ARTICLES):
        wobble = 1 + 0.18 * rnd.uniform(-1, 1)
        views = base * wobble
        if d == TODAY - timedelta(days=1) and title in SPIKE:
            views *= SPIKE[title]
        rows.append((title.replace(" ", "_"), int(views)))
    # 前日だけ圏外だった記事は、最新の日にだけ入れる
    if d == TODAY - timedelta(days=1):
        rows.append((BRAND_NEW[0], BRAND_NEW[1]))
    # 下位は機械的な記事名で埋める（上位1000件の形にする）。日ごとに名前を変え、
    # 週間・月間の合算母集団が1500件を超える形にして上限まで入ることを確かめる
    for n in range(1, 1000 - len(rows) + 60):
        rows.append(("テスト記事%d_%d" % (n, d.toordinal()), int(max(1200, 14000 - n * 14 + rnd.randint(-300, 300)))))
    return rows


CATS = {t: c for t, _, c in ARTICLES}
CATS[BRAND_NEW[0]] = BRAND_NEW[2]


def fake_fetch_json(url, retries=3):
    if "/pageviews/top/" in url:
        y, m, dd = [int(x) for x in url.rstrip("/").split("/")[-3:]]
        d = date(y, m, dd)
        if d >= TODAY:
            raise update.NotFound(url)
        rows = sorted(synth_day(d), key=lambda r: -r[1])[:1000]
        return {"items": [{"articles": [{"article": a, "views": v, "rank": i + 1}
                                        for i, (a, v) in enumerate(rows)]}]}
    if "api.php" in url:
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        titles = q["titles"][0].split("|")
        pages, redirects = [], []
        for t in titles:
            target = REDIRECT.get(t, t)
            if target != t:
                redirects.append({"from": t, "to": target})
            if target in CATS:
                pages.append({"title": target,
                              "categories": [{"ns": 14, "title": "Category:" + c} for c in CATS[target]]})
            else:
                pages.append({"title": target})
        return {"query": {"pages": pages, "redirects": redirects}}
    raise AssertionError(url)


def check(result):
    day = [i["t"] for i in result["day"]]
    tags = {i["t"]: i["g"] for i in result["day"]}
    assert "メインページ" not in day and "特別:検索" not in day, "記事以外が混ざっている"
    assert "成人向けサンプル記事" not in day, "成人向けが除外されていない"
    assert all("成人向け" not in i["t"] for k in ("day", "week", "month", "rising") for i in result[k])
    assert "男性生殖器" not in day, "性器・生殖器のカテゴリが除外されていない"
    assert "アダルト入りの事件名" in day, "記事名に「アダルト」を含むだけの事件は残すはず"
    # 自殺・自傷の方法だけ除外し、一般の記事は残す
    for name in ("自殺の方法", "焼身自殺", "自傷行為の方法"):
        assert all(name not in [i["t"] for i in result[k]] for k in ("day", "week", "month", "rising")), name
    assert "自殺" in day and "自傷行為" in day, "自殺・自傷行為一般の記事は残すはず"
    # 判定の仕組みの確認（本番で見つかった誤判定が出ないこと）
    assert "a" not in tags["張本勲"] and "s" in tags["張本勲"], tags["張本勲"]
    assert "s" not in tags["陸上自衛隊3等陸尉私的訓練死亡事件"], tags["陸上自衛隊3等陸尉私的訓練死亡事件"]
    assert "s" in tags["日本の陸上競技選手の記録"] and "s" in tags["NPBオールスターゲーム"]
    # 第2弾：本業が優先される。声優・VTuber・解説者だけでは、アニメ・漫画・ゲーム／スポーツにならない
    for name in ("大竹しのぶ", "明石家さんま", "芦田愛菜", "本田響矢", "松坂桃李", "みなみかわ", "上坂すみれ"):
        assert "a" not in tags[name], (name, tags[name])
        assert "s" not in tags[name], (name, tags[name])
        assert "e" in tags[name] and "p" in tags[name], (name, tags[name])
    assert tags["声優兼VTuberの人"] == ["p", "e"], tags["声優兼VTuberの人"]
    assert tags["スポーツ解説者だけの人"] == ["p"], tags["スポーツ解説者だけの人"]
    for name in ("薬屋のひとりごと", "薬屋のひとりごと_(アニメ)", "国民クイズ"):   # 記事名の空白は _ で届く
        assert tags[name] == ["a"], (name, tags[name])
    assert day[0] == "三笠宮崇仁親王", day[:3]  # 当日に6倍になる設定
    assert tags["大谷翔平"] == ["p", "s"], tags["大谷翔平"]
    assert "e" in tags["宇多田ヒカル"] and "a" in tags["ポケットモンスター"]
    # 政治・社会はない。政治家は人物だけ、歴史上の人物は歴史
    assert tags["高市早苗"] == ["p"], tags["高市早苗"]
    assert tags["徳川家康"] == ["p", "h"], tags["徳川家康"]
    # スポーツと芸能の両方が本業級なら両方。芸能活動の一環のスポーツと麻雀はスポーツにしない
    assert tags["赤井英和"] == ["p", "s", "e"], tags["赤井英和"]
    assert tags["板東英二"] == ["p", "s", "e"], tags["板東英二"]
    assert tags["飯野めぐみ"] == ["p", "e"], tags["飯野めぐみ"]
    assert "s" not in tags["東城りお"], tags["東城りお"]
    # 分野は原則1つ（人物の p とスポーツ＋芸能の両立を除く）
    for name, g in tags.items():
        fields = [t for t in g if t != "p"]
        assert len(fields) <= 1 or fields == ["s", "e"], (name, g)
    assert tags["東日本大震災"] == ["i"], tags["東日本大震災"]
    assert tags["陸上自衛隊3等陸尉私的訓練死亡事件"] == ["i"], tags["陸上自衛隊3等陸尉私的訓練死亡事件"]
    assert "h" in tags["関ヶ原の戦い"] and "h" in tags["織田信長"] and "p" in tags["織田信長"]
    assert tags["東京都"] == ["g"] and tags["富士山"] == ["g"]
    assert tags["ロシアのウクライナ侵攻"] == ["i"], tags["ロシアのウクライナ侵攻"]
    rising = result["rising"]
    assert rising[0]["t"] in ("三笠宮崇仁親王", BRAND_NEW[0]), rising[:2]
    new = [i for i in rising if i["p"] is None]
    assert new and new[0]["t"] == BRAND_NEW[0], "新規（前日圏外）が判定できていない"
    assert result["meta"]["monthDays"] == 30 and result["meta"]["weekDays"] == 7
    # 1つ前の期間との順位比較
    assert result["meta"]["hasPrev"] == {"day": True, "week": True, "month": True}
    byt = {i["t"]: i for i in result["day"]}
    assert byt[BRAND_NEW[0]]["o"] is None, "前日圏外の記事はNEW(o=None)になるはず"
    assert isinstance(byt["大谷翔平"]["o"], int)
    assert all("o" in i for k in ("day", "week", "month") for i in result[k]), "o が付いていない"
    assert all("o" not in i and "go" not in i for i in result["rising"])
    # ジャンル内の前期間順位（絞り込み中の▲▼用）。キーは付いたジャンルと一致し、NEWなら全部None
    for k in ("day", "week", "month"):
        for i in result[k]:
            assert set(i["go"]) == set(i["g"]), (k, i["t"], i["go"], i["g"])
            assert all(v is None or (isinstance(v, int) and v >= 1) for v in i["go"].values())
            if i["o"] is None:
                assert all(v is None for v in i["go"].values()), (k, i["t"])
        for g in ("p", "s", "e", "a", "i", "h", "g"):
            ranks = [i["go"][g] for i in result[k] if g in i["go"] and i["go"][g] is not None]
            assert len(ranks) == len(set(ranks)), (k, g, "ジャンル内順位が重複している")
    assert all(v is None for v in byt[BRAND_NEW[0]]["go"].values())  # NEWはジャンル内でも圏外（ジャンルなしなら空）
    assert isinstance(byt["大谷翔平"]["go"]["s"], int)
    # 前日の順位は、前日の一覧（記事以外・成人向けを除いたもの）での位置になっている
    assert 1 <= byt["三浦春馬"]["o"] <= 60
    assert result["meta"]["latest"] == (TODAY - timedelta(days=1)).isoformat()
    # 昨日・急上昇は1000件まで、週間・月間は1500件まで持つ
    # （昨日は元データが上位1000記事のため、除外分だけ1000未満になる）
    assert update.LIST_SIZES == {"day": 1000, "week": 1500, "month": 1500, "rising": 1000}
    assert len(result["day"]) <= 1000 and len(result["rising"]) <= 1000
    assert len(result["week"]) == 1500 and len(result["month"]) == 1500
    assert len(result["day"]) > 300 and len(result["week"]) > 300 and len(result["month"]) > 300


def main():
    update.fetch_json = fake_fetch_json
    update.REQUEST_INTERVAL = 0
    root = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
    os.makedirs(os.path.join(root, "data", "daily"), exist_ok=True)
    result = update.run(root, today=TODAY)
    check(result)
    # 2回目は日別データと判定結果を使い回すだけで、同じ結果になる
    again = update.run(root, today=TODAY)
    check(again)
    print("OK  day=%d week=%d month=%d rising=%d  -> %s" % (
        len(result["day"]), len(result["week"]), len(result["month"]), len(result["rising"]), root))


def test_retry_after():
    import email.message
    import urllib.error
    from unittest.mock import patch

    headers = email.message.Message()
    headers["Retry-After"] = "7"
    limited = urllib.error.HTTPError("https://example.invalid", 429, "limit", headers, None)
    assert update.retry_after(limited) == 7
    waits = []
    with patch.object(update.urllib.request, "urlopen", side_effect=limited), \
            patch.object(update.time, "sleep", waits.append):
        try:
            update.fetch_json("https://example.invalid")
        except RuntimeError:
            pass
        else:
            raise AssertionError("must fail after retries")
    assert waits == [7, 7], waits


if __name__ == "__main__":
    test_retry_after()
    main()
