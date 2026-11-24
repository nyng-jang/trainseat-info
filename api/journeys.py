"""Vercel 서버리스 함수: GET /api/journeys?date=YYYYMMDD
환경변수 TAGO_KEY 필요(서버에서만 사용). 날짜별 결과를 1시간 캐시한다."""
import json
import os
import re
import sys
import time
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(__file__))
from _journeys_core import TagoError, build_journeys  # noqa: E402

CACHE = {}  # date -> (저장 시각, 결과). 인스턴스 메모리라 보조 용도, 주 캐시는 Cache-Control(엣지)
TTL = 3600


class handler(BaseHTTPRequestHandler):
    def _send(self, code, body, cache=None):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        if cache:
            self.send_header("Cache-Control", cache)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        date = (parse_qs(urlparse(self.path).query).get("date") or [""])[0]
        if not re.fullmatch(r"20\d{6}", date):
            return self._send(400, {"error": "bad date"})
        key = os.environ.get("TAGO_KEY")
        if not key:
            return self._send(500, {"error": "TAGO_KEY not set"})
        hit = CACHE.get(date)
        if hit and time.time() - hit[0] < TTL:
            return self._send(200, hit[1], "public, s-maxage=3600, stale-while-revalidate=86400")
        try:
            trains = build_journeys(key, date)
        except ValueError:  # 존재하지 않는 날짜(예: 20261340)
            return self._send(400, {"error": "bad date"})
        except TagoError:
            return self._send(502, {"error": "upstream failed"})
        body = {"date": date, "trains": trains}
        if trains:  # 빈 결과(조회 범위 밖일 수 있음)는 오래 캐시하지 않는다
            CACHE[date] = (time.time(), body)
            return self._send(200, body, "public, s-maxage=3600, stale-while-revalidate=86400")
        self._send(200, body, "public, s-maxage=300")
