/* 알림톡 검수 — 화면 설정.
   AI 문맥 검수를 쓰려면 Cloudflare Worker 주소를 넣는다. 비워 두면 안내 문구만 보인다. */
window.ALIMTALK_CONFIG = {
  aiEndpoint: "https://alimtalk-checker-ai.wjddytpq27.workers.dev/check",
  aiLimitPerDay: 3,
};
