# 사용법: .env 가 있는 폴더에서  python test_subway.py
# .env 예) SEOUL_KEY=...  BUSAN_KEY=...   (TAGO_KEY는 이 테스트에 불필요)
# 결과: subway_test.json (키는 자동으로 가려짐). 이 파일만 올려주세요.
import json, os, sys, urllib.request, urllib.parse, datetime

def load_env(p='.env'):
    for l in open(p, encoding='utf-8'):
        l = l.strip()
        if l and not l.startswith('#') and '=' in l:
            k, v = l.split('=', 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"\''))
load_env()
SEOUL, BUSAN = os.environ.get('SEOUL_KEY', ''), os.environ.get('BUSAN_KEY', '')
out = {'ran_at': datetime.datetime.now().isoformat(), 'seoul': {}, 'busan': {}}

def get(url, keys):
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            body = r.read().decode('utf-8', 'replace')
    except Exception as e:
        body = 'ERROR: %r' % (e,)
    for k in keys:
        if k:
            body = body.replace(k, '***KEY***')
    return body

def parse(b):
    try: return json.loads(b)
    except Exception: return b[:1500]

# 1) 서울 실시간 도착: 역별
for st in ['서울', '용산', '영등포', '청량리', '수서', '광명']:
    url = 'http://swopenAPI.seoul.go.kr/api/subway/%s/json/realtimeStationArrival/0/30/%s' % (SEOUL, urllib.parse.quote(st))
    d = parse(get(url, [SEOUL]))
    rows = d.get('realtimeArrivalList', []) if isinstance(d, dict) else []
    out['seoul'][st] = {
        'status': (d.get('errorMessage') or d.get('RESULT') or d) if isinstance(d, dict) else d,
        'lines': sorted({r.get('subwayId', '') + ':' + r.get('trainLineNm', '') for r in rows}),
        'sample': rows[:3],
        'n': len(rows)}

# 2) 부산 시각표: scode 후보 3개 x 상/하행
now = datetime.datetime.now()
day = '1'
for sc in ['113', '112', '114']:
    for ud in ['0', '1']:
        q = urllib.parse.urlencode({'serviceKey': BUSAN, 'act': 'json', 'scode': sc, 'day': day, 'updown': ud, 'stime': '0600', 'etime': '0700', 'numOfRows': '5', 'pageNo': '1'}, quote_via=urllib.parse.quote)
        d = parse(get('https://apis.data.go.kr/B551542/trainTime?' + q, [BUSAN, urllib.parse.quote(BUSAN, safe='')]))
        out['busan']['scode%s_updown%s' % (sc, ud)] = d

json.dump(out, open('subway_test.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('완료: subway_test.json 생성')
for s, v in out['seoul'].items():
    print('서울', s, v['n'], '건', v['lines'][:6])
