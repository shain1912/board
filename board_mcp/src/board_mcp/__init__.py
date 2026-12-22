"""MCP server that lets Claude Code read and write posts on the board via its JSON API."""

import logging
import os
from typing import Any

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

BOARD_URL = os.environ.get("BOARD_URL", "http://127.0.0.1:8000").rstrip("/")
DEFAULT_AUTHOR = os.environ.get("BOARD_AUTHOR", "Claude")
API_TOKEN = os.environ.get("BOARD_API_TOKEN", "")
logging.getLogger("httpx").setLevel(logging.WARNING)

mcp = MCPServer(
    "board",
    instructions=(
        "게시판(board) 웹사이트의 글을 조회·작성·수정·삭제하고 댓글을 다는 도구입니다. "
        f"게시판 주소: {BOARD_URL}. 글 내용은 일반 텍스트이며 줄바꿈이 그대로 표시됩니다."
    ),
)


def _request(method: str, path: str, **kwargs: Any) -> Any:
    headers = {"Authorization": f"Bearer {API_TOKEN}"} if API_TOKEN else {}
    try:
        r = httpx.request(method, f"{BOARD_URL}{path}", headers=headers, timeout=20, **kwargs)
    except httpx.HTTPError as e:
        raise ToolError(f"게시판 서버({BOARD_URL})에 연결할 수 없습니다: {e}") from e
    if r.status_code == 401:
        raise ToolError("API 토큰이 없거나 틀렸습니다. MCP 서버 환경변수 BOARD_API_TOKEN을 확인하세요.")
    if r.status_code == 404:
        raise ToolError("해당 글을 찾을 수 없습니다.")
    if r.is_error:
        raise ToolError(f"게시판 서버 오류 {r.status_code}: {r.text[:500]}")
    return r.json() if r.content else None


def _with_url(post: dict) -> dict:
    post["url"] = f"{BOARD_URL}/posts/{post['id']}"
    return post


@mcp.tool()
def list_posts(query: str = "", page: int = 1) -> dict:
    """게시판 글 목록을 최신순으로 가져온다. query로 제목·내용·작성자를 검색할 수 있다."""
    data = _request("GET", "/api/posts", params={"q": query, "page": page})
    data["posts"] = [_with_url(p) for p in data["posts"]]
    return data


@mcp.tool()
def get_post(post_id: int) -> dict:
    """글 하나의 본문과 댓글을 가져온다."""
    return _with_url(_request("GET", f"/api/posts/{post_id}"))


@mcp.tool()
def create_post(title: str, content: str, author: str = DEFAULT_AUTHOR) -> dict:
    """게시판에 새 글을 쓴다. 작성된 글과 그 URL을 돌려준다."""
    return _with_url(_request("POST", "/api/posts", json={"title": title, "content": content, "author": author}))


@mcp.tool()
def update_post(post_id: int, title: str | None = None, content: str | None = None) -> dict:
    """글의 제목이나 내용을 수정한다. 주지 않은 항목은 그대로 둔다."""
    body = {k: v for k, v in {"title": title, "content": content}.items() if v is not None}
    if not body:
        raise ToolError("title 또는 content 중 하나는 있어야 합니다.")
    return _with_url(_request("PATCH", f"/api/posts/{post_id}", json=body))


@mcp.tool()
def delete_post(post_id: int) -> str:
    """글을 삭제한다(댓글도 함께 삭제됨). 되돌릴 수 없다."""
    _request("DELETE", f"/api/posts/{post_id}")
    return f"{post_id}번 글을 삭제했습니다."


@mcp.tool()
def add_comment(post_id: int, content: str, author: str = DEFAULT_AUTHOR) -> dict:
    """글에 댓글을 단다."""
    return _with_url(_request("POST", f"/api/posts/{post_id}/comments", json={"content": content, "author": author}))


def main() -> None:
    mcp.run()
