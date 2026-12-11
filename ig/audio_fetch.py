#!/usr/bin/env python3
"""인스타 음악 미리 듣기 파일 받기 (검토 페이지에서 볼륨을 들어 보며 맞추는 용도, 게시 없음).

환경 변수: ACCOUNT, QUERY, IDS(쉼표로 구분한 audio_id). 결과는 preview/<audio_id>.mp4 (앞 60초, 작은 검은 화면 + 소리).
"""
import json, os, subprocess, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from publish_ig import ACCOUNTS, GRAPH_FB, ApiError, call

acct = ACCOUNTS[os.environ.get("ACCOUNT", "adult")]
token = os.environ.get(acct["secret"], "").strip()
if not token:
    sys.exit(f"{acct['secret']} 없음")
want = [x.strip() for x in os.environ.get("IDS", "").split(",") if x.strip()]
os.makedirs("preview", exist_ok=True)
found = {}
for q in [x.strip() for x in os.environ.get("QUERY", "").split("|") if x.strip()]:
    try:
        res = call("GET", f"{GRAPH_FB}/ig_audio", {"audio_type": "music", "user_id": acct["ig_id"], "access_token": token, "search_query": q})
    except ApiError as e:
        print(f"[fail] {q}: {str(e)[:300]}"); continue
    for it in res.get("data") or res.get("audio") or []:
        if str(it.get("audio_id")) in want and it.get("download_url"):
            found[str(it["audio_id"])] = it
for aid in want:
    it = found.get(aid)
    if not it:
        print(f"[miss] {aid}"); continue
    raw = f"preview/{aid}.src"
    urllib.request.urlretrieve(it["download_url"], raw)
    out = f"preview/{aid}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=16x16:r=1", "-i", raw, "-t", "60", "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", out], check=True)
    os.remove(raw)
    print(f"[ok] {aid} {it.get('title')} — {it.get('display_artist')} {it.get('duration_in_ms')}ms")
