#!/usr/bin/env python3
"""다음 게시 시간까지 기다린다(게시는 하지 않음).

GitHub 예약 실행은 몇 시간씩 건너뛰는 일이 많아 아침·점심·저녁 시간을 못 맞춘다(2026-12-27 확인).
그래서 예약 실행이 켜졌을 때 5시간 안에 올릴 영상이 있으면 그 시간까지 기다렸다가 게시 단계로 넘긴다.
이미 시간이 된 영상이 있거나 5시간 안에 올릴 것이 없으면 바로 넘어간다.
"""
import datetime as dt
import json
import os
import time

MAX_WAIT = 5 * 3600
HERE = os.path.dirname(os.path.abspath(__file__))


def seconds_to_wait(posts, now):
    due = [dt.datetime.fromisoformat(p["publish_at"]) for p in posts if p.get("status") == "scheduled"]
    left = [(d - now).total_seconds() for d in due]
    if not left or min(left) <= 0 or min(left) > MAX_WAIT:
        return 0
    return min(left) + 5


if __name__ == "__main__":
    with open(os.path.join(HERE, "schedule.json"), encoding="utf-8") as f:
        s = seconds_to_wait(json.load(f)["posts"], dt.datetime.now(dt.timezone.utc))
    print(f"{s / 60:.0f}분 기다림", flush=True)
    time.sleep(s)
