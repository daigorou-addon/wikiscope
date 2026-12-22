"""WikiScope のジャンル判定と除外（成人向け／自殺・自傷の方法）のルール。

判定は「記事のカテゴリ名」だけを材料にして、点数で決める。記事を2種類に分けて考える。

【人物の記事】（存命人物・「○年生」「○年没」などのカテゴリがある、または職業のカテゴリがある）
  人物は、職業のカテゴリだけを手がかりにして、本業のジャンルを決める。
  - 職業ごとに「どのジャンルの手がかりか」の点数を決めてある（OCCUPATIONS）。
    当事者（選手・力士・騎手・監督・コーチ、漫画家・アニメーター・ゲームクリエイター、俳優・歌手・芸人など）は3点、
    かかわりが薄い職業は低い点数にする。声優は芸能(3点)だが、アニメ・漫画・ゲームには1点だけ。VTuberは2点。
    スポーツの解説者・ファン・番組で関わっただけの人は、点数をつけない（ジャンルの手がかりにしない）。
  - 分野は原則1つだけ付ける（人物の「p」は種類なので分野とは別）。
    ただしスポーツと芸能の両方が本業級の職業カテゴリで裏付けられる人物は、両方付ける。
    赤井英和（ボクサー＋俳優）や板東英二（野球選手＋タレント）のような形で、個別例外ではなく全員に同じ判定を当てる。
    芸能活動の一環のスポーツ（芸能人女子フットサルなど）、麻雀・将棋・囲碁、解説・ファン、一度の出演は本業級に数えない。
  - 政治家は人物だけ（政治・社会の分野はない）。歴史上の人物は歴史に付ける。
  - 作品・出来事・組織などのカテゴリ（アニメ作品、事件、球団など）は、人物の記事では見ない。

【人物以外の記事】（作品・キャラクター・出来事・組織・場所・用語など）
  カテゴリ名の「文末の名詞」で判定し、分野は1つだけ付ける（TOPIC_RULES）。
  ドラマ・映画作品は芸能、アニメ・漫画・ゲーム作品はアニメ・漫画・ゲーム。
  日本語版Wikipediaのカテゴリ名は「日本のアニメ作品」「日本の殺人事件」のように末尾がカテゴリの種類を表すため、
  文中の単語（「陸上自衛隊」の「陸上」、「オールスターゲーム」の「ゲーム」）には反応しない。
  1つのカテゴリは同じジャンルに1回だけ数え、合計3点以上で付ける。

どのカテゴリで何点入ったか（付かなかったジャンルの点数も）を返す（data/genre_debug.json と --explain で確認できる）。
ルールを直しても、保存しているのはカテゴリ名だけ（判定結果は保存しない）ので、次の更新ですべての記事に反映される。
"""
import re

THRESHOLD = 3          # ジャンルを付ける最低点
RELATIVE = 0.5         # 人物は、最も高いジャンルのこの割合以上の点数がないと付けない

ORDER = ("p", "s", "e", "a", "i", "h", "g")
SCORE_CAP = 12         # カテゴリ数の偏りで本業が埋もれないよう、比べるときはこの点数で頭打ちにする

# ---- 言い回しの部品 ----------------------------------------------------------
SPORT = (r"(?:野球|サッカー|ラグビー|バスケットボール|バレーボール|ハンドボール|テニス|ゴルフ|卓球|"
         r"バドミントン|大相撲|相撲|柔道|剣道|空手|水泳|陸上競技|体操|スキー|スケート|"
         r"フィギュアスケート|マラソン|格闘技|プロレス|ボクシング|競馬|競輪|競艇|オートレース|"
         r"モータースポーツ|自転車競技|アメリカンフットボール|アイスホッケー|フォーミュラ1|F1|フットサル|体操競技)")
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
    (SPORT + r"(?:の)?(?:監督|コーチ|指導者|審判員?|親方|年寄|トレーナー)$", {"s": 3}),
    # 芸能
    (E_JOB + r"$", {"e": 3}),
    (r"声優$", {"e": 3, "a": 1}),                                 # 声優だけではアニメ・漫画・ゲームにしない
    (r"(?:VTuber|ブイチューバー|Vチューバー)$", {"e": 1, "a": 2}),  # VTuberだけでもアニメ・漫画・ゲームにしない
    (r"(?:アニメソング|アニソン)歌手$", {"a": 2}),
    # アニメ・漫画・ゲーム・漫画の作り手
    (r"(?:漫画家|マンガ家|アニメーター|アニメ監督|アニメーション監督|ゲームクリエイター|"
     r"ゲームデザイナー|ライトノベル作家)$", {"a": 3}),
    (r"イラストレーター$", {"a": 2}),
    # 歴史・事件の当事者（政治家は人物だけなので、ここには書かない）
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
    ("s", r"(?:スポーツチーム|Jリーグクラブ|球団)$", 3),
    # ---- 芸能（ドラマ・映画作品、音楽） ----
    ("e", r"(?:(?<!アニメ)映画|ドラマ|番組|ミュージカル|舞台作品|楽曲|曲|シングル|アルバム|音楽作品|"
          r"音楽グループ|アイドルグループ|ボーカルグループ|バンド|お笑いコンビ|お笑いグループ|お笑いトリオ|お笑いユニット|"
          r"芸能事務所)$", 3),
    # ---- アニメ・漫画・ゲーム・漫画 ----
    ("a", r"(?:アニメ|テレビアニメ|アニメ映画|漫画|マンガ|ライトノベル|特撮|ゲーム)(?:作品|シリーズ|ソフト)$", 3),
    ("a", r"(?:アニメ|テレビアニメ|アニメ映画|漫画|マンガ|ライトノベル|特撮)$", 3),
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
          r"誘拐|強盗|戦争|紛争|侵攻|侵害|裁判例|判例)$", 3),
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

# ---- 自殺・自傷の「方法」を扱う記事 -------------------------------------------
# 方法そのものを扱う記事だけを除外する。「自殺」「自傷行為」一般の記事や、
# 事件・人物・歴史の記事（○○自殺事件など）は残す。表示側（assets/app.js）にも
# 同じ記事名の判定があり、既存データでもすぐ消える。両方をそろえて直すこと。
TITLE_METHOD = re.compile(
    r"(?:自殺|自傷|自死|自害)(?:行為)?の?(?:方法|手段|やり方|仕方|マニュアル|手引き|手順)"
    r"|^(?:焼身|練炭|飛び降り|入水|服毒|ガス|首吊り|縊|絞|鉄道|集団|拡大)自殺$|による自殺$"  # 方法の形（日本の自殺など一般は残す）
    r"|(?:リスト|アーム|レッグ)カット"
    r"|^(?:縊死|首吊り|スーサイド・バッグ)$")

# ---- 本業級の裏付け ------------------------------------------------------------
# スポーツと芸能の両方を付けるときの条件。カテゴリの数ではなく、職業そのものの強さで見る。
# スポーツ: 競技名の付いた選手・力士・騎手・ボクサー・監督・コーチ・トレーナーなど。
#   「スポーツ選手」「○○の選手」のような競技名のないもの、格闘家だけ、は本業級に数えない。
MAIN_SPORT = re.compile(
    SPORT + r".*(?:選手|力士|騎手|監督|コーチ|指導者|審判員?|親方|年寄|トレーナー)$"
    r"|(?:力士|騎手|ボクサー|レスラー)$"
    r"|(?:プロ野球|NPB|Jリーグ|大相撲).*(?:選手|力士)$"
    r"|元(?:" + SPORT + r")?(?:選手|力士|騎手|ボクサー|レスラー)の(?:タレント|俳優|男優|女優|芸人)$"
    r"|.+の選手$")
# 競技名のはっきりしたスポーツ職業（麻雀・将棋・囲碁の人物の「○○の選手」と区別するため）
SPORT_SPECIFIC = re.compile(
    SPORT + r".*(?:選手|力士|騎手|監督|コーチ|指導者|審判員?|親方|年寄|トレーナー)$"
    r"|(?:力士|騎手|ボクサー|レスラー)$")
# 芸能: 表に出る職業（俳優・歌手・芸人・声優・タレント・アイドルなど）
MAIN_ENT = re.compile(
    r"(?:俳優|男優|女優|歌手|タレント|アイドル|芸人|コメディアン|落語家|漫才師|声優|"
    r"アナウンサー|モデル|ミュージシャン|ダンサー|ラッパー)$")
# アニメ・漫画・ゲームの作り手
CREATOR = re.compile(
    r"(?:漫画家|マンガ家|アニメーター|アニメ監督|アニメーション監督|ゲームクリエイター|"
    r"ゲームデザイナー|ライトノベル作家)$")
# スポーツの手がかりにしないカテゴリ
NOT_SPORT = re.compile(r"麻雀|将棋|囲碁|Mリーグ|Mリーガー|雀士|棋士|eスポーツ|芸能人.*選手|解説者|ファン$")

_OCC = [(re.compile(rx), pts) for rx, pts in OCCUPATIONS]
_TOPIC = [(tag, re.compile(rx), w) for tag, rx, w in TOPIC_RULES]
_ADULT = [(re.compile(rx), w) for rx, w in ADULT_RULES]


def _capped(scores):
    return {t: min(v, SCORE_CAP) for t, v in scores.items()}


def _choose_person(scores, categories):
    """人物の分野を選ぶ。原則1つ。スポーツと芸能の両方が本業級なら両方。"""
    cand = {t: v for t, v in scores.items() if v >= THRESHOLD}
    if not cand:
        return []
    cap = _capped(cand)
    main_s = [c for c in categories if MAIN_SPORT.search(c) and not NOT_SPORT.search(c)]
    main_e = [c for c in categories if MAIN_ENT.search(c)]
    if ("s" in cand and "e" in cand and len(main_s) >= 2 and len(main_e) >= 2
            and min(cap["s"], cap["e"]) >= max(cap["s"], cap["e"]) * RELATIVE):
        return ["s", "e"]
    # 作り手が本業で、表に出る芸能の職業がない人はアニメ・漫画・ゲーム
    # （脚本家・作詞家などのカテゴリ数で芸能に寄ってしまうのを防ぐ）
    creators = [c for c in categories if CREATOR.search(c)]
    if "a" in cand and len(creators) >= 2 and not main_e:
        return ["a"]
    prio = {"s": 0, "a": 1, "e": 2, "h": 3, "i": 4}
    best = sorted(cand, key=lambda t: (-cap[t], -cand[t], prio.get(t, 9)))[0]
    return [best]


def _choose_topic(scores):
    """人物以外の分野を1つ選ぶ。同点なら i > a > s > e > h > g の順
    （漫画原作のドラマ化で芸能と並んだらアニメ・漫画・ゲーム、事件と歴史が並んだら事件）。"""
    cand = {t: v for t, v in scores.items() if v >= THRESHOLD}
    if not cand:
        return []
    cap = _capped(cand)
    prio = {"i": 0, "a": 1, "s": 2, "e": 3, "h": 4, "g": 5}
    best = sorted(cand, key=lambda t: (-cap[t], prio.get(t, 9), -cand[t]))[0]
    return [best]


def classify(title, categories):
    """記事名とカテゴリ名の一覧から判定する。

    戻り値: {"mode": "person"|"topic", "tags": [表示するジャンル], "adult": 成人向けか,
             "excluded": ランキングから外すか, "reasons": {ジャンル: [当てはまったカテゴリ名]},
             "scores": {ジャンル: 点数}, "adult_reasons": [...], "excluded_reasons": [...]}"""
    # --- 自殺・自傷の方法 ---
    m = TITLE_METHOD.search(title)
    if m:
        return {"mode": "excluded", "tags": [], "adult": False, "excluded": True,
                "reasons": {}, "scores": {}, "adult_reasons": [],
                "excluded_reasons": ["記事名:" + m.group(0)]}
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
        return {"mode": "adult", "tags": [], "adult": True, "excluded": True,
                "reasons": {}, "scores": {}, "adult_reasons": adult_reasons,
                "excluded_reasons": adult_reasons}

    # --- 人物かどうか ---
    person_cats = []
    for cat in categories:
        if max([w for rx, w in PERSON_MARKS if rx.search(cat)] or [0]) >= THRESHOLD:
            person_cats.append(cat)
    is_person = bool(person_cats)

    scores, hits = {}, {}
    if is_person:
        # 人物：職業のカテゴリだけを見て、本業のジャンルを決める
        # 麻雀・将棋・囲碁の人物は、チーム名だけの「○○の選手」をスポーツの手がかりにしない
        mind_sport = any(re.search(r"麻雀|将棋|囲碁|Mリーガー|雀士|棋士", c) for c in categories)
        for cat in categories:
            per = {}
            for rx, pts in _OCC:
                if rx.search(cat):
                    for tag, w in pts.items():
                        per[tag] = max(per.get(tag, 0), w)
            if "s" in per and (NOT_SPORT.search(cat)
                               or (mind_sport and not SPORT_SPECIFIC.search(cat))):
                del per["s"]
            for tag, w in per.items():
                scores[tag] = scores.get(tag, 0) + w
                hits.setdefault(tag, []).append(cat)
        chosen = _choose_person(scores, categories)
        scores["p"] = THRESHOLD
        hits["p"] = person_cats
        chosen.append("p")
    else:
        # 人物以外：カテゴリ名の文末で判定し、分野は1つだけ付ける
        for cat in categories:
            per = {}
            for tag, rx, w in _TOPIC:
                if rx.search(cat):
                    per[tag] = max(per.get(tag, 0), w)
            for tag, w in per.items():
                scores[tag] = scores.get(tag, 0) + w
                hits.setdefault(tag, []).append(cat)
        chosen = _choose_topic(scores)

    tags, reasons = [], {}
    for tag in ORDER:
        if tag in chosen:
            if tag not in tags:
                tags.append(tag)
            reasons.setdefault(tag, []).extend(hits.get(tag, []))
    return {"mode": "person" if is_person else "topic", "tags": tags, "adult": False,
            "excluded": False, "reasons": reasons,
            "scores": {t: scores[t] for t in ORDER if t in scores},
            "adult_reasons": [], "excluded_reasons": []}


def explain(title, categories):
    """判定の理由を人が読める形で返す（--explain 用）。付かなかったジャンルの点数も出す。"""
    res = classify(title, categories)
    lines = ["記事: " + title, "カテゴリ(%d件): %s" % (len(categories), " / ".join(categories) or "(なし)")]
    if res["excluded"]:
        kind = "成人向け" if res["adult"] else "自殺・自傷の方法"
        lines.append("→ %sとして除外 / 理由: %s" % (kind, " / ".join(res["excluded_reasons"])))
        return "\n".join(lines)
    lines.append("種類: " + ("人物（職業のカテゴリだけで本業を決める）" if res["mode"] == "person"
                              else "人物以外（カテゴリ名の文末で判定）"))
    for tag, pts in res["scores"].items():
        if tag == "p":
            lines.append("  [p] 人物の手がかり: " + " / ".join(res["reasons"].get("p", [])))
            continue
        ok = tag in res["tags"]
        lines.append("  [%s] %d点 %s  %s" % (tag, pts, "→付く" if ok else "→付かない",
                                            " / ".join(res["reasons"].get(tag, []))
                                            if ok else "(" + _why_not(res, tag) + ")"))
    lines.append("→ ジャンル: %s" % (", ".join(res["tags"]) or "(なし)"))
    return "\n".join(lines)


def _why_not(res, tag):
    pts = res["scores"].get(tag, 0)
    if pts < THRESHOLD:
        return "%d点で、%d点に届かない" % (pts, THRESHOLD)
    return "分野は原則1つで、別の分野が本業と判定された"
