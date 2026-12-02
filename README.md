# 알림톡 검수

카카오 알림톡 템플릿을 보내기 전에 반려 사유를 확인하는 도구입니다.
본문·버튼·부가정보를 넣으면 규칙 12개로 점검하고, 고칠 문장과 수정본을 보여 줍니다.
서버 없이 브라우저에서만 동작하며, 입력한 문구를 저장하지 않습니다.

- 공개 주소: https://wjddytpq27.github.io/alimtalk-checker/
- 저장소: https://github.com/wjddytpq27/alimtalk-checker

## 무엇을 보나

| 항목 | 확인하는 것 |
| --- | --- |
| 광고성 문구 | 할인·쿠폰·이벤트·특가·사은품. 결제·발급·당첨 사실만 있는 문장은 참고로 낮춤 |
| 구매 유도·긴급 | 지금 구매, 선착순, 서두르세요. VIP 전용·깜짝 혜택·더 알아보기 같은 우회 표현 포함 |
| 앱·채널 유도 | 앱 설치, 채널 추가, 수신 동의 |
| 최상급·보장 | 최고, 무조건, 100%, 보장 |
| 변수 개수·구성 | 고유 변수 40개 초과, 변수만 있는 본문, 연속 배치, 비중 70% 초과 |
| 변수 표기 | `#{이름}` 형식 오류, 공백, 빈 변수, 괄호 누락·중복, `#` 누락, 이름 20자 초과 |
| 글자수 | 본문 1,000자 차단·900자 경고, 부가정보 500자 |
| 특수문자·이모지 | 이모지 3개 이상, 장식 문자, 반복 문장부호 |
| 줄바꿈·가독성 | 빈 줄 반복, 80자 초과 줄, 20줄 초과 |
| 버튼 규칙 | 5개 초과, 이름 14자 초과·중복·누락, 지원하지 않는 타입, 버튼 이름의 구매 유도, 유형과 맞지 않는 AC 버튼 |
| 링크 URL | http·https 누락, 공백, localhost·IP, 도메인 변수, 경로 중간 변수 |
| 정보성 목적 | 주문·배송·예약 같은 발송 목적, 받는 사람과 근거가 드러나는지 |

템플릿 유형(기본형·부가정보형·채널추가형·복합형)을 고르면 유형별 규칙도 함께 봅니다.

- 부가정보형·복합형: 부가정보 필요, 500자 이하, 변수 사용 불가
- 채널추가형·복합형: AC(채널 추가) 버튼 1개 필요
- 기본형·부가정보형: AC 버튼을 붙이면 유형 불일치 경고

판정은 차단이 하나라도 있으면 **반려 유력**, 경고만 있으면 **수정 권장**, 없으면 **통과 가능**입니다.
`참고`는 판정에 넣지 않고 사용자가 직접 판단하도록 남깁니다. 심사 결과를 보장하지 않습니다.

## 화면

- 본문·부가정보·버튼 입력, 샘플 4종
- 카카오톡 말풍선 미리보기(유형에 따라 부가정보·버튼 표시)
- 판정, 지적 항목(같은 항목은 묶어서 표시), 본문에서 걸린 곳 표시
- 수정본 초안과 복사
- 유형 확인 표, 검사 항목 12개 상태
- AI 문맥 검수 · 2안 제안 (Worker 연결 시)

## 구조

```
docs/                 정적 사이트 원본 (배포는 gh-pages 브랜치 루트로 복사)
  index.html
  styles.css
  app.js              화면 로직
  engine.js           룰 엔진 (순수 JS)
  lexicon.js          어휘 사전 — 파이썬에서 생성 (직접 고치지 않음)
  samples.js          샘플 — 파이썬에서 생성 (직접 고치지 않음)
  config.js           AI 엔드포인트 설정
checker/              룰 엔진 원본 (파이썬)
  lexicon.py          금지 표현, 검사 항목, 한도
  engine.py           판정, span, 수정 예시, 수정본
  samples.py          샘플 4종
app.py                로컬 서버 + JSON API (표준 라이브러리)
worker/               Cloudflare Worker (Gemini 문맥 검수)
  index.js
  wrangler.toml
  DEPLOY.md
tests/                파이썬 단위 테스트 (엔진 40 + API 13 + 프로급 20 = 73)
tools/
  gen_web_data.py     lexicon.py·samples.py → docs/lexicon.js·samples.js
  parity_check.py     파이썬 엔진 ↔ JS 엔진 판정 대조
  worker_test.py      Worker 실행 테스트 (브라우저 런타임, Gemini는 가짜 응답)
  web_check.py        실제 브라우저 화면·흐름·스크린샷
  qa_copy.py          카피·UI 자체 점검 (이모지·번역투·그라데이션 등)
```

## 로컬 실행

```sh
./run.sh                  # http://127.0.0.1:8787
```

정적 파일만 열어도 된다(파일을 직접 열거나 `docs/`를 아무 정적 서버로 서빙). AI 검수를 쓰려면 `docs/config.js`의 `aiEndpoint`를 Worker 주소로 바꾼다.

## 룰을 고칠 때

룰은 파이썬 한 곳(`checker/lexicon.py`, `checker/engine.py`)에서만 고치고, 웹 데이터는 생성한다.

```sh
python3 tools/gen_web_data.py          # docs/lexicon.js, docs/samples.js 갱신
python3 -m unittest discover -s tests  # 73개
python3 tools/parity_check.py          # 두 엔진 대조 (브라우저 실행, playwright 필요)
```

`engine.py` 로직을 고치면 `docs/engine.js`도 같은 규칙으로 고친 뒤 `parity_check.py`로 두 엔진 판정이 같은지 확인한다.
배포: Pages는 `gh-pages` 브랜치 루트를 서빙한다(`main`의 `docs/`와 같은 파일).
Pickle의 GitHub 연결 토큰에는 Pages 권한이 없어 `main` `/docs` 소스로 바꾸는 API 호출이 403이었다.
그래서 `docs/`를 고치면 `gh-pages` 브랜치도 같이 갱신해야 사이트에 반영된다:

```
rm -rf /tmp/pages-sync && mkdir /tmp/pages-sync && cd /tmp/pages-sync
git init -q -b gh-pages && git remote add origin https://github.com/wjddytpq27/alimtalk-checker.git
cp -r /workspace/repo/alimtalk-checker/docs/. . && touch .nojekyll
git add -A && git -c user.name=정요셉 -c user.email=wjddytpq27@users.noreply.github.com commit -qm deploy && git push -f origin gh-pages
```

공개 주소: https://wjddytpq27.github.io/alimtalk-checker/

## AI 문맥 검수 (선택)

`worker/`는 Gemini로 ① 룰이 놓치는 우회 광고 뉘앙스·발송 맥락 ② 통과 가능한 수정 2안을 만든다.
하루 3회 무료, IP별 제한, CORS 허용 목록, 키는 Worker 시크릿에만 둔다.
배포 방법은 [worker/DEPLOY.md](worker/DEPLOY.md) 참고.

- 엔드포인트가 비어 있으면 화면은 "AI 심층 검수는 API 연결 후 활성화됩니다"만 보여 준다. 가짜 결과를 만들지 않는다.
- AI 제안은 참고용이고, 룰 검수 결과를 대체하지 않는다.

## 범위

- 카카오 비즈니스 채널 연동, 템플릿 자동 등록, 발송 대행은 넣지 않았다.
- 회원가입·결제·검수 이력 저장은 없다.
- 유형별 총 길이 기준은 카카오비즈니스 콘솔 안내와 다를 수 있어 참고로만 표시한다.
- 카카오 심사 결과를 보장하지 않는다.
