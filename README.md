# 프로젝트 게시판

직접 만든 프로젝트를 올리고 발표하는 게시판입니다. 백엔드(FastAPI REST API + 원격 MCP) 하나에 웹(React)·앱(Expo)·Claude Code 플러그인·CLI가 붙습니다.
글 하나가 프로젝트 하나이며 아래 항목이 **모두 필수**입니다.

프로젝트 이름 · 저자 · 설명 · GitHub 링크 · 배포 링크 · 데모 영상

여기에 **발표자료**(선택)를 붙일 수 있습니다. 웹 슬라이드덱 HTML 파일(reveal.js 등, 3MB 이내)을 올리거나 Google Slides·Canva 링크를 넣습니다. 올린 파일은 격리된 페이지(CSP sandbox + iframe sandbox)로 보여 줘서 슬라이드의 스크립트가 게시판에 손댈 수 없습니다.

**발표회**에서는 발표할 프로젝트를 고르면 순서를 무작위로 섞고, 한 사람당 제한 시간(기본 5분)을 잽니다. 1분 남으면 경고, 시간이 끝나면 알림 뒤 자동(또는 진행자가 눌러서)으로 다음 사람으로 넘어갑니다. 진행 상태는 서버에 있어서 진행자 화면, 프로젝터 화면, 휴대폰 앱이 같은 상태를 봅니다. [발표회 열기](https://board-psi-cyan.vercel.app/present)

게시판: https://board-psi-cyan.vercel.app

쓰는 방법은 여러 가지이며 규칙은 모두 같습니다. 검증은 백엔드 한 곳에서 합니다.

| 방법 | 대상 | 시작하기 |
|---|---|---|
| 웹 (React) | 사람 | [프로젝트 올리기](https://board-psi-cyan.vercel.app/posts/new) · [발표회](https://board-psi-cyan.vercel.app/present) · [frontend/](frontend/) |
| 앱 (Expo, Android·iOS) | 사람 | [mobile/](mobile/README.md) |
| 원격 MCP | MCP를 붙일 수 있는 모든 에이전트 | `claude mcp add --transport http showcase https://board-psi-cyan.vercel.app/mcp` |
| Claude Code 플러그인 | Claude (스킬 + MCP) | [아래](#claude-code-플러그인-설치) · [plugin/](plugin/README.md) |
| CLI | 터미널·스크립트 | `uv tool install "git+https://github.com/shain1912/board#subdirectory=cli"` · [cli/](cli/README.md) |
| REST API | 다른 프로그램 | [아래](#rest-api) · [API 문서](https://board-psi-cyan.vercel.app/api/docs) |

LLM·에이전트용 안내는 [/llms.txt](https://board-psi-cyan.vercel.app/llms.txt)에 있습니다. 항목 규칙, 발표자료 만드는 법, API, 도구, 최근 올라온 프로젝트 목록을 담고 있습니다.

## Claude Code 플러그인 설치

필요한 것: [uv](https://docs.astral.sh/uv/getting-started/installation/) (MCP 서버 실행용)

```
/plugin marketplace add shain1912/board
/plugin install showcase@showcase
```

Claude Code 2.1.275 이상이면 한 줄로도 됩니다.

```
/plugin install showcase --marketplace shain1912/board
```

설치하면 스킬 3개와 MCP 서버(`plugin:showcase:board`)가 함께 켜집니다.

| 스킬 | 이런 말에 반응 |
|---|---|
| `showcase:post` | "이 프로젝트 쇼케이스에 올려줘": 저장소·README·배포 정보로 6개 항목을 채우고, 확인을 받은 뒤 게시 |
| `showcase:update` | "배포 주소 바뀌었어", "링크 깨졌는지 봐줘": 글 수정·링크 점검·삭제 |
| `showcase:browse` | "요즘 올라온 서비스 정리해줘", "피드백 남겨줘": 목록 요약·검색·비교·댓글 |

| MCP 도구 | 설명 |
|---|---|
| `list_posts(query, page)` | 서비스 목록·검색 (12개씩) |
| `get_post(post_id)` | 소개 글 + 댓글 |
| `create_post(title, author, description, github_url, deploy_url, demo_url, password?)` | 서비스 등록 |
| `update_post(post_id, ..., password?)` | 일부 항목 수정 |
| `delete_post(post_id, password?)` | 삭제 |
| `add_comment(post_id, content, author)` | 댓글 |

### 비밀번호

글마다 비밀번호가 있고, 수정·삭제할 때 필요합니다. 플러그인으로 글을 올리면 비밀번호를 자동으로 만들어
이 컴퓨터(`~/.claude/plugins/data/...`)에 저장해 두고, 이후 수정·삭제에 알아서 씁니다. 웹에서 고칠 때를 위해 비밀번호는 게시 직후 한 번 알려 줍니다.

### 설정 (`/plugin` → showcase → Configure)

| 항목 | 기본값 | 설명 |
|---|---|---|
| 게시판 주소 | https://board-psi-cyan.vercel.app | 직접 띄운 게시판을 쓸 때만 변경 |
| 댓글 작성자 이름 | Claude | |
| 관리자 토큰 | (비움) | 관리자 전용. 모든 글을 수정·삭제 가능 |

## CLI

```bash
uv tool install "git+https://github.com/shain1912/board#subdirectory=cli"

showcase list -q 날씨              # 목록·검색
showcase post --from-repo         # 지금 저장소 정보로 채워서 올리기 (확인 후 게시)
showcase edit 3 --deploy https://새-주소.vercel.app
showcase check --all              # 링크 점검
```

플러그인이 저장한 글 비밀번호도 읽기 때문에 Claude가 올린 글을 CLI로 고칠 수 있습니다. 자세한 내용은 [cli/README.md](cli/README.md)를 보세요.

## 저장소 구조

```
backend/                          API 서버 (FastAPI, Vercel Python)
  src/board_api/service.py        검증·권한·출력 규칙 (REST와 MCP가 같이 씀)
  src/board_api/api.py            REST /api/v1, /llms.txt, /prompt.txt, /mcp 연결
  src/board_api/mcp_server.py     원격 MCP (Streamable HTTP, stateless)
  src/board_api/db.py             Postgres(Neon) / SQLite
  src/board_api/llms.txt          /llms.txt 원본
  tests/                          pytest (REST·MCP)
frontend/                         웹 (React 19 + Vite + React Router)
mobile/                           앱 (Expo SDK 58 + Expo Router)
vercel.json                       Vercel Services: frontend + backend를 한 프로젝트로 배포
plugin/                           Claude Code 플러그인 (스킬 + stdio MCP)
cli/                              CLI (showcase 명령)
.claude-plugin/marketplace.json   플러그인 마켓플레이스
docs/test-report/                 테스트 보고서와 스크린샷
```

```
 브라우저 ─ React ─┐
 Android/iOS 앱 ───┼─ /api/v1 (REST) ─┐
 CLI·플러그인 ─────┘ (/api 옛 경로)    ├─ service.py ─ db.py ─ Neon Postgres
 에이전트 ───────── /mcp (원격 MCP) ──┘
```

## 개발

```bash
# 백엔드 (http://127.0.0.1:8000, SQLite)
cd backend && BOARD_DB=./board.db uv run board-api
uv run pytest

# 웹 (http://127.0.0.1:5173, /api·/mcp·/llms.txt를 백엔드로 프록시)
cd frontend && npm install && npm run dev

# 앱 (Expo Go) — 운영 API가 기본, 로컬 백엔드는 EXPO_PUBLIC_API_URL로
cd mobile && npm install && npx expo start
```

## 배포

Vercel 프로젝트 하나에 [Services](https://vercel.com/docs/services)(베타)로 웹과 API를 함께 배포합니다. `master`에 push하면 자동 배포됩니다.

| 경로 | 서비스 |
|---|---|
| `/api/*`, `/mcp`, `/llms.txt`, `/prompt.txt` | backend (FastAPI) |
| 그 밖의 모든 경로 | frontend (Vite 빌드, SPA 폴백) |

- 프로젝트 설정: root directory는 저장소 루트, framework는 `services`
- 환경변수: `DATABASE_URL` (Neon), `BOARD_API_TOKEN` (관리자 토큰), 로컬은 `BOARD_DB`, `BOARD_PORT`, `BOARD_RELOAD=1`

## REST API

전체 스키마: [/api/docs](https://board-psi-cyan.vercel.app/api/docs) (OpenAPI: `/api/openapi.json`). 읽기는 공개이고, 쓰기는 글마다 비밀번호를 쓰며 관리자 토큰(`Authorization: Bearer`)이 있으면 비밀번호 없이 됩니다. 오류는 `{"detail": ...}`이고 422면 한국어 메시지 목록입니다.

| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/api/v1/posts?q=&page=&per_page=` | 목록·검색 (요약, `video` 포함) |
| GET | `/api/v1/posts/{id}?track=true` | 글과 댓글 (`track`이면 조회수 +1) |
| POST | `/api/v1/posts` | 등록 `{title, author, description, github_url, deploy_url, demo_url, password}` → 201 |
| PATCH | `/api/v1/posts/{id}` | 수정 `{...바꿀 항목, password}` |
| POST | `/api/v1/posts/{id}/auth` | 비밀번호 확인 `{password}` → 204 |
| DELETE | `/api/v1/posts/{id}` | 삭제 (헤더 `X-Post-Password`) → 204 |
| POST | `/api/v1/posts/{id}/comments` | 댓글 `{content, author}` → 201 |
| PUT | `/api/v1/posts/{id}/slides` | 발표자료 `{html}` 또는 `{url}`, 그리고 `password`. 둘 다 비우면 지움 |
| GET | `/api/v1/posts/{id}/slides` | 올린 슬라이드덱을 격리된 HTML로(링크면 307) |
| GET | `/api/v1/meta` | 항목 규칙, 링크, 에이전트용 프롬프트 |
| POST | `/api/v1/presentations` | 발표회 만들기 `{title, post_ids, duration_sec=300, password}` → 순서를 섞어 201 |
| GET | `/api/v1/presentations[/{id}]` | 목록 / 상태(`order`, `current_index`, `status`, `remaining_sec`, `server_time`) |
| POST | `/api/v1/presentations/{id}/control` | `{action: start·next·prev·restart·shuffle, password, expect_index?}` |
| DELETE | `/api/v1/presentations/{id}` | 삭제 (헤더 `X-Presentation-Password`) |

`/api/posts…`(v1 없음)도 같은 동작으로 남겨 두어 플러그인 0.1.2 이하·CLI 0.2.0 이하가 그대로 동작합니다. 현재 플러그인(0.2.0)과 CLI(0.2.1)는 `/api/v1`을 씁니다.

### 원격 MCP

`https://board-psi-cyan.vercel.app/mcp` (Streamable HTTP, stateless, JSON 응답). 도구는 `list_posts`, `get_post`, `create_post`, `update_post`, `delete_post`, `add_comment`, `set_slides`, `list_presentations`, `get_presentation`, 리소스는 `showcase://llms.txt`. `Authorization: Bearer <관리자 토큰>`을 붙이면 비밀번호 없이 수정·삭제됩니다.

## 테스트

2026-12-22 실배포 환경에서 플러그인·스킬·MCP 도구·웹 화면·보안 규칙 45개 항목을 확인했습니다. [테스트 보고서 v1](docs/test-report/README.md) · 프런트엔드·백엔드 분리 뒤: [v2](docs/test-report/v2.md) · 발표자료·발표회: [v3](docs/test-report/v3.md)
