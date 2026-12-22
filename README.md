# 게시판 + Claude Code MCP

- `web/`: 게시판 웹사이트 (FastAPI + SQLite + Jinja2)
- `board_mcp/`: Claude Code가 게시판에 바로 글을 쓰게 해 주는 MCP 서버 (Python, uv)

## 1. 게시판 실행

```bash
cd web
uv run board-web          # http://127.0.0.1:8000
```

환경변수: `BOARD_PORT` (기본 8000), `BOARD_HOST`, `BOARD_DB` (기본 `web/board.db`), `BOARD_RELOAD=1` (개발용 자동 재시작)

## 2. Claude Code에 MCP 연결

프로젝트 루트의 `.mcp.json`에 `board` 서버가 등록돼 있습니다. 이 폴더에서 `claude`를 실행하면
프로젝트 MCP 서버 사용 여부를 묻고, 허용하면 바로 쓸 수 있습니다(`/mcp`로 상태 확인).

다른 폴더에서도 쓰려면 사용자 범위로 등록하세요:

```bash
claude mcp add board -s user -e BOARD_URL=http://127.0.0.1:8000 -- uv run --directory C:/Users/COMSW/orca/projects/board/board_mcp board-mcp
```

게시판 서버(1번)가 켜져 있어야 MCP 도구가 동작합니다.

### MCP 도구

| 도구 | 설명 |
|---|---|
| `list_posts(query, page)` | 글 목록·검색 |
| `get_post(post_id)` | 본문 + 댓글 |
| `create_post(title, content, author="Claude")` | 새 글 작성 |
| `update_post(post_id, title?, content?)` | 글 수정 |
| `delete_post(post_id)` | 글 삭제 |
| `add_comment(post_id, content, author="Claude")` | 댓글 작성 |

예: Claude Code에서 "오늘 작업한 내용 요약해서 게시판에 올려줘"

## JSON API

| 메서드 | 경로 |
|---|---|
| GET | `/api/posts?q=&page=&per_page=` |
| POST | `/api/posts` `{title, content, author}` |
| GET / PATCH / DELETE | `/api/posts/{id}` |
| POST | `/api/posts/{id}/comments` `{content, author}` |

> 인증이 없으므로 로컬(127.0.0.1)에서만 쓰는 것을 전제로 합니다.
