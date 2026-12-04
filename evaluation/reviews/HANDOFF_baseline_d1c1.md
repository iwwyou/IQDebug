# baseline 세션 전달 메모 — 정본 케이스 d1-c.1 → d1-c.3 (2026-12-02~03, 구현 세션)

계약 문서: `evaluation/Dataset/CASE_SCHEMA.md`(d1-c.1 로 갱신). 입력 모델 설계: `evaluation/INPUT_KEY_MODEL_DESIGN.md` v0.6.
생성기: `evaluation/Dataset/make_cases.py`(직렬 실행이 기본). storage 위치 계산: `evaluation/Dataset/storage_paths.py`.
이 메모는 baseline 이 **같은 입력으로 실험**하기 위해 알아야 할 변경만 적는다. baseline 하네스 코드(`evaluation/baselines/`)는 구현 세션이 고치지 않는다.

## 1. 바뀐 것 (d1-b.4 → d1-c.1)

1. **인덱스 변수는 폭 0** — mapping 키 값에 데이터·제어 의존으로 영향을 주는 진입 변수(규칙 A)는 범위 실험에서 구체값 하나로 고정된다.
   `range.vars` 에서 빠지고 `range.index_fixed` 에 적힌다. 그래서 폭 w > 0 의 전수 실행에서도 **state 경로(`path`)가 조합마다 바뀌지 않는다** —
   mapping 키 경로의 `reinstantiate` 처리는 필요 없다. 단 배열 index 는 규칙 A 대상이 아니라(배열 입력은 위치) 범위 변수가 배열 index 면
   `reinstantiate: true` 가 남는다(파일럿 224 케이스 중 1 — `_holderTokens[owner]._inner._values[index]`). 그 줄만 조합마다 경로·slot 재계산.
2. **범위 실험 제외 함수** — 규칙 A 분석이 흐름을 따라가지 못한 함수(인라인 어셈블리의 storage 쓰기 등)는 `range.excluded = "rule_a_unknown"`,
   `range.vars = []`. 폭 0 비교(w = 0)에는 그대로 쓰고, 범위 실험 집계에서는 빼고 개수만 따로 보고한다(사용자 결정).
3. **storage 위치를 케이스에 붙였다** — `state[]` 마다 `storage = {slot, offset, type, bytes, encoding}`(storage 참조 파라미터는 `location_storage`).
   정규화본(`norm_sources/<id>/`)을 manifest 의 solc 로 컴파일한 storageLayout + keccak 으로 계산했고, `cast index`·`cast keccak` 과 대조 회귀가 있다
   (`temp/test_storage_paths.py`). `vm.store(target, slot, word)` / `anvil_setStorageAt` 에 바로 쓸 수 있다.
   ⚠ 값 타입 압축: 같은 `slot` 에 `offset` 이 다른 줄이 여럿일 수 있다 — 한 word 로 합쳐 쓸 것(덮어쓰지 말 것). `bytes` = 그 값의 바이트 수.
   못 푼 줄은 `storage_unresolved` 에 사유가 있다: `self`(배포 주소)가 mapping 키 — 배포 후 주소를 넣어 keccak 으로 계산 / `path_expr` — 진입 상태에서 식 평가 /
   동적 bytes·string 키. 케이스 단위 `baseline.ready` = 전부 풀렸는가.
4. **별칭 주소** — `aN` 의 hex = `0x10000 + N`, IQDebug id = 그 hex 의 정수값(예전 id 1000 + N 은 hex 와 달랐다). baseline 은 `hex` 만 쓰면 된다.
   `sender` = `0xf39f…2266`(anvil 기본 계정), `self` = 배포 주소, `zero` = `address(0)`.
5. **bytesN 값** — 예전엔 `unfilled` 였다. 이제 값이 있다: `"0x1100…00"`(N 바이트 전체 hex, 슬롯마다 첫 바이트 0x11, 0x12 …). mapping 키로 쓰일 때 storage
   위치는 이미 계산돼 있다(bytesN 키 = 왼쪽 정렬). 동적 bytes·string 은 여전히 `unfilled`(baseline 은 빈 값).
6. **`rule_a`** 필드(인덱스 변수 목록과 unknown) — baseline 이 쓸 일은 없지만 위 1·2 의 근거.

## 2. 같은 입력이라는 것의 의미 (바뀌지 않은 원칙, 다시 적음)

- 채우는 상태 = IQDebug 가 도출한 디버깅 슬롯. 슬롯이 빠뜨린 상태·`unfilled` 는 IQDebug 에서 ⊤, baseline 에서 0(도구 기본값) — 포함 관계는 성립하지만
  같은 제약에서 출발하지 않으므로 `completeness` 로 나눠 집계한다(`full` = 주 비교, `partial` = 따로).
- 범위 입력 = `range.vars` 의 정수 슬롯마다 [c − ⌊w/2⌋, c + ⌈w/2⌉](타입 경계에서 자름). 조합 수 = Π(구간 크기). IQDebug 쪽 입력은 `iqdebug_values(case, w)`.
- 동적 배열: `{"path": arr, "length": n}` + 원소 줄. IQDebug 에서 원소를 넣은 배열의 길이 = 넣은 원소 수, 넣지 않은 배열 = 길이 ⊤(baseline 0 → `partial`).

## 3. baseline 세션에 부탁할 것

1. 하네스의 경로 → slot 해석(`harness/common.py` `resolve_slot`, 지금 1단 mapping 까지)을 케이스의 `storage` 를 읽는 방식으로 바꾸거나, 대조용으로 쓰기.
2. `reinstantiate` 처리 코드는 배열 index 줄에만 남겨 둔다(드묾).
3. `range.excluded` 케이스를 범위 실험에서 빼는 필터.
4. `storage_unresolved` 의 `self` 키 줄 — 배포 후 계산.
5. 이 형식에서 문제를 찾으면 `CASE_SCHEMA.md` 를 함께 고친다(계약 문서 — 양쪽이 함께 고친다는 원칙).

## 4. 케이스 위치·상태

- 정본 위치: `evaluation/Dataset/cases/`(manifest = `cases/manifest.json`). ⚠ 이 메모 작성 시점(2026-12-02)에는 d1-c.1 로 **전체 재생성 전**이다 —
  구현 세션이 전체 생성(직렬, 수 시간)을 돌린 뒤 manifest 의 `generator` = `d1-c.1` 인지 확인하고 쓸 것.
- 생성 요약(manifest `summary`)에 baseline 관련 지표: `baseline_ready`, `storage_unresolved_reasons`, `layout_errors`, `with_index_fixed`,
  `range_excluded`, `with_reinstantiate`(배열 index 만), `with_entry_keyed`(d1-c.2).

## 5. baseline 세션 질문에 대한 답 (2026-12-03, 생성기 d1-c.3)

1. **CG2 외부 반환값의 호출 대상** — `externals[].call` 을 붙였다: `receiver`, `receiver_address`(별칭, 모르면 null), `function`, `returns`, `selectors`
   (그 이름의 [시그니처, selector] 전부), `args: "any"`. IQDebug 의 IReturn 은 인자와 무관하게 수신자·함수당 값 하나라(DEBUG_SLOTS §8 결정) baseline 도
   selector 만으로 mock 하면 같은 입력이다. `receiver_address` 가 null 이면 실행 때 수신자 값을 읽어 정한다(생성 요약 `externals_without_address`).
   파일럿 224 케이스 중 externals 가 있는 것은 2.
2. **`path_expr`** — 동의. 생성기가 형변환 키(`bytes32(tokenId)` 등)·`address(this)` 를 푼다(파일럿 20 줄 중 19 줄이 형변환·순서 문제였다).
   남는 줄은 `baseline.ready = false` 로 따로 센다 — baseline 에 식 평가기는 필요 없다.
3. **immutable** — (가) 상수로 초기화한 immutable(`= 0x…dEaD`)은 원래 슬롯이 아니어야 한다(12-01 결정). 파일럿에서 샌 것은 의존성 빌드
   (`deps/*/builds`, 2025-11-25)가 12-01 엔진 변경 전 것이라서였다 — **의존성 전체 재빌드 후 재생성**한다. (나) 생성자에서 정하는 immutable 은 진짜
   입력이다 — `state` 줄에 `immutable.code_refs`(배포 코드 바이트 위치)를 싣는다. baseline 은 배포 후 그 위치에 값을 써 넣는다. 생성자 인자(ctor_args)는
   생성기가 만들지 않는다 — 배포가 revert 하지 않을 생성자 인자는 baseline 쪽 준비로 남는다(필요하면 형식을 함께 정하자).
4. **동적 배열 길이 줄** — 이미 `storage` 가 붙는다(배열 경로 자체 = 길이 slot, 회귀 `temp/test_storage_paths.py` "dynamic array itself = length slot").
5. **블록 문맥(W2·W3)** — baseline 쪽 확인 사항으로 둔다.
6. **`rule_a_unknown` 제외의 편향** — 동의. 전체 생성에서 개수를 세어 threats 에 적는다(파일럿 0).

## 6. d1-c.4 (2026-12-03) 추가 변경

1. `sender` 별칭의 IQDebug id 가 101 → `0xf39f…2266` 의 정수값. baseline 은 원래 `hex` 만 쓰므로 영향 없다.
2. 엔진이 keccak 상수 키(`_roles[ROLE]`, `ROLE = keccak256("…")`)·주소 형변환 키(`bytes32(uint256(uint160(account)))`)를 구체 키로 푼다 — 예전에
   입력 거부로 빠지던 함수가 케이스가 된다(표본 5 타깃: 22 → 59).
3. 엔진이 키 단위로 거부한 입력은 그 줄을 `state`·`params`·`externals`·`range.vars` 에서 빼고 `unfilled` 로 옮긴다(`rejected_to_unfilled`) —
   케이스는 `partial`. baseline 은 그 칸을 기본값(0)으로 둔다(다른 unfilled 와 같다).
4. 규칙 A 분석 폭주 수정·타깃 오버로드 해석 수정·메모리 상한(3 GB, 넘은 함수만 빠짐) — 케이스 수가 늘어난다. 전체 재생성 결과는 manifest `generator` = `d1-c.4`.


## 7. d1-c.5·d1-c.6 (2026-12-04) — 정본 = d1-c.6

케이스 파일 형식(필드)은 바뀌지 않았다. 모든 케이스의 `generator.version` = `d1-c.6`(병합 manifest 의 summary 에는 판 이름이 빠져 있다 —
묶음별 manifest 에만 있다). 엔진 커밋 표시는 `d67a4b4+dirty` — 사용자가 커밋한 뒤 다시 찍을 필요는 없다(코드 같음).

1. **수** — 유효 케이스 2,409(d1-c.4 2,358), full 1,697 · partial 712, `baseline.ready` 2,340, 입력 거부 0, 메모리 상한 0.
   빠진 함수 244 = 인라인 어셈블리 241 + 함수 시간 초과 3(엔진 원인 아님 — PC 절전·부하, 단독 재실행 1–64 s; `KNOWN_ISSUES.md` I25-5).
2. **슬롯 = 함수가 실제로 읽는 칸**(DECISIONS D2-30) — baseline 이 심을 `state` 줄이 바뀐다:
   - storage 참조 인자·포인터 초기화식처럼 **위치로만 쓰이는 식**은 줄이 없다(안의 index 값만).
   - 지역 storage 포인터(`Checkpoint storage c = cps[i]; … m[c.key]`)를 거친 접근은 **포인터가 묶일 수 있는 실제 위치**의 줄로 나온다.
   - struct 값 칸은 잎 멤버 줄만.
   - mapping 아래 동적 배열(경로 배열)도 길이 줄(`length`) + 원소 줄로 채운다 — 예전엔 "mapping 전체 슬롯" 으로 비었다.
   결과: partial 968 → 712(d1-c.5 대비), 미입력 칸 3,246 → 1,980.
3. **정상 출구 비율 주의** — 새로 채운 칸의 생성값이 계약 불변식과 어긋나 **늘 revert 하는 케이스 24**가 생겼다(예: EnumerableSet `_indexes[v] = 10`
   인데 `_values.length = 3` → Panic, Aave `dropReserve` 의 `totalSupply() = 120 ≠ 0`). IQDebug 결과는 그 입력의 실제 실행과 같아야 하므로
   **baseline 과 비교하는 데는 문제가 없다**(forge 도 같은 곳에서 revert 해야 한다 — 다르면 알려 달라). 다만 "정상 출구까지 가는 케이스" 집계에서는 빠진다.
4. **엔진 수정이 결과값에 미치는 것**(d1-c.4 → d1-c.6, DECISIONS D2-24–31): 라이브러리 오버로드(EnumerableSet `contains(AddressSet,…)` 이 예전엔
   Bytes32Set 판으로 해석돼 다른 키를 읽음 — AccessControl 계열 결과가 바뀐다), 초기화식 없는 지역 bytesN·string = 0 값(forge 실측과 맞춤),
   do-while = 본문 한 번 + while(Quickselect 계열), 블록 지역변수가 상태변수를 가린 경우의 합류. d1-c.4 기준으로 받은 정답이 있으면 다시 돌려야 한다.
5. **부탁 — full/partial 판정의 정답 확인(제안).** 생성기의 슬롯 = "엔진이 보기에 함수가 읽는 칸" 이다. 이게 맞는지 독립적으로 볼 수 있는 것은
   실제 실행의 storage 접근 기록뿐이다: forge `vm.record()` → 함수 호출 → `vm.accesses(address)` 로 읽은 slot 목록을 받아, 케이스 `state[].storage.slot`
   집합과 비교해 주면 좋겠다. (가) 읽었는데 케이스에 없는 slot = 슬롯 누락(엔진·생성기 결함 후보, full 판정이 틀림), (나) 케이스에 있는데 읽지 않은 slot =
   그 입력 경로에서 안 간 갈래(정상) 또는 과잉 슬롯. 구현 세션의 solc AST 대조(`evaluation/Dataset/solc_resolution_check.py`)는 호출 해석만 확인한다
   (불일치 0) — 읽는 칸은 확인하지 못한다.
