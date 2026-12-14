# 미지원 의미론 전수 조사 — 계획 (v0) · ST 중간 결과 (§7)

작성 2026-12-14, 구현 세션 (LOG_impl I-2026-12-14-123). 이 판은 **계획만** 담는다. 실행은 검증 세션의 검증과 사용자 승인 뒤에 한다.
엔진과 생성기는 동결 상태 그대로다(d2-b.14, 커밋 eacfab2). 이 조사는 코드를 바꾸지 않는다.

## 0. 목적과 전제

1. 사용자 원문(2026-12-14, 검증 세션 전달): "new 하강 포함해서 안되는 semantics들을 전수조사할 필요가 있을 것 같아."
2. 목적: IQDebug 가 모델링하지 않거나 거부하는 Solidity 의미론의 목록을 만든다. 항목마다 데이터셋에서 몇 함수에 걸리는지 센다. 이 결과는 두 곳에 쓰인다.
   - 논문 §3.3 Scope 와 위협 요인의 근거.
   - 고칠 것과 한계로 둘 것을 사용자가 정하는 바탕. 한계로 둘지는 항목마다 사용자 결정이다(규모와 대안을 붙여 따로 묻는다).
3. 이 조사가 하지 않는 것
   - 고치기. 조사 중에 결함 후보가 나오면 따로 보고만 한다.
   - 생성기 한계 집계. 생성기가 값을 못 채운 빈칸(by generator 코드 18 종)은 의미론이 아니다. §1 S2 에 목록으로만 두고 세지 않는다.
   - 하네스 한계 집계(C-30·C-31 등). baseline 쪽 일이므로 목록에 "하네스" 로 표시만 한다.

## 1. 항목 목록을 모으는 방식 (요청 (가))

항목은 "의미론 하나" 단위로 잡는다. 코드 꼴 하나가 아니다. 예를 들어 `new C(...)` 는 하나의 항목이고, 그 안에서 "만든 인스턴스를 같은 함수에서 부르는가" 를 세부 수로 센다.

원천 일곱 가지를 모은 뒤 서로 대조해 빠진 것을 찾는다.

1. **S1 — completeness `unsupported` 사유 4 종.** 우선순위는 library_storage_param > yul > eth_transfer > engine_error 이다.
   - `library_storage_param`(27-20): 라이브러리의 storage 참조 파라미터.
   - `yul`(27-21·27-41): kind 6 종 — control·terminate·pointer·state_op·value·unparsed. kind 를 따로 센다.
   - `eth_transfer`(27-46): `.transfer`·`.send`·`call{value}`·`new C{value}`·Yul call value·selfdestruct.
   - `engine_error`(27-17): 예상하지 못한 예외. 의미론 항목이 아니다. 메시지를 S3 의 거부 자리로 다시 분류한다.
2. **S2 — 빈칸 사유 코드 35 종** (`make_cases.UNFILLED_CODES`).
   - by tool 17 종이 대상이다. 입력 모델 한계와 해석 ⊤ 근사가 섞여 있어, 항목마다 둘 중 어느 쪽인지 적는다. 17 종은 다음과 같다:
     dynamic_bytes · storage_ref_no_location · engine_rejected · whole_container_no_format · elem_key_rejected · elem_is_container · elem_inner_mapping · enum_members_unknown · ireturn_varying_args · contract_receiver_return · nonview_return · lowlevel_result · gasleft · yul_world_read · calldata_read · unimplemented_call · value_transfer_balance.
   - value_transfer_balance 는 27-46 으로 eth_transfer 에 흡수됐다. 표에는 남아 있지만 지금은 생기지 않아야 하므로 0 인지 확인한다.
   - by generator 18 종은 세지 않는다(§0-3).
3. **S3 — 엔진 코드의 명시적 거부 자리.** 실행 없이 코드를 읽어 분류한다.
   - 대상 예외: `YulUnsupported` 8 자리, `SideEffectUnsupported` 2 자리, 메시지에 "미지원·지원하지 않·unsupported·not supported" 가 든 raise 36 자리. 2026-12-14 grep 으로 셌고 겹치는 자리가 있다.
   - 그 밖: `Dependencies.main._UNSUPPORTED`(try new C, import 별칭), `UnsupportedShadowing`, `GrammarGapError`, `NotImplementedError`(식 문맥).
   - 각 자리를 셋 중 하나로 나눈다. (i) 의미론 미지원 → 항목이 된다. (ii) 입력 전제 위반(한 줄 한 문장 등) → 항목이 되지만 "입력 단계 거부" 로 표시한다. (iii) 내부 불변식 → 항목이 아니다. 데이터셋에서 터지면 결함이다.
   - 증분 편집 미지원(`IncrementalSurgeryError`)은 실험 경로 밖이라 따로 한 줄만 둔다.
4. **S4 — KNOWN_ISSUES 의 열린 항목.**
   - "해결됨" 절(480 행) 앞의 미해결 절: I3·I6·I10·I18·I19·I20·I22–I25·I30·I32.
   - "해결됨" 절 안에서 ⏸·한계·기록으로 표시된 것: I36–I45 중 해당 항목.
   - 각 항목이 의미론 미지원인지, 결함인지, 이미 닫혔는지를 다시 확인한다.
5. **S5 — DECISIONS 의 범위 밖·한계 항목.**
   - E 절 1–15. 15 는 오늘 넣은 `new C` 하강이다.
   - C-3: 루프 본문 관찰 불가, free function, CG3.
   - C-14: 가스·잔고·전면 assembly.
   - 27-40 의 ⊤ 근사 항목: gas·extcodesize·ecrecover 등.
6. **S6 — round9 §9.1–§9.3 과 SA §5.**
   - 입력 단계 거부 구문 둘.
   - 모델링하지 않는 의미론 다섯: try 안 revert 롤백, 외부 호출 반환 ⊤, catch 절 매칭, 맞는 catch 가 없는 경로, 경로별 조건화.
   - D3·D4·D5·D8.
7. **S7 — 빠진 것 찾기: 언어 명세 대조.**
   - Solidity 0.8 문서의 식·문장·타입·전역 변수·Yul builtin 목록으로 체크리스트를 만든다.
   - 각 구문에 대해 엔진이 무엇을 하는지 코드에서 확인한다. 넷 중 하나다: 정확히 해석 / ⊤ 근사 / 명시적 거부 / **조용히 다르게 처리**.
   - 넷째가 나오면 항목이 아니라 결함 후보로 따로 보고한다.
   - 지금 S1–S6 에 없거나 처리가 확인되지 않은 후보 — 조사 때 하나씩 확인한다:
     - 호출·실행 문맥: delegatecall 의 callee 실행 문맥, staticcall, 재귀 호출 하강, receive·fallback 진입, `this.f()` 밖의 외부 자기 호출.
     - 데이터 표현: abi.decode 의 외부 bytes, 함수 타입 변수, user-defined value type, using-for 연산자 오버로드(0.8.19+), memory 안 mapping 을 가진 struct, bytes·string 연결.
     - 주소·잔고 읽기: `address.code`·`codehash`, 잔고 읽기 `address(x).balance`, create2 주소 계산.
     - 그 밖: 0.8.24 transient storage(tload·tstore), custom error 데이터, modifier 의 `_` 여러 번, unchecked 블록 산술(wrap).

## 2. 셀 방법 (요청 (나))

항목마다 셋 중 하나로 센다. 가벼운 쪽을 먼저 쓴다.

1. **ST — 정적 AST (엔진 없음).** 대부분의 항목이 여기에 든다.
   - 무엇을 세나: 대상 함수의 호출 폐포에 그 꼴이 있는지와, 그 위치가 어디인지(대상 본문 / callee / modifier).
   - 폐포 정의: 27-41·27-46 과 같은 생성기 Walk 폐포(외부 호출 기록 깊이 6). completeness 판정과 같은 집합이어야 둘을 비교할 수 있다.
   - 독립 확인: 검증 세션이 평소처럼 자기 AST 걸음으로 표본 항목을 대조한다.
   - 항목마다 양성·음성 손 예제를 하나씩 두어 판정식을 확인한다. I-120 의 calldata 판정식을 정할 때 한 방식이다.
   - 실행 꼴과 비용: 2,653 함수를 40 타깃 덩이로 하위 프로세스 직렬 실행한다(I-120 scan_cd·scan_ab 와 같은 꼴). 그때 한 번에 몇 분 걸렸다. 항목이 늘어도 약 10–20 분으로 본다.
   - 엔진을 돌리지 않는 가벼운 일이라 낮에도 한 덩이씩 직렬로 할 수 있다. 시작 전에 검증 세션에 알린다.
2. **RC — 기존 산출물 다시 세기 (엔진 실행 없음, 파일 읽기만).**
   - 원천은 sweep_v2 다(d2-b.11, 확인 묶음을 뺀 2,503 함수, LOG_baseline B-2026-12-14-08). 거기서 다음을 센다:
     - completeness·`unsupported_reason(s)`·`unsupported_detail`(Yul kind).
     - 빈칸 사유 코드별 함수 수.
     - `engine_check.status` 와 engine_error 메시지 — S3 자리로 분류한다.
     - z3 `untranslated` 사유.
   - **실행 주체는 baseline 세션이다.** 2,503 목록은 그쪽 것이다. 구현 세션은 집계 스크립트만 쓰고, 집계 결과만 받는다(§3).
   - d2-b.11 → d2-b.14 사이 생성기 변화로 달라지는 것: calldata_read(정적 1 함수 full → partial, 27-62)와 27-61(d2-b.13) 등. 이 차이는 ST 정적 수로 보정해 따로 적는다.
   - 엔진 판정이 그대로인지 확인한다. sweep_v2 실행 기록의 deps 엔진 지문을 지금 지문과 맞춰 본다.
   - F0 결과(`Dataset/f0_results`, d1-c.6, 2026-12-04)는 그 뒤 엔진이 바뀌어 역사 자료로만 쓴다. 논문 수치로 쓰지 않는다.
3. **EX — 새 엔진 실행.** **지금은 권하지 않는다.**
   - 까닭 1: 실행해야 드러나는 거부(SideEffectUnsupported, storage 참조 위치 미지원, 떠 있는 storage 참조, `new` 의 미지원 타입 등)는 sweep_v2 의 engine_check(B0 케이스 evaluate)가 이미 2,503 함수 전부에서 돌았다. 결과는 RC 로 셀 수 있다.
   - 까닭 2: C-35(실험은 한꺼번에 돌린다)에 따라 논문 수치는 마지막 전수 실행에서 나온다. 조사 결과는 그때 같은 스크립트로 다시 내면 된다.
   - 새 실행이 필요해지는 경우와 비용:
     - (a) d2-b.14 기준 정확한 수가 지금 필요하면 sweep 을 다시 돈다. baseline 이 실행하고 약 2.5–3 시간 걸린다(B-2026-12-12 추정: 2,503 × 3.3 s ≈ 2.3 시간 + ve.merge). 밤에 한다.
     - (b) round9 "8 개 구문 패턴" 판정의 데이터셋 전체 확인(§5-4). 대상 함수마다 analyze(구조만, evaluate 없음)를 돈다. deps 읽기를 포함해 함수당 1–2 초로 보면 2,503 함수에 약 1–1.5 시간이다. 밤에 하고, 이 경우만 구현 세션이 돈다.
     - (c) 항목별 "⊤ 가 출구 상태까지 번지는 함수 수"(영향 크기)는 ⊤ 출처 태그(ROADMAP C7)가 없어 지금은 셀 수 없다. 정적 근사(그 꼴이 출구로 가는 쓰기에 닿는가)를 쓸지는 항목 목록이 정해진 뒤 따로 묻는다.

## 3. 범위와 봉인 (요청 (다))

1. 범위: 확인 묶음을 뺀 2,503 함수(sweep_v2 와 같다). 봉인 목록과 시드는 보지 않는다.
2. 구현 세션은 2,503 목록을 받지 않는다. 받으면 2,653 과의 차집합으로 확인 묶음이 드러나기 때문이다(27-45 (아)의 "실패 목록·변화 목록·집계만" 규칙과 같다).
3. 그래서 두 단계로 나눈다.
   1. 구현 세션이 ST 을 2,653 전체에 돌려 함수별 태그 파일을 만든다. 2,653 정적 걸음은 27-62 등에서 이미 해 왔으므로 새로 드러나는 것은 없다.
   2. baseline 세션이 자기 2,503 목록으로 거르고, 항목별 함수 수만 돌려준다. RC 도 같은 방식이다.
4. 사례 함수(항목마다 3 개까지)는 baseline 이 2,503 안에서 고른다. 구현 세션이 2,653 에서 고르면 확인 묶음 함수가 사례로 논문에 나갈 수 있다.
5. 결과에는 2,503 기준 수만 적는다. 2,653 기준 수를 함께 적으면 확인 묶음 150 의 항목별 수가 차이로 드러나기 때문이다. 이것은 검증 세션 회신(VERIFY_I-2026-12-14-123, 2026-12-14)에 따른 것이다. 사용자가 확인 묶음을 내부 관문으로 둘지 답하기 전까지는 봉인을 지키는 쪽으로 둔다.

## 4. 산출물 꼴 (요청 (라))

1. 결과 문서는 이 파일의 다음 판이다. 기계용 파일은 `evaluation/reviews/runlogs/<LOG 번호>/semantics_survey.json` 이고, 재현 스크립트도 같은 폴더에 둔다.
2. 항목마다 적는 것
   - 번호와 이름, 의미론 한 줄 설명.
   - 출처: S1–S7 중 어디서 왔는지, 관련 결정·KNOWN_ISSUES 번호.
   - 처리 — 하나를 고른다:
     - ⊤ 근사(해석은 끝나고 값이 ⊤)
     - unsupported(사유·kind)
     - 빈칸(사유 코드, 케이스 partial)
     - 입력 단계 거부(slice 단계 SourceError)
     - 범위 밖 결정(E 절)
     - 하네스 한계(baseline 쪽, 표시만)
   - 셀 방법(ST/RC/EX)과 판정식 한 줄.
   - 함수 수(2,503 기준, 정적 근사면 그렇게 표시)와 그중 대상 본문에 직접 있는 수.
   - 사례(3 개까지)와 지금 상태: 결정됨 / 한계 기록됨 / 사용자 결정 필요.
3. 끝에 따로 두는 두 목록
   - "조용히 다르게 처리" 로 드러난 결함 후보.
   - 사용자에게 물을 "고칠 것 / 한계" 후보. 규모와 대안을 붙인다.

## 5. round9 수치 다시 세기 (요청 (마))

옛 수치의 모집단은 선정 551 파일·함수 4,314 이다. 실질 타깃 1,941 은 2026-11 선정 판이다. 동결 데이터셋은 415 파일·2,653 함수다.

1. **루프 본문 return 10/159 = 6.3 %, 실질 타깃 기준 0.5 %.**
   - round9 95 행에 따르면 0.5 % 는 10 / 1,941 이다.
   - 비용: AST 로 다시 셀 수 있고, ST 에 끼우면 추가 비용이 거의 없다. 같은 자리의 `break` 13 과 for·while·try/catch 포함 함수 수도 같이 센다.
   - 셈 기준(논문 세션 답, 검증 세션 전달 2026-12-14):
     - 분자: 타깃 함수 **자신의 본문**에서 루프 본문(for·while·do-while 본문 블록) 안에 return 이 있는 선정 함수다. callee footprint 기준은 쓰지 않는다.
     - 분모: 주 분모는 선정 함수다. 데이터셋 T1·T2(DECISIONS B.4) 로 나눠 적는다. 보조 분모는 그중 루프를 가진 함수다. solc AST 로 센다(엔진 없음).
     - 봉인: 지금 내부 집계는 2,503 기준으로만 낸다(ST 태그 → baseline 거르기). 2,653 기준 논문 수치는 마지막 전수 단계(C-35)에서 낸다.
2. **import 별칭, 925 파일 0 건.**
   - 별칭 import 가 있으면 deps 빌드가 slice 단계에서 SourceError 로 멈춘다(입력 단계 거부). 그래서 415 타깃 빌드가 모두 성공했다면 폐포 0 건이 이미 보장된다.
   - 다만 지금 폐포 파일 수를 새로 세야 한다. ImportDirective 의 symbolAliases·unitAlias 를 AST 로 직접 세는 것도 ST 에 끼울 수 있다(몇 분).
3. **try new C 0 건.**
   - 같은 이유로 입력 단계 거부라 빌드 성공이 0 을 뜻한다.
   - AST 로는 TryStatement 의 externalCall 이 NewExpression 인지를 센다(몇 분).
4. **8 개 구문 패턴.**
   - round9 §3.4 의 주장: 노드 단위 생사 판정이 모자라는 노드(착지 가능 ∧ 선행 ≥ 2 ∧ 선행 중 조건 노드가 있음)는 loop_exit 하나뿐이다. 이것은 8 패턴 실측으로 확인한 것이다.
   - 이것은 빈도가 아니라 성질 확인이다. 그래서 다시 세는 방법은 패턴 수를 세는 것이 아니다. 동결 데이터셋의 모든 대상 함수 CFG(callee 포함)에서 그런 노드가 loop_exit 말고 있는지를 직접 확인하는 것이 더 강하다.
   - CFG 가 필요하므로 엔진 analyze 실행이 든다(EX (b), 약 1–1.5 시간, 밤).
   - 이 확인을 할지는 논문 세션이 이 주장을 본문에 쓰는지에 달려 있다.

## 6. 순서·시간·승인 지점

1. 0 단계 — 이 계획을 검증하고 사용자가 승인한다.
2. 1 단계(코드 읽기, 실행 없음, 약 반나절) — S3 거부 자리 분류와 S7 명세 대조로 항목 목록 초안을 만든다. 검증 세션에 넘겨 항목 목록을 확정한다.
3. 2 단계 — ST 판정 스크립트와 항목별 양성·음성 손 예제를 만든다. RC 집계 스크립트도 쓴다(baseline 용).
4. 3 단계 — ST 을 실행한다(2,653, 약 10–20 분, 직렬). 시작 전에 검증 세션에 알린다.
5. 4 단계 — baseline 이 RC 와 2,503 거르기를 돌린다(파일 읽기만, 몇 분).
6. 5 단계 — 합쳐서 결과 문서를 쓰고 검증을 받는다. "고칠 것 / 한계" 후보는 검증 세션을 거쳐 사용자에게 묻는다.
7. EX 는 기본 계획에 없다. 필요하면 시점은 검증 세션이 잡는다(밤).

## 7. ST 결과 — 2,503 기준 수 (중간, 2026-12-14)

이 절은 ST 수만 옮긴다. 항목 목록 확정(§6 1 단계), 항목별 처리 분류, 사례, RC 합치기는 아직이다(§6 5 단계).

1. 출처와 기준
   - 판정: runlogs/I-2026-12-14-126/scan_sem.py 40cf3025ee78 (LOG_impl I-2026-12-14-126). 실행은 I-2026-12-14-129 에서 2,653 전체에 했다. 태그 파일은 sem_tags.jsonl adc5162efca6 이다.
   - 거르기와 집계: baseline B-2026-12-14-49 (agg_sem.py 77df4faec83c, 검증 통과). 결과 파일은 runlogs/B-2026-12-14-49/sem_counts_2503.json e239b6dc126c 이다. 사례와 정의 id 는 들어 있지 않다.
   - **모든 수는 2,503 함수 기준이다(§3-5).** 걸음 실패 0, 태그 파일에 빠진 함수 0. 등급별로 T1 1,513 · T2 990 이다.
   - 자리 이름: own = 대상 함수 본문, modifier = 대상의 modifier, callee = 폐포 안 다른 함수, this = `this.f()` 로 부른 함수. closure = 생성기 Walk 기록(27-41·27-46, 깊이 6)에서 온 태그라 자리를 나누지 않는다. 한 함수가 여러 자리에 걸리면 자리마다 세므로, 자리 수를 더하면 함수 수보다 클 수 있다.
   - 정적 근사다. 꼴이 폐포에 있는지를 센 것이다. 그 꼴이 실제로 실행되는지, 결과에 영향을 주는지는 세지 않았다.
   - 아래 괄호의 앞 둘은 등급 수(T1 · T2)이고, 그 뒤는 자리 수다.

2. 루프 본문 return (§5-1 셈 기준)
   - 분자(대상 자신의 본문): 18 함수 — T1 8 · T2 10.
   - 주 분모(선정 함수) 대비: T1 8/1,513 = 0.53 %, T2 10/990 = 1.01 %, 합 18/2,503 = 0.72 %.
   - 보조 분모(자신의 본문에 루프가 있는 함수 234 — T1 140 · T2 94) 대비: T1 5.7 %, T2 10.6 %, 합 7.7 %.
   - 참고(셈 기준 아님): callee 까지 넣은 폐포 기준은 62 함수다. 같은 자리의 break 는 own 27, 폐포 68 이다.

3. S1 unsupported 사유에 닿는 꼴
   - library_storage_param 104 (T1 0 · T2 104; own 104). 정의상 own·T2 로만 나온다. scan_sem 이 이 태그를 늘 own 으로 달고, 2,503 안의 라이브러리 함수는 모두 T2 이기 때문이다.
   - storage_param_nonlibrary 6 (T2 6; own 6).
   - Yul: yul_any 364 (210 · 154; own 81 · callee 307). 미지원 kind 별로 state_op 228 (105 · 123), terminate 195 (106 · 89), control 113 (62 · 51), pointer 61 (44 · 17)이다. value·unparsed 는 정적 걸음이 내지 않는 kind 라 ST 로는 세지 않는다. RC(sweep_v2 engine_check.kind)로 센다. 이 둘은 엔진 실행 때만 YulUnsupported 로 생긴다(27-21).
   - ETH 이동: call_value 40 (24 · 16), transfer 24 (21 · 3), opt_value 23 (16 · 7), yul_call 14 (6 · 8). send(`.send(x)`)·new_value(`new C{value: v}()`, 27-46 덧붙임의 "데이터셋 0 건" 과 맞음)·selfdestruct 는 0 이다.

4. S2 빈칸 사유(by tool)에 닿는 꼴 — 모두 closure
   - lowlevel_result 246 (135 · 111), yul_world_read 226 (131 · 95), nonview_return 204 (144 · 60), unimplemented_call 81 (50 · 31), calldata_read 5 (T2 5), gasleft 2 (T1 2).

5. 외부·저수준 호출
   - interface_call 674 (492 · 182; closure), contract_receiver_call 223 (167 · 56; closure).
   - lowlevel_call 175 (90 · 85; own 41 · callee 135), lowlevel_staticcall 39 (21 · 18; own 10 · callee 29), lowlevel_delegatecall 38 (30 · 8; own 11 · callee 27).
   - library_external_call 33 (32 · 1; own 33 · callee 1), self_cast_call 2 (T1 2; closure), recursion 8 (2 · 6; closure).

6. try 와 new
   - try_catch 33 (24 · 9; own 9 · callee 24). try_nonview_call 도 같은 33 이다. try_new 와 try_no_catchall 은 0 이다.
   - new_contract 20 (12 · 8; own 14 · callee 6), new_contract_salt 6 (4 · 2; own 5 · callee 1). 만든 인스턴스를 같은 폐포에서 부르는 new_contract_called 는 0 이다.

7. 데이터 표현과 환경 읽기
   - abi_encode 345 (240 · 105; own 169 · callee 207), abi_decode 168 (102 · 66; own 62 · callee 113).
   - hash(keccak256·sha256·ripemd160) 137 (110 · 27; own 73 · callee 77), ecrecover 54 (43 · 11; own 24 · callee 30), blockhash 2 (T1 2; own 2).
   - balance_this 99 (60 · 39; own 22 · callee 83), balance_other 3 (T1 3; own 2 · callee 1), address_code 15 (4 · 11; own 3 · callee 12). address_codehash 는 0 이다.
   - msg_data 2 (T2 2; own 2), type_meta 17 (15 · 2; own 13 · callee 15), function_pointer_call 65 (52 · 13; own 40 · callee 34).

8. 제어와 산술
   - revert_any 1,712 (1,091 · 621; own 1,011 · modifier 473 · callee 999 · this 2). require·assert·revert 문이 폐포에 있는지만 본 것이다. C3 의 종료 양상과는 다른 수다.
   - custom_error_revert 130 (46 · 84; own 80 · modifier 11 · callee 85).
   - unchecked 301 (116 · 185; own 122 · callee 211).
   - loop 466 (303 · 163; own 234 · callee 256), loop_nested 25 (14 · 11; own 8 · callee 18), loop_body_break 68 (42 · 26; own 27 · callee 42), loop_body_return 62 (36 · 26; own 18 · callee 44).
   - side_effect_nested 94 (51 · 43; own 30 · callee 69).

9. 2,503 안에서 0 인 꼴
   - try_new(§5-3), try_no_catchall, new_contract_called, udvt, bytes_string_concat, operator_user(using-for 연산자), transient_storage, selfdestruct, eth_send, eth_new_value, address_codehash, modifier_multi_placeholder, mixed_named_returns.
   - target_receive·target_fallback 은 선정 규칙(DATASET_SELECTION F4: constructor·receive·fallback·modifier 제외)상 0 이다. 원문에는 receive 가 23 파일, fallback 이 25 파일에 있다.
   - yul_unsupported 의 value·unparsed 는 0 이 아니라 ST 로 셀 수 없는 것이다(§7-3). 이 목록에 넣지 않는다.
   - 검출기 결손이 아님을 확인한 것: test_sem 에 양성 예제가 없는 selfdestruct·try_new·eth_send·eth_new_value 넷은 검증 세션이 정규화 원문 2,387 파일을 직접 검색해 모두 0 임을 확인했다. 양성 대조인 `.transfer(` 는 61 파일에서 잡혔다(VERIFY_I-2026-12-14-131).
   - import 별칭(§5-2): 415 타깃의 컴파일 단위 전체에서 0 이다. 전체가 0 이므로 2,503 기준으로도 0 이다. 원천 쪽에서도 확인했다: 원천의 별칭 파일 52 개 중 415 폐포(원천 경로 838 개)에 드는 것이 0 이다(VERIFY_I-2026-12-14-131).
