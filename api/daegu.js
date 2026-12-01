// Vercel 서버리스 함수: GET /api/daegu?station=동대구&day=weekday|sat|holiday
// 대구교통공사 열차시각 Open API (인증키 없음)를 서버에서 불러와 앱 형식으로 돌려줘요.
// 주의: 역 이름은 "동대구역"처럼 '역'을 붙여야 응답이 와요. 파라미터는 LINE_NO(명세표의 LINE_CD는 빈 응답).
const BASE = 'https://www.dtro.or.kr/open_content_new/ko/OpenApi/stationTime.php';
const DAY = { weekday: 'WEEKDAY', sat: 'SAT', holiday: 'HOLIDAY' };
const LABEL = { UP: '설화명곡 방면', DOWN: '하양 방면' }; // 1호선 기준. 하행=하양 방면은 설화명곡역에 하행만 있는 것으로 추정
const cache = new Map(); // 시각표는 자주 바뀌지 않아 6시간 캐시

function parse(xml) {
  const sched = (xml.match(/<SCHEDULE>([^<]*)<\/SCHEDULE>/) || [])[1] || '';
  return sched.split(',').map(s => s.trim()).filter(Boolean).map(tok => {
    const m = tok.match(/^(\d+):(\d+)(?::\d+)?(?:\((.*)\))?$/);
    return m ? [Number(m[1]) * 60 + Number(m[2]), m[3] ? m[3] + '행' : null] : null;
  }).filter(Boolean);
}

module.exports = async (req, res) => {
  const name = String(req.query.station || '').replace(/역$/, '').trim();
  const day = DAY[req.query.day] ? req.query.day : 'weekday';
  const line = /^[1-3]$/.test(String(req.query.line || '1')) ? String(req.query.line || '1') : '1';
  if (!/^[가-힣]{1,12}$/.test(name)) return res.status(400).json({ error: 'bad station' });
  const key = `${name}|${line}|${day}`;
  const hit = cache.get(key);
  if (hit && Date.now() - hit.t < 6 * 3600e3) return res.status(200).json({ ...hit.v, cached: true });
  try {
    const out = {};
    for (const meth of ['UP', 'DOWN']) {
      const url = `${BASE}?STT_NM=${encodeURIComponent(name + '역')}&LINE_NO=${line}&SCHEDULE_METH=${meth}&SCHEDULE_TYPE=${DAY[day]}`;
      const xml = await (await fetch(url)).text();
      out[line === '1' ? LABEL[meth] : meth] = parse(xml);
    }
    const v = { station: name, line: `대구 ${line}호선`, day, trains: out, source: '대구교통공사 열차시각 Open API', fetchedAt: new Date().toISOString() };
    cache.set(key, { t: Date.now(), v });
    res.setHeader('Cache-Control', 's-maxage=3600');
    res.status(200).json(v);
  } catch (e) {
    res.status(502).json({ error: 'upstream failed' });
  }
};
