# SLOT_COVERAGE_DEFINITION — 입력 칸 덮기의 일반 정의와 감사

상태: **설계안 2판(2026-12-12, 구현 세션 — VERIFY_I-2026-12-11-31 반영)**. 사용자 승인: "(가)로 진행해줘 그리고 이에 대해서 검증 세션도 검증할 수 있도록 해줘"(2026-12-11).
검증 세션 검증이 끝나면 §2 정의를 `evaluation/DECISIONS.md` 에 올린다. 로그는 `evaluation/reviews/LOG_impl.md` I-2026-12-11-31.

## 0. 왜 쓰나

2026-12-11 하루에 칸 누락을 꼴마다 따로 고쳤다.
- 27-23·27-25: 동적 배열 쓰기의 경계 검사 길이, 원소 안 배열 길이
- 27-26: 옮길 수 없는 위치에 묶인 storage 파라미터
- VERIFY_I-2026-12-11-29 §6: 지역 storage 포인터

원인은 모두 같다. 칸 도출이 storage 위치를 진입 시점 이름으로 적다가 실패하면, 실패한 자리마다 처리가 달랐다.
- 전체 칸으로 표시한다(I33). 맞는 처리다.
- 읽지 않는 쓰기로 보고 넘어간다.
- 지역값으로 보고 버린다.

빈틈은 뒤의 둘에서 나왔다. 이 문서는 실패 처리를 하나의 규칙으로 정하고(§2), 그 규칙을 어긴 자리를 기계적으로 세는 감사(§4)를 둔다. 빈틈을 검증 세션이 하나씩 찾기를 기다리지 않기 위해서다.

## 1. 범위

- 대상은 타깃 함수의 footprint 다. 타깃 본문과, 타깃 문맥에서 실행되는 callee(내부·라이브러리·modifier·`super`·`this.f()`, A.1-7)를 포함한다.
- 대상은 storage 읽기다. memory·calldata 파라미터는 파라미터 칸이 덮는다. 외부 호출 반환값은 IReturn 칸이 덮는다. 이 문서는 그 둘의 규칙을 바꾸지 않는다.
- 이 정의는 정적 칸 도출의 완전성 조건이다. 실행 기반 확인(정답지, `evaluation/baselines/SLOT_COMPLETENESS_ORACLE.md`, DECISIONS 27-24)과 짝을 이룬다. 엔진 칸 규칙과 실행의 입력 정의는 일치해야 한다(27-27).

## 2. 정의

### 2-1. 위치

storage 를 가리키는 식의 값은 **위치** L = (뿌리 상태변수 r, 경로 s₁ … sₙ) 이다.
- 경로 단계는 struct 멤버 `.m` 이거나 index `[k]` 다.
- index k 는 셋 중 하나다.
  - 진입 시점 이름으로 적은 식(27-18 바꿔 적기 포함)
  - **대상 함수 지역변수 식**(`m[i]`, i = 타깃의 지역변수 — 반복 변수 포함). 값이 진입 시점에 없으므로 사용자가 (+)로 구체 키 칸을 만든다(requiresIndex·loopIndex, 27-18). callee 지역변수와 달리 템플릿 칸은 있다. 생성기가 채우지 못하면 빈칸 `local_index`·`loop_cap` 등(generator)이다.
  - 모름(⊤): callee 지역변수 등, 진입 시점 이름으로도 템플릿으로도 적을 수 없는 식.

위치를 만드는 식은 다음과 같다.
1. 상태변수 접근식(`m[k].x`)
2. storage 참조 파라미터(호출 쪽 인자의 위치)
3. 지역 storage 포인터(초기화식·재대입 오른쪽의 위치, D2-30 (b) — 묶일 수 있는 모든 위치의 합집합)
4. 이름 있는 storage 반환 변수(`returns (Data storage margin)` 에 대입한 위치)
5. using-for 수신자
6. storage 참조를 돌려주는 내부 함수 호출(callee `return` 식의 위치)
7. Yul `.slot` 대입
8. `arr.push()` 가 돌려주는 새 원소 참조(`arr.push().x = v` — 위치 = arr 의 새 끝 원소, 길이를 읽는다)
9. 삼항식(`c ? a : b` — 두 갈래 위치의 합집합)과 튜플 대입(`(p, q) = (x, y)` — 자리마다 위치)

위치는 이름에 묶이거나 다른 함수로 넘어가도 모름 단계까지 그대로 전파된다. **지역값으로 바꾸지 않는다.**
- 뿌리를 정할 수 없는 위치(7, 또는 6 에서 callee 가 뿌리를 정하지 못함)는 **뿌리 모름**이다.

### 2-2. 읽기 집합

접근 하나가 진입값을 읽는 칸의 집합 R 이다.
1. **값 읽기**(대입 오른쪽·조건·인자·반환·index·연산 피연산자·memory 복사): R = 위치 L 전체. memory 복사는 모든 멤버를 읽는다(정답지 §7-1).
2. **순수 대입** `L = v`: R = 경로 중 **동적 배열 단계마다 그 배열의 길이**다(solc 경계 검사). mapping 단계와 정적 배열 단계는 쓰기에서 읽지 않는다.
3. **복합 대입·증감**(`+=`, `++`): R = L ∪ (2 의 길이들).
4. **`push`·`pop`·`.length` 의 배열**: R = 그 배열의 길이. **원소 `delete arr[k]`** 는 순수 대입과 같다(경로의 동적 배열 길이들). **배열 통째 `delete arr`·통째 대입 `arr = memArr`** 이 남는 원소를 지우려고 읽는 이전 길이는 입력 읽기가 아니라 쓰기 지원이다(정답지의 `compiler_write_support`, VERIFY_B-2026-12-11-15 §3) — R 에 넣지 않는다.
5. 위치를 만들기만 하는 식(포인터 초기화식, storage 파라미터 인자, using-for 수신자)은 읽지 않는다(D2-30 (a)). 그 안의 index 식은 값 읽기다.
6. **인자 없는 `arr.push()` 로 만든 새 원소**는 0 으로 초기화된다. 그 뒤 그 원소를 읽는 것(`arr.push(); x = arr[arr.length - 1].a`, `arr.push().a += 1`)은 **먼저 쓰임**이다 — 진입값을 읽지 않으므로 R 은 4 의 길이뿐이다(VERIFY_I-2026-12-12-33 권고 2). 칸 도출은 이 경우에도 그 배열 칸을 내므로 과대 근사일 뿐 건전성과 무관하다.

### 2-3. 덮기 규칙

R 의 각 칸 c 는 다음 둘 중 **하나로 반드시 덮인다.**
1. **칸**: c 를 포함하는 칸이 있다.
   - 위치에 모름 단계가 없으면 그 위치의 칸이다.
   - 동적 배열을 지나면 바깥 동적 배열 칸 하나다. 원소 목록이고, 원소 안 배열도 원소 목록이다(27-23·27-25 (가)).
   - struct 는 멤버 leaf 다(D2-30 (c)).
2. **표시**: 이유가 붙은 빈칸(`unfilled` code) 또는 명시적 미지원(`unsupported` 사유)이 있다.
   - 위치에 모름 단계가 있으면, 모름 앞까지의 가장 긴 경로 P 로 정한다.
     - P 가 동적 배열에서 끝나면 그 배열 칸이 원소 전체를 덮는다(칸, 27-23).
     - 아니면 P 의 뿌리 전체 칸을 빈칸으로 남긴다(`whole_mapping` 등, I33). 원소 안 mapping 이면 `elem_inner_mapping`(27-25 (라)) 이다.
   - 위치가 먼저 쓰여 진입 칸이 그 접근을 덮지 않으면(27-22) 전체 칸을 빈칸으로 남긴다(`entry_index_written`, 27-28).
   - 뿌리 모름(Yul `.slot` 으로 정한 위치)이면 **정적 표시는 없다.** 그 위치를 거친 접근은 그 Yul 을 먼저 실행하고, 실행하면 `YulUnsupported("pointer")`(27-21)로 멈춰 케이스가 unsupported 가 된다 — 이것이 표시다(실행 시 미지원, §6-3). Yul 전에 끝나는 경로는 그 위치를 읽지 않는다.

**불변식.** footprint 의 어떤 storage 접근도, 덮지도 표시하지도 않은 채 버려지지 않는다. 버려진 접근이 있으면 그 케이스가 말없이 full 이 될 수 있다.

### 2-4. 일부러 두는 과대 근사(건전성과 무관)

- 상태변수 struct 는 멤버 하나만 읽어도 모든 멤버가 칸이다(I-21 (a)).
- 포인터가 묶일 수 있는 위치는 흐름과 무관한 합집합이다(D2-30 (b)).
- 잘못 고른 호출 후보의 문맥도 따라간다(using-for·이름 겹침의 후보 거르기가 수신자 타입을 보지 않는다). 그 문맥에서 옮길 수 있는 접근은 칸이 더 생길 뿐이다(과대). 옮길 수 없는 storage 참조 접근은 **실행되지 않는 문맥이므로 덮기 대상에서 뺀다**(§4 `spurious_binding`) — 버려짐이 아니다.
- 27-22 의 먼저 쓰임은 may-write 로 판정한다(I37).

## 3. 기존 결정과의 대응

1. D2-30 (a)–(d): §2-1 위치 3·5, §2-2 의 5, §2-3 의 1(struct leaf·경로 끝 배열).
2. 27-18(진입 시점 바꿔 적기·반복 index): §2-1 의 index 정의(바꿔 적은 식도 진입 이름이다).
3. 27-22·27-28: §2-3 의 2(먼저 쓰임).
4. I33·27-25 (다): §2-3 의 2(모름 단계 → 가장 긴 경로의 뿌리 전체 칸), §2-2 의 2(순수 대입의 길이).
5. 27-23·27-25 (가)(나): §2-3 의 1(동적 배열 = 배열 칸, 원소 안 배열, 파라미터 배열).
6. 27-26: §2-1 의 전파(storage 파라미터가 옮길 수 없는 위치에 묶여도 뿌리를 기억).
7. 27-21: 뿌리 모름(Yul `.slot`) → 실행 시 미지원(§2-3 의 2 마지막). 27-20: 라이브러리 storage 파라미터 → 명시적 미지원.
8. 정의에는 있지만 아직 구현되지 않은 것: §2-1 의 6(callee `return` 위치 전파 — 지금은 callee 가 `return` 식을 값으로 읽은 칸이 덮는 과대 근사, `via_storage_call`). 3 의 옮길 수 없는 초기화식(G2)·4(G1)는 I-35 에서 구현했다. §5 에서 감사로 센다.
9. (I-35 에서 찾음) 지역 포인터를 다른 지역 포인터로 묶는 식(`Q storage r = p;`, callee 안)은 아직 위치로 옮기지 않는다 — 감사가 `dropped_storage_ref` 로 잡는다(회귀 `test_slot_audit` alias).

## 4. 감사(audit)

**구현.**
- `engine_api._derive_debug_slots(audit_out=…)` 가 scan 의 storage 접근마다 기록 하나를 남긴다.
- `EngineSession.slot_audit()` 은 (kind, 함수, 접근식) 이 같은 기록을 하나로 합쳐 돌려준다.
- `evaluation/Dataset/slot_audit.py` 가 선정 함수마다 생성기와 같은 경로(analyze_source → structure)로 기록을 모은다. 케이스 completeness(`cases_v2`)를 붙이고 `evaluation/reviews/evidence/slot_audit_*.json` 에 쓴다. 3판부터 summary 에 `audit_version` 을 넣고, 파일 이름에 판을 붙이며(`slot_audit_pilot_v3.json`), 이미 있는 파일은 `--force` 없이는 덮어쓰지 않는다(VERIFY_I-2026-12-12-33 권고 4 — 2판이 1판 파일을 덮어써 대조할 수 없었다).
- 칸 도출 결과는 바꾸지 않는다. 회귀 `temp/test_slot_audit.py` 가 이를 확인한다.

**kind(덮음).**
- `slot`: 위치의 칸.
- `container`: 동적 배열 칸으로 자름.
- `entry_eq`: 27-18 동등 라벨. 끝에서 칸 또는 전체 칸이 된다.
- `whole`: 모름 단계 → 뿌리 전체 칸.
- `param_root`: 타깃 파라미터 뿌리. 파라미터 칸이 덮는다.
- `ireturn`: IReturn 칸.
- `via_call`: 상태변수 뿌리의 멤버 호출. callee 안 접근이 따로 기록된다.
- `via_storage_call`: storage 참조를 돌려주는 호출 뒤의 접근. callee 의 `return` 식이 값 읽기로 스캔돼 그 위치가 칸이 된다(과대 근사). 4판(I-39)부터 판정은 끝(`finalize_audit`)에서 하고, callee 후보가 모두 Yul `.slot` 유래면 `covered_by_runtime_unsupported`, 일부만 그러면 `dropped_other` 로 센다(3판은 Yul 제외 없이 모두 덮임으로 셌다 — `dropped_but_covered` 의 (나)와 규칙이 달랐다, VERIFY_I-2026-12-12-36 (f) 반례 1). 5판(I-42)부터 "storage 참조를 돌려주는 호출" 에 **이름 있는 storage 복합 반환**(`returns (S storage r)` — `return_vars`)도 넣는다(4판까지는 `return_types` 만 봐서 OZ `StorageSlot.getAddressSlot(S).value` 같은 직접 꼴은 기록이 아예 없었고, 그 호출을 넘긴 storage 파라미터는 spurious_binding 으로 잘못 분류됐다, VERIFY_I-2026-12-12-39 §6). 본문 있는 후보가 없으면 `dropped_other`.
- `dropped_but_covered`: 묶인 위치가 없는(또는 일부 묶음만 옮긴) storage 참조를 거친 접근이지만, 그 참조의 위치 후보(초기화식·`= …` 오른쪽)마다 (가) 옮겨지고 그 칸(또는 그것을 덮는 칸)이 있거나 (나) storage 참조를 돌려주는 내부 호출이고 callee 가 Yul `.slot` 유래(감싼 꼴 포함)가 아니다(`via_storage_call` 과 같은 규칙 — callee `return` 식을 값으로 읽은 칸이 덮는다, I-35). 6판(I-45)부터 storage **파라미터**도 같다 — 그 파라미터를 묶은 storage 인자(`_hN(_getN(k))`)가 모두 Yul 아닌 storage 반환 호출이면 (나)와 같은 규칙으로 덮인다. 접근 단위로는 버려졌지만 **칸 단위로는 덮였다**(2판의 G1 6 건은 I-35 에서 칸으로 옮겨져 `slot` 이 됐다). 덮였다는 판정은 경로 문자열 대조다 — 키 의미가 같은지는 보지 않는다.
- `covered_by_runtime_unsupported`(3판, I-35 G3): 덮이지 않은 위치 후보가 모두 Yul `.slot` 유래다 — 뿌리가 Yul `.slot`/`.offset` 문장(`YulUnsupportedStatement` kind pointer)이 있는 함수의 호출이거나, `return` 이 모두 그런 위치인 함수의 호출(한 번 감싼 꼴 — LockingVault `_deposits()` 가 `return Storage.mappingAddressToPackedAddressUint("deposits")`, `yul_ret_fn`; 4판부터 이름 있는 storage 반환의 묶음 `s = _raw();` 도 돌려주는 위치로 본다 — `return` 이 있으면 묶음 없는 이름 있는 반환은 보지 않는다, VERIFY_I-36 (f) 반례 2)이거나, 그렇게 정해진 지역 포인터·파라미터(호출 인자로 전파)이거나, 묶음 없이 그 함수 안에서 Yul 로 정한 포인터다. 그 접근에 닿기 전에 실행이 `YulUnsupported("pointer")` 로 멈춘다(§2-3 의 2 마지막).

**kind(읽지 않음).** `write_no_read`: mapping·정적 배열만 지나는 순수 대입.

**kind(문맥 제외).** `spurious_binding`: storage 참조 파라미터가 storage 가 아닌 값(지역 uint·값 호출 결과)에 묶인 문맥이다. 잘못 고른 호출 후보에서 생긴다(예: `i.add(1)` 의 SafeMath 를 `EnumerableSet.add` 로도 따라감). 실행되지 않으므로 덮기 대상이 아니다.
- 판정은 이렇다. 그 파라미터를 storage 가 아닌 것으로 묶은 호출들(`bind_fail` — 지역값으로 묶였거나 라벨은 있지만 분류가 없는 호출 모두)의 인자가 **모두** storage 참조가 아니면 제외다. 인자가 storage 참조인지는 `arg_is_storage` 로 보고, 인자가 다시 그런 파라미터면 호출 쪽으로 전파한다.
- 판정은 **모든 호출 문맥이 모인 뒤**(칸 도출 끝, `finalize_audit`) 한다(2판, VERIFY_I-31 §10 — scan 시점에 하면 같은 frame 키로 뒤늦게 온 진짜 호출이 빠진다). 1판은 파라미터에 라벨이 있으면 인자를 보지 않고 제외했다(VERIFY_I-31 §9 — 대상 함수 지역 포인터를 넘긴 실제 접근이 숨을 수 있었다).

**kind(버려짐 — 불변식 위반).** `dropped_storage_ref`: storage 참조(지역 포인터·storage 파라미터·이름 있는 storage 반환)인데 묶인 위치가 없는 채 접근하거나 통째로 쓴다. 3판부터 묶음 일부만 옮긴 포인터(다른 묶음은 칸으로 옮겨짐)의 옮기지 못한 묶음도 여기서 판정한다 — 2판은 옮긴 묶음만 보고 나머지를 기록하지 않았다(감사 사각, I-35).
- `dropped_other`: 그 밖에 분류하지 못한 상태변수 접근. 지금은 0 이다.

**감사의 한계.** 검증 세션이 반례를 찾을 곳이다.
1. 감사는 scan 이 방문한 접근만 본다. footprint 밖으로 빠진 callee는 보지 못한다.
   - 예: 후보 거르기로 버려진 실제 callee, 깊이 6 초과, 본문 없는 함수(D2-37 — 정의상 ⊤ 요약이라 대상 밖).
2. `slot`·`container` 는 경로를 칸으로 만들었다는 기록이다. 그 칸이 실제 읽는 칸과 같은지(키 의미·먼저 쓰임)는 보지 않는다. 이것은 27-22 판정과 실행 정답지의 몫이다.
3. `spurious_binding` 판정은 인자의 정적 모양(뿌리 이름·storage 반환 호출)으로 한다. 실제로 실행되는 문맥을 잘못 제외할 가능성이 있다.
4. Yul 안의 storage 접근은 기록하지 않는다. Yul 은 27-21 대로 실행 시 멈추면 미지원이다.
   - `via_call_ok`(지역 포인터 묶음, 6판부터 storage 파라미터를 묶은 인자도)와 `via_storage_call` 은 callee `return` 식을 값으로 읽은 칸이 **실제로 생겼는지 확인하지 않는다** — 덮임 쪽 과대 근사다(VERIFY_I-2026-12-12-45 (c)).
   - Yul 유래 판정(`yul_expr`)은 위치 식의 뿌리가 호출·이름일 때만 참이 될 수 있다. **삼항식(`c ? _raw() : qm[k]`)·튜플 반환식은 늘 거짓**이라, Yul 유래 갈래가 섞여도 `via_storage_call`·`dropped_but_covered` 쪽(덮임)으로 센다 — 덮임 쪽 과대 근사다(VERIFY_I-2026-12-12-36 덧붙임).
5. **`this.x()` 로 부르는 public 상태변수 getter**(본문 없는 자동 함수)는 따라가지 않아 기록이 없다(VERIFY_I-31 §17, 회귀 `test_slot_audit` gt·gm·cgt). 칸은 **대상 함수 본문**에 그 이름이 글자로 나와서 생기는 전체 칸(`total`, mapping 이면 `mp` — 빈칸)뿐이다.
   - 대상 함수 본문에 getter 호출이 있으면 키 칸(`mp[k]`)은 없지만 전체 칸 빈칸이 남아 말없이 full 이 되지는 않는다(과대 partial).
   - **callee 안의 getter 호출**(`_cg()` 안 `this.total()`)은 칸이 아예 없다 — 말없이 full 이 될 수 있다(VERIFY_I-2026-12-12-33 권고 1, 2판 문안 "말없이 full 이 되지 않는다" 는 대상 함수 본문일 때만 맞았다). 미해결이며 고칠 방식은 따로 정한다. 회귀 cgt 가 지금 동작을 고정한다.
   - 엔진 실행 의미(D2-37 요약인지 getter 읽기인지)는 이 문서 범위 밖이고 따로 확인한다.

## 5. 파일럿 결과(a13 엔진, 100 함수 — `evaluation/reviews/evidence/slot_audit_pilot.json`)

**2판 감사**(2026-12-12, 판정을 끝에서 함·dropped_but_covered·spurious 판정 정정): slot 400 · container 15 · entry_eq 23 · whole 12 · param_root 3 · ireturn 99 · via_call 103 · via_storage_call 4 · write_no_read 24 · spurious_binding 27 · **dropped_but_covered 6** · **dropped_storage_ref 72**(7 함수, 그중 full 케이스가 있는 함수 1 — VotingPower._writeCheckpoint, 아래 G3 로 정당).
1판(dropped 77 · spurious 72) 과의 차이:
- G1 6 건이 dropped_but_covered 로 옮겨졌다(PrimitiveEngine 두 함수).
- spurious 는 72 에서 27 로 줄었다. 1판은 라벨이 있는 파라미터를 인자를 보지 않고 제외했고, storage 참조가 아닌 파라미터까지 셌다(CToken.seizeInternal·PoolConfigurator 두 함수의 기록이 이것이었다 — 2판에는 기록 자체가 없다).

갈래(소스로 확인, VERIFY_I-2026-12-11-31 §14–16 반영):
- **G1 이름 있는 storage 반환 변수.**
  - 위치: Margin.withdraw `returns (Data storage margin)`, `margin = margins[msg.sender]; margin.balanceRisky -= …`
  - 해당 함수: PrimitiveEngine.withdraw(full)·allocate(partial).
  - **칸 단위로는 덮였다.** 오른쪽 `margins[msg.sender]` 를 값 읽기로 스캔해 `margins[msg.sender].balanceRisky`·`balanceStable` 칸이 생기고, 값도 채워져 있다. 1판의 "말없이 full 반례 후보" 는 틀렸다(VERIFY_I-31 §14). 2판 감사는 `dropped_but_covered` 로 센다.
- **G2 옮길 수 없는 초기화식의 지역 storage 포인터**(VERIFY_I-29 §6 꼴).
  - 위치: GenericLogic.calculateUserAccountData `ReserveData storage currentReserve = reservesData[vars.currentReserveAddress]`. 키가 memory struct 멤버다.
  - 그 포인터를 받은 `getNormalizedIncome(reserve)`·`getNormalizedDebt(reserve)` 도 같다.
  - 해당 함수: Pool 두 함수, partial(다른 빈칸 때문). dropped 32.
- **G3 Yul `.slot` 으로 위치를 만드는 storage 반환 호출.**
  - 해당 함수: VotingPower._stake·_writeCheckpoint, LockingVault.withdraw, History.find, PrismProxy.proxyAdmin. dropped 40.
  - 케이스는 unsupported(yul) 이고, 예외가 VotingPower._writeCheckpoint C2a 의 full 이다. block.number = 2^32 로 `_safe32` 에서 Yul 전에 revert 하므로 그 위치를 읽지 않는다. **정당하다**(VERIFY_I-31 §15).

**3판 감사**(2026-12-12, d2-a.14 엔진 — G1·G2 반영, G3 kind, `evaluation/reviews/evidence/slot_audit_pilot_v3.json`): slot 404 · container 15 · entry_eq 43 · whole 12 · param_root 3 · ireturn 99 · via_call 109 · via_storage_call 4 · write_no_read 24 · spurious_binding 27 · **covered_by_runtime_unsupported 40** · **dropped 0**(dropped_but_covered 0).
- G1 6 건: 이름 있는 반환 `margin` 을 거친 접근이 칸(`slot`)으로 옮겨졌다.
- G2 32 건: `currentReserve`·`reserve` 를 거친 접근이 27-18 동등 라벨(`entry_eq` +20, 반복 index `vars.i`)이나 뿌리 전체 칸으로 덮였다. 케이스 변화는 Pool 두 C0 뿐(CASE_SCHEMA d2-a.14).
- G3 40 건: 모두 `covered_by_runtime_unsupported`. 그 가운데 LockingVault.withdraw 3 건은 `_deposits()` 가 Yul 함수를 `return` 으로 감싼 꼴이라 첫 3판 실행에서 dropped 로 남았고, `yul_ret_fn` 을 더해 덮었다(첫 실행 결과는 `runlogs/I-2026-12-12-35/second_run/` 에 남김). full 케이스가 있는 함수는 VotingPower._writeCheckpoint 하나(C2a — Yul 전 revert, 2판에서 정당).
- I39(포인터를 포인터로 묶음) 꼴은 파일럿에 없다.

**4판 감사**(2026-12-12, LOG_impl I-39 — VERIFY_I-2026-12-12-36 (f) 반례 1·2, `evaluation/reviews/evidence/slot_audit_pilot_v4.json`): slot 404 · container 15 · entry_eq 43 · whole 12 · param_root 3 · ireturn 99 · via_call 109 · **via_storage_call 0** · write_no_read 24 · spurious_binding 27 · **covered_by_runtime_unsupported 44** · **dropped 0**.
- 3판과 다른 것은 via_storage_call 4 건뿐이다. LockingVault.withdraw 2 건(`_deposits()[msg.sender]`·`_deposits()`)과 VestingVault.getGrant 2 건(`_grants()[_who]`·`_grants()`) — 모두 Yul 함수를 `return` 으로 감싼 callee 뒤의 직접 접근 — 이 callee Yul 유래로 판정되어 covered_by_runtime_unsupported 가 됐다(3판은 직접 꼴을 Yul 제외 없이 덮임으로 셌다).
- 이름 있는 반환으로만 감싼 꼴(반례 2)은 파일럿에 없다. 회귀 ys4 가 고친 동작을 고정한다(고치기 전에는 거짓 덮임이 아니라 `dropped_storage_ref` 였다 — 이름 있는 반환만 있는 callee 는 `call_returns_storage` 가 storage 반환으로 보지 않아 `via_call_ok` 를 거치지 않았다).
- 칸 도출은 바뀌지 않았다(slot·container 등 덮음 kind 의 수가 3판과 같다). 케이스 completeness 영향 없음(두 함수 모두 unsupported).

**5판 감사**(2026-12-12, LOG_impl I-42 — VERIFY_I-2026-12-12-39 §6, `evaluation/reviews/evidence/slot_audit_pilot_v5.json`): slot 404 · container 15 · entry_eq 43 · whole 12 · param_root 3 · ireturn 99 · via_call 109 · write_no_read 24 · spurious_binding 27 · **covered_by_runtime_unsupported 56** · **dropped 0**.
- 4판과 다른 것은 covered_by_runtime_unsupported +12 뿐이다. 모두 4판에서 **기록이 아예 없던** 이름 있는 storage 반환 Yul 함수 호출의 직접 꼴이다: History.find 1(`_getMapping(wrapper.cachedPointer)`), LockingVault.withdraw 5(`Storage.mappingAddressToPackedAddressUint()`·`_getMapping(…)[who]`·`_getMapping(…)` 2·`Storage.mappingAddressToUnit256ArrayPtr()`), VestingVault.getGrant 1(`VestingVaultStorage.mappingAddressToGrantPtr()`), VotingPower._stake 3·_writeCheckpoint 1(`VotingPowerStorage.stakeStorage()`·`checkpointStorage()`), PrismProxy.proxyAdmin 1(`proxyStorage()`).
- spurious_binding 27 은 그대로다(파일럿에는 이름 있는 storage 반환 호출을 storage 인자로 넘기는 꼴이 없다).
- 5판에 남았던 사각(storage 파라미터가 storage 반환 호출에 묶이면 칸이 있어도 `dropped_storage_ref`)은 6판에서 고쳤다(아래).

**6판 감사**(2026-12-12, LOG_impl I-45, `evaluation/reviews/evidence/slot_audit_pilot_v6.json`): 수치가 5판과 같다(바뀐 함수 0 — 파일럿에는 storage 반환 호출을 storage 파라미터로 넘기는 꼴이 없다). 바뀐 판정: storage 파라미터를 묶은 storage 인자가 모두 Yul 아닌 storage 반환 호출이면 지역 포인터와 같은 `via_call_ok` 규칙으로 `dropped_but_covered`(회귀 `test_slot_audit` sp). 사용자 승인 2026-12-12 "제안한대로 해줘".

## 6. 고칠 방향 — 기존 결정과의 일관성으로 정해진 것(2026-12-12 사용자 "g1,g2,g3는 이미 정해져 있다고 봐야 될 것 같은데 일관성 있으려면", 검증 세션을 거쳐 전달)

1. **G1**: D2-30 (b) 그대로. 이름 있는 storage 반환 변수를 대입 오른쪽 위치들의 합집합으로 묶인 지역 storage 포인터로 다룬다. 옮길 수 없으면 G2 를 따른다.
2. **G2**: 27-26 그대로. 포인터가 옮길 수 없는 위치에 묶여도 뿌리를 기억하고, 그 포인터를 거친 접근·넘김은 §2-3 의 2(전체 칸, 27-25 (다))로 덮는다.
3. **G3**: 27-21 그대로. **정적 칸 도출에서 미지원으로 표시하지 않는다.**
   - 그 위치를 거친 접근은 반드시 그 Yul 을 먼저 실행하고, 실행하면 실행 시 미지원(`yul_unsupported`)이 된다. 그래서 말없이 full 이 될 수 없다.
   - Yul 전에 끝나는 경로는 그 위치를 읽지 않으므로 full 이 맞다. 감사에는 kind 를 따로 둔다(예: `covered_by_runtime_unsupported`).
   - 1판의 "명시적 미지원" 문안은 철회한다. callee `return` 위치 전파는 정밀도 개선이라 범위 밖이다.
4. 순서(사용자 지시): 감사 판정 수정 재검증 → G1·G2 엔진 반영과 G3 감사 kind → 파일럿 감사 → 전체 데이터셋. 단계마다 검증 요청을 보낸다. G1·G2 는 엔진 칸 도출이 바뀌므로 시작 전에 이 세션에서 사용자 확인을 받는다.
5. 구조 정리(§0 의 (나))는 감사 수를 보고 정한다.
6. 감사를 회귀에 넣는다(`temp/test_slot_audit.py`). 데이터셋 dropped 수 고정은 전체 감사 뒤에 한다.

## 7. 검증 세션이 볼 것

1. §2 정의가 기존 결정(§3 목록)과 모순되지 않는지, 빠진 위치 생성 식·읽기 종류가 없는지.
2. §4 감사 구현이 §2 를 따르는지(엔진 코드 줄). 특히 `spurious_binding` 판정이 실제 실행 문맥을 잘못 제외하는지.
3. 파일럿 수치 재현(`slot_audit.py --defs pilot_defs.txt`), §5 의 G1–G3 를 소스로 확인.
4. 감사의 사각(§4 한계 1–4)에서 반례가 있는지. 예: 감사가 `slot` 으로 센 접근인데 칸이 실제 읽는 칸이 아닌 것.
5. (도구 확정 뒤) 전체 데이터셋 결과의 분포와 표본.

## 8. v23 판 초안 — 칸을 Γ 로 모은 뒤의 덮기와 감사 (2026-12-23, 구현 세션, 검증 전 — 본 폴더에 넣기 전에 검증 요청)

v23(SLOT_START_NAME_DESIGN 8–12 절, 사용자 결정 2026-12-22)은 칸을 "읽기마다 그때의 Γ" 로 모은다. 그래서 §2 의 정의는 뜻이 그대로이고, 판정하는 방법과 감사의 kind 가 바뀐다. 이 절이 검증을 지나면 §2–§4 를 이것으로 고쳐 쓴다.

### 8-1. 바뀌는 판정

1. **진입값을 읽는가(§2-2 의 R):** 읽기 하나가 진입 칸을 읽는지는 그 읽기의 Γ 모음에 자기 시작 값이 있는지로 정한다(3층). 없으면 R = ∅ 이다 — 그 읽기는 앞에서 쓴 값을 읽는다. 27-22 의 may-write "먼저 쓰임"(entry_index_written, I37)을 이것이 대신한다.
2. **위치(§2-1):** 위치는 Γ 의 경로다. 지역 storage 포인터·storage 파라미터는 Γ.ptr(묶일 수 있는 경로들), storage 참조를 돌려주는 내부 함수(§2-1 의 4·6)는 돌려준 경로(StartFlow PtrVal)다. §3 의 8 에서 "아직 구현되지 않음" 이던 callee `return` 위치 전파가 이것으로 구현된다.
3. **열쇠(§2-1 의 index):** Val 이 시작 식 하나면 그 글, 반복 변수면 자리표시자(loopIndex, 27-18 §2 유지), 아니면 이름 없음이다. **[8-6 의 3 — 사용자 결정 대기: 시작 식 여럿인 열쇠를 원소마다 이름 칸으로 할지. 결정 뒤 이 문장을 고친다]** "callee 지역변수라 모름" 은 따로 없다 — callee 지역변수도 Γ 가 시작 식으로 옮긴다.
4. **닿지 않는 문장:** CFG 에서 닿지 않는 죽은 문장(return·revert 뒤 등, SLOT_START_NAME_DESIGN 12 절 (가))만 읽기가 없다(4층). 감사 대상이 아니다. 어떤 입력에서는 실행되는 갈래의 읽기는 값으로 갈 수 없어 보여도 감사 대상이다 — 칸은 모든 입력을 덮어야 한다(검증 회신 2026-12-23).

### 8-2. 덮기 규칙(§2-3 을 대신)

R ≠ ∅ 인 읽기의 위치마다:
1. 열쇠에 모두 이름이 있으면 그 경로의 칸(동적 배열을 지나면 바깥 배열 칸, struct 는 읽은 멤버 — 11 절 1)이다.
2. 열쇠에 이름이 없는 단계가 있으면 그 뿌리의 전체 칸이다. 화면은 "개발자가 항목을 더하는 틀" 이다(1층). 생성기는 지금처럼 빈칸(whole_mapping 등)이다.
3. 위치를 모르면(Γ.ptr 이 TOP — 들어가지 않은 호출이 돌려준 storage 참조, Yul `.slot`) 다음과 같다.
   - Yul `.slot` 유래면 실행 시 미지원이 표시다(§2-3 의 2 마지막, 그대로).
   - 그 밖은 **버려짐**이다(불변식 위반, 고칠 대상).
4. 쓰기만 하는 자리가 동적 배열을 지나거나 push·pop 이면, 그 배열의 길이 읽기다(§2-2 의 2·4, 그대로).

### 8-3. 감사 kind(§4 를 대신)

- 덮음은 셋이다.
  - `slot`: 이름 있는 칸. `container`: 동적 배열 칸. `whole`: 이름 없는 열쇠 → 뿌리 전체 칸(틀).
  - `param_root`·`ireturn` 은 그대로다.
- **`not_input`(새로):** 읽기지만 Γ 모음에 자기 시작 값이 없다(앞에서 쓴 값). 칸이 필요 없다. 옛 감사에서는 slot·entry_eq 로 세던 것의 일부다.
- `write_no_read`: 그대로다.
- **`ireturn_operand`(새로, v24 — IRETURN_WHOLE_DESIGN 2.1):** view·pure interface 조회의 받는 쪽·인자 안에서만 읽혀 칸을 만들지 않는 읽기다. 덮음 kind 가 아니라 "칸이 필요 없음" 이다(조회 칸이 값을 대신 받는다). 칸이었다면의 글(detail)·종류(cls)·그 조회의 키(site)를 남긴다. 입력이 아닌(앞에서 쓴) 읽기와 위치를 모르는 읽기는 남기지 않는다. 같은 변수를 조회 밖에서도 읽으면 그 읽기는 따로 slot 등으로 세진다. (코드로 읽음 — StartFlow `_start_slots`)
- **`unknown_location`(옛 dropped_storage_ref 의 자리):** 위치를 모르는 storage 참조를 거친 읽기다. Yul 유래면 `covered_by_runtime_unsupported` 로, 아니면 버려짐으로 센다.
- `spurious_binding`: storage 파라미터가 storage 가 아닌 값에 묶인 문맥(잘못 고른 후보)이다. 그 문맥의 읽기는 실행되지 않으므로 뺀다. 판정은 묶는 순간 한다 — 인자가 자리가 아니고 값이면 그 문맥이다. 옛 감사가 끝에서 판정한 까닭(같은 frame 열쇠로 뒤늦게 온 진짜 호출이 빠짐, VERIFY_I-31 §10)은 StartFlow 에는 없다: 문맥이 호출 자리마다 따로다(Ctx, calls[(노드, 식, callee)]).
- **없어지는 kind:** `entry_eq`(바꿔 적은 이름이 곧 칸 이름), `via_call`(callee 안의 읽기가 Γ 로 직접 기록됨), `via_storage_call`·`dropped_but_covered`(돌려준 위치가 경로로 전파됨 — "callee return 식을 값으로 읽은 칸이 덮는다" 는 과대 근사가 없어짐).
- **감사의 독립성(검증 회신 2026-12-23 — 가장 중요).** 분류는 StartFlow 기록(reads·writes·lens)으로 하되, 접근을 **세는 쪽**은 StartFlow 와 독립된 목록으로 한다 — 옛 scan 의 접근 목록(또는 IR·AST 훑기)이다. 그 목록의 (노드, 식)마다 StartFlow 기록에 분류(slot·container·whole·not_input·write_no_read·위치로만 씀·spurious_binding·top_by_skipped_call 등)가 있는지 대조하고, 없으면 새 kind **`unrecorded`** 로 세어 불변식 위반으로 다룬다. 같은 기록만 보면 StartFlow 가 아예 지나가지 못한 접근은 칸 도출과 감사 둘 다에서 보이지 않아 "버려짐 0" 을 확인하는 힘이 사라지기 때문이다.
  - **기록됨의 뜻(검증 회신 2026-12-23):** scan 이 센 접근식 e 는 (ㄱ) e 자신이 StartFlow 의 읽기·쓰기·길이·위치로만 쓴 식이거나 호출식 표시이거나, (ㄴ) 기록된 식의 위치 앞부분(`.멤버`·`[ ]` 의 base 사슬 — 대괄호 안·인자 안은 아님)일 때만 기록된 것이다. 대괄호 안·인자 안의 하위 식은 각자 자기 기록이 있어야 한다(`m[s[i]]` 의 기록이 안쪽 `s[i]` 를 덮지 않는다).
  - (v24) 독립 목록 ↔ StartFlow 기록 대조의 '기록됨' 에는 조회의 받는 쪽·인자 읽기(iruse)도 든다(StartFlow `read_ids`). 그래서 `ireturn_operand` 로 남는 읽기는 버려짐이 아니다.
  - **닿지 않는 문장은 StartFlow 와 독립으로 정한다:** 그 함수 CFG 에서 진입부터 닿지 않는 노드(I71 의 죽은 문장)만 `dead_code` 다. StartFlow 의 방문 기록(node_in)으로 정하면 StartFlow 가 닿는 노드를 지나가지 못한 결함이 dead_code 로 숨는다.
  - **대조 단위의 한계:** 대조는 식(객체) 단위라 문맥(호출 자리)을 가리지 않는다. StartFlow 는 값으로 갈래를 가르지 않아 문맥마다 같은 노드를 지나므로 지금은 큰 구멍이 아니지만, 재귀 끊기처럼 문맥마다 다르게 들어가는 경우에 한 문맥에서만 빠진 기록은 잡지 못한다.
- **해석기 쪽 독립 확인 둘.** (1) test_slot_walk·test_slot_keys — 해석이 실제로 읽는 칸 ⊆ 칸(문법 파일에서 갈래를 읽는다). (2) 실행 정답지(27-24). 이 둘이 not_input 판정(Γ 가 맞는가)을 밖에서 확인하는 길이다.

### 8-4. RQ1.2 지표에 미치는 것 (검증 세션이 사용자에게 물을 수 있게)

1. 옛 감사의 "덮음" 비율과 새 감사의 비율은 단위가 다르다.
   - `not_input` 이 따로 빠진다(옛 감사에서는 덮음으로 셌다).
   - `via_call` 이 callee 안의 실제 읽기로 바뀐다.
   - 그래서 같은 함수라도 수가 달라진다. 논문 RQ1.2 에 옛 수를 쓴 곳이 있으면 v23 수로 다시 낸다(6 절 — 모든 수는 v23 으로).
2. "버려짐 0" 이라는 불변식의 뜻은 그대로다. 대상이 "위치를 모르는 읽기" 로 바뀔 뿐이다.
3. 실행되지 않는 문장의 읽기는 세지 않는다. 옛 감사는 모든 노드를 셌다.

### 8-5. 아직 구현하지 않은 것(이 초안 기준)

1. 감사 기록을 StartFlow 의 읽기에서 내는 코드. 지금 사본의 감사는 옛 scan 이 그대로 낸다(칸은 새 것).
2. 인자 없는 `arr.push()` 가 돌려주는 새 원소 참조(§2-1 의 8). StartFlow 가 아직 위치를 돌려주지 않는다. 그래서 `arr.push().x = v` 는 지금 unknown_location 이다.
3. spurious_binding 을 묶는 순간 판정하는 것.
4. struct 읽은 멤버만 칸(11 절 1).

### 8-6. 초안 뒤에 정해진 것과 남은 쟁점 (2026-12-23 새벽, 구현 세션 — 검증 전)

1. **위치를 모르는 storage 참조가 생기는 길(8-2 의 3·8-3 의 unknown_location).** 사본에서 Γ.ptr 이나 돌려준 경로가 TOP 이 되는 길은 넷이다(LOG_impl I-218 이어서 24 의 3).
   - (ㄱ) 들어가지 않는 호출(재귀·본문 없음·함수 변수·외부 호출)이 돌려준 storage 참조.
   - (ㄴ) storage 파라미터가 자리가 아닌 값에 묶인 문맥 — 잘못 고른 후보다. spurious_binding 으로 따로 센다(8-3).
   - (ㄷ) 초기화 없는 storage 지역 변수. 0.8 에서는 읽기 전에 대입해야 컴파일되므로 실제로는 대입을 만나 풀린다.
   - (ㄹ) Yul `.slot` 으로 정한 참조. covered_by_runtime_unsupported 다.
   - 삼항식으로 고른 참조는 TOP 이 아니라 두 갈래 자리의 합집합이다(§2-1 의 9, 사본에서 고침).
   - (ㄱ) 가운데 외부 호출이 돌려준 storage 참조는 Solidity 에서 생기지 않는다(외부 호출은 storage 참조를 돌려줄 수 없다). 남는 것은 재귀·본문 없음·함수 변수로 들어가지 않는 호출이다. 해석기도 이 호출에 들어가지 않는다(C-45, test_skipped_calls) — 그 참조를 거친 읽기가 해석에서도 ⊤ 이고 진입값을 읽지 않으면 칸이 필요 없으므로 버려짐이 아니라 **`top_by_skipped_call`**(덮음 쪽, 해석이 ⊤)이다. 해석기가 그 읽기에서 진입 칸을 읽는다면 그때만 진짜 버려짐이다(엔진 확인은 8-6 의 7).
2. **위치로만 쓰이는 앞부분은 읽기가 아니다(§2-2, D2-30).** 접근 사슬 `m[k()][q]`·`s[k()].a` 의 앞부분 `m[k()]`·`s[k()]` 는 위치로만 쓰인다. 그 안의 호출은 실행하되 앞부분 자체를 읽기로 남기지 않는다. 사본에서 이것을 어겨 채울 수 없는 컨테이너 칸(`stake[msg.sender]`)이 생기던 결함을 고쳤다(StartFlow `_ex_loc`, 이어서 30). 감사도 같은 기록을 보므로 그런 앞부분은 감사 대상이 아니다.
3. **열쇠 값이 시작 식 여럿인 읽기(8-2 의 1·2) — 사용자 결정 대기.** 겹칠 수 있는 열쇠에 약한 갱신을 한 뒤의 읽기는 값이 시작 식 둘 이상이다(예: `{numCp[dels[dst]], numCp[dels[src]] + 1}`). 지금 구현은 이것을 이름 없음으로 보아 뿌리 전체 칸을 낸다(SLOT_START_NAME_DESIGN 1 절 3 (ii) "이름 없음" 과 같다). 원소마다 이름 칸을 내는 안(검증 세션 권고)과 부딪쳐 검증 세션이 사용자에게 묻고 있다. 어느 쪽이든 덮기는 건전하고, 감사의 kind 는 앞쪽이면 `whole`, 뒤쪽이면 원소마다 `slot` 이다.
4. **리터럴 열쇠의 정규형 — 사용자 결정 대기(코어).** 해석기는 string 리터럴 열쇠를 소스 글자(따옴표 포함)로 견주어, 값이 같고 글자만 다른 열쇠(`m["a"]`·`m['a']`, bytes32 constant `'P'`·`"P"`)를 다른 칸으로 본다. 그 칸에 값을 넣으면 틀린 값이 나온다(lit_keys_input.py·pap_check.py, forge 대조). StartFlow 는 문자열 상수끼리를 "같을 수 있음" 으로 보아 덮기는 건전하지만 군더더기 칸을 낸다. 고치면 칸 이름도 정규형 하나로 적는다. 2,653 에서 값이 같고 글자가 다른 리터럴 열쇠는 0(B-2026-12-15-314), 같은 뿌리의 후보는 PoolAddressesProvider 9 함수다.
5. **struct 멤버(11 절 1).** 읽은 멤버만 칸이다. 사본의 칸 도출은 이미 읽은 경로만 낸다. 화면에서 같은 struct 의 다른 멤버를 접어 보여 주는 것은 프론트 일감이다.
6. **감사를 StartFlow 기록에서 내는 코드(8-5 의 1)는 아직이다.** 검증이 이 절의 kind 와 판정을 받아들이면 사본에 구현하고, test_slot_audit 의 기대(ptr·gu·mix 와 감사 kind 전부)를 이 절로 다시 쓴 뒤 검증 요청한다. 그 전까지 test_slot_audit 의 ptr·gu·mix 세 실패는 대기다.
7. **들어가지 않는 호출이 돌려준 참조의 해석(검증 회신 2 — 엔진 확인 2026-12-23, IQDebug_w23_aux/skipped_ref_check.py·skipped_ref_out.txt).** 재귀·본문 없음(abstract)·함수 변수 호출이 storage 참조를 돌려주는 세 꼴 모두, 해석기는 ⊤ 로 두지 않고 그 참조를 묶는 자리에서 "호출이 storage 위치를 반환하지 않았다"(Interpreter/Semantics/Storage.py 618) 로 **멈춘다**. 조용히 틀리지 않는다. 그래서 이 읽기는 버려짐도 `top_by_skipped_call` 도 아니고, 해석이 멈추는 자리다 — Yul `.slot` 과 같은 `covered_by_runtime_unsupported` 로 세고 까닭을 `skipped_call_storage_ref` 로 남긴다(제안). 같은 오류 문구가 I117(인자 없는 push() 의 참조)에서도 나오지만 뿌리가 다르다(그쪽은 push 의 자리가 늘 값 없음). KNOWN_ISSUES I123 으로 기록했다(2026-12-23). kind 는 `covered_by_runtime_unsupported`(까닭 `skipped_call_storage_ref`, 검증 세션 받음). **어긋남:** 케이스 쪽은 아직 까닭 있는 미지원이 아니라 completeness unsupported·까닭 `engine_error`(gen_cases.py 436–441·380–385, DECISIONS 27-17)다 — "말없이 full 이 되지 않음" 은 지켜지지만 논문에서 명시적 미지원으로 셀 수 없다. 어떻게 할지(해석기 고침 / 전용 예외로 까닭 있는 미지원 / 그대로)는 I123 과 함께 사용자 결정.
8. **RQ1.2 단위(8-4)** 는 사용자 결정이 아니다(검증 회신 2026-12-23): not_input 이 빠지는 것은 3층, 죽은 문장을 세지 않는 것은 4층에서 정한 입력 정의의 귀결이고 "버려짐 0" 의 뜻은 그대로다. 논문 RQ1.2 를 v23 수로 다시 쓸 때 단위("진입값을 읽는 접근, 닿는 코드")를 본문에 밝힌다.
