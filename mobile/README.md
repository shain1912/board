# 프로젝트 게시판 앱 (Expo)

게시판 백엔드의 REST API(`/api/v1`)를 쓰는 Android·iOS 앱입니다. Expo SDK 58, Expo Router.

| 화면 | 기능 |
|---|---|
| 목록 (`/`) | 검색, 당겨서 새로 고침, 끝까지 내리면 다음 쪽, "프롬프트 복사"(에이전트용) |
| 상세 (`/posts/[id]`) | 데모 영상(YouTube·Vimeo는 WebView, .mp4·.webm은 expo-video), 발표자료(WebView, 링크는 브라우저로), 링크 열기, 댓글 |
| 등록 (`/posts/new`) | 서버 검증 메시지를 그대로 표시, 발표자료(.html 파일 고르기 또는 링크), 비밀번호는 기기 보안 저장소(expo-secure-store)에 저장 |
| 발표회 (`/present`) | 발표할 프로젝트 고르기, 1인당 시간, 진행자 비밀번호 → 순서를 섞어 만들기, 최근 발표회 |
| 발표 (`/present/[id]`) | 지금 발표자·남은 시간(1분 전 진동, 끝나면 진동 후 자동으로 다음 사람), 발표자료, 시작·다음·이전·시간 다시·남은 순서 섞기, 화면 꺼짐 방지 |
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

## Android APK 빌드 (Expo Go 없이 설치)

```bash
npx expo prebuild --platform android --no-install   # android/ 생성(저장소에는 넣지 않음)
cd android
./gradlew app:assembleRelease -PreactNativeArchitectures=x86_64   # 에뮬레이터용. 실기기는 arm64-v8a
# → android/app/build/outputs/apk/release/app-release.apk
```

- JDK 17 이상(Android Studio의 `jbr`)과 Android SDK가 필요합니다. 릴리스 APK는 JS 번들을 안에 넣어서 개발 서버 없이 돌고, 기본으로 운영 API를 씁니다.
- Windows에서는 react-native-worklets의 C++ 빌드 경로가 260자를 넘어 실패할 수 있습니다. 프로젝트를 짧은 경로(예: `C:\sb\m`)에 두고, `android/app/build.gradle`의 `android {` 안에 `externalNativeBuild { cmake { buildStagingDirectory = file("C:/c") } }`를 넣으면 됩니다(`subst` 드라이브는 Node가 실제 경로로 풀어 버려서 안 됩니다).
- 서명은 디버그 키입니다. 스토어에 올리려면 EAS Build나 자체 키로 서명하세요.

## 검사

```bash
npx tsc --noEmit
npx expo lint
```

Orca 에뮬레이터(Medium_Phone_API_37)에서 `orca emulator tap/type/ax`로 등록·검증 오류·상세·댓글·수정·검색·삭제 흐름과, 릴리스 APK로 발표자료 보기·발표회 만들기·타이머·다음 사람·섞기를 확인했습니다. [테스트 보고서](../docs/test-report/v2.md)
