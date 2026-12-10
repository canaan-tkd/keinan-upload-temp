#!/usr/bin/env python3
"""올라간 인스타 게시물 하나를 지운다. 관장님이 지우라고 한 게시물에만 쓴다.

환경 변수: ACCOUNT(adult/kids/combat), MEDIA_ID
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from publish_ig import ACCOUNTS, GRAPH_FB, ApiError, call

acct = ACCOUNTS[os.environ["ACCOUNT"]]
token = os.environ.get(acct["secret"], "").strip()
media_id = os.environ["MEDIA_ID"].strip()
if not token or not media_id.isdigit():
    sys.exit("토큰 또는 MEDIA_ID 없음")
try:
    info = call("GET", f"{GRAPH_FB}/{media_id}", {"fields": "id,username,permalink", "access_token": token})
    if (info.get("username") or "").lower() != acct["username"]:
        sys.exit(f"[stop] 이 게시물은 @{info.get('username')} 것 — 지우지 않음")
    print(f"[found] {info.get('permalink')}")
    res = call("DELETE", f"{GRAPH_FB}/{media_id}", {"access_token": token})
    print(f"[deleted] {res}")
except ApiError as e:
    sys.exit(f"[fail] {str(e)[:500]}")
