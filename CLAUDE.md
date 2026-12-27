# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

프로젝트 = **IQDebug (ISSTA '27 제출용)**. 엔진·프론트는 `IntentKeeper`(학위논문 세션)에서
2026-10-26 복사해 왔고, 목표는 **interpretation-driven debugger 의 operation 의미론**을 중심으로 한 논문이다.
배경 문서는 `paper/SEMANTICS_AUDIT.md`(의미론 정식화 대상·서술↔구현 대조)와
`paper/ISSTA_PLAN.md`(기여 경계·RQ 초안·계측·데이터셋).

**이 저장소를 두 세션이 병행한다** (2026-10-26 사용자 지정).
- **논문 세션** — 조판·본문. `paper/` 만 수정한다. 지침은 `paper/CLAUDE.md` 를 먼저 읽을 것.
- **구현 세션** — 탐색 모듈 추출·계측·실험 하네스·데이터셋. 엔진·프론트·`evaluation/` 을 수정한다.

`paper/` 의 두 배경 문서(`SEMANTICS_AUDIT.md`·`ISSTA_PLAN.md`)는 양쪽이 공유하는 계약이다.
`paper/` 는 전체가 `.gitignore` 되어 있다(`paper/.gitignore`).

⚠ **`C:\Users\isjeon\PycharmProjects\pythonProject\IntentKeeper` 는 읽기 전용이다.** 학위논문 세션이
계속 사용 중이므로 그 경로의 파일을 수정·생성·삭제하지 않는다(참고용으로만 읽는다).
`...\pythonProject\SolidityGuardian`(IntentChecker 투고본) 역시 **어떤 경우에도 수정 금지**.

## 작업 원칙 (사용자가 명시한 규칙)

1. **항상 객관적이고 비판적으로 검토한다.** 사용자의 의견·아이디어에 무비판적으로 동조하지 않는다.
   약하거나 문제가 있는 부분은 분명히 지적하고 더 나은 대안을 제시한다.
2. **제안 도구이며 최종 판단은 사용자가 한다.** 코드를 임의로 수정하지 않는다 — 수정·생성·삭제는
   실행 전에 먼저 묻고 승인을 받는다. (논문 작업 문서 작성은 예외로 취급해 왔다.)
3. **모호하면 먼저 묻는다.**
4. **코어 수정은 승인 후에만.** 코어 = `Interpreter/`(Engine + Semantics), `Domain/`, `Utils/CFG.py`,
   `Analyzer/GuardianVerificationEngine.py`, 파서·visitor. 회귀 가드가 약하다(아래 테스트).

## 실행 (Windows / PowerShell)

**반드시 `.venv\Scripts\python.exe` 로 실행한다** (Python 3.10.11, networkx ≥3.4 — 글로벌 Python310 은
networkx 2.5.1 이라 CFG 백엔드가 깨진다). 의존성은 2026-10-26 `requirements.txt` 로 설치 완료.

```powershell
.venv\Scripts\python.exe engine_server.py          # 엔진 HTTP 서버 (uvicorn 127.0.0.1:8000)
.venv\Scripts\python.exe temp\smoke_engine_api.py  # 스모크 (analyze→evaluate→verify)
antlr4 -v 4.13.2 -Dlanguage=Python3 -visitor Solidity.g4   # Parser/ 에서 재생성. -v 를 빼면 네트워크가 안 될 때
                                                          # 4.12.0 으로 내려가 runtime(4.13.2)과 어긋난다
```

프론트엔드 (`npm install` 완료, `npx tsc --noEmit` 통과 확인):

```powershell
cd frontend; npm run dev     # Vite 5173
npx tsc --noEmit             # 타입체크
```

레거시 CLI(`main.py`, `run_case.py`)는 **주석 기반** 경로(SolQDebug/IntentChecker 방식)로, 비교·회귀용으로만
남겨 두었다. 옛 데이터셋(`evaluation/Dataset/deps`, `cases_rebuilt` 등)은 가져오지 않았으므로 케이스 실행
스크립트는 그대로 돌지 않는다.

## 테스트

정식 프레임워크 없음. `temp/` 의 단독 실행 스크립트가 회귀 가드다 (각자 `sys.path` 조정 + 자체 `check()`).
2026-10-26 새 프로젝트에서 확인한 상태(적힌 시간은 2026-12-27 본 폴더 회귀 — 지문 9ba6f6bb117c, LOG_impl I-2026-12-24-218 이어서 208 — 의 값):

- 통과: `test_session_flow`, `test_update`, `test_delete_cfg`, `test_try_catch`, `test_sparse_array`,
  `test_set_intents`, `test_ireturn_cast`, `test_blank_during`, `smoke_engine_api`(의존성 로드 단계 제외),
  `test_overload_target`(2026-10-28 추가 — overload 타깃 지정), `test_try_catch`, `test_nav_symmetry`, `test_registry`, `test_normalize_source`·`test_multiline`(2026-11-06 추가), `test_intent_keywords`(2026-11-13 추가), `test_delete_fallthrough`(2026-11-16 추가 — 증분 update ≡ 새 analyze 차분 · 종료문 뒤의 죽은 문장과 그 편집, 2026-12-17 I71), `test_this_context`(2026-11-16 추가 — `this.f()` 의 msg.sender/msg.value), `test_input_model`(2026-12-01 추가 — 규칙 B·키 단위 거부·미설정 배열, `evaluation/INPUT_KEY_MODEL_DESIGN.md`), `test_index_deps`(2026-12-02 추가 — 규칙 A 인덱스 변수 분석 `Analyzer/IndexDeps.py`), `test_storage_paths`(2026-12-02 추가 — 케이스 storage 경로 → 실제 slot, `evaluation/Dataset/storage_paths.py`, Foundry `cast` 대조), `test_entry_equiv`(2026-12-02 추가 — 키 안 내부 호출의 진입 시점 동등 키 `entryKey`, `Analyzer/EntryEquiv.py`), `test_memory_model`(2026-12-03 추가 — memory 객체 모델 34 경우, forge 실측값 포함 검사, `temp/memory_model/MemCases.sol`), `test_state_root`(2026-12-03 추가 — storage 참조 뿌리 = 상태변수, 이름 가로채기), `test_bottom_strict`(2026-12-03 추가 — ⊥ 환경 strictness: refine·분기 판정·문장 실행), `test_block_scope_join`·`test_library_overload`·`test_literal_overload`·`test_local_defaults`(2026-12-04 추가 — 블록 닫기는 합류 전·라이브러리 오버로드·리터럴 오버로드·지역변수 0 기본값, DECISIONS D2-24–27), `test_do_while`(2026-12-04 추가 — do-while = 본문 한 번 + while, forge 실측·S1–S4, D2-28), `test_grammar_gap`(2026-12-04 추가 — 코드 줄 구문 오류 = GrammarGapError, 단독 블록, 키워드 단어 경계, D2-29), `test_slot_containers`(2026-12-04 추가 — 입력 칸 = 실제로 읽는 칸: 위치 전용 식·지역 포인터 번역·경로 배열 원소, D2-30), `test_do_while_incremental`(2026-12-04 추가 — do-while 본문 증분 편집 ≡ 새 분석, B′ 떼기·다시 만들기, D2-34), `test_assoc`(2026-12-04 추가 — `**`·삼항·대입 오른쪽 결합, forge 실측값, D2-35), `test_expr_fixes`(2026-12-04 추가 — 의존성 빌드 엔진 지문·`this.f()` 미구현 요약·40 자리 hex = address·문장 반환값 = 노드 OUT·대입 오른쪽 읽기 순서, D2-36–40), `test_determinism`(2026-12-05 추가 — 같은 입력이면 프로세스·해시 시드가 달라도 작업량·상태 동일, 숨은 index 변수가 반복으로 늘지 않음, D2-42 — 별도 프로세스 24 회라 약 34 s), `test_ref_semantics`(2026-12-05 추가 — memory 참조 재바인딩·복사·약한 쓰기 건전성, forge 실측 6 경우, `temp/ref_semantics/RefSem.sol`), `test_dataset_regressions`(2026-12-05 추가 — 고친 데이터셋 함수 8 개를 F0 워커로 다시: 의존성 빌드 필요, 약 24 s), `test_base_name_call`(2026-12-07 추가 — 기반 이름 호출 `B.f()`, D2-43), `test_gen_cases`(2026-12-07 추가 — 입력 생성기 2 판 C0·C2·C3·CR, `evaluation/Dataset/gen_cases.py` · 케이스 키에 반복 자리표시자가 남지 않고 엔진이 입력을 받는다는 검출 단언, I-35 · 같은 칸 겹침 원인 — 구체 키마다 다른 주소·이미 채운 구체 키 경로 수용·외부 반환 수신자·같은 키 값 하나, I-39, DECISIONS 27-30 · 외부 반환값: 인자가 달라지는 IReturn 칸 비우기(반복·두 인자·칸 묶음 사이)·컨트랙트 타입 수신자 빈칸 행·public getter, I-48·I-51, DECISIONS 27-34·27-35 · 반복마다 바뀌는 수신자 비우기·수신자 주소 풀기(memory struct 필드 복사·지역 storage 포인터·상수 주소), I-52, DECISIONS 27-37 · 경계 중심 기준점 B0(`base_point.py`): 검사 통과 쪽·조기 return 회피·guard_equal·bool·payable msg.value·폭 [v−w, v+w] 밀기·폭 0 고정(반복 상한·배열 index·정수 mapping 키, 별칭·callee 반환·struct 생성식 따라감)·판단 기준 B·조건 앞 쓰기·기준점 겹침 옮기기·reinstantiate 재계산, I-54·I-56, DECISIONS 27-31–27-39 · 진단 slot_check 은 constant·상수식 immutable 을 빼고 센다, d2-b.20, LOG_impl I-164 · 2026-12-27 v24 생성기 판(gen24), 약 10 분), `test_ast_constants`(2026-12-10 추가 — constant 값 = solc AST 초기식·string 키 slot, DECISIONS 27-16, `IQDEBUG_SOLC_DIR=evaluation/solc` 필요), `test_i33_dynamic_key`(2026-12-10 추가 — 옮길 수 없는 키에 구체 키 칸을 더하면 실행이 그 값을 쓴다), `test_bytes_keys`(2026-12-10 추가 — bytesN 키 정규형, KNOWN_ISSUES I34), `test_key_rewrite`(2026-12-10 추가 — 키 식 바꿔 쓰기·반복 index loopIndex·먼저 쓰임 판정·I33 전체 칸·I35 괄호 접근, DECISIONS 27-18 · struct 멤버 칸이 loopIndex 를 물려받음 poolCfg, 27-29), `test_yul_unsupported`(2026-12-11 추가 — Yul 미지원 = `YulUnsupported(kind)`, DECISIONS 27-21), `test_entry_cell`(2026-12-11 추가 — 진입 칸 키의 index 가 접근 전에 쓰이면 전체 칸을 남긴다, DECISIONS 27-22), `test_dyn_array_slot`(2026-12-11 추가 — 동적 배열 = 배열 칸 하나·원소 안 배열도 원소 목록·파라미터 배열·리터럴 index minLength·동적 배열을 지나는 옮길 수 없는 쓰기 = 전체 칸·원소 안 mapping·정적 배열은 그대로, 생성기 길이 행까지, DECISIONS 27-23·27-25), `test_slot_audit`(2026-12-11 추가 — 칸 덮기 감사 `EngineSession.slot_audit`: 덮이는 접근은 dropped 없음·이름 있는 storage 반환 = 지역 포인터(G1)·옮길 수 없는 초기화식의 지역 포인터 = 뿌리 전체 칸(G2)·Yul `.slot` 유래 = covered_by_runtime_unsupported(G3)·포인터를 포인터로 묶음은 전이적으로 옮김(I39 해결, 순환만 감사가 잡음, DECISIONS 27-64)·callee 안 getter 사각(I40) 고정·잘못 고른 호출 문맥은 spurious_binding, `evaluation/SLOT_COVERAGE_DEFINITION.md`, 2026-12-12 갱신 I-35 · 감사 v4: 감싼 Yul 함수 호출 뒤 직접 접근 ys3·이름 있는 storage 반환으로만 감싼 꼴 ys4 = covered_by_runtime_unsupported, I-39 · 감사 v5: 이름 있는 storage 반환 직접 꼴 ys5(OZ StorageSlot)·nr2, 그 호출을 넘긴 파라미터 sp 는 spurious 아님, I-42 · 감사 v6: sp 의 p.b = dropped_but_covered(파라미터도 via_call_ok), I-45). `test_loop_return`(2026-12-15 추가 — callee 반환값 = 실행된 모든 return 의 join: 루프 본문 안 return·본문 끝 도달(이름 있는 반환 변수·0 값)·modifier 가 `_` 를 건너뛴 경로의 0 값, 같은 callee 두 번 호출 사이 누수 없음, DECISIONS D2-46), `test_address_input`(2026-12-15 추가 — 화면 주소 칸: 글 id(`0xA1`·십진·20 바이트 체크섬 주소)·빈칸·지운 칸 = 미입력(⊤)·잘못된 값 = Diagnostic 오류(0 으로 바꾸지 않음)·정수 id 입력 글 불변·HTTP 경로, msg.sender·tx.origin 빈칸 = 모름(⊤), 미리 채운 101·100 을 넣으면 예전 빈칸과 같음(DECISIONS 26-3), `evaluation/ADDRESS_INPUT_DESIGN.md` §7, LOG_impl I-147·I-149·I-155), `test_self_cast_call`(2026-12-16 추가 — 자기 캐스트 호출 `I(address(this)).f()` = this.f(): revert·상태 변화·this 프레임·view 꼴 IReturn 칸 없음, `I(self)` 변수는 외부 호출 그대로, DECISIONS D2-47, `evaluation/SELF_CAST_CALL_DESIGN.md`, LOG_impl I-157), `test_dispatch_slots`(2026-12-16 추가 — 칸 도출·규칙 A 의 callee 후보 = 해석기 디스패치: 첫 부모 쪽 interface 선언이 있어도 C3 선형화의 본문 있는 첫 함수, `super.f()` 는 호출이 든 함수의 소유 컨트랙트 다음부터, 상태변수 글자 참조에서 문자열 리터럴 제외 — tv9 Asset.markAsRedeemed, LOG_impl I-163·I-164), `test_callee_paths`(2026-12-17 추가 — callee 기록은 호출 경로마다 하나·조건식 안 호출·오버로드·modifier 구조·호출 목록의 순서와 이유, I49–I52), `test_cond_calls`(2026-12-17 추가 — 조건식 안에서 상태를 바꾸는 호출은 한 번·단락 지킴, I51, forge 실측은 `--evm`), `test_call_once`(2026-12-17 추가 — 한 문장 안의 호출은 정해진 순서로 한 번, 198 꼴, I53–I58, forge 실측은 `--evm`, 약 2 분), `test_call_order_random`(2026-12-17 추가 — 무작위로 겹친 식의 호출 순서와 값, forge 실측 `temp/call_order/random_evm.json`), `test_memory_elements`(2026-12-17 추가 — memory 객체 안의 struct·배열 칸: 없는 원소·통째로 넣기·delete, I59·I61), `test_summary_args`(2026-12-17 추가 — 본문을 펼치지 않는 호출의 memory 인자, I60), `test_modifier_exits`(2026-12-17 추가 — modifier `_` 뒤의 합류·글 값의 합치기, I62·I63), `test_language_gaps`(2026-12-17 추가 — 배열 리터럴·슬라이스·이름 없는 파라미터·호출 결과에 쓰기·자기 호출의 칸·struct 멤버에 통째로 대입·돌려준 storage 참조·죽은 문장, I64–I67·I69–I71, 기대값 forge), `test_builtins`(2026-12-17 추가 — Solidity 0.8 내장 목록 전부와 잔고·selfdestruct, I68), `test_output_text`(2026-12-17 추가 — 되돌림 자리의 순서·칸 이름에 내부 이름과 None 이 없음, I70·I74), `test_message_calls`(2026-12-17 추가 — 오류 문구를 만드는 함수는 실행하지 않는다, DECISIONS C-45 의 예외; 문구 함수가 스스로 되돌리는 꼴은 실제와 다르다는 것을 기대값으로 둔다), `test_self_address`(2026-12-17 추가 — address(this) 의 상수 THIS_ADDRESS·입력 `this`·케이스의 번호 1 옮기기, I46), `test_callee_view`(2026-12-17 추가 — 들어간 함수의 화면 이름, 기록은 그대로, I72), `test_label_names`(2026-12-17 추가 — 칸 도출이 파라미터 이름에 기대지 않음, I73), `test_try_self`(2026-12-18 추가 — 본문을 실행하는 `try this.f()` 의 실패 쪽은 부르기 전 상태, I76, 기대값 forge)·`test_skipped_calls`(들어가지 않는 호출의 까닭: 재귀·본문 없음·함수 변수, C-45)·`test_shadow_calls`(상태변수를 가린 지역변수와 내부 호출, I78)·`test_dead_values`(변수에 담기지 않는 값이 ⊥ 이면 되돌림, I79·I84)·`test_signed_arith`(2026-12-19 — 부호 있는 나눗셈·단항 -·거듭제곱, I89)·`test_zero_init`(이름 있는 반환의 0·인자 없는 push·push/pop 의 별칭·배열에서 빠진 칸, I86·I88·I90·I91, 기대값 forge), `test_bound_refs`(2026-12-19 추가 — 배열의 칸을 잡은 참조: 칸을 잡음 × 줄임 × 늘림 × 쓰는 때 × 읽는 자리 1,044 조합, 모르는 코드를 지난 뒤의 정밀도, 쓴 칸 뒤의 push, 조건으로 좁히기, I101–I103, 기대값 forge `temp/bound_refs_evm.json`, 약 2.4 분, `part K N` 으로 나눔)·`temp/random_cmp/compare.py`(2026-12-19 추가 — 저장된 무작위·조합 5,553 함수로 앞 판과 새 판을 견주는 도구. 놓친 값과 **앞 판보다 넓어진 값**을 함께 센다, 기대값 forge. 엔진을 고치면 `run <엔진 폴더>` 뒤 `cmp <앞 이름> <새 이름>` — 답 이름 = 엔진 지문 앞 12 자 + `_` + 그 엔진 폴더 `engine_api.py`(CRLF 를 LF 로 바꾼 뒤) sha256 앞 12 자(2026-12-27 — 엔진 지문에는 engine_api 가 없어 engine_api 만 다른 두 판의 답이 같은 이름으로 덮였다, LOG_impl 이어서 198). 그 전 답은 지문 12 자 이름이고 `compare.py list` 로 본다), `test_ref_choice`(2026-12-19 추가 — 후보가 여럿인 참조 가운데 일부만 길이 밖이면 그 후보를 고른 실행만 되돌린다, 430 꼴, 기대값 forge, 약 4 분, I107)·`test_out_of_range`(길이 밖 index 는 어디에 쓰든 되돌린다 — 자리 × index 의 꼴, 정상인 짝을 더 많이, 860 꼴, 약 5 분, 닿지 않는 배열의 글과 측정의 ⊤ 표시까지, I107)·`test_merge_refs`(칸을 잡고 한쪽에서만 줄이거나 늘린 뒤 합치기, 3,780 꼴, 약 13 분, `K N` 으로 나눔)·`test_loop_exits`(modifier 가 붙어도 반복문이 끝나는 길이 같다, I104)·`test_rest_hit`(기록의 "건드리지 않음" 은 정말 건드리지 않았을 때만, I105)·`test_loop_cond_calls`(반복문 조건의 호출은 늘 호출 목록에 있다, I97)·`test_slot_walk`·`test_slot_keys`(입력 칸은 해석이 읽는 것을 빠짐없이 덮고, 칸의 이름이 읽는 칸을 가리킨다 — 문법 파일에서 갈래를 읽는다, I92–I94·I98), `test_short_circuit`(2026-12-20 추가 — `&&`·`||` 는 왼쪽에서 멈추는 실행과 오른쪽까지 가는 실행을 나눠 합친다, 3,876 꼴, 기대값 forge, 약 15 분, `K N` 으로 나눔, I114)·`test_comments`(주석이 든 소스는 주석을 뺀 소스와 똑같이 해석된다 — 새 분석과 편집, I6)·`test_modifier_loop`(`_` 가 modifier 의 반복문 안이면 본문과 `_` 뒤의 문장에 서지 않는다, I108), `test_return_reset`(2026-12-21 추가 — 이름 있는 반환 변수는 부를 때마다 0 에서 시작한다, 3,118 꼴과 대상 자신의 반환 66 가지, 기대값 forge `temp/return_reset_evm.json`, 약 18 분, `K N` 으로 나눔, I120)·`test_cfg_shared`(모든 호출이 같이 쓰는 FunctionCFG 의 선언에 해석의 결과를 적지 않는다 — 노드의 결과 칸을 뺀 모든 필드가 해석 앞뒤로 같고 함수를 묻는 차례와 무관하다, I120), `test_observe_after`(2026-12-21 추가 — 시간 측정이 읽는 문장의 직전·직후 값과 한 문장 = 지점 하나, `evaluation/measure/common.py`, 몇 초, LOG_impl I-2026-12-21-216), `test_measure_tap`(2026-12-19 추가 — 측정 장치 `HeldTap` 이 이 엔진에서 도는가: 감싸도 결과가 같고, 갈래마다 실제로 들여다보고, 일부러 잃게 하면 잡는다, LOG_impl I-193). v23 칸 도출(2026-12-22–24 사본 `IQDebug_w23` 에서 추가, 2026-12-25 ⑥ 합치기로 옮김, 엔진 지문 fdc259f8892b, `evaluation/SLOT_START_NAME_DESIGN.md`): `test_start_names_domain`(Γ 값 영역과 고정점, 엔진 없음)·`test_start_flow`(StartFlow — 읽는 자리마다 이름 = 시작할 때의 식)·`test_v23_slots`(블록 범위의 가림·증분 update 뒤 칸 표·같은 modifier 두 자리)·`test_startflow_determinism`(칸 도출이 해시 시드와 무관, D2-42, 약 2.1 분)·`test_startflow_p2`(memo 열쇠를 callee 상태 발자국으로 좁힘)·`test_gamma_index`(Γ 뿌리별 색인·멱등 건너뛰기)·`test_unfollowed_args`(들어가지 않는 호출의 값 타입 인자에는 ★ 를 더하지 않음)·`test_design_gaps`(설계와 어긋났던 칸 규칙 A 묶음)·`test_debug_key_words`(디버그 값 줄의 칸 이름 구간에서 intent 전용 단어는 이름, I124)·`test_key_text`(잘못된 입력 열쇠 글 = 진단)·`test_ireturn_sites`(외부 호출 지점 꼴 행렬 — 칸 도출과 해석기의 IReturn 판정이 같다, 약 25 분)·`test_ireturn_site_sig`(엔진 IReturn 자리 ↔ 생성기 AST 호출 자리 서명 · 2026-12-27 v24 판, 약 3 초)·`test_ireturn_array_input`(IReturn 배열 칸 = 원소 목록, 27-23)·`test_gen_ireturn`(생성기의 외부 반환 행, 설계 3-6 · 외부 조회 이름을 엔진 자리 표에서 받아 기준점이 조건 안 조회를 조종함(B-509), 약 5 초(2026-12-27 v24 판))·`test_unnamed_expand`(이름 없는 외부 반환 지점의 펼친 칸도 이름 없음)·`test_literal_keys`(문자열 리터럴 열쇠 정규형·들어가지 않는 호출이 돌려준 storage 참조, DECISIONS 57·58, 기대값 forge)·`test_ra_widen`(내부 함수가 돌려준 memory 를 칸 도출이 따라감, 기대값 forge, `temp/ra_widen/RA.sol`)·`test_file_level`(UDVT wrap·unwrap 칸 이름·파일 수준 constant·자유 함수와 `using … global` 은 명시적 멈춤, 기대값 forge, `temp/file_level/FL.sol`)·`test_zero_mem`(초기화식 없는 memory 참조 = 0 값 새 객체, 기대값 forge, `temp/zero_mem/ZM.sol`)·`test_const_fold`(칸 이름 안의 상수식 접기 — 칸 도출과 생성기가 `Utils/ConstFold` 를 같이 씀, 기대값 forge, `temp/const_fold/CF.sol`)·`test_a4a`·`test_abi_types`·`test_shift_bounds`(2026-12-25 추가 — 생성기 외부 반환 인자 식 `ext_expr`: 삼항·단항 `~`·비트 연산·enum 형변환을 식으로 적고 값이 하네스 `case_v2.expr_eval`(Solidity 0.8 규칙)과 같음, 기준점 z3 단계(typed=False)는 삼항·enum 형변환을 옮기고 `~`·비트만 opaque(test_a4a, B-2026-12-15-532), 인자 타입의 ABI 글 = solc selector(AST 파일 `temp/abi_types/AbiTypes.ast.txt`), 시프트 수·지수 경계가 큰 정수를 만들지 않음, 순수 python 몇 초, LOG_baseline B-2026-12-15-361·363·364·400)·`test_rmw_slots`(2026-12-26 MERGE_LIST_8 로 옮김, 엔진 지문 6c6fa0ab9902 — 식 안의 쓰기·상태를 바꾸는 호출 × 읽는 자리 126 꼴, 이름 있는 반환·삼항 바탕, 기대값 forge `temp/rmw/rmw_evm.json`(`temp/rmw/gen_rmw.py`·`RMW.sol`), C1 = KNOWN_ISSUES I129 는 알려진 한계를 기대값으로 둔다, 약 8 분)·`test_havoc_fresh`(2026-12-25 추가 — Γ 의 깃발(havoc_all_state) 뒤 강한 쓰기: 깃발 뒤 강하게 쓴 자리는 읽을 때 ★ 를 받지 않고, 합치기는 둘 다 깃발이면 교집합·한쪽만이면 그쪽 모음, 엔진 없음(StartNames 값 영역만), LOG_impl I-218 이어서 156·VERIFY_I §114, 1 초 안)·`test_member_key_names`(2026-12-25 추가 — 입력 열쇠의 이름 뽑기: `.` 뒤 멤버 이름과 문자열 리터럴 안의 글은 이름이 아니다(지역 `offerer` 가 있어도 `_nonces[orders[0].parameters.offerer]` 를 받음), 진짜 지역이 든 열쇠는 거부, 원소 키·intent 진입 값·`_rename_all` 도, 실행값 없음, LOG_impl I-218 이어서 149·VERIFY_B §27(c16 Consideration.validate), 몇 초)·`test_shadow_init`(2026-12-25 추가 — 가리는 선언의 초기화식은 바깥 이름을 읽는다: 그 이름의 칸이 생기고 출구 값이 forge 값을 담는다, 아홉 꼴 `temp/shadow_init/SH.sol`, 기대값 forge, KNOWN_ISSUES I134, LOG_impl I-218 이어서 159, 몇 초)·`test_unfilled_codes`(2026-12-25 추가 — 생성기의 빈칸 사유 표 `make_cases.UNFILLED_CODES` 가 엔진이 내는 `varModeReason` 글과 생성기가 직접 쓰는 사유를 모두 덮는가(unknown 0)·code 겹침 없음, 엔진을 실행하지 않는 정적 시험(AST), LOG_impl I-218 이어서 150·VERIFY_B §30, 1 초 안)·`test_yul_cast`(2026-12-25 추가 — 칸 도출의 값 자리 형변환·단항·Yul 대입·let·깃발 뒤 쓰기: `IACL(p.getACL())` 받는 쪽 이름, modifier 안 Yul 대입 뒤 `provider.getPool()`, Yul 뒤 `m[s]` 는 경로 칸, 다루지 않는 Yul·sstore 뒤는 전체 칸, 기대 칸은 SLOT_RULES 규칙 값·실행 기대값 forge(`IQDebug_w23_aux/pending/ireturn_recv/forge_pc`), LOG_impl I-218 이어서 156·VERIFY_I §114(B-387 PoolConfigurator) · 2026-12-27 깃발(sstore) 뒤 강한 쓰기 엔진 수준 단언 여덟·함수 일곱(쓴 값·깃발이 다시 서면 ★·둘 다 깃발 합치기의 교집합·한쪽 깃발·callee 안·memo 를 다시 쓸 때 callee 의 깃발, DECISIONS D2 절 68, LOG_impl 이어서 204), 몇 초)·`test_ireturn_whole`(2026-12-26 추가 — interface 조회 = 통짜 칸 하나: 받는 쪽·인자는 조회에만 쓰이면 칸이 아님(S1 (가) 포함), 조회 밖 읽기·쓰기 아래 읽기는 남음, 안쪽 조회는 칸 없음(arg_only), 자리 번호 이름 `글#k` 가 값·범위를 받음, 형변환을 지운 받는 쪽 이름과 서명 σ·반환 모양 ρ 로 가름, siteLines {contract, fn, line}(의존성 파일 modifier 자리 = 부모 이름), 자리 표 행 = 칸 키, 사용자 결정 VERIFY_I §162, `IQDebug_w23_aux/IRETURN_WHOLE_DESIGN.md`, LOG_impl I-218 이어서 181·184, 몇 초)·`test_param_dyn_array`(2026-12-26 추가 — storage 파라미터의 동적 배열 멤버 = 배열 칸 하나(원소 목록), 파라미터 자체가 동적 배열이어도 배열 칸 하나, 정적 배열 멤버는 원소 칸 그대로, 대상 함수 자신의 storage 참조 파라미터를 쓰면 위치 입력이 있어도 StorageParamUnbound(미지원), MinHeap 칸 모양(`temp/param_dyn_array/MinHeapCopy.sol`, forge 값은 기록), DECISIONS 27-23·27-20, LOG_impl I-218 이어서 181·190, 몇 초)·`test_storage_param_unbound`(2026-12-26 추가 — 대상 함수 자신의 storage 참조 파라미터는 미지원: 읽기·쓰기·넘기기가 있으면 입력과 상관없이 해석 전 `StorageParamUnbound`, 가리킬 곳 칸 없음, 쓰지 않는 파라미터·대상이 부른 함수의 storage 파라미터는 멈추지 않음, 이름 글자가 아니라 식별자 마디만 셈, 라이브러리 대상도 멈춤, 사용자 결정 "응 그렇게 미지원으로 하고 회귀에 같이 넣자", LOG_impl I-218 이어서 187·190, 몇 초)·`test_site_tok_loop`(2026-12-26 추가 — 반복문 안에서 다시 걷는 callee 의 view 조회 결과가 mapping 열쇠로 쓰여도 칸 도출이 고정점에 선다: 자리표시 정체 = 칸 표 기록 (사슬, 노드, 식), 조회 칸은 소스 자리 하나·열쇠 칸은 조회 칸마다 하나·내부 표시 없음, 앞 바퀴 인자 글이 바뀌는 꼴과 두 사슬(이름 있음·자리 번호)이 섞인 꼴, 설계 `IQDebug_w23_aux/IRETURN_WHOLE_DESIGN.md` 2.3-1·2.3-3, LOG_impl I-218 이어서 189, 몇 초)·`test_cond_site_keys`(2026-12-26 추가 — 조건 모으기(entry_conditions)가 외부 조회 결과를 칸 키로 옮긴다: 조회 자리표시(이름 있는 자리·없는 자리 모두)를 칸 키 글로 다시 읽지 않고 식 잎으로 옮겨, 같은 글 두 자리 `t.v(a)#1`·`#2`, 이름 있음+없음, 선택자 칸 `mp[t.v(a)#1]`, 펼친 칸 `t.info(a)#1.a`, 받는 쪽 형변환 `und.v(x)` 의 라벨·gamma·text 가 칸 키와 글자까지 같다. 잎 앞 글은 불러온 소스 전체에 없는 글로 정해 소스에 `__iq_site_0` 이 있어도 조건이 모아지고, 앞 글 규칙을 일부러 고정하면 CondSiteError 를 `entry_condition_errors()` 에 남기며, 되돌리기를 끄면 출구 불변식이 InternalMarkerLeak 로 멈춘다 (예전엔 부르는 자리가 구문 오류를 삼켜 조건이 빠짐 — w24 sweep 40 함수 44 원자), 기대값 IRETURN_WHOLE_DESIGN 2.3·2.4·DECISIONS 55, LOG_impl I-218 이어서 196·197, 몇 초)·`test_gen_v24`(2026-12-27 추가 — v24 생성기: 외부 조회 칸·행의 꼴(통째 조회·자리 번호 이름·실행 환경 행·storage 참조 파라미터 멈춤 27-73), 약 5 초)·`test_key_compare`(2026-12-27 추가 — 엔진 칸 키와 생성기 AST 글의 정규형 대조 `evaluation/Dataset/key_compare.py`, 약 8 초)·`test_z3_consts`(2026-12-27 추가 — 기준점 z3 의 상수 잎: constant·숫자·selector 는 27-16 계산기 값, 문맥값 형변환·struct 필드·직선 callee 는 구조대로, 실행 환경·동적 길이·z3 가 다루지 않는 칸 종류·필드 자기 재대입은 사유 이름, 번역 깊이 48(겹겹 호출 깊이 30), 엔진 상수 값 = 생성기 값 · (B-2026-12-15-532) enum·bytesN·대상 잔고 칸, 삼항·식 안 대입·`++`/`--`·형변환·튜플 분해를 z3 항으로 옮김, 기대값 forge 실측, 약 10 초)·`test_range_keys`(2026-12-27 추가 — 생성기 범위 칸·폭 0 칸·state 행 slot 이 iqdebug 열쇠와 같음, 값 방식 열쇠 겹침은 같은 값이면 same_cell 로 합치고 다른 값이면 멈춤, 튜플 대입의 옛 별칭, iqdebug_values 가 없는 칸을 말없이 건너뛰지 않고 KeyError, LOG_baseline B-2026-12-15-532, 1 초 안). 같은 때 기존 시험 37 개를 v23 에 맞춰 고쳤다(칸이 아니게 된 입력을 빼는 `_v23_drop` 등, 2026-12-23 검증 승인 V23F_CLASSIFY). 프론트 `npm run test:nav` 에 `test/slotTemplate.test.ts`((+) 칸 키 후보)·`test/address.test.ts`(2026-12-15 — 주소 칸 읽기 규칙·엔진에 보내는 글·변수 창 16진수 표기, 2026-12-16 — 호출자 칸 미리 채우기·경고 범위) 추가. `test_nav_symmetry` 에 중첩 루프 착지(D2-32)·한 줄 빈 블록(D2-33) 사례 추가
- ⚠ 여러 스크립트가 `⊤`·`—` 를 출력해 **cp949 콘솔에서 UnicodeEncodeError 로 죽는다**(단언 자체는 통과).
  `PYTHONIOENCODING=utf-8` 로 실행할 것.
- 부분 실패(데이터셋 의존): `test_transaction` T8 — 옛 데이터셋 파일(`evaluation/Dataset/target_contraction_auto/*.sol`)이
  없어서 2026-12-11 부터 SKIP 으로 건너뛴다(예전엔 FileNotFoundError 로 스크립트가 멈춰 T9·T10 이 실행되지 않았다). 나머지 T1–T7·T9·T10 통과
  (2026-12-11 기대값 갱신: 2026-11-24 solc 게이트 이후 컴파일 안 되는 소스는 `category="compile"` 로 먼저 거부되므로 T1·T9 는 compile 진단을
  기대하고, T5 는 컴파일되는 삭제 편집으로 `_apply_delete` 를 탄다 — 그 전까지 T1·T5 는 실패하고 있었다, LOG_impl I-10·I-13).
- `test_slot_roundtrip.py` 는 옛 48 케이스에 묶여 있어 새 데이터셋 기준으로 다시 써야 한다.
  `test_http`/`test_vault` 는 서버 실행이 필요하다.

## 아키텍처

### 분석 파이프라인 (한 줄씩 증분 소비)

`.sol` → `Dependencies.main.slice_solidity()` 가 **record**(`{code, startLine, endLine, event, closeBefore?}`)
로 슬라이스 → `SolidityAnalyzer.update_code()` (라인 저장소·시프트) → 라인마다 현재 컨텍스트에 맞춰 ANTLR
부분 파싱(`Utils/Helper.ParserHelpers`; assembly 는 `Utils/YulHelper`) → `EnhancedSolidityVisitor`
(Yul 은 `EnhancedYulVisitor`) → `ContractAnalyzer` → `DynamicCFGBuilder` 가 `Utils/CFG.FunctionCFG` 를
**점진적으로** 구성 → `Interpreter/Engine.py` 가 CFG 위에서 abstract interpretation(worklist fixpoint) →
(선택) `Analyzer/GuardianVerificationEngine.py` 가 @During/@Post intent 검증 → 결과는
`RecordManager.ledger` + `ContractAnalyzer.analysis_per_line`.

핵심은 파일 단위 컴파일이 아니라 **에디터 이벤트(add/modify/delete) 단위 증분 분석**이라는 점이다.

### 트리거 분리 (ISSTA 논문의 구조적 전제)

| 호출 | 트리거 | 결과 |
|---|---|---|
| `analyze` / `analyze_source` | 코드 (최초) | `Structure` = CFG 구조 + 빈 debug 슬롯 + diagnostics |
| `update(new_source)` | 코드 편집 | SyntaxValid 게이트 → record diff(`incremental.py`, 순수 함수) → CFG 수술. 미지원 = `IncrementalSurgeryError`(폴백 없음) |
| `set_intents` | intent 변경 | CFG 유지, 슬롯만 재도출 |
| `evaluate(debug_values)` | 디버깅 입력 | fixpoint 후 states 채워진 CFG(frozen) + callee CFG + ⊤ 변수 |
| `verify(intents)` | intent | 보존된 states 위 standalone 검증 |
| navigation (프론트) | 사용자 operation | **엔진 호출 0** — 받은 CFG-with-states 위 커서 이동 |

dataclass 들은 `frontend/src/types/result.ts` 와 1:1 계약이므로 한쪽만 바꾸면 조용히 깨진다.

### 탐색 (논문의 주 대상)

`frontend/src/debug/navGraph.ts`(순수 그래프 규칙: 착지 노드·feasibility·land closure·NG 간선) +
`navCore.ts`(탐색 연산의 의미론: 설정 C 에서 C' 로 가는 순수 함수 — `Config`·`Frame`, step·select·Into/Out·Continue·breakpoint,
React 와 무관해 `frontend/test/` 에서 Node 로 단독 시험, 2026-11-30) + `useNavigation.ts`(React 훅: 설정 하나를 상태로 들고
navCore 연산을 적용할 뿐 — 규칙을 바꿀 때는 navCore·navGraph 를 고친다). 규칙 요약은 `useNavigation.ts` 머리말,
정식화 대상과 서술↔구현 차이는 `paper/SEMANTICS_AUDIT.md`.
형식 모델의 설정은 `C = (stack, bps)` 이다. 구현 `Config` 의 표시 마크(`hiSuccs`·`hiPreds`·`folded`·`msg`)는 전이의 화면
출력으로만 다룬다(사용자 결정 2026-12-14 "형식 모델은 형식 모델만 넣어야지", SEMANTICS_AUDIT G15).

### 어노테이션 두 종류 (혼동 주의)

- **debug 값**(`@StateVar/@Param/@GlobalVar/@IReturn`) = 슬롯 채우기. 엔진이 슬롯을 도출
  (`engine_api._derive_debug_slots`), 사용자는 값만 넣는다. `DebugBatchManager.flush()` 가 해석 후
  **restore 로 값을 지우므로** `engine_api` 는 restore 전에 states 를 freeze 해야 한다.
- **intent**(`@During/@Post`) = 코드의 영구 일부. 문법은 `Parser/Solidity.g4`이고 decision #37 이후
  어노테이션에 `'//'` 접두어가 없다.

### 추상 도메인·transfer function

`Domain/`(Interval, AddressSet, BytesSet, Variable, IR, Type, FunctionRef, Annotation),
`Interpreter/Semantics/`(Evaluation=식, Update=대입·상태갱신, Refine=조건 pruning, Storage=접근 경로,
DebugInitializer=입력→추상값, YulEval).

## 함정 (겪어본 것들)

- `EngineSession` 에 `analyze` 를 두 번 호출하면 record 가 이중 적용돼 세션이 손상된다 →
  `engine_server._build` 는 항상 새 세션을 만든다.
- `sess.structure()` 를 스코프 없이 호출하면 폴백이 **컨트랙트의 마지막 함수**를 집는다. 항상
  `contract`, `func` 를 명시할 것.
- 분석 실패가 예외가 아니라 **조용한 오분석**으로 나타나는 경우가 많다 → 결과가 이상하면 diagnostics 부터.
  코드 줄의 ANTLR 구문 오류는 2026-12-04 부터 `GrammarGapError` 로 멈춘다(`KNOWN_ISSUES.md` I9 해결) — 이 오류가 나면 문법·문맥 판정의 결손이다.
- 렉서는 `ParserHelpers.new_lexer(src, intent=…)` 로만 만든다. intent 전용 단어(`array`, `Entry`, `not` …)는
  `intent=True` 일 때만 키워드이고 코드에서는 `Identifier` 다(2026-11-13).
- 의존성 로드는 `Dependencies.main.load_project_deps(sa, ca, deps_root, exclude)` 하나다. 데이터셋 deps 는
  `evaluation/Dataset/build_deps.py` 가 타깃 import 폐포마다 `deps/<타깃 id>/` 로 만든다(생성물, git 제외).
  빌드는 만든 엔진 코드의 지문을 갖는다 — 엔진(`Parser`·`Analyzer`·`Interpreter`·`Domain`·`Utils`·`Dependencies`)을 고치면 로드가
  `StaleBuild` 로 멈추므로 `build_deps.py --jobs 1` 로 다시 빌드한다(415 타깃 약 7 분, 2026-12-04 D2-36).
  재현된 미해결 오류는 `evaluation/KNOWN_ISSUES.md`.

## 참고 문서

- **`evaluation/DECISIONS.md` — 확정 결정 모음(논문 소스: 입력 모델·입력 생성기·실험 설정·연산 의미론, 2026-12-02~).** 확정된 결정만, 출처(파일 §절) 필수.
  새 결정이 확정되면 여기에도 한 줄 추가한다. F 절 = 사용자 확인이 필요한 충돌·모호.
- `paper/SEMANTICS_AUDIT.md`, `paper/ISSTA_PLAN.md` — 이번 논문 작업 문서.
- `docs_ref/` — IntentKeeper 에서 가져온 사본: `CLAUDE.md`(원본), `REFACTOR_PLAN.md`(§1 설계결정 D1–D11,
  §7 future work·§7.5 환경 구조 설계안), `PROGRESS.md`(단일 진실원 로그),
  `(to_solidityguardian)_engine_fixes.md`(엔진 수정 이력 F1–F74), `PROMPT_frontend_impl.md`·`PROMPT_frontend_paper.md`.
- 학위논문 원문(읽기 전용): `...\IntentKeeper\paper\Phd_thesis\main.tex` — Design 864–3099행
  (디버깅 설계 2957–3099), Evaluation 3102–4583행. ACM 템플릿은 `...\IntentKeeper\paper\acmart-primary\`.
- 데이터셋: `evaluation/DAppSCAN/repo`(sparse checkout — `DAppSCAN-source/contracts` + `SWCsource`),
  선정 파이프라인 정본은 `evaluation/Dataset/DATASET_SELECTION.md`(원천 → 415 파일 · 2,653 함수, 재현 방법). 옛 조사 도구·이전 판 산출물
  (`scan_pragma.py`, `targets_v2–v4`, `targets_final.json` 등)은 2026-11-19 `temp/dataset_legacy/` 로 옮겼다.
