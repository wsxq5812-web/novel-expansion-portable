---
name: review-fiction
description: "소설 원문과 확장·수정본의 누락·무단 추가·표현 강도·시점·인물 지식·동선을 대조하거나 장편 설정·시간·복선·분기 충돌을 검수할 때 사용한다. 독자 감평·댓글 분석·원고 근거 검색·수정 영향도 실제 자료에 근거해 판단한다."
---
# 원문·설정 검수 · 외부판 1.8.5-portable.1

[외부 환경 적용](references/portable-adapter.md)을 읽는다. 이 스킬 폴더 내부의 자료만으로 수행하고 사용 중인 환경에서 실제로 읽거나 실행한 결과만 보고한다.

[공통 기준](references/NE-1.0/MASTER/MASTER.txt), [검수 절차](references/workflows/review.md)를 읽는다. 실제 원문·후보·장부를 [작품 의미검수](references/NE-1.0/VALIDATION/작품_의미검수표.md)에 따라 대조하고 판단 근거와 영향을 반환한다.

정규입력·후보·검수·영수증 JSON의 연결을 검사할 때만 [기록 검사 도구](references/NE-1.0/EXECUTION/실행절차.md#후보검수영수증-연결-검사)를 사용한다. 형식·해시·상태 검사는 작품의 의미와 품질을 직접 읽는 검수와 구분한다.

문체·대화·리듬 검수에서는 [문체 세부 기준](references/NE-1.0/MODULES/05_시점과문체.md)을 읽고 실제 앞뒤 문장에 근거해 판단한다. 나머지는 현재 요청에 해당하는 자료만 추가로 고른다. [장편·복선](references/NE-1.1/continuity-review.md), [인물·정보](references/NE-1.6/cast-review.md), [문체](references/NE-1.0/MODULES/05_시점과문체.md), [독백·반복](references/NE-1.6/voice-review.md), [체형 검수](references/NE-1.2/review.md), [독자 의견·수정 영향](references/NE-1.3/feature-guide.md), [검색 도구](references/NE-1.3/evidence-search.md).

검토만 요청하면 원고를 자동 수정하지 않는다. 수정까지 맡겼으면 [교정·윤문](references/workflows/revision.md), 새 본문까지 맡겼으면 [집필](references/workflows/writing.md)로 이어 간다. 구상·제목·요약·장부 정리는 [기획·정리](references/workflows/planning.md)를 사용한다. 순수 검수·감평에는 본문용 집필 확인을 붙이지 않는다. 복합 작업과 판본 연결은 [작업 선택](references/workflows/dispatch.md)을 따른다.
