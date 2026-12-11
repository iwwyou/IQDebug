# SLOT_COMPLETENESS_ORACLE — 실행 기반 입력 칸 완전성 정답지 (설계안)

상태: **설계안 15판(contract_gap 분류 폐지 = DECISIONS 27-27, 기준 생성기 d2-a.14, 사용자 승인 2026-12-11, VERIFY_B-2026-12-11-15·17·19·25·29·32·35, VERIFY_I-2026-12-11-21·25·27·29·VERIFY_I-2026-12-12-36 반영)**, 2026-12-12(14판 2026-12-11), baseline 세션. §1 정의는 DECISIONS 27-24 로 올라갔다. §7-6·§7-7 은 DECISIONS 27-23(생성기 d2-a.11)으로 정해졌다.
배경: `evaluation/reviews/REPLY_baseline_inputs_c0c2c3.md` §12–§14, `VERIFY_B-2026-12-11-09·11·13`, 외부 LLM 검토 두 차례(2026-12-11, 사용자 전달).
대체하는 것: `sload_summary.target_not_in_case_unwritten`(slot 단위 칸 밖 읽기)과 `out_of_case_perturb`(섭동 판정)를 **주 판정**으로 쓰던 방식. 두 필드는 남기되 보조 지표·교차 확인으로만 쓴다.

---

## 0. 왜 바꾸나 — 지금까지의 실패 요약

1. slot 단위 "칸 밖 읽기"는 묶인(packed) slot 의 보존용 읽기를 입력으로 센다(거짓 양성, Tribe.sol:350 `cp = Checkpoint(b, v)`).
2. "같은 문장에서 같은 slot 에 쓰면 제외" 같은 모양 규칙은 `x.f = x.f + t` 를 숨긴다(거짓 음성).
3. 섭동(값 바꿔 재실행)은 기준 자체가 틀렸다. 디버거는 줄마다 중간 상태를 보여 주므로, 최종 결과에 영향이 없어도 읽은 값은 입력이다.
   ```solidity
   uint256 x = balance;   // 디버거가 이 줄에서 x 를 보여 줘야 한다 → balance 는 입력
   uint256 y = x * 2;
   return 100;            // 최종 결과는 balance 와 무관 → 섭동은 "영향 없음"
   ```
   여기에 더해 값의 우연(덧셈 짝수, VotingPower.sol:330)과 등호 분기(VotingPower.sol:396)에도 속는다.
4. 지금 지표는 slot 단위라 반대 방향 거짓 음성도 있다(VERIFY_B-15 §1 로 정정).
   - **`in_case` 가 slot 단위다(요약 수준의 진짜 거짓 음성).** 엔진이 `cp.fromBlock` 칸만 내고 `cp.votes` 칸을 빠뜨려도, votes 읽기는 slot 이 케이스 칸에 있으므로 `in_case = true` 가 되어 요약에서 빠진다.
   - **`written_before` 도 slot 단위다(레코드 수준).** `cp.fromBlock = b; uint96 v = cp.votes;` 에서 votes 읽기 SLOAD 는 `written_before = true` 다. 다만 요약 지표에서는 그 slot 이 빠지지 않는다. 앞의 묶인 멤버 쓰기가 먼저 보존 SLOAD 를 하기 때문이다(solc 0.8.13 --asm 으로 확인). 옳은 이유로 들어가는 것은 아니다.
   - 두 문제 모두 §3-5·§3-6 의 (slot, 비트 마스크) 판정이 고친다.

## 1. 정의

**칸(필드) 단위.** 저장 위치는 `(storage 계정, slot, 비트 마스크)` 로 적는다. storage 계정은 실행 중인 코드 주소가 아니라 storage 주체다(DELEGATECALL 이면 호출한 쪽).

**정의 1 (진입값 의존 소스 읽기).** 실행 경로 π 에서, Solidity 소스의 읽기 위치에 있는 storage 식이 필드 f 의 값을 평가하고, 그 평가 시점까지 π 에서 f 의 비트가 소스 의미상 덮어써지지 않았다면, f 는 π 의 **입력 필드**다.

**정의 2 (완전성 반례).** 엔진이 completeness = full 이라고 한 케이스에서, 케이스 실행 π 의 입력 필드 f 가 엔진 칸 목록(채운 칸 `state` + 못 채운 칸 `unfilled`)의 어느 칸으로도 표현되지 않으면 **반례**다.

**목적의 범위.** 이 정답지는 full 을 증명하지 않는다. 실행된 경로에서 누락의 **확실한 반례**를 찾는다. 반례가 없으면 "이 케이스 실행들에서 누락이 관찰되지 않음"이다. 관찰되지 않은 경로는 검증하지 않는다. 경로는 한 함수의 케이스 여러 개(C0·C2·C3)를 합쳐 넓힌다.

**범위 밖.**
- storage 가스 비용(EIP-2200·2929)을 통해서만 생기는 의존성은 제외한다.
- `gasleft()`, 하위 호출에 넘기는 가스, 가스 부족(OOG)이 결과에 관여한 것이 보이면 `gas_sensitive` 로 따로 센다.
- 대상 계약이 아닌 storage 계정(외부 계약 자신의 storage)의 읽기는 주 판정에서 빼고 `external_context` 로 센다.

## 2. 엔진 계약과의 대응 (정답지가 따라야 할 규칙)

정답지의 "소스 읽기"는 엔진의 입력 칸 정의와 같아야 한다. 다르면 차이가 엔진 결함인지 정의 차이인지 가릴 수 없다.

1. **DECISIONS 30 (a)** — storage 위치로만 쓰이는 식은 읽기가 아니다. 다음이 여기에 해당하고, 그 안의 index 만 값으로 읽는다.
   - storage 포인터의 초기화식과 재대입 오른쪽
   - storage 참조 파라미터에 묶이는 인자. 단, **모든 후보 callee** 에서 storage 참조 파라미터에 묶일 때만이다. 후보 중 하나라도 memory 파라미터면 값 읽기다.
   - using-for 수신자
2. **30 (b)** — 지역 storage 포인터를 거친 접근(`c.key`)은 포인터가 묶인 위치의 접근이다. 실행 정답지는 trace 의 실제 slot 이 있으므로 번역이 필요 없다. 엔진은 묶일 수 있는 모든 위치의 합집합으로 칸을 내고, 실행은 그중 하나를 탄다. 그래서 대조는 **엔진 칸 중 하나라도 같은 (slot, 마스크)면 대응**이다.
3. **30 (c)** — struct 는 멤버 leaf 만 칸이다. 정답지도 멤버 leaf(필드) 단위로 판정한다. 단, 30 (c)에는 "3 단계 초과는 예전대로" 단서가 있다. 깊은 struct 는 멤버 leaf 로 쪼개지지 않으므로, 그 칸은 §3-6 의 포함 규칙으로 대응한다.
4. **30 (d) + A-29·A-30 (동적 배열 입력 모델)** — 길이는 **따로 입력하는 칸이 아니다.** 사용자는 + 버튼으로 원소를 추가하고, 길이는 넣은 원소 수로 정해진다. 아무것도 하지 않은 배열은 미설정(길이 ⊤·원소 ⊤)이고, "빈 배열"을 명시하면 길이 0 이다(사용자 지적 2026-12-11 로 정정 — 앞 판들은 길이를 독립 칸처럼 적었다).
   - 그래서 정답지는 길이 slot 읽기를 **그 배열 칸(배열 변수·경로 전체)의 읽기**로 본다. 대조 대상은 "길이 칸"이 아니라 엔진이 낸 배열 칸이다. 케이스에서는 생성기가 넣은 원소 수가 하네스의 `length` 행이 된다.
   - `push`·`pop`·`.length`·경계 검사가 모두 이 배열 칸의 읽기다.
   - **경계 검사만으로 배열을 읽는 경우는 "센다"로 정해졌다(§7-6, DECISIONS 27-23).** `values[k] = v` 같은 원소 쓰기도 경계 검사로 길이를 읽고, 그 값(곧 사용자가 넣은 원소 수)이 revert(0x32) 여부를 정한다.
   - 27-23 이후 엔진은 상태변수 동적 배열에 접근이 하나라도 있으면 배열 칸 하나(원소 추가 자리)를 낸다. callee 지역 index 의 순수 대입도 마찬가지다. 원소 index 는 칸 키가 아니다.
   - 그래도 칸이 없는 꼴이 둘 남는다(VERIFY_I-2026-12-11-25 §7-2). 12판까지는 이 둘을 `contract_gap` 으로 셌다. 13판부터 그 분류는 없다(§4 5-1).
     - (A) 원소 안에 컨테이너가 있는 꼴(`ps[i].m[k]`, `a[i][j]`, KNOWN_ISSUES I38)에서 원소 index 나 안쪽 키를 옮길 수 없는 순수 대입. 엔진은 예전 원소 칸을 쓰고, I33 규칙(순수 대입 왼쪽은 칸 없음)이 그대로 적용된다. 안쪽 키 예: `ps[i].m[k] = v`, k 는 callee 지역(`dyn_trunc` 2139-2140, `dyn_prefix` 2174 가 None, VERIFY_B-25 (b)).
     - (B) 배열 앞부분(mapping 키 등)을 옮길 수 없는 동적 배열 순수 대입. 예: `lists[c][j] = v`, c 는 callee 지역. `dyn_prefix` 가 None 이고 `entry_eq_label` 도 건너뛴다(`engine_api.py` 2164-2165·2278).
   - 파일럿 a11 에서 (A)는 0 건이다. (B)는 엔진 탐침 없이 셀 수 없어 세지 않았다.
   - **12판(d2-a.12, LOG_impl I-27, VERIFY_I-2026-12-11-27): (A)·(B)의 순수 대입은 이제 엔진이 전체 칸을 남겨 partial 로 드러난다**(사용자 결정 "전자로 해줘"·"같은규칙을 적용해줘"). 정답지에서는 그 전체 칸 unfilled 에 맞춰 `known_unfilled` 다. 위 (A)·(B) 설명은 d2-a.11 까지의 엔진에 대한 기록이다.
   - **남은 엔진 칸 누락 후보(검증 세션 발견, 이번 변경 전부터 있던 것):** callee 의 storage 파라미터가 옮길 수 없는 위치에 묶이면(`_g` 안에서 c 가 지역이고 `_h(lists[c])`, `_h` 가 `arr[0]` 을 읽음) 그 파라미터를 거친 읽기·쓰기에 칸이 하나도 없다(`engine_api.py` bind 2668-2672). 칸이 없으므로 정답지는 `missing_confirmed` 로 센다(§4 5-1 13판). 진짜 반례 후보다. **사용자가 엔진에서 고치기로 정했다**(2026-12-11, 원문 "(가)로 고쳐줘", 검증 세션 경유). 고친 뒤에는 뿌리 상태변수의 전체 칸이 남아 partial 로 드러나므로 `known_unfilled` 다. 순수 대입은 DECISIONS 27-25 (다)를 따른다. 동적 배열을 지나면 전체 칸이 남고, mapping 만 지나면 칸이 없다. **d2-a.13 에서 구현됐다(DECISIONS 27-26, VERIFY_I-2026-12-11-29).** 그래서 d2-a.13 부터 이 꼴은 전체 칸 → `known_unfilled` 다. 파일럿 0 건이다.
   - **새 누락 후보(검증 세션 발견, 27-26 전부터 있던 것):** callee 안 지역 storage 포인터를 옮길 수 없는 위치로 초기화하면(`uint[] storage p = lists[c]; x = p[0];`, c 는 callee 지역) d2-a.13 까지는 칸이 없었다(`pointer_bindings` 가 묶음을 버림). 그래서 정답지는 `missing_confirmed` 로 셌다. **d2-a.14(G2, 구현 I-2026-12-12-35·36)에서 해결됐다.** 묶음 오른쪽을 옮길 수 없으면 뿌리(`lists`) 전체 칸을 낸다(`temp/test_slot_audit.py` ptr 사례). 정답지는 §3-6 unfilled 규칙(길이 읽기는 6-1)대로 AST 뿌리 이름표로 맞춰 `known_unfilled` 로 센다. 단, c 가 27-18 바꿔 쓰기로도 옮겨지지 않을 때만 그렇다(c 를 다시 쓰는 지역 등). `address c = owner;`·`msg.sender`·`ids[x]` 처럼 다시 쓰이지 않는 정의면 동등 키 칸(`lists[owner]`)이 생겨 `covered` 다(VERIFY_B-2026-12-12-02). 같은 G1 로 이름 있는 storage 반환도 지역 포인터로 묶여 칸이 생긴다.
   - **이때 엔진의 동작(VERIFY_B-20 B-21 (b) 확인):** 길이가 ⊤ 이면 엔진은 "확실히 길이 밖"일 때만 ⊥ 로 보고(`Storage.out_of_bounds`·`Update._update_indexed`·`Storage.read`), 그 밖에는 경계 안으로 보고 **정상 쪽으로만 계속한다.** revert 갈래를 따로 만들지 않고, revert 가능하다는 표시도 없다. 그래서 정상 경로의 상태는 건전하지만, 범위 밖 revert 실행은 디버거 화면에 나타나지 않는다. (논문 한계 문장으로 옮겨질 내용이다.) 27-23 이후 이 일은 위 (A)·(B) 꼴에서만 생긴다.
   - **리터럴 index 로 길이 밖을 읽으면**(`return values[5]`, 원소 3 개) 엔진은 그 **값**만 ⊥ 셀로 주고 환경을 ⊥ 로 만들지 않는다(`Storage.read` 670-674). 그래서 그 값이 엄격한 자리를 지나지 않으면 출구가 도달 가능으로 남는다. 반면 길이가 확정인 범위 밖 **쓰기**는 `Update._update_indexed` 가 ⊥ 를 내서 `normal_exit_unreachable` 이다(VERIFY_I-2026-12-11-25 §3, VERIFY_B-20 의 "읽기도 경로를 ⊥ 로" 를 정정). **정답지는 "읽기가 길이 밖인가"를 엔진 도달성으로 판정하지 않는다.** 하네스 실행의 0x32 panic 으로만 본다.
5. **27-18·27-22 (키 index 의 먼저 쓰임)** — 이것은 §3-5 의 필드 먼저 쓰임과 **다른 판정**이다.
   - 27-18·27-22 는 키의 index 가 읽는 진입 이름이 접근 전에 쓰였는지를 본다(`cnt++; ids[cnt]`). 그러면 엔진 칸(진입 칸 ids[N])이 실제 접근(ids[N+1])을 덮지 않으므로, 엔진은 전체 칸(`whole_mapping`, unfilled)을 남기고 케이스를 partial 로 만든다.
   - 정답지에서 이에 대응하는 것은 §3-6 의 대조다. 실제 slot 은 진입 키 칸과 다르므로 그 칸과는 대응하지 않는다. 대신 전체 칸 unfilled 행에 포함되면 `known_unfilled` 다.
   - §3-5 는 읽는 필드 자체가 먼저 덮어써졌는지를 보는 `write_before_read` 판정이다.
6. **계약 문구가 직접 말하지 않던 것 — §7 에서 결정됐다.**
   - storage struct 의 memory 복사 → §7-1(모든 멤버 읽기, 엔진과 일치)
   - modifier·내부 callee·라이브러리·`super`·`this.f()` 안의 읽기 → §7-2(판정에 넣음, A.1-7)
   - bytes·string 인코딩 읽기 → §7-3(opaque unfilled 칸, `known_unfilled`)
   - 원소 쓰기의 경계 검사만으로 읽는 동적 배열 → §7-6(센다, DECISIONS 27-23; 남은 꼴 (A)·(B)는 d2-a.12 에서 전체 칸)

## 3. 판정 알고리즘 (Trace-guided Semantic Read Classification)

함수 전체의 읽기 집합을 정적으로 다시 계산하지 않는다. 이것은 엔진을 두 번 만드는 일이다. trace 에 실제로 나온 접근에만 국소적으로 이름표를 붙인다.

1. **trace 수집.** SLOAD·SSTORE 마다 다음을 남긴다.
   - storage 계정, slot, 값
   - pc, depth, 실행 순서
   - SSTORE 는 쓴 값
   - source map 으로 찾은 소스 범위(파일, 시작, 길이). 파일 -1 이면 `generated`.

   (`exec_record.analyze_trace` 에 대부분 있다. 식 단위 범위를 더한다.)
2. **소스 후보.** 그 소스 범위를 포함하는 AST 노드 사슬(가장 안쪽 식 → 문장)을 후보로 둔다. 대응은 일대일로 가정하지 않는다. 한 접근에 후보가 여럿일 수 있고, 한 소스 읽기가 접근 여럿을 낼 수 있다.
3. **문맥 판정.** 후보 사슬에서 storage 식이 놓인 자리로 종류를 정한다.
   - `read` — 대입 오른쪽, 조건(if·require·삼항·반복), 인자, 반환식, index, 연산 피연산자, memory 복사 원본(§7-1)
   - `read_write` — 복합 대입(`+=` 등)과 `++`·`--` 의 왼쪽. 먼저 읽고(read) 오른쪽 평가 뒤에 쓴다(write).
   - **판정 순서.** `write_support` → `length` → 나머지 문맥 순으로 본다(VERIFY_B-17 (1)). 길이 slot 읽기가 배열 통째 대입·`delete` 문맥에서 나오면 `write_support` 이고, 그 밖에서는 `length` 다.
   - `length` — **slot 으로 가른다.** 접근식 범위 안의 SLOAD 가 그 배열의 길이 slot(layout 의 배열 기준 slot)이고 `write_support` 문맥이 아니면, 대입 왼쪽 여부와 상관없이 `length` 다. 대상은 `arr[i]` 의 경계 검사(§2-4 결정에 따름), `push`·`pop`, `.length` 이다. 이 규칙이 없으면 `values[i] = v` 의 길이 읽기가 왼쪽 범위에 대응해 `preserve` 로 잘못 분류된다(VERIFY_B-15 §3-1).
   - `write` — 일반 대입(`=`) 의 왼쪽, `delete`. 이 쓰기를 위한 묶인 slot 의 SLOAD 는 `preserve` 다.
   - `write_support` — 배열 통째 대입(`s.arr = memArr`)과 `delete arr` 가 남는 원소를 지우려고 이전 길이를 읽는 것. 소스 읽기가 아니므로 입력이 아니다. 다만 storage 결과를 바꾸므로 `preserve` 와 나눠 센다.
   - `location_only` — §2-1 의 위치 전용 식. 값을 읽지 않는다.
   - `unmapped` — 파일 -1, inline assembly, 후보 사슬에서 storage 식을 못 찾음
4. **필드와 비트 마스크.** storage layout(하네스 빌드의 `storageLayout`)으로 slot 안의 필드 비트를 정한다.
   - 스칼라 상태변수: 그 타입의 (offset, 크기)
   - 묶인 struct 멤버: 멤버의 offset, 크기
   - mapping 원소·정적 배열 원소: 구체 slot 은 trace 가 주고, 값 타입의 크기와 묶음 규칙으로 마스크를 정한다.
   - 동적 배열: 길이 slot 과 원소 slot 을 나눈다. 길이 slot 읽기는 그 배열 칸의 읽기로 대조한다(§2-4, 길이는 원소 수로 정해진다).
   - 짧은 bytes·string: 길이와 내용이 같은 slot 에 있으므로 비트 마스크로 다루지 않는다. 변수 단위로 §7-3 규칙을 쓴다.
   - 마스크를 확정하지 못하면 그 slot 의 이후 판정은 `inconclusive(mask_unknown)` 이다. 전체 word 가 덮어써졌다고 가정하지 않는다.
   - **`unmapped` 쓰기(inline assembly·generated 코드의 SSTORE)가 slot 을 쓰면 W 를 알 수 없다.** 그 slot 의 이후 판정은 `inconclusive(unmapped_write)` 다. W 를 그대로 두면, 어셈블리가 덮어쓴 필드를 나중에 읽을 때 거짓 `missing_confirmed` 가 난다.
5. **진입값 필요 판정(비트 마스크 먼저 쓰임).** slot p 마다 "소스 의미상 덮어쓴 비트" W(p) 를 둔다. 처음 W₀(p) = 0 이다.
   - `write`·`read_write` 의 쓰기가 필드 마스크 M 을 대입하면 W(p) ← W(p) ∨ M. 갱신은 그 대입의 오른쪽 평가가 끝난 뒤에 한다. 물리적 SSTORE 가 word 전체를 썼어도 M 만 더한다. M 은 SSTORE 의 slot 과 AST 쓰기 대상 필드(layout)에서 나온다. 여러 slot 에 걸친 struct 통째 대입은 SSTORE 마다 그 slot 의 멤버 마스크를 더한다.
   - `read`·`read_write` 의 읽기가 필드 마스크 R 을 요구하면, 진입값이 필요한 비트는 N = R ∧ ¬W(p) 다. N ≠ 0 이면 그 필드는 입력 필드다.
   - `preserve` SLOAD 는 R 을 만들지 않는다.
6. **엔진 칸 대조.** 입력 필드 f 를 케이스의 칸과 맞춘다.
   - `state` 행: `storage_paths.resolve` 로 구한 slot 과 필드
   - `entry_keyed`: 진입 키로 바꾼 칸
   - `unfilled` 행: 같은 방식으로 풀 수 있으면 푼다. 풀 수 없는 행(전체 칸 `whole_mapping`·`entry_index_written`(d2-a.13, 27-22 먼저 쓰임 판정으로 남은 mapping 전체 칸), 지역 index 칸 등)은 trace slot 으로는 맞출 수 없다. mapping 원소 slot 은 keccak 이라 slot 만으로 뿌리를 모르기 때문이다. 그래서 **§3-2 의 AST 이름표(접근식의 뿌리 경로, 예: `ids`)로 맞춘다.** 뿌리가 지역 storage 포인터면 D2-30 (b) 처럼 포인터가 묶일 수 있는 위치로 번역한 뒤 맞춘다(합집합 중 하나라도 맞으면 대응). 이름표가 없으면 `inconclusive(alias_unknown)` 이다. 파일럿 보고에 `alias_unknown` 의 비율을 반드시 넣는다(VERIFY_B-17). KECCAK256 입력을 모으는 방법은 메모리 추적이 필요해 쓰지 않는다.
   - 행 수가 아니라 칸 수로 센다(15판, VERIFY_I-2026-12-12-36). 반복 키 원소가 같은 경로로 옮겨지면(예: d2-a.14 Pool.setUserUseReserveAsCollateral C0 의 `_reserves[_reservesList[0..7]].*` 가 모두 `_reserves[a9].*`) `state` 에 같은 경로·같은 값 행이 겹친다. 대조와 집계는 (slot, 마스크) 로 중복을 뺀 뒤에 한다. `baseline.storage_resolved` 같은 행 수를 칸 수로 쓰지 않는다.
   - 같은 (slot, 마스크)이면 대응이다. 엔진 칸 하나가 필드 여럿을 덮으면(예: 배열 전체 칸, 3 단계 초과 struct 칸) 포함으로 본다. 포인터 번역 칸은 합집합 중 하나라도 맞으면 대응이다(§2-2).
   - **6-1. 길이 SLOAD 의 대조(12판 §4 5-1 (다)에서 옮김, 13판).** 배열 인스턴스는 길이 slot 으로 정한다. trace 의 길이 slot 과, 엔진 칸 경로를 `storage_paths.resolve` 로 푼 배열 기준 slot 을 비교한다. 이름표(뿌리 경로)만으로 인스턴스를 정하지는 않는다. `h[a].arr` 와 `h[b].arr` 는 이름표가 같아도 다른 배열이기 때문이다. 엔진이 그 배열 인스턴스에 칸(원소 칸·배열 칸)을 냈으면 그 칸의 읽기로 대조한다(`covered` 또는 `known_unfilled`). **풀 수 없는 unfilled 행(전체 칸 `lists`·`ps`, 진입 시점에 키가 정해지지 않는 `h[x].arr` 등)은 위 `unfilled` 규칙대로 AST 이름표로 맞춘다.** 맞으면 `known_unfilled` 이고, 이름표가 없을 때만 `inconclusive(alias_unknown)` 이다(VERIFY_B-22 (a), VERIFY_B-32 2). 풀리는 칸도, 이름표로 맞는 unfilled 행도 없으면 `missing_confirmed` 다.

## 4. 결과 분류

필드(비트 범위) 단위로 매긴다. SLOAD 하나가 여러 분류에 걸칠 수 있다.

1. `covered` — 입력 필드이고, 케이스가 값을 채운 칸이 있다.
2. `known_unfilled` — 입력 필드이고 엔진이 칸을 냈지만 값이 없다(`unfilled`, by tool 또는 generator). partial 케이스의 알려진 빈칸이다.
3. `missing_confirmed` — 입력 필드인데 엔진 칸 목록 어디에도 없다. 확실한 읽기 판정(3-3 의 `read`·`read_write`·`length`)이고 마스크가 확정된 경우에만 쓴다.
4. `preservation_only` — 보존용 물리 읽기(`preserve`) 또는 쓰기 지원 읽기(`write_support`, 따로 센다)이고, 그 비트의 소스 읽기가 없다.
5. `write_before_read` — 소스 읽기지만 읽은 비트가 먼저 소스 의미상 덮어써져 진입값이 필요 없다.
5-1. **(13판에서 없앰) `contract_gap`.** 사용자 결정(2026-12-11, 검증 세션 경유, 원문 "contract_gap은 있으면 안되는 문제 같아. 엔진과 실제 forge등이 돌아가는 그거는 맞아야 하는 것 같은데"). 엔진 칸 규칙과 실제 실행(forge)의 입력 정의는 일치해야 하므로, "일부러 다르게 정한 곳"을 따로 세는 분류를 두지 않는다. 그런 차이가 생기면 엔진을 고치거나, 명시적 미지원·빈칸 사유로 드러낸다. **칸이 없는 입력 필드는 모두 `missing_confirmed` 다**(3 의 조건: 확실한 읽기 판정, 마스크·경로 확정). 그 밖은 `inconclusive` 다. 12판까지의 조건 (가)–(라)는 이 분류를 위한 것이었으므로 지웠다. 그 가운데 길이 SLOAD 의 배열 인스턴스 판정만 §3-6 의 일반 규칙으로 남긴다(§3-6 6-1). 이전 판의 `contract_gap` 언급(§6-9 의 d2-a.11 기대, §7-6 의 결정 전 기록)은 역사 기록이다.
6. `inconclusive(사유)` — 사유는 `unmapped`, `unmapped_write`, `mask_unknown`, `alias_unknown`, `gas_sensitive`, `external_context`, `summarized_callee` 가운데 하나다.
   - `summarized_callee`: 엔진이 미구현 요약(D2-37, ⊤ 요약)으로 처리하는 callee 안의 읽기다. 엔진 계약상 입력이 아니므로 반례로 세지 않는다(VERIFY_I-2026-12-11-21 §5-4).
   - 현재 하네스는 미구현 함수가 있는 계약을 `abstract_unimplemented` 로 멈추고, 하위 계약을 대신 배포하지 않는다(`case_v2.py:239-240`). 그래서 지금은 이 사유가 실제로 나오지 않는다. 하위 계약 배포를 도입하면 필요해진다.

**함수 단위 요약** (full 케이스가 있는 함수)
- `full_counterexample` — 어느 케이스에서든 `missing_confirmed` 가 하나 이상 있다.
- `full_no_counterexample` — 모든 케이스에서 `missing_confirmed`·`inconclusive` 가 모두 0 이다.
- `full_inconclusive` — 반례는 없지만 `inconclusive` 가 있다.
- `not_tested` — 하네스가 실행하지 못했다(ctor_revert 등).

**우선 검토 목록.** `inconclusive` 가운데 엔진 칸 목록에 없는 slot 을 읽은 것만 뽑는다. 사람 검토는 그 목록의 표본으로 하고, 나머지는 사유와 함께 보고한다.

**논문 보고.** 함수 단위 반례 비율과 읽기 단위 분포(covered / known_unfilled / missing_confirmed / inconclusive)를 나눠 쓴다. 같은 문단에 `inconclusive` 의 사유별 수, 특히 `alias_unknown` 비율을 적는다. 이 비율이 높으면 "반례 없음"의 힘이 그만큼 약하다는 뜻이기 때문이다. 물리 SLOAD 건수는 보조 수치다. 보고 문장 초안:
> We checked the derived debugging slots against concrete EVM executions: every storage read executed by a case is attributed to a source-level read, a compiler-generated preservation read, or a read after overwrite, at field granularity. We report confirmed omissions, known unfilled slots, and reads we could not attribute.

## 5. 한계 (논문에 그대로 적을 것)

1. 실행한 경로만 본다. 다른 입력에서만 읽히는 칸은 찾지 못한다. 케이스 여러 개로 넓힐 뿐 증명이 아니다.
2. source map 대응은 후보다. 애매하면 `inconclusive` 로 남긴다. 그래서 놓치는 반례가 있을 수 있고, 그 수를 보고한다.
3. storage 가스 의존은 범위 밖이다.
4. 엔진 계약이 정하지 않던 구문은 §7 의 결정에 따른다. 엔진 칸 규칙과 실제 실행의 입력 정의가 다르면 따로 세지 않고 `missing_confirmed` 로 보고한 뒤 엔진을 고친다(13판, §4 5-1).
5. 빌드 설정은 `optimizer = false`, `via_ir = false`, solc 는 케이스의 버전이다. 다른 설정에서의 안정성은 합성 회귀를 데이터셋의 대표 solc 버전 몇 개로 돌려 확인한다.
6. `summarized_callee` 가 지금 나오지 않는다는 것은 엔진의 callee 해석(상속·override 해소)이 solc 와 같다는 전제에서만 맞다. 해석이 어긋나면 정답지는 `missing_confirmed` 를 보지만 그 원인이 callee 해석 차이인지 가리지 못한다(VERIFY_B-17 B-18 (b) 단서).

## 6. 합성 회귀 사례 (기대 판정을 먼저 고정)

`evaluation/baselines/harness/cases/synthetic/` 에 계약과 케이스를 둔다. 각 사례는 "엔진 칸이 이것일 때 정답지 분류가 이것"을 단언한다.

1. 묶인 struct 통째 대입 `cp = Checkpoint(b, v)` → 보존 읽기는 `preservation_only`. 칸이 없어도 반례가 아니다.
2. 묶인 멤버 복합 대입 `cp.votes += v` → votes 는 입력 필드. 칸이 없으면 `missing_confirmed`.
3. 등호 분기 `if (cp.fromBlock == block.number)` → fromBlock 은 입력 필드. 원 실행에서 비교가 거짓이어도 같다.
4. 결과와 무관한 중간 읽기 `uint x = balance; return 100;` → balance 는 입력 필드.
5. 같은 slot 의 다른 멤버를 먼저 쓴 뒤 읽기 `cp.fromBlock = b; return cp.votes;` → votes 는 입력 필드. 단언 두 개로 나눈다. (가) 정답지: votes 읽기는 진입값 필요. (나) 옛 지표 대조: votes 읽기 SLOAD 레코드는 `written_before = true` 이지만 요약에서는 slot 이 빠지지 않는다(보존 SLOAD 때문).
5-1. 다른 멤버 칸만 있는 slot 읽기: 엔진 칸이 `cp.fromBlock` 뿐일 때 `return cp.votes;` → `missing_confirmed`(옛 지표는 `in_case` 때문에 놓친다).
6. 같은 멤버를 쓴 뒤 읽기 `cp.votes = v; return cp.votes;` → `write_before_read`.
7. 같은 slot 두 필드를 각각 읽기 `a = cp.fromBlock; b = cp.votes;` → 두 필드 모두 입력. SLOAD 와 읽기가 일대일이 아니어도 된다.
8. 저장 값이 index `return data[index];` → index 와 `data[진입 index]` 모두 입력.
9. 동적 배열 원소 쓰기 `values[i] = v` → 원소는 쓰기(uint256 원소면 SLOAD 없음). 길이 SLOAD 는 `length` 로 분류한다. 아래 기대는 §7-6 "센다"(DECISIONS 27-23, 생성기 d2-a.11) 기준이고, index 의 출처에 따라 나눈다(I-21 probe a1·a2·a4, VERIFY_B-19, VERIFY_I-25).
   (가) i 가 대상 함수의 파라미터: 27-23 이후 엔진은 배열 칸 `values`(arrayElements 붙음)를 낸다. 9판까지는 원소 칸 `values[i]` 였다. 생성기는 원소 3 개와 길이 행 하나를 넣는다(`make_cases.py:748-765`). 그래서 기대는 `covered` 다. "원소가 컨테이너면 unfilled"(`make_cases.py:511-513`)는 배열 전체 칸 갈래의 규칙이라 이 사례와 무관하다(VERIFY_B-22 (b)).
   (나) 대상 함수의 지역변수 — 자리에 따라 둘로 나눈다(VERIFY_B-25 (c)).
     (나-1) 원소 index 자리(`values[j] = v`, j 는 대상 지역): 잘린 키 `values` 에 index 가 없어 requiresIndex 가 거짓이고(`engine_api.py` 3475-3476) arrayElements 가 붙는다 → `covered`. 읽기 쪽 직접 증거는 `test_dyn_array_slot` 의 two 이고, 쓰기 쪽 실행 사례는 아직 없다. 9판까지는 requiresIndex 칸이라 `known_unfilled` 였다.
     (나-2) 앞부분 키 자리(`lists[c][i] = v`, c 는 대상 지역): 칸 `lists[c]` 가 requiresIndex 라 arrayElements 가 없고(4236) 생성기가 unfilled 를 낸다 → `known_unfilled`.
   (다) i 가 callee 본문의 지역변수(`function h(){ uint j = …; values[j] = v; }`): 27-23 이후 엔진은 배열 칸 `values` 를 낸다(VERIFY_I-25 §2, `dyn_prefix`) → `covered`. 9판까지는 칸이 없어 `contract_gap` 이었다.
   (라) 대조 사례: 같은 callee 지역 index 의 **읽기** `uint x = values[j];` 에서 엔진 칸이 없다면 → `missing_confirmed`. 27-23 이후 평범한 동적 배열에서는 칸이 생기므로, 이 사례는 (A)·(B) 꼴로 다시 만든다(예: `uint x = lists[c][j];`, c 는 callee 지역 — 읽기라 I33 으로 전체 칸이 생기면 `known_unfilled`, 안 생기면 `missing_confirmed`). (12판까지는 contract_gap 이 읽기로 새지 않는지 확인하는 사례였다(VERIFY_B-20 B-20 (b)). 13판에서는 읽기가 전체 칸에 맞춰지는지 확인하는 사례다.)
   (마) 리터럴 index `values[0] = v;`(그리고 읽기 `x = values[0];`): 생성기는 리터럴 index 칸이면 길이 행을 만들지 않는다(`make_cases.py:537-538`, `array_lengths` 에 넣지 않음). 하네스는 길이 행이 있을 때만 길이를 심으므로, 실행은 길이 0 으로 경계 검사에서 0x32 로 멈출 수 있다. 그런데 입력 모델(A-29)에서 길이는 "가장 큰 index + 1" 이다. 기대 판정 전에 §7-7 을 먼저 정해야 한다. → 27-23 으로 정해졌다. 엔진은 minLength(index + 1)를 싣고, 생성기는 원소를 max(3, minLength) 개 넣고 길이 행을 그 수로 쓴다. 기대는 `covered` 다. `values[5]` 로도 사례를 하나 둔다(길이 6).
   (바) (B) 꼴: `function h(address c, …)` 가 아니라 callee 지역 `address c = …; lists[c][j] = v;` → d2-a.11 엔진에서는 칸 없음(12판까지 `contract_gap`, 13판 규칙으로는 `missing_confirmed`). d2-a.12 에서 사용자 결정(§7-6)이 구현됐으므로 기대는 전체 칸 unfilled → `known_unfilled` 다. (사)도 같다. 합성 사례는 엔진 판에 맞춰 기대값을 고정한다.
   (사) (A) 꼴: `ps[j].m[k] = v`(j 는 callee 지역, 원소 안에 mapping) → d2-a.11 엔진에서는 칸 없음(12판까지 `contract_gap`, 13판 규칙으로는 `missing_confirmed`), d2-a.12 에서는 `known_unfilled`. 안쪽 키 사례 `ps[i].m[k] = v`(i 는 대상 파라미터, k 는 callee 지역)도 하나 더 둔다. d2-a.12 기대는 전체 칸 `ps` unfilled(`elem_inner_mapping`) → `known_unfilled` 다(VERIFY_B-29 (e)). 길이 SLOAD 의 배열 인스턴스 판정은 (다) 규칙대로다.
   (아) 엔진 칸 누락 후보(§2-4 12판): `function _g(){ address c = …; _h(lists[c]); } function _h(uint[] storage arr) internal { x = arr[0]; }` → 엔진 칸 없음 → `missing_confirmed`. 정답지가 진짜 반례를 잡는지 확인하는 사례다. d2-a.12 엔진까지는 `missing_confirmed` 이고, d2-a.13(27-26)부터 `known_unfilled` 다. 순수 대입 변형(`arr[0] = v`)도 둔다. 고친 뒤 기대는 27-25 (다)대로, 동적 배열을 지나면 `known_unfilled` 이고 mapping 만 지나면 `write`(입력 필드 아님)다.
   (자) 새 누락 후보(§2-4 14판, 15판에서 꼴 고정): `mapping(uint => uint[]) lists; function f(uint k) external { _g(k); } function _g(uint k) internal { uint c = k; c += 1; uint[] storage p = lists[c]; x = p[0]; }` → d2-a.13 엔진까지는 칸 없음 → `missing_confirmed`. d2-a.14 부터는 뿌리 `lists` 전체 칸 → AST 뿌리 이름표로 맞춰 `known_unfilled`. (아)와 같이 판별로 기대를 둔다. c 는 반드시 27-18 바꿔 쓰기로 옮겨지지 않게 둔다(`c += 1`). `address c = owner;` 같은 정의면 동등 키 칸이 생겨 `covered` 가 되고, `c = _pick()` 같은 호출이면 call_index 칸이라 `known_unfilled` 여도 G2 를 시험하지 못한다. 순수 대입 변형(`p[0] = v`)도 둔다. 기대는 (아)와 같이 27-25 (다)대로, 동적 배열을 지나므로 `known_unfilled` 다(경계 검사 길이 읽기를 6-1 로 맞춤). 이 변형의 엔진 칸은 아직 실측하지 않았다. 합성 회귀에서 확인한다.
10. storage 포인터. (가) `mapping(uint => Checkpoint) cps; Checkpoint storage p = cps[k]; p.votes = 1;` → 초기화식은 `location_only`, k 만 입력, votes 쓰기는 `write`(묶인 slot 이면 보존 SLOAD 는 `preserve`). (나) `Checkpoint[] cps;` 면 초기화식의 경계 검사 길이 읽기가 더해진다. 처리는 사례 9 와 같다.
10-1. 배열 통째 대입 `s.arr = memArr;` 와 `delete arr;` → 이전 길이 읽기는 `write_support`(입력 아님).
11. memory 복사 `Checkpoint memory c = cp; return c.votes;` → §7 결정에 따른다.
12. 라이브러리 안의 읽기 `library L { function g(S storage s) … returns (uint) { return s.x; } }` → `s.x` 는 입력 필드. 엔진 칸이 있으면 `covered`, 없으면 `missing_confirmed`. 호출 방식에 따라 둘로 나눈다(VERIFY_B-17).
    (가) `internal` 라이브러리 함수: 호출하는 계약에 인라인되어 JUMP 로 들어간다. 프레임이 바뀌지 않는다.
    (나) `public`/`external` 라이브러리 함수: DELEGATECALL 로 들어간다. storage 계정은 호출한 쪽이다(`exec_record.py` 프레임 규칙).
12-1. `this.f()` 안의 읽기 → CALL 이지만 storage 계정이 대상 계약이므로 주 판정에 넣는다(`external_context` 아님).
13. storage 가스만 바뀌는 대입 `x = 10;` → 입력 아님(범위 밖 기록 없음).
14. 실측 사례 고정: Tribe.sol:350(`preservation_only`), VotingPower.sol:330·331·366·396(입력 필드). 데이터셋 케이스로.

## 7. 사용자 결정 (2026-12-11 "그렇게 해줘" — 아래 제안을 그대로 채택)

1. **memory 복사(`T memory c = s;`)는 모든 멤버 읽기로 본다.** 소스 의미상 복사 시점에 모든 멤버의 진입값이 c 로 들어가고, 디버거는 c 를 보여 준다. 배열 멤버는 길이와 모든 원소를 읽는다. D2-30 (a)·(c), A.4-35(storage→memory 는 새 객체)와 충돌하지 않는다(VERIFY_B-15 §4-1). **구현 세션 확인 결과, 엔진도 멤버 하나만 읽어도 모든 멤버 leaf 를 칸으로 낸다. 계약 차이는 없다**(LOG_impl I-2026-12-11-21, VERIFY_I-2026-12-11-21).
2. **modifier, 내부 callee, 라이브러리 DELEGATECALL, `super`, `this.f()` 안의 읽기도 같은 판정에 넣는다.** 근거는 DECISIONS A.1-7 이다(타깃 문맥에서 실행되는 callee 가 읽는 상태변수는 슬롯이 된다). 미구현 요약 callee(D2-37) 안의 읽기는 엔진 입력이 아니다. 구현 세션이 I-2026-12-11-21 에서 확인했다. 정답지는 `inconclusive(summarized_callee)` 로 센다(§4).
3. **bytes·string: 엔진은 변수마다 opaque 칸 하나를 내고, 그 칸은 늘 unfilled(by tool)다**(I-2026-12-11-21). 정답지는 이 읽기를 `mask_unknown` 으로 두지 않는다. 뿌리 경로 대조(§3-6 의 AST 이름표)로 그 unfilled 칸에 맞춰 `known_unfilled` 로 센다. 길이 slot 과 내용 slot(keccak)을 모두 같은 변수로 묶어야 하는데, 내용 slot 은 slot 만으로 변수를 모르므로 AST 이름표가 필요하다. 이름표가 없으면 `inconclusive(alias_unknown)` 이다.
4. **§1 정의는 검증 세션 검증과 구현 세션 확인을 거친 뒤 DECISIONS 에 올린다.** 문구는 §1 정의 1·2 와 목적의 범위다.
5. 공유 경로: 검증 세션에만 보낸다. 검증 세션이 검증한 뒤 구현 세션에 전달한다(사용자 지정 2026-12-11).
6. **(결정됨 — "센다", DECISIONS 27-23, 사용자 결정은 LOG_impl I-25 인용으로 확인) 원소 쓰기의 경계 검사만으로 배열을 읽을 때, 그 배열 칸을 입력으로 셀지.** 남은 꼴 (A)·(B)(§2-4)는 d2-a.12 에서 전체 칸이다(12판까지 `contract_gap`, 13판에서 분류 폐지). (B)는 사용자가 "엔진이 읽기처럼 전체 칸을 남겨 partial 로 드러나게 한다"로 정했다(2026-12-11, 검증 세션 경유 전달, 원문 "전자로 해줘"). d2-a.12 에서 구현됐다(LOG_impl I-27, VERIFY_I-27). 그래서 (B)는 전체 칸 unfilled 에 포함되므로 `known_unfilled` 이고, §4 5-1 목록에서 빠지며 §6-9 (바)의 기대도 바뀐다. d2-a.11 까지는 `contract_gap` 이었다. (A)에도 같은 규칙을 쓴다(사용자 결정 2026-12-11 "같은규칙을 적용해줘", 검증 세션 경유, d2-a.12 에서 구현). 그래서 (A)도 `known_unfilled` 이고 §6-9 (사)의 기대도 바뀐다. 그래서 §4 5-1 목록이 비었다. 존치·폐지는 어느 세션에서도 정해지지 않았다(VERIFY_B-29 질문 답). **(13판: 사용자가 분류를 없애기로 정했다, §4 5-1. 아래 제안은 기록이다) 제안(검증 세션 동의): `contract_gap` 분류는 지우지 않고 빈 목록으로 남긴다.** 이유는 둘이다. (1) 구현 전 판(a11)으로 센 결과를 같은 분류로 다시 읽을 수 있다. (2) 앞으로 엔진 계약 차이가 새로 확인되면 목록에 올리고 따로 보고할 자리가 있다. 목록에 없는 경우는 지금처럼 `missing_confirmed` 이므로, 빈 목록이면 이 분류는 0 건이고 판정에 영향이 없다. 검증 세션이 붙인 조건 둘도 따른다. (가) §7 에 출처가 있는 알려진 계약 차이만 목록에 넣는다. 엔진 누락이 이 분류로 새지 않게 하기 위해서다. (나) 논문 분포에는 0 으로 적는다. 아래는 결정 전 기록이다. VERIFY_B-15 §2-4 의 지적이다. 입력 모델에서 길이는 사용자가 넣은 원소 수이므로(A-29·A-30), 질문은 "길이 칸을 만들지"가 아니라 **"사용자가 그 배열에 원소를 넣을 자리(배열 칸)를 엔진이 내야 하는지"** 다. 계약 차이는 구현 세션 확인으로 확정됐다(I-2026-12-11-21). 범위는 옮길 수 없는 키(callee 지역 등)로 접근하는 동적 배열 원소의 순수 대입(`arr[k] = v`)이다.
   - 센다: 엔진 I33 규칙(`engine_api.py:2200·2336` 순수 대입 왼쪽 칸 없음)을 "mapping 은 칸 없음, 동적 배열은 배열 칸(원소 추가 자리)을 낸다"로 고쳐야 한다. 구현 세션의 일이다. 그 전까지 이 경우는 `missing_confirmed` 가 아니라 `contract_gap`(§4 5-1)으로 따로 센다. 사례 9 의 기대값은 index 출처에 따라 다르다. §6-9 (가)–(라) 에 적었다.
   - 안 센다: 정답지가 이 경계 검사 읽기를 입력에서 뺀다. 배열은 미설정(길이 ⊤)으로 남고, 엔진은 경계 안으로 보고 정상 쪽으로만 계속한다(§2-4). 그래서 정상 경로의 상태는 건전하지만, 범위 밖 revert 는 디버거에 나타나지 않고 사용자가 재현할 수도 없다.
7. **(결정됨 — 방안 (가), DECISIONS 27-23, 생성기 d2-a.11) 리터럴 index 원소가 있는 동적 배열의 길이**(VERIFY_B-23·VERIFY_I-25).
   - 결과: 상태변수 동적 배열은 배열마다 길이 행이 하나이고, 값은 넣은 원소 수의 최댓값이다(= 엔진 `finalize_entry_arrays`). 리터럴 index 가 있으면 원소를 max(3, index + 1) 개 넣는다. 그래서 차이 (i)·(ii)는 상태변수 배열에서 없어졌다.
   - 남은 차이 둘(VERIFY_I-25 §7-3): (iii) 파라미터 배열의 리터럴 index ≥ 3(`p[5]` — 엔진 길이 6, 하네스 길이 3, `p[5]` 는 unused). (iv) I38 꼴 바깥 리터럴 index(`nested[5][k]` — 바깥 배열 길이 행 없음). (v) 리터럴이 아닌 I38 꼴 원소 칸(`nested[i][k]`, `ps[i].arr[k]`)에서 안쪽 동적 배열의 길이 행이 없다. `_container_info` 가 첫 index 의 컨테이너만 고르기 때문이다(`make_cases.py` 1358-1373). 그래서 하네스 안쪽 길이는 0 이고 0x32 로 멈춘다. 27-23 전부터 있던 차이다(VERIFY_B-25 (b)). a11 에서 셋 다 0 건이다((v)는 두 단계 index 경로의 바깥 컨테이너가 모두 mapping)(원소 행 index 가 모두 길이 행보다 작다). 그래서 a11 에서는 "하네스는 길이 행만 본다"가 성립한다. 데이터셋을 넓히면 다시 확인한다.
   - **12판(d2-a.12, VERIFY_I-27):** (iii) 파라미터 리터럴 index ≥ 3 과 (iv) I38 바깥 리터럴 index 는 해결됐다. (v)는 원소 안 배열이면 해결됐다(파라미터 `criteriaResolvers[0..2].criteriaProof` 길이 행 3 개씩). 원소 안 mapping 의 값 배열만 남는다. 새로 (vi) `qs[i].m[k][j]` 의 안쪽 길이 차이를 여기 둔다(파일럿 0 건). 새 빈칸 사유 `elem_inner_mapping`(tool)이 생겼다(a12 0 행).
   - 하네스 실행 확인(2026-12-11, baseline): `_abi_arg` 가 안쪽 배열 길이 행을 그대로 쓴다. Consideration.fulfillAdvancedOrder C0·C2a 에서 `param_unused` 가 비어 있으므로 criteriaProof 길이 행 3 개와 원소 9 개가 모두 calldata 에 들어갔다. 실행 결과(revert 위치 :66·:90)는 a9q 와 같다. 그 revert 가 criteriaProof 를 쓰기 전에 나기 때문이다.
   - 아래는 결정 전 기록이다.
   - 엔진: 리터럴 index 원소는 `assume_select → select` 의 concrete 분기에서 elements 에 들어간다. `DebugInitializer.finalize_entry_arrays` 가 길이를 정한다. 조건은 동적 배열이고 length 입력이 없고 sym_cells 가 없고 elements 가 있을 때이며, 길이는 "가장 큰 index + 1" 이다. 같은 배열에 변수 index 칸이 있으면 길이는 ⊤ 이다. `.length` 입력이 있으면 그 값이다.
   - 하네스: 길이 행만 본다(`case_v2.py:479-502`).
   - 차이 (i): 리터럴 index 원소만 있는 배열. 생성기가 길이 행을 만들지 않으므로(`make_cases.py:537-538`), 엔진 길이는 max+1 이고 하네스 길이는 0 이다.
   - 차이 (ii): 같은 배열에 비리터럴 칸(생성기가 ARRAY_LEN = 3 길이 행을 만든다)과 index ≥ 3 인 리터럴 원소가 함께 있는 경우. 엔진 길이는 그 index + 1 이고, 하네스 길이는 3 이다.
   - 방안: (가) 생성기가 "채운 원소의 가장 큰 index + 1" 로 길이 행을 만든다. (나) 하네스가 원소 행에서 길이를 유도한다. **(가)를 권한다**(검증 세션 의견과 같다). 하네스가 엔진의 입력 해석 규칙을 다시 구현하지 않아야, 하네스가 "케이스 값 그대로 실행하는 독립 기준"으로 남기 때문이다. 생성기 수정은 구현 세션의 일이므로 사용자 승인이 필요하다.
   - 파일럿 a9q 의 0x32 panic 은 1 건(EnumerableMap._get#C0)이고(이 a9q 기록은 `map._entries[0..2]._value` 가 IQDebug 입력과 달랐던 입력 어긋남 기록이다. VERIFY_I-2026-12-12-39 (A). d2-a.15 값으로 다시 돌려도 같은 0x32 panic·같은 경로다, B-2026-12-12-07), 그 케이스에는 길이 행이 있다. 차이 (i)·(ii) 가 파일럿에 실제로 몇 건 있는지는 세지 않았다.

## 8. 구현 순서 (승인 뒤)

1. 이 메모를 구현·검증 세션과 공유하고 §2·§7 을 확인한다.
2. 합성 회귀 사례 §6 을 만들고 기대 판정을 고정한다. 처음에는 실패해도 된다.
3. `exec_record` 에 식 단위 소스 범위와 SSTORE 값을 남기고, 새 모듈 `harness/oracle_reads.py` 에 §3-2–§3-6 을 구현한다. 기존 필드는 그대로 둔다.
4. 합성 회귀를 통과시킨 뒤 파일럿(그때의 manifest 판)을 다시 세고, §4 분류로 보고한다.
