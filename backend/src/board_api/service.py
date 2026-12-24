"""게시판 규칙 한곳: 입력 검증, 영상·발표자료, 비밀번호·관리자 확인, 발표회 진행, 응답 모양.

REST API(api.py)와 원격 MCP(mcp_server.py)가 같은 함수를 써서 규칙이 어긋나지 않게 한다.
"""

from __future__ import annotations

import hashlib
import hmac
import math
import os
import re
import secrets
from urllib.parse import parse_qs, urlparse

from . import db

PER_PAGE = 12
MAX_PER_PAGE = 100
# 관리자 토큰. 비어 있으면(로컬 개발) 관리자 기능이 꺼진다.
API_TOKEN = os.environ.get("BOARD_API_TOKEN", "")
PUBLIC_URL = (os.environ.get("BOARD_PUBLIC_URL") or "").rstrip("/")

FIELDS = [  # (키, 화면 이름, 최대 길이, 종류)
    ("title", "프로젝트 이름", 100, "text"),
    ("author", "저자", 50, "text"),
    ("description", "설명", 10_000, "multiline"),
    ("github_url", "GitHub 링크", 500, "url"),
    ("deploy_url", "배포 링크", 500, "url"),
    ("demo_url", "데모 영상", 500, "url"),
]
LABELS = {k: label for k, label, _, _ in FIELDS}
MAX_LEN = {k: n for k, _, n, _ in FIELDS}
MIN_PASSWORD = 4
SLIDES_MAX_BYTES = 3_000_000  # Vercel 함수 요청 본문 한도(4.5MB) 안쪽
DEFAULT_DURATION = 300  # 발표 1인당 5분


class ServiceError(Exception):
    """status: 403·404·422. messages: 사용자에게 그대로 보여 줄 한국어 문장들."""

    def __init__(self, status: int, *messages: str):
        super().__init__(" / ".join(messages))
        self.status = status
        self.messages = list(messages)


# ---------- 검증 ----------

def josa(word: str, pair: str) -> str:
    """받침이 있으면 pair[0](은·이·을), 없으면 pair[1](는·가·를)."""
    last = word[-1]
    has_final = "가" <= last <= "힣" and (ord(last) - 0xAC00) % 28 != 0
    return word + (pair[0] if has_final else pair[1])


def is_http_url(value: str) -> bool:
    u = urlparse(value)
    return u.scheme in ("http", "https") and bool(u.netloc) and " " not in value


def validate(data: dict, partial: bool = False) -> dict:
    """앞뒤 공백·줄바꿈(CRLF)을 정리하고 규칙을 확인한다. partial=True면 들어온 항목만 본다."""
    clean, errors = {}, []
    for field, label in LABELS.items():
        value = data.get(field)
        if value is None and partial:
            continue
        value = (value or "").replace("\r\n", "\n").strip()
        if not value:
            errors.append(f"{josa(label, '은는')} 필수입니다.")
            continue
        if len(value) > MAX_LEN[field]:
            errors.append(f"{josa(label, '이가')} 너무 깁니다. (최대 {MAX_LEN[field]}자)")
            continue
        if field.endswith("_url"):
            if not is_http_url(value):
                errors.append(f"{josa(label, '은는')} http(s)://로 시작하는 주소여야 합니다.")
                continue
            if field == "github_url" and urlparse(value).netloc.lower() not in ("github.com", "www.github.com"):
                errors.append("GitHub 링크는 github.com 주소여야 합니다.")
                continue
        clean[field] = value
    if "slides_url" in data and data["slides_url"] is not None:
        url = data["slides_url"].strip()
        if url and not is_http_url(url):
            errors.append("발표자료 링크는 http(s)://로 시작하는 주소여야 합니다.")
        elif len(url) > 500:
            errors.append("발표자료 링크가 너무 깁니다. (최대 500자)")
        else:
            clean["slides_url"] = url
    if errors:
        raise ServiceError(422, *errors)
    return clean


# ---------- 영상 ----------

def video_info(url: str) -> dict:
    """데모 영상 주소 → 클라이언트가 바로 쓰는 형태.

    kind: youtube·vimeo(iframe으로 임베드), file(.mp4/.webm을 video 태그로), link(그냥 링크)
    """
    u = urlparse(url)
    host = u.netloc.lower().removeprefix("www.").removeprefix("m.")
    vid = None
    if host == "youtu.be":
        vid = u.path.lstrip("/").split("/")[0]
    elif host in ("youtube.com", "youtube-nocookie.com"):
        if u.path == "/watch":
            vid = parse_qs(u.query).get("v", [""])[0]
        elif m := re.match(r"^/(embed|shorts|live)/([^/?#]+)", u.path):
            vid = m.group(2)
    if vid and re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
        return {"kind": "youtube", "embed_url": f"https://www.youtube-nocookie.com/embed/{vid}",
                "thumbnail_url": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"}
    if host == "vimeo.com" and (m := re.match(r"^/(\d+)", u.path)):
        return {"kind": "vimeo", "embed_url": f"https://player.vimeo.com/video/{m.group(1)}", "thumbnail_url": None}
    if u.scheme == "https" and re.search(r"\.(mp4|webm|ogg)$", u.path, re.I):
        return {"kind": "file", "embed_url": url, "thumbnail_url": None}
    return {"kind": "link", "embed_url": None, "thumbnail_url": None}


# ---------- 비밀번호·관리자 ----------

def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
    return f"{salt}${digest}"


def is_admin_token(token: str) -> bool:
    return bool(API_TOKEN) and bool(token) and hmac.compare_digest(token.encode(), API_TOKEN.encode())


def bearer_token(authorization: str | None) -> str:
    scheme, _, token = (authorization or "").partition(" ")
    return token.strip() if scheme.lower() == "bearer" else ""


def password_ok(post: dict, password: str) -> bool:
    if is_admin_token(password):
        return True
    stored = post.get("password_hash")
    if not stored or not password:
        return False
    salt, digest = stored.split("$", 1)
    attempt = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
    return hmac.compare_digest(attempt, digest)


def authorize(post: dict, password: str | None, admin: bool,
              hint: str = "글을 올릴 때 정한 비밀번호 또는 관리자 토큰이 필요합니다") -> None:
    if admin or password_ok(post, password or ""):
        return
    raise ServiceError(403, f"비밀번호가 맞지 않습니다. ({hint})")


# ---------- 응답 모양 ----------

def slides_info(post: dict, base: str) -> dict | None:
    """발표자료: file(올린 웹 슬라이드덱, 이 서버가 격리해서 보여 줌) 또는 link(외부 주소)."""
    if post.get("has_slides_file"):
        url = f"{base}/api/v1/posts/{post['id']}/slides"
        return {"kind": "file", "url": url, "embed_url": url}
    if post.get("slides_url"):
        return {"kind": "link", "url": post["slides_url"], "embed_url": slides_embed(post["slides_url"])}
    return None


def slides_embed(url: str) -> str:
    """Google Slides·Canva 공유 주소는 임베드 주소로 바꾼다. 나머지는 그대로(사이트가 막으면 새 창으로)."""
    u = urlparse(url)
    if u.netloc == "docs.google.com" and (m := re.match(r"^(/presentation/d/[^/]+)", u.path)):
        if "/d/e/" in u.path:
            return f"https://docs.google.com{u.path.replace('/pub', '/embed')}"
        return f"https://docs.google.com{m.group(1)}/embed"
    if u.netloc.endswith("canva.com") and "/view" in u.path and "embed" not in u.query:
        return url + ("&" if u.query else "?") + "embed"
    return url


def present(post: dict, base: str) -> dict:
    """DB 행 → API 응답. 비밀번호 해시는 빼고, 글 주소·영상·발표자료 정보를 붙인다."""
    out = {k: v for k, v in post.items() if k not in ("password_hash", "has_slides_file", "slides_html")}
    out["url"] = f"{base}/posts/{post['id']}"
    out["video"] = video_info(post["demo_url"])
    out["slides"] = slides_info(post, base)
    return out


def public_base(scheme: str, host: str) -> str:
    if PUBLIC_URL:
        return PUBLIC_URL
    local = host.split(":")[0] in ("127.0.0.1", "localhost", "[::1]", "10.0.2.2")
    return f"{scheme if local else 'https'}://{host}"


# ---------- 동작 (REST·MCP 공용) ----------

def list_posts(base: str, q: str = "", page: int = 1, per_page: int = PER_PAGE) -> dict:
    page = max(page, 1)
    per_page = min(max(per_page, 1), MAX_PER_PAGE)
    rows, total = db.list_posts(q.strip(), page, per_page)
    return {"posts": [present(r, base) for r in rows], "total": total, "page": page,
            "per_page": per_page, "pages": max(1, math.ceil(total / per_page)), "q": q}


def get_post(base: str, post_id: int, track_view: bool = False) -> dict:
    post = db.get_post(post_id, count_view=track_view)
    if post is None:
        raise ServiceError(404, "글을 찾을 수 없습니다.")
    return present(post, base)


def _post_with_secret(post_id: int) -> dict:
    post = db.get_post(post_id, with_secret=True)
    if post is None:
        raise ServiceError(404, "글을 찾을 수 없습니다.")
    return post


def create_post(base: str, data: dict, password: str | None, admin: bool) -> dict:
    clean = validate(data)
    password = password or ""
    if len(password) < MIN_PASSWORD and not admin:
        raise ServiceError(422, f"비밀번호는 {MIN_PASSWORD}자 이상이어야 합니다. (수정·삭제할 때 필요)")
    post_id = db.create_post(clean, hash_password(password) if password else None)
    return get_post(base, post_id)


def update_post(base: str, post_id: int, data: dict, password: str | None, admin: bool) -> dict:
    authorize(_post_with_secret(post_id), password, admin)
    clean = validate({k: v for k, v in data.items() if v is not None}, partial=True)
    if not clean:
        raise ServiceError(422, "수정할 항목이 없습니다.")
    db.update_post(post_id, clean)
    return get_post(base, post_id)


def check_password(post_id: int, password: str | None, admin: bool) -> None:
    authorize(_post_with_secret(post_id), password, admin)


def delete_post(post_id: int, password: str | None, admin: bool) -> None:
    authorize(_post_with_secret(post_id), password, admin)
    db.delete_post(post_id)


def add_comment(base: str, post_id: int, content: str, author: str) -> dict:
    content = (content or "").replace("\r\n", "\n").strip()
    if not content:
        raise ServiceError(422, "댓글 내용이 비어 있습니다.")
    if db.add_comment(post_id, (author or "").strip()[:30] or "익명", content[:2000]) is None:
        raise ServiceError(404, "글을 찾을 수 없습니다.")
    return get_post(base, post_id)


# ---------- 발표자료 ----------

def set_slides(base: str, post_id: int, password: str | None, admin: bool,
               html: str | None = None, url: str | None = None) -> dict:
    """웹 슬라이드덱 파일(html) 또는 링크(url) 하나를 건다. 둘 다 비우면 발표자료를 지운다."""
    authorize(_post_with_secret(post_id), password, admin)
    html = html if html and html.strip() else None
    url = (url or "").strip() or None
    if html and url:
        raise ServiceError(422, "발표자료는 파일과 링크 중 하나만 올릴 수 있습니다.")
    if html is not None:
        if len(html.encode("utf-8")) > SLIDES_MAX_BYTES:
            raise ServiceError(422, f"발표자료 파일이 너무 큽니다. (최대 {SLIDES_MAX_BYTES // 1_000_000}MB, 이미지는 외부 주소로 넣어 주세요)")
        if not re.search(r"<(html|body|section|div|svg|!doctype)", html[:20000], re.I):
            raise ServiceError(422, "발표자료 파일은 HTML 웹 슬라이드덱(.html)이어야 합니다.")
    if url is not None:
        validate({"slides_url": url}, partial=True)
    db.set_slides(post_id, html, url)
    return get_post(base, post_id)


def slides_html(post_id: int) -> str:
    row = db.get_slides(post_id)
    if row is None:
        raise ServiceError(404, "글을 찾을 수 없습니다.")
    if not row["slides_html"]:
        raise ServiceError(404, "올린 발표자료 파일이 없습니다.")
    return row["slides_html"]


# ---------- 발표회: 순서 섞기, 1인당 제한 시간, 다음 사람 ----------

def _shuffled(ids: list[int]) -> list[int]:
    ids = list(ids)
    secrets.SystemRandom().shuffle(ids)
    return ids


def _presentation_or_404(pres_id: int) -> dict:
    pres = db.get_presentation(pres_id)
    if pres is None:
        raise ServiceError(404, "발표회를 찾을 수 없습니다.")
    return pres


def present_presentation(pres: dict, base: str, with_posts: bool = True) -> dict:
    now = db.now_ts()
    ids = pres["post_ids"]
    started = pres["started_at"]
    status = "finished" if pres["finished"] else ("running" if started is not None else "ready")
    out = {
        "id": pres["id"], "title": pres["title"], "duration_sec": pres["duration_sec"],
        "current_index": pres["current_index"], "count": len(ids), "status": status,
        "started_at": started, "server_time": now,
        "remaining_sec": (pres["duration_sec"] - (now - started)) if status == "running" else None,
        "created_at": pres["created_at"], "url": f"{base}/present/{pres['id']}",
    }
    if with_posts:
        brief = db.posts_brief(ids)
        order = []
        for i, pid in enumerate(ids):
            p = brief.get(pid)
            if p is None:  # 발표회 뒤에 지워진 글
                order.append({"id": pid, "missing": True, "title": "(삭제된 글)", "author": "", "position": i})
                continue
            order.append({"id": pid, "position": i, "title": p["title"], "author": p["author"],
                          "description": p["description"], "github_url": p["github_url"],
                          "deploy_url": p["deploy_url"], "demo_url": p["demo_url"],
                          "url": f"{base}/posts/{pid}", "video": video_info(p["demo_url"]),
                          "slides": slides_info(p, base), "missing": False})
        out["order"] = order
    return out


def create_presentation(base: str, title: str, post_ids: list[int] | None, duration_sec: int | None,
                        password: str | None, admin: bool) -> dict:
    title = (title or "").strip()[:100] or "프로젝트 발표"
    duration = int(duration_sec or DEFAULT_DURATION)
    if not 60 <= duration <= 3600:
        raise ServiceError(422, "발표 시간은 1분에서 60분 사이여야 합니다.")
    password = password or ""
    if len(password) < MIN_PASSWORD and not admin:
        raise ServiceError(422, f"진행자 비밀번호는 {MIN_PASSWORD}자 이상이어야 합니다. (순서를 섞고 넘길 때 필요)")
    existing = db.all_post_ids()
    ids = existing if not post_ids else [i for i in dict.fromkeys(post_ids) if i in set(existing)]
    if not ids:
        raise ServiceError(422, "발표할 프로젝트를 하나 이상 골라 주세요.")
    pres_id = db.create_presentation(title, _shuffled(ids), duration, hash_password(password) if password else None)
    return present_presentation(_presentation_or_404(pres_id), base)


def get_presentation(base: str, pres_id: int) -> dict:
    return present_presentation(_presentation_or_404(pres_id), base)


def list_presentations(base: str) -> list[dict]:
    return [present_presentation(p, base, with_posts=False) for p in db.list_presentations()]


ACTIONS = ("check", "start", "next", "prev", "restart", "shuffle")


def control_presentation(base: str, pres_id: int, action: str, password: str | None, admin: bool,
                         expect_index: int | None = None) -> dict:
    """진행자 조작. start: 지금 사람 타이머 시작, next/prev: 다음·이전 사람(타이머 바로 시작),
    restart: 지금 사람 타이머 처음부터, shuffle: 아직 발표하지 않은 사람들 순서 섞기, check: 비밀번호 확인만."""
    pres = _presentation_or_404(pres_id)
    authorize(pres, password, admin, "발표회를 만들 때 정한 진행자 비밀번호가 필요합니다")
    if action not in ACTIONS:
        raise ServiceError(422, f"알 수 없는 동작입니다: {action}")
    ids, i, now = pres["post_ids"], pres["current_index"], db.now_ts()
    # 진행자 화면이 여러 개 열려 시간 종료 때 동시에 next를 보내도 한 사람만 넘어가게 한다.
    if expect_index is not None and (expect_index != i or pres["finished"]):
        return get_presentation(base, pres_id)
    running = pres["started_at"] is not None and not pres["finished"]
    if action == "start" or action == "restart":
        if pres["finished"]:
            raise ServiceError(422, "이미 끝난 발표회입니다.")
        db.update_presentation(pres_id, started_at=now)
    elif action == "next":
        if i + 1 >= len(ids):
            db.update_presentation(pres_id, finished=1, started_at=None)
        else:
            db.update_presentation(pres_id, current_index=i + 1, started_at=now, finished=0)
    elif action == "prev":
        if pres["finished"]:
            db.update_presentation(pres_id, finished=0, current_index=len(ids) - 1, started_at=now)
        elif i > 0:
            db.update_presentation(pres_id, current_index=i - 1, started_at=now)
    elif action == "shuffle":
        if pres["finished"]:
            raise ServiceError(422, "이미 끝난 발표회입니다.")
        # 시작 전이면 전체를, 진행 중이면 지금 사람 뒤의 순서만 섞는다(이미 한 사람은 그대로).
        keep = i + 1 if running or i > 0 else 0
        db.update_presentation(pres_id, post_ids=ids[:keep] + _shuffled(ids[keep:]))
    return get_presentation(base, pres_id)


def delete_presentation(pres_id: int, password: str | None, admin: bool) -> None:
    authorize(_presentation_or_404(pres_id), password, admin, "발표회를 만들 때 정한 진행자 비밀번호가 필요합니다")
    db.delete_presentation(pres_id)


def meta(base: str) -> dict:
    """클라이언트(웹·앱)가 폼과 안내를 그리는 데 쓰는 규칙."""
    return {
        "fields": [{"key": k, "label": label, "max_length": n, "kind": kind, "required": True}
                   for k, label, n, kind in FIELDS],
        "password_min_length": MIN_PASSWORD,
        "per_page": PER_PAGE,
        "embeddable_video": ["YouTube", "Vimeo", "https .mp4 / .webm / .ogg"],
        "slides": {"file": "HTML 웹 슬라이드덱(.html, reveal.js 등)", "max_bytes": SLIDES_MAX_BYTES,
                   "link": "Google Slides·Canva·웹 주소"},
        "presentation_default_duration_sec": DEFAULT_DURATION,
        "links": {"llms_txt": f"{base}/llms.txt", "agent_prompt": f"{base}/prompt.txt",
                  "mcp": f"{base}/mcp", "openapi": f"{base}/api/openapi.json", "docs": f"{base}/api/docs"},
        "agent_prompt": agent_prompt(base),
    }


AGENT_PROMPT = """이 프로젝트를 프로젝트 게시판({BASE})에 소개 글로 올려줘.

1. 먼저 {BASE}/llms.txt 를 읽고 거기 적힌 규칙과 순서를 따라.
2. 저장소·README·배포 설정에서 프로젝트 이름, 저자, GitHub 링크, 배포 링크를 찾아. 확인되지 않는 값은 지어내지 말고 나에게 물어봐.
3. 데모 영상이 없다고 멈추지 마. llms.txt의 "데모 영상이 없을 때" 순서대로 배포된 서비스를 네가 직접 녹화하거나, 내가 직접 조작하며 녹화할 수 있게 준비해 줘. 어느 방법으로 할지, 영상을 어디에 올릴지는 나에게 물어봐.
4. 설명은 README와 코드를 읽고 한국어 일반 텍스트로 써. 코드에 없는 기능이나 확인 안 된 수치는 쓰지 마.
5. 발표자료도 꼭 함께 올려. 발표회에서 이 슬라이드를 띄우고 5분 동안 발표해. 저장소에 있으면(slides.html, Google Slides 링크 등) 그걸 쓰고, 없으면 나에게 따로 만든 게 있는지 물어봐. 그것도 없으면 README와 코드를 바탕으로 5분 발표용 웹 슬라이드덱(HTML 한 파일, 6~8장)을 만들어 보여 주고 내 확인을 받은 뒤 올려. 링크(URL)든 HTML 파일이든 올릴 수 있어.
6. 게시하기 전에 6개 항목(프로젝트 이름, 저자, 배포 링크, GitHub, 데모 영상, 설명)과 발표자료를 보여 주고 내 확인을 받아. 게시한 뒤에는 글 주소와 비밀번호를 알려 줘.

게시판에는 원격 MCP 서버({BASE}/mcp)가 있어. MCP를 붙일 수 있는 에이전트라면 그걸 써도 돼.
Claude Code라면 플러그인을 쓰면 더 편해: /plugin marketplace add shain1912/board 다음 /plugin install showcase@showcase
"""


def agent_prompt(base: str) -> str:
    return AGENT_PROMPT.replace("{BASE}", base)
