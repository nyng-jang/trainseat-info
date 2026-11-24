"""열차별 정차역 시각 + 구간별 햇빛 방향 계산 (build_journeys.py 를 서버 함수용으로 옮긴 것).

계산식·상수는 build_journeys.py 와 동일하다. 달라진 점:
  - 역 좌표는 파일 대신 상수(국가철도공단 철도역 정보 20250711 CSV 값)
  - 12개 역 쌍 조회(순차, 약 3초. 동시 호출은 실패해서 쓰지 않음)
  - 결과를 index.html 이 읽는 형식으로 바로 만든다: {no, g, dir, stops:[[역,'HH:MM']], sun:[[구간,from,to,side]]}
  - 오류 메시지에 인증키(URL)가 섞이지 않도록 TagoError 로만 알린다
가정과 한계: 맑은 날 기준, 터널·산·건물 가림 무시, 역 사이 직선·시간 비례 보간.
"""
import datetime as dt
import json
import math
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://apis.data.go.kr/1613000/TrainInfo"
OP = "GetStrtpntAlocFndTrainInfo"
ROUTE = [("서울", "NAT010000"), ("대전", "NAT011668"), ("동대구", "NAT013271"), ("부산", "NAT014445")]
NAMES = [n for n, _ in ROUTE]
IDS = dict(ROUTE)
# 국가철도공단 철도역 정보(20250711) 위도좌표·경도좌표
COORDS = {
    "서울": (37.557863, 126.969468),
    "대전": (36.332269, 127.434183),
    "동대구": (35.879012, 128.626219),
    "부산": (35.115242, 129.042895),
}
KST = dt.timezone(dt.timedelta(hours=9))
STEP_MIN = 5
FRONT_BACK_DEG = 20


class TagoError(Exception):
    """TAGO 호출 실패. 메시지에 URL·키를 담지 않는다."""


def _quote_key(k):
    return urllib.parse.quote(urllib.parse.unquote(k.strip()), safe="")


def _items(data):
    b = (data.get("response") or {}).get("body") or {}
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
            with urllib.request.urlopen(url, timeout=8) as r:
                data = json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, ValueError, TimeoutError, OSError):
            raise TagoError("upstream request failed") from None
        items, total = _items(data)
        rows += items
        if not items or len(rows) >= total:
            return rows
        page += 1


def fetch_all_pairs(key, date):
    jobs = []
    for i in range(len(NAMES)):
        for j in range(i + 1, len(NAMES)):
            a, b = NAMES[i], NAMES[j]
            jobs += [(a, b), (b, a)]  # 하행, 상행
    # 동시에 12건을 보내면 실패해서(2026-11-24 로컬 확인) 순차 호출. 호출당 약 0.2초라 전체 3초 안팎.
    return {(a, b): fetch_pair(key, IDS[a], IDS[b], date) for a, b in jobs}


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


def analyze(tr, base_date):
    order = NAMES if tr["direction"] == "하행" else NAMES[::-1]
    stops = [(n, station_time(tr["stops"][n])) for n in order if n in tr["stops"]]
    if len(stops) < 2:
        return None
    out = {"g": tr["grade"], "dir": tr["direction"],
           "stops": [[n, fmt(t, base_date)] for n, t in stops], "sun": []}
    raw = []
    for (n1, t1), (n2, t2) in zip(stops, stops[1:]):
        c1, c2 = COORDS[n1], COORDS[n2]
        heading = bearing(c1[0], c1[1], c2[0], c2[1])
        total = (t2 - t1).total_seconds()
        if total <= 0:
            continue
        samples, t = [], t1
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
                    raw.append(cur)
                cur = {"segment": f"{n1}→{n2}", "from": t, "to": nxt, "side": side}
        if cur:
            raw.append(cur)
    out["sun"] = [[s["segment"], fmt(s["from"], base_date), fmt(s["to"], base_date), s["side"]] for s in raw]
    return out


def build_journeys(key, date, only_ktx=True):
    """date: 'YYYYMMDD'. 반환: index.html 의 D 와 같은 형식의 목록."""
    base_date = dt.datetime.strptime(date, "%Y%m%d").date()
    trains = build_trains(fetch_all_pairs(_quote_key(key), date))
    results = []
    for (direction, no), tr in sorted(trains.items(), key=lambda kv: min(
            station_time(s) for s in kv[1]["stops"].values())):
        if only_ktx and not tr["grade"].startswith("KTX"):
            continue
        r = analyze(tr, base_date)
        if r:
            results.append({"no": no, **r})
    return results
