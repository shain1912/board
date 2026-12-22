# 서비스 쇼케이스 앱 (Expo)

게시판 백엔드의 REST API(`/api/v1`)를 쓰는 Android·iOS 앱입니다. Expo SDK 58, Expo Router.

| 화면 | 기능 |
|---|---|
| 목록 (`/`) | 검색, 당겨서 새로 고침, 끝까지 내리면 다음 쪽, "프롬프트 복사"(에이전트용) |
| 상세 (`/posts/[id]`) | 데모 영상(YouTube·Vimeo는 WebView, .mp4·.webm은 expo-video), 링크 열기, 댓글 |
| 등록 (`/posts/new`) | 서버 검증 메시지를 그대로 표시, 비밀번호는 기기 보안 저장소(expo-secure-store)에 저장 |
| 수정 (`/posts/[id]/edit`) | 이 기기에서 올린 글은 저장된 비밀번호로 바로 열림, 아니면 `/auth`로 확인 |
| 삭제 | 비밀번호 입력 → 확인 대화상자 |

## 실행

```bash
npm install
npx expo start            # Expo Go로 QR 스캔, 또는 a 키로 Android 에뮬레이터
```

API 주소는 `EXPO_PUBLIC_API_URL` > `app.json`의 `extra.apiUrl`(운영: `https://board-psi-cyan.vercel.app/api/v1`) 순서로 정합니다.

로컬 백엔드에 붙일 때, Android 17(API 37) 에뮬레이터는 앱이 사설 주소(`10.0.2.2`)로 나가는 연결을 막으므로 `adb reverse`로 기기의 127.0.0.1에 연결합니다.

```bash
adb reverse tcp:8000 tcp:8000
EXPO_PUBLIC_API_URL=http://127.0.0.1:8000/api/v1 npx expo start --android --localhost
```

## 검사

```bash
npx tsc --noEmit
npx expo lint
```

Orca 에뮬레이터(Medium_Phone_API_37)에서 `orca emulator tap/type/ax`로 등록·검증 오류·상세·댓글·수정·검색·삭제 흐름을 확인했습니다. [테스트 보고서](../docs/test-report/v2.md)
