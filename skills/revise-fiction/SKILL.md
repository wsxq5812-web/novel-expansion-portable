---
name: revise-fiction
description: "제공된 소설 원고의 맞춤법·띄어쓰기·문법 교정, 사실·동선 교열, 문체·리듬 윤문, 반복과 연결 수정, 허용된 장면 개작을 수행할 때 사용한다. 원래 의미·수위·말맛과 보호 범위를 유지한 수정 본문을 반환한다."
---
# 원고 교정·윤문 · 외부판 1.8.5-portable.1

[외부 환경 적용](references/portable-adapter.md)을 읽는다. 이 스킬 폴더 내부의 자료만으로 수행하고 사용 중인 환경에서 실제로 읽거나 실행한 결과만 보고한다.

[공통 기준](references/NE-1.0/MASTER/MASTER.txt), [퇴고 절차](references/workflows/revision.md)를 읽는다. [보호와 수정 판단](references/NE-1.0/MODULES/08_퇴고와원문보존.md)과 [문체](references/NE-1.0/MODULES/05_시점과문체.md)를 읽고 요청 범위의 수정 본문을 반환한다. 문체 윤문에는 한국어 어순·문장 틀·대화 개성·호흡·부호를 적용하며, 맞춤법만 요청한 작업을 문체 개작으로 넓히지 않는다.

흐름을 고칠 때만 [리듬](references/NE-1.0/MODULES/07_속도와복선.md)과 [독백·반복](references/NE-1.6/voice-review.md)을 보완한다. 실제 원문 대응은 [작품 검수](references/NE-1.0/VALIDATION/작품_의미검수표.md), 결과 아래 표시는 [집필 확인](references/writing-note.md)을 따른다. 보호 문단 검사는 [도구 안내](references/NE-1.0/EXECUTION/실행절차.md)를 필요할 때만 읽는다.

새 사건·이어쓰기까지 맡겼으면 [집필](references/workflows/writing.md), 수정 없이 문제만 찾는 요청은 [검수](references/workflows/review.md), 구상·제목·요약은 [기획·정리](references/workflows/planning.md)로 연결한다. 선택한 이름보다 현재 요청을 기준으로 하며 복합 작업은 [작업 선택](references/workflows/dispatch.md)을 따른다.
