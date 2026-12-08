#!/usr/bin/env python3
"""인스타 토큰(60일짜리) 갱신 → GitHub Secrets 에 새 값 저장.

GH_PAT(이 저장소 Secrets 쓰기 권한)가 있어야 저장할 수 있다. 토큰 값은 로그에 절대 찍지 않는다.
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

NAMES = ["IG_TOKEN_ADULT", "IG_TOKEN_KIDS", "IG_TOKEN_COMBAT"]
REPO = os.environ.get("GITHUB_REPOSITORY", "canaan-tkd/keinan-upload-temp")


def refresh(token):
    url = "https://graph.instagram.com/refresh_access_token?" + urllib.parse.urlencode(
        {"grant_type": "ig_refresh_token", "access_token": token})
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.loads(r.read().decode())


def main():
    if not os.environ.get("GH_TOKEN"):
        print("GH_PAT 없음 — 갱신 건너뜀")
        return
    failed = 0
    for name in NAMES:
        token = os.environ.get(name, "").strip()
        if not token:
            print(f"[skip] {name} 없음")
            continue
        try:
            res = refresh(token)
            new = res["access_token"]
            print(f"::add-mask::{new}")
            subprocess.run(["gh", "secret", "set", name, "--repo", REPO, "--body", new],
                           check=True, capture_output=True)
            days = int(res.get("expires_in", 0)) // 86400
            print(f"[ok] {name} 갱신, 약 {days}일 유효")
        except (urllib.error.HTTPError, KeyError, subprocess.CalledProcessError) as e:
            failed += 1
            msg = e.read().decode(errors="replace")[:300] if isinstance(e, urllib.error.HTTPError) else type(e).__name__
            print(f"[fail] {name}: {msg}")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
