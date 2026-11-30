# 기상청 단기예보 키 확인용. 사용: .env에 KMA_KEY=일반 인증키(Decoding) 넣고  python test_weather.py
# 결과: weather_test.json (키는 가려짐). 서울역 격자(60,127)로 초단기·단기 예보를 1번씩 불러와요.
import json, os, urllib.request, urllib.parse, urllib.error, datetime as dt
for l in open('.env', encoding='utf-8'):
    l = l.strip()
    if l and not l.startswith('#') and '=' in l:
        k, v = l.split('=', 1); os.environ.setdefault(k.strip(), v.strip().strip('"\''))
KEY = os.environ.get('KMA_KEY', '')
B = 'https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/'
now = dt.datetime.utcnow() + dt.timedelta(hours=9)
u = now if now.minute >= 45 else now - dt.timedelta(hours=1)
v = now - dt.timedelta(minutes=10)
while v.hour not in (2, 5, 8, 11, 14, 17, 20, 23): v -= dt.timedelta(hours=1)
calls = {'getUltraSrtFcst': (u.strftime('%Y%m%d'), u.strftime('%H') + '30'), 'getVilageFcst': (v.strftime('%Y%m%d'), v.strftime('%H') + '00')}
out = {}
for op, (d, t) in calls.items():
    q = urllib.parse.urlencode({'serviceKey': KEY, 'dataType': 'JSON', 'numOfRows': 20, 'pageNo': 1, 'base_date': d, 'base_time': t, 'nx': 60, 'ny': 127})
    try: body = urllib.request.urlopen(B + op + '?' + q, timeout=20).read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e: body = 'HTTP %s %s' % (e.code, e.read().decode('utf-8', 'replace')[:500])
    except Exception as e: body = repr(e)
    body = body.replace(KEY, '***KEY***').replace(urllib.parse.quote(KEY, safe=''), '***KEY***')
    try: out[op] = json.loads(body)
    except Exception: out[op] = body[:1500]
    print(op, d, t, str(out[op])[:160])
json.dump(out, open('weather_test.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
