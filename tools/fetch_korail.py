# 코레일 "열차운임/시간표" 게시판에서 우리가 쓰는 시간표의 새 파일을 받아 tools/raw/에 저장하고 manifest를 갱신한다.
# 사용: 저장소 루트에서 python3 tools/fetch_korail.py   (변경 없으면 종료코드 0, 출력 'changed=0')
# 판단 기준: 게시글 등록일이 아니라 파일 경로(fileId). 코레일은 같은 글에 파일만 바꿔 올리기도 한다.
import json, re, sys, os, datetime as dt, urllib.request

BASE = 'https://www.korail.com'
LIST = BASE + '/com/userBoard.do?schBcid=ticketTable&mode=list&page=1&schStr=&bdCode=&Device=BH&Version=999999999'
HDR = {'User-Agent': 'Mozilla/5.0 (trainseat-info timetable checker; +https://trainseat-info.vercel.app)',
       'Referer': BASE + '/ticket/reserve/train-timeTable'}
MAN = 'tools/raw/manifest.json'

# 종류: (제목 정규식, 제외 정규식, 저장 파일 접두어)
KINDS = {
    'ktx': (r'^KTX\s*(열차)?\s*시간표', r'임시|운임', 'ktx_timetable_'),
    'daegyeong': (r'^대경선\s*(전동열차)?\s*시각표', r'임시|평일|휴일', 'daegyeong_'),
}
KST = dt.timezone(dt.timedelta(hours=9))


def get(url):
    req = urllib.request.Request(url, headers=HDR)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def from_date(title):
    m = re.search(r'(\d{4})\s*[.년]\s*(\d{1,2})\s*[.월]\s*(\d{1,2})', title)
    return dt.date(int(m[1]), int(m[2]), int(m[3])).isoformat() if m else None


def main():
    man = json.load(open(MAN, encoding='utf-8'))
    data = json.loads(get(LIST))
    if data.get('strResult') != 'SUCC' or not data.get('boardList'):
        sys.exit('목록 응답이 예상과 달라요: ' + str(data)[:300])
    today = dt.datetime.now(KST).date().isoformat()
    changes = []
    for kind, (inc, exc, prefix) in KINDS.items():
        have = man.setdefault(kind, [])
        # 이미 지난 버전 중 가장 최근 것보다 오래된 글은 볼 필요 없음
        past = [v['from'] for v in have if v['from'] <= today]
        floor = max(past) if past else '0000'
        for post in data['boardList']:
            t = re.sub(r'\s+', ' ', post['bdTitle']).strip()
            if not re.search(inc, t) or re.search(exc, t):
                continue
            f = from_date(t)
            files = [x for x in (post.get('fileId') or []) if x.lower().endswith('.xlsx')]
            if not f or not files or f < floor:
                continue
            fid = files[0]
            old = next((v for v in have if v['from'] == f), None)
            if old and old['fileId'] == fid:
                continue
            name = prefix + f.replace('-', '') + '.xlsx'
            blob = get(BASE + '/file/cubedata/COMMON/' + fid)
            if not blob.startswith(b'PK'):
                sys.exit(f'{t}: xlsx가 아닌 응답을 받았어요')
            open('tools/raw/' + name, 'wb').write(blob)
            entry = {'from': f, 'file': name, 'fileId': fid, 'title': t, 'regdt': post.get('regdt')}
            if old:
                have[have.index(old)] = entry
                changes.append(f'파일 교체: {t} ({old["fileId"]} → {fid})')
            else:
                have.append(entry)
                changes.append(f'새 시간표: {t} (등록 {post.get("regdt")})')
        have.sort(key=lambda v: v['from'])
    json.dump(man, open(MAN, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for c in changes:
        print('-', c)
    out = os.environ.get('GITHUB_OUTPUT')
    if out:
        with open(out, 'a', encoding='utf-8') as fh:
            fh.write(f'changed={1 if changes else 0}\n')
            fh.write('summary<<EOF\n' + '\n'.join('- ' + c for c in changes) + '\nEOF\n')
    print('changed=' + ('1' if changes else '0'))


if __name__ == '__main__':
    main()
