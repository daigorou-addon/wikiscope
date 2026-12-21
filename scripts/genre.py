"""WikiScope のジャンル判定と成人向け除外のルール。

判定は「記事のカテゴリ名」だけを材料にして、点数で決める。記事を2種類に分けて考える。

【人物の記事】（存命人物・「○年生」「○年没」などのカテゴリがある、または職業のカテゴリがある）
  人物は、職業のカテゴリだけを手がかりにして、本業のジャンルを決める。
  - 職業ごとに「どのジャンルの手がかりか」の点数を決めてある（OCCUPATIONS）。
    当事者（選手・力士・騎手・監督・コーチ、漫画家・アニメーター・ゲームクリエイター、俳優・歌手・芸人など）は3点、
    かかわりが薄い職業は低い点数にする。声優は芸能(3点)だが、アニメ・ゲームには1点だけ。VTuberは2点。
    スポーツの解説者・ファン・番組で関わっただけの人は、点数をつけない（ジャンルの手がかりにしない）。
  - ジャンルごとに点数を合計し、3点以上で、かつ最も高いジャンルの半分以上のものだけを付ける。
    本業のジャンルが他のかかわりより優先され、声優の1回だけの出演や企画でのVTuberでは確定しない。
  - 作品・出来事・組織などのカテゴリ（アニメ作品、事件、球団など）は、人物の記事では見ない。

【人物以外の記事】（作品・キャラクター・出来事・組織・場所・用語など）
  カテゴリ名の「文末の名詞」で判定する（TOPIC_RULES）。
  日本語版Wikipediaのカテゴリ名は「日本のアニメ作品」「日本の殺人事件」のように末尾がカテゴリの種類を表すため、
  文中の単語（「陸上自衛隊」の「陸上」、「オールスターゲーム」の「ゲーム」）には反応しない。
  1つのカテゴリは同じジャンルに1回だけ数え、合計3点以上で付ける。

どのカテゴリで何点入ったか（付かなかったジャンルの点数も）を返す（data/genre_debug.json と --explain で確認できる）。
ルールを直しても、保存しているのはカテゴリ名だけ（判定結果は保存しない）ので、次の更新ですべての記事に反映される。
"""
import re

THRESHOLD = 3          # ジャンルを付ける最低点
RELATIVE = 0.5         # 人物は、最も高いジャンルのこの割合以上の点数がないと付けない

# 「Aのジャンル」を「Bのジャンル」にまとめて表示するための対応表。
# 例: {"i": "c"} と書くと、事件・事故(i)を政治・社会(c)に含めて表示できる。今は分けている。
TAG_MERGE = {}
ORDER = ("p", "s", "e", "a", "c", "i", "h", "g")

# ---- 言い回しの部品 ----------------------------------------------------------
SPORT = (r"(?:野球|サッカー|ラグビー|バスケットボール|バレーボール|ハンドボール|テニス|ゴルフ|卓球|"
         r"バドミントン|大相撲|相撲|柔道|剣道|空手|水泳|陸上競技|体操|スキー|スケート|"
         r"フィギュアスケート|マラソン|格闘技|プロレス|ボクシング|競馬|競輪|競艇|オートレース|"
         r"モータースポーツ|自転車競技|アメリカンフットボール|アイスホッケー|フォーミュラ1|F1)")
SPORT_PERSON = r"(?:選手|力士|騎手|競技者|レスラー|ボクサー|格闘家|柔道家)"
SPORT_ORG = (r"(?:球団|チーム|クラブ|リーグ|大会|選手権|場所|競技場|スタジアム|球場|アリーナ|協会|イベント|"
             r"連盟|機構|用語|ルール|決まり手|の試合|の競技|の技)")

E_JOB = (r"(?:俳優|男優|女優|歌手|タレント|アイドル|芸人|ミュージシャン|作曲家|作詞家|音楽家|ダンサー|"
         r"(?:男性|女性|ファッション|グラビア)モデル|アナウンサー|YouTuber|ユーチューバー|"
         r"落語家|漫才師|映画監督|演出家|脚本家|ギタリスト|ベーシスト|ドラマー|ピアニスト|"
         r"ヴァイオリニスト|指揮者|ラッパー|コメディアン|シンガーソングライター)")
C_JOB = r"(?:政治家|首相|内閣総理大臣|大臣|国会議員|知事|市長|官僚|裁判官|検察官|活動家|外交官)"
H_JOB = r"(?:武将|大名|将軍|天皇|皇帝|公家|武士|幕臣|志士)"
OTHER_JOB = (r"(?:監督|作家|小説家|画家|写真家|建築家|学者|研究者|実業家|経営者|皇族|棋士|"
             r"YouTuber|ユーチューバー)")

# ---- 人物：職業のカテゴリ → 各ジャンルの点数 -----------------------------------
# 1つのカテゴリが当てはまる複数の行は、ジャンルごとに最も高い点数を1回だけ数える。
OCCUPATIONS = [
    # スポーツ：当事者だけ（解説者・ファン・番組出演などは書かない＝手がかりにしない）
    (SPORT_PERSON + r"$", {"s": 3}),
    (SPORT + r"(?:の)?(?:監督|コーチ|指導者|審判員?|親方|年寄)$", {"s": 3}),
    # 芸能
    (E_JOB + r"$", {"e": 3}),
    (r"声優$", {"e": 3, "a": 1}),                                 # 声優だけではアニメ・ゲームにしない
    (r"(?:VTuber|ブイチューバー|Vチューバー)$", {"e": 1, "a": 2}),  # VTuberだけでもアニメ・ゲームにしない
    (r"(?:アニメソング|アニソン)歌手$", {"a": 2}),
    # アニメ・ゲーム・漫画の作り手
    (r"(?:漫画家|マンガ家|アニメーター|アニメ監督|アニメーション監督|ゲームクリエイター|"
     r"ゲームデザイナー|ライトノベル作家)$", {"a": 3}),
    (r"イラストレーター$", {"a": 2}),
    # 政治・歴史・事件の当事者
    (C_JOB + r"$", {"c": 3}),
    (H_JOB + r"$", {"h": 3}),
    (r"(?:事件|事故|災害)の(?:被害者|加害者|犠牲者|関係者)$", {"i": 3}),
]
# 人物かどうか（職業のカテゴリでも人物とみなす）
PERSON_MARKS = [
    (re.compile(r"^存命人物$"), 3),
    (re.compile(r"^\d{1,4}年(?:生|没)$"), 3),
    (re.compile("(?:" + "|".join([SPORT_PERSON, E_JOB, C_JOB, H_JOB, OTHER_JOB, "声優"]) + ")$"), 3),
]

# ---- 人物以外：カテゴリ名の文末で判定 -------------------------------------------
# (ジャンル, カテゴリ名にあてる正規表現, 点数)
TOPIC_RULES = [
    # ---- スポーツ ----
    ("s", r"^" + SPORT + r"$", 3),
    ("s", SPORT + r".*" + SPORT_ORG + r"$", 3),
    ("s", r"(?:オリンピック|パラリンピック|ワールドカップ)$", 3),
    # ---- 芸能・音楽・映像 ----
    ("e", r"(?:映画|ドラマ|番組|ミュージカル|舞台作品|楽曲|曲|シングル|アルバム|音楽作品|"
          r"音楽グループ|アイドルグループ|ボーカルグループ|バンド|お笑いコンビ|お笑いグループ|"
          r"芸能事務所)$", 3),
    # ---- アニメ・ゲーム・漫画 ----
    ("a", r"(?:アニメ|テレビアニメ|アニメ映画|漫画|マンガ|ライトノベル|特撮|ゲーム)(?:作品|シリーズ|ソフト)$", 3),
    ("a", r"(?:アニメ|テレビアニメ|漫画|マンガ|ライトノベル|特撮)$", 3),
    ("a", r"(?:コンピュータ|ビデオ|アーケード|ソーシャル|スマートフォン向け|オンライン|家庭用|携帯型?|"
          r"クイズ|パズル|カード|トレーディングカード|ボード|テーブルトーク|アクション|"
          r"ロールプレイング|シミュレーション|シューティング|格闘|リズム|レーシング|ホラー|"
          r"アドベンチャー)ゲーム$", 3),
    ("a", r"ゲーム(?:機|会社|メーカー|音楽|キャラクター)$", 3),
    ("a", r"(?:アニメ|漫画|ゲーム|ライトノベル|特撮)(?:作品)?の(?:登場)?(?:キャラクター|人物)$", 3),
    ("a", r"(?:仮面ライダー|スーパー戦隊|ウルトラ)シリーズ$", 3),
    ("a", r"キャラクター$", 2),
    # ---- 事件・事故・災害 ----
    ("i", r"(?:事件|事故|災害|地震|噴火|津波|台風|火災|テロ|犯罪|殺人|不祥事|疑惑|汚職|冤罪|"
          r"誘拐|強盗)$", 3),
    # ---- 政治・社会 ----
    ("c", r"(?:政党|内閣|国会|選挙|政権|議会|政府|政治団体|政治|外交|行政|司法|法令|憲法|条約|"
          r"戦争|紛争|軍事)$", 3),
    # ---- 歴史 ----
    ("h", r"(?:時代|幕府|王朝|帝国)$", 3),
    ("h", r"(?:の歴史|史|年表|年号|元号)$", 3),
    ("h", r"(?:の戦い|合戦|の乱|の変|の役|の陣)$", 3),
    ("h", r"(?:遺跡|古墳|城跡|史跡|城)$", 3),
    ("h", r"^(?:紀元前)?\d{1,4}年代?$", 2),
    # ---- 地理・地名 ----
    ("g", r"の(?:都道府県|市町村|市区町村|都市|郡|地方|国|島|山|川|湖|海|半島|諸島|山脈|平野|盆地|"
          r"河川|湾|岬|温泉|港|空港|駅|首都)$", 3),
    ("g", r"(?:の地理|の地名|の行政区画|加盟国|共和国|王国|連邦)$", 3),
]

# ---- 成人向け ----------------------------------------------------------------
# 点数の合計が THRESHOLD 以上のとき、ランキングから完全に除外する。
ADULT_RULES = [
    (r"アダルト|ポルノ|AV女優|AV男優|AV監督|成人向け|性風俗|風俗店|風俗業|ヌード|18禁|R-18|"
     r"ソープランド|売春|エロゲ|エロティ|性的描写|ストリップ|緊縛", 3),
    # 性行為・性器・生殖器などに関するカテゴリ
    (r"性行為|性交|性器|生殖器|陰茎|陰核|陰唇|陰嚢|自慰|オナニー|セックス|性具", 3),
    (r"性科学|性的嗜好|性的倒錯", 2),
]
# 記事名そのものに含まれていたら除外する（カテゴリを取得できない場合の保険）
TITLE_ADULT = re.compile(
    r"ペニス|陰茎|陰嚢|陰核|陰唇|膣|ヴァギナ|クリトリス|精液|オナニー|自慰|セックス|ポルノ|ヌード|"
    r"乱交|AV女優|AV男優|アダルトビデオ")

_OCC = [(re.compile(rx), pts) for rx, pts in OCCUPATIONS]
_TOPIC = [(tag, re.compile(rx), w) for tag, rx, w in TOPIC_RULES]
_ADULT = [(re.compile(rx), w) for rx, w in ADULT_RULES]


def _shown(tag):
    return TAG_MERGE.get(tag, tag)


def classify(title, categories):
    """記事名とカテゴリ名の一覧から判定する。

    戻り値: {"mode": "person"|"topic", "tags": [表示するジャンル], "adult": 成人向けか,
             "reasons": {ジャンル: [当てはまったカテゴリ名]}, "scores": {ジャンル: 点数},
             "adult_reasons": [...]}"""
    # --- 成人向け ---
    adult_score, adult_reasons = 0, []
    m = TITLE_ADULT.search(title)
    if m:
        adult_score += THRESHOLD
        adult_reasons.append("記事名:" + m.group(0))
    for cat in categories:
        best = max([w for rx, w in _ADULT if rx.search(cat)] or [0])
        if best:
            adult_score += best
            adult_reasons.append(cat)
    if adult_score >= THRESHOLD:
        return {"mode": "adult", "tags": [], "adult": True, "reasons": {}, "scores": {},
                "adult_reasons": adult_reasons}

    # --- 人物かどうか ---
    person_cats = []
    for cat in categories:
        if max([w for rx, w in PERSON_MARKS if rx.search(cat)] or [0]) >= THRESHOLD:
            person_cats.append(cat)
    is_person = bool(person_cats)

    scores, hits = {}, {}
    if is_person:
        # 人物：職業のカテゴリだけを見て、本業のジャンルを決める
        for cat in categories:
            per = {}
            for rx, pts in _OCC:
                if rx.search(cat):
                    for tag, w in pts.items():
                        per[tag] = max(per.get(tag, 0), w)
            for tag, w in per.items():
                scores[tag] = scores.get(tag, 0) + w
                hits.setdefault(tag, []).append(cat)
        top = max(scores.values() or [0])
        chosen = [t for t, s in scores.items() if s >= THRESHOLD and s >= top * RELATIVE]
        scores["p"] = THRESHOLD
        hits["p"] = person_cats
        chosen.append("p")
    else:
        # 人物以外：カテゴリ名の文末で判定する
        for cat in categories:
            per = {}
            for tag, rx, w in _TOPIC:
                if rx.search(cat):
                    per[tag] = max(per.get(tag, 0), w)
            for tag, w in per.items():
                scores[tag] = scores.get(tag, 0) + w
                hits.setdefault(tag, []).append(cat)
        chosen = [t for t, s in scores.items() if s >= THRESHOLD]

    tags, reasons = [], {}
    for tag in ORDER:
        if tag in chosen:
            shown = _shown(tag)
            if shown not in tags:
                tags.append(shown)
            reasons.setdefault(shown, []).extend(hits.get(tag, []))
    return {"mode": "person" if is_person else "topic", "tags": tags, "adult": False,
            "reasons": reasons, "scores": {t: scores[t] for t in ORDER if t in scores},
            "adult_reasons": []}


def explain(title, categories):
    """判定の理由を人が読める形で返す（--explain 用）。付かなかったジャンルの点数も出す。"""
    res = classify(title, categories)
    lines = ["記事: " + title, "カテゴリ(%d件): %s" % (len(categories), " / ".join(categories) or "(なし)")]
    if res["adult"]:
        lines.append("→ 成人向けとして除外 / 理由: " + " / ".join(res["adult_reasons"]))
        return "\n".join(lines)
    lines.append("種類: " + ("人物（職業のカテゴリだけで本業を決める）" if res["mode"] == "person"
                              else "人物以外（カテゴリ名の文末で判定）"))
    for tag, pts in res["scores"].items():
        if tag == "p":
            lines.append("  [p] 人物の手がかり: " + " / ".join(res["reasons"].get("p", [])))
            continue
        ok = _shown(tag) in res["tags"]
        lines.append("  [%s] %d点 %s  %s" % (tag, pts, "→付く" if ok else "→付かない",
                                            " / ".join(res["reasons"].get(_shown(tag), []))
                                            if ok else "(" + _why_not(res, tag) + ")"))
    lines.append("→ ジャンル: %s" % (", ".join(res["tags"]) or "(なし)"))
    return "\n".join(lines)


def _why_not(res, tag):
    pts = res["scores"].get(tag, 0)
    if pts < THRESHOLD:
        return "%d点で、%d点に届かない" % (pts, THRESHOLD)
    top = max(v for k, v in res["scores"].items() if k != "p")
    return "%d点だが、最も高いジャンル(%d点)の%d%%に届かない" % (pts, top, int(RELATIVE * 100))
