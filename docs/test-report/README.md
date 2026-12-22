# 실배포 테스트 보고서 (2026-12-22)

> **결론: 45개 항목 모두 통과.** 처음 실행에서 2개 항목이 실패했고(삭제 팝업, 링크 점검), 경미한 문제 2건이 더 보였습니다.
> 네 건 모두 고쳐 배포(`55ab5ce`, 플러그인 0.1.1)한 뒤 실제 게시판에서 다시 확인했습니다. 테스트 글은 모두 지웠습니다.

- 대상: https://board-psi-cyan.vercel.app (Vercel + Neon Postgres)
- 플러그인: GitHub 마켓플레이스(`shain1912/board`)에서 설치한 `showcase@showcase` 0.1.0 → 0.1.1
- 도구: Claude Code(플러그인 MCP 도구·스킬 직접 호출), Playwright + Microsoft Edge 헤드리스, curl, httpx

| 구분 | 항목 수 | 수정 후 통과 |
|---|---:|---:|
| [1. 플러그인 설치·구성](#1-플러그인-설치구성) | 6 | 0 |
| [2. 스킬 showcase:post](#2-스킬-showcasepost) | 4 | 1 |
| [3. MCP 도구](#3-mcp-도구) | 8 | 0 |
| [4. 웹 화면](#4-웹-화면) | 17 | 2 |
| [5. 보안·API](#5-보안api) | 10 | 1 |
| **합계** | **45** | **4** |

목차: [발견하고 고친 문제](#6-발견하고-고친-문제) · [참고](#7-참고)

---

## 1. 플러그인 설치·구성

```
$ claude plugin list
  ❯ showcase@showcase   Version: 0.1.0   Scope: user   Status: ✔ enabled

$ claude mcp list
plugin:showcase:board: uv run --quiet --frozen --directory …/plugins/cache/showcase/showcase/0.1.0/mcp board-mcp - ✔ Connected

$ claude plugin configure showcase@showcase
  ❯ board_url — 게시판 주소 (optional, not set → 기본값 사용)
  ❯ comment_author — 댓글 작성자 이름 (optional, not set → 기본값 사용)
  ❯ admin_token — 관리자 토큰 (선택) (optional, sensitive, set)

$ claude plugin details showcase@showcase
  Skills (3)  browse, post, update      MCP servers (1)  board      Always-on: ~501 tok

$ claude plugin validate ./plugin   → ✔ Validation passed
$ claude plugin validate .          → ✔ Validation passed

$ claude plugin update showcase@showcase
✔ Plugin "showcase" updated from 0.1.0 to 0.1.1 for scope user.
```

| # | 항목 | 확인한 결과 | 결과 |
|---|---|---|---|
| 1 | GitHub 마켓플레이스에서 설치 | showcase@showcase 0.1.0, user 범위, enabled | 통과 |
| 2 | MCP 서버 연결 | `plugin:showcase:board` ✔ Connected | 통과 |
| 3 | 옵션 미설정 시 동작 | board_url·comment_author를 비워도 기본값으로 연결 | 통과 |
| 4 | 관리자 토큰 저장 | sensitive 옵션으로 자격 증명 저장소에 저장 | 통과 |
| 5 | 매니페스트·마켓플레이스 검증 | `claude plugin validate` 두 곳 모두 통과 | 통과 |
| 6 | 플러그인 업데이트 | 0.1.0 → 0.1.1 | 통과 |

## 2. 스킬 showcase:post

"이 저장소를 쇼케이스에 올려줘" 흐름을 스킬 지시대로 따라갔습니다.

```
$ git remote get-url origin            → https://github.com/shain1912/board.git
$ gh repo view --json visibility,…     → PUBLIC, homepageUrl https://board-psi-cyan.vercel.app
$ README 안의 영상 링크                  → 없음 (스킬 규칙상 사용자에게 물어야 함)
$ curl -sI 배포 링크                     → 405   ← 문제 (GET은 200)
$ gh api user                           → shain1912
list_posts(query="서비스 쇼케이스")       → 0건, 중복 없음
```

| # | 항목 | 확인한 결과 | 결과 |
|---|---|---|---|
| 1 | 스킬 불러오기 | `showcase:post` 로드, 지시문 정상 | 통과 |
| 2 | 저장소 정보 수집 | GitHub URL 정규화, PUBLIC 확인, 저자 후보, 영상 링크 없음 판단 | 통과 |
| 3 | 배포 링크 점검 | 처음엔 HEAD 405로 오판 → 서버·스킬 수정 후 200 | **수정 후 통과** |
| 4 | 중복 확인 후 게시 | list_posts 0건 → create_post로 #4 게시, 비밀번호 자동 생성 | 통과 |

데모 영상 주소는 저장소에 없어서 원래는 사용자에게 물어야 합니다. 테스트라서 공개 샘플 영상을 쓰고 제목에 `[테스트]`를 붙였습니다.

## 3. MCP 도구

| # | 도구 | 확인한 결과 | 결과 |
|---|---|---|---|
| 1 | `create_post` | #4 작성, 비밀번호 자동 생성·로컬 저장, 글 주소 반환 | 통과 |
| 2 | `create_post` 입력 오류 | gitlab 주소·스킴 없는 URL → "GitHub 링크는 github.com 주소여야 합니다 / 배포 링크는 http(s)://로 시작하는 주소여야 합니다" | 통과 |
| 3 | `update_post` (비밀번호 생략) | 저장된 비밀번호로 제목 수정 | 통과 |
| 4 | `add_comment` | 작성자 기본값 Claude로 등록 | 통과 |
| 5 | `get_post` | 웹에서 쓴 #5는 `password_saved_locally: false` | 통과 |
| 6 | `delete_post` (관리자 토큰) | 비밀번호를 모르는 #5를 플러그인 설정의 관리자 토큰만으로 삭제 | 통과 |
| 7 | `delete_post` (저장된 비밀번호) | #4 삭제 | 통과 |
| 8 | `list_posts` | 정리 후 total 0 | 통과 |

## 4. 웹 화면

8번은 수정 전 화면이고, 같은 장면의 수정 후 모습은 17번입니다.

| | |
|---|---|
| **1. 메인 목록**: MCP로 올린 글이 카드로 표시되고 YouTube 썸네일이 보임<br><img src="shots/01-home.png" width="420"> | **2. 상세: YouTube 임베드**: 영상, 링크 3종, 설명 줄바꿈, MCP 댓글<br><img src="shots/02-detail-youtube.png" width="420"> |
| **3. 서비스 등록 폼**: 6개 항목과 비밀번호 모두 필수<br><img src="shots/03-new-form.png" width="420"> | **4. 서버 검증**: 빈 항목, gitlab 주소, 잘못된 URL, 짧은 비밀번호를 한 번에 알려 주고 입력값 유지<br><img src="shots/04-validation-errors.png" width="420"> |
| **5. 웹 폼으로 등록 (Vimeo)**: 등록 즉시 상세로 이동, Vimeo 플레이어 표시<br><img src="shots/05-web-post-vimeo.png" width="420"> | **6. 틀린 비밀번호로 수정**: 거절되고 입력한 내용은 그대로<br><img src="shots/06-edit-wrong-password.png" width="420"> |
| **7. 맞는 비밀번호로 수정**: 제목 반영, 수정 시각 표시<br><img src="shots/07-edit-ok.png" width="420"> | **8. 틀린 비밀번호로 삭제 (수정 전)**: 글은 남았지만 버튼이 깨지고 오류가 가려짐<br><img src="shots/08-delete-wrong-password.png" width="420"> |
| **9. 웹 댓글**<br><img src="shots/09-web-comment.png" width="420"> | **10. 목록: 글 2개**: Vimeo 글은 썸네일 대신 자리표시<br><img src="shots/10-home-two-posts.png" width="420"> |
| **11. 검색**: "Vimeo"로 설명에 단어가 있는 글 2개<br><img src="shots/11-search.png" width="420"> | **15. 링크 표시 (수정 후)**: 데모 영상 주소에 영상 ID까지 표시<br><img src="shots/15-fixed-link-label.png" width="420"> |
| **16. 삭제 팝업 (수정 후)**: 비밀번호 칸과 버튼이 한 줄<br><img src="shots/16-delete-popup.png" width="420"> | **17. 틀린 비밀번호로 삭제 (수정 후)**: 오류가 팝업 안에 보임<br><img src="shots/17-delete-wrong-password-fixed.png" width="420"> |
| **18. 맞는 비밀번호로 웹에서 삭제**: 목록으로 이동, 해당 글은 404<br><img src="shots/18-delete-ok.png" width="420"> | **19. 정리 후 최종 상태**: 테스트 글 모두 삭제<br><img src="shots/19-final-empty.png" width="420"> |

모바일 (390px):

| 12. 목록 | 13. 상세 | 14. 등록 폼 |
|---|---|---|
| <img src="shots/12-mobile-home.png" width="220"> | <img src="shots/13-mobile-detail.png" width="220"> | <img src="shots/14-mobile-form.png" width="220"> |

## 5. 보안·API

```
PASS | 비밀번호 없이 API로 글 작성 | 기대 422 | 실제 422
PASS | 항목 누락으로 API 작성     | 기대 422 | 실제 422
PASS | 없는 글 비밀번호 없이 삭제   | 기대 404 | 실제 404
PASS | 비밀번호로 API 작성        | 기대 201 | 실제 201
PASS | 틀린 비밀번호로 수정        | 기대 403 | 실제 403
PASS | 틀린 비밀번호로 삭제        | 기대 403 | 실제 403
PASS | 가짜 관리자 토큰으로 삭제    | 기대 403 | 실제 403
PASS | 맞는 비밀번호로 삭제        | 기대 204 | 실제 204
PASS | HEAD / (링크 점검)         | 기대 200 | 실제 200   ← 수정 전 405
PASS | javascript: 데모 링크 거절  | 기대 422 | 실제 422
남은 글 수: 0
```

## 6. 발견하고 고친 문제

모두 커밋 `55ab5ce`로 배포했습니다.

### ① 삭제 팝업: 버튼이 세로로 깨지고 오류 문구가 가려짐

틀린 비밀번호로 삭제하면 "비밀번호가 맞지 않습니다"가 팝업 뒤에 숨어서 보이지 않았습니다. 오류를 팝업 안으로 옮기고, 버튼이 한 줄을 유지하게 했습니다.

| 수정 전 | 수정 후 |
|---|---|
| <img src="shots/08-delete-wrong-password.png" width="420"> | <img src="shots/17-delete-wrong-password-fixed.png" width="420"> |

### ② HEAD 요청에 405: 링크 점검이 멀쩡한 링크를 깨졌다고 판단

서버가 HEAD를 GET처럼(본문 없이) 처리하게 했고, `showcase:post` 스킬은 GET으로 확인하도록 바꿨습니다(플러그인 0.1.1). HEAD를 거절하는 다른 서비스도 있어서 스킬 쪽 수정도 필요합니다.

```
수정 전  HEAD https://board-psi-cyan.vercel.app → 405
수정 후  HEAD https://board-psi-cyan.vercel.app → 200
```

### ③ 데모 영상 링크 표시에서 영상 ID가 빠짐

`youtube.com/watch`까지만 보였습니다. 이제 전체 주소를 보여 주고, 길면 말줄임표로 줄입니다(15번 화면).

### ④ 웹 폼 줄바꿈이 `\r\n`으로 저장됨

화면에는 차이가 없지만 API로 읽으면 `\r\n`이 섞여 나왔습니다. 저장할 때 `\n`으로 통일합니다.

## 7. 참고

- **버그가 아닌 것으로 확인:** 모바일 상세를 기기 배율 2배로 찍으면 YouTube 플레이어가 왼쪽 위에 작게 그려졌습니다. iframe 크기는 312×175px로 정상이었고, 배율 1배로 찍으면 화면을 꽉 채웠습니다. 헤드리스 캡처의 외부 iframe 현상이라 13번은 배율 1배로 다시 찍었습니다.
- **알려진 제한:** 목록 카드 썸네일은 YouTube만 나오고, Vimeo·mp4는 "▶ 데모 영상" 자리표시입니다. 상세 페이지에서는 셋 다 재생됩니다.
- **테스트 데이터 정리:** 테스트 글 #4(MCP), #5·#6(웹), API 권한 확인용 글을 모두 삭제했습니다.
