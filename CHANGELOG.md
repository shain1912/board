# 변경 기록

## 2026-12-24: 발표자료를 함께 올리도록 안내, CLI 0.3.0, 플러그인 0.2.1

- llms.txt에 "발표자료" 절을 새로 썼습니다. 글을 올릴 때 발표자료도 함께 올리라고 안내하고, HTML 파일과 링크(URL) 둘 다 된다는 것, 찾는 순서(저장소 → 사용자에게 묻기 → 만들기), MCP·REST·CLI·웹에서 올리는 방법을 적었습니다. 서버에서는 여전히 선택 항목입니다.
- 에이전트용 프롬프트(프롬프트 복사 버튼), 원격 MCP와 플러그인 MCP 서버 안내문, `showcase:post` 스킬도 같은 방향으로 바꿨습니다.
- llms.txt에서 빠져 있던 것을 채웠습니다: `POST /api/v1/posts`의 `slides_url`, 플러그인 MCP 도구 목록의 `set_slides`·발표회 도구.
- CLI 0.3.0: `showcase slides <번호> <파일|링크>`(보기·`--remove`), `post`·`edit`의 `--slides`. `post --from-repo`가 `slides.html` 같은 파일과 README의 Google Slides·Canva 링크를 찾아 채우고, 발표자료 없이 올리면 안내합니다.

## 2026-12-22: 프로젝트 게시판으로 개편, 발표자료, 발표회

- 이름을 "서비스 쇼케이스"에서 "프로젝트 게시판"으로 바꿨습니다. 글 하나 = 프로젝트 하나, 필수 6개 항목은 같습니다.
- 발표자료(선택): 웹 슬라이드덱 HTML 파일(3MB 이내) 업로드 또는 링크(Google Slides 공유 링크는 임베드 주소로 바꿈). `PUT/GET /api/v1/posts/{id}/slides`. 올린 파일은 `Content-Security-Policy: sandbox`로 고유 출처 없이 내보내고 iframe에도 sandbox를 걸어 게시판 쿠키·저장소·화면에 손대지 못하게 합니다.
- 발표회: 발표할 프로젝트를 고르면 서버가 순서를 섞습니다(`secrets.SystemRandom`). 1인당 시간 기본 5분(1~60분), 시작·다음 사람·이전·시간 다시·남은 순서 섞기. 진행 중 섞기는 이미 발표한 사람과 지금 사람을 그대로 둡니다. 시간이 끝나면 알림(웹은 소리, 앱은 진동) 뒤 3초 있다가 자동으로 다음 사람(끌 수 있음). 화면이 여러 개여도 `expect_index`로 한 번만 넘어갑니다. 진행자 비밀번호로 조작하고, 상태는 서버에 있어 모든 화면이 2초마다 맞춥니다.
- 웹: 등록·수정 폼에 발표자료, 상세·발표 화면에 슬라이드 뷰어(전체 화면), `/present` 발표회 목록·만들기, `/present/{id}` 진행 화면(단축키 → ← Space).
- 앱: 같은 기능(파일은 기기에서 골라 올림, 발표 중 화면 꺼짐 방지), 릴리스 APK 빌드.
- 원격 MCP에 `set_slides`, `list_presentations`, `get_presentation`. 플러그인 0.2.0: `set_slides`(로컬 .html 파일 경로), `create_post(slides_url=)`, post 스킬이 5분 발표용 슬라이드덱을 만들어 올리는 순서.
- 에이전트용 프롬프트와 llms.txt가 발표자료 만들기를 안내합니다.

## 2026-12-22: 플러그인 0.1.3, CLI 0.2.1이 API v1을 씀

- 플러그인 MCP 서버(stdio)와 CLI가 `/api/posts` 대신 `/api/v1/posts`를 씁니다. 응답 형식은 같고, 옛 경로는 이전 버전을 위해 계속 남겨 둡니다.

## 2026-12-22: 프런트엔드·백엔드 분리, React 웹, Expo 앱, API v1, 원격 MCP

### 백엔드 (`web/` → `backend/`, 패키지 `board_api`)
- 서버 렌더링(Jinja2)을 걷어 내고 API 서버로 바꿨습니다. 검증·권한·출력 규칙은 `service.py` 한 곳에 두고 REST와 MCP가 같이 씁니다.
- REST API v1 (`/api/v1`): 목록·상세·등록·수정·삭제·댓글에 더해 비밀번호 확인(`POST /posts/{id}/auth`), 메타 정보(`/meta`), 조회수 기록(`?track=true`), 영상 정보(`video.kind/embed_url/thumbnail_url`)를 추가했습니다. OpenAPI 문서는 `/api/docs`.
- 이전 경로 `/api/posts…`는 같은 동작으로 남겨 두어 플러그인 0.1.x와 CLI가 그대로 동작합니다.
- 원격 MCP `/mcp` (Streamable HTTP, stateless): 설치 없이 주소만으로 에이전트가 붙습니다. 관리자 토큰을 `Authorization`으로 넘기면 비밀번호 없이 수정·삭제됩니다.
- pytest 13개 (REST·MCP).

### 웹 (`frontend/`, 새로 추가)
- React 19 + Vite + React Router로 목록·검색·등록·상세·수정·삭제·댓글을 다시 만들었습니다. 수정은 비밀번호를 먼저 확인한 뒤 폼을 엽니다.

### 앱 (`mobile/`, 새로 추가)
- Expo SDK 58 앱. 목록(검색·새로 고침·무한 스크롤), 상세(YouTube·Vimeo·mp4 재생), 등록·수정·삭제, 댓글, 프롬프트 복사. 비밀번호는 기기 보안 저장소에 저장합니다.

### 배포
- Vercel Services(베타)로 웹과 API를 한 프로젝트에 배포합니다. 프로젝트 root directory를 저장소 루트로, framework를 `services`로 바꿨습니다.

## 2026-12-22: 데모 영상 녹화와 "프롬프트 복사" 버튼

데모 영상이 없을 때 에이전트가 "올릴 수 없다"고 멈추지 않고, 서비스를 직접 녹화하거나 사용자가 녹화하도록 준비하게 바꿨습니다.

### 게시판
- 목록 첫 화면과 등록 화면에 "코딩 에이전트에게 맡기기" 영역과 **프롬프트 복사** 버튼을 넣었습니다. 같은 프롬프트를 `/prompt.txt`로도 제공합니다.
- `/llms.txt`에 "데모 영상이 없을 때" 순서를 추가했습니다: 기존 영상 확인 → 에이전트 녹화 또는 사용자 시연 녹화 → YouTube나 GitHub 릴리스에 올리기(공개 전 확인).
- .mp4·.webm 데모 영상은 목록 카드에 첫 장면을 보여 줍니다. 전에는 "▶ 데모 영상" 자리표시만 나왔습니다.
- 등록 폼에 영상이 없을 때의 안내(에이전트 프롬프트, OS 녹화 단축키)를 넣었습니다.

### CLI 0.2.0
- `showcase record <주소>`: 헤드리스 브라우저로 자동 둘러보며 녹화하거나, `--interactive`로 창을 띄워 사용자가 직접 시연합니다. 결과는 .webm 파일과 장면 캡처입니다.
- `showcase upload-demo <파일>`: GitHub 릴리스 `showcase-demo`에 영상을 올리고 재생 주소를 출력합니다.
- `post`에서 데모 영상이 비면 녹화 명령을 안내합니다.

### 플러그인 0.1.2
- `showcase:post` 스킬에 "데모 영상이 없을 때: 녹화하기" 단계를 추가했습니다. Claude가 녹화한 뒤 장면 캡처로 결과를 확인하고, 직접 시연 녹화도 안내합니다.
- MCP 서버 안내문과 `create_post` 설명에 같은 원칙을 넣었습니다.

## 2026-12-22: CLI와 llms.txt

### CLI 0.1.0 (새로 추가, `cli/`)
- `showcase` 명령: `list`, `show`, `post`, `edit`, `delete`, `comment`, `check`, `open`, `config`, 모두 `--json` 지원
- `post --from-repo`: `showcase:post` 스킬처럼 git 원격·gh·README에서 확인되는 값만 채우고, 빈 항목은 묻고, 중복과 링크를 점검한 뒤 확인을 받아 게시
- `check`: 배포·GitHub·데모 영상 링크를 GET으로 점검, 깨진 링크가 있으면 종료 코드 1
- 글 비밀번호를 `~/.showcase-board`에 저장하고, 플러그인이 저장한 비밀번호도 읽음
- 설치: `uv tool install "git+https://github.com/shain1912/board#subdirectory=cli"`

### 게시판
- `/llms.txt` 추가: 항목 규칙, 에이전트가 지킬 것, JSON API, 플러그인·CLI 안내, 최근 소개된 서비스 30개

## 0.1.1 (2026-12-22)

실배포 테스트에서 찾은 문제를 고쳤습니다. 자세한 내용은 [테스트 보고서](docs/test-report/README.md)를 보세요.

### 플러그인
- `showcase:post` 스킬이 배포 링크를 HEAD(`curl -I`)가 아니라 GET으로 점검합니다. HEAD를 거절(405)하는 서버의 멀쩡한 링크를 깨졌다고 판단하던 문제를 고쳤습니다.

### 게시판
- 삭제 팝업에서 "삭제 확인" 버튼이 세로로 깨지고, 틀린 비밀번호 오류가 팝업 뒤에 가려지던 문제를 고쳤습니다.
- HEAD 요청을 GET처럼(본문 없이) 처리합니다. 링크 점검기와 모니터링 도구가 405 대신 200을 받습니다.
- 데모 영상 링크 표시에 영상 ID까지 나옵니다(`youtube.com/watch?v=…`).
- 웹 폼에서 들어온 줄바꿈(`\r\n`)을 `\n`으로 통일해 저장합니다.

## 0.1.0 (2026-12-22)

첫 공개 버전입니다.

### 플러그인
- 스킬 3개: `showcase:post`(서비스 소개 글 올리기), `showcase:update`(수정·링크 점검·삭제), `showcase:browse`(둘러보기·검색·피드백 댓글)
- MCP 서버 `board`: `list_posts`, `get_post`, `create_post`, `update_post`, `delete_post`, `add_comment`
- 글 비밀번호를 자동으로 만들어 `${CLAUDE_PLUGIN_DATA}`에 저장하고, 수정·삭제에 다시 씁니다.
- 사용자 설정: 게시판 주소, 댓글 작성자 이름, 관리자 토큰(선택, 자격 증명 저장소에 보관)

### 게시판
- 웹 서비스 쇼케이스: 서비스 이름·저자·설명·GitHub·배포 링크·데모 영상을 모두 필수로 받습니다.
- 카드형 목록과 YouTube 썸네일, 상세 페이지의 YouTube·Vimeo·mp4 임베드, 검색, 댓글
- 글마다 비밀번호로 수정·삭제, 관리자 토큰은 모든 글에 적용
- JSON API(읽기 공개, 쓰기는 글 비밀번호 또는 관리자 토큰)
- Vercel + Neon Postgres 배포, 로컬은 SQLite
