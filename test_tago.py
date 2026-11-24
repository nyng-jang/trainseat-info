"""국토교통부 TAGO 열차정보 API 테스트: 도시코드 -> 역ID -> 차량종류 -> 서울→부산 열차 조회.

사용법 (키는 환경변수로):
  PowerShell:  $env:DATA_GO_KR_KEY="발급받은키"; python test_tago.py
  날짜를 바꾸려면:  python test_tago.py 20261128
결과는 화면에 출력되고 tago_test.json 에도 저장됨 (키는 저장 안 함)

오퍼레이션 이름은 활용신청 상세기능정보 화면(대문자 G로 시작)을 보고 맞춘 것.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://apis.data.go.kr/1613000/TrainInfo"
OPS = {
    "city": "GetCtyCodeList",
    "stations": "GetCtyAcctoTrainSttnList",
    "kinds": "GetVhcleKndList",
    "trains": "GetStrtpntAlocFndTrainInfo",
}
WANT = ["서울", "대전", "동대구", "부산"]
CITY_HINT = {"서울": "서울", "대전": "대전", "동대구": "대구", "부산": "부산"}


def key():
    k = os.environ.get("DATA_GO_KR_KEY", "").strip()
    if not k:
        sys.exit("환경변수 DATA_GO_KR_KEY 에 인증키를 넣어주세요.")
    return urllib.parse.quote(urllib.parse.unquote(k), safe="")


def call(k, op, **params):
    params.setdefault("_type", "json")
    q = urllib.parse.urlencode(params)
    url = f"{BASE}/{OPS[op]}?serviceKey={k}&{q}"
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            body = r.read().decode("utf-8")
            status = r.status
    except urllib.error.HTTPError as e:
        status, body = e.code, e.read().decode("utf-8", "replace")
    try:
        return status, json.loads(body)
    except ValueError:
        return status, body[:500]


def items(data):
    if not isinstance(data, dict):
        return []
    b = data.get("response", data).get("body", {})
    it = b.get("items")
    if isinstance(it, dict):
        it = it.get("item", [])
    if isinstance(it, dict):
        it = [it]
    return it or []


def main():
    k = key()
    date = sys.argv[1] if len(sys.argv) > 1 else "20261128"
    out = {}

    s, d = call(k, "city")
    print("== 도시코드", s)
    cities = items(d)
    if not cities:
        print("도시코드 조회 실패:", json.dumps(d, ensure_ascii=False)[:400])
        return
    out["cities"] = cities
    print(json.dumps(cities[:3], ensure_ascii=False))

    s, d = call(k, "kinds")
    print("\n== 차량종류", s)
    kinds = items(d)
    out["kinds"] = kinds
    for x in kinds:
        print(" ", json.dumps(x, ensure_ascii=False))

    ids = {}
    for name in WANT:
        city = next((c for c in cities if CITY_HINT[name] in str(c.get("cityname", ""))), None)
        if not city:
            print(f"! {name}: 도시코드를 못 찾음")
            continue
        s, d = call(k, "stations", cityCode=city["citycode"], numOfRows=300)
        for st in items(d):
            if st.get("nodename") == name:
                ids[name] = st
        print(f"역ID {name}:", json.dumps(ids.get(name), ensure_ascii=False))
    out["station_ids"] = ids

    if "서울" in ids and "부산" in ids:
        s, d = call(k, "trains", depPlaceId=ids["서울"]["nodeid"],
                    arrPlaceId=ids["부산"]["nodeid"], depPlandTime=date, numOfRows=200)
        rows = items(d)
        print(f"\n== 서울→부산 {date}  HTTP {s}  {len(rows)}건")
        if rows:
            print("필드:", list(rows[0].keys()))
            for r in rows[:4]:
                print(" ", json.dumps(r, ensure_ascii=False))
        else:
            print(json.dumps(d, ensure_ascii=False)[:400])
        out["trains"] = rows

    with open("tago_test.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("\ntago_test.json 저장 완료")


if __name__ == "__main__":
    main()
