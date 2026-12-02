# AI 문맥 검수 Worker 배포 가이드

알림톡 검수 앱은 룰 검수만으로 동작한다. AI 문맥 검수(우회 광고 뉘앙스 확인 + 통과 문장 2안)는
Gemini를 호출하는 이 Worker를 붙였을 때만 켜진다. Gemini 키는 Worker 시크릿에만 두고 브라우저에는 내려보내지 않는다.

## 준비물

- Cloudflare 계정 (무료 플랜으로 충분)
- Gemini API 키 — Google AI Studio(https://aistudio.google.com/apikey)에서 발급
- Node 18 이상 (npx로 wrangler 실행. 전역 설치 불필요)

## 1. 배포

```sh
cd worker
npx wrangler login                      # 브라우저로 Cloudflare 로그인
npx wrangler secret put GEMINI_API_KEY  # 발급받은 키를 붙여넣고 Enter
npx wrangler deploy
```

배포가 끝나면 주소가 나온다.

```
https://alimtalk-checker-ai.<계정 서브도메인>.workers.dev
```

## 2. 하루 3회 제한을 IP별로 유지하기 (선택)

KV를 붙이지 않으면 제한이 Worker 인스턴스 메모리에만 남아 인스턴스가 바뀌면 초기화된다.
공개 주소에 올릴 때는 KV를 붙인다.

```sh
npx wrangler kv namespace create QUOTA
```

출력된 `id`를 `wrangler.toml`의 `[[kv_namespaces]]`에 넣고 주석을 푼 뒤 다시 배포한다.

```toml
[[kv_namespaces]]
binding = "QUOTA"
id = "발급받은_id"
```

```sh
npx wrangler deploy
```

## 3. 프론트 연결

`docs/config.js`(저장소) 또는 `web/config.js`(로컬)에서 주소를 넣는다.

```js
window.ALIMTALK_CONFIG = {
  aiEndpoint: "https://alimtalk-checker-ai.<계정 서브도메인>.workers.dev/check",
  aiLimitPerDay: 3,
};
```

비워 두면 앱은 "AI 심층 검수는 API 연결 후 활성화됩니다" 안내만 보여 주고, 가짜 결과를 만들지 않는다.
주소를 넣고 커밋하면 GitHub Pages에 다시 올라간다.

## 4. 확인

```sh
# 상태 확인 (키 설정 여부 포함)
curl -s https://alimtalk-checker-ai.<서브도메인>.workers.dev/health

# 실제 호출
curl -s -X POST https://alimtalk-checker-ai.<서브도메인>.workers.dev/check \
  -H 'Content-Type: application/json' \
  -H 'Origin: https://wjddytpq27.github.io' \
  -d '{"body":"#{이름}님, 주문하신 상품이 오늘 출고되었습니다.","buttons":[{"type":"DS","name":"배송 조회","link":""}],"template_type":"BA","extra":""}'
```

정상 응답은 `{"ok":true,"context":{...},"rewrites":[...],"quota":{...}}` 형태다.

## 5. 응답과 오류

| 상태 | 의미 | 앱 화면 |
| --- | --- | --- |
| 200 | 정상 | 위험 요약과 2안 표시 |
| 400 | 본문이 비었거나 형식 오류 | "AI 검수에 연결하지 못했습니다" |
| 403 | `ALLOWED_ORIGINS`에 없는 사이트 | 같음 |
| 429 | 오늘 무료 호출 소진 | "오늘 무료 호출을 모두 사용했습니다" |
| 503 | `GEMINI_API_KEY` 미설정 | "AI 키가 설정되지 않았습니다" |

`DAILY_LIMIT`(기본 3)과 `GEMINI_MODEL`(기본 `gemini-2.5-flash`)은 `wrangler.toml`의 `[vars]`에서 바꾼다.
모델 이름과 무료 한도는 Google 쪽 정책이 바뀔 수 있으니 배포 전에 사용 가능한 모델인지 확인한다.

## 6. 보안과 비용

- Gemini 키는 `wrangler secret`로만 넣는다. 저장소, `config.js`, 브라우저 어디에도 두지 않는다.
- 본문은 요청을 처리하는 동안에만 쓰고 저장하지 않는다. Worker 로그에 본문을 남기지 않는다.
- CORS는 `ALLOWED_ORIGINS`에 적은 주소만 허용한다. 공개 배포 주소를 바꾸면 여기도 같이 고친다.
- Workers 무료 플랜은 하루 10만 요청까지다. Gemini 무료 한도는 모델마다 다르므로 콘솔에서 확인한다.
- 비용이 걱정되면 `DAILY_LIMIT`을 낮추고, KV 대신 Cloudflare의 Rate Limiting 규칙을 함께 쓴다.

## 7. 다시 배포할 때

```sh
cd worker
npx wrangler deploy        # 코드 수정 반영
npx wrangler secret put GEMINI_API_KEY   # 키를 바꿀 때만
```

Worker 주소가 바뀌지 않으면 프론트 설정은 그대로 둔다.
