# 시간표 원본(tools/raw) -> 앱용 JSON(data/). 사용: 저장소 루트에서 python3 tools/build_timetables.py
# 출처: 코레일 열차운임/시간표(KTX 2026.11.1 기준, 대경선 2026.9.1), 코레일 철도역 CSV, 부산교통공사 운행정보 CSV(2026-07-22), 대구교통공사 열차시각 API
import openpyxl, json, csv, datetime as dt
U='tools/raw/'
def hms(v):
    if isinstance(v,dt.time): return v.hour*3600+v.minute*60+v.second
    if isinstance(v,dt.datetime): return v.hour*3600+v.minute*60+v.second
    if isinstance(v,(int,float)) and 0<v<1.5: return round(v*86400)
    return None
# ---- KTX 경부선
wb=openpyxl.load_workbook(U+'ktx_timetable_20261101.xlsx',read_only=True,data_only=True)
rows=list(wb['경부선'].iter_rows(values_only=True))
hdr=next(i for i,r in enumerate(rows) if r and '열차번호' in [str(x).strip() if x else '' for x in r])
H=[str(x).strip() if x else '' for x in rows[hdr]]
idx=[i for i,x in enumerate(H) if x=='열차번호']
trains=[]
for start,dirn in zip(idx,['하행','상행']):
    end=next((j for j in range(start+1,len(H)) if H[j].startswith('비고')),len(H))
    names=H[start+2:end]
    for r in rows[hdr+3:]:
        if not r or r[start] in (None,''): continue
        no=str(r[start]).strip()
        if not no.isdigit(): continue
        g=str(r[start+1]).strip(); days=str(r[end] or '').strip()
        stops=[]
        for k,n in enumerate(names):
            s=hms(r[start+2+k])
            if s: stops.append([n,s])
        # 자정 넘김
        for k in range(1,len(stops)):
            while stops[k][1]<stops[k-1][1]: stops[k][1]+=86400
        if len(stops)>=2: trains.append({'no':no.zfill(5),'g':g,'dir':dirn,'days':days,'stops':stops})
print('KTX trains',len(trains),{t['g'] for t in trains},{t['days'] for t in trains})
# ---- 역 좌표 (코레일 철도역 CSV) + 누락역 보충
b=open(U+'korail_stations_20250711.csv','rb').read()
try: txt=b.decode('utf-8-sig')
except: txt=b.decode('cp949')
C={r['역이름'].removesuffix('역'):(float(r['위도좌표']),float(r['경도좌표'])) for r in csv.DictReader(txt.splitlines())}
ALIAS={'김천구미':'김천(구미)','경주':'신경주'}
EXTRA={'김천구미':(36.1136,128.1806),'수서':(37.4876,127.1018),'동탄':(37.2001,127.0958),'평택지제':(36.9915,127.0856),'서대구':(35.8807,128.5394)}  # 코레일 CSV에 없거나(수서·동탄·평택지제·서대구) 좌표가 0인 역(김천(구미)): 공개 지도 기준 근사값(참고)
st={}
for n in sorted({s[0] for t in trains for s in t['stops']}):
    k=ALIAS.get(n,n)
    if k in C and C[k][0]>1 and C[k][1]>1: st[n]={'lat':C[k][0],'lon':C[k][1],'src':'korail'}
    elif n in EXTRA: st[n]={'lat':EXTRA[n][0],'lon':EXTRA[n][1],'src':'approx'}
    else: print('NO COORD',n)
json.dump({'_meta':{'source':'코레일 KTX 시간표(2026.11.1 기준) 경부선 시트','days':'매일/요일 문자열 그대로','time':'자정 기준 초, 익일은 86400 이상'},'stations':st,'trains':trains},open('data/ktx-gyeongbu.json','w'),ensure_ascii=False,separators=(',',':'))
# ---- 대경선 (동대구·서대구 출발)
wb=openpyxl.load_workbook(U+'daegyeong_20260901.xlsx',read_only=True,data_only=True)
out={}
for ws in wb.worksheets:
    day='weekday' if '평일' in ws.title else 'holiday'
    dirn='구미 방면' if '상' in ws.title else '경산 방면'
    rows=list(ws.iter_rows(values_only=True))
    dest=rows[2]
    for i,r in enumerate(rows):
        n=str(r[0] or '').strip()
        if n in ('동대구','서대구'):
            dep=rows[i+1] if i+1<len(rows) else r
            for c in range(1,len(r)):
                s=hms(dep[c]) or hms(r[c])
                if s: out.setdefault(n,{}).setdefault(dirn,{}).setdefault(day,[]).append([s//60,str(dest[c] or '').strip()])
for n in out:
    for d in out[n]:
        for k in out[n][d]: out[n][d][k].sort()
json.dump({'_meta':{'source':'코레일 대경선 전동열차 시각표(2026.9.1.부터)','note':'[분(0시=0), 종착역], 출발 기준'},'line':'대경선','stations':out},open('data/subway_daegyeong.json','w'),ensure_ascii=False,separators=(',',':'))
print({n:{d:{k:len(v) for k,v in x.items()} for d,x in o.items()} for n,o in out.items()})
# ---- 대구 1호선 동대구역 (대구교통공사 열차시각 Open API, 키 없음, 2026-11-30 조회 원본: tools/raw/daegu_dongdaegu.json)
import re
raw=json.load(open('tools/raw/daegu_dongdaegu.json'))
DAY={'WEEKDAY':'weekday','SAT':'sat','HOLIDAY':'holiday'}
dg={}
for k,(meth,sched) in raw.items():
    m,day=k.split('_');lab='설화명곡 방면' if m=='UP' else '하양 방면'
    lst=[]
    for tok in sched.split(','):
        mm=re.match(r'(\d+):(\d+)(?::\d+)?(?:\((.*)\))?',tok.strip())
        lst.append([int(mm[1])*60+int(mm[2])]+([mm[3]+'행'] if mm[3] else []))
    dg.setdefault(lab,{})[DAY[day]]=lst
json.dump({'_meta':{'source':'대구교통공사 열차시각 Open API (stationTime.php, STT_NM=동대구역, LINE_NO=1), 2026-11-30 조회','note':'상행=설화명곡 방면, 하행=하양 방면(종착 표기 있으면 그 역 행). 토요일 별도'},'line':'대구 1호선','stations':{'동대구':dg}},open('data/subway_daegu1.json','w'),ensure_ascii=False,separators=(',',':'))
print('daegu1',{k:{d:len(v) for d,v in x.items()} for k,x in dg.items()})
# ---- 부산 도시철도 (전국도시철도 운행정보 표준데이터 CSV, 2026-07-22): 부산역(1호선), 구포(3호선)
import glob
bf=U+'busan_metro_20260722.csv';b=open(bf,'rb').read()
try: txt=b.decode('utf-8-sig')
except: txt=b.decode('cp949')
BD={'평일':'weekday','토요일':'sat','일요일':'holiday','공휴일':'holiday'}
bs={}
for r in csv.DictReader(txt.splitlines()):
    names={x.split('-',1)[0]:x.split('-',1)[1] for x in r['운행구간정거장'].split('+')}
    dep={x.split('-',1)[0]:x.split('-',1)[1] for x in r['정거장출발시각'].split('+')}
    for code,nm in names.items():
        if nm in ('부산역','구포') and nm!=r['운행구간종점명']:
            t=dep.get(code,'');mm=re.match(r'(\d+):(\d+)',t)
            if not mm: continue
            st='부산' if nm=='부산역' else '구포'
            day=BD[r['요일구분']]
            lab=r['운행구간종점명']+'행'
            lst=bs.setdefault(st,{}).setdefault(r['노선명'].replace('부산 도시철도 ',''),{}).setdefault(day,[])
            e=[int(mm[1])*60+int(mm[2]),lab]
            if e not in lst: lst.append(e)
for st in bs:
    for ln in bs[st]:
        for d in bs[st][ln]: bs[st][ln][d].sort()
json.dump({'_meta':{'source':'부산교통공사 운행정보(전국도시철도 운행정보 표준데이터 CSV, 기준일 2026-07-22)','note':'[분, 종착역행], 출발 기준. 일요일·공휴일은 holiday로 합침'},'stations':bs},open('data/subway_busan.json','w'),ensure_ascii=False,separators=(',',':'))
print('busan',{s:{l:{d:len(v) for d,v in x.items()} for l,x in o.items()} for s,o in bs.items()})
