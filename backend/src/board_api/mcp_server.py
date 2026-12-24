"""원격 MCP 서버 (Streamable HTTP, 상태 없음). 게시판의 /mcp 에 붙는다.

로컬 플러그인(plugin/mcp)과 달리 설치가 필요 없다. 대신 비밀번호를 대신 보관해 주지 않으므로,
create_post가 돌려준 비밀번호를 사용자에게 알려 주고 수정·삭제 때 password 인자로 넘겨야 한다.
서버리스(Vercel)에서도 돌도록 요청마다 상태 없는 세션 관리자를 새로 만든다.
"""

from __future__ import annotations

import secrets
from contextvars import ContextVar

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from starlette.types import Receive, Scope, Send

from . import service
from .service import ServiceError

# 요청마다 정해지는 값: 공개 주소, 관리자 여부(Authorization: Bearer 관리자 토큰)
_base: ContextVar[str] = ContextVar("base", default="")
_admin: ContextVar[bool] = ContextVar("admin", default=False)

mcp = MCPServer(
    "showcase-board",
    instructions=(
        "프로젝트를 올리고 발표하는 게시판입니다. 글 하나가 프로젝트 하나이며 title(프로젝트 이름), author(저자), "
        "description(설명), github_url, deploy_url, demo_url(데모 영상) 6개 항목이 모두 필수입니다. "
        "발표회에서 띄울 발표자료(웹 슬라이드덱 HTML 파일 또는 링크)도 글과 함께 올리세요. 링크는 create_post의 slides_url, HTML 파일은 글을 만든 뒤 set_slides로 올립니다. 저장소에 없으면 사용자에게 있는지 묻고, 없으면 README를 바탕으로 6~8장짜리 HTML 슬라이드를 만들어 보여 주고 확인받은 뒤 올리세요. "
        "모르는 항목은 지어내지 말고 사용자에게 물어보세요. 데모 영상이 없으면 멈추지 말고 배포된 서비스를 "
        "직접 녹화하거나 사용자가 녹화할 수 있게 준비하세요(방법은 게시판의 /llms.txt). "
        "게시판은 공개 사이트이므로 글을 올리거나 고치거나 지우기 전에 사용자 확인을 받으세요. "
        "이 원격 서버는 비밀번호를 보관하지 않습니다. create_post가 돌려준 비밀번호를 사용자에게 알려 주고, "
        "수정·삭제할 때 password로 넘기세요."
    ),
)


def _run(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except ServiceError as e:
        prefix = {403: "권한 없음: ", 404: "", 422: "입력값을 확인하세요: "}.get(e.status, "")
        raise ToolError(prefix + " / ".join(e.messages)) from None


@mcp.tool()
def list_posts(query: str = "", page: int = 1) -> dict:
    """올라온 프로젝트 목록을 최신순으로 가져온다(페이지당 12개). query로 프로젝트 이름·설명·저자를 검색한다."""
    return _run(service.list_posts, _base.get(), query, page)


@mcp.tool()
def get_post(post_id: int) -> dict:
    """프로젝트 글 하나의 전체 내용과 댓글, 발표자료(slides)를 가져온다."""
    return _run(service.get_post, _base.get(), post_id)


@mcp.tool()
def create_post(title: str, author: str, description: str, github_url: str, deploy_url: str, demo_url: str,
                password: str | None = None, slides_url: str | None = None) -> dict:
    """프로젝트 글을 새로 올린다. 앞의 6개 항목 모두 필수. 사용자 확인을 받은 뒤에만 호출한다.

    slides_url: 발표자료 링크(Google Slides 등). 발표회에 쓰니 함께 올린다. HTML 슬라이드덱 파일이면 게시 후 set_slides로 올린다.
    author: 프로젝트를 만든 사람/팀(에이전트가 아님). description: 일반 텍스트, 줄바꿈 유지.
    github_url: https://github.com/... demo_url: 데모 영상(YouTube·Vimeo·https .mp4/.webm은 바로 재생).
    password: 수정·삭제용 비밀번호(4자 이상). 생략하면 만들어서 돌려준다. 이 서버는 보관하지 않으니 사용자에게 꼭 알려 준다.
    """
    password = password or secrets.token_urlsafe(9)
    data = {"title": title, "author": author, "description": description,
            "github_url": github_url, "deploy_url": deploy_url, "demo_url": demo_url, "slides_url": slides_url}
    post = _run(service.create_post, _base.get(), data, password, _admin.get())
    post["password"] = password
    post["note"] = "이 비밀번호는 다시 볼 수 없습니다. 사용자에게 알려 주세요. 수정·삭제할 때 필요합니다."
    return post


@mcp.tool()
def update_post(post_id: int, password: str, title: str | None = None, author: str | None = None,
                description: str | None = None, github_url: str | None = None, deploy_url: str | None = None,
                demo_url: str | None = None, slides_url: str | None = None) -> dict:
    """프로젝트 글의 일부 항목을 수정한다. 주지 않은 항목은 그대로 둔다. password는 글 비밀번호."""
    data = {"title": title, "author": author, "description": description,
            "github_url": github_url, "deploy_url": deploy_url, "demo_url": demo_url, "slides_url": slides_url}
    return _run(service.update_post, _base.get(), post_id, data, password, _admin.get())


@mcp.tool()
def delete_post(post_id: int, password: str) -> str:
    """프로젝트 글을 삭제한다(댓글도 함께). 되돌릴 수 없으니 사용자 확인 후에만 호출한다."""
    _run(service.delete_post, post_id, password, _admin.get())
    return f"{post_id}번 글을 삭제했습니다."


@mcp.tool()
def add_comment(post_id: int, content: str, author: str = "익명") -> dict:
    """프로젝트 글에 댓글을 단다."""
    return _run(service.add_comment, _base.get(), post_id, content, author)


@mcp.tool()
def set_slides(post_id: int, password: str, html: str | None = None, url: str | None = None) -> dict:
    """발표자료를 올리거나 바꾼다. html: 웹 슬라이드덱 HTML 파일 내용(3MB 이내) 또는 url: 발표자료 링크.
    둘 다 비우면 발표자료를 지운다. 공개되므로 사용자 확인 후에만 호출한다. password는 글 비밀번호."""
    return _run(service.set_slides, _base.get(), post_id, password, _admin.get(), html, url)


@mcp.tool()
def list_presentations() -> dict:
    """최근 발표회 목록(상태, 현재 순서, 1인당 시간)."""
    return {"presentations": _run(service.list_presentations, _base.get())}


@mcp.tool()
def get_presentation(presentation_id: int) -> dict:
    """발표회 하나: 섞인 발표 순서(order), 지금 발표자(current_index), 남은 시간(remaining_sec)."""
    return _run(service.get_presentation, _base.get(), presentation_id)


@mcp.resource("showcase://llms.txt", name="llms.txt", mime_type="text/plain")
def llms_resource() -> str:
    """게시판 규칙과 '데모 영상이 없을 때' 순서."""
    from .api import render_llms_txt

    return render_llms_txt(_base.get())


_security = TransportSecuritySettings(enable_dns_rebinding_protection=False)


async def handle(scope: Scope, receive: Receive, send: Send) -> None:
    """ASGI 엔드포인트. 요청마다 상태 없는 관리자를 만들어 처리한다(서버리스용)."""
    headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
    host = headers.get("x-forwarded-host") or headers.get("host", "localhost")
    _base.set(service.public_base(scope.get("scheme", "https"), host))
    _admin.set(service.is_admin_token(service.bearer_token(headers.get("authorization"))))
    manager = StreamableHTTPSessionManager(app=mcp._lowlevel_server, stateless=True, json_response=True,
                                           security_settings=_security)
    async with manager.run():
        await manager.handle_request(scope, receive, send)
