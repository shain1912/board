"""MCP server that lets Claude Code read and publish posts on the web-service showcase board."""

import logging
import os
from typing import Any

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

BOARD_URL = os.environ.get("BOARD_URL", "http://127.0.0.1:8000").rstrip("/")
COMMENT_AUTHOR = os.environ.get("BOARD_AUTHOR", "Claude")
API_TOKEN = os.environ.get("BOARD_API_TOKEN", "")
logging.getLogger("httpx").setLevel(logging.WARNING)

mcp = MCPServer(
    "board",
    instructions=(
        "웹 서비스 쇼케이스 게시판입니다. 글 하나는 웹 서비스 하나를 소개하며 "
        "title(서비스 이름), author(저자), description(설명), github_url, deploy_url, demo_url(데모 영상) "
        "6개 항목이 모두 필수입니다. URL은 http(s) 주소여야 하고 github_url은 github.com 주소여야 합니다. "
        "모르는 항목을 지어내지 말고 사용자에게 물어보세요. "
        f"게시판 주소: {BOARD_URL}. 설명은 일반 텍스트이며 줄바꿈이 그대로 표시됩니다."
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


@mcp.tool()
def list_posts(query: str = "", page: int = 1) -> dict:
    """소개된 서비스 목록을 최신순으로 가져온다(페이지당 12개). query로 서비스 이름·설명·저자를 검색한다."""
    data = _request("GET", "/api/posts", params={"q": query, "page": page})
    data["posts"] = [_with_url(p) for p in data["posts"]]
    return data


@mcp.tool()
def get_post(post_id: int) -> dict:
    """서비스 소개 글 하나의 전체 내용과 댓글을 가져온다."""
    return _with_url(_request("GET", f"/api/posts/{post_id}"))


@mcp.tool()
def create_post(
    title: str, author: str, description: str, github_url: str, deploy_url: str, demo_url: str
) -> dict:
    """웹 서비스 소개 글을 새로 올린다. 6개 항목 모두 필수.

    title: 서비스 이름 (최대 100자)
    author: 서비스를 만든 사람/팀 (최대 50자). Claude가 아니라 실제 저자.
    description: 서비스 설명 (일반 텍스트, 줄바꿈 유지)
    github_url: https://github.com/... 저장소 주소
    deploy_url: 배포된 서비스 주소
    demo_url: 데모 영상 주소 (YouTube·Vimeo는 페이지에 바로 임베드됨)
    """
    body = {"title": title, "author": author, "description": description,
            "github_url": github_url, "deploy_url": deploy_url, "demo_url": demo_url}
    return _with_url(_request("POST", "/api/posts", json=body))


@mcp.tool()
def update_post(
    post_id: int,
    title: str | None = None,
    author: str | None = None,
    description: str | None = None,
    github_url: str | None = None,
    deploy_url: str | None = None,
    demo_url: str | None = None,
) -> dict:
    """서비스 소개 글의 일부 항목을 수정한다. 주지 않은 항목은 그대로 둔다."""
    body = {k: v for k, v in {
        "title": title, "author": author, "description": description,
        "github_url": github_url, "deploy_url": deploy_url, "demo_url": demo_url,
    }.items() if v is not None}
    if not body:
        raise ToolError("수정할 항목을 하나 이상 주세요.")
    return _with_url(_request("PATCH", f"/api/posts/{post_id}", json=body))


@mcp.tool()
def delete_post(post_id: int) -> str:
    """서비스 소개 글을 삭제한다(댓글도 함께 삭제됨). 되돌릴 수 없으니 사용자 확인 후에만 호출한다."""
    _request("DELETE", f"/api/posts/{post_id}")
    return f"{post_id}번 글을 삭제했습니다."


@mcp.tool()
def add_comment(post_id: int, content: str, author: str = COMMENT_AUTHOR) -> dict:
    """서비스 소개 글에 댓글을 단다."""
    return _with_url(_request("POST", f"/api/posts/{post_id}/comments", json={"content": content, "author": author}))


def main() -> None:
    mcp.run()
