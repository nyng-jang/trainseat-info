// Vercel 서버리스 함수: GET /api/subway?station=서울
// 환경변수 SEOUL_KEY 필요. 키는 서버에서만 사용(브라우저에 노출 안 됨).
const { normalize } = require('../lib/seoul');
const cache = new Map(); // 하루 1,000회 제한 대비: 역별 30초 캐시
module.exports = async (req, res) => {
  const station = String(req.query.station || '').trim();
  if (!/^[가-힣A-Za-z0-9() ]{1,20}$/.test(station)) return res.status(400).json({ error: 'bad station' });
  const hit = cache.get(station);
  if (hit && Date.now() - hit.t < 30000) return res.status(200).json({ ...hit.v, cached: true });
  const key = process.env.SEOUL_KEY;
  if (!key) return res.status(500).json({ error: 'SEOUL_KEY not set' });
  try {
    const url = `http://swopenAPI.seoul.go.kr/api/subway/${encodeURIComponent(key)}/json/realtimeStationArrival/0/40/${encodeURIComponent(station)}`;
    const j = await (await fetch(url)).json();
    const code = (j.status && j.code) || (j.RESULT && j.RESULT.CODE) || '';
    const v = { station, status: j.code || j.errorMessage?.code || code, trains: normalize(j.realtimeArrivalList || []), fetchedAt: new Date().toISOString() };
    cache.set(station, { t: Date.now(), v });
    res.setHeader('Cache-Control', 's-maxage=20');
    res.status(200).json(v);
  } catch (e) { res.status(502).json({ error: 'upstream failed' }); }
};
