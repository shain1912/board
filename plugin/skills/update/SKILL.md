---
name: update
description: 프로젝트 게시판 게시판에 이미 올라간 소개 글을 고치거나 링크를 점검한다. "게시판 글 수정", "배포 주소 바뀌었어", "데모 영상 교체", "소개 글 업데이트", "쇼케이스 링크 깨졌는지 봐줘", "글 삭제해줘" 같은 요청에 쓴다. board MCP의 get_post / update_post / delete_post를 사용한다.
---

# 쇼케이스 글 수정·점검

## 대상 글 찾기

1. 사용자가 글 번호나 주소(`.../posts/<id>`)를 줬으면 그 id를 쓴다.
2. 아니면 `list_posts(query=<서비스 이름 또는 저자>)`로 찾는다. 후보가 여럿이면 번호·제목·저자를 보여 주고 고르게 한다.
3. `get_post(id)`로 현재 내용을 읽는다.

## 권한

글마다 비밀번호가 있다. 이 컴퓨터에서 MCP로 올린 글은 비밀번호가 저장돼 있어 자동으로 쓰인다 (`get_post`의 `password_saved_locally`가 true).
false인 글(웹이나 다른 컴퓨터에서 올린 글)은 사용자에게 그 글의 비밀번호를 받아 `password`로 넘긴다. 비밀번호가 틀리면 수정·삭제할 수 없다. 우회하려 하지 않는다.

## 수정

- 바뀌는 항목만 `update_post`에 넘긴다. 나머지는 그대로 둔다.
- 새 값은 `showcase:post` 스킬과 같은 규칙을 따른다. 6개 항목 모두 필수 형식이고, github_url은 github.com이어야 하며, 모르는 값은 지어내지 않는다.
- 설명을 다시 쓸 때는 기존 설명의 틀을 유지하고, 바뀐 기능만 반영한다.
- 수정 전에 **바뀌는 항목만 전/후로** 보여 주고 확인을 받는다. 예:
  ```
  배포 링크: https://old.vercel.app → https://new.vercel.app
  ```

## 링크 점검

글 하나 또는 전체 목록(`list_posts`를 페이지 끝까지)에 대해 `deploy_url`, `github_url`, `demo_url`을 확인한다.

```bash
curl -sL -o /dev/null -w "%{http_code}" --max-time 15 "<url>"
```

- 2xx/3xx면 정상이다. 4xx/5xx/타임아웃이면 깨진 링크로 표로 보고한다 (글 번호 | 서비스 | 항목 | 상태).
- YouTube는 봇 요청에 다른 코드를 줄 수 있으니 `https://www.youtube.com/oembed?url=<demo_url>`이 200인지로 판단한다.
- 깨진 링크를 자동으로 고치지 않는다. 새 주소를 사용자에게 받아 수정한다.

## 삭제

`delete_post`는 되돌릴 수 없다. 글 제목과 저자를 보여 주고 **명시적으로 확인받은 뒤에만** 호출한다.
