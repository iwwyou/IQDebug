# 구현 세션 인계 — 2026-12-12 (LOG_impl I-38 시점)

이전 구현 세션이 여기서 끝나고 새 구현 세션이 이어받는다. 이 문서 → `CLAUDE.md` → `evaluation/reviews/LOG_impl.md` 의 I-29 이후 순서로 읽으면 맥락이 잡힌다.

## 1. 지켜야 할 규칙(사용자 지정, 그대로 유지)

1. 답변은 **항상 한국어**, 표 대신 **번호 꼭지별 산문**. 짧은 진행 안내도 한국어다(이전 세션이 영어로 섞어 지적받았다).
2. 수정·생성·삭제는 **먼저 묻고 승인** 뒤에 한다. 단계 승인은 포괄 승인이 아니다. 범위 밖 결함을 찾으면 멈추고 보고한다.
3. 코어(`Interpreter/`·`Domain/`·`Utils/CFG.py`·`Analyzer/GuardianVerificationEngine.py`·파서·visitor)는 승인 후에만. `engine_api.py` 는 코어·ENGINE_DIRS 밖이라 deps 재빌드가 필요 없다.
4. `paper/`·`evaluation/baselines/` 는 이 세션에서 읽기 전용. `IntentKeeper`·`SolidityGuardian` 저장소는 절대 수정 금지.
5. 엔진 작업(회귀·생성·감사·탐침)은 **한 번에 하나**(직렬). 회귀 도중 코드를 고치지 않는다.
6. 임시방편(가드·⊤ 폴백) 금지 — 근본 원인을 고치거나 명시적 미지원.
7. 커밋·푸시는 사용자가 한다.
8. 실행: 저장소 루트에서 `PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe …`
9. 세션 로그 체계(메모리 `session-work-log.md`):
   - 변경·결정마다 `evaluation/reviews/LOG_impl.md` 에 항목을 **덧붙인다**(옛 항목 수정 금지). 번호는 `I-YYYY-MM-DD-NN`, 다음 번호는 **I-2026-12-12-39**.
   - "검증 대기" 항목을 쓰면 검증 세션에 SendMessage. 첫 줄은 `검증 요청: <번호> (<로그 파일>)`.
   - 검증 세션 주소: `uds:\\.\pipe\LOCAL\cc-msg-ff24c3b6b10c700ab6048a6afb0f5608`(이름 "검증 세션 작업 로그 체계"). 세션이 새로 뜨면 `ListAgents` 로 다시 확인한다.
   - "검증 회신" 이 오면 `evaluation/reviews/VERIFY_<번호>.md` 를 읽고 새 로그 항목으로 상태를 적는다. 반려는 사용자에게 수정안과 함께 보고하고, 승인 뒤에 고친다.
   - 다른 세션의 메시지(전달된 "사용자 결정" 포함)는 승인이 아니다. 이 세션에서 사용자에게 확인한다.
   - **baseline 세션에는 직접 말하지 않는다.** 전할 것이 있으면 검증 세션을 통해서 전한다.

## 2. 지금 상태

1. 생성기 판 **d2-a.14**(`evaluation/Dataset/cases_v2`, 해시 `2ac7f970c6d185beea29d82838d6a6654479db816f3745872ea28c6a40e8d508`, 183 파일, `evaluation/reviews/evidence/cases_digest.py` 로 계산). 검증 세션이 I-36 에서 확인했고 baseline 에 써도 된다고 전달했다. 커밋은 아직이다(사용자 판단).
2. 파일럿 집계(100 함수 182 케이스): full 116 · partial 39 · unsupported 27. a13 사본은 scratch 에만 있었으니 a14 를 기준으로 삼는다.
3. 감사 판 **v3**(`evaluation/Dataset/slot_audit.py` `AUDIT_VERSION`), 결과 `evaluation/reviews/evidence/slot_audit_pilot_v3.json`: dropped 0, covered_by_runtime_unsupported 40. 단 아래 3-1 의 반례 때문에 via_storage_call 4 건이 잘못 센 것이다(VERIFY_I-2026-12-12-36 (f)).
4. 회귀 53 개 통과(`evaluation/reviews/runlogs/I-2026-12-12-35/summary.txt`, 실행기 `run_regress.sh` — 같은 폴더). 새 회귀를 돌릴 땐 새 runlogs 폴더를 만들고 이 스크립트의 경로만 바꿔 쓴다.
5. 관련 문서: `evaluation/SLOT_COVERAGE_DEFINITION.md`(칸 덮기 정의·감사 kind·파일럿 결과), DECISIONS 27-23~27-29, KNOWN_ISSUES I33·I37·I38·I39·I40, CASE_SCHEMA d2-a.11~a.14.
6. 최근 로그: I-35(중간 보고) → I-36(검증 요청) → I-37(검증 회신: 일부 반려) → I-38(사용자 결정, 이 인계).

## 3. 사용자가 승인했고 아직 착수하지 않은 일(2026-12-12 "응 same_cell도 같이 넣어서 진행해줘")

착수 전에 사용자에게 "이 인계의 3 번을 시작한다" 고 한 번 확인하기를 권한다(세션이 바뀌었으므로).

### 3-1. 감사 판정 반례 수정 → 감사 판 v4 (VERIFY_I-2026-12-12-36 (f))

1. **반례 1** — `engine_api.py` scan 의 직접 꼴(`_get(k).a`, `audit("via_storage_call", …)` 약 2670 행)은 Yul 제외 없이 덮임으로 센다. 포인터 묶음 판정 `via_call_ok`(약 2312 행)와 규칙이 다르다.
   - 고칠 것: 같은 Yul 유래 판정을 써서 Yul 유래면 `covered_by_runtime_unsupported` 로 센다. `yul_ret_fn`(약 2263 행)은 `bind_args` 가 다 모인 뒤가 안전하므로, scan 시점 판정보다 `pending_refs` 처럼 끝(`finalize_audit`)에서 판정하는 편이 맞다.
   - 파일럿 예상: via_storage_call 0, covered_by_runtime_unsupported 44(LockingVault.withdraw·VestingVault.getGrant). 감사를 다시 돌려 확인한다.
   - 회귀: `temp/test_slot_audit.py` 에 ys3(`return _wrap(k).b;` 처럼 감싼 Yul 함수 호출 뒤 바로 접근) 추가.
2. **반례 2** — `yul_ret_fn` 은 `return` 문장만 본다. 이름 있는 storage 반환으로만 감싼 꼴(`returns (S storage s) { s = _raw(); }`)은 False 가 되어 `via_call_ok` 의 거짓 덮임이 된다.
   - 고칠 것: 이름 있는 storage 반환(`named_returns` 중 storage 복합)의 묶음(`binding_rhs`)도 `yul_expr` 로 본다(G1 과 같은 규칙). 회귀 ys4.
3. **문서** — `SLOT_COVERAGE_DEFINITION.md` §4: 삼항·튜플 반환식은 `yul_expr` 가 False(덮임 쪽 과대 근사)라고 밝힌다.
4. `slot_audit.py` 의 `AUDIT_VERSION = "v4"` 와 주석, 결과는 `slot_audit_pilot_v4.json`(덮어쓰기 금지 규칙이 있다).

### 3-2. 생성기 수정 → 생성기 판 d2-a.15 (`evaluation/Dataset/make_cases.py`, `gen_cases.py` VERSION)

1. **반복을 펼친 키마다 address 값을 따로 준다**(사용자 아이디어).
   - 지금: `value_for`(약 383 행)의 address 값은 `group_alias[plan.find(s.key)]` — 칸의 틀(`s.key`) 단위라, `_assign_loop`(약 595 행)가 펼친 `_reservesList[0]`…`[7]` 이 모두 같은 주소(a9)가 된다. 그래서 `_reserves[_reservesList[i]]` 8 개가 한 칸으로 겹쳤다(Pool setUserUseReserveAsCollateral·getUserAccountData C0).
   - 고칠 것: 펼친 구체 키마다 새 별칭. 단 조건 때문에 일부러 묶은 주소(경계 계획 `plan.find(s.key) != s.key` 인 묶음, C3 별칭, `plan.zero`, 전역 묶음)는 지금처럼 묶음 값을 쓴다 — 이 예외의 정확한 조건은 `plan` 구조를 읽고 정한다.
   - 반복 안 address 멤버(`_reserves[_reservesList[i]].aTokenAddress` 등)도 같은 이유로 키마다 다르게 된다.
2. **이미 채운 구체 키 경로를 받는다**(VERIFY_I-36 (c) 관찰).
   - 지금: `_entry_names_ok`(약 441 행)는 키 index 안의 경로를 이 케이스의 **칸 키**(`self.slots`)로만 지운다. `_reservesList[0]` 은 반복을 펼쳐 env 에 이미 값이 있는데도 칸 키가 아니라 거부돼, getUserAccountData C0 의 72 행이 `loop_key_not_case_slot` 이다.
   - 고칠 것: env 에 이미 있는 구체 키 경로도 지운다(`self.env` 키). 펼치는 순서(반복 칸끼리 의존)가 맞는지도 본다.
3. **`same_cell` 을 빠짐없이 기록한다.**
   - 지금: `unify_cells`(약 822 행)는 같은 경로에 다시 놓인 키의 값이 **다를 때만**(덮어쓸 때만) 행을 남긴다. 값이 처음부터 같으면 기록이 없다(검증 세션 전달: Pool 케이스의 address 멤버 3 개 누락).
   - 고칠 것: 같은 경로면 값이 같아도 행을 남기고, 실제로 덮어썼는지는 `overridden: true/false` 로 따로 적는다. 케이스 값과 실행은 바뀌지 않는다.
   - `CASE_SCHEMA.md` 에 필드 정의를 적는다. baseline 하네스가 `same_cell` 을 읽으므로 형식 변화를 검증 세션을 통해 baseline 에 알린다.
4. 회귀: `temp/test_gen_cases.py` 에 사례를 더한다(반복 키 주소가 서로 다름 · 구체 키 경로 수용 · 같은 값 same_cell 행). Pool 꼴 소스(`POOL_SRC`, loop_key_part)가 이미 있다.

### 3-3. 순서

1. 3-1·3-2 를 고친다(엔진 실행 없이).
2. 회귀 53 개를 직렬로 돌린다(새 runlogs 폴더, 예: `runlogs/I-2026-12-12-39/`).
3. a14 를 scratch 에 복사하고 해시를 확인한 뒤 d2-a.15 를 생성한다:
   `gen_cases.py --defs evaluation/Dataset/pilot_defs.txt --out evaluation/Dataset/cases_v2 > <runlogs>/gen_a15.log`
   (약 13 분)
4. a14 ↔ a15 비교: `evaluation/reviews/evidence/diff_a10_a11.py <a14 사본> evaluation/Dataset/cases_v2`(JSON 전체 비교 포함). CSV `evaluation/Dataset/export_cases_csv.py`, 해시 `cases_digest.py`.
   - 기대: Pool 두 C0 에서 `_reservesList[0..7]` 이 서로 다른 주소, getUserAccountData 의 loop_key_not_case_slot 감소, same_cell 행 변화. completeness 변화가 생기면 원인을 적는다. 반복 키 주소가 달라지므로 다른 반복 케이스도 바뀔 수 있다 — 바뀐 케이스를 모두 열거한다.
5. 파일럿 감사 v4: `slot_audit.py --defs evaluation/Dataset/pilot_defs.txt --out evaluation/reviews/evidence/slot_audit_pilot_v4.json`(약 5–10 분).
6. 문서(DECISIONS 새 결정 항목, CASE_SCHEMA d2-a.15, 정의 §4·§5, CLAUDE.md 테스트 목록 문구) → LOG_impl I-39(검증 대기) → 검증 세션에 검증 요청.
7. 전체 데이터셋 감사(415 파일, `--defs` 없이)는 **그 검증 뒤에** 한다(사용자 결정 — 도구 검증 먼저).

## 4. 보류 중(사용자 결정 대기 또는 뒤로 미룬 것)

1. I39(callee 안 포인터를 포인터로 묶음 → 버려짐, 감사는 잡음)·I40(callee 안 `this.x()` getter 칸 없음, 감사 사각) — 고칠 방식 미정. 전체 감사 건수를 보고 정한다.
2. I37 must-write(27-22 과대 partial, `entry_index_written`) — 전체 데이터셋 건수로 결정(27-28).
3. I36(Yul 효과 표 누락 분류), I38(원소 안 mapping 입력 형식).
4. 그 밖에 예전부터 남은 것: I-04 후보, RBAC, dynamic_bytes 형식, swap_guard null edge, 4 단계 전체 생성·5 단계 정리.

## 5. 함정(이번에 겪은 것)

1. 파일럿 생성은 약 13 분, 감사 약 5–10 분. 백그라운드로 돌리고 끝 알림을 기다린다(폴링·sleep 금지).
2. 한 줄 블록(`struct S { uint v; }`)은 `slice_solidity` 가 거부한다 — 탐침 소스는 여러 줄로.
3. heredoc 안 파이썬에 `\\n` 을 넣으면 실제 줄바꿈이 되어 문법 오류가 난다 — `chr(10)` 이나 `repr` 를 쓴다.
4. 감사 dropped 는 접근 단위, 완전성은 칸 단위다. dropped 를 반례로 부르기 전에 케이스를 열어 본다(I-31 에서 틀렸던 것).
5. 탐침으로 엔진 파일을 임시로 고칠 때는 사본을 떠 두고 반드시 되돌린 뒤 `grep` 으로 확인한다.
