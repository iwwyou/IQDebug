# IQDebug 쪽 측정 준비 점검 — C1–C8 과 RQ1 성공의 정의

2026-12-17, 구현 세션(LOG_impl I-167). 검증 세션 요청. **코드를 읽어서 만든 정리이고 엔진은 돌리지 않았다.**
대상 코드는 고정 판(C-38)이다. 근거 문서는 ROADMAP §0.B-8·C 절·§0.3-2, DECISIONS C-3·4·17·20·37, main.tex §4.2–§4.4 주석이다.

## 0. 결론

1. **엔진이나 engine_api 를 반드시 고쳐야 하는 필수 값은 없다.** 단, 아래 2 를 AST 방식으로 정할 때의 이야기다.
2. **전체 실험 전에 정할 것 하나: "CG3 반환 의존 ⊤" 의 판정 방식.** ROADMAP §0.3-2 에 "IQDebug 데이터 흐름으로 할지, AST 로 할지" 로 남아 있다.
   데이터 흐름(값마다 출처를 달고 전파)이면 (다)이고, 추상값과 전달 함수를 고쳐야 해 고정이 깨진다. AST 면 (나)다. 권장은 AST.
3. **실험 전에 작은 재현으로 확인할 것 하나: 중첩 callee 의 종료 양상이 빠질 수 있다**(§4). 코드 읽기로만 본 의심이다.
   사실이어도 바깥 스크립트로 모을 수 있어 고정은 깨지지 않는다.
4. 바깥 스크립트는 **새로 써야 한다.** 지금 있는 `f0_measure.py` 는 정본 케이스가 아니라 자체 기본 입력을 넣고, S1–S4 를 대상 함수 CFG 에서만 보고,
   termination 을 남기지 않는다. 생성기는 evaluate 를 돌리지만 결과 상태를 저장하지 않는다.

**(2026-12-17 갱신)** 2 번은 정해졌다: 엔진을 두 번 돌려 비교한다(DECISIONS C-40, `EXTERNAL_TOP_DESIGN.md`). (나-2)라서 고정이 유지된다.

## 1. 분류 기준

- **(가)** engine_api 의 공개 출력에 값이 그대로 있다.
- **(나-1)** 출력이나 케이스·solc AST 를 바깥에서 집계하면 나온다.
- **(나-2)** 소스는 그대로 두고, 측정 스크립트가 실행 중에 엔진 함수를 감싸거나 세션 내부 객체를 읽어야 나온다.
  파일이 바뀌지 않아 지문은 그대로다. 감싸면 시간이 늘므로 **시간을 재는 실행과 세는 실행을 나눈다.**
- **(다)** 엔진이나 engine_api 를 고쳐야 나온다.

## 2. RQ1 성공의 정의와 관찰 지표

1. 예외 없이 해석 종료 — (가). 예외는 evaluate 밖으로 나온다. unsupported 사유는 케이스의 `completeness`·`unsupported_reasons`.
2. 상태 붙은 CFG — (가). `CfgWithStates.cfg` 의 `state`·`in_state`.
3. S1–S4 — (나-1). 검사기 `temp/test_nav_symmetry.py` 의 `check` 가 있다. `callees` 의 CFG 에도 돌리도록 부르는 쪽을 새로 쓴다.
4. 5 회 중앙값 30 s 이하(C-20) — (나-1). 바깥에서 잰다. 60 s 에서 끊으려면 하위 프로세스로 돌린다.
5. 종료 양상 — (가). `termination{mode, normal_exit, revert_reach, sources, unknown, tags}`.
   - `mode = none` 은 정상 출구가 ⊥ 인데 v1 범위의 revert 원인도 없는 경우다(예: 0 나누기뿐). 논문의 "revert 만" 에 넣으려면 `normal_exit = false` 로 센다.
   - 산술 넘침·0 나누기·배열 범위·외부 호출 revert 는 꼬리표만 있다(C-37 사용자 결정). 계산하려면 (다)지만 하지 않기로 정한 것이다.
   - 중첩 callee 에서 빠질 수 있다 — §4.
6. 착지 가능 줄·breakpoint 가능 줄 비율과 빠진 원인 — (나-1). 노드 `flags`·`display_line`·`origin` + navGraph 규칙. 분모(코드 줄)는 solc AST.
7. Step Into 가능 대 opaque — (나-1) + 일부 (나-2).
   - 출력의 opaque 사유는 문구 하나뿐이다. 사유 분해는 solc AST 의 호출 분류로 한다.
   - opaque 목록은 인터페이스 호출만 담는다. 컨트랙트 타입 호출·저수준 호출은 목록에 없으므로 분모는 AST 호출 자리로 잡는다.
   - (2026-12-17 바로잡음) 오버로드된 callee 는 `callees` 에서 빠지는 것이 아니라 같은 이름의 첫 번째 함수 구조로 나올 수 있다 — 코드 읽기, CALLEE_PATH_KEY_DESIGN §5-3.
8. 동시 feasible 후속 수 분포 — (나-1). navGraph `forwardCands`.
9. 부분 ⊥ 노드 — (나-1). `f0_measure.state_facts` 에 이미 있다.
10. RQ1.2 — (가)·(나-1). `slot_audit()`·`index_vars_info()`, 케이스의 빈칸 사유·`range.index_fixed`.

## 3. C1–C8

1. **C1 evaluate 시간 분해 — 전체 시간은 (나-1), 단계별은 (나-2).** 감쌀 곳: `DebugBatchManager.flush`(입력 등록 + 해석),
   `Engine.interpret_function_cfg_for_debug`(해석, 실행 사본 만들기 포함), `_build_callees`·`_serialize_cfg`·`_collect_top_vars`(직렬화), `_c3_node_values`·`_c3_fill`(C3).
   - freeze 는 이제 따로 있는 단계가 아니다. 해석 시작 때 만든 실행 사본이 그대로 결과가 된다.
   - **evaluate 시간에는 C3 계산이 들어 있다.** 그대로 재면 우리에게 불리한 쪽(보수적)이다. 몫은 감싸서 따로 적는다.
   - 범위 입력이 정수 칸에 들어오면 규칙 A 분석도 첫 evaluate 안에서 돈다. `analyze_source` 에는 solc 컴파일 검사가 들어 있다.
2. **C2 고정점 지표 — (나-2).** 값이 `_fixpoint_impl` 의 지역 변수다.
   - 지연값 N̂ 는 `_estimate_loop_iterations` 의 반환값이다.
   - 방문 수·forced widening·narrowing 은 `transfer_function` 을 감싸고 호출한 프레임의 `visit_cnt`·`forced`·`N_MAX` 를 읽는다.
   - 600 방문 오류는 예외 글로 이미 보인다.
   - RQ 본문에 쓰는 자리가 없는 보조 지표다.
3. **C3 분기 feasibility — 조건별 ⊥ 여부는 (가)·(나-1), "어떤 변수가 ⊥ 인가" 는 (나-2).**
   - if·else-if 는 true/false 간선 끝 노드의 상태, require·assert 실패 쪽은 `may_fail`, 루프 탈출은 `loop_exits[].feasible`.
   - 불가능한 쪽은 환경 전체를 ⊥ 로 덮으므로 원인 변수가 출력에 남지 않는다. `update_variables_with_condition` 을 감싸면 덮기 전을 볼 수 있다. RQ 에는 필요 없다.
4. **C4 update — 수술 종류·전체 시간·영향 노드 수는 (나-1), 단계별 시간은 (나-2).** 종류는 `incremental.diff_records` 로, 영향 노드는 앞뒤 노드 id 비교로 얻는다.
   전체 재분석으로 간 편집은 `_run_transaction(fresh=True)` 로 구별한다. 미지원은 `IncrementalSurgeryError` 로 보인다. 쓰임은 RQ2 재관찰 C.
5. **C5 슬롯 도출 — (가)·(나-1).** `debug_slots` 와 `f0_measure.slot_facts`. RQ2 준비물의 "채운 슬롯 수" 는 케이스 `iqdebug` 에서 센다.
6. **C6 callee 하강 — 호출 지점 수·깊이는 (나-1), 실제 하강 횟수·저장 크기는 (나-2).** `callees` 의 키 앞부분이 호출 노드 id 라 깊이를 이을 수 있다.
   반복까지 포함한 횟수는 `_capture_callee_states` 를 감싼다.
7. **C7 ⊤**
   - 개수·비율 — (나-2). `top_vars` 는 대상 함수의 주소·bytes 만 담고 정수 ⊤ 를 빠뜨린다. 직렬화된 글에는 타입 폭이 없어 `[0,255]` 가 uint8 의 ⊤ 인지
     알 수 없다. 세션의 실행 사본(`_ca._frozen_debug_fcfg`)에서 값 객체의 `is_top()` 을 부르면 된다. 출력 자체를 고치는 일은 (다)지만 측정에는 필요 없다.
   - 사유 — 정확한 값 단위 출처는 **(다)**. "CG3 반환 의존" 만 AST 의존 분석으로 가르면 (나-1)이다(§0-2). 이 방식은 의존을 넓게 잡으므로 그 정의를 논문에 적는다.
8. **C8 탐색 — 연산 시간·횟수·frontier 크기는 (나-1), Continue memo 적중률은 프론트 수정 필요.** `navCore.ts` 가 순수 함수라 Node 에서 저장된 결과를 읽혀 잰다.
   화면 그리기 시간은 들어가지 않는다. memo 는 함수 안 지역 변수다. RQ 에 쓰는 자리가 없으므로 **빼기를 권한다.**

### RQ3 에 필요한데 위 목록에 없는 값

- **반환값 — (나-2).** 주 측정 지점이 "storage 사후 상태 + 반환값"(C-4)인데, 이름 없는 반환값은 `CfgWithStates` 에 없다.
  `interpret_function_cfg_for_debug` 가 모든 return 을 합친 값을 돌려주지만 그 값을 받는 곳이 없다. 이 함수를 감싸 받는다.
- 출구 storage 상태 — (가). EXIT 노드의 `state`.

## 4. 중첩 callee 의 상태가 덮인다 — 사실로 확인됨

**(2026-12-17 갱신)** 검증 세션이 엔진으로 확인했다(KNOWN_ISSUES I49). Step Into 화면도 틀린 값을 보이므로 아래의 "측정 스크립트가 모은다" 로는 부족하다.
고침 설계는 `evaluation/CALLEE_PATH_KEY_DESIGN.md`. 아래는 확인 전의 글이다.

- callee 상태와 C3 값의 저장 키는 (호출 노드, 순번, 컨트랙트, 함수)이고, 호출 노드는 **바로 위 함수**의 노드다.
  대상이 `g(a); g(5);`(a 는 [0,10] 범위)를 부르고 `g` 안에서 `h(x)` 를 부르면 두 번의 `h` 가 같은 키를 쓴다. 마지막 것만 남는다.
- 예상되는 영향: 앞 문맥에서만 실패할 수 있는 `h` 의 require 가 `termination.sources` 에서 빠져, `both` 여야 할 함수가 `normal_only` 로 나올 수 있다.
  출구 상태(RQ3 주 측정)는 이 저장소를 쓰지 않으므로 이 경로로는 영향이 없다.
- `temp/test_c3.py` 의 callee 경우는 한 단계 호출뿐이라 이 모양을 덮지 않는다. 의심은 실행해 보지 않았다.
- 확인: 열 줄짜리 계약 하나로 evaluate 한 번. **엔진 차례가 필요하다.**
- 사실이면: 측정 스크립트가 떠낼 때마다 값을 모두 모아 합친다(나-2). 고정점 중간값까지 모이므로 may_fail 쪽으로 넓어질 수 있다.
  engine_api 를 고치는 길은 고정이 깨지므로 권하지 않는다.

## 5. 쓸 스크립트

`evaluation/Dataset` 과 하네스는 고정이라 **새 폴더 `evaluation/measure/`** 에 둔다.

1. 실행기: 정본 케이스와 폭 w 마다 새 세션에서 evaluate 하고 원본 결과(cfg·callees·termination·diagnostics)와 반환값·⊤ 표시를 저장한다.
   뒤의 집계는 이 저장본만 읽는다. 지표를 더해도 엔진을 다시 돌리지 않게 하려는 것이다.
2. 시간 실행기: 감싸지 않은 채 5 + 1 회.
3. 세는 실행기: C1 단계별·C2·C6.
4. 집계: RQ1 표, S1–S4, 줄·호출 분모(solc AST), CG3 의존.
5. 탐색 측정: Node 스크립트.

작성은 엔진 없이 할 수 있다. 맞는지 확인하려면 함수 몇 개로 돌려 봐야 하므로 전체 실험 전에 짧은 엔진 차례가 필요하다.
