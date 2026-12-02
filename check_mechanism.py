"""Offline structural checks for KkiKki Pick. Does not contact lottery servers."""
from pathlib import Path
import json, re, ast
ROOT=Path(__file__).resolve().parent
checks=[]
def check(name, ok, detail): checks.append((name,bool(ok),detail))
index=(ROOT/'index.html').read_text(encoding='utf-8')
update=(ROOT/'update.py').read_text(encoding='utf-8')
stores=(ROOT/'stores.py').read_text(encoding='utf-8')
sw=(ROOT/'sw.js').read_text(encoding='utf-8')
wf=(ROOT/'.github/workflows/update.yml').read_text(encoding='utf-8')
swf=(ROOT/'.github/workflows/update-stores.yml').read_text(encoding='utf-8')
# Python syntax
for f in ('update.py','stores.py'):
    try: ast.parse((ROOT/f).read_text(encoding='utf-8')); ok=True
    except SyntaxError: ok=False
    check(f'{f} 문법',ok,'Python AST 파싱')
# JSON
for f in ('stores.json','stores_detail.json','manifest.webmanifest'):
    try: json.loads((ROOT/f).read_text(encoding='utf-8')); ok=True
    except Exception: ok=False
    check(f'{f} 형식',ok,'JSON 파싱')
# app data
m=re.search(r'const\s+INITIAL_DATA\s*=\s*\{(.*?)\}\s*;',index,re.S)
rounds=[int(x) for x in re.findall(r'(\d+)\s*:',m.group(1))] if m else []
check('당첨번호 데이터',len(rounds)>=2 and rounds==sorted(set(rounds)),'회차 수: '+str(len(rounds)))
check('QR 파싱 로직','parseLottoQr' in index and 'BarcodeDetector' in index and 'qr.dhlottery.co.kr' in index,'QR 파서·카메라 인식 코드 존재')
check('당첨 비교 로직','scanHistory' in index and 'recordResult' in index,'저장 번호/당첨 비교 함수 존재')
check('서비스워커 등록',"serviceWorker.register('./sw.js')" in index,'브라우저 서비스워커 등록 코드 존재')
check('당첨금 업데이트','INITIAL_PRIZE_DATA' in index and 'prize_record' in update,'당첨금 수집·표시 연결 코드 존재')
check('공식 회차 API','dhlottery.co.kr/lt645' in update,'동행복권 API 주소 사용')
check('판매점 수집','pyony.com/lotto/win-stores' in stores,'판매점 자료 출처: pyony.com (공식 출처 아님)')
check('판매점 자동화','python stores.py' in swf and 'workflow_dispatch' in swf,'수동 실행 및 예약 workflow 존재')
check('주간 자동화','python update.py' in wf and '0 13 * * 6' in wf,'토요일 22:00 KST cron 설정 존재')
pushsw=(ROOT/'firebase-messaging-sw.js').read_text(encoding='utf-8') if (ROOT/'firebase-messaging-sw.js').exists() else ''
check('푸시 수신 처리','onBackgroundMessage' in pushsw and 'notificationclick' in pushsw,'Firebase 백그라운드 푸시 및 알림 클릭 처리 코드')
review=(ROOT/'reviews.html').read_text(encoding='utf-8') if (ROOT/'reviews.html').exists() else ''
check('앱 내 후기','firestore' in review and "collection('reviews')" in review and 'reviews.html' in index,'Firestore 후기 등록·목록 페이지 및 앱 진입 링크')
check('Firebase 서버 푸시','weeklyDrawNotice' in (ROOT/'firebase/functions/index.js').read_text(encoding='utf-8') and 'sendEachForMulticast' in (ROOT/'firebase/functions/index.js').read_text(encoding='utf-8'),'토요일 예약 Cloud Function과 등록 기기 토큰 발송 코드')
for name,ok,detail in checks: print(('PASS' if ok else 'FAIL')+' | '+name+' | '+detail)
print(f'\n결과: {sum(x[1] for x in checks)}/{len(checks)} 통과')
print('주의: 이 검사는 오프라인 구조 검사이며 외부 API, GitHub Actions, 카메라, 실제 푸시 알림을 실행하지 않습니다.')
