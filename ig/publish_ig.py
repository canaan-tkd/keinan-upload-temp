#!/usr/bin/env python3
"""케이넌 태권도 인스타 릴스 자동 게시 (Instagram API, 통합 로그인 토큰).

ig/schedule.json 에서 게시 시간이 된 항목을 찾아 해당 계정에 릴스로 올린다.
- 영상은 이 저장소에 있는 파일을 Meta 서버로 직접 업로드한다(resumable upload).
- 토큰은 GitHub Secrets(IG_TOKEN_ADULT / IG_TOKEN_KIDS / IG_TOKEN_COMBAT)에서만 읽는다.
- 토큰의 계정 이름이 예상과 다르면 절대 올리지 않는다(잘못된 계정 게시 방지).
- 게시 시간보다 12시간 넘게 지난 항목은 올리지 않고 overdue_hold 로 둔다(밀린 영상 한꺼번에 올라가는 것 방지).
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API_VER = os.environ.get("IG_API_VERSION", "v25.0")
GRAPH_FB = f"https://graph.facebook.com/{API_VER}"
GRAPH_IG = f"https://graph.instagram.com/{API_VER}"
RUPLOAD = f"https://rupload.facebook.com/ig-api-upload/{API_VER}"
SCHEDULE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schedule.json")
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ACCOUNTS = {
    "adult": {"secret": "IG_TOKEN_ADULT", "username": "taekwon_fight", "ig_id": "17841448781802239"},
    "kids": {"secret": "IG_TOKEN_KIDS", "username": "canaan_tkd_kids", "ig_id": "17841414497392114",
             # 2026-12-27 관장이 taekwon_fight 와 canaan_tkd_kids 를 한 포트폴리오로 함께 연결했다. 초등부 토큰이 막히면 이 토큰을 쓴다.
             "fallback": "IG_TOKEN_ADULT"},
    "combat": {"secret": "IG_TOKEN_COMBAT", "username": "canaan_tkd_combat", "ig_id": "17841439790617583"},
}
MAX_ATTEMPTS = 3
STALE_HOURS = 12
MAX_PER_RUN = 3
DRY_RUN = os.environ.get("DRY_RUN") == "1"


class ApiError(Exception):
    pass


def now_utc():
    return dt.datetime.now(dt.timezone.utc)


def call(method, url, params=None, data=None, headers=None, timeout=120):
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    body = data
    if isinstance(data, dict):
        body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:500]
        raise ApiError(f"HTTP {e.code}: {detail}") from None


def who_am_i(token, ig_id):
    """토큰이 어느 계정 것인지 확인한다. (graph 주소, 계정 ID, 계정 이름)을 돌려준다.

    통합 로그인 토큰은 graph.facebook.com 에서, 예전 Instagram 로그인 토큰은
    graph.instagram.com 에서 동작하므로 차례로 시도한다.
    """
    first = None
    try:
        me = call("GET", f"{GRAPH_FB}/{ig_id}", {"fields": "username", "access_token": token})
        if me.get("username"):
            return GRAPH_FB, ig_id, me["username"]
    except ApiError as e:
        first = e
    try:
        me = call("GET", f"{GRAPH_IG}/me", {"fields": "user_id,username", "access_token": token})
        return GRAPH_IG, str(me.get("user_id") or me.get("id")), me.get("username", "")
    except ApiError as e:
        raise ApiError(f"facebook: {first} / instagram: {e}") from None


def identify(acct):
    """이 계정에 쓸 토큰을 고른다. (토큰, graph 주소, 계정 ID, 계정 이름, 비밀값 이름)을 돌려준다.

    자기 토큰을 먼저 쓰고, 안 되면 fallback 토큰을 쓴다. 계정 이름이 정확히 맞는 토큰만 고른다.
    """
    first = None
    for secret in (acct["secret"], acct.get("fallback")):
        token = os.environ.get(secret or "", "").strip()
        if not token:
            continue
        try:
            graph, uid, username = who_am_i(token, acct["ig_id"])
        except ApiError as e:
            first = first or e
            continue
        if username.lower() == acct["username"]:
            return token, graph, uid, username, secret
        first = first or ApiError(f"토큰 계정({username})이 예상({acct['username']})과 다름 — 게시 안 함")
    raise first or ApiError(f"{acct['secret']} 없음")


def publish_reel(GRAPH, token, user_id, video_path, caption, share_to_feed=True, audio=None, cover=None):
    size = os.path.getsize(video_path)
    # 1) 컨테이너 만들기 (resumable)
    fields = {
        "media_type": "REELS",
        "upload_type": "resumable",
        "caption": caption,
        "share_to_feed": "true" if share_to_feed else "false",
        "access_token": token,
    }
    if audio and audio.get("audio_id"):
        # 인스타 음악 붙이기: audio_volume = 음악 크기, video_volume = 영상 원래 소리 크기 (1~100)
        cfg = {"audio_id": str(audio["audio_id"])}
        for k in ("audio_volume", "video_volume"):
            if audio.get(k) is not None:
                cfg[k] = max(1, min(100, int(audio[k])))
        fields["audio_configuration"] = json.dumps(cfg)
        # 인스타 음악은 영상 주소(video_url)로 올릴 때만 붙는다. 직접 올리기(resumable)에서는
        # 오류 없이 음악만 빠진 채 게시됐다(2026-12-10 확인). 그래서 공개 저장소의 raw 주소를 넘긴다.
        repo = os.environ.get("GITHUB_REPOSITORY", "canaan-tkd/keinan-upload-temp")
        ref = os.environ.get("GITHUB_SHA", "main")
        rel = os.path.relpath(video_path, REPO_ROOT).replace(os.sep, "/")
        fields.pop("upload_type")
        fields["video_url"] = f"https://raw.githubusercontent.com/{repo}/{ref}/{urllib.parse.quote(rel)}"
    if cover:
        # 썸네일(표지): 공개 저장소에 올린 JPG 의 raw 주소를 넘긴다
        repo = os.environ.get("GITHUB_REPOSITORY", "canaan-tkd/keinan-upload-temp")
        ref = os.environ.get("GITHUB_SHA", "main")
        fields["cover_url"] = f"https://raw.githubusercontent.com/{repo}/{ref}/{urllib.parse.quote(cover)}"
    c = call("POST", f"{GRAPH}/{user_id}/media", data=fields)
    cid = c["id"]
    # 2) 영상 올리기 (video_url 방식이면 인스타가 직접 가져가므로 건너뛴다)
    if "video_url" not in fields:
        with open(video_path, "rb") as f:
            call("POST", f"{RUPLOAD}/{cid}", data=f.read(), headers={
                "Authorization": f"OAuth {token}",
                "offset": "0",
                "file_size": str(size),
            }, timeout=600)
    # 3) 처리 끝날 때까지 기다리기 (최대 10분)
    status = ""
    for _ in range(60):
        s = call("GET", f"{GRAPH}/{cid}", {"fields": "status_code,status", "access_token": token})
        status = s.get("status_code", "")
        if status == "FINISHED":
            break
        if status in ("ERROR", "EXPIRED"):
            raise ApiError(f"container {status}: {s.get('status', '')}")
        time.sleep(10)
    else:
        raise ApiError(f"container not ready (last status {status})")
    # 4) 게시
    p = call("POST", f"{GRAPH}/{user_id}/media_publish", data={"creation_id": cid, "access_token": token})
    media_id = p["id"]
    permalink = ""
    try:
        permalink = call("GET", f"{GRAPH}/{media_id}", {"fields": "permalink", "access_token": token}).get("permalink", "")
    except ApiError:
        pass
    return media_id, permalink


def check():
    """토큰만 확인한다(게시 없음). CHECK_ONLY=1 일 때 실행.

    토큰마다 세 계정 중 어느 계정을 읽을 수 있는지 모두 알려 준다.
    """
    bad = 0
    for name, acct in ACCOUNTS.items():
        token = os.environ.get(acct["secret"], "").strip()
        if not token:
            print(f"[none] {name}: {acct['secret']} 없음")
            continue
        can = []
        for other in ACCOUNTS.values():
            try:
                me = call("GET", f"{GRAPH_FB}/{other['ig_id']}", {"fields": "username", "access_token": token})
                if me.get("username"):
                    can.append(me["username"])
            except ApiError:
                pass
        try:
            tok, graph, uid, username, secret = identify(acct)
            # 게시 권한도 확인한다(읽기만 하는 요청, 게시 없음)
            lim = call("GET", f"{graph}/{uid}/content_publishing_limit", {"fields": "quota_usage", "access_token": tok})
            print(f"[ok] {name}: @{username} ({graph.split('/')[2]}, {secret}) / {acct['secret']}로 읽을 수 있는 계정: {can} / 게시 한도 조회: {lim.get('data')}")
        except ApiError as e:
            print(f"[fail] {name}: 읽을 수 있는 계정: {can} / {str(e)[:300]}")
            bad += 1
    sys.exit(1 if bad else 0)


def main():
    if os.environ.get("CHECK_ONLY") == "1":
        check()
    with open(SCHEDULE, encoding="utf-8") as f:
        sched = json.load(f)
    posts = sched.get("posts", [])
    now = now_utc()
    identity = {}
    errors = 0
    done = 0

    for post in posts:
        if post.get("status") != "scheduled":
            continue
        due = dt.datetime.fromisoformat(post["publish_at"])
        if due.tzinfo is None:
            raise SystemExit(f"{post['id']}: publish_at needs a UTC offset")
        if due > now:
            continue
        if now - due > dt.timedelta(hours=STALE_HOURS):
            post["status"] = "overdue_hold"
            post["note"] = f"{STALE_HOURS}시간 넘게 지나 올리지 않음 — 시간 다시 정해야 함"
            print(f"[hold] {post['id']} overdue")
            continue
        if done >= MAX_PER_RUN:
            break

        acct = ACCOUNTS.get(post.get("account"))
        if not acct:
            post["status"] = "error"
            post["note"] = f"알 수 없는 account: {post.get('account')}"
            errors += 1
            continue
        token = os.environ.get(acct["secret"], "").strip()
        if not token:
            print(f"[skip] {post['id']}: {acct['secret']} 없음 (아직 연결 전)")
            continue
        video = os.path.join(REPO_ROOT, post["video"])
        if not os.path.isfile(video):
            post["status"] = "error"
            post["note"] = f"영상 파일 없음: {post['video']}"
            errors += 1
            continue

        try:
            if post["account"] not in identity:
                identity[post["account"]] = identify(acct)
            token, graph, user_id, username, _ = identity[post["account"]]
            if username.lower() != acct["username"]:
                post["status"] = "error"
                post["note"] = f"토큰 계정({username})이 예상({acct['username']})과 다름 — 게시 안 함"
                errors += 1
                continue
            if DRY_RUN:
                print(f"[dry-run] would publish {post['id']} to @{username}")
                continue
            media_id, permalink = publish_reel(graph, token, user_id, video, post["caption"], post.get("share_to_feed", True), post.get("audio"), post.get("cover"))
            post["status"] = "published"
            post["published_at"] = now_utc().isoformat(timespec="seconds")
            post["media_id"] = media_id
            post["permalink"] = permalink
            post.pop("note", None)
            done += 1
            print(f"[ok] {post['id']} -> @{username} {permalink}")
        except (ApiError, KeyError, OSError) as e:
            post["attempts"] = post.get("attempts", 0) + 1
            post["note"] = str(e)[:300]
            if post["attempts"] >= MAX_ATTEMPTS:
                post["status"] = "error"
            errors += 1
            print(f"[fail] {post['id']}: {post['note']}")

    with open(SCHEDULE, "w", encoding="utf-8") as f:
        json.dump(sched, f, ensure_ascii=False, indent=2)
        f.write("\n")
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
