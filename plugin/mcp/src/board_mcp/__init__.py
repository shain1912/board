"""MCP server that lets Claude Code read and publish posts (and slide decks) on the project board.

Every post has its own password (needed to edit/delete it). When Claude creates a post,
this server generates the password, keeps it in a local file, and reuses it automatically
for later edits and deletes. An optional admin token bypasses passwords.
"""

import json
import logging
import os
import secrets
from pathlib import Path
from typing import Any

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

DEFAULT_URL = "https://board-psi-cyan.vercel.app"
BOARD_URL = (os.environ.get("BOARD_URL") or DEFAULT_URL).rstrip("/")
COMMENT_AUTHOR = os.environ.get("BOARD_AUTHOR") or "Claude"
ADMIN_TOKEN = os.environ.get("BOARD_API_TOKEN") or ""
DATA_DIR = Path(os.environ.get("BOARD_DATA_DIR") or Path.home() / ".showcase-board")
PASSWORDS_FILE = DATA_DIR / "post-passwords.json"
logging.getLogger("httpx").setLevel(logging.WARNING)

mcp = MCPServer(
    "board",
    instructions=(
        "프로젝트를 올리고 발표하는 게시판입니다. 글 하나는 프로젝트 하나를 소개하며 "
        "title(프로젝트 이름), author(저자), description(설명), github_url, deploy_url, demo_url(데모 영상) "
        "6개 항목이 모두 필수입니다. URL은 http(s) 주소여야 하고 github_url은 github.com 주소여야 합니다. "
        "발표회에서 띄울 발표자료(웹 슬라이드덱 HTML 파일 또는 링크)도 글과 함께 올리세요. 링크는 create_post의 slides_url, HTML 파일은 글을 만든 뒤 set_slides로 올립니다. 저장소에 없으면 사용자에게 있는지 묻고, 없으면 README를 바탕으로 6~8장짜리 HTML 슬라이드를 만들어 보여 주고 확인받은 뒤 올리세요. "
        "모르는 항목을 지어내지 말고 사용자에게 물어보세요. 데모 영상이 없으면 멈추지 말고 배포된 서비스를 직접 "
        "녹화하거나 사용자가 녹화할 수 있게 준비하세요(방법: showcase:post 스킬 또는 게시판의 /llms.txt). "
        "게시판은 공개 사이트이므로 글을 올리거나 "
        "고치거나 지우기 전에 사용자 확인을 받으세요. "
        f"게시판 주소: {BOARD_URL}. 설명은 일반 텍스트이며 줄바꿈이 그대로 표시됩니다."
    ),
)


# ---------- local password store ----------

def _store_key(post_id: int) -> str:
    return f"{BOARD_URL}#{post_id}"


def _load_passwords() -> dict[str, str]:
    try:
        return json.loads(PASSWORDS_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save_password(post_id: int, password: str | None) -> None:
    data = _load_passwords()
    if password is None:
        data.pop(_store_key(post_id), None)
    else:
        data[_store_key(post_id)] = password
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PASSWORDS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        PASSWORDS_FILE.chmod(0o600)
    except OSError:
        pass


def _password_for(post_id: int, given: str | None) -> str | None:
    return given or _load_passwords().get(_store_key(post_id))


# ---------- HTTP ----------

def _request(method: str, path: str, headers: dict | None = None, **kwargs: Any) -> Any:
    headers = dict(headers or {})
    if ADMIN_TOKEN:
        headers["Authorization"] = f"Bearer {ADMIN_TOKEN}"
    try:
        r = httpx.request(method, f"{BOARD_URL}{path}", headers=headers, timeout=20, **kwargs)
    except httpx.HTTPError as e:
        raise ToolError(f"게시판 서버({BOARD_URL})에 연결할 수 없습니다: {e}") from e
    if r.status_code == 403:
        raise ToolError(
            "이 글의 비밀번호가 없거나 틀렸습니다. 다른 곳(웹 등)에서 올린 글이면 그때 정한 비밀번호를 "
            "password 인자로 넘기세요."
        )
    if r.status_code == 404:
        raise ToolError("해당 글을 찾을 수 없습니다.")
    if r.status_code == 422:
        detail = r.json().get("detail")
        if isinstance(detail, list) and all(isinstance(d, str) for d in detail):
            raise ToolError("입력값을 확인하세요: " + " / ".join(detail))
        raise ToolError(f"입력값 오류: {detail}")
    if r.is_error:
        raise ToolError(f"게시판 서버 오류 {r.status_code}: {r.text[:500]}")
    return r.json() if r.content else None


def _with_url(post: dict) -> dict:
    post["url"] = f"{BOARD_URL}/posts/{post['id']}"
    return post


# ---------- tools ----------

@mcp.tool()
def list_posts(query: str = "", page: int = 1) -> dict:
    """소개된 서비스 목록을 최신순으로 가져온다(페이지당 12개). query로 서비스 이름·설명·저자를 검색한다."""
    data = _request("GET", "/api/v1/posts", params={"q": query, "page": page})
    data["posts"] = [_with_url(p) for p in data["posts"]]
    return data


@mcp.tool()
def get_post(post_id: int) -> dict:
    """서비스 소개 글 하나의 전체 내용과 댓글을 가져온다."""
    post = _with_url(_request("GET", f"/api/v1/posts/{post_id}"))
    post["password_saved_locally"] = _store_key(post_id) in _load_passwords()
    return post


@mcp.tool()
def create_post(
    title: str, author: str, description: str, github_url: str, deploy_url: str, demo_url: str,
    password: str | None = None, slides_url: str | None = None,
) -> dict:
    """프로젝트 글을 새로 올린다. 앞의 6개 항목 모두 필수.

    title: 프로젝트 이름 (최대 100자)
    slides_url: 발표자료 링크(Google Slides 등). 발표회에 쓰니 함께 올린다. HTML 슬라이드덱 파일이면 올린 뒤 set_slides로.
    author: 프로젝트를 만든 사람/팀 (최대 50자). Claude가 아니라 실제 저자.
    description: 서비스 설명 (일반 텍스트, 줄바꿈 유지)
    github_url: https://github.com/... 저장소 주소
    deploy_url: 배포된 서비스 주소
    demo_url: 데모 영상 주소 (YouTube·Vimeo·https .mp4/.webm은 페이지에 바로 재생됨).
              없으면 지어내지 말고, showcase:post 스킬의 '데모 영상이 없을 때' 순서로 녹화부터 한다.
    password: 웹에서 수정·삭제할 때 쓸 비밀번호(4자 이상). 생략하면 자동 생성한다.
              어느 쪽이든 이 컴퓨터에 저장되어 이후 update_post/delete_post에 자동으로 쓰인다.
    """
    password = password or secrets.token_urlsafe(9)
    body = {"title": title, "author": author, "description": description, "github_url": github_url,
            "deploy_url": deploy_url, "demo_url": demo_url, "password": password}
    if slides_url:
        body["slides_url"] = slides_url
    post = _with_url(_request("POST", "/api/v1/posts", json=body))
    _save_password(post["id"], password)
    post["password"] = password
    post["note"] = "웹에서 수정·삭제할 때 이 비밀번호가 필요합니다. 사용자에게 알려 주세요."
    return post


@mcp.tool()
def update_post(
    post_id: int,
    title: str | None = None,
    author: str | None = None,
    description: str | None = None,
    github_url: str | None = None,
    deploy_url: str | None = None,
    demo_url: str | None = None,
    password: str | None = None,
) -> dict:
    """프로젝트 글의 일부 항목을 수정한다. 주지 않은 항목은 그대로 둔다.

    password는 이 컴퓨터에서 올린 글이면 생략한다(저장된 비밀번호를 쓴다).
    """
    body = {k: v for k, v in {
        "title": title, "author": author, "description": description,
        "github_url": github_url, "deploy_url": deploy_url, "demo_url": demo_url,
    }.items() if v is not None}
    if not body:
        raise ToolError("수정할 항목을 하나 이상 주세요.")
    pw = _password_for(post_id, password)
    if pw:
        body["password"] = pw
    post = _with_url(_request("PATCH", f"/api/v1/posts/{post_id}", json=body))
    if password:
        _save_password(post_id, password)
    return post


@mcp.tool()
def delete_post(post_id: int, password: str | None = None) -> str:
    """프로젝트 글을 삭제한다(댓글도 함께 삭제됨). 되돌릴 수 없으니 사용자 확인 후에만 호출한다.

    password는 이 컴퓨터에서 올린 글이면 생략한다(저장된 비밀번호를 쓴다).
    """
    pw = _password_for(post_id, password)
    _request("DELETE", f"/api/v1/posts/{post_id}", headers={"X-Post-Password": pw} if pw else None)
    _save_password(post_id, None)
    return f"{post_id}번 글을 삭제했습니다."


@mcp.tool()
def add_comment(post_id: int, content: str, author: str = COMMENT_AUTHOR) -> dict:
    """프로젝트 글에 댓글을 단다."""
    return _with_url(_request("POST", f"/api/v1/posts/{post_id}/comments", json={"content": content, "author": author}))


@mcp.tool()
def set_slides(post_id: int, file_path: str | None = None, url: str | None = None, password: str | None = None) -> dict:
    """발표자료를 올리거나 바꾼다. 공개되므로 사용자 확인 후에만 호출한다.

    file_path: 이 컴퓨터의 웹 슬라이드덱 HTML 파일(.html, 3MB 이내, 이미지는 외부 주소로).
    url: 또는 발표자료 링크(Google Slides·Canva·배포한 슬라이드). 둘 다 비우면 발표자료를 지운다.
    password는 이 컴퓨터에서 올린 글이면 생략한다.
    """
    if file_path and url:
        raise ToolError("file_path와 url 중 하나만 주세요.")
    body: dict[str, Any] = {}
    if file_path:
        path = Path(file_path).expanduser()
        if path.suffix.lower() not in (".html", ".htm"):
            raise ToolError("발표자료 파일은 .html 웹 슬라이드덱이어야 합니다.")
        try:
            body["html"] = path.read_text(encoding="utf-8")
        except OSError as e:
            raise ToolError(f"파일을 읽을 수 없습니다: {e}") from None
    elif url:
        body["url"] = url
    pw = _password_for(post_id, password)
    if pw:
        body["password"] = pw
    return _with_url(_request("PUT", f"/api/v1/posts/{post_id}/slides", json=body))


def main() -> None:
    mcp.run()
