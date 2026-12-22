# 변경 기록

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
