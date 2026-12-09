#!/usr/bin/env python3
"""인스타 음악 검색 (Instagram Audio API). 게시하지 않고 목록만 보여 준다.

환경 변수: ACCOUNT(adult/kids/combat), QUERY(검색어, 비우면 인기 음악), AUDIO_TYPE(music/original_sound)
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from publish_ig import ACCOUNTS, GRAPH_FB, ApiError, call

acct = ACCOUNTS[os.environ.get("ACCOUNT", "adult")]
token = os.environ.get(acct["secret"], "").strip()
if not token:
    sys.exit(f"{acct['secret']} 없음")
params = {"audio_type": os.environ.get("AUDIO_TYPE") or "music", "user_id": acct["ig_id"], "access_token": token}
q = (os.environ.get("QUERY") or "").strip()
if q:
    params["search_query"] = q
try:
    res = call("GET", f"{GRAPH_FB}/ig_audio", params)
except ApiError as e:
    sys.exit(f"[fail] {str(e)[:600]}")
items = res.get("data") or res.get("audio") or []
print(f"[ok] {len(items)}곡 (검색어: {q or '인기'})")
for it in items[:40]:
    row = {k: it.get(k) for k in ("audio_id", "title", "display_artist", "duration_in_ms", "is_ads_eligible", "on_platform_audio_preview_link")}
    print("AUDIO " + json.dumps(row, ensure_ascii=False))
if not items:
    print("RAW " + json.dumps({k: v for k, v in res.items() if k != "paging"}, ensure_ascii=False)[:800])
