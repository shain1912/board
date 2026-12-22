"""게시판 규칙 한곳: 입력 검증, 영상 임베드 계산, 비밀번호·관리자 확인, 응답 모양.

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
    ("title", "서비스 이름", 100, "text"),
    ("author", "저자", 50, "text"),
    ("description", "설명", 10_000, "multiline"),
    ("github_url", "GitHub 링크", 500, "url"),
    ("deploy_url", "배포 링크", 500, "url"),
    ("demo_url", "데모 영상", 500, "url"),
]
LABELS = {k: label for k, label, _, _ in FIELDS}
MAX_LEN = {k: n for k, _, n, _ in FIELDS}
MIN_PASSWORD = 4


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


def authorize(post: dict, password: str | None, admin: bool) -> None:
    if admin or password_ok(post, password or ""):
        return
    raise ServiceError(403, "비밀번호가 맞지 않습니다. (글을 올릴 때 정한 비밀번호 또는 관리자 토큰이 필요합니다)")


# ---------- 응답 모양 ----------

def present(post: dict, base: str) -> dict:
    """DB 행 → API 응답. 비밀번호 해시는 빼고, 글 주소와 영상 정보를 붙인다."""
    out = {k: v for k, v in post.items() if k != "password_hash"}
    out["url"] = f"{base}/posts/{post['id']}"
    out["video"] = video_info(post["demo_url"])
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


def meta(base: str) -> dict:
    """클라이언트(웹·앱)가 폼과 안내를 그리는 데 쓰는 규칙."""
    return {
        "fields": [{"key": k, "label": label, "max_length": n, "kind": kind, "required": True}
                   for k, label, n, kind in FIELDS],
        "password_min_length": MIN_PASSWORD,
        "per_page": PER_PAGE,
        "embeddable_video": ["YouTube", "Vimeo", "https .mp4 / .webm / .ogg"],
        "links": {"llms_txt": f"{base}/llms.txt", "agent_prompt": f"{base}/prompt.txt",
                  "mcp": f"{base}/mcp", "openapi": f"{base}/api/openapi.json", "docs": f"{base}/api/docs"},
        "agent_prompt": agent_prompt(base),
    }


AGENT_PROMPT = """이 프로젝트를 서비스 쇼케이스 게시판({BASE})에 소개 글로 올려줘.

1. 먼저 {BASE}/llms.txt 를 읽고 거기 적힌 규칙과 순서를 따라.
2. 저장소·README·배포 설정에서 서비스 이름, 저자, GitHub 링크, 배포 링크를 찾아. 확인되지 않는 값은 지어내지 말고 나에게 물어봐.
3. 데모 영상이 없다고 멈추지 마. llms.txt의 "데모 영상이 없을 때" 순서대로 배포된 서비스를 네가 직접 녹화하거나, 내가 직접 조작하며 녹화할 수 있게 준비해 줘. 어느 방법으로 할지, 영상을 어디에 올릴지는 나에게 물어봐.
4. 설명은 README와 코드를 읽고 한국어 일반 텍스트로 써. 코드에 없는 기능이나 확인 안 된 수치는 쓰지 마.
5. 게시하기 전에 6개 항목(서비스 이름, 저자, 배포 링크, GitHub, 데모 영상, 설명)을 보여 주고 내 확인을 받아. 게시한 뒤에는 글 주소와 비밀번호를 알려 줘.

게시판에는 원격 MCP 서버({BASE}/mcp)가 있어. MCP를 붙일 수 있는 에이전트라면 그걸 써도 돼.
Claude Code라면 플러그인을 쓰면 더 편해: /plugin marketplace add shain1912/board 다음 /plugin install showcase@showcase
"""


def agent_prompt(base: str) -> str:
    return AGENT_PROMPT.replace("{BASE}", base)
