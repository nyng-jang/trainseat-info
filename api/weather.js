// Vercel 서버리스 함수: GET /api/weather?lat=35.11&lon=129.04&at=2026-12-05T16:04
// 기상청 단기예보 조회서비스(VilageFcstInfoService_2.0, data.go.kr)로 도착역·도착 시각의 날씨와 우산 판단을 돌려줘요.
// 환경변수 KMA_KEY = data.go.kr '일반 인증키(Decoding)'. 키는 서버에서만 써요.
// 근거: 기상청41_단기예보 조회서비스 오픈API활용가이드(2610)
//  - 격자 변환: Lambert 정각원추 (Re 6371.00877, grid 5km, 표준위도 30/60, 기준 126E/38N, xo 210/5, yo 675/5, +1.5 후 정수)
//  - 단기예보 base_time 02·05·08·11·14·17·20·23시, 각 +10분 뒤 제공. 초단기예보 매시 30분 생성, +45분 뒤 제공, 6시간 예보
//  - PTY 0 없음 1 비 2 비/눈 3 눈 4 소나기 (초단기는 5 빗방울 6 빗방울눈날림 7 눈날림 추가). SKY 1 맑음 3 구름많음 4 흐림
const BASE = 'https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0';
const cache = new Map();

function toGrid(lat, lon) {
  const D = Math.PI / 180, re = 6371.00877 / 5, s1 = 30 * D, s2 = 60 * D, olon = 126 * D, olat = 38 * D;
  let sn = Math.tan(Math.PI * 0.25 + s2 * 0.5) / Math.tan(Math.PI * 0.25 + s1 * 0.5);
  sn = Math.log(Math.cos(s1) / Math.cos(s2)) / Math.log(sn);
  let sf = Math.tan(Math.PI * 0.25 + s1 * 0.5); sf = Math.pow(sf, sn) * Math.cos(s1) / sn;
  let ro = Math.tan(Math.PI * 0.25 + olat * 0.5); ro = re * sf / Math.pow(ro, sn);
  let ra = Math.tan(Math.PI * 0.25 + lat * D * 0.5); ra = re * sf / Math.pow(ra, sn);
  let th = lon * D - olon; if (th > Math.PI) th -= 2 * Math.PI; if (th < -Math.PI) th += 2 * Math.PI; th *= sn;
  return { nx: Math.floor(ra * Math.sin(th) + 210 / 5 + 1.5), ny: Math.floor(ro - ra * Math.cos(th) + 675 / 5 + 1.5) };
}
// KST 시각 도구 (서버는 UTC로 돌기 때문에 +9시간 기준으로 계산)
const kst = ms => { const d = new Date(ms + 9 * 3600e3); return { y: d.getUTCFullYear(), mo: d.getUTCMonth() + 1, d: d.getUTCDate(), h: d.getUTCHours(), mi: d.getUTCMinutes() }; };
const p2 = n => String(n).padStart(2, '0');
const ymd = k => `${k.y}${p2(k.mo)}${p2(k.d)}`;

function vilageBase(now) { // 가장 최근에 제공된 단기예보 발표
  for (let back = 0; back < 30; back++) {
    const k = kst(now - back * 3600e3);
    if ([2, 5, 8, 11, 14, 17, 20, 23].includes(k.h) && (back > 0 || k.mi >= 10)) return { date: ymd(k), time: p2(k.h) + '00' };
  }
}
function ultraBase(now) { // 가장 최근에 제공된 초단기예보 발표(HH30, HH:45 이후)
  const k = kst(now), use = k.mi >= 45 ? k : kst(now - 3600e3);
  return { date: ymd(use), time: p2(use.h) + '30' };
}
function pick(items, target) { // 목표 시각을 포함하는 예보 시각(정시) 중 가장 가까운 이전 값
  const t = kst(target), key = ymd(t) + p2(t.h) + '00', by = {};
  for (const it of items) (by[it.fcstDate + it.fcstTime] ||= {})[it.category] = it.fcstValue;
  const keys = Object.keys(by).sort();
  let hit = keys.filter(k => k <= key).pop();
  if (!hit || key > keys[keys.length - 1]) return null; // 예보 범위 밖
  return { fcst: hit, v: by[hit] };
}
function judge(v) {
  const pty = Number(v.PTY || 0), pop = v.POP != null ? Number(v.POP) : null;
  const rain = v.PCP ?? v.RN1;
  const wet = rain != null && !['강수없음', '0', '-', ''].includes(String(rain));
  const umbrella = pty > 0 || wet || (pop != null && pop >= 60) ? 'need' : pop != null && pop >= 30 ? 'maybe' : 'no';
  return { pty, pop, rain: wet ? String(rain) : null, sky: v.SKY != null ? Number(v.SKY) : null, temp: v.TMP ?? v.T1H ?? null, umbrella };
}

module.exports = async (req, res) => {
  const lat = Number(req.query.lat), lon = Number(req.query.lon), at = String(req.query.at || '');
  if (!(lat > 32 && lat < 39.5 && lon > 124 && lon < 132) || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(at)) return res.status(400).json({ error: 'bad params' });
  const key = process.env.KMA_KEY;
  if (!key) return res.status(500).json({ error: 'KMA_KEY not set' });
  const target = Date.parse(at + ':00+09:00'), now = Date.now(), { nx, ny } = toGrid(lat, lon);
  if (target < now - 3600e3) return res.status(200).json({ status: 'past', nx, ny });
  const ultra = target - now <= 5.5 * 3600e3;
  const base = ultra ? ultraBase(now) : vilageBase(now);
  const ck = `${ultra}|${base.date}${base.time}|${nx},${ny}`;
  try {
    let items = cache.get(ck);
    if (!items) {
      const url = `${BASE}/${ultra ? 'getUltraSrtFcst' : 'getVilageFcst'}?serviceKey=${encodeURIComponent(key)}&dataType=JSON&numOfRows=1000&pageNo=1&base_date=${base.date}&base_time=${base.time}&nx=${nx}&ny=${ny}`;
      const j = await (await fetch(url)).json();
      const code = j?.response?.header?.resultCode;
      if (code !== '00') return res.status(502).json({ error: 'kma', code, msg: j?.response?.header?.resultMsg });
      items = j.response.body.items.item || [];
      cache.set(ck, items);
    }
    const hit = pick(items, target);
    if (!hit) return res.status(200).json({ status: 'out_of_range', nx, ny, base: base.date + base.time });
    res.setHeader('Cache-Control', 's-maxage=600');
    res.status(200).json({ status: 'ok', kind: ultra ? '초단기예보' : '단기예보', base: base.date + base.time, fcst: hit.fcst, nx, ny, ...judge(hit.v) });
  } catch (e) {
    res.status(502).json({ error: 'upstream failed' });
  }
};
module.exports.toGrid = toGrid;
module.exports.judge = judge;
module.exports.pick = pick;
