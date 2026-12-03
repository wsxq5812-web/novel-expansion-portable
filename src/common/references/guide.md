# 소설 내용 확장 자료 안내 · 외부판 1.8.5-portable.1
네 진입 스킬은 집필·확장, 교정·윤문, 원문·설정 검수, 기획·정리를 담당한다. [공통 기준](NE-1.0/MASTER/MASTER.txt)은 한곳에서 관리하고 [작업 선택](workflows/dispatch.md)에 따라 필요한 실행 문서와 전문 자료만 읽는다. 기존 자료·스크립트 경로와 기록 형식은 호환을 위해 유지한다.

## 작업과 전문 자료
| 작업 | 자료 |
|---|---|
| 새 집필·확장·이어쓰기 | [집필 절차](workflows/writing.md), [장면](NE-1.0/MODULES/01_장면과사건_확장.md) |
| 교정·윤문 | [퇴고 절차](workflows/revision.md), [보호 비교](NE-1.0/MODULES/08_퇴고와원문보존.md), [수정 대조 예시](NE-1.3/revision-examples.md) |
| 원문·설정·감평 | [검수 절차](workflows/review.md), [의미검수](NE-1.0/VALIDATION/작품_의미검수표.md), [연속성](NE-1.1/continuity-review.md) |
| 구상·제목·요약·용어집 | [기획·정리 절차](workflows/planning.md) |
| 대화·의성어·의태어 | [대화와 17개 상황 참고표](NE-1.0/MODULES/02_대화와서브텍스트.md) |
| 심리·감각·디자인 참고 | [심리와 감각](NE-1.0/MODULES/03_심리와감각.md), [비유·디자인 대조](NE-1.6/description-review.md) |
| 문체·리듬·독백 | [문체](NE-1.0/MODULES/05_시점과문체.md), [속도](NE-1.0/MODULES/07_속도와복선.md), [독백·반복](NE-1.6/voice-review.md) |
| 관계·인물별 지식 | [관계](NE-1.0/MODULES/04_관계와인물변화.md), [인물 상태](NE-1.1/character-continuity.md), [인물 대조](NE-1.6/cast-review.md) |
| 장편·복선·재개 | [시간·물리](NE-1.0/MODULES/06_연속성과장편기억.md), [장편 분할](NE-1.0/REFERENCE/장편분할_운영.md), [독자 기대](NE-1.6/reader-plan.md) |
| 분기·다중 시점·생략된 일상 | [서사 방식](NE-1.1/narrative-modes.md) |
| 문자·메신저 화면 | [표시 기준](message-layout.md), [템플릿](../assets/message-bubbles.html), [렌더 도구](../scripts/render_messages.py) |
| 명시 요청된 삽화 | [삽화 기준](illustrations.md) |
| 생성·수정 본문 뒤의 확인 | [집필 확인](writing-note.md) |

## 30개 기능
[체형 적용](NE-1.2/bbw-wg.md)과 [A01~A10·B01~B10](NE-1.2/feature-guide.md)은 현재 체형·생활상·의상·활동·표현과 요청된 변화 과정의 20개 기능이다. [작업 메모](NE-1.2/profile-template.md), [체형 검수](NE-1.2/review.md)는 필요할 때 사용한다.
[C01~C10](NE-1.3/feature-guide.md)은 감각·공동 동작·생활 세계관·재등장, 낭독·묘사 판본·문장 취향·독자 의견·검색·수정 영향의 추가 10개 기능이다. [기록과 대조](NE-1.3/records-and-review.md), [근거 검색](NE-1.3/evidence-search.md), [판본 인계](NE-1.6/editorial-handoff.md)를 요청에 맞게 연결한다. 기능이나 부위를 한 장면에 모두 배치하지 않는다.

## 기록과 선택 도구
[설정장부](NE-1.0/REFERENCE/설정장부_작성법.md), [상태 연결](NE-1.1/state-ledger.md), [장부 형식](NE-1.1/state-format.md)과 [상태 검사](../scripts/check_story_state.py)를 제공한다. 기존 실행 입력의 ledger와 상태 보조 장부는 서로 다른 형식이다.
실제 JSON 기록의 ID·해시·상태를 검사할 때는 [기록 연결 검사](NE-1.0/EXECUTION/check_candidate.py)와 [사용법·회귀 검사](NE-1.0/EXECUTION/실행절차.md#후보검수영수증-연결-검사)를 사용한다. 기록 검사 성공은 문학적 품질 승인과 구분한다.
선택적 [실행 절차](NE-1.0/EXECUTION/실행절차.md), [조립 도구](NE-1.0/EXECUTION/compile_prompt.py), [작업 경로](NE-1.0/EXECUTION/prompt_routes.json), [문단 검사](NE-1.0/EXECUTION/check_paragraphs.py), [입력 사전](NE-1.0/REFERENCE/입력항목_상세사전.md)을 유지한다. 자연어 작업에 JSON은 필수가 아니다. [프리셋](NE-1.0/PRESETS/프리셋_적용규칙.md)은 미지정 값만 채운다.
공유 파일을 실제로 쓸 때만 [단일 WRITE](NE-1.0/POLICY/단일WRITE_운영계약.md)를 읽는다. 실존 모티프는 [허구·사실 구분](NE-1.0/POLICY/실존인물_가상화전제.md)을 적용한다. 과거 이력·합성 사례·Drive 출처 링크는 실행 기준이나 외부 최신본 자동 확인이 아니다.

## 자료 출처
소설 내용 확장 1.8.5의 현재 지침을 이식했다. 계정 메타데이터·개인 문서 URL·과거 변경 이력은 외부판에 포함하지 않는다. 현재 모델에서의 읽기·실행 여부는 [외부 환경 적용](portable-adapter.md)에 따라 따로 구분한다.
