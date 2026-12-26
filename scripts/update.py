#!/usr/bin/env python3
"""WikiScope データ更新スクリプト（Python 3.9+、標準ライブラリのみ）

日本語版Wikipediaの閲覧数ランキング（Wikimedia Pageviews API）を取得し、
data/latest.json を作る。GitHub Actions から毎日1回実行する。

- 日別の上位1000記事を data/daily/ に保存し、増えた日だけ取得する
- 昨日 / 週間(7日) / 月間(30日) / 急上昇(前日比) を集計する
- 昨日・週間・月間には、1つ前の期間（前日／その前の7日間／その前の30日間）と比べた順位の変化を付ける
- ジャンルは記事のカテゴリ名から scripts/genre.py のルールで判定する。保存するのはカテゴリ名
  （data/category_cache.json）だけで、判定結果は毎回つくり直す（ルールを直せばすぐ全記事に反映される）
- 成人向けと判定された記事と、自殺・自傷の方法を扱う記事はランキングから除外する
- 判定の理由は data/genre_debug.json に出す。1件ずつ調べるには `python scripts/update.py --explain 記事名`
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import genre

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PROJECT = "ja.wikipedia"
# Wikimediaは連絡先つきのUser-Agentを必須としている
USER_AGENT = ("WikiScope/1.0 (https://daigorou-addon.github.io/wikiscope/; "
              "https://github.com/daigorou-addon/wikiscope)")
TOP_URL = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/top/"
           "{project}/all-access/{y:04d}/{m:02d}/{d:02d}")
API_URL = "https://ja.wikipedia.org/w/api.php"

WEEK_DAYS = 7
MONTH_DAYS = 30
KEEP_DAYS = 70          # 日別データを残す日数（月間の順位変動に、その前の30日間まで使う）
# 各ランキングに入れる件数（画面では100件ずつ、続きを表示で500件まで出す）
# 昨日は元データが上位1000記事までなので1000件、週間・月間は日別を合算した母集団から
# 1500件まで持つ（事件・事故や歴史など件数の少ないジャンルの表示を底上げするため）
LIST_SIZES = {"day": 1000, "week": 1500, "month": 1500, "rising": 1000}
POOL_EXTRA = 300        # 成人向け除外で減る分の余裕（月間は下位に成人向けが多く、余裕を多めに取る）
RISING_RANK_FLOOR = 500 # 急上昇の対象にする最低の順位（昨日の閲覧数の500位以上）
REQUEST_INTERVAL = 0.35 # 秒。Wikimediaの上限（1分200回）を超えない間隔
MAX_UNCLASSIFIED = 0.10 # カテゴリを取得できなかった記事がこれを超えたら更新を中止する
CATEGORY_TTL_DAYS = 30  # この日数より古いカテゴリ情報は取り直す（カテゴリは後から変わるため）
EPOCH = date(2020, 1, 1)

# ランキングに載せない名前空間（記事ではないページ）
NON_ARTICLE = re.compile(
    r"^(特別|Special|Wikipedia|プロジェクト|Help|ヘルプ|Category|カテゴリ|File|ファイル|"
    r"Template|テンプレート|Talk|ノート|User|利用者|Portal|ポータル|MediaWiki|Module|"
    r"Draft|Media|メディア)(_talk|_ノート)?:|^(メインページ|Main_Page|-)$")


class NotFound(Exception):
    pass


def retry_after(error):
    """429の応答が指定する待ち時間（秒）。指定が読めなければ60秒、長くても300秒。"""
    value = (error.headers.get("Retry-After") or "").strip() if error.headers else ""
    return min(int(value), 300) if value.isdigit() else 60


def fetch_json(url, retries=3):
    """URLからJSONを取得する。404はNotFound、一時的な失敗は少し待って再試行する。"""
    last = None
    for attempt in range(retries):
        wait = 2 * (attempt + 1)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                                   "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=40) as res:
                return json.loads(res.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise NotFound(url)
            last = e
            if e.code == 429:   # アクセス制限。指定された時間だけ待ってから再試行する
                wait = retry_after(e)
        except Exception as e:  # 通信エラーなど
            last = e
        if attempt < retries - 1:
            time.sleep(wait)
    raise RuntimeError("取得に失敗しました: %s (%s)" % (url, last))


def is_article(title):
    return not NON_ARTICLE.match(title)


def daily_path(root, d):
    return os.path.join(root, "data", "daily", d.isoformat() + ".json")


def load_daily(root, d):
    p = daily_path(root, d)
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return None


def fetch_daily(root, d):
    """1日分の上位1000記事を取得して保存する。まだ公開されていなければNotFound。"""
    url = TOP_URL.format(project=PROJECT, y=d.year, m=d.month, d=d.day)
    data = fetch_json(url)
    arts = data["items"][0]["articles"]
    rows = [[a["article"], int(a["views"])] for a in arts if is_article(a["article"])]
    rows.sort(key=lambda r: -r[1])
    os.makedirs(os.path.join(root, "data", "daily"), exist_ok=True)
    with open(daily_path(root, d), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, separators=(",", ":"))
    return rows


def fetch_categories(titles):
    """記事名の一覧 → {記事名: カテゴリ名の一覧}。取得できなかった記事はキーに入れない。"""
    result = {}
    for i in range(0, len(titles), 50):
        chunk = [t.replace("_", " ") for t in titles[i:i + 50]]
        params = {"action": "query", "format": "json", "formatversion": "2",
                  "prop": "categories", "cllimit": "max", "clshow": "!hidden",
                  "redirects": "1", "titles": "|".join(chunk)}
        pages_cats = defaultdict(list)
        seen_pages = set()
        norm, redir = {}, {}
        cont = {}
        try:
            while True:
                data = fetch_json(API_URL + "?" + urllib.parse.urlencode({**params, **cont}))
                q = data.get("query", {})
                for n in q.get("normalized", []):
                    norm[n["from"]] = n["to"]
                for r in q.get("redirects", []):
                    redir[r["from"]] = r["to"]
                for p in q.get("pages", []):
                    seen_pages.add(p["title"])
                    for c in p.get("categories", []):
                        name = c["title"].split(":", 1)[-1]
                        pages_cats[p["title"]].append(name)
                if "continue" in data:
                    cont = data["continue"]
                    time.sleep(REQUEST_INTERVAL)
                else:
                    break
        except Exception as e:
            print("カテゴリ取得に失敗: %s" % e, file=sys.stderr)
            continue
        for orig in chunk:
            t = norm.get(orig, orig)
            t = redir.get(t, t)
            if t in seen_pages:
                result[orig.replace(" ", "_")] = pages_cats.get(t, [])
                result[orig] = pages_cats.get(t, [])
        time.sleep(REQUEST_INTERVAL)
    return result


def load_category_cache(root):
    """data/category_cache.json → {記事名: (取得した日(EPOCHからの日数), [カテゴリ名...])}"""
    p = os.path.join(root, "data", "category_cache.json")
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        raw = json.load(f)
    names = raw.get("names", [])
    return {t: (v[0], [names[i] for i in v[1]]) for t, v in raw.get("items", {}).items()}


def save_category_cache(root, entries, keep_titles):
    """カテゴリ名は重複が多いので、名前の一覧と番号に分けて小さく保存する。
    今も日別データにある記事だけ残す（無限に増えないように）。"""
    index, names, items = {}, [], {}
    for t, (day, cats) in sorted(entries.items()):
        if t not in keep_titles:
            continue
        ids = []
        for c in cats:
            if c not in index:
                index[c] = len(names)
                names.append(c)
            ids.append(index[c])
        items[t] = [day, ids]
    with open(os.path.join(root, "data", "category_cache.json"), "w", encoding="utf-8") as f:
        json.dump({"v": 1, "names": names, "items": items}, f, ensure_ascii=False, separators=(",", ":"))


def sum_days(daily, days):
    totals = defaultdict(int)
    for d in days:
        for title, views in daily[d]:
            totals[title] += views
    return sorted(totals.items(), key=lambda kv: -kv[1])


def build_rising(daily, latest):
    """昨日の閲覧数を前日と比べた倍率の大きい順。前日の上位1000位圏外は「新」とし、
    前日の最小値を基準にした下限の目安で並べる。"""
    prev_day = latest - timedelta(days=1)
    if prev_day not in daily or latest not in daily:
        return []
    y, p = daily[latest], daily[prev_day]
    if not y or not p:
        return []
    floor = y[min(RISING_RANK_FLOOR, len(y)) - 1][1]
    prev_map = {t: v for t, v in p}
    prev_min = p[-1][1]
    items = []
    for t, v in y:
        if v < floor:
            break
        pv = prev_map.get(t)
        base = pv if pv else prev_min
        items.append({"t": t, "v": v, "p": pv, "r": round(v / base, 2)})
    items.sort(key=lambda it: (-it["r"], -it["v"]))
    return items


def window(latest, n, back):
    """latest の back 期間前を終点とする n 日間（back=0 が今回、1 が1つ前の期間）"""
    end = latest - timedelta(days=n * back)
    return [end - timedelta(days=i) for i in range(n)]


def run(root=ROOT, today=None):
    today = today or datetime.now(timezone.utc).date()

    # 1. 取得できる最新の日を探す（UTCの昨日。公開が遅れていたら前の日）
    latest = None
    for back in (1, 2, 3):
        d = today - timedelta(days=back)
        if load_daily(root, d) is not None:
            latest = d
            break
        try:
            fetch_daily(root, d)
            time.sleep(REQUEST_INTERVAL)
            latest = d
            break
        except NotFound:
            continue
    if latest is None:
        raise RuntimeError("最新の日別データを取得できませんでした")

    # 2. 月間の2期間ぶん（順位の変化のため、その前の30日間まで）を取得。無い日は飛ばす
    for back in range(MONTH_DAYS * 2 + 1):
        d = latest - timedelta(days=back)
        if load_daily(root, d) is None:
            try:
                fetch_daily(root, d)
                time.sleep(REQUEST_INTERVAL)
            except NotFound:
                print("データ未公開: %s" % d, file=sys.stderr)
    span = [latest - timedelta(days=i) for i in range(MONTH_DAYS * 2 + 1)]
    daily = {d: load_daily(root, d) for d in span}
    daily = {d: rows for d, rows in daily.items() if rows is not None}

    def avail(days):
        return [d for d in days if d in daily]

    week_days = avail(window(latest, WEEK_DAYS, 0))
    month_days = avail(window(latest, MONTH_DAYS, 0))

    # 3. 集計（今回と、1つ前の期間）
    periods = {"day": (1, 1), "week": (WEEK_DAYS, 7), "month": (MONTH_DAYS, 30)}
    cur, prev, has_prev = {}, {}, {}
    for kind, (n, _) in periods.items():
        cur[kind] = avail(window(latest, n, 0))
        pd = avail(window(latest, n, 1))
        has_prev[kind] = len(pd) >= max(1, int(n * 0.8))   # 比べる側が十分そろっているときだけ
        prev[kind] = pd if has_prev[kind] else []
    lists = {k: [{"t": t, "v": v} for t, v in sum_days(daily, cur[k])[:LIST_SIZES[k] + POOL_EXTRA]]
             for k in periods}
    lists["rising"] = build_rising(daily, latest)[:LIST_SIZES["rising"] + POOL_EXTRA]
    prev_lists = {k: ([{"t": t, "v": v} for t, v in sum_days(daily, prev[k])[:LIST_SIZES[k] + POOL_EXTRA]]
                      if prev[k] else [])
                  for k in periods}

    # 4. ジャンル判定。保存するのはカテゴリ名だけで、判定は毎回やり直す
    today_n = (today - EPOCH).days
    catc = load_category_cache(root)
    wanted = sorted({it["t"] for lst in list(lists.values()) + list(prev_lists.values()) for it in lst})
    todo = [t for t in wanted if t not in catc or today_n - catc[t][0] > CATEGORY_TTL_DAYS]
    if todo:
        fetched = fetch_categories(todo)
        for t in todo:
            cats = fetched.get(t)
            if cats is not None:
                catc[t] = (today_n, cats)
    failed = [t for t in wanted if t not in catc]
    if wanted and len(failed) / len(wanted) > MAX_UNCLASSIFIED:
        raise RuntimeError("カテゴリを取得できない記事が多すぎます(%d/%d)。更新を中止します"
                           % (len(failed), len(wanted)))
    verdict = {t: genre.classify(t, catc[t][1]) for t in wanted if t in catc}
    for t in failed:                      # カテゴリが取れなかった記事も、記事名で除外対象なら記録する
        v = genre.classify(t, [])
        if v["excluded"]:
            verdict[t] = v

    def finalize(lst, size):
        out = []
        for it in lst:
            v = verdict.get(it["t"])
            if v is None:         # カテゴリを確認できない記事は、成人向けでないと確認できるまで出さない
                continue
            if v["excluded"]:     # 成人向け／自殺・自傷の方法
                continue
            it = dict(it)
            it["g"] = list(v["tags"])
            out.append(it)
        return out[:size]

    result = {k: finalize(v, LIST_SIZES[k]) for k, v in lists.items()}
    for kind in periods:
        if not has_prev[kind]:
            continue
        prev_final = finalize(prev_lists[kind], LIST_SIZES[kind])
        before = {it["t"]: i + 1 for i, it in enumerate(prev_final)}
        # ジャンル内の順位も持たせる（絞り込み中の▲▼はジャンル内の移動で出すため）
        genre_before = {}
        for it in prev_final:
            for g in it["g"]:
                genre_before.setdefault(g, {})[it["t"]] = len(genre_before.setdefault(g, {})) + 1
        for it in result[kind]:
            it["o"] = before.get(it["t"])   # None = 1つ前の期間の圏外（昨日は1000位、週間・月間は1500位。NEW）
            # go: ジャンルごとの1つ前の期間のジャンル内順位。None = そのジャンルでは圏外（NEWと一致する）
            it["go"] = {g: genre_before.get(g, {}).get(it["t"]) for g in it["g"]}
    result["meta"] = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "latest": latest.isoformat(),
        "week": [min(week_days).isoformat(), max(week_days).isoformat()],
        "month": [min(month_days).isoformat(), max(month_days).isoformat()],
        "weekDays": len(week_days),
        "monthDays": len(month_days),
        "hasPrev": has_prev,
        "project": PROJECT,
        "sample": False,
    }
    os.makedirs(os.path.join(root, "data"), exist_ok=True)
    with open(os.path.join(root, "data", "latest.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, separators=(",", ":"))

    # 判定の理由（どのカテゴリ名に当たったか）と、除外した記事の理由を残す。サイトでは使わない
    shown = {it["t"] for k in periods for it in result[k]} | {it["t"] for it in result["rising"]}
    debug = {
        # mode: person=人物 / topic=人物以外、g: 付いたジャンルと根拠のカテゴリ、s: ジャンルごとの点数（付かなかったものも）
        "genres": {t: {"m": verdict[t]["mode"],
                       "g": {tag: cats[:3] for tag, cats in verdict[t]["reasons"].items()},
                       "s": verdict[t]["scores"]}
                   for t in sorted(shown) if t in verdict},
        "excluded": {t: verdict[t]["excluded_reasons"][:3] for t in sorted(verdict) if verdict[t]["excluded"]},
    }
    with open(os.path.join(root, "data", "genre_debug.json"), "w", encoding="utf-8") as f:
        json.dump(debug, f, ensure_ascii=False, indent=0, separators=(",", ":"))
    old_cache = os.path.join(root, "data", "genre_cache.json")   # 以前の判定結果の保存。もう使わない
    if os.path.exists(old_cache):
        os.remove(old_cache)

    # 5. 古い日別データを消し、カテゴリ情報の保存を整理する
    keep_from = latest - timedelta(days=KEEP_DAYS)
    all_titles = set()
    ddir = os.path.join(root, "data", "daily")
    for name in os.listdir(ddir):
        m = re.match(r"(\d{4})-(\d{2})-(\d{2})\.json$", name)
        if not m:
            continue
        d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if d < keep_from:
            os.remove(os.path.join(ddir, name))
        else:
            for t, _ in (load_daily(root, d) or []):
                all_titles.add(t)
    save_category_cache(root, catc, all_titles | set(wanted))
    print("更新しました: %s（%d件のカテゴリを新たに取得）" % (latest, len(todo)))
    return result


def explain_cli(title):
    """1件の記事について、取得したカテゴリと判定の理由を表示する。"""
    cats = fetch_categories([title.replace(" ", "_")])
    key = title.replace(" ", "_")
    if key not in cats and title not in cats:
        print("カテゴリを取得できませんでした: %s" % title)
        return 1
    print(genre.explain(title, cats.get(key, cats.get(title))))
    return 0


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--explain":
        sys.exit(explain_cli(" ".join(sys.argv[2:])))
    try:
        run()
    except Exception as e:
        print("エラー: %s" % e, file=sys.stderr)
        sys.exit(1)
