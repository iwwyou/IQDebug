# 정본 케이스 (Canonical Case) 스키마 — D1 입력 생성기 ↔ baseline 하네스 계약

작성 2026-12-01 (구현 세션). **두 세션이 공유하는 계약**이다 — 형식을 바꿀 때는 양쪽이 함께 고친다.
baseline 쪽 원래 초안은 `evaluation/baselines/EXPERIMENT_PLAN.md` §6.1 이고, 이 문서가 그것을 대체·확장한다
(그 문서는 baseline 세션 소관이라 이 세션은 고치지 않는다).

결정 근거: `evaluation/ROADMAP.md` §0.A-2·9·10, §0.1-3·4·6, §0.2-3·4, §0.B-8.

**다음 판(v24, 적용 전) — interface 조회 통째(DECISIONS D2-73·C-51, 2026-12-26 baseline·구현 세션 합의 — LOG_baseline B-2026-12-15-432, 하네스 안 `evaluation/baselines/IRETURN_WHOLE_HARNESS.md` 2 판 5 절)** — 생성기·하네스 판 이름은 고칠 때 정한다. 이 판의 케이스는 새 하네스 판만 읽는다. 새 하네스 판은 옛 꼴(selector·calldata·unnamed 행)을 H2 `old_case_form` 으로 멈추고, 지금 하네스 판(v23 결과 재현용)은 그대로 두어 옛 꼴만 읽는다.
(1) `externals` 한 행 = 엔진 IReturn 칸 하나(view·pure 조회만 — 자리 표의 비-view 행은 칸 키와 맞지 않으므로 쓰지 않는다) = 이름 하나 = 소스 자리 목록:
`{"group": "CG2", "slot": <엔진 칸 키>, "value": <값>, "type": <반환 접근 끝 solc 타입>, "site_named": <bool>, "sites": [{"file": <`norm_sources/<타깃 id>/` 안 상대 경로 — 케이스 `file` 의 셋째 마디부터와 같은 꼴>, "src": "<시작>:<길이>", "line": <줄>}, …], "call": {…}}`.
`site_named` = 이름이 자리 번호(`#<k>`)로 끝나는 칸(엔진 DebugSlot `siteNamed`, 예전 `unnamed` 를 대신함) — 받는 쪽·인자를 시작 식으로 적을 수 없는 자리, 또는 같은 (s, σ, 인자)인데 반환 모양 ρ 가 갈리는 자리. 이 칸도 값을 받는다(I127 해결). `line` 은 화면 정보이고 하네스는 쓰지 않는다(엔진 `siteLines[{contract, fn, line}]` 의 contract 는 그 자리가 든 함수·modifier 를 선언한 컨트랙트이고 파일 이름은 없다 — 화면 정보이며 생성기·하네스는 siteLines 를 읽지 않는다. 생성기는 `line` 을 AST src 로 따로 센다).
`sites` = 엔진 자리 표(`EngineSession.ireturn_sites`)의 그 키 행마다 찾은 AST 호출 마디의 src 를 (file, src)로 묶은 것 — 서로 다른 호출식 수와 같다(칸의 `ireturnSites` 가 있으면 그 수와 같아야 한다).
`call` = `{"function", "sig"(σ = m(ABI 타입들) — 엔진 `ireturnSig`, ABI 글은 test_abi_types 규칙: struct = 튜플, contract·interface = address, enum = uint8), "selector"(σ 에서), "canonical"(엔진 정규 글 `ireturnCanon` — 이름 있는 칸은 `s.m{σ}(인자)`, 자리 번호 칸은 `<소스 호출 글>{σ}#k`, 찾기 표 키와 같음), "tail"(반환 접근 — 엔진 `ireturnTail`, 예전 케이스의 `call.returns`), "returns"(반환 모양 ρ = ABI 타입 목록 — 엔진 `ireturnReturns`)}`; 받는 주소와 인자를 시작 식으로 적을 수 있는 행(이름 있는 칸, 그리고 같은 (s, σ, 인자)인데 ρ 가 갈려 `#k` 로 가른 칸)은 `"receiver"`(받는 주소의 시작 식 s — 형변환을 지운 것), `"receiver_address"`(s 를 실행 환경 값·칸 값으로 푼 별칭, 못 풀면 null), `"args"`(`[{text, type, value, expr}]`, 값은 칸 값·실행 환경 값으로 계산)를 더한다.
(2) 하네스 규칙(C-51): 실행된 호출을 `sites` 로 행에 묶는다. 한 자리에 행이 둘 이상이면 `args` 로 계산한 calldata 로 고른다. 같은 (주소, calldata)에 서로 다른 값이면 H2 `cg2_site_collision`.
(3) 실행 환경 행: 조회의 받는 쪽·인자에만 쓰여 칸이 아니게 된 뿌리(엔진 slot_audit kind `ireturn_operand` 의 `detail`·`cls`)에 값을 준다 — `state`·`params`(·fields) 의 지금 행 꼴에 `"env": "receiver" | "arg"` 를 더한다. 받는 쪽 뿌리 = 뿌리마다 서로 다른 새 주소 별칭, 인자 뿌리 = 기준점(base_point)이 되돌리지 않는 쪽으로 고른 값. 이 행은 `iqdebug` 에 넣지 않는다(IQDebug 에서는 ⊤).
(4) 생성기는 실행 환경 값 아래에서 같은 (주소, calldata)가 되는 이름 있는 행들의 값을 같게 준다(입력 고르기). 맞춘 묶음 수는 생성 요약 `ext_same_call_unified` 로 센다. 이름 있는 행의 인자 계산이 실패하면 그 행의 자리에 다른 행이 있을 때만 비운다(사유 `ireturn_arg_unresolved`).
(5) 케이스 요약 `ireturn_summary` = `{"rows": externals 행 수, "site_named": 자리 번호 행 수, "blank": 값을 비운 행 수, "ext_same_call_unified": (4) 의 묶음 수, "env_rows": {"receiver": 받는 쪽 실행 환경 행 수, "arg": 인자 실행 환경 행 수, "context": 문맥 전역(`context` 로 간 것) 수, "lookup": (6) 의 행 수, "receiver_from_ast": 받는 쪽 AST 부분식의 식별자 잎으로만 receiver 가 된 행 수}, "env_skipped"(있을 때): 값을 주지 못한 뿌리 `[{slot, why}]`}`. (3) 의 역할(`env`)은 받는 쪽 값 식의 잎과 받는 쪽 AST 부분식의 식별자 잎(callee 파라미터 치환 뒤, 호출 전 쓰기·반복을 보지 않음)의 합집합에 들면 receiver 다 — 값 식만 보면 호출 전에 다시 쓰인 받는 쪽 뿌리가 arg 로 적힌다(LOG_baseline B-2026-12-15-482·483). 진단용 요약이고 하네스는 읽지 않는다.
(6) 안쪽 조회의 실행 환경 행: 바깥 조회의 받는 쪽·인자 안의 interface 조회(엔진 자리 표의 `arg_only` 행)는 칸이 아니다(DECISIONS 73 — "조회의 호출 대상·인자 식 안의 읽기는 입력으로 세지 않는다.", IRETURN_WHOLE_DESIGN 2.1). 실제 실행에서는 그 호출이 일어나 바깥 호출의 받는 주소·calldata 를 정하므로 `externals` 에 (1) 꼴의 행을 두고 `"env": "receiver" | "arg"` 를 단다(받는 쪽 안이면 receiver). 반환 모양 ρ 가 하나인 키만 값을 준다(주소 = 새 별칭, 정수 = 0 아닌 값 — (3) 과 같은 규칙). 같은 키의 칸이 다른 자리에 있으면 그 칸 값을 쓰므로(같은 호출 = 같은 값) 행을 두지 않는다. `iqdebug` 에는 넣지 않는다.
(7) `completeness = "unsupported"` 의 사유 `storage_param_unbound`(DECISIONS 27-73, 27-72 를 바꿈): 대상 함수 자신의 storage 참조 파라미터를 읽거나 쓰거나 다른 함수에 넘기면 엔진이 해석 전에 늘 `Utils.Errors.StorageParamUnbound(params, fn)` 로 멈춘다(가리킬 곳 고르기는 없다 — 쓰지 않는 파라미터는 멈추지 않는다, 불린 함수의 storage 파라미터는 지원). 생성기는 소스 구조(파라미터 목록 밖에서 그 파라미터를 가리키는 식별자가 있음)로 이 사유를 정하고, 엔진이 그 까닭으로 멈추면 `engine_check = {"status": "storage_param_unbound", "params": [...], "first": ...}` 다. `unsupported_detail` = 그 파라미터 이름들(쉼표). 우선순위는 `library_storage_param` > `storage_param_unbound` > `yul` > `skipped_call_storage_ref` > `eth_transfer` > `engine_error` 이다(라이브러리는 27-20 사유가 먼저이고 이 사유도 `unsupported_reasons` 에 함께 남는다).
(8) `entry_condition_errors`(B0·C0 케이스, 엔진에 `EngineSession.entry_condition_errors()` 가 있을 때 — baseline B-2026-12-15-518, LOG_impl 196): 엔진이 그 함수의 조건 모으기(entry_conditions)에서 실패한 기록 `[{fn, line, kind, depth, exc, msg}]`. B0 는 엔진 조건을 쓰지 않으므로(기준점은 AST 걸음, `gen_cases._builder`·`base_point.build_case` 가 `Builder(conditions=None)`) 기준점 값과 무관한 엔진 상태 정보이고, C0(`make_cases` main)에서는 기준점 재료(조건 원자)에 닿는다. 고친 엔진에서는 빈 목록이 정상이고, 비어 있지 않으면 엔진 결함 신호다. 행(`_validate/rows.jsonl`)에는 수, 생성 요약에는 `entry_condition_errors: {cases_with, total}`. 하네스·집계는 이 필드를 읽지 않는다.

**판 d2-b.22 (경계 중심, `base_point.VERSION`) · d2-a.18 (`gen_cases.VERSION`) — 입력 재생성 판, 현행(2026-12-25, 엔진 v23 지문 fdc259f8892b, LOG_impl I-2026-12-24-218 이어서 95·96·97·138, DECISIONS 57·58)** — v23 칸 도출(`evaluation/SLOT_START_NAME_DESIGN.md`)로 만든다. 케이스의 `generator.version` 이 이 판 이름이다(경계 중심이면 d2-b.22). 같은 소스에서 d2-b.21·d2-a.17 과 다른 케이스가 나올 수 있다. 형식에 더해진 것:
(1) `engine_check.status` 의 새 값 `skipped_call_storage_ref` — 엔진이 들어가지 않는 호출(재귀·본문 없음·함수 변수, DECISIONS C-45 의 까닭)이 돌려준 storage 참조를 만나 명시적으로 멈췄다(`Utils/Errors.SkippedCallStorageRef`, DECISIONS 58). 이때 `engine_check = {"status": "skipped_call_storage_ref", "why": "recursion" | "no_body" | "variable", "first": <예외 글 앞 200 자>}`. 엔진 결손이 아니라 정해 둔 미지원 범위다(`yul_unsupported` 와 같은 꼴).
(2) `completeness = "unsupported"` 의 사유에 `skipped_call_storage_ref` 가 더해진다. 우선순위는 `library_storage_param` > `yul` > `skipped_call_storage_ref` > `eth_transfer` > `engine_error` 이고(`unsupported_reason` = 가장 앞의 것, 겹친 사유는 모두 `unsupported_reasons`), 사유가 `skipped_call_storage_ref` 이면 `unsupported_detail` = `engine_check.why`(d2-a.10 의 규칙대로 detail 은 고른 사유에 딸린 값).
(3) 경계 중심(`base_point`): index 식이 `k ± c` 이면 미리 정한 값이 index 가 0 이상인 가장 작은 값이고(offset 없으면 0 — 앞과 같음), 길이 밖 판정은 칸 값 + offset 으로 한다. `base_point.arrays[]`·`base_point.conflicts[]`(`why = array_index_out_of_range`, AST 꼴)에 `offset`(있을 때)과 `index` 가 붙는다. 엔진 칸 키의 index 식(진입 칸 하나 또는 "진입 칸 ± 상수")으로도 길이 밖을 찾아 `conflicts[]` 에 `{"slot", "why": "array_index_out_of_range", "kept", "array", "length", "index", "source": "slot_key", "key"}` 로 적는다 — 값은 고르지 않고 드러내기만 한다(27-15·59).
(4) 외부 반환 행(IReturn)의 칸 집합과 이름은 엔진에서 받고, 인자 식은 생성기 AST 걸음(walk)에서 받는다(설계 3-6 G1). 옛 판의 IReturn 판정 입력(`ireturn_varying`·`iface_args`·`recv_resolved`·`recv_written`)은 쓰지 않는다.
(5) 입력 칸이 아닌 파라미터(읽지 않는 파라미터, `evaluation/SLOT_RULES.md` 4.6)는 `params` 줄에 `value` 가 없다 — 생성기는 Param 칸이 있을 때만 값을 붙인다(`make_cases.py` `emit` 919–921). 하네스는 그 잎을 타입의 0 으로 채우고 `defaulted` 에 적는다(`evaluation/baselines/harness/case_v2.py` `_abi_arg` 1619–1623·`_leaf_arg` 1581·`param_args` 1626–1647).
d2-b.15–d2-b.21 은 이 문서에 단락이 없다 — 그 사이의 바뀐 것은 `evaluation/Dataset/base_point.py` 머리말의 판 기록을 본다.

**판 d2-b.14 — 경계 중심 케이스, 이전 판(2026-12-14, DECISIONS 27-62, LOG_impl I-120)** — d2-b.13 과 형식이 같다. 새 빈칸 사유 `unfilled[].code = calldata_read`(by tool): 대상이 internal·private 이고 같은 실행 맥락(대상 본문·내부 호출·modifier·super·기반 이름 호출 — `this.f()` 본문과 다른 컨트랙트 본문은 아님)에서 Yul `calldataload`·`calldatasize` 나 `msg.sig` 를 읽으면 남는다(slot = `calldataload() in <함수>` | `calldatasize() in <함수>` | `msg.sig`). 하네스가 internal 대상을 감싸개(`__exposed`)로 불러 calldata 가 원래 외부 입구와 다르기 때문이다 — 엔진은 ⊤. 케이스는 partial. 값 규칙(형식 변화 없음, 27-62 (나)(다)): 같은 callee 호출(modifier 안 getter 등)을 다른 인자로 여러 번 지나면 검사 키를 그 자리의 인자로 푼다. `if (C) return true; return false;` 꼴 bool callee 를 호출 쪽이 검사하면 기준점·z3 가 C 를 통과 쪽으로 맞추고, 그 callee 의 if 는 조기 return 회피로 보지 않는다.

**판 d2-b.13 — 경계 중심 케이스, 이전 판(2026-12-14, DECISIONS 27-55 (다) 예외·27-61, LOG_impl I-116)** — d2-b.12 와 형식이 같다. 새 기록: `base_point.z3.unfilled_zero`(있을 때만 — `[{roots, kind, where}]`, `&&`·`||` 안 opaque 잎을 생성기가 비운 저장 칸의 기본값 0 으로 번역한 검사). 값 규칙: 그 번역으로 z3 가 맞추는 검사가 늘고, `receiver_unresolved` 는 주소 없는 행끼리 값이 둘 이상일 때만 비운다(하네스 기준과 같음).

**판 d2-b.12 — 경계 중심 케이스(2026-12-14, DECISIONS 27-59, LOG_impl I-115)** — d2-b.11 과 형식이 같다. 새 값: 빈칸 코드 `receiver_unresolved`(by generator — 수신자 주소를 풀지 못한 외부 반환 행이 같은 함수·반환 접근의 다른 값 행과 baseline 길을 가를 수 없어 비움), 기준점 중심의 `member`(enum 같음 검사의 멤버). 값 규칙: else 가 늘 revert 인 if-return 은 검사, 키 안 직선 callee·`payable(x)` 를 엔진 키로, 반복 시작 칸은 반복 상한 값을 받지 않음, enum 칸 같음 검사, 동적 배열 원소 칸 = 묶인 index 값, this.f() 본문의 빈칸 사유, 외부 반환을 거친 수신자 주소. `loop_bound_value` 에서 index·enum 0 규칙 칸을 뺀다(기록 정정).

**판 d2-b.11 — 경계 중심 케이스(2026-12-14, DECISIONS 27-57·27-58, LOG_impl I-110)** — d2-b.10 과 형식이 같다(새 필드 없음). 값 규칙만 바뀐다: z3 단계(27-55)의 결함 수정 넷 — 두 겹 if 의 탈출 갈래 인식, 정수 mapping 키 칸은 묶지 않음, 별칭은 검사 시점·storage 포인터 필드 쓰기는 뿌리 쓰기, 이름 있는 반환 변수 직선 대입 = 반환식. 파일럿(`Dataset/cases_b11`, manifest 47b0049b4da9): 분포 b10 과 같음(full 49·partial 25·unsupported 26, ok 87·yul 13), z3 kept 90·changed 10(칸 12)·partial 0, b10 대비 값이 바뀐 함수 4(GovernorBravoDelegate.propose·PrimitiveEngine.allocate·VotingEscrow.withdraw·Consideration.fulfillAdvancedOrder).

**판 d2-b.10 — 경계 중심 케이스, 이전 판(2026-12-13, DECISIONS 27-52–27-56, LOG_impl I-100–I-106)** — d2-b.5 와 형식이 같고 `base_point`·`range.criterion_b`·빈칸 사유에 다음이 더해진다. (d2-b.6) `range.criterion_b.type_tautology[{slot, center, bounds_w1, op, c, type_range}]` — 칸 타입 범위 안에서 갈리지 않는 비교(27-52). (d2-b.8) `base_point.centers[*].via_local` — 비교 쪽을 지역 값 별칭으로 푼 기준점(27-53). (d2-b.9) `base_point.array_index[{slot, value, source, before_rule, arrays[{base, length, where}]}]`·`base_point.enum_cast[{slot, value, source, before_rule, enums[{enum, members, where}]}]`, conflicts 의 `array_index_out_of_range`·`enum_cast_out_of_range`, `centers[*].context_const`, unmatched 사유 `context_expr`(27-54). (d2-b.10) `base_point.z3 = {status kept|changed|partial|unknown, soft_total, soft_sat, changed[{slot, from, to}], unsat[{kind, where}], untranslated[{why[], kind, where}], arith{total, unresolved, signed}, calls, unknown_reason(rlimit|calls|memory|…), soft_capped?}` — AST 기반 z3 단계(27-55). z3 가 옮긴 기준점은 판단 기준 B 에서 `range.criterion_b.z3_changed[{slot, center, op, c}]` 로 따로 센다. 걸린 시간은 케이스 파일 바이트 재현(27-50) 때문에 케이스가 아니라 함수 행(`_validate/rows.jsonl`) `time_s.z3` 에 둔다. 새 빈칸 사유(by tool) `unimplemented_call` — 타깃 선형화 안에 구현이 없는 internal 호출·`this.f()` 로 부른 미구현 함수(엔진 미구현 요약 D2-37: 반환값과 view/pure 가 아니면 상태가 ⊤, 입력 칸 없음), slot = `이름()`·`this.이름()`(27-56). 파일럿(`Dataset/cases_b10`, manifest da71b6271655): full 49·partial 25·unsupported 26, engine_check ok 87·yul_unsupported 13(d2-b.9 와 같은 분포), z3 kept 93·changed 6(칸 8)·partial 1, 기준 B 위반 0·z3_changed 1, unimplemented_call 1 함수(CToken.seizeInternal — 이미 partial).

**판 d2-b.5 — 경계 중심 케이스, 이전 판(2026-12-13, DECISIONS C-26·27-51, LOG_impl I-75·I-76)** — d2-b.4 와 같고 새 칸 하나와 값 규칙 하나가 더해진다. 기준 실행이 생성자를 건너뛰므로(C-26) 배포 코드의 immutable 은 케이스가 준 값만 갖는다. (1) `immutable_fixed[{name, declared_in, type, init, value, code_refs | null + code_refs_missing}]` — 대상 배포 계약(상속 선형화)의 immutable 중 값이 소스로 정해지는 것(선언 초기식이 있고 재대입 없음: `init = const_expr` 이면 value = AST 로 계산한 상수, `init = self` 이면 value = `"self"`) 가운데 state 줄(입력 칸)이 아닌 것. IQDebug 입력이 아니다(상수식 immutable 은 엔진 constant) — baseline 하네스가 code_refs 위치에 써 넣을 값이다. (2) `immutable x = address(this)` 가 입력 칸이면(state 줄) 값 = `self`(IQDebug id 1). 생성자에서 대입하는 immutable 은 그대로 — 읽으면 state 줄(입력)이다. 생성 2026-12-13(I-76) — 100 함수, d2-b.4 대비 바뀐 케이스 4(AOC_BEP 2 `__self` = self · SpaceMonkey 2 `deadAddress` = 0xdead 의 immutable_fixed 뿐, 입력 변화 0), 판 해시 ecbc932327b1a5a0099f13ce9c05bd3ebaa90e0072b3ca8ebc84327a3922d275(manifest 를 뺀 케이스 파일 6ec808053e2a22ce…). d2-b.4(e15281a0…)는 `evaluation/reviews/runlogs/I-2026-12-12-75/cases_b_d2b4/` 에 보관.

**판 d2-b.4 — 경계 중심 케이스, 이전 판(2026-12-12, LOG_impl I-68, VERIFY_I-2026-12-12-67 결함 1)** — d2-b.3 과 형식이 같다. 바뀐 것: (1) 칸 도출(engine_api)·규칙 A(Analyzer/IndexDeps)의 using-for 범위 = 실행 중인 함수의 소속(해석기 `_executing_contract_cfg` 와 같다) — 라이브러리 본문 안의 `x.f()` 는 그 라이브러리의 using 으로 푼다. 그래서 footprint 가 라이브러리 안 using 호출(SafeBEP20 → Address)을 따라가고, 정적 Yul 판정·칸이 그 callee 까지 닿는다. (2) 대조용 AST Yul 판정은 `.slot`·`.offset` 읽기도 pointer. 파일럿 변화 6 함수: Payment.approve partial → unsupported(yul, `static:state_op`), Payment.approve·RewardsManager.rescueTokens·VotingPower._stake 에 `address(this).balance` 칸(→ `context`), History._clear·History.find·LockingVault.withdraw 의 AST 대조만. 생성 2026-12-12(I-68) — 100 함수 ok, 케이스 100, 판 해시 de0e97fe69339092507a9a7b140eb51c2fc17882499e8d484a831be4a8c34859, deps 엔진 지문 46c58074…, 생성 상한 1200/1800 s. d2-b.3(3830a3e1…)은 `evaluation/reviews/runlogs/I-2026-12-12-67/cases_b_d2b3/` 에 보관. **판 안 덧붙임(2026-12-12, LOG_impl I-70, DECISIONS 27-46 덧붙임)**: eth_transfer 대상에 `new C{value: v}()`·`new C{salt: s, value: v}()`(`eth_transfer` 기록 kind `new_value`)를 더했다. 데이터셋 0 건이라 케이스 내용이 바뀌지 않으므로 판 이름은 d2-b.4 그대로 두고, 같은 입력 재생성의 케이스 파일 해시가 같다는 것을 증거로 남긴다(바뀌면 d2-b.5 로 올린다). 주장: d2-b.4 는 ast_conds 두 상태(수정 전 sha256 245d3136…59e8, 수정 후 5d9d55dc…5cb3)에서 같은 케이스를 낸다 — 증거는 manifest.json 을 뺀 케이스 파일 전부의 바이트 같음(manifest 에는 생성 시각·시간 필드가 있어 `evidence/cases_digest.py` 전체 해시로는 비교하지 않는다), 결과 `evaluation/reviews/runlogs/I-2026-12-12-70/compare_b4_b4r.txt`. **결과(2026-12-13): 값 수준에서 같고(100/100, eth_transfer 변화 0), 바이트는 28 파일이 `rule_a.index_vars` 키 순서만 다르다** — 엔진 쪽 set 순회(해시 시드) 때문인 기존 순서 결손으로 d2-b.4 자체가 바이트 재현되지 않는다(LOG_impl I-70 §8). **바이트 정규화(2026-12-13, 값 불변, DECISIONS 27-50, LOG_impl I-71)**: `rule_a.index_vars` 키·`rule_a.unknown` 을 정렬해 쓴다(엔진 `_mark_index_vars`·생성기 `_rule_a`). 확정 cases_b 는 다시 생성하지 않고 두 필드만 제자리 정렬(29 파일, 값 비교 100/100 같음) — 판 이름 d2-b.4 유지, 해시 de0e97fe… → **e15281a09854fee7a92dc60ab45a5ae56b6c6096c60deef79645cb74e24bb609**(cases_digest, manifest 포함), manifest 를 뺀 케이스 파일 해시 d2c88039558722f23122a374e6e1a024a3413afe5ebe19d72a28ef73d2da6717. 증거: 정렬 뒤 다른 해시 시드(4242)로 다시 생성한 `evaluation/reviews/runlogs/I-2026-12-12-71/cases_b_I70b` 와 manifest 를 뺀 케이스 파일 100/100 바이트 같음(`compare_sorted_b4_vs_I70b.txt`). 정렬 전 원본은 `runlogs/I-2026-12-12-71/before/cases_b_d2b4_orig/`.

**판 d2-b.3 — 경계 중심 케이스, 이전 판(2026-12-12, DECISIONS 27-40–27-43 · D10 · LOG_impl I-61·I-63·I-64·I-65)** — d2-b.2 와 형식이 같고 다음이 더해졌다. (1) 빈칸 사유(`unfilled[].code`, by tool): `nonview_return`(결과를 쓰는 비-view 외부 호출)·`lowlevel_result`·`gasleft`·`yul_world_read`(extcodesize·extcodehash·balance·returndatasize·blockhash·gas), by generator `local_copy_index`(memory 복사본 index 를 진입 키로 풀지 못함). (2) `unfilled[].write_only = true` — 쓰기만 하는 칸의 빈칸 행, completeness 에서 세지 않는다. (3) `entry_keyed[]` 에 memory 복사본 index 를 AST 별칭으로 푼 진입 키(`sc[lk2[id].e]`). (4) 반복 상한 폭 0 칸의 값은 3(`base_point.loop_bound_value{칸: 3}`), 기준점(정수·bool)과 함께 값을 먼저 정하고 케이스를 만든다 — 반복 키 펼치기·배열 원소 수가 그 값을 따른다. (5) `range.index_fixed[].kinds` — 폭 0 고정 사유 전체 목록(`kind` 는 첫 사유, 하위 호환). (6) `context["address(this).balance"]`(정수 wei, 함수 안에서 읽는 값 = msg.value 포함 — 하네스는 배포 주소에 B − value 를 놓는다). (7) 정적 Yul unsupported: 엔진 footprint 에 해석기가 거부할 Yul 이 있으면 B0 경로가 닿지 않아도 `unsupported_reason = yul`, `unsupported_detail = "static:<kinds>"`, `yul_static[[kind, what, fn]]`; 함수 행(`_functions.jsonl`)에 엔진·AST 대조 `yul_static{engine, ast, ast_only_fns, engine_only_fns}`. (8) 기준점: 검사가 msg.sender 와 상수 주소의 같음을 요구하면 케이스 `sender` 가 그 주소 별칭(27-43 가); 동적 배열 `.length` 대 상수 → 원소 수(`base_point.array_len{칸: n}`, 상한 8, 넘으면 `unmatched[].why = length_capped`), 길이끼리 같음으로 묶인 배열은 같은 길이(`centers["<칸>.length"].via_group`); 직선 getter 펼치기(D10 — 27-11 규칙: modifier 없음, require/assert·지역 선언 뒤 마지막 return) — 펼친 원자의 `centers[…].getter = true`, `base_point.getter_expand`. (10) ETH 전송(27-46): 폐포에 `.transfer`·`.send`·`call{value}`·`f{value}`·Yul call value·selfdestruct(값이 상수 0 이 아님)가 있으면 `unsupported_reason = eth_transfer`, `eth_transfer[[kind, text]]`; 겹치는 사유는 `unsupported_reasons[]`(우선순위 library_storage_param > yul > eth_transfer > engine_error). (9) 칸 도출(engine_api, I-64): 위치로만 쓰인 맨 상태변수 이름(`holders.contains(x)` 수신자)과, 번역된 멤버 칸이 있는 struct 뿌리의 본문 글자 참조는 전체 칸을 내지 않는다. (11) 생성 상한(27-47·27-48·27-49, I-66): 함수가 생성 중 시간·메모리 상한에 걸려도 케이스를 쓴다 — `generation_cap{kind: func_timeout|memory_cap|target_timeout|worker_error, stage, limit, measured, filled_by: static_before_evaluate, engine_checked: false}`, `engine_check.status = <kind>`. 함수 행(`_validate/rows.jsonl`)에 단계 시간 `time_s{analyze, structure, build, evaluate[]}`, 케이스 행에 `evaluate_s`. manifest 요약에 `func_timeout_s`·`target_timeout_s`·`evaluate_time_s{n,max,p50,p90,mean,over_60s,at_or_over_limit}`·`generation_cap_cases`·`completeness_engine_checked`·`completeness_generation_cap`·`functions_without_case`. 엔진 D2-44·45(I-66) 뒤의 엔진으로 engine_check 한다. **생성 2026-12-12 20:04(LOG_impl I-67) — 100 함수 ok, 케이스 100, 판 해시 3830a3e1631af006b90601ae94660b3e3ebeffeed41d5dcb1b8b89b3d034046d, deps 엔진 지문 f4261f34…, 생성 상한 1200/1800 s.**

**판 d2-b.2 — 경계 중심 정본 케이스(이전 판, 당시 생성기 최종 후보, 2026-12-12, DECISIONS 27-31–27-39 · LOG_impl I-54–I-56)** — `gen_cases.py --boundary`, 출력 `evaluation/Dataset/cases_b/`, 함수당 케이스 하나 `case_kind = "B0"`(파일 꼬리 `__B0.json`, `variant` 없음). 값 채우기 골격(구체 키 별칭·외부 반환 규칙 27-30·27-34·27-35·27-37)은 d2-a.17 과 같고, 값 규칙만 기준점(27-31·27-32)이다. 새 필드: `base_point{version, centers{칸: {kind, branch(check|revert|return|plain), op?, c?, truth, same_as?, where}}, conflicts[], unmatched, unmatched_why{}, early_return, payable, guard_equal[], moved{칸: {from, to, because[]}}}`; `range.vars[].bounds{"1"…"5": [lo, hi]}`(기준점 v 에서 [v−w, v+w], 타입 범위를 넘으면 안쪽으로 밀기 — 점 수 2w+1)·`range.vars[].boundary{op, c, kind, branch, where, crosses_w1}`·`range.widths`·`range.criterion_b{checked, violations[], moved_for_distinct[]}`; `range.index_fixed[].kind` 에 규칙 A 의 control·direct·data 와 함께 `loop_bound`·`array_index`·`mapping_key`(AST 로 index 식·반복 조건에서 읽히는 진입 칸 — 지역 변수 값·callee 반환식·struct 생성식·memory 필드 별칭을 따라감); `same_cell[].reason`(guard_equal | external_effect_unmodeled — 사유 없는 겹침은 `invalid_reason = same_cell_unexplained` 로 `_invalid`); `reinstantiate` 는 폭 0 고정을 옮긴 뒤 남은 범위 변수로 다시 정한다. `value` = `context["msg.value"]`(payable 직접 검사일 때만 0 이 아님).
파일럿 집계 d2-b.2(2026-12-12T13:10:43, `--defs pilot_defs.txt`): 100 함수 ok, B0 100(유효 100·`_invalid` 0) · full 58 · partial 24 · unsupported 18(yul 12, library_storage_param 6) · engine_check ok 87·yul_unsupported 13 · unfilled_by tool 76·generator 87. 판단 기준 B 검사 30·위반 0, moved 1(ve.merge `_to` 1→2, 폭 0 고정 칸이라 moved_for_distinct 0), same_cell external_effect_unmodeled 1·사유 없음 0, reinstantiate 0, 폭 0 고정 kind control 46·direct 15·data 69·array_index 3·mapping_key 6·loop_bound 1, 기준점이 정해진 함수 38·조기 return 91 회·충돌 8, msg.value ≠ 0 은 Staking.stake 1. 판 내용 해시 `ee0dc317e52658291e1489101da451d11306016d38ec09fc99470ec98f42de97`(101 파일). 하네스로 돌리려면 케이스 폴더 인자가 필요하다(27-38).

**판 d2-a.17 (2026-12-12, DECISIONS 27-34·27-37 · LOG_impl I-51·I-52)** — 형식(필드·열)은 d2-a.16 과 같다. 바뀐 것(생성기): (1) 컨트랙트 타입 수신자의 public 상태변수 getter 호출도 `contract_receiver_return` 빈칸 행. (2) 반복마다 바뀌는 **수신자**(반복 안 호출의 수신자 식이 반복 안에서 쓰이는 이름을 씀)의 IReturn 칸도 비운다(`ireturn_varying_args`, 27-37 (1)). (3) 수신자 주소 풀기(27-37 (2)) — AST 가 지역 memory struct 필드 복사(`reserveCache.aTokenAddress = reserve.aTokenAddress` 와 그 변수를 돌려준 호출)와 지역 storage 포인터 초기화식(다시 묶이지 않은 것)을 따라 수신자를 진입 이름 식으로 풀고, 상수 주소(`IKeep3rV1 constant KP3R = IKeep3rV1(0x…)`)는 리터럴 별칭으로 `call.receiver_address` 를 채운다. 실행 중에만 정해지는 수신자·튜플 반환(`returns`)은 그대로 둔다(하네스 몫, 27-37 (3)(4)).
파일럿 집계 d2-a.17(2026-12-12T06:57:16, 100 함수 182 케이스): full 106 · partial 49 · unsupported 27 · engine_check ok 165·yul_unsupported 17 · unfilled_by tool 145·generator 168. d2-a.16 과 다른 것(`evaluation/reviews/evidence/diff_a16_a17.out.txt`·`diff_a16_a17_external.txt`): completeness full → partial 4(ComptrollerG7._setCompSpeed C0·C2a·C2b — getter `cToken.borrowIndex()`·`CToken(cToken).totalSupply()`·`totalBorrows()`, RewardsManager.rescueTokens C0 — 반복 수신자 `token`). 하네스가 mock 을 못 놓는 externals 행 71 → 45(returns_member 35 · no_receiver 10 — `aclManager` 6·`ProxyInterface(proxy)` 3·`IKeep3rV1Helper()` 1, KNOWN_ISSUES I41). 판 내용 해시 `e114e660670ddbff4d738cbe62de384c2a9eda94862973c85917cf85aa1d5616`(183 파일). CSV: unfilled 313·cases 182. 생성기 최종 후보가 아니다.

**판 d2-a.16 (2026-12-12, DECISIONS 27-34·27-35 · LOG_impl I-48·I-49)** — 형식(필드·열)은 d2-a.15 와 같다. 새 빈칸 사유 둘(by tool): `ireturn_varying_args` — 인자가 달라질 수 있는 IReturn 칸(같은 칸의 호출 지점들이 서로 다른 인자를 쓰거나, 반복 안에서 반복 중에 쓰이는 이름을 인자로 쓰거나, (수신자 주소, 함수, 반환 접근)으로 묶이는 다른 칸과 인자가 다름)은 값을 넣지 않는다. 그 칸은 `externals` 에서 빠지고 `unfilled` 에만 있으며 iqdebug 입력에도 없다(IQDebug ⊤, 하네스는 기본 mock). `contract_receiver_return` — 컨트랙트 타입(interface 가 아닌 contract — 본문 없는 abstract 포함) 수신자의 외부 호출(this·super·타입 이름 제외). IReturn 칸은 interface 에만 있으므로 그 인스턴스 상태·반환은 입력 칸이 없다. 판정은 solc AST(`ast_conds.Walk`, 외부 호출 기록은 깊이 6 까지)로 한다.
파일럿 집계 d2-a.16(2026-12-12T06:22:49, 100 함수 182 케이스): full 110 · partial 45 · unsupported 27 · engine_check ok 165·yul_unsupported 17 · unfilled_by tool 125·generator 168. d2-a.15 와 다른 것(`evaluation/reviews/evidence/diff_a15_a16.out.txt`·`diff_a15_a16_external.txt`): completeness full → partial 6, 바뀐 케이스 10 — contract_receiver_return: AniaLottery.getUserTicketValue C0(`tokenStaking.hasStakeWithRewards()`), CToken.seizeInternal C0·C3(`comptroller.seizeAllowed()` — ComptrollerInterface 는 abstract contract), CompoundLens.getCompBalanceMetadata C0(`comp.balanceOf()`·`getCurrentVotes()`), Comptroller.getAccountLiquidity C0(`asset.getAccountSnapshot()`·`oracle.getUnderlyingPrice()`), Keep3rV2OracleFactory.work C0(`feeds[_pairs[i]].update()`·`updateable()`); ireturn_varying_args(CG2 값 → 기본 mock): GovernorAlpha.queue C0·C2a(`timelock.queuedTransactions()`), Pool.getUserAccountData C0·setUserUseReserveAsCollateral C0(`IPriceOracleGetter(params.oracle).getAssetPrice()` — 다른 외부 반환 값 번호가 하나씩 밀림). same_cell 7 행 그대로. value 없는 externals 0. 판 내용 해시 `1fbaa40e99d7cbbcd835e74dad9ff7c66b74917ed112d182fe9941ddb55a0a9d`(183 파일). CSV: unfilled 293·cases 182. 생성기 최종 후보가 아니다(최종은 경계 중심 d2-b).

**판 d2-a.15 (2026-12-12, DECISIONS 27-30 · LOG_impl I-39)** — 형식(필드·열)은 d2-a.14 와 같다(`same_cell.path` 의 외부 반환 꼴만 바뀜). 바뀐 것(생성기): (1) 주소 별칭을 칸의 틀이 아니라 **구체 키**마다 준다 — 반복·배열을 펼친 키(`_reservesList[0..7]`)가 같은 주소가 되어 그 주소를 키로 쓰는 칸이 한 칸으로 겹치던 것(경계 계획이 묶은 칸만 묶음 값). (2) 키 index 안 경로가 이미 값을 놓은 구체 키(`_reservesList[0]`)면 받는다 — 반복 칸은 `[` 가 적은 것부터 채운다. (3) 외부 반환은 수신자 주소·함수·반환 접근이 같을 때만 같은 칸(`unify_cells`) — 수신자가 다른 두 호출을 묶어 값을 강제로 같게 만들던 것. (4) 같은 구체 키는 한 번만 놓는다 — 배열 원소 채우기와 변수 index 칸 펼치기가 같은 키를 두 번 놓아, d2-a.14 EnumerableMap._get C0 은 baseline 값(0x12·0x14·0x16)과 IQDebug 값(0x18·0x19·0x1a)이 달랐다.
파일럿 집계 d2-a.15(2026-12-12T04:52:36, 100 함수 182 케이스, `--defs pilot_defs.txt`): full 116 · partial 39 · unsupported 27(yul 16, library_storage_param 11) · engine_check ok 165·yul_unsupported 17 · unfilled_by tool 112·generator 168·unknown 0. d2-a.14 와 다른 것(`evaluation/reviews/evidence/diff_a14_a15.out.txt`): completeness 변화 0, 바뀐 케이스 10 — BorrowLogic.executeRepay C0·C2a·C2b·C3(외부 반환 2 개가 다른 값), EnumerableMap._get C0(같은 키 값 하나, same_cell 3 행 없어짐), Keep3rV2OracleFactory.work C0(`feeds[_pairs[k]]` 주소가 서로 다름), Payment.approve C0·C2a(같은 수신자 a2·같은 함수 `token.allowance()`·`IBEP20(token).allowance()` 가 새로 same_cell — d2-a.14 는 IQDebug 20·30 대 baseline mock 한 값으로 어긋났다), Pool.getUserAccountData C0(반복 키 주소가 서로 다르고 `_reserves[_reservesList[0..7]].*` 72 행을 채움 — generator 빈칸 240 → 168), Pool.setUserUseReserveAsCollateral C0(반복 키 주소가 서로 다름, same_cell 44 행 없어짐). same_cell 57 → 7 행(C3 5·Payment 2). 판 내용 해시 `9cf41dd283fe94397916092fe2235c0f79a1c28e79d3ac3b4493498b6e18421d`(183 파일). CSV: unfilled 280·cases 182.

**판 d2-a.14 (2026-12-12, DECISIONS 27-29 · LOG_impl I-35)** — 형식(필드·열)은 d2-a.13 과 같다. 바뀐 것(엔진 칸 도출): (1) 이름 있는 storage 반환 변수를 지역 포인터로 다룬다(G1). (2) 옮길 수 없는 초기화식의 지역 storage 포인터를 거친 접근은 27-18 동등 라벨로 옮기거나 뿌리 전체 칸을 남긴다(G2). (3) struct 라벨 칸을 멤버 칸으로 펼칠 때 동등 키·반복 머리(loopIndex)·distinctFrom 을 멤버 칸에 물려준다.
파일럿 집계 d2-a.14(2026-12-12T03:20:55, 100 함수 182 케이스, `--defs pilot_defs.txt`): full 116 · partial 39 · unsupported 27(yul 16, library_storage_param 11) · engine_check ok 165·yul_unsupported 17 · unfilled_by tool 112·generator 240·unknown 0. d2-a.13 과 다른 것: completeness 변화 0, 바뀐 케이스 2 — Pool.getUserAccountData C0(빈칸 행만: `_reserves[_reservesList[0]].*` loop_key_not_case_slot)·setUserUseReserveAsCollateral C0(반복 키 칸 `_reserves[_reservesList[0]].*` 를 채우고 loop_cap 행, 그에 따라 값 번호가 밀림). 둘 다 G2 로 새로 옮겨진 `currentReserve` 접근이다. (3) 없이 처음 생성한 판은 이 두 케이스가 engine_error(`vars` 미해결)였다(LOG_impl I-35, 버림). 판 내용 해시 `2ac7f970c6d185beea29d82838d6a6654479db816f3745872ea28c6a40e8d508`(183 파일). CSV: unfilled 352·cases 182.

**판 d2-a.13 (2026-12-11, DECISIONS 27-26·27-28 · LOG_impl I-29)** — 형식(필드·열)은 d2-a.12 와 같다. 바뀐 것: (1) storage 참조 파라미터가 옮길 수 없는 위치에 묶여도 그 파라미터를 거친 접근이 뿌리 전체 칸을 남긴다(27-26). (2) 새 빈칸 사유 `entry_index_written`(generator) — 27-22 의 먼저 쓰임 판정으로만 남은 mapping 전체 칸. 예전엔 `whole_mapping` 에 섞여 있었다(I37 집계용, 27-28).
파일럿 집계 d2-a.13(2026-12-11T23:34:42, 100 함수 182 케이스, `--defs pilot_defs.txt`): full 116 · partial 39 · unsupported 27(yul 16, library_storage_param 11) · engine_check ok 165·yul_unsupported 17 · unfilled_by tool 112·generator 150·unknown 0. d2-a.12 와 다른 것: completeness 변화 0, 바뀐 케이스 5(빈칸 사유만) — AOC_BEP.transferFrom 3(`levels`)·GovernorAlpha.propose 2(`proposals`)의 whole_mapping → entry_index_written. (1)로 바뀐 파일럿 케이스는 없다. 판 내용 해시 `ec2a5bc3…`.

**판 d2-a.12 (2026-12-11, DECISIONS 27-25 · LOG_impl I-27)** — 형식(필드·열)은 d2-a.11 과 같다. 바뀐 것: (1) 원소 안 배열도 원소 목록 — 안쪽 배열 원소 행(`nested[0][1]`, `criteriaResolvers[0].criteriaProof[2]`)과 **안쪽 배열마다 길이 행**(`nested[0]` 길이, 파라미터면 `fields` 의 `criteriaResolvers[0].criteriaProof` 길이)이 생긴다. (2) 파라미터 배열도 배열 칸 하나 — 리터럴 index 접근이면 그만큼 원소, 원소마다 주소 별칭이 다르다(예전엔 원소 칸 템플릿 하나로 정해 `tokens[0..2]` 가 모두 a1). (3) 동적 배열을 지나는 옮길 수 없는 순수 대입은 전체 칸 빈칸(`whole_mapping` 등). (4) 새 빈칸 사유 `elem_inner_mapping`(tool) — 원소 안 mapping 을 옮길 수 없게 접근한 동적 배열 전체 칸. (5) callee storage 파라미터를 거친 옮길 수 없는 접근의 전체 칸이 묶인 상태변수 이름으로 나온다(예전엔 파라미터 이름으로 표시돼 칸이 없었다).
파일럿 집계 d2-a.12(2026-12-11T23:03:56, 100 함수 182 케이스, `--defs pilot_defs.txt`): full 116 · partial 39 · unsupported 27(yul 16, library_storage_param 11) · engine_check ok 165·yul_unsupported 17 · unfilled_by tool 112·generator 150·unknown 0. d2-a.11 과 다른 것: completeness 변화 0, 바뀐 케이스 6(JSON 전체 비교, 4 함수) — Consideration.fulfillAdvancedOrder 2(파라미터 `criteriaResolvers[i].criteriaProof` 안쪽 배열 원소 9 + 안쪽 길이 행 3, bytes32 상수 값 번호 재배정), ERC1155.balanceOfBatch 1·RewardsManager.rescueTokens 2(파라미터 주소 원소 별칭이 원소마다 다름), Pool.setUserUseReserveAsCollateral 1(SupplyLogic 의 storage 파라미터를 거친 접근 → 전체 칸 `_reserves`·`_reservesList` whole_mapping 2 행, 원래 partial). 판 내용 해시 `91c03f39…`.

**판 d2-a.11 (2026-12-11, DECISIONS 27-23 · LOG_impl I-25)** — 형식(필드·열)은 d2-a.10 과 같다. 바뀐 것: (1) 엔진이 동적 배열을 배열 칸 하나로 낸다 — 원소 값 행(`state` 의 `arr[0]`·`arr[1].a` …)과 길이 행의 모양은 그대로이고, 원소 index 를 옮길 수 없어 `local_index` 로 남던 동적 배열 원소 칸이 배열 칸으로 채워진다. (2) 원소 수 = max(3, 리터럴 index 최대 + 1). (3) 길이 행은 배열마다 하나이고 값은 그 배열에 넣은 원소 수의 최댓값(엔진 길이 규칙과 같다). (4) 원소 칸 값은 원소마다 따로 정한다 — 주소 원소가 모두 같은 별칭이던 것(`_validators[1] = _validators[2] = a2`)이 원소마다 다른 별칭이 된다(배열 칸 경로가 원소마다 칸을 따로 채운다).
파일럿 집계 d2-a.11(2026-12-11T22:07:01, 100 함수 182 케이스, `--defs pilot_defs.txt`): full 116 · partial 39 · unsupported 27(yul 16 = control 2·state_op 8·pointer 6, library_storage_param 11) · engine_check ok 165·yul_unsupported 17 · unfilled_by tool 112·generator 148·unknown 0. d2-a.10 과 다른 것: completeness 변화 0, 바뀐 케이스 7(4 함수) — GovernorAlpha.queue 2 케이스(`proposals[proposalId].{targets,values,signatures,calldatas}[i]` local_index 4 행 → 배열 칸, signatures·calldatas 원소는 dynamic_bytes 6 행), Keep3rV2OracleFactory.work·StakingRewardsDualV2.removeMigrator·Staking.unstake 5 케이스(주소 원소 별칭이 원소마다 달라짐, Keep3r 는 그에 따라 `feeds[..]` 키 3 개). 판 내용 해시(`evaluation/reviews/evidence/cases_digest.py`) `1f2516e4…`.

**판 d2-a.10 (2026-12-11, DECISIONS 27-21 보완 · LOG_impl I-10)** — 형식(필드·열)은 d2-a.9 와 같고 뜻을 고정한다.
(1) 사유 우선순위: `library_storage_param` > `yul` > `engine_error`. (2) `unsupported_detail` 은 **고른 사유에 딸린 값**이다 — 사유가 `yul` 일 때만 kind 를 적고, 다른 사유면 없다. 사유가 겹친 케이스(예: History._clear — library_storage_param 이면서 엔진도 Yul 로 멈춤)의 Yul 종류는 `engine_check.kind` 에만 남는다. (3) `yul_unsupported` 판정은 맨 바깥 예외이거나 `raise … from` 사슬일 때만(`__context__` 는 따라가지 않는다). (4) d2-a.8·9 에서 뜻이 바뀐 기존 값: `completeness = unsupported` 는 '엔진 evaluate 가 멈춤'(d2-a.3)에서 '엔진이 멈췄거나 태그 판정으로 미지원'으로 넓어졌다 — 엔진이 멈췄는지는 `engine_check.status` 로 센다. `engine_check.status = engine_error` 는 d2-a.8 까지 Yul 미지원을 포함했고 d2-a.9 부터는 예상 못 한 예외만이다 — 판을 넘는 비교는 판을 표시한다. (5) **manifest 의 `cases`(·`invalid`)가 이 판의 유일한 정본 목록이다.** 생성기는 임시 폴더에 다 쓴 뒤 바꿔치기하므로 폴더 안 케이스 파일 집합 = manifest 목록이고, 소비자는 폴더를 훑지 말고 manifest 를 읽으며 케이스마다 `generator.version` 이 manifest `summary.generator` 와 같은지 확인한다. 범위를 좁힌 생성(`--only`·`--ids`·`--defs`·`--every`)은 `--out` 을 명시해야 한다. `_export` 는 바꿔치기 때 사라지므로 `export_cases_csv.py` 로 다시 만든다. 생성 전 사전 점검(solc·의존성 빌드가 보이는지, 상대경로 `IQDEBUG_SOLC_DIR` 은 절대경로로)을 하고, 성공 함수가 0 이거나, 이전 판과 범위(scope·irel)가 다르거나, 같은 범위의 이전 판보다 성공 함수가 줄거나, 출력 폴더는 있는데 이전 manifest 를 읽지 못하면 바꿔치기를 멈춘다(`--force-replace` 로만 덮는다, LOG_impl I-15·I-17·I-19). 출력 폴더가 없을 때만 처음 생성으로 본다. 판 고정 해시는 `evaluation/reviews/evidence/cases_digest.py`. (6) 판마다 이 절에 파일럿 집계를 남긴다(이전 판과 비교할 수 있게 — VERIFY_I-2026-12-11-03 (e)): 아래 '파일럿 집계' 줄.
파일럿 집계 d2-a.10(2026-12-11T18:29:42, 100 함수 182 케이스, `--defs pilot_defs.txt`): full 116 · partial 39 · unsupported 27(yul 16 = control 2·state_op 8·pointer 6, library_storage_param 11) · engine_check ok 165·yul_unsupported 17 · unfilled_by tool 100·generator 156·unknown 0. d2-a.9 와 다른 것: AOC_BEP.transferFrom 3 케이스 full → partial(27-22, `levels`). (참고 d2-a.9: full 119 · partial 36 · unsupported 27, unfilled_by tool 100·generator 151.)

**판 d2-a.9 (2026-12-11, DECISIONS 27-21)** — 엔진이 Yul 미지원(`YulUnsupported`)으로 멈춘 케이스는 `engine_check.status = "yul_unsupported"`(+ `kind`), `unsupported_reason = "yul"`, `unsupported_detail` = kind(control·terminate·pointer·state_op·value·unparsed). `engine_error` 는 그 밖의 예상 못 한 예외만. `_export/cases.csv` 에 `unsupported_detail` 열, manifest summary 에 `unsupported_yul_detail` 집계.

**판 d2-a.8 (2026-12-11, DECISIONS 27-20)** — 케이스에 `unsupported_reason` 필드가 생겼다(completeness == `unsupported` 일 때만): `library_storage_param`(storage 참조 파라미터를 받는 라이브러리 함수 — 타입 AST 태그로 판정, 110 함수, 재현 `count_library_storage_param.py`) 또는 `engine_error`(evaluate 예외, d2-a.3). 두 사유가 겹치면 `library_storage_param`. 케이스 자체는 그대로 만든다(슬롯·값·engine_check). `_export/cases.csv` 에 `unsupported_reason` 열, manifest summary 에 `unsupported_reason` 집계.

**판 d2-a.7 (2026-12-10, DECISIONS 27-19)** — 형식은 d2-a.6 과 같다. 엔진 슬롯의 `distinctFrom` 이 있으면 생성기가 각 (읽는 경로, 쓴 경로) 를
이 케이스 값으로 구체 경로로 풀어 서로 다를 때만 채우고, 아니면 unfilled(`entry_key_aliased`, by generator). 반복 키는 1 씩 센다. 구조체 생성 인자·enum 형변환
키가 채워진다(`_eModeCategories[_usersEModeCategory[user]]`, `byMode[L.Mode(v)]`). 한정 이름 형변환 키 값은 안쪽 값.

**판 d2-a.6 (2026-12-10, DECISIONS 27-18)** — `unfilled[]` 마다 `code`(고정 사유 코드)·`by`(`tool` = IQDebug 가 그 칸을 입력으로 받을 형식이 없다 —
사용자도 넣을 수 없다 / `generator` = 도구는 받는다((+) 구체 키 칸·원소 입력) — 생성기에 키·값 규칙이 없다)가 붙는다. 분류표 = `make_cases.UNFILLED_CODES`
(사유 문구 앞부분으로 맞춘다 — 엔진 문구 `varModeReason`·입력 거부 진단도 같은 표). tool: `dynamic_bytes`·`storage_ref_no_location`·`engine_rejected`·
`whole_container_no_format`·`elem_key_rejected`·`elem_is_container`·`enum_members_unknown`·`no_input_format`. generator: `local_index`·`call_index`·`loop_index`·
`array_template`·`whole_mapping`·`mapping_no_var_mode`·`loop_bound_unknown`·`loop_key_not_case_slot`·`loop_cap`·`static_array_cap`·`elem_key_build`·
`storage_ref_no_hint`·`storage_ref_no_index_name`·`concrete_key_needed`. 표에 없으면 `unknown`/`null`(test_gen_cases 가 막는다).
`_validate/cases.jsonl` 에 `unfilled_tool`·`unfilled_generator`·`unfilled_unknown`, `manifest.json` summary 에 `unfilled_by`.
엑셀용 CSV: `python evaluation/Dataset/export_cases_csv.py` → `cases_v2/_export/unfilled.csv`(빈 칸 한 줄)·`cases.csv`(케이스 한 줄), UTF-8 BOM.
주의: 엔진이 템플릿 칸조차 내지 못한 접근(I35 같은 결손)은 `unfilled` 에 나타나지 않는다 — baseline SLOAD 대조("케이스 밖 칸 읽음")로만 드러난다.

**판 d2-a.5 (2026-12-10, DECISIONS 27-18)** — 형식은 d2-a.4 와 같다. 반복 index 칸(엔진 슬롯 `loopIndex`)을 반복 머리대로 만든 구체 키로 채운다 —
`entry_keyed` 에 `{slot: "levels[i].start", entry_key: "levels[1].start"}` 처럼 키마다 한 줄. 끝 값을 이 케이스 입력으로 못 정하면 unfilled(`반복 끝 값(…)을 …`),
키가 8 개를 넘으면 앞 8 개만(unfilled `반복 키 N 개 중 앞 8 개만`).

**판 d2-a.4 (2026-12-10, DECISIONS 27-18)** — 형식은 d2-a.3 과 같다. `entry_keyed` 가 지역변수 키 칸에도 생기고(`_ownedTokens[from][tokenIndex]` →
`_ownedTokens[from][_ownedTokensIndex[tokenId]]`), 예전에 mapping 전체 칸이던 callee 지역변수 접근이 동등 라벨 칸(`list[to][count[to]]`)으로 나온다.
동등 키의 index 는 다른 칸 경로일 수 있고(그 칸에 넣은 값이 키), `칸 ± 상수` 는 생성기가 계산한다.

**판 d2-a.3 (2026-12-10, DECISIONS 27-17)** — 형식은 d2-a.2 와 같다. `completeness` 값에 `unsupported` 가 더해졌다: `engine_check.status = engine_error`
(엔진 evaluate 예외)인 케이스. full/partial 집계에 넣지 않는다.

**판 d2-a.2 (2026-12-10, DECISIONS 27-16)** — 형식은 d2-a.1 과 같다. constant 이름 키(`roles[ROLE_X]`·`m[deadAddress]`)의 구체 키 값이
solc AST 초기식 계산값이 됐고, mapping(string ⇒ …) 의 문자열 constant 키가 풀린다(state `path` 의 키 글 = JSON 문자열 `"…"`, `storage` = keccak(키 바이트 ‖ slot)).
함수 행에 `const_diff{이름: [엔진 값, AST 값]}`(대조용 — 값에는 AST 쪽만 쓴다).

**판 d2-a.1 (2026-12-07, 생성기 2 판 `gen_cases.py` — DECISIONS 27-14·27-15)** — 값을 IQDebug 분석에 의존하지 않고 코드(solc AST)와 타입으로만 정한다.
함수마다 케이스가 여러 개다: `case_id` 끝에 `#C0`·`#C2a`·`#C2b`·`#C3`·(`--irel` 일 때) `#CR`, 파일 이름 끝 `__C0.json` 등. 출력 폴더 `evaluation/Dataset/cases_v2/`.
- `case_kind` — `C0`(타입별 기본값) · `C2`(직접 비교 상수) · `C3`(주소 같은 별칭) · `CR`(정수 관계, 기본 꺼짐).
- `variant`(C0 에는 없음) — `{rule: slot_eq_const | addr_same_alias | int_same_value, slot, from, to, same_as?, op, cond(require·assert·IfStatement…),
  where{file, line, src = "파일:시작:길이"}, via[호출 경로 함수 이름]}`. 근거 비교는 solc AST 에서 찾은 것이고 결과를 보지 않고 정한 순서(순회 순)다.
- 빠진 것: `boundary`(경계 계획·z3) 블록, 엔진 진단(`first_failure` 등) — 2 판은 값을 정하는 데 엔진 조건을 쓰지 않는다.
- `same_cell`(있으면) — 서로 다른 두 키가 같은 구체 칸이 되어 앞의 값으로 맞춘 기록(예: C3 로 `m[owner]`·`m[msg.sender]` 가 같은 칸). d2-a.15 부터 외부 반환(IReturn)은 `path` 가 `<수신자 별칭>.<함수>()<반환 접근>` 이고, 수신자 주소·함수·반환 접근이 모두 같을 때만 같은 칸이다(baseline mock 이 (주소, selector) 단위이고 인자를 보지 않으므로 — 예 Payment.approve 의 `token.allowance()`·`IBEP20(token).allowance()`). 수신자 주소가 없는 외부 반환은 묶지 않는다. 같은 구체 키는 한 번만 놓으므로 자기 자신과의 행은 없다. 형식(필드)은 그대로다.
- 나머지 필드(addresses·params·state·externals·unfilled·range·iqdebug·baseline)는 1 판과 같다. 함수 행(`_validate/rows.jsonl`)에
  비교 통계(`comparisons`·`direct`·`indirect`)와 칸 집합 완전성(`slot_check{ast_only, slot_only}` — 뿌리 이름 수준, 과대근사)이 있다.

**판 d1-c.1 (2026-12-02, 구현 세션 P1-4)** — 새 입력 모델(`evaluation/INPUT_KEY_MODEL_DESIGN.md` v0.6)을 생성기에 반영. baseline 쪽에 영향이 있는 변경:
인덱스 변수 폭 0(`range.index_fixed` — mapping 키 경로의 `reinstantiate` 없어짐) · 규칙 A 분석이 불완전한 함수는 범위 실험에서 제외(`range.excluded`) ·
별칭 주소 id = hex 값 · bytesN 값 · **storage 경로마다 실제 위치(`storage`: slot·offset·타입)** · 케이스별 `baseline.ready`.
전달 메모 = `evaluation/reviews/HANDOFF_baseline_d1c1.md`.
**판 d1-c.4 (2026-12-03)** — `sender` 별칭 id = 그 hex 의 정수값(예전 예약 id 101; 엔진이 주소 → 정수 형변환을 id 값으로 한다), keccak 상수 키·주소 형변환 키가
구체 키가 됨(엔진), 거부된 키 → unfilled(케이스는 partial). 전달 메모 §6.
**판 d1-c.5·d1-c.6 (2026-12-04)** — 형식(필드)은 그대로이고 **어떤 칸이 슬롯인가**가 바뀌었다(DECISIONS D2-30, 전달 메모 §7):
storage 위치로만 쓰이는 식(storage 참조 인자·포인터 초기화식)은 칸이 아니다 · 지역 storage 포인터를 거친 접근은 포인터가 묶일 수 있는 실제 위치로
번역된 칸 · struct 값은 잎 멤버 칸만 · mapping 아래 동적 배열(경로 배열, 예: `_roles[r].members._inner._values`)도 길이 줄(`length`) + 원소 줄로 채운다.
`unfilled` 사유 "mapping 전체 슬롯" 은 이제 진짜 mapping 전체 칸만이고, 인덱스가 지역변수인 칸·변수 방식 불가 칸은 각자 사유로 나뉜다.
엔진 쪽 수정(D2-24–31)으로 케이스 수 2,409(d1-c.4 2,358), full 1,697 · partial 712.
**판 d1-c.7 (2026-12-05, 작업 중 — 재생성 전)** — baseline 회신(`evaluation/reviews/REPLY_baseline_d1c6.md`) 반영:
배포 코드 위치가 없는 immutable 줄도 `immutable`(`code_refs = null` + `code_refs_missing`, `name`·`declared_in`)로 싣는다(§4-8) ·
`reinstantiate` 줄에 `array_index`(§3) · 생성 엔진을 F0(2026-12-05)와 같은 판으로 · if 갈래 revert 판정 = 반드시(B-27-7) · 첫 실패 지점·경로 지표(§4.1, B-27-8) ·
(다음 단계) 정상 종료까지 가는 입력을 z3 로 다시 고르기(외부 검토 반영 설계 — 경로 기준·실현 가능성·미지원 도달 시 멈춤). 특수 경우 목록은 §6.
**판 d1-c.2 (2026-12-02)** — 키에 내부 함수 호출이 있는 mapping 칸(`userInfo[_msgSender()]`)을 진입 시점 동등 키(`userInfo[msg.sender]`)로 채운다
(`INPUT_KEY_MODEL_DESIGN.md` §3.6). 형식 변경은 `entry_keyed` 목록 하나 — 그 칸의 `state[].slot` 은 원래 키, `path`·IQDebug 입력은 동등 키 기준.

## 1. 원칙

1. **선정 함수 하나 = 정본 케이스 하나.** 모든 도구의 입력(IQDebug 슬롯 입력, forge 테스트, cast 명령, Hardhat 스크립트)은
   이 파일에서 **기계적으로** 생성하고 손으로 고치지 않는다.
2. **채우는 상태 = IQDebug 가 도출한 디버깅 슬롯**(진입 시점에 함수가 읽는 칸). 슬롯이 빠뜨린 상태는 baseline 에서 0, IQDebug 에서 ⊤ 라
   포함 관계(⊤ ⊇ 0)가 유지된다 — 건전성 비교에는 영향이 없고, `unfilled`·정밀도로 드러난다.
3. **IQDebug 슬롯은 전부 구체값으로 채운다**(§0.1-3). 채우지 못한 슬롯은 `unfilled` 에 사유와 함께 남기고 케이스를 표시한다.
4. **범위는 정수만**(§0.1-4). 주소·bool·enum 은 구체값 하나. 범위 폭 w ∈ {0,1,2,3,4,5} 는 모든 정수 변수에 같게 준다(실행할 때 매개변수).
   **예외: 인덱스 변수는 폭 0**(2026-12-01, `INPUT_KEY_MODEL_DESIGN.md` §3.1 규칙 A) — mapping 키 값에 데이터·제어 의존으로 영향을 주는 진입 변수는
   `range.vars` 에 넣지 않는다(`range.index_fixed` 에 따로 적는다). 그래서 mapping 키 경로는 조합마다 바뀌지 않는다(d1-c.1 부터). 배열 index 는 규칙 A 대상이 아니므로(배열 입력은 위치), 범위 변수가 배열 index 면 `reinstantiate` 가 남는다(파일럿 224 케이스 중 1).
   규칙 A 분석이 흐름을 따라가지 못한 함수(`rule_a.unknown`)는 인덱스 변수가 빠졌을 수 있어 **범위 실험에서 뺀다**(`range.vars` = [], `range.excluded`
   = `"rule_a_unknown"`) — 폭 0(w = 0) 비교에는 그대로 쓴다(2026-12-02 사용자 결정).
5. **결정적.** 같은 데이터셋·같은 생성기 버전이면 같은 케이스가 나온다(무작위 없음).

## 2. 파일

- `evaluation/Dataset/cases/<타깃 id>/<컨트랙트>.<함수>__<sig 해시 8자>.json` — 케이스 하나.
- `evaluation/Dataset/cases/manifest.json` — 유효 케이스 목록(`cases`: case_id → 파일), 입력이 거부된 케이스(`invalid`), 요약.
  요약의 기록 수 = 선정 함수 수(시간 초과·비정상 종료로 기록되지 않은 함수도 `timeout`·`worker_crash` 로 보충한다).
- `evaluation/Dataset/cases/_invalid/` — `--validate` 에서 IQDebug 가 입력을 거부한 케이스(조사용 — 정본이 아니다).
- `evaluation/Dataset/cases/_validate/rows.jsonl` — 함수별 생성·검증 기록(생성 품질 확인용, 실험 결과 아님).
- 생성기 = `evaluation/Dataset/make_cases.py`.

## 3. 필드

```json
{
  "case_id": "Vault_1a2b3c4d::Vault.withdraw(uint256)",
  "definition_id": "<선정 기록의 정의 id>",
  "target": "<DAppSCAN 상대 경로>",
  "file": "norm_sources/<타깃 id>/<타깃 파일>",
  "contract": "Vault", "function": "withdraw", "sig": "withdraw(uint256)",
  "tier": "T1", "visibility": "external", "mutability": "nonpayable",
  "addresses": {
    "sender": {"hex": "0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266", "id": 101},
    "self": {"hex": "deployed", "id": 1},
    "a1": {"hex": "0x0000000000000000000000000000000000010001", "id": 1001}
  },
  "sender": "sender", "value": 0,
  "context": {"block.timestamp": 1700000000, "block.number": 18000000, "block.chainid": 1},
  "params": [{"name": "amt", "type": "uint256", "value": 10}],
  "state": [
    {"path": "shares[sender]", "slot": "shares[msg.sender]", "value": 20, "index_sources": ["msg.sender"],
     "storage": {"slot": "0x8f…", "offset": 0, "type": "uint256", "bytes": 32, "encoding": "inplace"}},
    {"path": "credit[10]", "slot": "credit[amt]", "value": 30, "index_sources": ["amt"], "storage": {"slot": "0x…", "offset": 0, "…": "…"}},
    {"path": "queue", "length": 3},
    {"path": "queue[0]", "slot": "queue[0]", "value": 40},
    {"path": "oracle", "slot": "oracle", "value": "a1", "env": "receiver"}
  ],
  "externals": [{"group": "CG2", "slot": "oracle.price()", "value": 40, "type": "uint256", "site_named": false,
                 "sites": [{"file": "<타깃 파일>", "src": "2310:14", "line": 57}],
                 "call": {"function": "price", "sig": "price()", "selector": "0xa035b1fe", "canonical": "oracle.price{price()}()",
                          "tail": null, "returns": ["uint256"], "receiver": "oracle", "receiver_address": "a1", "args": []}}],
  "unfilled": [{"slot": "m[i]", "reason": "index 가 함수 지역변수라 진입 시점 값이 없다"}],
  "range": {"vars": [{"slot": "shares[msg.sender]", "center": 20, "signed": false, "bits": 256}],
            "index_fixed": [{"slot": "amt", "kind": "direct"}]},
  "rule_a": {"index_vars": {"amt": "direct"}, "unknown": []},
  "baseline": {"storage_resolved": 4, "storage_unresolved": 0, "layout_error": null, "ready": true},
  "iqdebug": {"shares[msg.sender]": {"t": "interval", "lo": "20", "hi": "20"}, "amt": {"t": "interval", "lo": "10", "hi": "10"}},
  "completeness": "partial",
  "observe": {"exit": ["ret", "state"]},
  "generator": {"version": "d1-c.1", "engine_commit": "<git HEAD>[+dirty]", "slot_fingerprint": "<슬롯 목록 해시>",
                "source_sha256": {"<파일>": "<해시>"}}
}
```

- `addresses` — 별칭 ↔ hex ↔ IQDebug 기호 주소 id. 같은 별칭 = 같은 주소, 다른 별칭 = 다른 주소(§0.1-6). 엔진이 이미 쓰는 id 를 피한다:
  0 = `address(0)`, **1 = `address(this)` = 별칭 `self`**(baseline 은 배포 주소), 100 = `tx.origin` 기본값, 101 = `msg.sender` 기본값(입력이 없을 때).
  생성기의 `sender`(msg.sender·tx.origin) 는 d1-c.4 부터 id = `0xf39f…2266` 의 정수값.
  `tx.origin` 도 직접 호출이므로 `sender`. 그 밖의 별칭 `aN` 은 hex `0x10000 + N`, **id = 그 hex 의 정수값**(d1-c.1 — 엔진은 소스의 주소 리터럴
  id 를 그 값으로 쓰므로 별칭과 리터럴이 엔진·baseline 양쪽에서 같은 체계가 된다. 예전 판: id 1000 + N ≠ hex, 그 전에는 1 부터라 `address(this)` 와 겹쳤다).
  (2026-12-07) 별칭 `litN` = z3 계획기가 소스 조건의 주소 리터럴(`require(owner == 0x5aAe…)`)에 맞춰 칸에 넣은 주소 — hex = 그 리터럴, id = 그 정수값.
- `params` — 함수 파라미터 전부(선언 순). 값(입력 칸이 아니면 없음) = 정수 십진수 / 주소 별칭 / `true`·`false` / enum 멤버 이름.
  struct·배열 파라미터의 필드·원소는 `params[].fields` (`{"path": "p.amount", "value": ...}`). storage 참조 파라미터는 `"location": "poolInfo[pid]"`.
- `state` — 상태 경로 문법은 `이름`, `이름[키]`, `이름.필드` 의 조합(§0.1-6). 키는 **구체값**(정수 / 주소 별칭 / `self`).
  동적 배열은 `{"path": "arr", "length": n}` 한 줄 + 원소 줄. `slot` = 이 값이 채우는 IQDebug 슬롯 키(IQDebug 는 `slot`, baseline 은 `path` 를 읽는다).
  키를 구체값으로 바꿀 수 없는 경우(`m[a + 1]` 같은 식) `"path_expr": true`. d1-c.3 부터 생성기가 형변환(`bytes32(tokenId)`·`uint160(a)`)과
  `address(this)` 를 구체 키로 푼다 — 남은 `path_expr` 줄은 `baseline.ready = false` 로 따로 센다(baseline 하네스에 식 평가기를 두지 않는다).
  `index_sources` = 경로의 index 값을 준 슬롯들. 인덱스 변수는 폭 0 이라 범위 실험에서도 `path` 가 바뀌지 않는다(d1-c.1).
  `reinstantiate: true` 는 d1-c.1 부터 **배열 index** 가 범위 변수일 때만 나온다(mapping 키는 인덱스 변수 폭 0) — 그 줄은 예전처럼 조합마다 `slot` 의 index 식에 그 조합 값을 넣어 경로를 다시 만든다(`storage` 는 중심값 기준). 생성 요약 `with_reinstantiate` 로 센다.
  (d1-c.7) `reinstantiate` 줄에는 **`array_index`** = 경로의 배열 index 단계마다 `{index_pos(경로의 몇 번째 [..], 0 부터 — mapping 키 포함), index(이 경로의 값),
  base_slot(정적 배열 = 배열 slot, 동적 = keccak(slot)), dynamic, element_bytes, elements_per_slot(원소 ≤ 16 바이트, 압축) | slots_per_element,
  rest_slot_delta·rest_offset(그 index 뒤가 struct 멤버뿐일 때 원소 위치 → 최종 위치; 뒤에 index·mapping 이 더 있으면 null — 경로를 다시 풀어야 한다)}`.
  조합 값 `i` 의 위치: 압축이면 slot = base + ⌊i/eps⌋, offset = (i mod eps)·element_bytes, 아니면 slot = base + i·spe + rest_slot_delta, offset = rest_offset.
  **`storage`**(d1-c.1) = 그 경로의 실제 storage 위치 — `slot`(32 바이트 hex), `offset`(slot 안 바이트 위치, 값 타입 압축), `type`(solc 타입 label),
  `bytes`(크기), `encoding`. 정규화본을 기록된 solc 로 컴파일한 storageLayout + keccak(mapping 키는 abi 패딩, bytesN 키는 왼쪽 정렬)으로 계산했다
  (`evaluation/Dataset/storage_paths.py`, Foundry `cast index` 와 대조 회귀 `temp/test_storage_paths.py`). baseline 은 `vm.store`/`anvil_setStorageAt`
  에 그대로 쓴다(같은 slot 의 다른 offset 값과 합쳐서 쓸 것). 풀지 못하면 `storage_unresolved` 에 사유 — `self`(배포 주소)가 키(실행 때 정해짐),
  `path_expr`, 동적 bytes·string 키.
  같은 mapping 에 리터럴 index 슬롯(값 방식)과 변수 방식 슬롯이 함께 있으면 IQDebug 입력은 전부 값 방식 키(`m[address(1001)]`)로 바꾼다
  — `slot` 은 원래 키 그대로 남는다. (입력 모델 v0.5 부터 섞기는 허용이지만, 생성기는 결정성을 위해 이 변환을 유지한다 — 둘 다 유효한 입력이다.)
  storage 참조 파라미터의 `location` 은 IQDebug 용(진입 이름), `location_path` 는 baseline 용(구체값).
- `externals` — CG2(인터페이스 view/pure 반환, IReturn 슬롯) 값. CG3 mock 은 D1-c(아직 없음).
  **`call`**(d1-c.3, baseline 세션 요청) = mock 정보 — `receiver`(수신자 식), `receiver_address`(수신자가 이 케이스의 주소 슬롯·그 형변환이면 그
  별칭, 아니면 null — baseline 이 실행 때 수신자 값을 읽어 정한다), `function`, `returns`(반환값 접근 — 튜플 원소·struct 멤버), `selectors`(그 이름의
  [시그니처, selector] 전부 — 정규화본 컴파일의 methodIdentifiers). **`args: "any"`** — IQDebug 의 IReturn 값은 인자와 무관하게 수신자·함수당 하나다
  (DEBUG_SLOTS §8 사용자 결정 2026-11-27) → baseline mock 도 selector 만으로 모든 인자에 같은 값(`vm.mockCall(addr, selector, ret)`)이어야 같은 입력이다.
- `entry_keyed`(d1-c.2) — 진입 시점 동등 키로 채운 슬롯 `[{"slot": 원래 키, "entry_key": 동등 키}]`. 동등 키가 쓰는 이름이 모두 이 케이스의
  슬롯일 때만 채우고, 아니면 `unfilled`.
- `unfilled` — 채우지 못한 IQDebug 슬롯과 사유. 이 슬롯은 IQDebug 에서 ⊤, baseline 에서 그 도구의 기본값(보통 0).
  baseline 상태가 IQDebug 진입 상태의 한 원소라는 포함 관계는 성립하지만 **같은 제약에서 출발하는 것은 아니다** — 그래서 `completeness` 로 나눠 집계한다:
  `full`(모든 슬롯 구체화 — RQ2·RQ3 주 비교) / `partial`(일부 미입력 — 따로 집계, 조건부 포함 검사). **d1-c.4**: 엔진이 키 단위로 거부한 입력은
  `unfilled` 로 옮기고(사유 = 엔진 판정, `rejected_to_unfilled` 에 키 목록, 그 줄은 `state`·`params`·`externals`·`range.vars` 에서도 뺀다) 케이스는 `partial`.
  키 단위가 아닌 입력 오류가 남을 때만 케이스가 아니다(`_invalid`). 경고는 무효로 만들지 않는다.
- `baseline` — `ready` = 모든 storage 경로·storage 참조 파라미터 위치(`location_storage`)를 실제 위치로 풀었다. `false` 면 baseline 이 그 줄을
  실행 때 풀어야 한다(`storage_unresolved` 사유).
- `rule_a` — 규칙 A 인덱스 변수(진입 이름 → `direct`·`data`·`control`)와 분석이 따라가지 못한 곳(`unknown`). 생성기가 오프라인으로 계산한다
  (`EngineSession.index_vars_info()`, 비용은 생성 기록 `rule_a_ms` — 디버깅 지연이 아니다).
- `range.vars` — 범위 실험에서 폭 w 를 주는 정수 슬롯(Param·StateVar — GlobalVar·IReturn 은 고정 환경, **인덱스 변수 제외**), 각자 `center`·
  타입(`signed`·`bits`). `range.index_fixed` = 인덱스 변수라 폭 0 으로 둔 정수 슬롯. `range.excluded` 가 있으면 범위 실험 대상이 아니다.
  실제 조합 수 = Π(hiᵢ − loᵢ + 1)(타입 경계에서 잘린 구간 크기) — (w+1)^k 는 상한이다.
- `iqdebug` — IQDebug `evaluate` 입력(w = 0). 범위 입력은 생성기의 `iqdebug_values(case, w)` 가 만든다.
- `expected_termination`·정답 — 생성기가 채우지 않는다. baseline 실행이 정답 파일(`harness/truth/`)에 적는다.

## 4. 값 규칙

**값을 정하는 규칙은 코드 분석(경계값 분석)이다**(§0.2-4, 2026-11-17 확정·2026-12-01 재확인) — 조건식의 상수·비교 대상을 AST 에서 꺼내
범위가 분기 경계를 걸치게 중심을 잡고, 폭 0 에서는 `require` 를 통과하는 쪽·`if` 는 참 쪽 값을 고른다. 주소의 같음/다름은 `==` 가드에서 정한다.
아래 1·2 는 **어떤 조건식에도 나오지 않아 근거가 없는 변수에만 쓰는 대체값**이다. 경계값 분석은 생성기 d1-b 부터 구현돼 있다(`BoundaryPlan`, 엔진 `entry_conditions`).

1. **정수(대체값)** — 슬롯마다 서로 다른 작은 값 10, 20, 30, … (슬롯 도출 순서). 우연한 같은 값으로 분기가 바뀌는 것을 피하고 큰 곱셈에서도
   overflow 하지 않게. 타입 최댓값을 넘으면 `(순번 mod 최댓값) + 1`. **배열의 첫 index 로 쓰이는 정수 파라미터는 0**(길이 안에 들게).
2. **주소(대체값)** — 슬롯마다 서로 다른 별칭 `a1`, `a2`, …(hex `0x10000 + N`, id = 그 정수값 — §3 `addresses`). `msg.sender`·`tx.origin` = `sender`(id 101).
   같음 관계(가드 `require(x == msg.sender)`)는 코드 분석이 정한다.
3. **bool** = `true`. **enum** = 첫 멤버. **bytesN**(d1-c.1) = 슬롯마다 서로 다른 값 — 첫 바이트 0x11, 0x12, …, 나머지 0(`0x1100…00`, N 바이트
   전체 hex). IQDebug 입력 `{"t": "bytes", "hex": …}`(짧으면 오른쪽 0 채움 = Solidity `hex"…"`). **동적 bytes·string** = 입력 형식이 없어 `unfilled`
   (baseline 은 빈 값 — 이번 판 범위 밖).
4. **동적 배열** = 원소 3 개(길이 3 — 처음·중간·끝이 모두 있게, 2026-12-01). 원소가 정수면 원소마다 범위 변수라 조합 수 (w+1)^k 가 그만큼 는다. **정적 배열**의 변수 index 슬롯 = 원소 전부(최대 8, 넘으면 나머지 `unfilled`).
5. **mapping** — 변수 방식 슬롯(`m[x]`)은 IQDebug 에 키 그대로, baseline 경로는 index 를 진입값으로 바꾼 것.
   키 그대로 적을 수 없는 슬롯(index 가 지역변수·함수 호출)은 `unfilled`(index 가 함수 안에서 바뀌는 것은 2026-12-01 부터 괜찮다; 다음 판의 구체 키 채우기는 DECISIONS 27-18). 리터럴 index 는 그대로.
6. **storage 참조 파라미터** = 첫 후보 위치, `[]` 는 첫 힌트 이름. 힌트가 없으면 `unfilled`.
7. **블록 문맥** — `block.timestamp` 1700000000, `block.number` 18000000, `block.chainid` 1, `msg.value` 0, 그 밖의 블록 값 1.
8. **immutable** — 입력 슬롯이면 정수·주소 규칙 그대로. immutable 은 storage 가 아니라 배포 코드에 박히므로 그 `state` 줄에는 `storage` 대신
   **`immutable.code_refs`**(배포 코드 안 바이트 위치 [{start, length=32}], solc `immutableReferences`, 상속한 것 포함)를 싣는다 — baseline 은 배포 뒤
   그 위치에 32 바이트 값을 써 넣는다(`vm.etch`·`anvil_setCode`). 생성자 인자 역산은 하지 않는다(일반적으로 풀 수 없다; d1-c.3). 초기화식이 상수식인 immutable 은 상수라 슬롯이 아니다(2026-12-01).
   (d1-c.7) `immutable` 에 `name`·`declared_in`(선언한 컨트랙트)을 함께 싣는다. **대상 배포 코드에 위치가 없는 immutable** — 추상 컨트랙트(배포 코드 없음)이거나
   그 immutable 을 읽는 external 함수가 없는 컨트랙트(solc 가 박을 위치를 만들지 않음) — 은 `code_refs: null` + `code_refs_missing`(사유)이다.
   baseline 은 이 함수를 하네스로 감싸 배포하므로 위치는 **하네스 컴파일의 `immutableReferences` 에서 이름으로** 찾는다(AST 선언 id 는 컴파일마다 바뀐다).
   d1-c.6 까지는 이 줄이 "layout 에 없다" 로 `ready = false` 였다(80 줄: OZ EIP712·ERC20Permit·PullPayment, Seaport ConsiderationInternal 등). `baseline.immutable_harness` 로 센다.
9. **해석 대상 확인** — overload 해석이 `unique`·`param_types`·`arity` 가 아니면(이름만으로 고름) 케이스를 만들지 않는다(`resolve`).

## 4.1 검증 지표 (`--validate`, 생성 품질)

- `normal_exit_may_reach` / `normal_exit_unreachable` / `exit_state_missing` — 생성 입력으로 IQDebug 의 정상 출구 상태가 도달 가능한가
  (엔진 기준: 변수 하나라도 ⊥ 면 그 환경은 도달 불가). 즉시 revert 비율을 보는 생성 품질 지표이고, 실제 종료 양상은 baseline 이 기록한다.
- `input_errors` > 0 → `case_invalid`(정본에서 뺌).
- (d1-c.7) `first_failure` — `normal_exit_unreachable` 인 케이스의 첫 실패 지점(DECISIONS B-27-8): `category`(or · external_return · internal_call ·
  length · arith · resolved_violated · implicit_check · call_reverts · other · not_found), `fn`·`line`(dependency callee 면 그 파일 줄)·`node`·`cond_type`,
  `via`(callee 경로), `calls`(호출 문장에서 막혔을 때 그 호출들), `texts`(조건 원자 텍스트), `modifier`, `approx`(partial — ⊤ 칸이 있어 근사).
  `path` — 모든 케이스: `nodes`·`reached`(타깃 CFG 노드 중 상태가 ⊥ 아닌 것)·`callees_entered`·`changed_vars`(정상 출구에서 진입과 값이 다른 변수).
  생성 요약: `first_failure`(종류별 수)·`first_failure_approx`·`first_failure_in_modifier`·`path_reached_ratio_median`·`branch_revert`(B-27-7).
- (d1-c.7) `boundary.z3` — z3 계획기 결과(DECISIONS B-27-10): `status`(kept = 경계 계획 값이 이미 모든 번역 조건을 지킴 · changed · unsat = 번역한
  조건끼리 맞지 않음(값은 경계 계획 그대로) · unknown = 예산 초과), `hard`(번역한 조건 수), `untranslated`(번역 못 한 조건 텍스트), `changed`[{`slot`, `from`, `to`}].
  z3 가 바꾼 칸의 `boundary.centers[칸]` = `{"from": "z3", "kind": "z3"}`. 행: `z3`·`z3_changed`·`z3_untranslated`, 요약: `z3`(상태별 수)·`z3_version`.
  조건 트리(`entry_conditions()[*].expr`) 노드: `ref`·`lit`·`opaque`·`not`·`neg`·`cast`·`bin`, (2026-12-06, B-27-11) `guard` = 펼친 호출
  {`fn`, `conds`(callee 본문 require/assert 조건 트리 — 참이어야 revert 하지 않는다), `v`(return 식 트리)}. `untranslated` 텍스트에서는 `fn{값}` 으로 적는다.
  (2026-12-06, B-27-12) 펼친 본문 안의 상태변수 경로(callee 가 컨트랙트 함수일 때, 파라미터는 호출 쪽 라벨로 치환)와 `msg`/`block`/`tx` 전역(`this.f()`
  문맥이 아닐 때)도 `ref` 다. callee 조건에서 라벨로 옮기지 못하는 인자(호출 결과·식)에 묶인 파라미터는 호출 쪽 인자 트리로 바뀐다(callee 안에서 다시
  대입되면 그대로 opaque). 조건 원자마다 `written_before` = 그 조건보다 먼저 쓰였을 수 있는 진입 이름 뿌리(상태변수·타깃 파라미터) — 그 뿌리를
  읽는 조각은 z3 에 넣지 않고 `untranslated` 에 `written-before(뿌리): 조건` 으로 남긴다.

## 5. 다음 단계

- ~~코드 분석(다음 판)~~ — d1-b 에서 구현(§4). 해시·외부 반환·비선형 조건은 `boundary.unresolved` 로 남는다.
- **D1-c** CG3 mock 반환값(콜백 없음), 분기 전환 witness.
- baseline 세션: 이 형식에서 forge 테스트·cast 명령·Hardhat 스크립트 생성, `expected_termination` 등 정답 기록.

## 6. 특수 경우 기록 (생성기·baseline 이 따로 다뤄야 하는 경우)

새 경우를 발견하면 여기에 한 꼭지를 더한다 — 무엇인가 / 왜 생기나 / 케이스에 어떻게 나타나나 / 수(판) / 예 / 상태. 수는 d1-c.6(2026-12-04) 기준.

1. **배포 코드 위치가 없는 immutable** — 추상 컨트랙트이거나 그 immutable 을 읽는 external 함수가 없다. `immutable.code_refs = null` + `code_refs_missing`.
   80 줄. 예: OZ `EIP712._HASHED_NAME`(추상), Seaport `ConsiderationInternal._CHAIN_ID`(구체지만 external 함수 없음). d1-c.7 에서 해결(§4-8, DECISIONS B-27-5).
2. **배열 index 가 범위 변수(`reinstantiate`)** — 배열 index 는 규칙 A 대상이 아니라 폭이 남는다. `reinstantiate: true` + `array_index`.
   6 함수(15 줄). 예: `AccessControlEnumerable.getRoleMember` 의 `_roleMembers[role]._inner._values[index]`, Controller `poolApplications[p][…mapIndex].lender`. d1-c.7 에서 위치 정보 추가(§3, B-27-6).
3. **식 키(`path_expr`)** — 키가 생성기가 구체값으로 못 바꾸는 식(`m[a + 1]`). `path_expr: true`, `ready = false`. 35 줄. baseline 은 따로 센다(식 평가기 없음, B-27-3).
4. **배포 주소 키(`self`)** — `m[address(this)]` 처럼 키가 배포 주소. `storage_unresolved` = "배포 주소(`self`)가 키". 9 줄. baseline 이 배포 뒤 keccak 으로 계산.
5. **생성 입력으로 정상 종료에 닿지 못함** — 생성기의 조건 풀이(구간·관계)가 `||`, 외부 반환값이 낀 조건, 칸 사이 불변식(예: EnumerableSet
   `_indexes[v] ≤ _values.length`)을 못 맞춘다. 검증 지표 `normal_exit_unreachable`. 616 / 2,409. 예: `SafeERC20.safeApprove`
   (`require(value == 0 || allowance == 0)` 를 value 10·allowance 30 으로 어김), Aave `dropReserve`(`totalSupply() = 120 ≠ 0`).
   상태: **고칠 예정**(d1-c.7 설계 중 — 정상 종료 확인 후 다시 고르기). 처음부터 정상 종료가 불가능한 함수는 사유와 함께 따로 센다.
6. **이른 revert 에 가려진 미지원 기능** — 케이스 입력이 assembly 앞에서 revert 해 검증을 통과했지만, 넓은 입력(F0)에서는 Yul 에서 멈춘다.
   50 함수(케이스 있음 · F0 2026-12-05 evaluate 실패). 예: `SafeERC20.safeApprove` → `Address.verifyCallResult` 의 `mload`. 5 를 고치면 대부분
   케이스 단계에서 Yul 로 드러나 케이스가 빠질 것으로 본다(미확인). 쌍 비교 집합은 같은 엔진으로 만든 케이스 기준으로 잡는다.
7. **인라인 어셈블리(Yul) 함수** — IQDebug 범위 밖(DECISIONS E-14). 케이스 없음. d1-c.6 241, F0(2026-12-05) 291. baseline 은 개수만 보고.
8. **생성 중 시간 초과** — d1-c.6 3 함수(PrimitiveEngine `swap`, VariableDebtToken `initialize`·`balanceOf`). F0(2026-12-05)에서는 ok — PC 부하 원인(KNOWN_ISSUES I25-5).
9. **규칙 A 분석 불완전** — 인덱스 변수 판정이 unknown 이라 범위 실험에서 뺀다. `range.excluded = rule_a_unknown`. 26 케이스.
10. **입력 칸이 없는 칸(`unfilled`)** — 진입 시점에 정할 수 없는 칸: 지역변수 index 257, mapping 전체 270, 동적 bytes·string 210, storage 참조 파라미터 후보 없음 102 등.
    케이스는 `partial`(712). baseline 은 그 칸을 0(기본값)으로 둔다 — IQDebug 는 ⊤.
11. **압축 slot** — 한 slot 에 여러 변수(`offset` 이 다름). baseline 은 같은 slot 의 줄을 한 word 로 합쳐 쓴다(회신 §3-3). slot 접근 대조에서 다른 변수를 읽은 것으로 보일 수 있다.
12. **delegatecall 이 있는 함수** — 대상 주소의 storage 를 다른 코드가 읽는다. 47 함수. slot 접근 대조에서 따로 표시(회신 §4-3).

