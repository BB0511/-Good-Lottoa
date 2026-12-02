끼끼의 픽 - 메커니즘 통합 패키지

기존 화면과 기능을 유지하면서 다음 구성요소를 추가했습니다.
- 사용자 후기: reviews.html (Firebase Firestore 연동)
- 휴대폰 푸시 등록: notification-setup.html
- Firebase 백그라운드 알림: firebase-messaging-sw.js
- 주간 푸시 서버: firebase/functions/index.js (매주 토요일 23:30 한국시간)
- Firestore 보안 규칙: firebase/firestore.rules
- Firebase 설정 예시: firebase/firebase-config.example.js
- 기존 자동 회차/판매점 업데이트 workflow와 Python 스크립트 유지

반드시 읽을 문서: SETUP_BACKEND_필수.txt

중요한 한계
Firebase 프로젝트 생성, VAPID 키, Firestore/Functions 배포는 계정 소유자의 권한이 필요합니다. 이 항목들은 코드만으로 자동 생성할 수 없으며 현재 ZIP에는 비밀키나 사용자 프로젝트 설정값을 포함하지 않습니다. Firebase 설정 전에는 후기/푸시가 실제 서비스로 작동하지 않습니다.
개인 저장 복권의 자동 당첨 푸시는 아직 서버 동기화/사용자 인증 설계가 구현되지 않았습니다.
동행복권 실 API, pyony.com 판매점 수집, GitHub Actions, 실제 카메라/푸시의 실환경 검증은 별도 수행해야 합니다.
