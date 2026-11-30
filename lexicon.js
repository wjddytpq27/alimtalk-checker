/* 알림톡 검수 — 어휘 사전.
   checker/lexicon.py 에서 tools/gen_web_data.py 로 생성합니다. 직접 고치지 마세요. */
(function (root) {
  "use strict";
  root.ALIMTALK_LEXICON = {
  "CHECK_META": [
    {
      "id": "ad_copy",
      "name": "광고성 문구",
      "desc": "할인, 쿠폰, 이벤트, 특가처럼 판매를 유도하는 표현"
    },
    {
      "id": "promo_urge",
      "name": "구매 유도·긴급 표현",
      "desc": "지금 구매, 선착순, 서두르세요처럼 행동을 재촉하는 표현"
    },
    {
      "id": "app_channel",
      "name": "앱·채널 유도",
      "desc": "앱 설치, 채널 추가, 수신 동의를 요구하는 표현"
    },
    {
      "id": "superlative",
      "name": "최상급·보장 표현",
      "desc": "최고, 반드시, 보장처럼 근거 없이 단정하는 표현"
    },
    {
      "id": "variables",
      "name": "변수 개수·구성",
      "desc": "변수 40개 초과, 본문 전체가 변수, 변수 연속 배치"
    },
    {
      "id": "var_format",
      "name": "변수 표기 형식",
      "desc": "#{이름} 형식 오류, 공백, 빈 변수, 괄호 누락"
    },
    {
      "id": "length",
      "name": "글자수",
      "desc": "본문 1,000자 제한과 900자 권고선"
    },
    {
      "id": "special",
      "name": "특수문자·이모지",
      "desc": "이모지, 장식 문자, 반복 느낌표"
    },
    {
      "id": "layout",
      "name": "줄바꿈·가독성",
      "desc": "빈 줄 반복, 긴 줄, 줄 수"
    },
    {
      "id": "buttons",
      "name": "버튼 규칙",
      "desc": "버튼 5개 초과, 이름 14자 초과, 지원하지 않는 타입"
    },
    {
      "id": "links",
      "name": "링크 URL 형식",
      "desc": "http·https 누락, 접속할 수 없는 주소, 링크 안 변수 위치"
    },
    {
      "id": "purpose",
      "name": "정보성 목적",
      "desc": "주문·배송·예약 같은 발송 목적이 드러나는지"
    }
  ],
  "LIMITS": {
    "body_chars": 1000,
    "body_warn_chars": 900,
    "variables": 40,
    "buttons": 5,
    "button_name": 14,
    "line_chars": 80
  },
  "PROMO_BLOCK": [
    [
      "지금 구매",
      "urge_purchase"
    ],
    [
      "지금 주문",
      "urge_purchase"
    ],
    [
      "바로 구매",
      "urge_purchase"
    ],
    [
      "구매하러",
      "urge_purchase"
    ],
    [
      "주문하러",
      "urge_purchase"
    ],
    [
      "구매 링크",
      "urge_purchase"
    ],
    [
      "구매하기",
      "urge_purchase"
    ],
    [
      "주문하기",
      "urge_purchase"
    ],
    [
      "장바구니",
      "urge_purchase"
    ],
    [
      "담아두세요",
      "urge_purchase"
    ],
    [
      "구경하세요",
      "urge_purchase"
    ],
    [
      "둘러보세요",
      "urge_purchase"
    ],
    [
      "만나보세요",
      "urge_purchase"
    ],
    [
      "확인해보세요",
      "urge_purchase"
    ],
    [
      "클릭하세요",
      "urge_purchase"
    ],
    [
      "터치하세요",
      "urge_purchase"
    ],
    [
      "서두르세요",
      "urge_urgency"
    ],
    [
      "서둘러",
      "urge_urgency"
    ],
    [
      "놓치지 마세요",
      "urge_urgency"
    ],
    [
      "놓치면 후회",
      "urge_urgency"
    ],
    [
      "마감 임박",
      "urge_urgency"
    ],
    [
      "마감이 임박",
      "urge_urgency"
    ],
    [
      "선착순",
      "urge_urgency"
    ],
    [
      "한정 수량",
      "urge_urgency"
    ],
    [
      "한정수량",
      "urge_urgency"
    ],
    [
      "품절 임박",
      "urge_urgency"
    ],
    [
      "오늘만",
      "urge_urgency"
    ],
    [
      "단 하루",
      "urge_urgency"
    ],
    [
      "마지막 기회",
      "urge_urgency"
    ],
    [
      "기간 한정",
      "urge_urgency"
    ],
    [
      "조기 마감",
      "urge_urgency"
    ],
    [
      "한정판",
      "urge_urgency"
    ],
    [
      "지금 아니면",
      "urge_urgency"
    ],
    [
      "이번 주만",
      "urge_urgency"
    ],
    [
      "이번 달만",
      "urge_urgency"
    ],
    [
      "최저가",
      "price_hype"
    ],
    [
      "초특가",
      "price_hype"
    ],
    [
      "특가",
      "price_hype"
    ],
    [
      "반값",
      "price_hype"
    ],
    [
      "파격",
      "price_hype"
    ],
    [
      "균일가",
      "price_hype"
    ],
    [
      "떨이",
      "price_hype"
    ],
    [
      "재고떨이",
      "price_hype"
    ],
    [
      "할인쿠폰",
      "price_hype"
    ],
    [
      "최대 할인",
      "price_hype"
    ],
    [
      "역대급",
      "price_hype"
    ]
  ],
  "FREEBIE_BLOCK": [
    [
      "1+1",
      "freebie"
    ],
    [
      "덤증정",
      "freebie"
    ],
    [
      "무료증정",
      "freebie"
    ],
    [
      "사은품",
      "freebie"
    ],
    [
      "쿠폰팩",
      "freebie"
    ]
  ],
  "PROMO_WARN": [
    [
      "신청하세요",
      "urge_purchase"
    ],
    [
      "참여하세요",
      "urge_purchase"
    ],
    [
      "응모하세요",
      "urge_purchase"
    ]
  ],
  "AD_WARN": [
    [
      "할인",
      "ad_general"
    ],
    [
      "세일",
      "ad_general"
    ],
    [
      "쿠폰",
      "ad_general"
    ],
    [
      "포인트 적립",
      "ad_general"
    ],
    [
      "적립금",
      "ad_general"
    ],
    [
      "무료배송",
      "ad_general"
    ],
    [
      "배송비 무료",
      "ad_general"
    ],
    [
      "이벤트",
      "ad_general"
    ],
    [
      "프로모션",
      "ad_general"
    ],
    [
      "기획전",
      "ad_general"
    ],
    [
      "페스타",
      "ad_general"
    ],
    [
      "럭키드로우",
      "ad_general"
    ],
    [
      "룰렛",
      "ad_general"
    ],
    [
      "출석체크",
      "ad_general"
    ],
    [
      "리뷰 이벤트",
      "ad_general"
    ],
    [
      "오픈 기념",
      "ad_general"
    ],
    [
      "신규 가입",
      "ad_general"
    ],
    [
      "추천",
      "ad_general"
    ],
    [
      "강추",
      "ad_general"
    ],
    [
      "베스트",
      "ad_general"
    ],
    [
      "인기 상품",
      "ad_general"
    ],
    [
      "화제",
      "ad_general"
    ],
    [
      "혜택",
      "ad_general"
    ],
    [
      "단독",
      "ad_general"
    ],
    [
      "깜짝",
      "ad_general"
    ],
    [
      "공짜",
      "ad_general"
    ]
  ],
  "APP_BLOCK": [
    [
      "앱 설치",
      "app_install"
    ],
    [
      "앱 다운로드",
      "app_install"
    ],
    [
      "앱을 설치",
      "app_install"
    ],
    [
      "다운로드 받으세요",
      "app_install"
    ],
    [
      "앱에서 확인",
      "app_install"
    ]
  ],
  "CHANNEL_WARN": [
    [
      "채널 추가",
      "channel_add"
    ],
    [
      "채널추가",
      "channel_add"
    ],
    [
      "친구 추가",
      "channel_add"
    ],
    [
      "친구추가",
      "channel_add"
    ],
    [
      "알림 받기",
      "channel_add"
    ],
    [
      "수신 동의",
      "channel_add"
    ],
    [
      "구독하기",
      "channel_add"
    ],
    [
      "팔로우",
      "channel_add"
    ]
  ],
  "SUPERLATIVE": [
    [
      "최고",
      "superlative"
    ],
    [
      "최상",
      "superlative"
    ],
    [
      "압도적",
      "superlative"
    ],
    [
      "완벽",
      "superlative"
    ],
    [
      "무조건",
      "superlative"
    ],
    [
      "100%",
      "superlative"
    ],
    [
      "국내 최초",
      "superlative"
    ],
    [
      "업계 1위",
      "superlative"
    ],
    [
      "유일무이",
      "superlative"
    ],
    [
      "보장",
      "superlative"
    ],
    [
      "확실한",
      "superlative"
    ]
  ],
  "AD_LABEL": [
    [
      "(광고)",
      "ad_label"
    ],
    [
      "[광고]",
      "ad_label"
    ],
    [
      "광고성 정보",
      "ad_label"
    ],
    [
      "무료수신거부",
      "ad_label"
    ],
    [
      "수신거부",
      "ad_label"
    ]
  ],
  "CIRCUMVENT": [
    [
      "vip 전용",
      "ad_general"
    ],
    [
      "vip전용",
      "ad_general"
    ],
    [
      "vip만",
      "ad_general"
    ],
    [
      "멤버십 전용",
      "ad_general"
    ],
    [
      "회원 전용",
      "ad_general"
    ],
    [
      "단골 전용",
      "ad_general"
    ],
    [
      "깜짝 혜택",
      "ad_general"
    ],
    [
      "깜짝 선물",
      "ad_general"
    ],
    [
      "깜짝 이벤트",
      "ad_general"
    ],
    [
      "더 알아보기",
      "ad_general"
    ],
    [
      "비밀 링크",
      "ad_general"
    ],
    [
      "단독 공개",
      "ad_general"
    ],
    [
      "선공개",
      "ad_general"
    ],
    [
      "오픈 특가",
      "price_hype"
    ],
    [
      "한정 특가",
      "price_hype"
    ],
    [
      "타임 세일",
      "price_hype"
    ],
    [
      "타임딜",
      "price_hype"
    ],
    [
      "핫딜",
      "price_hype"
    ],
    [
      "무료 체험",
      "ad_general"
    ],
    [
      "체험단",
      "ad_general"
    ],
    [
      "리뷰 남기면",
      "ad_general"
    ],
    [
      "리뷰 작성하면",
      "ad_general"
    ],
    [
      "공유하면",
      "ad_general"
    ],
    [
      "추천하면",
      "ad_general"
    ],
    [
      "초대하면",
      "ad_general"
    ],
    [
      "지금 확인하시면",
      "urge_purchase"
    ],
    [
      "지금 확인하면",
      "urge_purchase"
    ],
    [
      "확인하고 받아",
      "urge_purchase"
    ]
  ],
  "BUTTON_PROMO_BLOCK": [
    "지금 구매",
    "구매하기",
    "주문하기",
    "구매하러",
    "주문하러",
    "장바구니",
    "특가",
    "초특가",
    "최저가",
    "반값",
    "쿠폰 받기",
    "쿠폰받기",
    "무료",
    "사은품",
    "1+1",
    "선착순",
    "마감 임박",
    "마감임박",
    "럭키드로우",
    "이벤트 참여",
    "앱 설치",
    "앱설치"
  ],
  "BUTTON_PROMO_WARN": [
    "할인",
    "쿠폰",
    "이벤트",
    "혜택",
    "베스트",
    "인기",
    "추천",
    "깜짝",
    "더 알아보기",
    "보러 가기",
    "보러가기",
    "구경하기"
  ],
  "CATEGORY_FIX": {
    "urge_purchase": {
      "after": "주문하신 상품이 오늘 출고됩니다.",
      "note": "구매를 재촉하는 문장을 빼고 주문·배송 사실만 남깁니다."
    },
    "urge_urgency": {
      "after": null,
      "note": "마감·수량을 강조하는 문장은 광고성으로 분류됩니다."
    },
    "price_hype": {
      "after": "결제 금액: #{결제금액}원",
      "note": "결제 안내가 없는 문구라면 문장을 삭제합니다. 금액은 사실로만 표기합니다."
    },
    "freebie": {
      "after": null,
      "note": "사은품·증정을 알리는 문구는 광고성으로 분류됩니다."
    },
    "ad_general": {
      "after": "이번 달 결제 금액: #{결제금액}원",
      "note": "이벤트·쿠폰 문구는 광고성입니다. 발급·당첨 사실만 남깁니다."
    },
    "app_install": {
      "after": null,
      "note": "앱 설치 유도는 알림톡 심사에서 반려 사유입니다."
    },
    "channel_add": {
      "after": null,
      "note": "채널 추가 안내는 알림톡이 아닌 채널 메시지에서 합니다."
    },
    "superlative": {
      "after": null,
      "note": "근거 수치가 있으면 수치로 바꾸고, 없으면 삭제합니다."
    },
    "ad_label": {
      "after": null,
      "note": "광고 표기가 있는 문구는 알림톡으로 발송할 수 없습니다."
    }
  },
  "INFO_MARKERS": [
    "주문",
    "결제",
    "승인",
    "취소",
    "환불",
    "배송",
    "출고",
    "도착",
    "예약",
    "확정",
    "변경",
    "안내",
    "발급",
    "당첨",
    "만료",
    "소멸",
    "사용기간",
    "잔액",
    "영수증",
    "청구",
    "접수",
    "완료",
    "운송장",
    "수령",
    "방문",
    "픽업",
    "지급",
    "정산",
    "입금",
    "적용",
    "결과"
  ],
  "BUTTON_TYPES": {
    "WL": "웹링크",
    "AL": "앱링크",
    "DS": "배송조회",
    "BK": "봇키워드",
    "MD": "메시지전달",
    "AC": "채널추가",
    "BT": "봇전환",
    "BC": "상담톡 전환"
  },
  "TEMPLATE_TYPES": {
    "BA": {
      "label": "기본형",
      "desc": "본문만 보냅니다. 부가정보와 채널추가 안내가 없습니다."
    },
    "EX": {
      "label": "부가정보형",
      "desc": "본문 아래 부가정보를 붙입니다. 부가정보 500자, 변수 사용 불가."
    },
    "AD": {
      "label": "채널추가형",
      "desc": "채널 추가(AC) 버튼을 씁니다. 안내 문구는 카카오 고정 문구입니다."
    },
    "MI": {
      "label": "복합형",
      "desc": "부가정보와 채널 추가 버튼을 함께 씁니다."
    }
  },
  "TEMPLATE_LIMITS": {
    "extra_chars": 500,
    "channel_notice_chars": 80,
    "total_chars": 1000
  },
  "SEVERITY_LABEL": {
    "block": "차단",
    "warn": "경고",
    "note": "참고"
  }
};
})(typeof globalThis !== "undefined" ? globalThis : this);
