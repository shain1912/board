"""FastAPI board: server-rendered pages + JSON API (used by the MCP server)."""

import hashlib
import hmac
import math
import os
import secrets
from pathlib import Path

from fastapi import Depends, FastAPI, Form, Header, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from . import db

HERE = Path(__file__).parent
PER_PAGE = 15
# Admin/API token. When unset (local dev), API writes are open.
API_TOKEN = os.environ.get("BOARD_API_TOKEN", "")

app = FastAPI(title="게시판", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")
templates.env.filters["dt"] = lambda s: s.replace("T", " ")[:16] if s else ""

_db_ready = False


@app.middleware("http")
async def ensure_db(request: Request, call_next):
    # Lazy schema init: works on serverless cold starts without relying on lifespan events.
    global _db_ready
    if not _db_ready:
        db.init_db()
        _db_ready = True
    return await call_next(request)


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


def require_token(authorization: str = Header("")) -> None:
    if not API_TOKEN:
        return
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not is_admin(token.strip()):
        raise HTTPException(401, "invalid or missing API token", headers={"WWW-Authenticate": "Bearer"})


def _clean(s: str) -> str:
    return (s or "").strip()


def _post_or_404(post_id: int, **kw) -> dict:
    post = db.get_post(post_id, **kw)
    if post is None:
        raise HTTPException(404, "글을 찾을 수 없습니다.")
    return post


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
    return templates.TemplateResponse(request, "form.html", {"post": None, "error": None})


@app.post("/posts")
def create_post(
    request: Request,
    title: str = Form(""), content: str = Form(""), author: str = Form(""),
    password: str = Form(""), website: str = Form(""),
):
    if website:  # honeypot: humans never see this field
        return RedirectResponse("/", status_code=303)
    error = None
    if not _clean(title) or not _clean(content):
        error = "제목과 내용을 입력하세요."
    elif len(password) < 4:
        error = "비밀번호는 4자 이상이어야 합니다. (수정·삭제할 때 필요)"
    if error:
        draft = {"title": title, "content": content, "author": author}
        return templates.TemplateResponse(
            request, "form.html", {"post": None, "draft": draft, "error": error}, status_code=400)
    post_id = db.create_post(_clean(title)[:200], content.strip(), _clean(author)[:30] or "익명",
                             hash_password(password))
    return RedirectResponse(f"/posts/{post_id}", status_code=303)


@app.get("/posts/{post_id}")
def show_post(request: Request, post_id: int, error: str = ""):
    post = _post_or_404(post_id, count_view=not error)
    message = "비밀번호가 맞지 않습니다." if error == "pw" else None
    return templates.TemplateResponse(request, "post.html", {"post": post, "error": message})


@app.get("/posts/{post_id}/edit")
def edit_post(request: Request, post_id: int):
    return templates.TemplateResponse(request, "form.html", {"post": _post_or_404(post_id), "error": None})


@app.post("/posts/{post_id}/edit")
def update_post(request: Request, post_id: int,
                title: str = Form(""), content: str = Form(""), password: str = Form("")):
    post = _post_or_404(post_id, with_secret=True)
    error = None
    if not check_password(post, password):
        error = "비밀번호가 맞지 않습니다."
    elif not _clean(title) or not _clean(content):
        error = "제목과 내용을 입력하세요."
    if error:
        post.update(title=title, content=content)
        return templates.TemplateResponse(request, "form.html", {"post": post, "error": error}, status_code=400)
    db.update_post(post_id, _clean(title)[:200], content.strip())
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
    if _clean(content) and not website:
        if db.add_comment(post_id, _clean(author)[:30] or "익명", content.strip()[:2000]) is None:
            raise HTTPException(404, "글을 찾을 수 없습니다.")
    return RedirectResponse(f"/posts/{post_id}#comments", status_code=303)


# ---------- JSON API (reads public, writes need Bearer token) ----------

class PostIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    author: str = Field(default="익명", max_length=30)


class PostPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, min_length=1)


class CommentIn(BaseModel):
    content: str = Field(min_length=1, max_length=2000)
    author: str = Field(default="익명", max_length=30)


@app.get("/api/posts")
def api_list(q: str = "", page: int = 1, per_page: int = PER_PAGE):
    page = max(page, 1)
    posts, total = db.list_posts(q, page, min(max(per_page, 1), 100))
    return {"total": total, "page": page, "posts": posts}


@app.get("/api/posts/{post_id}")
def api_get(post_id: int):
    return _post_or_404(post_id)


@app.post("/api/posts", status_code=201, dependencies=[Depends(require_token)])
def api_create(body: PostIn):
    post_id = db.create_post(body.title.strip(), body.content.strip(), body.author.strip() or "익명")
    return _post_or_404(post_id)


@app.patch("/api/posts/{post_id}", dependencies=[Depends(require_token)])
def api_update(post_id: int, body: PostPatch):
    if not db.update_post(post_id, body.title, body.content):
        raise HTTPException(404, "post not found")
    return _post_or_404(post_id)


@app.delete("/api/posts/{post_id}", status_code=204, dependencies=[Depends(require_token)])
def api_delete(post_id: int):
    if not db.delete_post(post_id):
        raise HTTPException(404, "post not found")


@app.post("/api/posts/{post_id}/comments", status_code=201, dependencies=[Depends(require_token)])
def api_comment(post_id: int, body: CommentIn):
    if db.add_comment(post_id, body.author.strip() or "익명", body.content.strip()) is None:
        raise HTTPException(404, "post not found")
    return _post_or_404(post_id)
