# 선택적 NE-1.1 상태 장부 형식

## 사용
자연어 집필에는 이 형식이 필수가 아니다. 장편 기록을 구조화하거나 저장된 기록의 연결을 검사할 때만 [빈 틀](state-template.json)과 [스키마](state.schema.json)를 사용한다. 기존 NE-1.0 입력 ledger 안에 이 객체를 넣지 않고 별도 보조 자료로 제공한다.

최상위에는 schema_version, work_id, branch_id, parent_branch_id, fork_scene_id, allowed_changes, sources, characters, scenes, states, threads를 둔다. 빈 틀은 형식 예시일 뿐 실제 작품이나 확정 설정이 아니다. 사용자 자료에 있는 식별자를 우선 사용한다.

## 자료와 장면
sources는 id, work_id, branch_id, kind(MANUSCRIPT / USER_SETTING / CANDIDATE), locator, coverage를 기록한다. locator는 원문·사용자 지시를 찾을 위치, coverage는 실제 읽은 범위다. 후보 원문을 채택된 원고로 오인하지 않는다.
characters에는 id와 name을 둔다. scenes에는 id, order, story_time을 둔다. order는 이 기록에서 확인한 사건의 인과·시간 순서이며 서술상 등장 순서와 구별한다. 정확한 날짜가 없으면 story_time은 null로 둔다. 동시 사건은 같은 순서의 한 장면에 묶거나 인과 관계에 필요한 순서만 부여한다.
한 보조 장부는 한 작품·한 분기를 다룬다. 본편은 parent_branch_id와 fork_scene_id를 null로 둔다. 분기는 부모 분기와 장부 안에 포함된 분기점 장면을 지정하고 허용된 변경을 allowed_changes에 적는다.

## 상태 기록
states의 각 항목:
- id, subject(인물 ID 또는 세계 설정의 WORLD), target(상대 인물 ID 또는 null).
- dimension: BODY / CONDITION / ADAPTATION / EMOTION / VOICE / KNOWLEDGE / RELATIONSHIP / WORLD.
- aspect: 같은 항목을 계속 추적할 이름. 예: 체중, 호흡, 친구에 대한 서운함, 기본 존대.
- value: 단위를 포함한 짧은 문자열 또는 UNKNOWN일 때 null.
- certainty: CONFIRMED / INFERRED / UNKNOWN.
- adoption: ACCEPTED / PROPOSED.
- scene_id, phase(ENTRY / EXIT), evidence_ids.
- previous_id: 같은 대상·상대·차원·항목의 직전 기록 ID. 첫 기록만 null.
- change_cause: 값이나 확정 수준이 달라졌다면 그 계기. 같으면 null 가능.
- persistence: 지속되는 조건. change_condition: 변경·해소 조건, 모르면 null.
- inherited: 부모 분기의 분기점 상태를 가져온 첫 기록만 true.

같은 상태 항목은 장면 순서와 ENTRY→EXIT 순서로 연결한다. 변화를 기록하지 않은 장면에는 마지막 상태가 계속 유효하다. 각 장면에서 모든 상태를 복제할 필요는 없다. UNKNOWN에서 확인된 값으로 바뀌는 경우도 확인 계기를 적는다.
부모 자료를 인용하는 분기 초기 상태는 분기점의 inherited 기록에 둔다. 이후에는 그 기록을 previous_id로 이어 가고 현재 분기의 원고·설정을 근거로 삼는다. 부모 분기의 분기 후 사건을 복사하지 않았는지는 원문으로 별도 확인한다.
새 후보의 사실은 PROPOSED다. 채택 근거는 사용자 설정 자료에 연결하거나 실제로 채택된 원고를 MANUSCRIPT로 다시 읽는다. UNKNOWN은 근거 부족을 뜻하며 자동으로 확정되지 않는다.

## 복선 기록
threads는 id(변화 기록), thread_id(동일 복선), scene_id, stage(PLANTED / REINFORCED / REFRAMED / PAYOFF / DEFERRED), reader_known, prerequisites(회수 조건 목록), evidence_ids, previous_id, adoption을 둔다.
같은 thread_id의 상태는 장면 순서대로 연결한다. 같은 장면의 여러 변화는 최종 상태 하나로 합쳐 기록하고 reader_known에 필요한 진행을 담는다. 부모 분기의 첫 복선 기록을 가져오면 분기점 장면에 두고 previous_id는 null로 시작한다. 이후 기록에는 현재 분기의 근거를 연결한다. 처음 읽은 구간 이전에 제시된 복선은 현재 확인한 상태와 근거부터 기록하며 보지 못한 최초 제시 장면을 만들어 넣지 않는다.
PAYOFF의 실제 충족, 독자 공개량과 비밀 노출 여부는 의미 검수로 확인한다. 조건 목록이 있다는 이유만으로 충족되었다고 간주하지 않는다.

## 검사 실행
Python 3.10 이상에서 스킬 폴더를 기준으로 다음을 실행한다.

    python3 scripts/check_story_state.py /absolute/path/story-state.json

합성 사례에는 --fixture를 붙인다. 이 도구는 표준 라이브러리와 패키지의 기존 schema 검사 함수를 사용하며 네트워크·파일 수정·공유 잠금·작품 생성을 하지 않는다.
형식, 중복 ID, 잘못된 참조, 작품·분기 범위, 장면 순서, 상태 연결 누락, 변화 계기 누락, 후보 채택 기록의 일부 오류를 확인한다. PASS에는 검사한 자료·상태·복선의 개수를 표시하며 내용이 없는 장부는 EMPTY로 표시한다.
원문의 진실성, 근거의 실제 내용, 신체 변화의 현실성, 문학적 자연스러움, 누락된 등장인물·장면·항목을 검증하지 않는다. 전체 작품 기억이나 자동 의미 검수로 설명하지 않는다. Python을 쓸 수 없으면 기록과 원문을 직접 대조하고 자동 검사를 실행했다고 주장하지 않는다.
