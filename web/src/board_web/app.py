"""Web service showcase board: server-rendered pages + JSON API (used by the MCP server)."""

import hashlib
import hmac
import math
import os
import re
import secrets
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from fastapi import FastAPI, Form, Header, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from . import db

HERE = Path(__file__).parent
PER_PAGE = 12
# Admin/API token. When unset (local dev), API writes are open.
API_TOKEN = os.environ.get("BOARD_API_TOKEN", "")

FIELD_LABELS = {
    "title": "서비스 이름",
    "author": "저자",
    "description": "설명",
    "github_url": "GitHub 링크",
    "deploy_url": "배포 링크",
    "demo_url": "데모 영상",
}
MAX_LEN = {"title": 100, "author": 50, "description": 10_000,
           "github_url": 500, "deploy_url": 500, "demo_url": 500}

app = FastAPI(title="서비스 쇼케이스", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")
templates.env.filters["dt"] = lambda s: s.replace("T", " ")[:16] if s else ""
templates.env.filters["host"] = lambda u: u.split("://", 1)[-1].removeprefix("www.").rstrip("/")

_db_ready = False


@app.middleware("http")
async def ensure_db(request: Request, call_next):
    # Lazy schema init: works on serverless cold starts without relying on lifespan events.
    global _db_ready
    if not _db_ready:
        db.init_db()
        _db_ready = True
    return await call_next(request)


@app.middleware("http")
async def head_as_get(request: Request, call_next):
    # Link checkers (curl -I, uptime monitors) send HEAD; answer like GET without a body.
    if request.method != "HEAD":
        return await call_next(request)
    request.scope["method"] = "GET"
    response = await call_next(request)
    return Response(status_code=response.status_code, headers=dict(response.headers))


# ---------- validation ----------

def _is_http_url(value: str) -> bool:
    u = urlparse(value)
    return u.scheme in ("http", "https") and bool(u.netloc) and " " not in value


def _josa(word: str, pair: str) -> str:
    """Pick 은/는, 이/가 by whether the last Hangul syllable has a final consonant."""
    last = word[-1]
    has_final = "가" <= last <= "힣" and (ord(last) - 0xAC00) % 28 != 0
    return word + (pair[0] if has_final else pair[1])


def validate(data: dict, partial: bool = False) -> tuple[dict, list[str]]:
    """Trim and check showcase fields. partial=True only checks the fields that are present."""
    clean, errors = {}, []
    for field, label in FIELD_LABELS.items():
        value = data.get(field)
        if value is None and partial:
            continue
        value = (value or "").replace("\r\n", "\n").strip()
        if not value:
            errors.append(f"{_josa(label, '은는')} 필수입니다.")
            continue
        if len(value) > MAX_LEN[field]:
            errors.append(f"{_josa(label, '이가')} 너무 깁니다. (최대 {MAX_LEN[field]}자)")
            continue
        if field.endswith("_url"):
            if not _is_http_url(value):
                errors.append(f"{_josa(label, '은는')} http(s)://로 시작하는 주소여야 합니다.")
                continue
            if field == "github_url" and urlparse(value).netloc.lower() not in ("github.com", "www.github.com"):
                errors.append("GitHub 링크는 github.com 주소여야 합니다.")
                continue
        clean[field] = value
    return clean, errors


def video_embed(url: str) -> dict | None:
    """Turn a demo video URL into something safe to embed, or None to show it as a link."""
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
        return {"kind": "iframe", "src": f"https://www.youtube-nocookie.com/embed/{vid}"}
    if host == "vimeo.com" and (m := re.match(r"^/(\d+)", u.path)):
        return {"kind": "iframe", "src": f"https://player.vimeo.com/video/{m.group(1)}"}
    if u.scheme == "https" and re.search(r"\.(mp4|webm|ogg)$", u.path, re.I):
        return {"kind": "video", "src": url}
    return None


def youtube_thumb(url: str) -> str | None:
    e = video_embed(url)
    if e and "youtube-nocookie.com/embed/" in e["src"]:
        return f"https://i.ytimg.com/vi/{e['src'].rsplit('/', 1)[1]}/hqdefault.jpg"
    return None


def video_file(url: str) -> str | None:
    """mp4/webm 데모 영상이면 목록 카드에서 첫 장면을 보여 줄 주소."""
    e = video_embed(url)
    return e["src"] if e and e["kind"] == "video" else None


templates.env.globals["youtube_thumb"] = youtube_thumb
templates.env.globals["video_file"] = video_file


# ---------- 에이전트용 프롬프트 (목록·등록 화면의 복사 버튼, /prompt.txt) ----------

AGENT_PROMPT = """이 프로젝트를 서비스 쇼케이스 게시판({BASE})에 소개 글로 올려줘.

1. 먼저 {BASE}/llms.txt 를 읽고 거기 적힌 규칙과 순서를 따라.
2. 저장소·README·배포 설정에서 서비스 이름, 저자, GitHub 링크, 배포 링크를 찾아. 확인되지 않는 값은 지어내지 말고 나에게 물어봐.
3. 데모 영상이 없다고 멈추지 마. llms.txt의 "데모 영상이 없을 때" 순서대로 배포된 서비스를 네가 직접 녹화하거나, 내가 직접 조작하며 녹화할 수 있게 준비해 줘. 어느 방법으로 할지, 영상을 어디에 올릴지는 나에게 물어봐.
4. 설명은 README와 코드를 읽고 한국어 일반 텍스트로 써. 코드에 없는 기능이나 확인 안 된 수치는 쓰지 마.
5. 게시하기 전에 6개 항목(서비스 이름, 저자, 배포 링크, GitHub, 데모 영상, 설명)을 보여 주고 내 확인을 받아. 게시한 뒤에는 글 주소와 비밀번호를 알려 줘.

Claude Code라면 플러그인을 쓰면 더 편해: /plugin marketplace add shain1912/board 다음 /plugin install showcase@showcase
"""


def agent_prompt(request: Request) -> str:
    return AGENT_PROMPT.replace("{BASE}", _public_base(request))


templates.env.globals["agent_prompt"] = agent_prompt


@app.get("/prompt.txt")
def prompt_txt(request: Request):
    return Response(agent_prompt(request), media_type="text/plain; charset=utf-8",
                    headers={"Cache-Control": "public, max-age=300"})


# ---------- passwords / tokens ----------

def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
    return f"{salt}${digest}"


def is_admin(secret: str) -> bool:
    return bool(API_TOKEN) and hmac.compare_digest(secret.encode(), API_TOKEN.encode())


def check_password(post: dict, password: str) -> bool:
    if is_admin(password):
        return True
    stored = post.get("password_hash")
    if not stored or not password:
        return False
    salt, digest = stored.split("$", 1)
    attempt = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
    return hmac.compare_digest(attempt, digest)


def bearer_is_admin(authorization: str) -> bool:
    scheme, _, token = (authorization or "").partition(" ")
    return scheme.lower() == "bearer" and is_admin(token.strip())


def _post_or_404(post_id: int, **kw) -> dict:
    post = db.get_post(post_id, **kw)
    if post is None:
        raise HTTPException(404, "글을 찾을 수 없습니다.")
    return post


def _form_page(request: Request, post: dict | None, draft: dict, errors: list[str], status: int = 200):
    return templates.TemplateResponse(
        request, "form.html",
        {"post": post, "d": draft, "errors": errors, "labels": FIELD_LABELS}, status_code=status)


# ---------- llms.txt ----------

LLMS_TXT = (HERE / "llms.txt").read_text(encoding="utf-8")


def _public_base(request: Request) -> str:
    host = request.url.netloc
    local = host.split(":")[0] in ("127.0.0.1", "localhost", "[::1]")
    return f"{request.url.scheme if local else 'https'}://{host}"


@app.get("/llms.txt")
def llms_txt(request: Request):
    """LLM·에이전트용 사이트 안내(llmstxt.org 형식). 최근 소개된 서비스 목록을 덧붙인다."""
    base = _public_base(request)
    text = LLMS_TXT.replace("{BASE}", base)
    posts, total = db.list_posts("", 1, 30)
    lines = [f"## 최근 소개된 서비스 (전체 {total}개 중 최신 {len(posts)}개)", ""]
    if not posts:
        lines.append("아직 소개된 서비스가 없습니다.")
    for p in posts:
        summary = " ".join(p["description"].split())
        summary = summary[:120] + ("…" if len(summary) > 120 else "")
        title = p["title"].replace("[", "(").replace("]", ")")
        lines.append(f"- [{title}]({base}/posts/{p['id']}): {p['author']} · {summary} 배포: {p['deploy_url']}")
    section = "\n".join(lines) + "\n\n"
    text = text.replace("## Optional", section + "## Optional", 1)
    return Response(text, media_type="text/plain; charset=utf-8",
                    headers={"Cache-Control": "public, max-age=300"})


# ---------- HTML pages ----------

@app.get("/")
def index(request: Request, q: str = "", page: int = 1):
    page = max(page, 1)
    posts, total = db.list_posts(q, page, PER_PAGE)
    return templates.TemplateResponse(request, "index.html", {
        "posts": posts, "total": total, "q": q, "page": page,
        "pages": max(1, math.ceil(total / PER_PAGE)),
    })


@app.get("/posts/new")
def new_post(request: Request):
    return _form_page(request, None, {}, [])


@app.post("/posts")
async def create_post(request: Request):
    form = dict(await request.form())
    if form.get("website"):  # honeypot: humans never see this field
        return RedirectResponse("/", status_code=303)
    clean, errors = validate(form)
    password = form.get("password", "")
    if len(password) < 4:
        errors.append("비밀번호는 4자 이상이어야 합니다. (수정·삭제할 때 필요)")
    if errors:
        return _form_page(request, None, form, errors, 400)
    post_id = db.create_post(clean, hash_password(password))
    return RedirectResponse(f"/posts/{post_id}", status_code=303)


@app.get("/posts/{post_id}")
def show_post(request: Request, post_id: int, error: str = ""):
    post = _post_or_404(post_id, count_view=not error)
    return templates.TemplateResponse(request, "post.html", {
        "post": post, "video": video_embed(post["demo_url"]),
        "error": "비밀번호가 맞지 않습니다." if error == "pw" else None,
    })


@app.get("/posts/{post_id}/edit")
def edit_post(request: Request, post_id: int):
    post = _post_or_404(post_id)
    return _form_page(request, post, post, [])


@app.post("/posts/{post_id}/edit")
async def update_post(request: Request, post_id: int):
    post = _post_or_404(post_id, with_secret=True)
    form = dict(await request.form())
    clean, errors = validate(form)
    if not check_password(post, form.get("password", "")):
        errors.insert(0, "비밀번호가 맞지 않습니다.")
    if errors:
        return _form_page(request, post, form, errors, 400)
    db.update_post(post_id, clean)
    return RedirectResponse(f"/posts/{post_id}", status_code=303)


@app.post("/posts/{post_id}/delete")
def remove_post(post_id: int, password: str = Form("")):
    post = _post_or_404(post_id, with_secret=True)
    if not check_password(post, password):
        return RedirectResponse(f"/posts/{post_id}?error=pw#delete", status_code=303)
    db.delete_post(post_id)
    return RedirectResponse("/", status_code=303)


@app.post("/posts/{post_id}/comments")
def comment(post_id: int, content: str = Form(""), author: str = Form(""), website: str = Form("")):
    if content.strip() and not website:
        if db.add_comment(post_id, author.strip()[:30] or "익명", content.strip()[:2000]) is None:
            raise HTTPException(404, "글을 찾을 수 없습니다.")
    return RedirectResponse(f"/posts/{post_id}#comments", status_code=303)


# ---------- JSON API ----------
# Reads are public. Writes work like the web form: each post has its own password
# (required on create, checked on update/delete). A Bearer admin token bypasses the password.

class PostIn(BaseModel):
    title: str
    author: str
    description: str
    github_url: str
    deploy_url: str
    demo_url: str
    password: str | None = None


class PostPatch(BaseModel):
    title: str | None = None
    author: str | None = None
    description: str | None = None
    github_url: str | None = None
    deploy_url: str | None = None
    demo_url: str | None = None
    password: str | None = None


class CommentIn(BaseModel):
    content: str
    author: str = "익명"


def _check(data: dict, partial: bool = False) -> dict:
    clean, errors = validate(data, partial)
    if errors:
        raise HTTPException(422, errors)
    return clean


def _authorize(post: dict, authorization: str, password: str | None) -> None:
    if bearer_is_admin(authorization) or check_password(post, password or ""):
        return
    raise HTTPException(403, "비밀번호가 맞지 않습니다. (글 작성 때 정한 비밀번호 또는 관리자 토큰 필요)")


@app.get("/api/posts")
def api_list(q: str = "", page: int = 1, per_page: int = PER_PAGE):
    page = max(page, 1)
    posts, total = db.list_posts(q, page, min(max(per_page, 1), 100))
    return {"total": total, "page": page, "posts": posts}


@app.get("/api/posts/{post_id}")
def api_get(post_id: int):
    return _post_or_404(post_id)


@app.post("/api/posts", status_code=201)
def api_create(body: PostIn, authorization: str = Header("")):
    data = body.model_dump()
    password = data.pop("password") or ""
    clean = _check(data)
    if len(password) < 4 and not bearer_is_admin(authorization):
        raise HTTPException(422, ["비밀번호는 4자 이상이어야 합니다. (수정·삭제할 때 필요)"])
    return _post_or_404(db.create_post(clean, hash_password(password) if password else None))


@app.patch("/api/posts/{post_id}")
def api_update(post_id: int, body: PostPatch, authorization: str = Header("")):
    data = body.model_dump(exclude_none=True)
    password = data.pop("password", None)
    _authorize(_post_or_404(post_id, with_secret=True), authorization, password)
    clean = _check(data, partial=True)
    if not clean:
        raise HTTPException(422, ["수정할 항목이 없습니다."])
    db.update_post(post_id, clean)
    return _post_or_404(post_id)


@app.delete("/api/posts/{post_id}", status_code=204)
def api_delete(post_id: int, authorization: str = Header(""), x_post_password: str = Header("")):
    _authorize(_post_or_404(post_id, with_secret=True), authorization, x_post_password)
    db.delete_post(post_id)


@app.post("/api/posts/{post_id}/comments", status_code=201)
def api_comment(post_id: int, body: CommentIn):
    if not body.content.strip():
        raise HTTPException(422, ["댓글 내용이 비어 있습니다."])
    if db.add_comment(post_id, body.author.strip()[:30] or "익명", body.content.strip()[:2000]) is None:
        raise HTTPException(404, "post not found")
    return _post_or_404(post_id)
