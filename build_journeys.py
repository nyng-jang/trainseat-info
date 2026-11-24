"""열차별 정차역 시각 + 구간별 햇빛 방향(진행방향 기준 좌/우) 계산.

필요한 것
  - 같은 폴더의 stations_mvp.json (fetch_stations.py 결과)
  - 환경변수 DATA_GO_KR_KEY (TAGO 열차정보 인증키)

사용법
  PowerShell:  $env:DATA_GO_KR_KEY="발급받은키"; python build_journeys.py 20261128
  (날짜 생략 시 20261128)  --all 을 붙이면 KTX 외 열차(새마을·무궁화 등)도 포함

동작
  1) 서울·대전·동대구·부산 사이 모든 역 쌍(상행·하행 12개)을 조회
  2) 같은 열차번호끼리 묶어 역별 시각을 만듦 (정차하지 않는 역은 빠짐)
  3) 역 사이 구간마다 5분 간격으로 태양 위치를 계산해 해가 드는 쪽을 구함
결과: journeys_<날짜>.json  (호출 12번 + 페이지 넘김, 일일 한도 10,000 대비 아주 작음)

가정과 한계 (결과 JSON의 assumptions 에도 기록됨)
  - 맑은 날 기준, 터널·산·건물 가림 무시
  - 역 사이는 직선으로 이동한다고 가정, 위치는 시간 비례로 보간
  - 좌석 알파벳 ↔ 진행방향 좌우 대응은 아직 검증 안 됨 (SEAT_MAP 참고)
"""
import datetime as dt
import json
import math
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://apis.data.go.kr/1613000/TrainInfo"
OP = "GetStrtpntAlocFndTrainInfo"
ROUTE = [("서울", "NAT010000"), ("대전", "NAT011668"), ("동대구", "NAT013271"), ("부산", "NAT014445")]
NAMES = [n for n, _ in ROUTE]
IDS = dict(ROUTE)
KST = dt.timezone(dt.timedelta(hours=9))

STEP_MIN = 5          # 태양 위치 계산 간격(분)
FRONT_BACK_DEG = 20   # 해가 진행방향 ±20° 안/뒤쪽이면 측면 창에는 약함
# 좌석 알파벳(A·B·C·D) -> 해가 드는 쪽. 검증 전 가정:
#   블로그 근거: 하행(서울→부산) 오전 A·B 그늘 => 하행에서 왼쪽 = C·D, 오른쪽 = A·B
#   알파벳은 차량에 고정이라 상행에서는 좌우가 뒤집힌다고 가정(블로그는 이 부분이 다르게 적혀 있어 확인 필요)
SEAT_MAP = {
    "하행": {"left": "CD", "right": "AB"},
    "상행": {"left": "AB", "right": "CD"},
}


# ---------- API ----------
def get_key():
    k = os.environ.get("DATA_GO_KR_KEY", "").strip()
    if not k:
        sys.exit("환경변수 DATA_GO_KR_KEY 에 인증키를 넣어주세요.")
    return urllib.parse.quote(urllib.parse.unquote(k), safe="")


def _items(data):
    b = data.get("response", {}).get("body", {})
    it = b.get("items")
    if isinstance(it, dict):
        it = it.get("item", [])
    if isinstance(it, dict):
        it = [it]
    return it or [], int(b.get("totalCount") or 0)


def fetch_pair(key, dep_id, arr_id, date):
    rows, page = [], 1
    while True:
        q = urllib.parse.urlencode({
            "_type": "json", "pageNo": page, "numOfRows": 300,
            "depPlaceId": dep_id, "arrPlaceId": arr_id, "depPlandTime": date,
        })
        url = f"{BASE}/{OP}?serviceKey={key}&{q}"
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, ValueError) as e:
            sys.exit(f"API 호출 실패: {e}")
        items, total = _items(data)
        rows += items
        if not items or len(rows) >= total:
            return rows
        page += 1


def fetch_all_pairs(key, date):
    pairs = {}
    for i in range(len(NAMES)):
        for j in range(i + 1, len(NAMES)):
            a, b = NAMES[i], NAMES[j]
            pairs[(a, b)] = fetch_pair(key, IDS[a], IDS[b], date)   # 하행
            pairs[(b, a)] = fetch_pair(key, IDS[b], IDS[a], date)   # 상행
            print(f"  {a}→{b} {len(pairs[(a, b)])}건, {b}→{a} {len(pairs[(b, a)])}건")
    return pairs


# ---------- 계산 ----------
def ptime(s):
    return dt.datetime.strptime(s, "%Y%m%d%H%M%S").replace(tzinfo=KST)


def bearing(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def sun_pos(lat, lon, t):
    """태양 고도·방위(북=0°, 동=90°). NOAA 근사식."""
    t = t.astimezone(dt.timezone.utc)
    d = (t - dt.datetime(2000, 1, 1, 12, tzinfo=dt.timezone.utc)).total_seconds() / 86400
    L = (280.460 + 0.9856474 * d) % 360
    g = math.radians((357.528 + 0.9856003 * d) % 360)
    lam = math.radians(L + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g))
    eps = math.radians(23.439 - 0.0000004 * d)
    ra = math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam))
    dec = math.asin(math.sin(eps) * math.sin(lam))
    gmst = (280.46061837 + 360.98564736629 * d) % 360
    H = math.radians((gmst + lon) % 360) - ra
    la = math.radians(lat)
    alt = math.asin(math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(H))
    az = math.atan2(-math.sin(H), math.tan(dec) * math.cos(la) - math.sin(la) * math.cos(H))
    return math.degrees(alt), (math.degrees(az) + 360) % 360


def classify(alt, rel):
    if alt <= 0:
        return "night"
    if abs(rel) < FRONT_BACK_DEG:
        return "front"
    if abs(rel) > 180 - FRONT_BACK_DEG:
        return "back"
    return "left" if rel < 0 else "right"


def build_trains(pairs):
    """(방향, 열차번호) 별로 역 시각을 모음. 반환: {key: {grade, direction, stops{역: {dep, arr}}}}"""
    trains = {}
    for (a, b), rows in pairs.items():
        direction = "하행" if NAMES.index(a) < NAMES.index(b) else "상행"
        for r in rows:
            k = (direction, r["trainno"])
            tr = trains.setdefault(k, {"grade": r["traingradename"], "direction": direction, "stops": {}})
            tr["stops"].setdefault(a, {})["dep"] = ptime(r["depplandtime"])
            tr["stops"].setdefault(b, {})["arr"] = ptime(r["arrplandtime"])
    return trains


def station_time(st):
    return st.get("dep") or st.get("arr")


def fmt(t, base_date):
    s = t.strftime("%H:%M")
    return s + "(익일)" if t.date() > base_date else s


def analyze(tr, coords, base_date):
    order = NAMES if tr["direction"] == "하행" else NAMES[::-1]
    stops = [(n, station_time(tr["stops"][n])) for n in order if n in tr["stops"]]
    if len(stops) < 2:
        return None
    out = {"trainno": None, "grade": tr["grade"], "direction": tr["direction"],
           "stops": [{"station": n, "time": fmt(t, base_date)} for n, t in stops], "sun": []}
    for (n1, t1), (n2, t2) in zip(stops, stops[1:]):
        c1, c2 = coords[n1], coords[n2]
        heading = bearing(c1[0], c1[1], c2[0], c2[1])
        total = (t2 - t1).total_seconds()
        if total <= 0:
            continue
        samples = []
        t = t1
        while t < t2:
            samples.append(t)
            t += dt.timedelta(minutes=STEP_MIN)
        samples.append(t2)
        cur = None
        for i, t in enumerate(samples[:-1]):
            nxt = samples[i + 1]
            mid = t + (nxt - t) / 2
            f = (mid - t1).total_seconds() / total
            lat = c1[0] + (c2[0] - c1[0]) * f
            lon = c1[1] + (c2[1] - c1[1]) * f
            alt, az = sun_pos(lat, lon, mid)
            rel = ((az - heading + 180) % 360) - 180
            side = classify(alt, rel)
            if cur and cur["side"] == side:
                cur["to"] = nxt
            else:
                if cur:
                    out["sun"].append(cur)
                cur = {"segment": f"{n1}→{n2}", "from": t, "to": nxt, "side": side,
                       "heading_deg": round(heading, 1)}
        if cur:
            out["sun"].append(cur)
    for s in out["sun"]:
        s["seats"] = SEAT_MAP[tr["direction"]].get(s["side"], "")
        s["from"], s["to"] = fmt(s["from"], base_date), fmt(s["to"], base_date)
    return out


def load_coords():
    p = "stations_mvp.json"
    if not os.path.exists(p):
        sys.exit("같은 폴더에 stations_mvp.json 이 필요해요 (fetch_stations.py 를 먼저 실행).")
    st = json.load(open(p, encoding="utf-8"))["stations"]
    missing = [n for n in NAMES if n not in st]
    if missing:
        sys.exit(f"stations_mvp.json 에 없는 역: {missing}")
    return {n: (st[n]["위도"], st[n]["경도"]) for n in NAMES}


def run(pairs, date, coords, only_ktx=True):
    base_date = dt.datetime.strptime(date, "%Y%m%d").date()
    trains = build_trains(pairs)
    results = []
    for (direction, no), tr in sorted(trains.items(), key=lambda kv: min(
            station_time(s) for s in kv[1]["stops"].values())):
        if only_ktx and not tr["grade"].startswith("KTX"):
            continue
        r = analyze(tr, coords, base_date)
        if r:
            r["trainno"] = no
            results.append(r)
    return results


def summarize(results, n=3):
    SIDE = {"left": "왼쪽", "right": "오른쪽", "front": "정면(약함)", "back": "뒤쪽(약함)", "night": "밤"}
    for r in [x for x in results if x["direction"] == "하행"][:n]:
        print(f"\n[{r['trainno']}] {r['grade']} 하행  " + " → ".join(f"{s['station']} {s['time']}" for s in r["stops"]))
        for s in r["sun"]:
            seats = f" ({s['seats']}석)" if s["seats"] else ""
            print(f"   {s['segment']} {s['from']}~{s['to']}  해: {SIDE[s['side']]}{seats}")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    date = args[0] if args else "20261128"
    only_ktx = "--all" not in sys.argv
    coords = load_coords()
    print(f"{date} 열차 조회 (12개 역 쌍)")
    pairs = fetch_all_pairs(get_key(), date)
    results = run(pairs, date, coords, only_ktx)
    out = {
        "date": date,
        "assumptions": {
            "weather": "맑은 날 기준",
            "path": "역 사이 직선·시간 비례 보간, 터널 무시",
            "seat_map": SEAT_MAP,
            "seat_map_verified": False,
            "front_back_deg": FRONT_BACK_DEG,
        },
        "trains": results,
    }
    fn = f"journeys_{date}.json"
    with open(fn, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"\n열차 {len(results)}편 계산 완료 -> {fn}")
    summarize(results)


if __name__ == "__main__":
    main()
