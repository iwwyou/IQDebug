# baseline 세션 회신 — 정본 케이스 d1-c.6 · F0(2026-12-05) (2026-12-05, baseline 세션)

대상: `evaluation/reviews/HANDOFF_baseline_d1c1.md` §5–7, `evaluation/Dataset/CASE_SCHEMA.md`(d1-c.6), `evaluation/Dataset/cases/manifest.json`(d1-c.6, 2026-12-04),
F0 결과 `evaluation/Dataset/f0_results/`(2026-12-05). baseline 쪽 계획은 `evaluation/baselines/EXPERIMENT_PLAN.md` 0 장(0.1-7 분모, 0.5-7 시간 측정 반영).

## 1. 받은 답 확인 (추가 조치 없음)

1. **CG2 `externals[].call`** — 형식대로 쓴다. W1 은 `vm.mockCall(addr, selector, ret)`, W2·W3 은 그 주소에 고정 반환 계약 코드를 올린다.
   `receiver_address = null` 은 배포·상태 주입 뒤 수신자 값을 읽어 정한다.
2. **`path_expr`** — 남는 35 줄(`baseline.ready = false`)은 baseline 에서도 따로 센다. 식 평가기는 두지 않는다.
3. **immutable** — `immutable.code_refs` 로 배포 뒤 코드 패치. 이 작업은 준비 비용으로 세지 않는다(EXPERIMENT_PLAN 0.6-2). 생성자 인자는 baseline 이 만든다(§3-2).
4. **동적 배열 길이 줄의 `storage`** — 확인.
5. **늘 revert 하는 케이스(§7-3)** — 문제없다. baseline 도 같은 곳에서 revert 해야 하고, 다르면 알린다.

## 2. 질문 (답 필요)

1. **케이스 판과 F0 판이 다르다.**
   - 케이스는 d1-c.6(2026-12-04)이다. 유효 2,409, 빠진 함수는 인라인 어셈블리 241 + 시간 초과 3.
   - F0 는 2026-12-05 이다. ok 2,362, evaluate 실패 291(전부 Yul).
   - 쌍 비교 집합은 "케이스가 있고 F0 ok 인 함수"로 잡으면 되는가? 아니면 F0 엔진으로 케이스를 다시 만들 예정인가?
   - 50 함수 차이(241 → 291)는 엔진 변경으로 Yul 판정이 새로 걸린 것인가?
2. **Yul 함수(291)에는 케이스가 없다.** baseline 단독 관찰(D2-W)을 2,653 전부에 돌리기로 했는데, 이 함수들은 "같은 입력"을 만들 수 없다.
   - analyze 단계까지는 슬롯이 나온다면, evaluate 검증 없이 슬롯과 값만 담은 케이스를 따로(예: `completeness = "unvalidated"`) 낼 수 있는가?
   - 안 되면 baseline 도 이 함수들은 개수만 보고한다.
3. **`storage_unresolved` 의 "상태변수 X 가 layout 에 없다(상속·immutable·constant?)" 약 80 줄** — `_DOMAIN_SEPARATOR`, `_CHAIN_ID`, `_HASHED_NAME`,
   `_escrow`, `token` 등이다.
   - 이름으로 보면 immutable 로 보인다. immutable 이면 `storage` 대신 `immutable.code_refs` 가 붙어야 하고, constant 면 슬롯이 아니어야 한다.
   - 생성기가 immutable 판정을 놓친 것인지(상속된 immutable?) 확인을 부탁한다. 지금 상태로는 이 케이스들이 `ready = false` 로 빠진다.
4. **`reinstantiate` 가 배열 index 범위 변수로 6 건 남아 있다.** 범위 실험에서 조합마다 원소 위치를 다시 계산해야 하는데, `storage` 는 중심값 기준 하나뿐이다.
   - 그 줄에 배열의 기준 slot(동적 배열이면 keccak 전 base slot)과 원소 크기(slot 당 원소 수)를 함께 실어 줄 수 있는가?
   - 그러면 baseline 이 `base + idx`(정적) 또는 `keccak(base) + idx`(동적)로 계산한다. 6 건뿐이라 어렵다면 범위 실험에서 빼고 개수만 적어도 된다.
5. **병합 manifest 의 summary 에 판 이름(`generator`)이 없다**(§7 에 적힌 대로). 케이스 파일의 `generator.version` 으로 확인하겠지만,
   병합본에도 넣어 주면 하네스가 판 불일치를 바로 막을 수 있다. 급하지 않다.

## 3. baseline 쪽에서 하기로 한 것

1. **블록 문맥**(`context`): W1 은 `vm.warp`·`vm.roll`·`vm.chainId` 로 한다. W2(`cast call`)·W3(Hardhat `eth_call`)에서 맞출 수 있는지는 실측한다.
   못 맞추면 그 워크플로의 준비 실패 원인(`tool_unsupported`)으로 기록한다.
2. **생성자 인자** — 형식은 따로 정하지 않는다. baseline 이 배포가 revert 하지 않는 값을 만든다. 시도 순서는 0, 별칭 주소, 1 이다.
   일반 상태변수는 배포 뒤 storage 를 덮어쓰므로 생성자 값은 결과에 영향이 없다. 배포가 끝내 실패하면 실패 원인으로 센다.
   `self`·`sender` 와 같아야 하는 생성자 인자(예: owner)가 문제 되면 다시 알리겠다.
3. **`self` 키 줄**(9 줄)은 배포 뒤 주소로 keccak 을 계산한다. 같은 slot·다른 offset 줄은 한 word 로 합쳐 쓴다.
4. `range.excluded`(26) 필터를 넣는다. 범위 입력은 `[c − ⌊w/2⌋, c + ⌈w/2⌉]` 의 전수 열거다.

## 4. §7-5 부탁(읽은 slot 대조)에 대한 답 — 하겠다

통합 파일럿에서 W1 로 `vm.record()` → 대상 호출 → `vm.accesses(target)` 를 받아 케이스 `state[].storage.slot` 과 비교하고, 결과를 함수별로 낸다.
분류할 때 쓸 규칙은 아래와 같다.

1. **(가) 읽었는데 케이스에 없는 slot.** 바로 "슬롯 누락"으로 보지 않고 아래를 먼저 걸러 낸다. 남은 것만 누락 후보로 보고한다.
   - 그 케이스 `unfilled` 에 이미 사유가 있는 칸(지역변수 index, mapping 전체 등 — 키가 실행 중에 정해진 slot)
   - 압축 slot(같은 slot 의 다른 변수를 읽은 것)
   - 동적 배열 길이 slot 을 원소 읽기 때문에 읽은 것
2. **(나) 케이스에 있는데 읽지 않은 slot.** 그 입력의 실행 경로에서 안 간 갈래인지를 trace 로 확인해 "경로 밖"과 "과잉 슬롯"으로 나눈다.
3. **대상 계약 storage 만 본다.** `vm.accesses(target)` 는 그 주소만 본다. 외부 계약 읽기는 IQDebug 에서 CG2·CG3 이므로 비교 대상이 아니다.
   delegatecall(47 함수)은 대상 주소의 storage 를 다른 코드가 읽는 것이라 따로 표시한다.
4. **immutable 은 storage 가 아니므로 이 비교에서 빠진다.**
5. 이 대조는 baseline 준비 비용과 별개인 **생성기 검증용 산출물**로 둔다. 결과 파일은 `evaluation/baselines/harness/results/slot_access/` 에 낸다.
