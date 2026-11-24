// 서울 열린데이터광장 realtimeStationArrival 응답 -> 앱용 목록
// 규칙: barvlDt>0이면 (barvlDt - 수신 후 경과초), 0이면 arvlCd/arvlMsg2로 판단. 정거장 수 기반은 '예상'.
const PER_STOP = 120; // 정거장당 약 2분(추정값)
function parseRecv(s) { return new Date(s.replace(' ', 'T') + '+09:00').getTime(); }

function eta(row, now) {
  const age = Math.max(0, (now - parseRecv(row.recptnDt)) / 1000);
  const bar = Number(row.barvlDt) || 0, cd = String(row.arvlCd), msg = row.arvlMsg2 || '';
  if (bar > 0) return { sec: Math.max(0, bar - age), kind: 'exact' };
  if (['0', '1', '2'].includes(cd)) { // 진입/도착/출발: 오래 전 수신이면 이미 떠난 열차
    if (age > 180) return null;
    return { sec: 0, kind: 'exact' };
  }
  const m = msg.match(/\[(\d+)\]번째 전역/);
  if (m) return { sec: Math.max(0, Number(m[1]) * PER_STOP - age), kind: 'estimate' };
  if (cd === '3') return { sec: Math.max(0, 90 - age), kind: 'estimate' }; // 전역 출발
  if (cd === '4') return { sec: Math.max(0, 60 - age), kind: 'estimate' }; // 전역 진입
  if (cd === '5') return { sec: Math.max(0, 30 - age), kind: 'estimate' }; // 전역 도착
  return null;
}

function normalize(rows, now = Date.now()) {
  const best = new Map(); // 같은 열차 중복 제거: 최신 수신만
  for (const r of rows || []) {
    const k = [r.subwayId, r.updnLine, r.btrainNo, r.bstatnNm].join('|');
    if (!best.has(k) || parseRecv(r.recptnDt) > parseRecv(best.get(k).recptnDt)) best.set(k, r);
  }
  const out = [];
  for (const r of best.values()) {
    const e = eta(r, now);
    if (!e) continue;
    out.push({
      subwayId: r.subwayId, updn: r.updnLine, headTo: r.bstatnNm,
      label: r.trainLineNm, express: r.btrainSttus === '급행',
      etaSec: Math.round(e.sec), kind: e.kind, where: r.arvlMsg2,
      recvAt: r.recptnDt,
    });
  }
  return out.sort((a, b) => a.etaSec - b.etaSec);
}
module.exports = { normalize, eta };
