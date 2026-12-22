"""서비스 쇼케이스 백엔드: REST API(/api/v1), 원격 MCP(/mcp), 에이전트 안내(/llms.txt, /prompt.txt).

화면은 frontend/(React 웹)와 mobile/(Expo 앱)이 이 API로 그린다.
기존 경로 /api/posts... 는 플러그인·CLI 0.x 호환을 위해 /api/v1/posts... 와 똑같이 동작한다.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, FastAPI, Header, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field

from . import db, mcp_server, service
from .service import ServiceError

HERE = Path(__file__).parent
LLMS_TXT = (HERE / "llms.txt").read_text(encoding="utf-8")

TAGS = [
    {"name": "posts", "description": "서비스 소개 글. 읽기는 공개, 쓰기는 글 비밀번호 또는 관리자 토큰."},
    {"name": "comments", "description": "댓글. 누구나 쓸 수 있다."},
    {"name": "meta", "description": "클라이언트가 폼·안내를 그리는 데 쓰는 규칙."},
]

app = FastAPI(
    title="서비스 쇼케이스 API",
    version="1.0.0",
    description=(
        "직접 만든 웹 서비스를 소개하는 게시판의 API입니다. 글 하나 = 서비스 하나이며 6개 항목이 모두 필수입니다.\n\n"
        "- 인증: 글마다 비밀번호가 있습니다. 수정은 본문 `password`, 삭제는 헤더 `X-Post-Password`. "
        "관리자는 `Authorization: Bearer <토큰>`.\n"
        "- 오류: `{\"detail\": [\"한국어 문장\", ...]}` (422는 여러 문장, 403·404는 한 문장)\n"
        "- 원격 MCP: `/mcp` (Streamable HTTP). 에이전트 안내: `/llms.txt`"
    ),
    openapi_tags=TAGS,
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                   allow_headers=["*"], expose_headers=["*"])

_db_ready = False


@app.middleware("http")
async def ensure_db(request: Request, call_next):
    # 서버리스 콜드 스타트에서도 동작하도록 첫 요청 때 스키마를 만든다(lifespan에 기대지 않음).
    global _db_ready
    if not _db_ready:
        db.init_db()
        _db_ready = True
    return await call_next(request)


@app.middleware("http")
async def head_as_get(request: Request, call_next):
    # 링크 점검기(curl -I, 업타임 모니터)는 HEAD를 보낸다. GET처럼 답하고 본문만 뺀다.
    if request.method != "HEAD" or request.url.path.startswith("/mcp"):
        return await call_next(request)
    request.scope["method"] = "GET"
    response = await call_next(request)
    return Response(status_code=response.status_code, headers=dict(response.headers))


@app.exception_handler(ServiceError)
async def service_error(_: Request, e: ServiceError):
    detail = e.messages if e.status == 422 else e.messages[0]
    return JSONResponse({"detail": detail}, status_code=e.status)


def base_of(request: Request) -> str:
    host = request.headers.get("x-forwarded-host") or request.url.netloc
    return service.public_base(request.url.scheme, host)


def is_admin(authorization: str | None) -> bool:
    return service.is_admin_token(service.bearer_token(authorization))


# ---------- 모델 ----------

class Video(BaseModel):
    kind: str = Field(description="youtube·vimeo(iframe 임베드), file(video 태그), link(그냥 링크)")
    embed_url: str | None
    thumbnail_url: str | None


class Comment(BaseModel):
    id: int
    post_id: int
    author: str
    content: str
    created_at: str


class PostSummary(BaseModel):
    id: int
    title: str
    author: str
    description: str
    github_url: str
    deploy_url: str
    demo_url: str
    views: int
    created_at: str
    comment_count: int
    url: str = Field(description="웹에서 보는 글 주소")
    video: Video


class Post(BaseModel):
    id: int
    title: str
    author: str
    description: str
    github_url: str
    deploy_url: str
    demo_url: str
    views: int
    created_at: str
    updated_at: str
    comments: list[Comment]
    url: str
    video: Video


class PostPage(BaseModel):
    posts: list[PostSummary]
    total: int
    page: int
    per_page: int
    pages: int
    q: str


class PostCreate(BaseModel):
    title: str = Field(description="서비스 이름, 100자 이내", examples=["오늘 뭐 먹지"])
    author: str = Field(description="만든 사람/팀, 50자 이내")
    description: str = Field(description="일반 텍스트, 줄바꿈 유지, 10,000자 이내")
    github_url: str = Field(examples=["https://github.com/owner/repo"])
    deploy_url: str = Field(examples=["https://my-service.vercel.app"])
    demo_url: str = Field(description="YouTube·Vimeo·https .mp4/.webm은 바로 재생", examples=["https://youtu.be/xxxxxxxxxxx"])
    password: str | None = Field(None, description="수정·삭제용, 4자 이상 (관리자는 생략 가능)")


class PostUpdate(BaseModel):
    title: str | None = None
    author: str | None = None
    description: str | None = None
    github_url: str | None = None
    deploy_url: str | None = None
    demo_url: str | None = None
    password: str | None = Field(None, description="글 비밀번호 (관리자 토큰이 있으면 생략)")


class PasswordCheck(BaseModel):
    password: str


class CommentCreate(BaseModel):
    content: str = Field(description="2,000자까지 저장")
    author: str = Field("익명", description="30자까지 저장")
    website: str | None = Field(None, description="스팸 방지용 빈 칸. 값이 있으면 저장하지 않는다.")


ERRORS = {403: {"description": "비밀번호가 없거나 틀림"}, 404: {"description": "없는 글"},
          422: {"description": "입력값 오류 (detail: 한국어 문장 목록)"}}

# ---------- 라우터 (v1과 기존 경로에 같은 것을 붙인다) ----------

router = APIRouter()


@router.get("/posts", response_model=PostPage, tags=["posts"], summary="목록·검색")
def list_posts(request: Request, q: str = "", page: Annotated[int, Query(ge=1)] = 1,
               per_page: Annotated[int, Query(ge=1, le=service.MAX_PER_PAGE)] = service.PER_PAGE):
    """최신순. `q`로 서비스 이름·설명·저자를 검색한다."""
    return service.list_posts(base_of(request), q, page, per_page)


@router.get("/posts/{post_id}", response_model=Post, tags=["posts"], summary="글 하나", responses={404: ERRORS[404]})
def get_post(request: Request, post_id: int, track: bool = False):
    """`track=true`면 조회수를 1 올린다(웹·앱이 상세 화면을 열 때)."""
    return service.get_post(base_of(request), post_id, track_view=track)


@router.post("/posts", response_model=Post, status_code=201, tags=["posts"], summary="새 글", responses={422: ERRORS[422]})
def create_post(request: Request, body: PostCreate, authorization: Annotated[str | None, Header()] = None):
    data = body.model_dump()
    password = data.pop("password")
    return service.create_post(base_of(request), data, password, is_admin(authorization))


@router.patch("/posts/{post_id}", response_model=Post, tags=["posts"], summary="일부 수정", responses=ERRORS)
def update_post(request: Request, post_id: int, body: PostUpdate,
                authorization: Annotated[str | None, Header()] = None):
    data = body.model_dump()
    password = data.pop("password")
    return service.update_post(base_of(request), post_id, data, password, is_admin(authorization))


@router.delete("/posts/{post_id}", status_code=204, tags=["posts"], summary="삭제", responses=ERRORS)
def delete_post(post_id: int, authorization: Annotated[str | None, Header()] = None,
                x_post_password: Annotated[str | None, Header()] = None):
    """댓글도 함께 지운다. 비밀번호는 헤더 `X-Post-Password`."""
    service.delete_post(post_id, x_post_password, is_admin(authorization))
    return Response(status_code=204)


@router.post("/posts/{post_id}/auth", status_code=204, tags=["posts"], summary="비밀번호 확인",
             responses={403: ERRORS[403], 404: ERRORS[404]})
def check_password(post_id: int, body: PasswordCheck, authorization: Annotated[str | None, Header()] = None):
    """수정 화면에 들어가기 전에 비밀번호가 맞는지만 확인한다. 맞으면 204."""
    service.check_password(post_id, body.password, is_admin(authorization))
    return Response(status_code=204)


@router.post("/posts/{post_id}/comments", response_model=Post, status_code=201, tags=["comments"],
             summary="댓글 달기", responses={404: ERRORS[404], 422: ERRORS[422]})
def add_comment(request: Request, post_id: int, body: CommentCreate):
    """응답은 댓글이 추가된 글 전체."""
    if body.website:  # 스팸 봇: 저장하지 않고 성공처럼 돌려준다
        return service.get_post(base_of(request), post_id)
    return service.add_comment(base_of(request), post_id, body.content, body.author)


@router.get("/meta", tags=["meta"], summary="항목 규칙·안내 링크·에이전트 프롬프트")
def meta(request: Request):
    return service.meta(base_of(request))


app.include_router(router, prefix="/api/v1")
app.include_router(router, prefix="/api", include_in_schema=False)  # 0.x 클라이언트 호환


@app.get("/api", include_in_schema=False)
@app.get("/api/v1", include_in_schema=False)
def api_root(request: Request):
    base = base_of(request)
    return {"name": "서비스 쇼케이스 API", "version": app.version, "docs": f"{base}/api/docs",
            "openapi": f"{base}/api/openapi.json", "mcp": f"{base}/mcp", "llms_txt": f"{base}/llms.txt"}


# ---------- 에이전트용 텍스트 ----------

def render_llms_txt(base: str) -> str:
    text = LLMS_TXT.replace("{BASE}", base)
    rows, total = db.list_posts("", 1, 30)
    lines = [f"## 최근 소개된 서비스 (전체 {total}개 중 최신 {len(rows)}개)", ""]
    if not rows:
        lines.append("아직 소개된 서비스가 없습니다.")
    for p in rows:
        summary = " ".join(p["description"].split())
        summary = summary[:120] + ("…" if len(summary) > 120 else "")
        title = p["title"].replace("[", "(").replace("]", ")")
        lines.append(f"- [{title}]({base}/posts/{p['id']}): {p['author']} · {summary} 배포: {p['deploy_url']}")
    return text.replace("## Optional", "\n".join(lines) + "\n\n## Optional", 1)


@app.get("/llms.txt", response_class=PlainTextResponse, include_in_schema=False)
def llms_txt(request: Request):
    return PlainTextResponse(render_llms_txt(base_of(request)), headers={"Cache-Control": "public, max-age=300"})


@app.get("/prompt.txt", response_class=PlainTextResponse, include_in_schema=False)
def prompt_txt(request: Request):
    return PlainTextResponse(service.agent_prompt(base_of(request)), headers={"Cache-Control": "public, max-age=300"})


# ---------- 원격 MCP ----------

class _McpEndpoint:
    """/mcp 를 그대로 MCP 핸들러로 넘긴다(/mcp/ 리다이렉트 없이)."""

    async def __call__(self, scope, receive, send):
        await mcp_server.handle(scope, receive, send)


app.add_route("/mcp", _McpEndpoint(), methods=["GET", "POST", "DELETE"], include_in_schema=False)
