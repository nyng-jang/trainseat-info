# 기차 탑승 도우미 — 인수인계 (Claude.ai → Claude Code)
작성: 2026-11-24 · 소유자: 나영 · 모든 문서는 한국어로 답할 것

## 1. 목표 (사용자가 직접 확정한 범위. "여기까지야")
출발역·도착역·날짜(시간) 입력 → 열차 선택 → 좌석 클릭 → **그 좌석의 햇빛을 시각적으로 표시** + **도착역에서 지하철이 몇 분 뒤인지** 표시.
- 제외(관심 없음): 빠른 승/하차 호차 팁, 지하철 빠른 환승. 코드(`pPlat`, `reportSheet`)는 남겨뒀지만 TABS에서 빼서 미사용.
- 열린 질문: "도착 시간 입력"이 (a) 원하는 도착 시각으로 열차를 거르는 것인지 (b) 현재처럼 날짜 + 오전/오후 필터인지 — 사용자 답 아직 없음.

## 2. 사용자 지시 (계속 유효)
- 데모 버전: 없는 데이터는 **"임시값" 배지로 명확히 표시**, 실제 데이터가 있으면 실제 값을 쓴다.
- 신뢰도 배지: 확인됨 / 참고 / 예상 / 조사 중 (+ 데모용 임시값).
- 디자인: Dub 스타일 기반, 화면 단위 이동(스크롤 아닌 단계 이동), **가로 스크롤 금지**, 하단 고정 버튼 "새 여정 찾기" + "내 여정으로 등록하기".
- 위험하거나 불확실한 건 그냥 실행하지 말고 지적. 글자수/수치를 지어내지 말 것.
- API 키는 사용자가 직접 발급. **키를 채팅·깃에 올리지 않는다** (`.env` + Vercel 환경변수).

## 3. 현재 상태
### 프로토타입 `index.html` (단일 파일, 약 47KB)
- Claude 아티팩트로 게시됨: https://claude.ai/artifact/2Pf7rA1w213rW9d1W7YbNm (slug 0b42fe20-e4a2-426f-9f9d-40378444d80e)
- 해시 라우팅 `#journey → #train → #seat → #result`, 전역 상태 `S`, localStorage 키 `tbh3`, `tbh3r`, `tbh3c`.
- `TABS=[['sun','햇빛'],['subway','지하철']]`. 결과 화면(`rResult`)은 탭을 숨기고 `pSun(t)` + `pSubway(t)`를 한 패널에 이어 붙임.
- `pSubway`: "도착(HH:MM) 뒤 이만큼(`first.m-t.a`분) 지나면 ○호선 방면 HH:MM 열차" 표시, 역 안 도보 N분 가산. **지하철 데이터는 아직 코드 내 임시 `SUBWAY` 표** → 실제 데이터로 교체해야 함.
- 데이터: `data/journeys-20261128.json` — **2026-11-28 하루치**만 있음(TAGO 호출로 만든 열차·정차역·햇빛 계산용). 다른 날짜는 없음.

### 햇빛 계산
NOAA 태양 위치 + 구간별 진행 방위(bearing), 맑은 날 가정(날씨 API 없음). **미검증: 좌석 문자(A/B/C/D)의 좌/우 매핑**, 호차 방향.

### 서버 코드 (이번 세션 신규, 실서버 호출은 미검증)
- `api/subway.js` (Vercel 함수 `/api/subway?station=서울`, 30초 캐시, `SEOUL_KEY` 필요)
- `lib/seoul.js` (`normalize`): `barvlDt>0`이면 초 단위에서 `recptnDt` 경과분 차감 / `arvlCd` 0·1·2는 0초(3분 넘게 오래된 행은 폐기) / `[N]번째 전역`은 N×120초 **예상** / 같은 열차 중복은 최신만. 샘플로만 검증함.

## 4. API 현황 (실제 호출 결과 기준)
| 용도 | API | 상태 |
|---|---|---|
| 열차 목록·시각 | TAGO 열차정보 `https://apis.data.go.kr/1613000/TrainInfo` (`GetCtyCodeList`, `GetStrtpntAlocFndTrainInfo`, `GetCtyAcctoTrainSttnList`, `GetVhcleKndList`) | **검증됨**(사용자 PC에서 직접 호출). 정차역별 시각은 구간 12쌍 조회로 재구성, 309개 열차 |
| 서울 실시간 도착 | 서울 열린데이터광장 `http://swopenAPI.seoul.go.kr/api/subway/{KEY}/json/realtimeStationArrival/0/40/{역}` | **검증됨**(2026-11-24). 서울역=1·4호선·경의중앙·공항철도, 용산=1·경의중앙, 영등포=1, 청량리=1·경의중앙·경춘(ITX)·수인분당, 수서=3·GTX-A·수인분당, **광명=INFO-200 없음**. 하루 1,000회 제한 |
| 부산 시각표 | `https://apis.data.go.kr/B551542/trainTime` (15158990) | 포털 **미리보기는 성공**(응답 필드: scode,sname,line,trainno,arrtime "HH:MM:SS",dayType,updown,endcode). **개인 키로는 `NO_OPENAPI_SERVICE_ERROR`(코드 12)** — 키 반영 지연 또는 승인 문제로 추정. 사용자가 "부산은 일단 두자"고 함. 부산역 scode 113(추정), updown 0=다대포(endcode 95)/1=노포(134) 추정 |
| 대전 시각표 | CSV 15153569 → `data/subway_daejeon.json` | 변환 완료. 22개역, 평일/휴일(토요일 구분 없음 → 휴일로 처리). **상행=판암 방면, 하행=반석 방면**(판암은 하행만, 반석은 상행만 존재하는 것으로 확인). 일부 열차 뒤 "(판암)/(정부청사)"는 종착역 |
| 대구(동대구) | — | 시각표·실시간 **못 찾음(공백)**. KRIC 또는 수기 정리 필요 |
| 철도역 좌표 | 국가철도공단 15067652 / 코레일 역정보 CSV (사용자 업로드, 215행, 위도좌표·경도좌표) | 수서·광운대·옥수·왕십리·대곡·동탄·서대구 등은 **좌표 없음** |
| KORAIL 열차운행정보 15125762 | 사용자가 키 받음 | 정차역별 표가 "1일 전까지 실적"이라 미래 날짜엔 부적합 → **사용 안 함(사용자 pass)** |
| KRIC subwayTimetable | — | 접속 불가로 미검증 |
태양/날씨 API는 불필요.

## 5. 기차역 = 지하철역 대응 (1차 데모 대상)
시각표 소스가 확보된 곳: **서울역, 용산, 영등포, 청량리, 수서(서울 실시간) · 대전, 서대전네거리(대전 CSV)** · 부산(키 문제로 보류). 그 외(동대구·광주송정·수원·천안·평택 등)는 "지하철 정보 준비 중" 처리하거나 확장 대상. 이름만 같고 떨어진 역 주의: 서대전역(기차)↔서대전네거리역(도보 10~15분). 대응표는 정적 JSON으로 직접 만들 것(공공데이터에 직접 대응 데이터셋 없음).

## 6. 다음 할 일 (우선순위)
1. `index.html`의 임시 `SUBWAY`를 교체: 도착 시각이 지금 근처면 `/api/subway` 실시간, 먼 미래/비서울이면 시각표(대전 JSON 등), 소스가 없으면 "준비 중". 신뢰도 배지: 실시간 정확=확인됨, 정거장 수 환산=예상.
2. 기차역↔지하철역 대응표 JSON + 역 안 도보 시간(임시값 표시) 작성.
3. GitHub 저장소 + Vercel 배포, 환경변수 `SEOUL_KEY`(필요 시 `TAGO_KEY`, `BUSAN_KEY`). 서울 실제 호출·캐시 동작 확인.
4. 열차 데이터를 하루치 정적 JSON에서 TAGO 실시간 서버 함수로 전환(또는 날짜별 빌드).
5. 부산 키 복구 후 어댑터 추가(`scode=113` 확인), 대구 소스 조사.
6. 좌석 문자 좌/우 매핑 검증, "도착 시간 입력" 의미 확정.

## 7. 주의/알려진 문제
- 서울 `barvlDt=0`은 "지금 도착"이 아님 → 반드시 `arvlCd`/`arvlMsg2`와 함께 판단.
- 서울 API는 서울시 구간만(광명 등 제외), 수신 시각이 몇 분 지난 행이 섞임.
- 샌드박스(Claude.ai 작업 공간)는 외부 API 호출이 막혀 있었음 → 실제 호출 테스트는 사용자 PC(`python test_subway2.py` 등)에서 수행했음. Claude Code는 로컬에서 직접 호출해 검증할 수 있음.
- LangGraph 리포트 승인 그래프(`report_graph.py`)는 범위 축소로 **보류**(승/하차 시설 데이터를 빼서). 필요 없으면 무시.

## 8. 함께 보낼 파일
`HANDOFF.md`, `index.html`, `data/journeys-20261128.json`, `data/subway_daejeon.json`, `api/subway.js`, `lib/seoul.js`, `reports/기차 탑승 도우미 필수 API.md`, `env_template.txt`(→ `.env`), 테스트 스크립트(`test_subway2.py`, `test_busan.py`). 원본 CSV(대전 시각표, 코레일 역정보)와 사용자 PC의 `test_tago.py`, `build_journeys.py`도 같은 폴더에 둘 것.

## 9. 2026-11-30 업데이트 (Claude.ai에서 작업)
- **디자인**: 옅은 회색 배경 + 흰 카드, 앰버 강조, IBM Plex Sans KR + Geist Mono, 아이콘(인라인 SVG), 스켈레톤·툴팁·배너·뱃지.
- **열차 데이터**: TAGO 하루치 대신 `data/ktx-gyeongbu.json`(코레일 KTX 시간표 2026.11.1 기준, 경부선 21역 248편, 운행 요일 포함)을 브라우저에서 읽고, 날짜별 태양 위치(NOAA 근사)와 정차역 사이 방위로 햇빛을 **브라우저에서 계산**(`forDate`). `api/journeys.py`는 남겨뒀지만 화면은 더 이상 부르지 않음.
- **역 좌표**: 코레일 철도역 CSV. 김천(구미)은 CSV 위도가 0이라 근사값, 수서·동탄·평택지제·서대구는 CSV에 없어 근사값(화면에 표시).
- **입력**: 날짜(오늘~2주) + 출발 시각 → 그 시각 이후 열차부터 표시. 좌석 화면은 호차 선택 → 좌석표 → 좌석 순서.
- **좌석 좌우**: 코레일 좌석배치도 해석으로 하행 A·B=왼쪽 창으로 변경(`SEAT`). 탑승 검증 전이라 '참고' + 결과 화면 배너.
- **결과 화면**: 하늘 장면(작게 시작 → 3.2초 자동 재생 → 기차를 끌면 커지며 시각별 상세). 구간표·지하철 시간표는 접기(details).
- **지하철**: 서울권 5역은 `/api/subway` 실시간(도착 20분 전~5분 후에만), 대전 1호선·대경선·대구 1호선(동대구)·부산 1호선(부산)·3호선(구포)은 `data/` 시각표. `api/daegu.js`는 대구교통공사 열차시각 API(키 없음) 서버 함수 — 아직 화면에서 안 씀.
- **데이터 재생성**: `python3 tools/build_timetables.py` (원본은 `tools/raw/`). 대구 원본 `daegu_dongdaegu.json`은 브라우저 응답을 옮겨 적은 것이라 `api/daegu.js`로 다시 받아 대조 권장.

## 10. 시간표 자동 갱신 (2026-12-01)
- `.github/workflows/timetable.yml`: 매일 03:17 KST + 수동 실행. 코레일 게시판 목록 JSON(`/com/userBoard.do?schBcid=ticketTable&mode=list`)을 받아 KTX·대경선 글의 **fileId**가 바뀌면 xlsx를 받아 PR을 만든다. 실패하면 이슈.
- `tools/fetch_korail.py` → `tools/raw/manifest.json`(버전별 기준일·파일·fileId) 갱신. 운임표·임시·평일/휴일 분리 글은 제외.
- `tools/build_timetables.py`: 지금 적용 중인 버전 1개 + 미래 버전들만 `data/ktx-gyeongbu-YYYYMMDD.json`, `data/subway_daegyeong-YYYYMMDD.json`으로 만들고 목록을 `data/timetables.json`에 쓴다. 검사: 경부선 150편 이상, 이전 버전 대비 20% 넘게 줄면 실패, 좌표 모르는 역이 생기면 실패.
- 앱은 `timetables.json`을 읽고 탑승일 기준으로 버전을 고른다(`pickV`). 예전 경로 `data/ktx-gyeongbu.json`도 계속 만든다.
- 저장소 설정 필요: Settings → Actions → General → "Allow GitHub Actions to create and approve pull requests".

## 11. 안드로이드 앱 (2026-12-01)
- `mobile/`: Capacitor 8. **화면도 사이트에서 불러온다**(`capacitor.config.json`의 `server.url`). 그래서 index.html·data 수정은 머지·배포만 되면 앱에 바로 반영되고, APK 재설치는 네이티브(알림음·플러그인·권한)를 바꿀 때만 필요. 인터넷 없으면 화면이 안 뜬다. 플레이스토어 심사 땐 이 방식 재검토. `npm run sync` = ../index.html을 www/로 복사(예비용) + `cap sync android`. 데이터·API는 `https://trainseat-info.vercel.app`에서 받는다(`NATIVE`/`BASE` 상수, `vercel.json` CORS는 origin `https://localhost`만 허용).
- 알림: `@capacitor/local-notifications`. 알림음별 채널 `tbh_chime/bell/soft`(res/raw/*.wav). 알림 id 901 브리핑(출발 60분 전), 902 탑승(5분 전), 903 도착 깨우기. 여정 하나만 예약(같은 id 덮어씀).
- 캘린더: 자체 플러그인 `CalendarIntentPlugin.java`(ACTION_INSERT, 권한 없음).
- 빌드: `.github/workflows/android.yml` → main 반영 시 `android-latest` 릴리스에 `trainseat.apk`. 서명은 저장소의 공용 디버그 키(`debug-shared.keystore`, 비밀 아님). 플레이스토어용은 별도 릴리스 키를 Secret으로.

## 12. 창밖 볼거리 + 실시간 위치 안내 (2026-12-01)
- `data/route-osm.json`: OpenStreetMap으로 계산한 47개 역 구간(실제 경로 1km 간격, 터널, 강 교차·강변 구간+좌우). 다시 만들기: `tools/osm_route_builder.html`을 브라우저로 열고 시작 → 저장된 JSON으로 교체.
- 햇빛(`forDate`)은 이제 실제 선로 방향, 터널 안은 `tunnel`(햇빛 없음). 표시용으로 3분 미만 터널은 `compactPieces`가 앞 구간에 합침.
- `viewsFor/pViews`: 시간표 기준 예상 시각의 창밖 볼거리.
- 실시간 안내(`RIDE`, `startRide`): GPS를 이 여정 선로에 맞춰 km·속도 계산 → 강 도착 ~90초 전 알림, 위치로 계산한 지연(시간표상 그 지점 시각과 비교)으로 도착 예상·도착 깨우기. 신호 끊기면 직전 속도로 4분, 그 뒤는 시간표.
  - 웹: `navigator.geolocation` (화면 켜 둔 동안만). 앱: `@capacitor-community/background-geolocation` 포그라운드 서비스(상시 알림 표시, `useLegacyBridge: true`).
  - 위치는 기기 안에서만 사용, 전송 없음.
