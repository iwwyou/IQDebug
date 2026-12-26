# Baseline 실험 계획 (forge / Foundry 직접 호출 / Hardhat 3)

작성 2026-11-06. 2026-11-09 구성 재배치. **2026-11-20 데이터셋 동결본과 준비 규칙 확정을 반영해 0 장을 추가.**
범위: **비교 도구 쪽 측정만.** IQDebug 측정과 논문 논리·RQ 번호는 다른 세션 소관이다. 여기서는 축을 `준비`, `재획득`, `범위`, `관찰` 로만 부른다.
관리: **이 문서는 baseline 세션만 수정한다** (`../ROADMAP.md` 20행). 논문 서술에 필요한 규칙은 0 장에서 가져간다.
짝 문서: `RELATED_TOOLS.md`, `FOUNDRY_RELEASE_NOTES.md`, `../Dataset/DATASET_SELECTION.md`(데이터셋 정본), `../ROADMAP.md`(D4·D5 가 이 문서의 구현 항목).

**문서 구성**
- **0 장 — 현행 규칙.** 최종적으로 읽을 내용. 1–6 장과 충돌하면 0 장이 우선한다.
- 1–6 장 — 2026-11-09 판 본문(참고). 비교 축·지표 구조는 그대로 유효하고, 0.7 에 적은 항목만 대체됐다.
- 부록 A–G — 실측 기록과 세부 정의(참고).

---

# 0. 현행 규칙 (2026-11-20 확정)

## 0.1 평가 대상

1. 대상은 `evaluation/Dataset/target_functions.json` 에서 `stage == "selected"` 인 **415 파일**의 `selected == true` 인 **2,653 함수**다
   (T1 1,608 · T2 1,045). 선정 과정은 `DATASET_SELECTION.md`. 이전 기준(486 파일, `targets_final.json`)은 폐기했다.
2. **단위는 함수다.** 성공률·비용·관찰 결과는 함수 단위로 낸다.
3. **T1·T2 분모를 나눠 보고한다.** T2 도 단독 디버깅 대상이다.
4. 함수 단위(micro)와 스냅샷 단위(macro)를 함께 보고한다(상위 1 스냅샷이 14.3%).
5. `cg3_effect`(782), `has_delegatecall`(47), `requires_storage_binding`(117) 함수는 결과에서 따로 표시한다.
6. 데이터셋 선정은 도구 결과로 되돌려 바꾸지 않는다. 실행·관찰 실패는 지우지 않고 원인별로 보고한다.
7. **분모 (2026-12-25 고침 — 출처를 v24 케이스 engine_check 로, VERIFY_I-2026-12-22-218 §137).** 정의는 그대로다: "IQDebug 가 상태를 냄" =
   그 함수의 정본 케이스(B0) 입력 — 실험과 같은 케이스 입력 — 으로 최종 엔진이 해석을 마치고 상태 붙은 CFG 를 냄 = 케이스의 `engine_check.status == "ok"`.
   수는 A7(v24 입력 재생성) 뒤 `evaluation/baselines/full_v24/cases` 에서 센다(최종 엔진 수·명령 하나로 다시 나와야 한다는 규칙 — 세는 명령도 그때 여기 적는다).
   **(A7 뒤 채움)** ok ____ (T1 ____ · T2 ____) · yul_unsupported ____ · 그 밖 ____. 참고(옛 판, 쓰지 않음): v23 케이스 ok 2,393 · yul_unsupported 259 · diagnostic_error 1.
   - **옛 F0, 쓰지 않음:** F0(`evaluation/Dataset/f0_results/`, 2026-12-05) = 2,653 중 IQDebug `stage == "ok"` 2,362(T1 1,448 · T2 914), evaluate 실패 291
     (T1 160 · T2 131, 전부 inline assembly). 그 뒤 엔진이 여러 판 바뀌었고, F0 의 기본 입력(`f0_measure.default_values`)은 엔진이 받지 않는 칸(`<?>`·주소
     파라미터 없는 mapping 칸)에도 값을 넣어 실험 입력과 다르다(LOG_baseline B-2026-12-15-413·417).
   - **쌍 비교**(IQDebug 와 baseline 이 둘 다 성공, ROADMAP 0.A-12 의 D3-W)의 기본 집합 = 위 v24 ok 함수 중 baseline 도 성공한 함수.
   - **baseline 단독 관찰**(D2-W)은 2,653 전부를 돌린다. 위 v24 yul_unsupported 함수는 "IQDebug 미지원"으로 따로 보고하고, baseline 이 그중 몇 개를 관찰했는지
     함께 적는다(빼면 "baseline 은 되고 IQDebug 는 안 되는 영역"이 보고에서 사라진다).
   - (닫힘) Yul 함수에도 정본 케이스가 생긴다 — v23 케이스 2,653 개가 2,653 함수 모두에 있고, Yul 함수는 engine_check 가 yul_unsupported 로 적는다.

## 0.2 소스와 컴파일

1. 입력 소스는 `evaluation/Dataset/norm_sources/<id>/` 다(세 도구 공통, 원본과 바이트코드 동일 검증됨).
2. **`norm_sources/` 는 읽기 전용이다.** 하네스·가시성 완화 등 모든 변형은 타깃별 **별도 작업 사본**에서만 한다
   (`evaluation/baselines/harness/work/<id>/`, 생성물). 사본을 만들 때 `manifest.json` 의 sha256 과 대조해 출발점이 같음을 기록한다.
3. solc 는 `manifest.json` 의 타깃별 버전(13 개 버전 고정), optimizer off, `bytecodeHash = none`. 도구 간 같은 바이너리를 쓴다.
4. 비상대 import 가 있는 3 타깃은 `remappings.txt` 를 forge `remappings` 로 옮긴다.
5. **빌드 조사 (2026-11-20, `harness/build_survey.py` → `harness/results/build_survey.jsonl`)**: 415 타깃 전부 **forge 1.9.0 415/415, Hardhat 3.21.1 415/415 빌드 성공**.
   - 작업 사본의 sha256 불일치 0. remapping 3 타깃 포함.
   - 두 도구 모두 `evaluation/solc` 의 같은 바이너리를 썼다. forge 는 artifact metadata, Hardhat 은 build-info 의 `solcVersion` 이 415 전부 manifest 버전과 같고,
     Hardhat build-info 의 optimizer off · `bytecodeHash = none` 도 415 전부 일치. Hardhat 은 설정의 `solidity.path` 로 바이너리를 지정하며, wasm 사용 0, 컴파일러 새로 받기 0.
   - 빌드 시간(4 병렬, 콜드): forge 중앙값 2.0 초 · 최대 5.7 초, Hardhat 중앙값 2.9 초 · 최대 7.2 초. 시간 지표가 아니라 조사 기록이다(병렬 실행).
   - Hardhat 프로젝트는 `harness/work/node_modules` 를 `playground/hardhat/node_modules` 로 디렉터리 정션해 같은 설치본을 쓴다.

## 0.3 비교 대상

1. 주 비교군은 **W1**(forge test --debug), **W2**(anvil + `cast call --debug`), **W3b**(Hardhat 3 `console.log` 계측)이다.
   W3a(Hardhat RPC 실행)는 비교군에서 제외한다(DECISIONS 191·290 행, RM §0.A-1). 이 아래 본문과 부록의 W3a·"W3" 서술은 그 결정 전의 것이다(2026-12-12 갱신, B-2026-12-12-39).
2. W4(standalone SolDB)는 비교군이 아니며 `--json` 계측 도구로만 쓴다.
3. **도구마다 실제로 필요한 최소 준비만 부과한다.** baseline 에 불필요한 과정을 더하지 않는다.
   Hardhat Solidity 테스트(W3c)가 W3b 보다 준비가 적은 경우가 있으면 S1 에서 확인하고 최선 경로로 쓴다.

## 0.4 접근 규칙 (타깃 함수를 실행하게 만드는 방법)

원칙: **원본 정의(함수 본문)는 바꾸지 않는다.** 실행 문맥은 하네스로 만든다. 예외는 아래 4 의 가시성 키워드 하나뿐이다.

1. **public/external (T1)**: 직접 호출.
2. **contract internal**: 상속 하네스가 노출 함수로 부른다. W1·W3 은 테스트에서, **W2 는 하네스 계약을 `forge create` 로 배포한 뒤 `cast call`** 로 부른다.
   W2 의 internal 은 "불가"가 아니라 "래퍼 필요"로 센다.
3. **library internal**: 래퍼 계약이 `Library.f(...)` 를 직접 부른다. library external/public(31)은 library 를 배포해 직접 부른다.
4. **private (123: 계약 77, library 46)**: 작업 사본에서 **같은 줄의 `private` 를 `internal` 로만 바꾼 뒤**(가시성 완화) 2·3 과 같이 하네스로 부른다.
   - 근거: private 는 상속 하네스로도 부를 수 없어 원본 유지만으로는 직접 진입할 수 없다. 호출자 경로는 진입값을 직접 정할 수 없고, 본문 복사는 원래 정의가 실행되지 않는다.
   - 줄 번호와 함수 본문은 그대로다. public/external 로 바꾸지 않는다(storage 참조 파라미터·calldata 문제, 디스패처 변화).
   - 원본·완화본 바이트코드 비교는 **기록용**이다. 달라도 진행하고 결과를 함께 보고한다.
   - 완화 후 컴파일 실패(하위 계약의 같은 시그니처 등)는 `F_ACCESS` 로 기록한다.
   - 보고: 별도 준비 유형 "가시성 완화"로 건수를 센다.
5. **abstract 계약 소속 (299: T1 183, T2 116)**: **abstract 를 contract 로 바꾸지 않는다.** 구체 하위 계약(하네스)으로 배포한다.
   - 모든 함수가 구현된 계약(159)은 빈 하위 계약(`contract H is A {}`)으로 충분하다.
   - 미구현 함수가 있는 계약(140)은 하위 계약에서 구현(stub)을 채운다. 채운 구현은 실험이 만든 환경 가정이다.
   - 함수마다 둘로 나눈다. (a) 타깃 실행이 stub 에 의존하지 않음 → 주 비교. (b) 의존함 → 환경 가정을 명시해 따로 비교하거나, 의미 대응이 불가하면 `semantic_undefined` 로 기록.
   - 하네스에서 **실제로 실행된 본문이 선정한 원래 정의인지** source map 으로 확인한다(override 되지 않았는지 포함).
   - IQDebug 가 미구현 virtual 호출을 어떻게 해석하는지는 다른 세션 F0 에서 확인한다. 그 결과가 (b) 의 비교 가능 여부를 정한다.
6. **storage 참조 파라미터 (117)**: 하네스에 storage 변수를 두고 정본 케이스의 경로별 값으로 채워 넘긴다. W2 는 그 변수의 슬롯을 계산해 주입한다.
7. 1–6 을 한 함수에 여러 개 적용할 수 있다(예: abstract 계약의 private 함수 = 5 + 4).

## 0.5 결과와 비용의 기록

1. **실행 가능성과 준비 비용을 따로 센다.** 같은 어려움을 두 번 세지 않는다.
2. 보고 지표 네 가지: 선정 함수 수 / 하네스 필요 함수 수 / 하네스 자동 생성 성공률(수동 수정 없이) / 동등 관찰 성공률(같은 입력·실행 의미에서 실제 타깃을 관찰).
3. 준비 비용은 함수마다 범주별로 센다: 상태 주입, `msg.*`·블록 문맥 설정, 코드 배치(배포·생성자·immutable), 외부 호출 mock, 래퍼·하위 계약·가시성 완화.
4. 비용은 세 부분으로 나눈다: **준비**(하네스 생성·컴파일·배포·입력 구성), **초기 실행**(구체 실행·trace 생성), **재관찰**(같은 trace 탐색 또는 새 입력 재실행).
   IQDebug 쪽 대응(소스 로드·폐포·입력 슬롯 / 추상해석 / 재평가)은 다른 세션이 같은 구분으로 낸다.
5. 하네스는 재사용할 수 있으므로 **최초 디버깅과 재사용 이후 디버깅을 나눠** 잰다. 입력마다 하네스 생성 비용을 다시 부과하지 않는다.
6. 실패 원인은 `tool_unsupported`(도구 기능 부족) / `harness_incomplete`(하네스 생성 실패) / `semantic_undefined`(stub 의존 등 구체 실행 문맥의 의미 미정) / `dataset` / `resource` 로 구분한다.
7. **시간 측정 방식 (2026-12-05).** 이 PC 에서는 같은 코드도 시간이 최대 5 배 흔들린다(구현 세션 F0 관찰). 그래서 시간은
   **같은 시간대에 IQDebug · W1 · W2 · W3b 를 번갈아 직렬로 반복**(5 회 + 준비 1 회. 준비 회는 따로 기록하고 5 회의 중앙값을 쓴다) 측정하고 중앙값과 사분위 범위로 보고한다. 병렬 실행은 하지 않는다.
   범위 실험의 t(조합 하나의 실행 시간) 추정도 같은 방식으로 잰다. **S0(0.6a)에 적힌 시간은 1 회 참고값이며 비교에 쓰지 않는다.**
   - 반복 횟수는 문서 전체(§0.5-7, §E)에서 하나의 값으로 통일한다: 5 회 + 준비 1 회(2026-12-12 사용자 결정, 검증 세션 전달, LOG_baseline B-2026-12-12-59·B-2026-12-12-60).
8. 논문 서술 원칙(논문 세션에 전달): "baseline 은 못 한다"고 쓰지 않는다.
   "자동화할 수 있지만 함수마다 구체 실행 문맥과 소스 변형이 필요하다(종류·건수)"로 쓰고, IQDebug 쪽 비용과 ⊤ 로 인한 정밀도 손실을 나란히 보고한다.

## 0.6 미결 (결정 또는 확인 대기)

1. **CG3 외부 호출**: 제안은 mock 을 주 방식으로 쓰고 따로 집계하는 것. W1 은 `vm.mockCall`, W2·W3 은 그 주소에 가짜 계약 코드를 올려야 한다.
   CG2(@IReturn)의 mock 값은 IQDebug 입력과 같게 둔다. 코드 없는 주소로의 고수준 호출(revert)과 저수준 call(true 반환)을 따로 규칙화한다.
2. **생성자·immutable** — **확정(2026-11-20)**:
   - IQDebug 는 immutable 을 **디버깅 입력으로 받는다**(사용자 결정). 정본 케이스에 immutable 값이 들어간다.
     ⚠ 현재 엔진은 immutable 을 constant 경로로 처리해 입력 슬롯에서 뺀다(`engine_api.py` 1163행 `isConstant` 제외, `ContractAnalyzer.py` 185행).
     입력으로 받으려면 엔진·프론트 수정이 필요하다(다른 세션 소관). 생성자에서 대입하는 immutable(초기화식 없음)의 현재 처리 결과도 그쪽에서 확인한다.
   - baseline 은 같은 값을 실제로 맞춘다(생성자 인자, 또는 실행 코드의 `immutableReferences` 자리 패치).
     **단 이 작업은 준비 비용으로 세지 않는다**(배포 시 정해지는 고정값이므로). 맞추지 못한 경우만 실패 원인으로 기록한다.
   - immutable 을 읽는 선정 함수는 156 개. 패치 방식의 외부 library 링크, `address(this)` 의존은 미검증.
   - 일반 상태변수는 배포 뒤 storage 를 정본 값으로 덮어쓰므로 생성자 인자는 "revert 하지 않는 값"이면 된다.
     **⚠ 이 가정은 틀렸다(2026-12-13, LOG_baseline B-2026-12-13-100)**: 파일럿 100 에서 9 함수의 생성자가 코드 없는 주소를 불러
     어떤 인자로도 revert 했다(팩토리 `msg.sender` 호출 5, 인자 토큰 `decimals()` 2, 계산한 pair 주소 1, SafeERC20 1).
     **대체(사용자 결정 2026-12-13, B-2026-12-13-102)**: 기준 실행은 모든 함수에서 생성자를 건너뛴다 — 런타임 코드를
     `anvil_setCode` 로 놓고(nonce 1, 런타임 라이브러리 링크 채움) immutable 은 케이스 값으로 패치한다. 케이스에 없는 immutable 자리는 0 이고,
     기준 실행이 그 자리를 읽었으면 명시 실패(`immutable_unprovided_read`), 아니면 기록만 한다. 생성자 외부 의존은 준비 요구량으로 따로 센다(B.1 `R_dep.ctor`).
     케이스 칸 `immutable_fixed`(d2-b.5: 상수 초기식·`address(this)` immutable 중 입력 칸이 아닌 것)는 하네스가 같은 방식으로 써 넣는다(입력 아님).
     대상 주소 = 배포 계정의 다음 CREATE 주소(소문자 표기 — 기록·계획의 주소 표기와 맞춘다). setCode 뒤에 빈 블록 하나를 캐서 옛 판의 배포 tx
     블록 자리를 채운다 — 케이스가 덮지 않은 블록 문맥(최신 블록 = 1)을 옛 판과 같게 두고 genesis(0) 블록의 예외적 값(`block.number − 1` 등)을 피한다
     (B-2026-12-13-108). 옛 판(생성자 실행) 대비 차이는 묶음 분류로 모두 설명된다(B-2026-12-13-109, `harness/l2_buckets.py`).
3. **정본 케이스 형식**: 다른 세션의 입력 생성기(D1)와 함께 확정한다. §6.1 스키마를 그에 맞춰 고친다.
4. **F0 기록 항목**(다른 세션): immutable 입력 여부, 미구현 virtual 호출과 IQDebug 처리, CG2 슬롯 수, 저수준 call 포함 여부.
5. ~~빌드 조사~~ — **완료(2026-11-20)**: forge 415/415, Hardhat 415/415, 같은 solc 바이너리 고정 확인(§0.2-5). 빌드는 실행 가능성의 첫 관문일 뿐이며 배포·호출 성공은 S0–S2 에서 본다.
6. ~~Hardhat 버전 고정, 범위 실험의 N 상한~~ — **정리됨(2026-11-20)**:
   - Hardhat 은 **3.21.1 로 고정**한다(실측 판). 3.21.2 는 `hardhat init` 템플릿의 forge-std 를 v1.17.0 으로 올린 것뿐이라 실행·컴파일·trace 에 차이가 없다.
     3.21.1 의 내용은 EDR v0.25.0 과 Solidity 테스트 gas 수정이다. 이후 3.22.0 이 있으나 실험 중 바꾸지 않는다.
   - 범위 실험 수치는 **`../ROADMAP.md` §0.2-3·§0.3-3 이 정본**이다(2026-11-17): 모든 입력을 구간으로 주고 baseline 은 조합을 전수 열거,
     모든 변수에 같은 폭 w, 조합 수가 전수 상한(10^4 안)을 넘는 설정은 비용(외삽)만 보고, T = T_고정 + n·t, baseline 전략 셋(전수·대표·동일예산).
     w 상한(5/10)·표본 수·전수 상한 값은 외부 검토 뒤 확정(그쪽 ⚑). 이 문서 B.4 의 N 사다리는 대체됐다.
7. **케이스 밖 칸 섭동의 추적 상한 K** — **확정(사용자 결정 2026-12-13, LOG_baseline B-2026-12-13-111)**:
   - **용어 풀이 — 섭동(케이스 밖 칸 섭동)** (사용자 요청 2026-12-13, B-2026-12-13-116. 코드: `harness/case_v2.py` `perturb_out_of_case`·`PERTURB_FILLS`·`PERTURB_GAS`·`_writes_same`):
     - 무엇: 기준 실행에서 대상 계약이 읽었지만 케이스가 값을 주지 않았고, 그 읽기 전에 실행 중 쓰지도 않은 storage 칸(`sload_summary.target_not_in_case_unwritten`)이
       결과에 영향을 주는지 보는 확인이다. 그런 칸은 기준 실행에서 0(빈 칸)으로 읽힌다. delegatecall 로 들어간 환경 mock 코드가 대상 storage 에서 읽은 칸(`by_env_code`)은 대상에서 뺀다.
     - 어떻게: 그 칸에 다른 값을 넣고 같은 tx 를 `debug_traceCall` 로 다시 추적해(노드 상태는 바뀌지 않는다) 원 실행과 비교한다.
       넣는 값은 셋이다: 1, `0xabab…ab`(섞인 비트), 모든 비트 1.
     - 비교하는 것: 종료(exit·panic)·반환값·경로(path_sig)·문장과 방문 수, 이벤트 순서열, storage 쓰기 순서열. 바꾼 칸 자신에 쓰는 값은
       read-modify-write 가 그대로 남긴 비트(보존 비트)만 다르면 같다고 본다(`_writes_same`).
     - 판정: 세 값 중 하나에서라도 다르면 그 칸은 "영향 있음"(effect = true)이다. 셋 모두 같으면 "시도한 값에서 영향 없음"(false)이고, 모든 값에 대한 증명은 아니다.
       바꾼 값 때문에 다시 추적이 끝나지 않으면(예: 길이 칸 → 긴 반복, RPC 시간 초과) 그 시도는 다름(`trace_error`)으로 보고 "영향 있음" 이다.
       가스 상한에 닿아 종료가 달라진 경우도 다름이고, 닿았는지는 시도마다 `hit_gas_cap` 으로 남긴다.
     - 묶음과 이분: 값마다 아직 판정 안 된 칸을 한꺼번에 바꿔 한 번 추적한다. 같으면 묶음 전체가 그 값에서 같고, 다르면 반으로 나눠 다시 본다.
     - 가스 상한: 다시 추적할 때의 가스는 min(tx 가스, max(원 실행 가스 × 4, 300,000))이다. 바꾼 값이 길이 칸이면 실행이 끝없이 길어지는 것을 막는다.
     - K: 함수당 다시 추적하는 횟수의 상한이다(아래). 닿으면 멈추고, 판정이 안 끝난 칸은 "모름"(effect = None)으로 남긴다(영향 없음으로 두지 않는다).
     - 쓰임: 케이스가 덮지 않은 칸이 결과를 바꾸는지 알리는 정답지 보조 지표다. 기준 실행 하네스 안의 확인이고, 도구 비교 시간(`T_tgt`)에는 들어가지 않는다.
     - 쉬운 예(가상): `fee = feeRate[user] * amount` 에서 케이스가 `feeRate[user]` 를 주지 않아 0 으로 실행됐다면, 그 칸을 1 로 바꿀 때 fee 가 달라지므로 "영향 있음" 이다.
       읽기만 하고 결과에 쓰지 않는 칸이면 "영향 없음" 이다.
     - 데이터셋 실제 예(b5_ga100c): `PrismProxy.proxyAdmin()` 은 assembly 로 위치를 정한 구조체의 `s.admin` 을 반환한다. 케이스가 그 칸을 줄 수 없어(yul) 0 으로 읽혔고,
       세 값 모두에서 반환값이 달라져 "영향 있음" 이다. `DepositSecurityModule._addGuardian` 은 `guardians.push(addr)` 가 새 원소 칸을 읽고 위쪽 비트를 보존한 채 주소만 쓴다.
       세 값 모두 같은 결과(보존 비트만 다름)라 "영향 없음" 이다. `ve.merge` 는 빈 칸 1,027 개를 31 회 안에 다 보지 못해 "영향 있음" 9 개, "모름" 1,018 개가 남았다.
       b5_ga100c 전체로는 섭동 대상 칸이 있는 함수가 12 개, 칸 판정은 영향 있음 21 · 영향 없음 8 · 모름 1,018 이다.
   - 기준 실행은 케이스가 덮지 않은 읽기 slot 을 값 묶음으로 바꿔 다시 추적하고(다르면 이분), 함수당 추적 수가 K 에 닿으면 멈춘다. 판정이 안 끝난 slot 은 "모름" 이다.
   - K = `PERTURB_TRACES_MAX` = **31 로 고정**한다. 근거: 상한에 걸리는 함수(ve.merge)의 섭동 누적 시간이 나머지 99 함수 합(341 s)을
     넘지 않는 최대 추적 수다(투영 실행 b4_proj100 의 rpc 기록, 31 회째 335.6 s, 32 회째 345.8 s, 341 = 874.0 − 533.0, B-2026-12-13-99).
     이 셈은 ve.merge 의 준비 시간(빌드·기준 trace·칸 쓰기)을 넣지 않았다.
   - 준비 시간을 넣으면 K = 31 에서 ve.merge 의 sec_function 이 나머지 99 합을 넘는다(사용자 확인 2026-12-13, B-2026-12-13-114):
     b4_ga100 은 324.55 s 대 312.00 s(약 4 %), b5_ga100c 는 385.97 s 대 338.81 s(약 14 %)다. 같은 셈(준비 + K × 회당 평균 ≤ 나머지 합,
     B-2026-12-13-108 6)이면 b4_ga100 은 K = 29(준비 13.84 s, 회당 10.02 s), b5_ga100c 는 K = 27(준비 16.00 s, 회당 11.93 s)이다.
     값은 두 결과 jsonl 의 sec_function·out_of_case_perturb_stat 에서 다시 셌다. 31 은 준비를 뺀 셈의 값이고, 사용자는 이 사실을 보고 31 유지를 확정했다.
   - 변동 기록: 같은 섭동 코드·같은 셈에서도 기계 상태 차이로 K 가 27(b5_ga100c)–29(b4_ga100)로 흔들리고, 셈법을 바꾸면 31 까지 간다. 상한에 걸리는 함수는 두 실행 모두 ve.merge 하나이고, 판정 꼴(첫 값 묶음 이분에서 상한, 모름 약 1,000)은 27–31 사이에서 같다.
     그래서 실행마다 다시 정하지 않고 31 로 고정한다(B-2026-12-13-108 6). `case_v2.py` 의 K 주석 마지막 문장("판이 바뀌면 같은 방법으로 다시 정한다")은
     이 결정이 대신한다 — 주석을 고치면 하네스 판이 바뀌므로 다음 판 변경 때 함께 고친다.

## 0.6a 진행 단계 (2026-11-20 확정)

1. **S0 먼저.** `Vault` 로 W1·W2·W3 를 하네스 생성부터 관찰까지 자동화하고, 손 실행 결과(`playground/WALKTHROUGH.md`)와 일치를 확인한다. 케이스는 손으로 쓴다.
   - **1 차 결과 (2026-11-20, `harness/run_s0.py` → `harness/results/s0.json`): PASS.** 케이스 `harness/cases/s0_vault_withdraw.json`(amt=1000, 상태 3 슬롯).
     구체 기준값(anvil `eth_call` + `prestateTracer` diffMode)이 손 실행과 일치(반환 993, post `shares[sender]`=0 · `totalShares`=0).
     W1·W2·W3 모두 종료 형태·반환값 일치, 25 행 대입 전 값 `(r,i)` = (1000,0)·(997,1)·(995,2) 세 도달 모두 일치.
     세션 스텝: W1 2,201(`vm.store` 하네스), W2 1,014. W3b 계측은 관찰 줄의 문장 앞(같은 줄)에 `console.log`, import 는 파일 끝 → 줄 번호 보존.
   - **2 차 결과 (2026-11-20): 3 케이스 전부 PASS, 검사 55/55.** 1 차의 남은 항목 넷을 추가했다.
     - 케이스: `s0_vault_withdraw`(return), `s0_vault_withdraw_revert`(amt=2000, 16 행 require revert), `s0_vault_afterfee`(internal `_afterFee`, amt=10000, 반환 9912).
     - 워크플로: W1(`vm.store`), **W1s**(getter 있는 상태는 `stdstore`, 없는 것만 `vm.store`), W2, W3. 각 워크플로가 종료 형태 · 반환값 · 관찰 지점 값 · post-state 를 손 실행과 대조.
     - post-state: W1·W1s 는 테스트 안에서 `vm.load`, W3 는 `eth_getStorageAt` 으로 읽어 대조. **W2 는 `cast call` 이 상태를 바꾸지 않으므로 G2 를 tracer 경로(= 기준값)로만 얻는다.**
     - revert: 기준값 규칙을 고쳤다. revert 면 post-state = 주입값이고 `prestateTracer` diff 의 post 가 비어야 한다(확인됨). 부록 C 의 G2 정규화는 return 에만 적용한다.
       ~~W1 은 대상 호출을 `try/catch` 로 감싸 revert 여도 테스트가 끝까지 돌고 디버거가 열린다.~~ **정정(2026-11-30)**: try/catch 없이도 테스트가 FAIL 로 표시될 뿐 `--debug` 디버거는 열리고 revert 직전 값도 같다.
       try/catch 는 채점용 post-state 출력을 실행시키기 위한 것이므로 디버깅 세션에서 뺐다(아래 3 차). W3b 는 revert 된 트랜잭션 안의 `console.log` 도 출력된다(16 행 값 확인).
     - internal: 상속 하네스(`src/__harness__/VaultHarness.sol`, `exposed__afterFee`)를 작업 사본에 더해 W1·W1s·W2·W3 모두 같은 경로로 호출. 원본 파일 무변경, 줄 번호 그대로.
     - ~~세션 스텝: W1 3,180 / W1s 67,928 / W2 1,014(withdraw), 약 21 배.~~ **폐기(2026-11-30)**: 채점 코드(try/catch, `console.log`) 스텝이 섞인 값이다. 3 차 값을 쓴다.
     - `_afterFee` 케이스는 상태가 private `feeBps` 하나라 W1s 도 `vm.store` 로 떨어진다(`A_slot_tool` 0, `A_slot_harness` 1). getter 없는 상태는 도구 기능으로 못 넣는다는 §4.2 와 일치.
   - **3 차 (2026-11-30): W1·W1s 를 두 테스트로 분리, 3 케이스 PASS, 검사 55/55.**
     - `test_debug` = baseline 이 실제로 쓰는 최소 준비(배포 · 상태 주입 · `vm.prank` · 대상 호출)만. 디버거 세션과 스텝 수는 이것으로 잰다.
     - `test_score` = 채점 전용(try/catch 로 revert 를 받고 `vm.load` 로 post-state 출력). 준비 비용으로 세지 않는다.
     - 세션 스텝(배포 포함 테스트 전체 trace): withdraw W1 2,198 / W1s 66,946 / W2 1,014. revert W1 1,319 / W1s 66,067 / W2 228. afterfee W1 = W1s 1,685 / W2 843.
     - W1s 의 증가분(약 6.5 만 스텝)은 `stdstore` 의 슬롯 탐색(getter 호출 → `vm.record`/`vm.accesses` → 값을 바꿔 재호출해 확인 → 쓰기 검증)이 테스트 trace 에 기록된 것이다.
       **이 수치를 사람의 탐색 부담으로 해석하지 않는다.** 중단점 + continue 는 그 구간을 건너뛰고, 디버그 세션 시간도 1 회 측정에서 W1 3.7 s / W1s 2.8 s 로 차이가 없었다.
       서술에 쓴다면 "stdstore 를 쓰면 디버거 trace 에 대상 함수 밖의 탐색 실행이 섞인다" 정도로 한정한다.
   - **S0 에서 아직 안 한 것**: W3c(Hardhat Solidity 테스트) 경로, private·abstract·storage 참조 접근 경로(통합 파일럿에서), 시간 측정 반복(현재 1 회 값).
2. **S1 과 S2 는 통합 파일럿 하나로 돌린다.** 25–30 함수를 0.4 의 접근 유형·CG3·루프·T1/T2 를 강제로 포함하는 층화 표본으로 뽑고, 실패는 전부 원인을 손으로 확인한다.
3. **통합 파일럿은 다른 세션의 입력 생성기(D1, 정본 케이스)가 나온 뒤에 한다.** 그래야 IQDebug 와 같은 입력이 되어 비교에 의미가 있다.

## 0.7 아래 본문 중 대체된 항목

1. §3 43행 "테스트 없는 입구는 internal 직접 호출 불가" → 0.4-2(W2 는 래퍼 배포로 가능).
2. §5.1·§5.2 의 대상 단위(파일) → 함수 단위(0.1). S1·S2 의 층에 T1/T2, abstract, private, storage 참조, CG3 를 넣는다.
3. §6.1 스키마 예시의 `solc: 0.8.37`, `ctor_args` → 0.2-3, 0.6-2·3.
4. 부록 A.1 "internal 은 어느 입구로도 불가" → 0.4-2.
5. 부록 D.1 전체(569 파일, "정규화 입력은 쓰지 않는다") → 0.2(정규화 소스를 쓰고, 별도 사본에서 변형).
6. 부록 D.6 접근 규칙 표 → 0.4.
7. 부록 B.1 `cause` 값 → 0.5-6.
8. §2 의 Hardhat 버전·N 상한 행, 부록 B.4 의 N 사다리, 부록 E 의 Hardhat 버전 → 0.6-6.
9. §6.1 케이스 명세 스키마 → `../Dataset/CASE_SCHEMA.md`(d1-c.1, 2026-12-02, 구현 세션과 공유하는 계약). S0 의 `harness/cases/*.json` 은 그 이전의 임시 형식이다.
10. B.3 의 소스 편집(편집 3분류 × E1/E2)과 그것을 가리키는 §4.1 의 표·우선순위, 진행 표 8 행, 부록 E 의 재관찰 → **소스를 고친 뒤 다시 보기 비교는 실험에서 뺀다**(2026-12-18 사용자 결정, 검증 세션 전달, 원문 "응 편집 수정은 실험 뒤로 미루고 비교도 빼줘", DECISIONS D-24, LOG_baseline B-2026-12-15-168).
   시간 실험의 준비에도 넣지 않는다. 입력을 바꿔 다시 보는 비교(B.3 의 입력 변경)는 이 결정의 대상이 아니다.

## 0.8 2026-12-13 결정 반영 (B-2026-12-13-159)

정본은 `../DECISIONS.md` 와 LOG 항목이다. 여기에는 기준 실행과 baseline 집계에 걸리는 것만 요약한다.

1. **생성기 판과 기준점 규칙**(구현 세션 소관, baseline 은 결과만 받는다):
   - 27-52: 칸 타입 범위 전체에서 참·거짓이 갈리지 않는 비교(예: uint8 칸 `<= 255`)는 판단 기준 B 위반이 아니다. `criterion_b.type_tautology` 로 따로 센다(F-24 해결). 생성 전수 점검(sweep) 보고에서도 따로 센다.
   - 27-53: 기준점과 판단 기준 B 가 비교 쪽을 지역 값 별칭(`uint bal = _balances[a]; require(bal >= amount)`)으로도 푼다(d2-b.8).
   - 27-54: 기준점이 정하지 않은 칸의 값 규칙 셋(d2-b.9)이다.
     - 배열 index 로 곧바로 쓰이는 진입 칸 = 0.
     - block.timestamp·block.number·now 를 상수로 본다.
     - enum 으로 형변환되는 정수 진입 칸 = 0.
   - F-25 → z3 단계: 사용자 결정 2026-12-13("z3 단계 넣자 제안한 대로 진행해줘", 검증 세션 전달). 생성기에 AST 기반 z3 단계를 넣는다. 두 입력 관계·암묵 산술(아래 3 의 ①a·①b)이 대상이고, 형변환·callee 파라미터를 따라 뽑는다. 판 이름과 세부는 구현 세션 LOG·DECISIONS 가 정본이다.
2. **기준 실행의 케이스 밖 칸 점검(섭동) 스위치**(B-2026-12-13-146):
   - `run_exec_v2.py --no-perturb` 로 끈다. meta.json 에 `"perturb": false` 가 남는다. 행에는 `out_of_case_perturb = None`, `out_of_case_perturb_stat = {"disabled": true}` 가 남아 "점검 안 함" 과 "영향 없음" 이 갈린다.
   - 멈춘 원인을 세는 파일럿 실행(b9_ga100, b10)은 끄고 돌린다. 섭동은 exit 를 기록한 뒤에 돌기 때문에 exit·path_sig 에는 영향이 없다. b9 대 b5_ga100c 에서 케이스 입력이 같은 80 함수가 exit·path_sig 모두 같았다(B-2026-12-13-153 5).
   - 0.6-7 의 K = 31 은 섭동을 켠 실행에만 해당한다.
3. **멈춘 원인 분류표**(B-2026-12-13-146, 도구 `harness/stop_causes.py`, 정의는 그 머리말이 정본이다):
   - ①a 두 입력 관계: 입력끼리 비교하는 require·if-revert. 상수로 본 시각·블록 번호와의 비교를 포함한다.
   - ①b 암묵 산술: panic 0x11·0x12, 또는 SafeMath 류 함수 안 검사.
   - ② ETH·외부 환경: msg.value·잔고·ETH 보내기, mock 이 정한 외부 반환값.
   - ③ 상태 계산 함수를 거친 검사: Governor state() 류, 비트 묶음 설정 풀기.
   - ④ 서명·머클 등 암호.
   - ⑤ enum 범위(0x21).
   - ⑥ 배열 범위(0x32·index require).
   - ⑦ 하네스 실패: H 단계 not ok.
   - ⑧ 그 밖.
   - 자동 판정은 H 실패(⑦)와 cause = target 인 panic 뿐이다. 나머지는 손 판정이다. 판정은 exit 꼴(kind·panic_code·error_string·revert_location.id)에 묶이고, 꼴이 바뀌면 다시 판정한다.
   - 지금 분포:
     - b5_ga100c: ①a 7, ①b 6, ② 5, ③ 2, ④ 2, ⑤ 1, ⑥ 2, ⑦ 1, 정상 74(B-2026-12-13-149).
     - b9_ga100: ①a 5, ①b 7, ② 5, ③ 3, ④ 2, ⑤ 0, ⑥ 0, ⑦ 1, 정상 77(B-2026-12-13-154).
4. **손 판정의 독립 대조 절차**(검증 세션과 합의, B-2026-12-13-147·148·150):
   - (1) baseline 이 판정이 필요한 케이스의 증거 파일을 만든다(`stop_causes.py --evidence`). 판정 칸은 없다.
     - 싣는 것: exit 꼴, revert 문장·감싼 함수·대상 함수 원문, 케이스 입력, 기준점, 읽은 칸, 환경 호출.
     - 이전 실행의 합의 판정이 있으면 `--carry <판정> --carry-run <실행>` 으로 `carried`·`carried_label`·`inputs_changed` 를 싣는다.
   - (2) 판정 대상은 새 꼴 케이스와, 이어 쓴 케이스 가운데 inputs_changed 가 비어 있지 않은 것이다(n_to_judge). inputs_changed 가 빈 이어 쓰기는 그대로 둔다.
   - (3) 양쪽이 서로의 판정을 보지 않고 각자 판정 파일을 만든다. 먼저 sha256 만 주고받는다.
   - (4) 두 해시를 받은 뒤 서로 공개하고 case_id 로 맞춘다. 다르면 양쪽이 근거를 적고, 결론이 안 나면 사용자에게 올린다.
   - (5) 최종 집계의 판정 파일은 이어 쓴 판정과 새 합의 판정을 합쳐 따로 만든다.
   - 결과: b5 20/20 일치, b9 새 판정 8/8 일치.
   - 판정 기준 보충((가) 채운 외부 반환 = 입력, (나) 빈 외부 반환·수신자 동작 = ②, (다) 저장·파라미터 빈칸·표현 못 하는 칸 = ⑧)은 `harness/stop_causes.py` 머리말 분류표 아래가 정본이다(B-2026-12-14-16).
5. **b10(z3 단계 판) 합격 기준**(실행 전에 고정, 검증 세션 전달 2026-12-13):
   - (ㄱ) b9 에서 정상인 77 함수 가운데 b10 에서 새로 멈추는 함수가 0 이다.
   - (ㄴ) ①a + ①b 의 전후 수를 본다. b9 는 12 다.
   - 함께 보고하는 것:
     - b9 대비 정상↔멈춤 목록(`compare_runs.py`).
     - 전체 분포와 함수별 분류 이동.
     - 입력이 같은 함수의 exit·path_sig 동일 여부.
     - ① 에서 옮긴 함수와 계속 멈춘 함수의 n_steps·방문 문장 수(`depth_shift.py`).
   - b10 은 b9 와 같은 하네스 판으로 돌린다. B-2026-12-13-157 의 두 하네스 수정(미구현 함수 stub, 선언 반환형을 아는 mock 기본 응답)은 b10 보고 뒤에 넣는다. 확인 묶음 전 하네스 고정 판은 그 두 수정을 넣은 판이다.
6. **튜닝 묶음 1**(27-45 (나), B-2026-12-13-158·160):
   - 목록: `tuning/tuning_v1b.json`(150 함수). 처음 뽑은 tuning_v1 은 아래 exclude_confirm 제외를 넣기 전 판이라 대체되었다(`reviews/runlogs/B-2026-12-13-160/superseded/`).
   - 모집단: `sealed/sweep_defs_v1.txt`(확인 묶음의 여집합) − 파일럿 100 − `sealed/exclude_confirm.txt`(개발 중 함수 단위로 본 76). 76 을 빼는 이유는 검증 세션 판단(2026-12-13)이다. 이미 보고 고친 함수가 섞이면 멈출 기준("세 묶음 연속 새 결함 0")이 쉽게 채워지는 쪽으로 기운다.
   - 덮음 3 미만인 일곱 모양(A12·A15·A28·A34·A35·A36·B7)을 파일럿 덮음 포함 3 이 될 때까지 채우고, 나머지는 무작위로 뽑는다. 같은 타깃은 2 함수까지다.
   - 시드는 이름에서 정한다(`sha256("IQDebug tuning_v1")`, v1b 도 같은 시드다). 모양별 후보 수는 확인 묶음 구성을 드러내므로 `sealed/tuning_v1b.sealed.json` 에만 둔다.
7. **생성기 한계로 보고하는 것**(정본 `../DECISIONS.md`, 구현 세션 소관 — 여기에는 멈춘 원인 집계에 걸리는 뜻만 적는다, B-2026-12-14-23):
   - 27-58(사용자 결정 2026-12-14 "응 그렇게 고치고 자료흐름은 한계로 두자"): z3 단계는 일반 자료흐름(지역 변수를 입력식으로 표현하는 SSA·지배 관계)을 넣지 않는다. 0.8 checked 산술의 암묵 검사 가운데 피연산자가 진입 칸으로 풀리지 않는 원자는 기준점·z3 가 맞추지 않는다.
     - 규모: sweep_v2(d2-b.11, 확인 묶음 제외 2,503 함수)의 케이스 `base_point.z3.arith` 합으로 total 9,760, 풀리지 않음 5,624(57.6 %), 부호 있는 식 722(7.4 %), 번역 3,414(35.0 %)다. 까닭별 비율은 정적 분류라 논문 수치로 쓰지 않는다.
     - 집계에 걸리는 뜻: 이 원자의 검사에서 기준 실행이 멈출 수 있다. 그런 멈춤은 분류표대로(①b 등) 세고, 생성기 결함(튜닝 묶음 멈춤 규칙의 "새 결함 종류")으로 세지 않는다.
   - 27-59(같은 날 사용자 결정 "좁게 고치고 나머지는 한계 (Recommended)"): 폭 0 으로 미리 고정한 칸끼리 잇는 검사(`require(startIndex < endIndex)`)는 맞추지 않는다. sweep_v2 에서 3 함수(BSB_Staking*.getStakersList)다. 이 멈춤도 결함 종류로 세지 않는다.
8. **하네스 경보 — CG2 수신자가 프리컴파일**(B-2026-12-14-39, 사용자 결정 — 검증 세션 전달: "ㄴ만 하는 것은 어떻게 생각해?", "ㄱ을 했을 때 의도치 않은 실패가 조용히 넘어갈까봐", "응 그렇게 고치고 재실행까지 진행해줘"):
   - 하네스 고침 (ㄴ): mock 기본 반환에서 반환형이 address·contract 인 word 자리를 프리컴파일이 아닌 코드 없는 주소 0xD0001(`MOCK_DEFAULT_ADDRESS`)로 둔다. 다른 반환형의 기본값 1 은 그대로다. 예전엔 모든 정적 word 가 1 이라, 주소로 쓰이면 0x…01(ecrecover 프리컴파일)이 되었다. 그 주소로 풀린 CG2 값은 놓은 코드가 실행되지 않아 전달되지 않았다(t1b_b13 1·tv2 3·tv3 1 함수, 그중 정상 종료 3 은 조용히 틀린 실행 — B-2026-12-14-38).
   - 경보 (ㄱ): 케이스가 준 수신자든 실행 중 찾은 수신자든 프리컴파일 주소(0x01–0x11, 0x100)면 mock 을 놓지 않고 H2 `cg2_receiver_precompile` 로 멈춘다.
   - 집계에 걸리는 뜻: `cg2_receiver_precompile` 은 받아들이는 ⑦ 이 아니라 결함 신호다. 한 건이라도 나오면 그 묶음의 새 결함 종류로 세고(연속 수 0), 원인을 고친다(stop_causes 판정 기준 보충 (마)).
   - 넓힘(B-2026-12-14-42, 새 사용자 결정이 아니라 위 사용자 결정을 검증 세션이 같은 꼴에 넓혀 적용한 제안 — VERIFY_B-2026-12-14-41): 실행 중 수신자를 selector 가 아니라 그 행의 호출 자리(원문 호출식 `수신자 식.멤버(…)`)에서 나간 호출로 정하고, 한 라운드에 실행 순서로 가장 먼저 불린 행 하나만 묶는다. 마지막 실행에서 CG2 행의 호출 자리가 그 selector 로 실행됐는데 묶인 수신자를 부르지 않았으면 H2 `cg2_receiver_mismatch` 로 멈춘다(케이스가 준 수신자 행 포함). 집계 뜻은 `cg2_receiver_precompile` 과 같다. 계기: selector 만으로 정해 같은 selector 를 먼저 받은 다른 수신자(tv2 CompoundLens.cTokenBalances)·overload 이름으로 모은 selector(tv2 CDaiDelegate)에 값이 묶이고, 같은 라운드의 늦은 값이 앞 호출 주소에 묶였다(t1b·tv2 TrancheFactory ×3 — 정상 종료인데 케이스 값 미전달).
   - v24 케이스(interface 조회 통째, DECISIONS D2-73·C-51, 하네스 판 harness24 — LOG_baseline B-2026-12-15-434·435): 받는 주소를 케이스에서 받지 않고 실행된 호출을 소스 자리로 묶는다. `cg2_receiver_precompile` 의 뜻은 그대로다. `cg2_receiver_mismatch` 는 "자리 호출이 자리 값을 받지 못함"(구성상 나오면 안 됨)으로 바뀌고 집계 뜻은 같다(결함 신호). 새 멈춤 `cg2_site_collision`(같은 (주소, calldata)에 다른 값)은 ⑦ 로 세되, 이름 있는 두 행끼리의 충돌은 결함 신호다(생성기가 미리 맞춤). 이름과 뜻의 목록은 HARNESS_STEPS_AND_STOP_CAUSES.md 6 부.


---

# 참고: 2026-11-09 판 본문

## 1. 실험의 성격

**디버깅 기능 자체의 비교.** 도구가 무엇을 요구하고, 무엇을 내주며, 얼마나 걸리는지만 잰다.
사용성이나 작업 노력은 측정하지도 해석하지도 않는다. 준비 지표는 "디버깅 세션이 성립하는 데 요구되는 것"으로만 읽는다.

**공통 관찰 목표**: 모든 시간·성공 판정의 기준은 "케이스가 지정한 지점(`observe.points`)에서 지정한 변수의 값을 얻는 것"이다.
실행 완료나 trace 로드는 목표가 아니다. 구체값과 추상값은 같은 산출물이 아니므로 시간과 값의 종류를 항상 함께 보고한다.

**최선-경로 원칙**: baseline 은 항상 도구가 제공하는 가장 빠른 자동화로 측정한다 (`stdstore`, 캐시 유지, env 파라미터, 스냅샷 재사용, code override 등).
느린 변형은 부가 행으로만 둔다. baseline 에 유리한 조건에서도 성립하는 결과만 주장한다.

## 2. 결정 대기

| 항목 | 현재 문서의 가정 | 비고 |
|---|---|---|
| ~~W2 주 비교군, W4 보조~~ | **확정 2026-11-09**: 주 비교군 W1·W2·W3(관찰 W3b, 실행 방식 W3a). W4 는 비교군에서 제외, 계측 도구로만 | Background 는 W1·W2·W3b 를 상세 서술 (`playground/WALKTHROUGH.md`) |
| Hardhat 버전 고정 | 3.21.1 또는 3.21.2 | 실측은 3.21.1 |
| 범위 실험의 N 상한 (100, 1000, 10000) | 사다리에 포함 | 실험하면서 결정 (2026-11-09 합의) |

## 3. 비교 대상 워크플로

| ID | 정체 | 구성 | 역할 |
|---|---|---|---|
| **W1** | forge 테스트 | 생성한 `.t.sol` (+ 필요 시 하네스) + `forge test --debug` | 테스트 기반 경로 |
| **W2** | Foundry 직접 호출 | `anvil` + `forge create` + `cast call --trace --debug --with-local-artifacts --override-state-diff` | 테스트 없는 최선 경로 |
| **W3a** | Hardhat 3 RPC 실행 | `hardhat_setStorageAt` + `debug_traceCall` / `eth_call` | 실행·재획득 |
| **W3b** | Hardhat 3 소스 계측 | `console.log` 삽입 + 재컴파일 + 실행 | 지점 관찰 |
| ~~W4~~ | standalone SolDB | `soldb run --runtime --storage` + legacy `combined.json` | **비교군 아님** (W2 와 엔진 동일, 생성자 상태·런타임 코드를 수동 지정). `--json` 계측 도구로만 사용 |

- Foundry 안에서 테스트·하네스 없이 입력과 상태를 주는 경로가 있다 (W2, 실측 부록 A.1). standalone SolDB 는 필수가 아니다.
- 테스트 없는 입구(W2 등)의 공통 한계: internal 함수 직접 호출 불가. W1·W3 은 하네스로 가능.
- W3 은 비교군 하나다. 관찰은 W3b, 범위·입력 변경의 실행은 같은 Hardhat 의 W3a 방식(최선 경로)으로 잰다. W3a 단독으로는 관찰 목표에 도달하지 못한다.
- W3 은 Hardhat 전체가 아니라 이 두 경로만 대표한다. Hardhat Solidity 테스트(W3c)는 W1 과 준비가 거의 같으므로 S0·S1 에서 작동만 확인한다.
- W3a 는 소스 수준 지역변수를 내주지 않는다. 이것은 성능 실패가 아니라 기능 지원 수준으로 기록한다.
- Remix 는 정성 표로만 다룬다. W1·W2·W4 는 SolDB 탐색 계층을 공유하므로 **탐색 기능 지원 여부는 W1 에서 한 번만** 조사한다.

## 4. 비교 축과 핵심 판단

### 4.1 비교 방법

| 비교 | 방식 | 주의 | 상세 |
|---|---|---|---|
| 입력 수준 | 구조 × 워크플로 기능 표 (§4.2) + 구조 빈도 | 작업량으로 해석하지 않는다. IQDebug 지원 범위를 같은 표에 둔다 | B.1, D.1 |
| 준비 | 같은 케이스의 지표 쌍 비교 | 단일 합산 점수를 만들지 않는다. 입력 구간·⊤ 로 요구량이 줄면 정밀도도 함께 보고 | B.1 |
| 첫 관찰 시간 | 공통 성공 집합 위 쌍체 | N=1 을 숨기지 않는다 | B.2 |
| 입력 변경 | 기본 / 최선 변형 모두 | 최선 변형 기준으로 주장 | B.3 |
| ~~소스 편집~~ | ~~3분류 × E1/E2~~ | ~~수술 미지원 편집은 IQDebug 측 실패로 집계~~ **뺌(2026-12-18 사용자 결정, §0.7)** | B.3 |
| 범위 | N 곡선 + 포함 + 정밀도 + 열거 불가 구간 | 구체값 N 개와 구간 1개는 **같은 산출물이 아니다** | B.4 |
| 관찰 | 비율 표 | 값의 종류가 다름을 명시 (구체 vs 추상) | B.5 |
| 탐색 | 지원 표 + 목표 기준 지표 | step 수치를 도구 간 직접 비교하지 않는다 | B.6 |

**우선순위**

- 필수: 준비 요구량, 첫 관찰, 입력 변경, ~~소스 편집~~(뺌, 2026-12-18 사용자 결정, §0.7), G1·G2, 지원 성공률, 입력 범위와 구체 정답.
- 가능하면: `V_*`, 탐색 목표 지표, 의존 모드별 지원 범위.
- 보류 가능: fuzz 대규모 비교, 전체 데이터셋 G3, operation 미세 지연.

### 4.2 상태 입력 수준 (준비 축의 핵심 비교)

도구가 상태 입력을 어떤 수준에서 받는지 기록한다. 이것은 작업량이 아니라 입력 인터페이스의 기능 차이다.
값은 `변수`(도구가 변수 경로를 받음), `슬롯`(슬롯·offset 수준으로 내려가야 함), `불가` 중 하나다.
구조는 단순, 1단 mapping, 중첩 mapping, struct 필드, packed, 동적 배열, string 이고 각각 public / private 을 구분한다.

| 구조 | W1 (`stdstore`, 2026-11-06 실측) | W2 | W3 | W4 |
|---|---|---|---|---|
| 단순, public | `변수` | `슬롯` | `슬롯` | `슬롯` |
| 1단 mapping, public | `변수` | `슬롯` (`cast index`) | `슬롯` | `슬롯` |
| 중첩 mapping, public | `변수` (`with_key` 반복) | `슬롯` (키마다 반복) | `슬롯` | `슬롯` |
| struct 필드, public | `변수` (`depth`) | `슬롯` | `슬롯` | `슬롯` |
| packed, public | `변수` (`enable_packed_slots` 필수) | `슬롯` (한 슬롯 합성) | `슬롯` | `슬롯` |
| 동적 배열 원소 (빈 배열) | `슬롯` (`Slot(s) not found`) | `슬롯` (길이·원소 분리) | `슬롯` | `슬롯` |
| string | `슬롯` (`Slot(s) not found`, 전용 쓰기 함수 없음) | `슬롯` | `슬롯` | `슬롯` |
| private, 값 그대로 반환하는 view 있음 | `변수` | `슬롯` | `슬롯` | `슬롯` |
| private, 가공값만 반환 | `슬롯` (`vm.store`) | `슬롯` | `슬롯` | `슬롯` |

- W1 열은 소형 예제 실측이다. W2·W4·W3 열과 packed·동적 배열·string 의 실제 주입은 S1 에서 확인한다.
- `stdstore` 는 forge-std 테스트 라이브러리이므로 W2·W3 에는 없다. 즉 Foundry 안에서도 **테스트를 없애면 입력이 슬롯 수준으로 내려간다.**
- `forge inspect <C> storage-layout` 이 슬롯·offset 을 내주므로 "계산이 어렵다"가 아니라 "입력 인터페이스의 수준이 다르다"로만 해석한다.
- IQDebug 열은 다른 세션이 같은 구조로 채운다 (§6.2). 변수 경로로 받을 수 있는지와 그 값이 구체 실행과 맞는지를 함께 확인해야 비교가 성립한다.
- 이 비교의 크기는 데이터셋의 구조 빈도가 정한다 (D.1, 실험 진행 중 파악).

### 4.3 실측으로 드러난 baseline 의 강점 (주장 범위에 직결)

- W2 는 warm 조건에서 관찰 목표까지 약 0.06초다 (소형 Vault). 입력 변경 재획득에서 baseline 이 이길 수 있다.
- 범위 실험의 주장은 속도가 아니다. N≤10,000 에서 W1 은 1초 안쪽, W2 는 약 8초(외삽)다. 중심은 포함 검사와 열거 불가 구간이다.
- code override 로 값 편집 후 재배포를 생략할 수 있다. 단 immutable 등은 조용히 의미가 바뀐다 (B.3 허용 규칙).
- `stdstore` 가 중첩 mapping·struct·packed 까지 변수 수준으로 주입한다 (§4.2).

## 5. 진행

### 5.1 단계

| 단계 | 대상 | 통과 기준 |
|---|---|---|
| S0 | `Vault` 전 워크플로 E2E | G1·G2 전 워크플로 일치, G3 일치 지점 확보 |
| S1 | 손으로 고른 8개 (leaf / 호출 / 루프 / modifier / 상속 / library / 외부 호출 / 생성자 인자) | 지표 수집 완성, 실패 원인 수동 확인 |
| S2 | 계층 파일럿 20개 | **자동 준비 성공률 추정 → 범위 결정** |
| S3 | 자동 준비 성공 타깃 전부 | 성공률 보고 |

S2 성공률이 낮으면 S3 은 계층 표본으로 내린다. 층: T1/T2, 호출 유무, 루프 유무, 외부 호출 유무.
**루프 타깃을 제외하지 않는다.**

### 5.2 구현 순서 (`harness/` 신규)

| 순서 | 항목 | 참조 | 통과 조건 |
|---|---|---|---|
| 1 | 케이스 스키마, 공통 문맥, 공용 디버거 구동기·파서 | §6.1, C, D.4 | 같은 초기 상태 표현 |
| 2 | Vault S0: W1–W4 E2E + G2 정규화 + 주입 확인 | C, D.5 | G1·G2 일치, revert 포함 |
| 3 | 관찰 시점 검증 | §6.1 | 분기·호출·루프에서 `before` 대응 |
| 4 | 컴파일·상태변수 선행 조사 | D.1 | 성공률, `F_COMPILE` 사유, getter 없는 변수 비율 |
| 5 | layout → 슬롯 변환기, 상태 입력 수준 표 검증 | B.1, §4.2 | 단순·mapping·중첩·struct·packed·동적·string 통과 |
| 6 | 생성기: W1 테스트·하네스, W2 명령열, W3 스크립트 | B.1 | |
| 7 | S1 → S2 파일럿 | §5.1 | **범위 결정** |
| 8 | 재획득(입력 변경만, 소스 편집은 뺌 §0.7)·범위 측정기, 구체 정답 덤프 | B.3, B.4, §6.2 | 입력별 같은 초기 상태 |
| 9 | S3 전체 실행 + 집계 | | 실패 포함 |

시작 전에 미리 검증할 항목은 부록 G.

## 6. 다른 세션과의 계약

### 6.1 공통 입력: 케이스 명세

모든 도구(IQDebug 포함)가 같은 파일을 읽는다. **다른 세션과의 계약은 이 스키마다.**

```json
{
  "case_id": "...", "file": "...", "contract": "Vault", "function": "withdraw(uint256)",
  "tier": "T1", "solc": "0.8.37", "evm_version": "default", "optimizer": false, "via_ir": false,
  "ctor_args": [], "sender": "0xf39F...", "value": 0,
  "context": {},
  "params": {"amt": 100},
  "state": [{"path": "shares[sender]", "value": 1000}, {"path": "totalShares", "value": 1000}],
  "externals": [],
  "expected_termination": "return",
  "observe": {
    "exit": ["ret0", "shares[sender]", "totalShares"],
    "points": [{"line": 25, "phase": "before", "iteration": 0, "vars": ["r", "i"]}]
  },
  "range": {"amt": [0, 1000]}
}
```

- `state` 는 **변수 경로**로 적는다. 슬롯 변환 방식은 워크플로별로 다르며, 그 차이가 측정값이다 (§4.2, B.1).
- `expected_termination` 은 `return` / `revert` / `mixed` (구간 안에 둘이 공존) 중 하나다. 정상 종료는 필수 조건이 아니다. revert 도 정식 디버깅 대상이다.
- `phase` 기본값은 `before` 이며 IQDebug `in_state` 에 대응한다. `iteration` 은 같은 줄의 몇 번째 도달인지를 뜻한다.
  IQDebug 가 반복별 상태를 구분하지 않는 지점은 값 일치 대신 구체값의 포함 여부로 대조한다.
- `observe.exit` 는 학위논문 `O_exit` 와 같다. `return` 케이스에서만 post-state 를 비교한다.
- `context` 는 공통 기본 문맥(D.4)에서 달라지는 항목만 적는다.

상태 복원은 필드가 아니라 고정 규칙이다: **모든 입력은 같은 초기 상태에서 실행한다.**

### 6.2 넘기는 산출물

| 파일 | 내용 |
|---|---|
| `harness/cases/*.json` | §6.1 케이스 명세 |
| `harness/results/<workflow>.jsonl` | 케이스·반복별 지표와 실제 사용 문맥 |
| `harness/truth/<case>.jsonl` | 입력별 구체 정답 (G1, G2, 방문 분기, 가능한 경우 G3) |

IQDebug 쪽은 같은 케이스에 대해 B.1 의 대응 지표(채운 슬롯 수 등)와 §4.2 표의 IQDebug 열, 공통 관찰 목표 시간, 재획득 시간, 분기 판정을 내면 된다.
포함 검사, 과잉근사 정도, 거짓 feasible 집계는 양쪽 데이터를 합쳐 계산한다.

---

# 부록 (참고)

## A. 실측 기록 (2026-11-06, Foundry 1.9.0 / Hardhat 3.21.1, Windows, Vault 및 소형 예제)

### A.1 테스트 없는 입구

| 입구 | 테스트·하네스 | 상태 주입 | 생성자 상태 | 소스·지역변수 | 결과 |
|---|---|---|---|---|---|
| `forge script src/Vault.sol:Vault --sig "withdraw(uint256)" 100 --debug` | 불필요 | **수단 없음** | 자동 | ✅ | 잔고 0 으로 16행 REVERT (248 스텝) |
| 위 + `--fork-url <anvil>` | 불필요 | 불가 (스크립트가 새로 배포) | 자동 | ✅ | 같은 REVERT |
| `cast call … --trace --debug --override-state-diff …` | 불필요 | ✅ | 자동 | ❌ **instruction 단위만** | 1,014 스텝 RETURN |
| 위 + **`--with-local-artifacts`** | 불필요 | ✅ | 자동 | ✅ | **1,014 스텝, `amt`·`r`·`i` 표시** |
| `anvil_setStorageAt` 후 `cast call … --with-local-artifacts` | 불필요 | ✅ | 자동 | ✅ | 같음 |
| `cast send` 후 `cast run <tx> --debug --with-local-artifacts` | 불필요 | ✅ | 자동 | ✅ | 같음 (트랜잭션 실제 전송) |
| standalone `soldb run` + legacy `combined.json` | 불필요 | `--storage` | **수동** (`--runtime` 필요) | ✅ | 1,014 스텝 |

요구되는 것은 anvil 실행, 배포, 슬롯 지식이다.
공통 한계: internal 함수 직접 호출은 어느 입구로도 불가 (`forge script` 도 `not implemented in your script`).
공통 한계(하네스, 2026-12-14 추가, B-2026-12-14-27): internal 은 감싸개로 부르므로, 대상이 calldata 를 직접 읽으면 원래 입구와 다른 값을 본다.
  - 사용자 결정(검증 세션 전달): "내가 보기에도 이건 하네스 실패에 가까운 것 같은데", "너가 제안한대로 하는게 맞아보이긴 하는데", "2. ok" — ⑦(하네스 탓)로 세고 한계로 기록한다(stop_causes 판정 기준 보충 (라)). 새 결함 종류로 세지 않는다.
  - 규모(검증 세션 AST 걸음, 같은 실행 맥락 호출만, 엔진 없음): 2,653 함수 중 internal·private 1,014 의 7 함수가 자기 실행에서 calldata 를 직접 읽는다(Yul calldataload·calldatacopy·calldatasize, msg.data·msg.sig). 그중 고정 위치 배치 검사라 늘 거짓이 되는 것은 Seaport 2 함수(_prepareBasicFulfillmentFromCalldata·_assertValidBasicOrderParameterOffsets)다. 나머지 5 는 프록시의 calldata 전달과 메타 트랜잭션 보낸 사람 읽기다.
공통 한계(하네스, 2026-12-14 추가, B-2026-12-14-31): 자기 자신을 외부 호출로 부르는 행(수신자 self, 예 `IERC721Ownable(address(this)).ownerOf()`)은 대상 코드가 돌아 케이스 반환값을 따를 수 없다 — 하네스는 mock 을 놓지 않고 H2 `cg2_receiver_has_code`(⑦)로 멈춘다. 케이스가 준 수신자 주소든 실행 중 찾은 주소든, 코드가 이미 있으면(대상 자신·배포된 계약) 같은 규칙이다.
  - 사용자 결정(검증 세션 전달, 선택지 A — mock 을 놓지 않고 H2 로 멈추고 한계로 기록 / B — self 수신자 지원): "이것도 정확한 semantics를 모르겠는데 일단 제안한대로 해주고 나중에 하네스 실패나 집계 항목에 대해서 자세히 정리한 파일을 따로 만들어야겟다."
  - 규모(B-2026-12-14-26 에서 셈): sweep_v2(d2-b.11, 확인 묶음 제외 2,503 함수)에서 케이스가 self 수신자를 준 함수는 NFTPermit.permit 1, t1b·파일럿 0. 고치기 전 하네스(case_v2 9040f2f4d13e)는 그 주소에 mock 을 설치해 대상 코드를 덮었고(tv2 에서 실행 문장 0, H4_observe 실패), 새 결함 종류 셈에서 하네스 결함 1 로 셌다(B-2026-12-14-26·30).
공통 한계(하네스, 2026-12-16 추가, B-2026-12-15-74): 가스 소진은 exit kind revert·return 0x·revert_location 없음·cause unknown 으로 기록된다(하네스가 가스 소진을 revert 와 따로 표시하지 않는다). 손 판정은 증거(대상 opcode 집계에 REVERT·INVALID 가 없음·n_steps·마지막 문장)로 원인을 적는다.
  - 사용자 결정(검증 세션 전달, 검증 세션 창 AskUserQuestion): "한계로 기록 (추천)" — 표시를 고치지 않고 한계로 적는다. 새 결함 종류로 세지 않는다. 사용자에게 보인 근거: 실패라는 결과는 맞고 표시만 거칠다, 이 함수는 yul 미지원이라 주 비교에서 빠진다, 가스는 모델 범위 밖이다.
  - 규모: 지금까지 실행 기록(results/exec/*.jsonl 84 파일)의 revert 1,607 행 중 cause unknown 은 1 행(tv13 ConsiderationInternalView._getOrderHash — totalOriginalConsiderationItems 220 대 consideration 길이 3 으로 배열 끝 너머 memory 를 포인터로 읽다 가스 소진). 검증 세션이 센 수와 baseline 이 다시 센 수가 같다.
`cast` 에는 `--dump` 가 없어서 스텝 전수 추출은 불가하다. 대신 stdin 명령으로 디버거를 구동한다.

### A.2 실험 설계에 영향을 준 실측

| 항목 | 결과 | 설계 반영 |
|---|---|---|
| `cast call` 후 상태 | anvil 슬롯 불변 | post-state 는 tracer 로 얻는다 (C) |
| anvil `debug_traceCall` + `prestateTracer` diffMode + `stateOverrides` | 슬롯별 pre/post JSON, 트랜잭션 불필요 | 구체 기준값 경로 |
| 위 결과에서 0 으로 삭제된 슬롯 | `post` 에 없고 `pre` 에만 있음 | 정규화 필요 (C) |
| `cast call --trace -vvvvv` | 텍스트로 storage 변경 표시. **revert 된 하위 호출의 `0 → 7` 도 표시** | 정답으로 쓰지 않는다 |
| W1 1만 회, 복원 없음 | 45건만 성공 (정답 1,001) | 상태 복원 필수 (B.4) |
| W1 1만 회, `vm.snapshotState`/`revertToState` | 통과. 복원 없는 테스트·stdstore 테스트 포함 스위트 전체 0.79초 | 스위트 값이므로 `T_enum` 으로 쓰지 않는다 |
| `stdstore` (`shares`, `totalShares`) | `with_key` + `checked_write` 로 슬롯 없이 주입 성공 | W1 최선 경로에 포함 (B.1) |
| `stdstore` 구조별 (소형 예제 10건) | 중첩 mapping·struct 필드·packed(플래그 필수)·view 있는 private 성공. 빈 배열 원소·string·가공값만 내는 private 실패, `vm.store` 는 성공 | 상태 입력 수준 표 (§4.2) |
| W2 다중 주입 | 슬롯 3개(private 포함, 결과 73 = 손계산), 컨트랙트 2개, 플래그 반복 모두 작동 | 주입 단위는 슬롯 |
| W2 warm (단일 프로세스 7회 중앙값) | 일반 호출 0.044초, `break`→`continue`→`vars` 0.059초 | 재획득 비교의 기준 |
| 셸에서 Python 으로 시각을 찍은 측정 | 0.14–0.22초로 부풀려짐 | 타이머는 측정 프로세스 내부 (E) |
| 입력당 비용 (anvil, 200건) | `eth_call` 0.76ms, `prestateTracer` 0.79ms, 최소 structLog 6.6ms·85KB, 전체 structLog 10.5ms·210KB | 정답 수집을 시간 측정과 분리 (B.4) |
| `--override-code` + `--with-local-artifacts` | 값 편집(`i < 2`)에서 소스·지역변수 연결, 804 스텝 | 값 편집에 한해 검증됨 |
| `hardhat_setCode` | 값 편집에서 804 스텝 | 값 편집에 한해 검증됨 |
| immutable 컨트랙트에 artifact 코드 교체 | `owner()` = 0 주소, `isOwner()` true → false, **오류 없음** | 교체 전 검사 (B.3) |
| Hardhat `debug_traceCall` + `stateOverrides` | **오류 없이 무시**, revert 응답 | 쓰지 않는다. 주입 확인 단계 (D.5) |
| Hardhat `eth_call` 세 번째 인자 override | 작동 | 상태 무변경 일괄 실행 경로 |
| Hardhat `hardhat_setStorageAt` + `debug_traceCall` | 1,014 스텝, gas 36,812 (forge 와 일치) | W3a 경로 |
| SolDB `break` 25행 첫 도달 | `r=100, i=0` (실행 직전) | IQDebug `in_state` 와 대응. 한 사례이므로 S1 에서 재확인 |
| SolDB 미접근 슬롯 | `vars` 와 `print` 모두 `<unknown>` | `V_state` 정의 (B.5) |
| revert 실행 | W1·W2 모두 디버거 열림 (W2 228 스텝) | revert 케이스 포함 가능 |

## B. 지표 상세 정의

**보수적 비교 원칙(사용자 결정 2026-12-13, LOG_baseline B-2026-12-13-102)**: 도구 시간(`T_tgt`)은 최선 경로 — 기준 실행의 실행 코드를
etch·setCode 로 놓는 경로 — 로 잰다. 그 경로가 건너뛰는 준비 작업(배포·생성자 의존·프로젝트 구성 등)은 빠짐없이 B.1 로 따로 집계한다.
시간과 준비 요구량은 짝으로 보고하며, 한쪽만 보고하지 않는다.

### B.1 준비 요구량

디버깅 세션이 성립하는 데 요구되는 항목을 잰다. 합산 점수를 만들지 않으며 개별 분포만 보고한다.

| 지표 | 정의 | 수집 |
|---|---|---|
| `R_input` | 구체값이 요구되는 입력 수 (파라미터, sender, value) | 케이스 명세 |
| `R_state` | 구체값이 요구되는 상태 항목 수 | 케이스 명세 |
| `R_env` | 구체값이 요구되는 환경 항목 수 (블록 문맥, 대상 주소) | 케이스 명세 |
| `R_dep` | 구성이 요구되는 외부 의존 수 | 케이스 명세 |
| `C_slot` | 상태 주입에 필요한 storage binding 구조. 단순·mapping·중첩·packed·동적 분리 집계. 자동화 여부와 무관하게 0 이 되지 않는다 | layout |
| `A_slot_tool` | **도구가 기본 제공하는 기능**으로 해결한 binding 수 (`stdstore`, `cast index` 등) | 생성기 로그 |
| `A_slot_harness` | **이 실험의 하네스가 대신 계산한** binding 수. 도구의 기능으로 해석하지 않는다 | 생성기 로그 |
| `A_env` | 환경 작업 수: 노드 기동, 배포, 생성자 인자, 라이브러리 링크, mock 컨트랙트, 프록시 | 생성기 로그 |
| `A_access` | 접근 경로 산출물: 하네스 계약, 노출 함수, public 입구 경유 여부 | 생성기 로그 |
| `E_src` | 대상 소스 수정 줄 수 (`console.log` 등). 관찰 변수 수에 비례 | 생성기 로그 |
| `L_add` | 자동 생성물 줄 수. 정규화(`forge fmt`) 후, import·공백 제외. 추가 산출물의 크기만 뜻한다 | 산출물 |
| `F_cli` | 명령 인자 개수·슬롯 인자 개수 (W2·W4 용) | 명령 |
| `A_code_harness` | **하네스가 대신 놓은 실행 코드 수** — 도구가 기준 실행 prestate 에서 받아 놓는 코드(immutable 채운 대상·mock·라이브러리 등). 도구 기능이 아니다(`A_slot_harness` 와 같은 성격) (2026-12-13 추가) | 생성기 로그 |
| `A_proj` | **프로젝트(타깃 작업 사본)마다 1 회 준비**: 프로젝트 생성, 컴파일러 고정, remappings, 의존 설치, 라이브러리 미리 컴파일. 함수별 비용과 나눠 보고한다. IQDebug deps pkl 의 짝 (2026-12-13 추가) | 생성기 로그 |
| `R_dep.ctor` | **생성자 외부 의존**: 배포 때 생성자 폐포가 부르는 서로 다른 수신자 수(`receivers`)·지점 수·종류·`new` 생성·라이브러리 링크. 하네스는 생성자를 돌리지 않으므로(§0.6-2), 이 수는 도구가 실제 배포 경로를 쓸 때의 준비 요구량이다. 시간은 etch 경로로 재고 이 수는 준비 요구량으로만 보고한다 (2026-12-13 추가) | 정적 집계(`Dataset/ctor_deps.py`) |

**어디서 세는가 (v2 파이프라인, 2026-12-13, B-2026-12-13-103)**:
1. 기준 실행 층(`case_v2.base_prep` → 실행 기록 `prep`, `run_exec_v2`): 케이스 명세와 하네스가 한 일.
   - 케이스 명세: `R_input`(파라미터·sender·value), `R_state`(storage 줄·immutable 줄·storage 참조 파라미터 필드), `R_env`(context 항목).
   - 구조와 의존: `C_slot`(storage layout 로 경로를 따라간 구조 표지: mapping·nested_mapping·dynamic·static_array·struct·packed·string·simple — 한 줄이 여러 표지를 가질 수 있다), `R_dep`(CG2 수신자·환경 mock·외부 라이브러리 + `ctor`).
   - 하네스가 한 일: `A_code_harness`, `A_env`(노드·코드 놓기·라이브러리 배포·런타임 링크·immutable 패치·storage word·대상 잔고·nonce·mock 라운드, 그리고 `ctor_dep_config_required` = 도구가 실제 배포 경로를 쓸 때 구성해야 할 생성자 의존 수 — 하네스 자신은 하지 않는다), `A_access`(하네스 계약·노출 함수), `E_src`(private→internal 패치).
   - 빌드·배포 전에 멈춘 행은 `layer = spec_only` 로 케이스 명세 몫만 센다.
2. 워크플로 층(`inject_v2.tool_prep` → 주입 행 `prep`, `run_inject_v2`): 도구마다 실제로 한 일.
   - `A_slot_tool`(v2 는 0 — 모든 storage 를 prestate 의 (주소, slot) 로 놓는다), `A_slot_harness`(대상·그 밖 slot 수), `A_code_harness`, `A_env`(노드·코드·nonce·잔고·문맥 동작 수), `A_access`(테스트 계약·스크립트), `E_src`, `L_add`(W1 테스트 파일·W3b 설정 줄 수, 확인용 다시 읽기 줄 제외), `F_cli`(W2 명령 수·slot 인자 수).
   - 실행 결과 필드: `setup`·`termination`·`goal_reached`·`cause`·`dep_mode`.
3. 프로젝트 층(`run_inject_v2` → `<out>.a_proj.json`): `A_proj` 를 프로젝트 사실(norm_sources manifest 의 비상대 import 뿌리 수·외부 라이브러리 유무)에서 계산한다. 도구별 합계 = 대상 빌드(project_create·solc_pin·remappings·lib_precompile, 공통) + 도구만의 추가분(W1: forge-std 설치·그 remapping·테스트 파일 / W2: 없음, 대상 빌드를 하네스가 대신 만듦 표시 / W3b: 스크립트).

`L_add` 는 단독으로 쓰지 않는다. W2·W4 가 0 이 되기 때문이다.
private 은 `vm.store` + layout 경로로 주입 가능하며, 이때는 `A_slot_tool` 이 아니라 슬롯 지식 요구로 센다.
상태 입력 수준 표는 §4.2.

**실행 결과** (케이스·워크플로별 필수 기록. 서로 독립인 필드로 둔다):

| 필드 | 값 |
|---|---|
| `setup` | `OK` / `F_COMPILE` / `F_DEPLOY` / `F_ACCESS` / `F_STATE` / `F_PRECOND` / `F_TIMEOUT` / `F_HARNESS`(이 실험의 실행기 예외 — 도구 실패와 섞지 않는다, cause = `harness_incomplete`, 2026-12-13 추가) |
| `termination` | `return` / `revert` / `none` |
| `goal_reached` | 관찰 목표 달성 여부. `revert` 여도 지점이 앞서면 참일 수 있다 |
| `cause` | 실패 시 `tool_unsupported` / `harness_incomplete` / `dataset` / `resource` |
| `dep_mode` | `none` / `real` / `mocked` / `opaque` |

`F_PRECOND` 는 실행 문맥을 만들지 못한 경우다. 도구 실행 실패와 합치지 않는다. revert 는 실패가 아니다.
`dep_mode` 가 다른 성공을 하나의 멀티컨트랙트 지원률로 합산하지 않는다. S1 의 실패는 원인을 수동 확인한다.

### B.2 시간

모든 값은 구간별로 쪼개 기록한다: `compile` / `node` / `deploy` / `state` / `instrument` / `execute` / `trace_load` / `first_obs`.

| ID | 시나리오 | 측정 |
|---|---|---|
| `T_tgt` | **주 지표.** 의존성 준비물은 미리 만들어 둠(IQDebug: deps pkl, baseline: import 된 라이브러리의 컴파일 산출물) | 준비물 읽기 + 타깃 처리(IQDebug: 분석·입력 슬롯, baseline: 타깃·하네스 컴파일) + 배포·상태 주입·실행 + 첫 관찰까지 |
| `T_cold` | 보조. 캐시 없음 | 의존성 만들기(IQDebug deps pkl 빌드, baseline 라이브러리 컴파일) 포함, 공통 관찰 목표 달성까지 |
| `T_warm` | 보조. 캐시·노드 유지 | 같은 케이스 재실행, 공통 관찰 목표 달성까지 |
| `T_dbg1` | `build` 직후 첫 `--debug` | 디버그 빌드 분리 비용 |

일회성 환경 준비(forge-std, npm install)는 제외하고 별도 표기한다.
`T_tgt` 는 측정 범위 원칙(§E)에 맞춘 시나리오다(2026-12-12 사용자 결정, 검증 세션 전달, LOG_baseline B-2026-12-12-63). forge·Hardhat 캐시에서 라이브러리 산출물은 두고 타깃·하네스만 다시 컴파일하게 하는 구체 방법은 측정 하네스 설계 때 정해 검증받는다.
`--with-local-artifacts` 는 매 호출 컴파일 여부를 확인하므로, 프로젝트 크기에 따른 warm 시간 변화를 S1 에서 본다.

### B.3 재획득

**입력 변경** (같은 소스, 입력 1개 변경 후 같은 관찰):

| 변형 | W1 | W2 | W3a | W3b |
|---|---|---|---|---|
| 기본 | 테스트 리터럴 수정 + 재컴파일 | `cast call` 인자만 변경 | RPC 인자만 변경 | 스크립트 인자 변경 + 재실행 |
| 최선 | `vm.envUint` 파라미터화 → 재컴파일 없음 | 같음 | 같음 | 상주 노드 + `evm_snapshot`/`evm_revert` |

> **뺌 (2026-12-18 사용자 결정).** 여기부터 B.3 의 끝까지(소스 편집의 분류, E1·E2, code override 규칙, 기록 항목)는 실험에서 쓰지 않는다. 앞의 **입력 변경** 은 그대로 남는다.
> 원문: "응 편집 수정은 실험 뒤로 미루고 비교도 빼줘". 까닭: IQDebug 의 편집 기능에 결함이 있고(KNOWN_ISSUES I77) 그 수정을 실험 뒤로 미뤘다. DECISIONS D-24, LOG_baseline B-2026-12-15-168.

**소스 편집**: 값 / 연산자 / 구조 3분류 (학위논문 프로토콜) × 호환성 2분류. 시나리오당 타깃별 고정 변이 1개.

- **E1**: storage layout 과 배포 의미론을 유지하는 편집.
- **E2**: layout, 생성자, 상속 구조 등이 달라지는 편집.

| | W1 | W2 | W3 |
|---|---|---|---|
| 필요 단계 | 재컴파일 + 재실행 | 재컴파일 + 재배포 + 재주입 + 호출 | 재컴파일 + 재배포 + 재주입 + 호출 |
| 최선 (E1) | 증분 컴파일 | `--override-code` | 상주 노드 + `hardhat_setCode` |

**code override 허용 규칙**: 다음을 모두 통과하면 override, 아니면 재배포한다.
layout 동일, 생성자 동일, `immutableReferences` 비어 있음, `linkReferences` 비어 있음, 자기 코드 조회(`codehash`, `extcodesize`) 없음.
override 는 값 편집에서만 검증되었다. 연산자·구조 편집은 S0 에서 확인한다.

기록: 재컴파일 파일 수, 슬롯 재계산 필요 여부 (상태변수 추가 시), 디버거 위치 보존 여부 (SolDB 는 세션 종료이므로 breakpoint 재설정 명령 수), override 사용 여부와 거부 사유.

### B.4 범위

> **대체됨 (2026-11-20)**: 입력 영역 구성과 수치는 `../ROADMAP.md` §0.2-3·§0.3-3 을 따른다(§0.6-6). 아래 N 사다리는 이전 판 기록이다. 상태 복원·정답 수집 분리 등 측정 절차는 유효하다.

입력 영역 크기 `N ∈ {1, 10, 100, 1000, 10000}` (구간 폭 × 슬롯 조합) + **열거 불가 구간** (넓은 구간, 다중 파라미터 곱). 100 이상의 포함 여부는 실험하면서 결정한다.

이 축의 주장은 속도가 아니다. N≤10,000 에서 W1 은 1초 안쪽, W2 는 약 8초(외삽)로 baseline 이 지지 않을 수 있다.
중심은 구체 결과의 추상 결과 포함 여부와 열거 불가 구간이며, 속도 차이는 있는 그대로 보고한다.

| 측정 | 방법 |
|---|---|
| `T_single` | 입력 1개 실행 |
| `T_enum(N)` | 영역 전수 실행 시간. **같은 초기 상태 복원 필수.** 외삽값은 실측과 구분 표시. 정답 수집은 포함하지 않는다 |
| 최선 경로 | W1: 입력 배열 + `vm.snapshotState`/`revertToState`. W2: 상주 anvil + `eth_call`. W3a: 상주 노드 + `eth_call` override |
| 기록량 | 전수 실행에서 디버거로 볼 수 있는 실행 수 (`--debug` 는 1건) |
| 산출 | **구체 정답** (C). `T_enum` 과 별도 실행으로 수집 |

유한 영역 전수와 표본 N 개는 구분해서 보고한다. 표본 포함은 soundness 의 증거일 뿐 증명이 아니다.
이 산출물이 IQDebug 의 포함 검사 입력이다 (§6.2). N=1 은 baseline 이 이길 수 있으므로 반드시 포함한다.
`fuzz` 비교(`--fuzz-runs {8, 256, 1024}`)는 전수·포함 결과가 확보된 뒤의 부가 분석이다.

### B.5 관찰 능력

| 지표 | 정의 |
|---|---|
| `V_local` | 관찰 지점의 스코프 내 지역변수 중 값이 표시된 비율 |
| `V_state` | **대상 컨트랙트의 관찰 대상 상태변수** 중 디버거가 그 지점에서 값을 표시한 비율 (`<unknown>` 은 미표시). forge-std 상속 변수는 분모에서 제외 |
| `V_acc` | 독립 검증 가능한 표시 값 중 정답과 일치하는 비율. **분모(검증 가능 수)와 함께 보고** |
| `V_frame` | 실행된 호출 중 source 수준 프레임으로 복원된 비율 |
| 호출 내부 | `-vvvv --decode-internal`, Hardhat `-vvvv` 가 보여 주는 범위 |

`V_state` 의 외부 조회 가능 여부는 주입 방식별로 따로 적는다. override 로 주입한 값은 체인에 없어 `cast storage` 로 볼 수 없고, `anvil_setStorageAt` 은 볼 수 있다.
컴파일 설정별(기본 / optimize / via-IR / via-IR+optimize) `V_local` 은 표본 일부에서 측정한다.
SolDB 의 지역변수는 추론값이므로 `V_acc` 없이 "보인다"고 단정하지 않는다.
`V_acc` 정답은 `console.log` 삽입본이다. 바이트코드가 달라지므로 gas, code size, 코드 해시에 의존하는 변수와 최적화로 제거된 변수는 검증 불가로 분류한다.

### B.6 탐색

| 지표 | 정의 |
|---|---|
| `Ops_goal` | 타깃 진입 후 관찰 목표 달성까지 **operation 수** (`break`+`continue`+`vars` 최선 경로 기준) |
| `Ops_step` | `next` 만 썼을 때 operation 수 (보조) |
| `Steps_target` / `Steps_session` | 타깃 구간 / 세션 전체 스텝. **서로 다른 값으로 보고, 조작 수로 해석 금지** |
| `L_session` | 디버거가 조작 가능해질 때까지 |
| `L_goal` | 관찰 목표 달성까지 |
| `L_op` | 로드된 세션의 개별 operation 응답. W4 `--json` 측정값이며 standalone 값으로 표기. W1 과의 동등성은 소규모로만 확인 |
| `Mem` | 세션 peak RSS, 번들 크기 |
| 지원 표 | 역방향, 조건부 breakpoint, 쓰기 감시 등 operation 지원 여부 |

지원하지 않는 operation 은 수치를 부여하지 않는다 (0 또는 ∞ 금지). W3 은 `해당 없음` 으로 둔다.
SolDB 의 step 은 구체 trace 위, IQDebug 의 step 은 추상 CFG 위의 이동이므로 수치로 직접 비교하지 않는다. 비교는 지원 여부(기능)와 `L_goal`·`Ops_goal`(목표 기준)로 한다.

## C. 정답과 관찰값 추출

**정답 수준**

| 수준 | 내용 | 범위 | 출처 |
|---|---|---|---|
| G1 | 종료 형태, 반환값 | 전체 필수 | `debug_traceCall` 결과 |
| G2 | post-state | 전체, 성공률 보고 | `prestateTracer` diffMode + 정규화 |
| G3 | 지점별 변수값 | 계측 가능한 표본 | `console.log` 삽입본, SolDB 대조 |
| 방문 분기 | 입력별 실제 분기 | 범위 실험 대상 | 최소 structLog + 소스맵 해석 |

**구체 기준값은 anvil `debug_traceCall` 결과로 정의한다.** 별도 실행 엔진은 만들지 않는다.
다만 도구들이 EVM 구현을 공유할 수 있으므로 EVM 자체의 정확성까지 독립 검증했다고 주장하지 않는다.
S0·S1 에서는 실제 트랜잭션 실행 결과와 대조한다.

**G2 정규화**: 관심 슬롯이 `post` 에 있으면 그 값, `pre` 에만 있으면 0, 둘 다 없으면 초기값으로 해석한다. 슬롯은 케이스 경로에서 역으로 계산해 대조한다.
`-vvvvv` 출력은 revert 된 쓰기까지 표시하므로 정답으로 쓰지 않는다.

**방문 분기 수집**: structLog 는 입력당 약 85KB 이므로 저장하지 않고 스트림으로 분기 지점만 남긴다.

| | 지역변수 / 중간 지점 | 정상 종료 시 값 |
|---|---|---|
| W1 | 명령 파일 `break <line>` → `continue` → `vars` | 번들 `trace.json` 의 타깃 `exit_step` → `goto` → `vars`, `print <path>` |
| W2 | 같은 명령을 stdin 으로 | 디버거 표시는 `V_*` 측정용. 값 정답은 위 G2 |
| W3a | 지원 없음 (`해당 없음`) | G1·G2 |
| W3b | 소스 `console.log` | 호출 후 getter, `eth_getStorageAt` |
| W4 | `-x … --batch --json` | 같음 |

디버거 출력 파서는 공용 모듈 하나로 둔다. PowerShell 파이프는 BOM 문제가 있으므로 Python `subprocess` 에 bytes 로 넘긴다.

## D. 대상 준비 세부

### D.1 컴파일·상태변수 선행 조사

> **대체됨 (2026-11-20)**: 대상·소스·컴파일 설정은 §0.1·§0.2 를 따른다. 아래 중 "상태변수 구조 빈도" 항목만 유효하다.

569 파일의 컴파일 성공은 미검증이다 (`DATASET_RECORD` §10). 측정 전에 다음을 수행한다.

- 스냅샷별 격리 디렉터리 + 의존 폐포 + 허용 최고 solc. `evaluation/solc` 의 바이너리는 0.8.0–0.8.13 일부와 0.8.38 뿐이다 (0.8.37 은 없음. 필요 시 svm 또는 fetch_solc.py 로 보충).
- 원본 소스를 수정하지 않는다. 정규화 입력(`normalize_source.py`)은 쓰지 않는다.
- Hardhat 은 프로젝트 config 를 케이스별로 생성한다. WASM solc 사용 여부를 기록한다.
- **solc 버전은 케이스별로 같고, 도구 간 동일**하게 고정한다.
- **상태변수 구조 빈도**: 타깃이 읽는 상태변수를 §4.2 구조별로 센다 (getter 유무 포함). 단순·1단 mapping 이 대부분이면 입력 수준 차이의 효과는 작으므로, 이 빈도가 준비 축 주장의 크기를 정한다. 실험 진행 중 파악한다.

### D.2 구체값 찾기

케이스는 `return`, `revert`, `mixed` 를 모두 포함한다. 아래 탐색은 `return` 케이스를 구성하기 위한 절차다.

1. 케이스 명세 값 (다른 세션의 입력 생성기 D1 과 공유 가능)
2. 조건식에서 추출한 상수·경계값
3. `forge` fuzz 로 revert 없는 입력 탐색 (시드 고정, 예산 고정)
4. 실패 시 `F_PRECOND` 로 기록하고 제외하지 않는다

탐색 비용은 준비 시간에 넣지 않고 별도 보고한다. 값이 주어졌다고 가정하는 편이 baseline 에 유리하기 때문이다.

### D.3 외부 의존

- 외부 호출 타깃은 실질 타깃의 약 24.4% (추정).
- `real` 을 우선한다. 불가하면 W1: `vm.mockCall` 또는 mock 컨트랙트. W2: 대상 주소에 `--override-code`, mock 배포. W3: mock 배포.
- mock 은 호출당 `A_env` 로 세고 `dep_mode` 를 `mocked` 로 표시한다. 값은 케이스 `externals` 에서 가져온다.
- 대형 프로젝트처럼 mock 이 많으면 `F_STATE` 로 처리하고 사유를 남긴다.

### D.4 공통 실행 문맥

기본 문맥을 한 번 정의하고 케이스 `context` 로만 덮어쓴다. 실제 사용한 값은 결과에 전부 기록한다.

- **고정**: `block.timestamp`, `block.number`, `block.chainid`, `msg.sender`, `tx.origin`, `msg.value`, hardfork.
  W1 은 `--block-timestamp`, `--block-number`, `--chain`, `--tx-origin`, `--sender`. W2 는 anvil `--timestamp`, `--number`, `--chain-id`, `--hardfork`. W3 은 Hardhat 설정 (확인 필요).
- **기록만**: basefee, prevrandao, coinbase, gas limit, 배포 주소. anvil 에서 앞의 일부는 플래그가 확인되지 않았고, 직접 `gasleft` 를 쓰는 타깃이 0 건이다.
  `address(this)` 에 의존하는 타깃은 사유를 표시한다.

### D.5 주입 확인

API 성공과 의미 성공을 구분한다. 디버깅 실행 전에 주입한 값을 getter 또는 storage 조회로 확인한다.
override 경로처럼 조회가 불가능하면 `prestateTracer` 의 `pre` 로 확인한다. 이 단계는 시간에서 제외하고 성공 판정에 포함한다.

Hardhat 3.21.1 의 `debug_traceCall` `stateOverrides` 는 쓰지 않는다. `eth_call` override 결과와 `debug_traceCall` 결과를 같은 실행으로 가정하지 않는다.

### D.6 접근 규칙

> **대체됨 (2026-11-20)**: §0.4 를 따른다. 아래 표는 이전 판 기록이다.

| 타깃 | W1 | W2 / W4 | W3 |
|---|---|---|---|
| public/external | 직접 | 직접 | 직접 |
| internal | 상속 하네스 | public 입구가 있으면 경유, 없으면 `F_ACCESS` | 상속 하네스 |
| private | **소스 수정 필요** → `E_src` 집계 또는 public 경유 | public 경유 | 동일 |
| library internal | 호출 래퍼 | 경유만 | 호출 래퍼 |
| abstract | 구체화 하네스 | `F_DEPLOY` | 구체화 하네스 |
| storage 참조 파라미터 | 전용 하네스 | 경유만 | 전용 하네스 |

public 입구 경유는 입구의 전제조건까지 만족시켜야 한다. 그 항목도 `R_input`, `R_state` 에 들어간다.

## E. 측정 절차

- **고정**: forge 1.9.0, soldb 0.4.5, Hardhat 3.21.1 (§0.6-6), forge-std v1.16.2, Node v22.21.1, OS·CPU·RAM 기록.
- **타이머**: 측정 프로세스 내부의 `perf_counter`. 셸에서 인터프리터를 띄워 시각을 찍지 않는다.
- **(2026-12-17 사용자 결정, 검증 세션 전달, LOG_baseline B-2026-12-15-88)** 첫 관찰 시간은 전체 2,653 함수를 한 바퀴씩 **3 회** 재고(준비 회 없음) 원값을 모두 남긴다. 대푯값과 추가 실험은 결과를 보고 정한다. 첫 관찰 지점은 "함수에서 마지막으로 실행된 볼 변수가 있는 줄(루프 밖)의 직전". 설계는 `TIMING_HARNESS_DESIGN.md`. 아래의 5+1 회는 첫 관찰 시간에는 적용하지 않는다.
- **반복**: 케이스당 5회 + 준비(warm-up) 1회. 준비 회는 따로 기록하고 대표값에 넣지 않는다. 보조 지표 `T_cold` 는 매회 캐시·산출물 삭제(의존성 만들기 포함). 케이스 대표값은 반복의 중앙값이며, 반복을 독립 표본으로 쓰지 않는다.
  - 반복 횟수는 §0.5-7 과 하나의 값이다(2026-12-12 사용자 결정, LOG_baseline B-2026-12-12-59·B-2026-12-12-60).
- **측정 범위**: IQDebug 시간에서 의존성 준비물(deps pkl) 만들기는 뺀다. 타깃 함수를 분석하는 시간을 잰다. 단 다른 도구와 공평해야 한다(2026-12-12 사용자 결정 원칙, LOG_baseline B-2026-12-12-60).
  - 도구별 짝(2026-12-12 사용자 결정, 검증 세션 전달, LOG_baseline B-2026-12-12-63): 양쪽 모두 의존성 준비물은 미리 만들어 두고 측정에서 뺀다. IQDebug 는 deps pkl 만들기, baseline 은 import 된 라이브러리의 컴파일 산출물이다.
  - 측정에 넣는 것: 준비물을 읽는 시간, 타깃 파일 처리(IQDebug: 분석과 입력 슬롯, baseline: 타깃과 하네스 컴파일), 배포·상태 주입·실행, 첫 관찰까지. 이것이 주 지표 `T_tgt`(B.2)다.
  - cold(의존성 만들기 포함, `T_cold`)는 양쪽 모두 보조 지표로 모은다.
  - 라이브러리 산출물을 두고 타깃·하네스만 다시 컴파일하는 구체 방법은 측정 하네스 설계 때 정해 검증받는다.
- **격리**: 다른 세션의 벤치와 동시에 돌리지 않는다. Defender 실시간 검사 영향 확인. anvil 포트 고정, 매 케이스 새 노드.
- **제한**: 모든 도구(IQDebug, W1, W2, W3b)에 같은 값을 쓴다(2026-12-12 사용자 결정, LOG_baseline B-2026-12-12-59·B-2026-12-12-63). 결과를 보기 전에 정한 값이다.
  - **성공 기준 30 초**: 5 회 중앙값이 30 초 이하이면 성공이다. 넘으면 그 도구의 실패(사유 `시간 초과`)다. 논문의 주 기준이다.
  - **측정 창 60 초**: 반복 한 회를 60 초까지 잰다. 30–60 초 구간은 실제 시간을 남긴다. 60 초에 이르면 그 회를 끊고 "60 초 이상" 검열값으로 둔다. 60 초까지의 분포는 보조다.
  - 반복 일부만 넘는 경우: 성공 판정은 중앙값 ≤ 30 초로만 한다(5 회 중 3 회 이상이 30 초 이하이면 성공). 검열은 회마다 60 초로 한다. 5 회 중 3 회 이상이 검열값이면 중앙값도 "60 초 이상" 검열값이다. 준비 회의 시간은 따로 기록하고 판정에 넣지 않는다.
  - 생성 상한(입력 생성기 자원 한도)은 측정 상한과 따로 두고 넉넉히 잡는다. 값은 구현 세션이 정해 cases manifest 에 기록한다(2026-12-12 사용자 결정, LOG_baseline B-2026-12-12-60).
  - 생성 상한에 걸려도 케이스를 버리지 않는다. 케이스에 "상한 도달" 표시를 붙여 그대로 쓰고, 두 도구가 같은 입력으로 돈다. 표시가 붙은 케이스 수는 baseline 집계에서 따로 센다(표시 이름은 구현 세션이 정한다, 2026-12-12 사용자 결정, LOG_baseline B-2026-12-12-68).
- **통계**: 케이스별 쌍체 비율(또는 log-ratio)의 중앙값, 프로젝트 단위 cluster bootstrap 신뢰구간. 유의성은 필요 시 Wilcoxon signed-rank. micro 와 프로젝트별 macro 를 함께 보고.
  - 꼬리 지표 네 가지를 함께 보고한다: 최댓값, 상위 10% 지점(p90)의 시간, 60 초 초과 함수 수, 시간 초과 수. 평균은 보조 값으로 둔다(2026-12-12 사용자 결정, 검증 세션 전달, LOG_baseline B-2026-12-12-57).
    측정 창에 맞춘 뜻(B-2026-12-12-63): "시간 초과 수" = 중앙값 30 초 초과(실패) 함수 수, "60 초 초과 함수 수" = 중앙값이 검열값(60 초 이상)인 함수 수다. 최댓값·p90 이 검열값에 걸리면 "60 초 이상" 으로 적는다.
  - 측정 쪽은 지표를 넓게 모아 둔다. 논문에는 필요한 것만 고른다(같은 결정). 도구·함수별로 아래를 모두 남긴다.
    - 반복 측정 원시값 전부(warm-up 회 포함, 표지로 구분). 구간별 값(B.2 의 `compile` / `node` / `deploy` / `state` / `instrument` / `execute` / `trace_load` / `first_obs`)도 원시값으로 남긴다.
      프로세스 시작 구간(인터프리터·CLI 시작, 엔진 import, 노드·서버 기동)도 따로 남겨, "양쪽 같은 규칙" 과 "각 도구의 실제 사용 방식" 두 기준을 모두 계산할 수 있게 한다. 주 지표에 어느 기준을 쓸지는 측정 하네스 설계 때 제안을 붙여 사용자 결정을 받는다(B-2026-12-12-64).
      IQDebug 의 HTTP 직렬화 구간(요청·응답 인코딩과 전송)도 따로 남겨, HTTP 서버 경로와 `EngineSession` 직접 워커 경로를 모두 계산할 수 있게 한다. 주 경로는 측정 하네스 설계 때 제안을 붙여 사용자 결정을 받는다(B-2026-12-12-66).
    - 분포 요약: 중앙값, 사분위(Q1·Q3)와 사분위 범위, 평균, 표준편차, 최솟값·최댓값, p90·p95·p99. 함수 대표값(반복 중앙값) 위의 요약과, 반복 사이 흩어짐(함수별 반복의 사분위 범위·변동계수)을 따로 낸다.
    - 문턱 계수: 중앙값 기준 10 초 초과, 30 초 초과(= 시간 초과 실패), 60 초 이상(= 검열) 함수 수. 그 안에 끝난 비율(10·30·60 초)도 함께 낸다. 각각 도구별·프로젝트별로 낸다. 회 단위 검열 수도 따로 남긴다.
    - 단계별 시간: 준비(컴파일·배포·상태 주입), 첫 실행, 재관찰(B.3 재획득, 입력 변경만 — 소스 편집은 뺌 §0.7). 단계별로 같은 분포 요약을 낸다.
      IQDebug 쪽 대응(§0.5-4): 준비 ↔ 소스 로드·폐포·입력 슬롯, 첫 실행 ↔ 추상해석, 재관찰 ↔ 재평가. 쌍체 비교는 같은 단계끼리 맞물린다.
    - 감도 분석: (i) 공통 성공 집합(양쪽 중앙값 ≤ 30 초)만 쓴 쌍체 비율, (ii) 30 초를 넘은 함수까지 넣은 쌍체 비율을 나란히 낸다. (ii) 에서 30–60 초는 실제 시간을 쓰고, 검열값은 60 초로 대체한다. 실제 시간은 60 초 이상이므로 검열이 난 도구에 유리한 쪽 추정이다.
    - `T_tgt`(주)·`T_cold`·`T_warm`(보조)을 따로, micro·프로젝트별 macro 를 따로 낸다.
- **케이스 없음 상태는 두지 않는다**(2026-12-12 사용자 결정, 검증 세션 전달, LOG_baseline B-2026-12-12-68): 모든 함수에 케이스가 있다. B-2026-12-12-56 3(a) 의 "입력 없음(IQDebug 생성 실패)" 상태는 쓰지 않는다.
  - 입력 모순은 생성기 결함으로 고친다.
  - 케이스 없는 함수가 나오면 생성기 결함이다. 튜닝 묶음 멈춤 규칙의 "새 결함 유형" 으로 센다.
  - 튜닝 묶음·멈춤 규칙·확인 묶음과 그 앞의 순서(확인 묶음 봉인 → 확인 묶음을 뺀 생성 전수 점검 → 결함 수정 → 튜닝 묶음 → 고정 후 확인 묶음) = DECISIONS 27-45 와 그 갱신 (정본은 구현 세션이 적는다, 여기에 옮겨 적지 않는다, B-2026-12-12-70). "상한 도달" 표시별 분리는 보고용이고, 멈춤 조건의 "설명 안 된 outcome ≠ same" 판정은 표시와 상관없이 건별 기전 설명을 요구한다(B-2026-12-12-69).
  - 확인 묶음(B-2026-12-13-122·123·126): 모집단 = selected 2,653 − 파일럿 100 − 추가 제외 76(파일럿 밖에서 개발 중 개별로 본 함수, `sealed/exclude_confirm.txt`) = 2,477 함수·404 타깃,
    n = 150, 같은 타깃 최대 2, 층 나누기 없음, `sealed/draw_confirm.py` 로 뽑아 봉인한다. 공개는 봉인 파일 해시·모집단 해시·n·cap 이고, 시드는 생성기·하네스 고정 뒤에 공개한다.
    파일럿 타깃의 형제 함수(파일럿과 같은 타깃의 다른 함수)는 빼지 않는다. 대신 확인 묶음 결과를 "파일럿과 같은 타깃 / 다른 타깃" 으로 나눠 함께 낸다(민감도, 검증 세션 제안).
    추가 제외 76 은 확인 묶음에서만 빠진다 — 튜닝 묶음과 생성 전수 점검에는 들어간다. 봉인(2026-12-13, B-2026-12-13-127): `sealed/confirm_v1.json`
    sha256 3f5a66bc93ea19af80eec90889212a51af26a0e94d9c6aabeb959daf00ee2cb6, n 150, 타깃 116, cap 2, 모집단 해시 09f03431…ffbd4. 생성기·하네스 고정 전에는 아무도 열지 않는다.
  - 튜닝 묶음에서 채울 모양(27-45 (나) "덮음 3 미만 모양마다 3 개까지", 정적 전수 조사 full_survey 의 파일럿 덮음 기준, B-2026-12-13-125·130):
    A12_yul_env_global(모집단 13 · 파일럿 1), A15_crypto_precision(76 · 2), A28_memory_copy_key(15 · 1), A34_try_catch(34 · 0), A35_new_contract(28 · 0),
    A36_this_call(7 · 0), B7_external_library(36 · 1). 덮음은 튜닝 묶음이 쌓일 때마다 다시 센다.
- **실패**: 성공률을 시간과 함께 보고한다. 60 초 측정 창을 넘은 회는 검열 자료로 취급한다(30–60 초는 실제 시간이 남으므로 검열 자료가 아니다, B-2026-12-12-64). 공통 성공 집합을 명시한다.
  - 성공 기준(중앙값 30 초)을 넘은 함수는 비교에서 빼지 않고 그 도구의 실패로 센다. 성공률에는 시간 초과 수를 실패 사유 하나로 따로 적는다(IQDebug: 2026-12-12 사용자 결정 "빼면 안되긴 해", 검증 세션 전달, LOG_baseline B-2026-12-12-56. 다른 도구: 기존 `F_TIMEOUT`(B.1)과 같다).
  - 시간 비교(쌍체 비율)는 공통 성공 집합 위에서만 한다. 이때 그 집합 밖으로 나간 함수 수와 도구별 시간 초과 수를 같은 자리에 함께 적는다.
  - 시간 분포 요약에는 30 초를 넘은 함수도 빼지 않는다. 30–60 초는 실제 시간으로, 60 초 이상은 오른쪽 검열값("60 초 이상")으로 둔다. 분위수가 검열값에 걸리면 "60 초 이상" 으로 적는다.
- **기록**: 원시 stdout/stderr, 명령, 버전, 커밋을 전부 보존한다.

## F. 위협 요소

- **측정 범위**: 도구 기능만 비교한다. 사용성과 작업 시간은 측정하지 않으며 주장하지도 않는다.
- **생성기 하한**: 생성물은 최소 구성이다. baseline 에 유리한 편향이므로 그대로 둔다.
- **하네스 자동화**: `A_slot_harness` 의 해결은 도구 기능이 아니다. `A_slot_tool` 과 합산하지 않는다.
- **상태 입력 비교의 양면성**: IQDebug 가 해당 구조를 지원하지 못하면 이 비교는 불리하게 작용한다. 지원 범위를 측정 전에 확정한다.
- **기존 테스트**: 데이터셋에 테스트가 있는 스냅샷이 있다 (`*.t.sol` 50개, `test/` 하위 파일 1,534개, 실행 가능 여부 미확인).
  기존 테스트가 타깃에 닿으면 준비 요구량이 작아진다. 재사용 가능한 타깃 비율을 **민감도 분석**으로 표본 측정한다.
- **W2 의 빠른 재획득**: 소형 Vault 측정값이다. 프로젝트 규모별로 다시 잰다.
- **code override 의미 보존**: 허용 규칙 밖의 조건이 남을 수 있다. S1 에서 재배포 결과와 대조한다.
- **구체 기준값**: 도구 간 EVM 구현 공유 가능성이 있다. 실제 트랜잭션 대조는 S0·S1 에 한정한다.
- **도구 변화**: 전부 active development. 버전·조회일 고정.
- **Windows**: 프로세스 기동 비용이 다르다. 구간별 시간으로 분리 보고한다.
- **추론 지역변수**: SolDB 값은 추정이다. `V_acc` 로 검증한다.
- **표본 대표성**: 감사된 공개 소스 집합으로 한정한다. 프로젝트 쏠림 존재.
- **Hardhat 대표성**: W3a·W3b 가 Hardhat 전체를 대표하지 않는다. 플러그인 디버거는 범위 밖으로 명시.
- **케이스 상태의 도달 가능성 (F-23, 사용자 결정 2026-12-13 "a+b": 설계로 밝히고 위협 요인으로 적는다, LOG_baseline B-2026-12-13-112·114·121)**:
  기준 실행과 세 도구는 케이스 상태를 storage 에 바로 써 넣는다. 그 상태가 어떤 트랜잭션 열로 만들어질 수 있는지는 보지 않는다.
  도구 비교는 같은 가정 위라 공평하지만, 모든 도구가 같은 비도달 가능성을 물려받는다. 이를 숫자로 뒷받침하는 사후 표지를 센다.
  **표지는 판정이 아니다** — 표지가 붙은 함수의 상태가 도달 불가능하다는 증거가 아니라, 의심이 드는 꼴이다.
  - 집계 도구: `harness/f23_markers.py`(기록된 기준 실행 jsonl 과 빌드 폴더 소스만 읽음, anvil·엔진 안 씀). 출력: 표지별 함수 수, 표지가 붙은 함수를
    넣었을 때·뺐을 때의 시간 분포(n·평균·Q1·중앙값·Q3·p90·최댓값·합). 숫자는 (다) 이후 묶음 결과에서 낸다.
  - **M2 큰 고정 상한 루프 소진**: 대상·라이브러리 코드의 for 문 중 머리가 `i = s; i < N; i++`(`<=`, `++i`, `i += 1`, 초기식 생략 = 0, s·N 정수 리터럴) 꼴이라
    최대 반복 수 M = N − s(`<=` 면 +1)가 정해지고 M ≥ 64 이며, 기준 실행의 본문 반복 수 I(본문 첫 문장의 방문 수)가 I ≥ M 인 것.
    예: `ve.merge` 의 `for (uint i = 0; i < 255; ++i)`(주 단위 걷기)가 I = 510(두 번 진입, 매번 255 회)으로 상한까지 돌았다 — 마지막 기록 시각이
    현재보다 255 주 넘게 앞서야 생기는 상태다. 한계: I 는 진입들의 합이라 짧은 진입 여럿이 합쳐 M 을 넘는 경우를 가르지 못한다. 또 리터럴 상한 for 만 본다 —
    storage 값·배열 길이가 상한인 루프가 케이스 값 때문에 길게 도는 경우는 잡지 못한다(b5_ga100c 시험에서 이 꼴 for 10 개, while 3 개).
    M < 64 인 작은 열거 루프(예: 레벨 1–4)는 끝까지 도는 것이 보통의 경로라 표지에서 빼고 `M2_small` 로 따로 센다. 위 꼴이 아닌 for·while 은 수만 남긴다.
  - **M1 은 쓰지 않는다 — 표본 감사로 바꾼다** (**확정**, 사용자 결정 2026-12-13 "나로 하고 싶은데 그래야 어느정도 논리방어가 되지 않을까?", 검증 세션 전달, B-2026-12-13-125).
    폐기한 M1(케이스가 0 을 준 칸 읽기: 대상 storage 읽기 중 케이스 칸이고 그 전에 쓰지 않았고 값이 0, `M1s` = 같은 문장 read-modify-write 제외)은
    시험 집계(b5_ga100c)에서 9 함수 14 읽기가 모두 `_paused`·`blacklisted[..]`·`attachments[..] == 0`·`voted[..]`·집합 소속 검사처럼 0 이 기본이자
    도달 가능한 상태인 플래그·계수여서 정보가 없었다(B-2026-12-13-121). 실제 의심 꼴은 칸 사이의 모순이다(예: ve._mint 케이스의 `idToOwner[10] = 0` 과
    `tokenToOwnerIndex[10] = 30`) — 계약별 불변식이 있어야 보이므로 일반 표지 대신 사람이 판정하는 표본 감사로 잰다. `f23_markers.py` 의 M1 출력은 기록용으로만 남는다.
    M2(큰 고정 상한 루프 소진)와 시간 민감도는 위 정의 그대로 **확정**이다.
  - **표본 감사 실행 조건** (**제안** — 검증 세션 제안, 사용자에게 설명했고 반대는 없었으나 명시 지목은 아님):
    - 표본 출처: 확인 묶음(150) 실행 결과에서 무작위 k = 30(시드 고정). 생성기 고정 뒤 최종판이고 모집단을 대표하기 때문이다. 감사는 확인 묶음 실행 뒤에 한다.
    - 기준표: "도달 가능 / 도달 불가(모순 칸·이유) / 모름" 의 판정 기준을 판정 전에 이 문서에 고정하고 해시를 기록한다. 판정 전에 검증 세션에 보낸다.
    - 판정: baseline 세션이 30 을 판정한다. 검증 세션은 그 판정을 보지 않고 약 10 을 독립 판정해 일치 수를 낸다.
    - 보고: 각 판정의 비율과 Wilson 95 % 구간. "모름" 도 빼지 않고 그대로 보고한다.
    - M2 원인 확인: M2 표지가 붙은 함수(전수·묶음에서 나오는 것)마다 루프를 끝까지 돌게 만든 칸 값이 도달 가능한 상태인지를 같은 기준표로 판정한다
      (예: ve.merge 의 255 주 걷기는 마지막 기록 시각과 현재 시각의 차이에서 온다).

## G. 시작 전에 미리 검증할 항목

- `--override-code`, `hardhat_setCode` 의 연산자·구조 편집 (값 편집만 검증됨)
- immutable 값을 `immutableReferences` 위치에 패치하는 경로 (미시험. 되면 허용 규칙 완화)
- Hardhat `prestateTracer` 의 상태 주입 후 post-state (미시험. diff 응답 자체는 확인)
- 다중 호출 시퀀스 필요 케이스 (`approve` 후 `transferFrom` 처럼 선행 호출이 상태를 만드는 경우. 현재 설계는 상태를 직접 주입)
- 멀티컨트랙트에서 `--with-local-artifacts` 가 모든 주소의 소스를 잇는지
- `cast` stdin 구동의 시간 측정 신뢰도
- Hardhat 3 의 블록 문맥 고정 방법, anvil 의 prevrandao·coinbase 지정 가능 여부
- Hardhat 3 이 데이터셋의 구버전 solc 를 정상 처리하는지
