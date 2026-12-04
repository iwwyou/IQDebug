# 정본 케이스 (Canonical Case) 스키마 — D1 입력 생성기 ↔ baseline 하네스 계약

작성 2026-12-01 (구현 세션). **두 세션이 공유하는 계약**이다 — 형식을 바꿀 때는 양쪽이 함께 고친다.
baseline 쪽 원래 초안은 `evaluation/baselines/EXPERIMENT_PLAN.md` §6.1 이고, 이 문서가 그것을 대체·확장한다
(그 문서는 baseline 세션 소관이라 이 세션은 고치지 않는다).

결정 근거: `evaluation/ROADMAP.md` §0.A-2·9·10, §0.1-3·4·6, §0.2-3·4, §0.B-8.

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
    {"path": "queue[0]", "slot": "queue[0]", "value": 40}
  ],
  "externals": [{"group": "CG2", "slot": "oracle.price()", "value": 40, "sites": 1,
                 "call": {"receiver": "oracle", "receiver_address": "a3", "function": "price", "returns": null, "args": "any",
                          "selectors": [["price()", "0xa035b1fe"]]}}],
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
- `params` — 함수 파라미터 전부(선언 순). 값 = 정수 십진수 / 주소 별칭 / `true`·`false` / enum 멤버 이름.
  struct·배열 파라미터의 필드·원소는 `params[].fields` (`{"path": "p.amount", "value": ...}`). storage 참조 파라미터는 `"location": "poolInfo[pid]"`.
- `state` — 상태 경로 문법은 `이름`, `이름[키]`, `이름.필드` 의 조합(§0.1-6). 키는 **구체값**(정수 / 주소 별칭 / `self`).
  동적 배열은 `{"path": "arr", "length": n}` 한 줄 + 원소 줄. `slot` = 이 값이 채우는 IQDebug 슬롯 키(IQDebug 는 `slot`, baseline 은 `path` 를 읽는다).
  키를 구체값으로 바꿀 수 없는 경우(`m[a + 1]` 같은 식) `"path_expr": true`. d1-c.3 부터 생성기가 형변환(`bytes32(tokenId)`·`uint160(a)`)과
  `address(this)` 를 구체 키로 푼다 — 남은 `path_expr` 줄은 `baseline.ready = false` 로 따로 센다(baseline 하네스에 식 평가기를 두지 않는다).
  `index_sources` = 경로의 index 값을 준 슬롯들. 인덱스 변수는 폭 0 이라 범위 실험에서도 `path` 가 바뀌지 않는다(d1-c.1).
  `reinstantiate: true` 는 d1-c.1 부터 **배열 index** 가 범위 변수일 때만 나온다(mapping 키는 인덱스 변수 폭 0) — 그 줄은 예전처럼 조합마다 `slot` 의 index 식에 그 조합 값을 넣어 경로를 다시 만든다(`storage` 는 중심값 기준). 생성 요약 `with_reinstantiate` 로 센다.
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
   변수 방식이 안 되는 슬롯(index 가 지역변수·함수 안에서 바뀜·함수 호출)은 `unfilled`. 리터럴 index 는 그대로.
6. **storage 참조 파라미터** = 첫 후보 위치, `[]` 는 첫 힌트 이름. 힌트가 없으면 `unfilled`.
7. **블록 문맥** — `block.timestamp` 1700000000, `block.number` 18000000, `block.chainid` 1, `msg.value` 0, 그 밖의 블록 값 1.
8. **immutable** — 입력 슬롯이면 정수·주소 규칙 그대로. immutable 은 storage 가 아니라 배포 코드에 박히므로 그 `state` 줄에는 `storage` 대신
   **`immutable.code_refs`**(배포 코드 안 바이트 위치 [{start, length=32}], solc `immutableReferences`, 상속한 것 포함)를 싣는다 — baseline 은 배포 뒤
   그 위치에 32 바이트 값을 써 넣는다(`vm.etch`·`anvil_setCode`). 생성자 인자 역산은 하지 않는다(일반적으로 풀 수 없다; d1-c.3). 초기화식이 상수식인 immutable 은 상수라 슬롯이 아니다(2026-12-01).
9. **해석 대상 확인** — overload 해석이 `unique`·`param_types`·`arity` 가 아니면(이름만으로 고름) 케이스를 만들지 않는다(`resolve`).

## 4.1 검증 지표 (`--validate`, 생성 품질)

- `normal_exit_may_reach` / `normal_exit_unreachable` / `exit_state_missing` — 생성 입력으로 IQDebug 의 정상 출구 상태가 도달 가능한가
  (엔진 기준: 변수 하나라도 ⊥ 면 그 환경은 도달 불가). 즉시 revert 비율을 보는 생성 품질 지표이고, 실제 종료 양상은 baseline 이 기록한다.
- `input_errors` > 0 → `case_invalid`(정본에서 뺌).

## 5. 다음 단계

- ~~코드 분석(다음 판)~~ — d1-b 에서 구현(§4). 해시·외부 반환·비선형 조건은 `boundary.unresolved` 로 남는다.
- **D1-c** CG3 mock 반환값(콜백 없음), 분기 전환 witness.
- baseline 세션: 이 형식에서 forge 테스트·cast 명령·Hardhat 스크립트 생성, `expected_termination` 등 정답 기록.
