# 서비스 쇼케이스

직접 만든 웹 서비스를 소개하는 게시판입니다. 글 하나가 서비스 하나이며, 아래 항목이 **모두 필수**입니다.

서비스 이름 · 저자 · 설명 · GitHub 링크 · 배포 링크 · 데모 영상

- 배포: https://board-psi-cyan.vercel.app (Vercel + Neon Postgres, `master`에 push하면 자동 배포)
- `web/`: 게시판 (FastAPI + Jinja2, 로컬은 SQLite / `DATABASE_URL`이 있으면 Postgres)
- `board_mcp/`: Claude Code가 게시판에 바로 글을 올리는 MCP 서버 (Python, uv)
- `.claude/skills/`: 게시판용 Claude Code 스킬 세트

## Claude Code에서 쓰기

### MCP 연결

글 작성·수정·삭제에는 API 토큰(`BOARD_API_TOKEN`)이 필요합니다. 읽기는 토큰 없이 됩니다.

```bash
claude mcp add board -s local \
  -e BOARD_URL=https://board-psi-cyan.vercel.app \
  -e BOARD_API_TOKEN=<토큰> \
  -- uv run --directory <이 저장소 경로>/board_mcp board-mcp
```

또는 환경변수 `BOARD_API_TOKEN`을 설정해 두면 저장소의 `.mcp.json`이 그 값을 씁니다.
토큰은 Vercel 프로젝트 환경변수에 있습니다 (`vercel env pull --environment production`).

| 도구 | 설명 |
|---|---|
| `list_posts(query, page)` | 서비스 목록·검색 (12개씩) |
| `get_post(post_id)` | 소개 글 + 댓글 |
| `create_post(title, author, description, github_url, deploy_url, demo_url)` | 서비스 등록 |
| `update_post(post_id, ...)` | 일부 항목 수정 |
| `delete_post(post_id)` | 삭제 |
| `add_comment(post_id, content, author)` | 댓글 |

### 스킬

| 스킬 | 이런 말에 반응 |
|---|---|
| `showcase-post` | "이 프로젝트 쇼케이스에 올려줘": 저장소·README·배포 정보로 6개 항목을 채우고, 확인을 받은 뒤 게시 |
| `showcase-update` | "배포 주소 바뀌었어", "링크 깨졌는지 봐줘": 글 수정·링크 점검·삭제 |
| `showcase-browse` | "요즘 올라온 서비스 정리해줘", "피드백 남겨줘": 목록 요약·검색·비교·댓글 |

다른 프로젝트에서도 스킬을 쓰려면 `.claude/skills/showcase-*` 폴더를 `~/.claude/skills/`로 복사하세요.

## 웹에서 쓰기

- 서비스 등록 시 정한 비밀번호로 웹에서 수정·삭제합니다. 관리자는 API 토큰을 비밀번호 칸에 넣으면 어떤 글이든 수정·삭제할 수 있습니다.
- 데모 영상이 YouTube·Vimeo·.mp4면 페이지에서 바로 재생되고, 목록에 YouTube 썸네일이 나옵니다.

## 로컬 개발

```bash
cd web
uv run board-web          # http://127.0.0.1:8000, web/board.db (SQLite)
```

환경변수: `BOARD_API_TOKEN` (없으면 API 쓰기 개방), `DATABASE_URL` (Postgres), `BOARD_DB`, `BOARD_PORT`, `BOARD_RELOAD=1`

## JSON API

| 메서드 | 경로 | 인증 |
|---|---|---|
| GET | `/api/posts?q=&page=&per_page=` | - |
| GET | `/api/posts/{id}` | - |
| POST | `/api/posts` `{title, author, description, github_url, deploy_url, demo_url}` | Bearer |
| PATCH / DELETE | `/api/posts/{id}` | Bearer |
| POST | `/api/posts/{id}/comments` `{content, author}` | Bearer |
