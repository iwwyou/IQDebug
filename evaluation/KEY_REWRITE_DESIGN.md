# 키 식 바꿔 쓰기·반복 인덱스 펼치기 설계 메모 (2026-12-10, 초안 — 미승인)

입력 칸을 못 채우는 경우(파일럿 d2-a.3 C0 partial 의 `unfilled`)를 줄이는 설계안이다.
값은 여전히 생성기가 코드·타입·자기 입력 값으로 정하고(27-15·27-16), 엔진은 **입력 형식**(어떤 칸을 어떤 식으로 적는가)만 바꾼다.

## 0. 용어 — 도구가 받지 못하는 칸과 생성기가 못 채운 칸

`unfilled` 사유를 둘로 나눈다(논문 서술의 축이 다르다).

- **도구 한계(`by: tool`)** — IQDebug 가 그 칸을 입력으로 받을 형식이 없다. 사용자도 넣을 수 없으므로 도구의 입력 표현력 한계로 보고한다.
  예: 동적 bytes·string 값(33), storage 참조 파라미터의 가리킬 위치 후보 없음(9), string 파라미터 키 거부(RBAC 1), bytes32 리터럴 키가 반영되지 않는 결함(§3), engine_error(`unsupported`).
- **생성기 한계(`by: generator`)** — 도구는 받는다(사용자가 (+)로 구체 키 칸을 만들 수 있다). 실험용 생성기가 키나 값을 정할 규칙이 없을 뿐이다. 실험 설정의 한계로 보고한다.
  예: 지역변수 인덱스(89), mapping 전체 칸(24), 키 안의 함수 호출(1), 해시 키.

케이스 필드: `unfilled[].by` 추가(생성기 판 올림). 집계는 partial 안에서 둘을 나눠 센다.

## 1. 키 식 바꿔 쓰기 (엔진 — 칸 도출)

진입 시점 이름으로 적을 수 없는 키를 **구문만으로** 진입 시점 식으로 바꿔 쓴다. 값 해석은 하지 않는다.

1. 지역변수 정의 따라가기 — `uint c = ownerToNFTokenCount[_to]; … m[_to][c]` → `m[_to][ownerToNFTokenCount[_to]]`.
   지역변수가 한 번만 정의되고 그 사이에 다시 대입되지 않을 때.
2. 갈래 없는 callee 본문 펼치기 — `_roles[getRoleAdmin(role)]` → `_roles[_roles[role].adminRole]`.
   callee 선택은 엔진 규칙(27-11 `inline_call` 과 같은 조건: callee 하나, modifier 없음, 직선 본문, 중첩 깊이 제한).
3. 적용 조건(건전성) — 바꿔 쓴 식이 읽는 진입 이름이 그 접근보다 **먼저 쓰였을 수 있으면** 바꾸지 않는다(27-12 `written_before` 와 같은 순서 기반 판정).
   이때는 지금처럼 템플릿 칸으로 남긴다.
4. 결과는 중첩 키 칸이다. `match_slot` 은 이미 진입 시점에 부작용 없이 평가되는 키 식을 받는다(`[address(vaderPairs[0])]`).
   생성기는 안쪽 칸에 자기가 넣은 값으로 바깥 키를 정하고 `storage_paths` 가 slot 을 계산한다 — 엔진 값은 쓰지 않는다.

손댈 곳: `engine_api._derive_debug_slots`(라벨 번역), `Analyzer/EntryEquiv.py`. 코어 목록 밖이지만 승인 대상.
z3 계획기 쪽 `inline_call`·`written_before` 코드를 옮겨 쓸 수 있는지 먼저 본다(27-13 정리 대상과 겹친다).

**2026-12-10 구현(사용자 승인).** 기존 진입 시점 동등 라벨(`lab(eq=True)`, 2026-12-02 — 갈래 없는 `return E;` 호출 펼치기)에 다음을 더했다.
- `local_value_def`·`eq_local`: 동등 라벨에서 값 지역변수 → 초기화식(한 번만 정의, `written_names` 에 없음, storage 포인터·이름 있는 반환·파라미터 제외 — 루프 index 는 다시 쓰이므로 자동 제외).
- 타깃 지역변수 키 칸(`requiresIndex`)에도 `entryKey` 를 붙인다(예전엔 호출 키 칸만).
- callee 지역변수 키(예전 = 라벨 None → mapping 전체 칸)는 동등 라벨을 칸 키로 쓴다(`list[to][count[to]]`).
- "먼저 쓰임" 판정(`eq_stale`): 동등 라벨의 index 가 읽는 진입 이름 ∩ (접근 지점 전 쓰기 `before` ∪ 호출 쪽 문맥 `pre`) ≠ ∅ 이면 동등이 아니다 —
  entryKey 를 지우고 새 칸을 만들지 않는다. 판정은 모든 호출 문맥이 모인 뒤(`finalize_entry_eq`). 호출 쪽 `pre` 는 예전엔 조건 수집 때만 만들었고
  이제 늘 만들되 계산은 쓰일 때 한다(`pre_own`). 같은 뿌리에 먼저 쓰인 문맥이 하나라도 있으면 새 칸을 만들지 않는다(I33 을 키우지 않게).
- 입력은 여전히 진입 시점 칸에 대한 제약이라 건전성은 판정과 무관하다 — 판정은 "그 칸이 실제 접근을 덮는가"(완전성 표시)를 위한 것이다.
- 생성기(`make_cases`): `_entry_names_ok` 가 다른 칸 경로 index(`_roles[role].adminRole`)를 받고, `_key_value` 가 `칸 ± 상수` 를 계산한다(생성기 d2-a.4).
- 회귀 `temp/test_key_rewrite.py`(14 검사). 파일럿 C0: partial 64 → 60, full 101 → 105. 빈 칸 지역 index 89 → 87, 호출 키 1 → 0, mapping 전체 24 → 22
  (grantRole·ve._mint 가 full, ERC721Enumerable `_ownedTokens[from][_ownedTokensIndex[tokenId]]`·Tribe `allowances[src][msg.sender]`·Consideration `_nonces` 가 채워짐).
  드러난 별개 결함: 괄호 접근 `(m[a])[b]` 의 바깥 index 누락(KNOWN_ISSUES I35).
- 남은 빈 칸의 대부분(지역 index 87)은 루프 index 라 §2 대상이다.

**2026-12-10 §2 구현(사용자 승인).**
- 엔진 `loop_var_info`: 접근 지점을 본문에 둔 `for` 의 머리를 구문으로 읽는다 — `for_init_<줄>`(정수 리터럴 초기값, 초기값 없으면 0)·`for_cond_<줄>`
  (`i < B`·`i <= B`·뒤집힌 꼴)·`for_incr_<줄>`(`i++`·`i += k`, 증가만), 본문이 i 를 다시 쓰지 않을 때만. 동등 라벨에서 반복 변수는 자리표시자로 남고
  끝 값 B 는 진입 시점 동등 라벨로 옮긴다(`rs.length` → `ids[r].length`). 끝 값이 반복 전·중에 쓰였을 수 있으면(push 등) 머리를 쓰지 않는다.
- 슬롯 필드 `loopIndex = [{var, init, step, op, bound}]`(프론트 `result.ts` 같이), `requiresIndex = true`. 키 템플릿 = entryKey ?? key.
- 호출 인자로 넘긴 반복 원소(`_claimable(rs[i])`)는 callee 접근의 동등 라벨까지 반복 정보를 가져간다(`_EqMap.loops`).
- 같은 날 보강: 지역 storage 포인터(다시 묶이지 않으면 그 위치 식), 기반 이름 호출 `B.f()`, `require`/`assert` 가드 뒤 `return E;` 인 getter
  (`EntryEquiv.guarded_return_expr` — 27-11 의 직선 본문 조건), "먼저 쓰임" 판정에 storage 배열 `push`·`pop` 을 쓰기로 셈(예전엔 빠져 z3 `written_before` 에도 구멍이었다).
  새 동등 라벨 칸은 상태변수 뿌리에만 만든다(파라미터 배열은 원소 입력이 이미 덮는다).
- 생성기 `_assign_loop`: 끝 값 = 정수 리터럴·이 케이스가 넣은 배열 길이(`.length`)·값을 준 칸. init 부터 step 씩 끝 값 전까지, 축 곱 최대 8(넘으면 unfilled 표시).
  다른 칸을 다 채운 뒤에 처리한다.
- 회귀 `temp/test_key_rewrite.py`(24 검사). 파일럿 C0(d2-a.4 → d2-a.5): partial 60 → 54, full 105 → 111. 지역 index 빈 칸 87 → 54, mapping 전체 22 → 21.
  full 로 바뀐 함수: AOC_BEP.updateUserInfo, Comptroller.getAccountLiquidity, ERC1155.balanceOfBatch, ERC721Enumerable._addTokenToOwnerEnumeration, Keep3rV2OracleFactory.work.
  부분 해소: Governor propose 3 케이스(`proposals[latestProposalIds[msg.sender]].*`), Payments.activePaymentBalances, ERC721Enumerable._removeTokenFromOwnerEnumeration.
  맞게 남은 것: Governor `proposals[proposalCount]`(`proposalCount++` 뒤 — 먼저 쓰임), `holders.at(i)`(using-for 라이브러리 호출), `ecrecover` 결과 키.

## 2. 반복 인덱스 펼치기 (엔진 — 형식 / 생성기 — 키)

`for (i = c0; i OP B; i += k)` 머리를 구문으로 읽어 인덱스가 가질 값을 정한다. 값 해석 없이 식만 본다.

1. 조건 — 초기값 c0 과 증가량 k 가 상수, 본문이 i 를 대입하지 않음(break·continue 는 허용), B 가 상수이거나 진입 시점 식
   (예: `assets.length`, `assets = accountAssets[account]`)이고 반복 중 B 가 쓰이지 않음.
2. 엔진 형식 — 칸에 반복 정보를 붙인다(예: `loopIndex: {var: i, init: 1, step: 1, op: "<=", bound: "4" | "accountAssets[account].length"}`).
   UI 에서는 (+) 를 눌렀을 때 이 정보로 키 후보를 보여 준다.
3. 생성기 키 — c0, c0+k, … 를 B 까지. B 가 진입 시점 식이면 생성기가 넣은 값(배열 길이 3 등)으로 정한다.
   상한은 정적 배열 규칙(15)과 같이 8. 상한에 걸리면 완전성은 partial(`by: generator`).
   키 식 안의 i 가 배열 원소를 거치면(`markets[address(assets[i])]`) 원소 값도 생성기가 넣은 값이다(Comptroller).
4. 조건을 못 맞추면(while·i 재대입·중첩 의존) 템플릿으로 남는다.

엔진 확인(2026-12-10 시험, scratchpad `probe_litkeys2.py`): `levels[1..3]` 구체 키 칸을 넣으면 반복 안 `levels[i]` 접근이 그 값을 쓴다
(ts=5 → `require(l == 3)` 실패로 정상 종료 불가, ts=25 → 정상 종료 가능). 넣지 않은 키는 ⊤ — 건전성 유지.

## 3. 발견한 결함 — bytes32 리터럴 키 칸이 반영되지 않는다 (코어)

- 재현: `mapping(bytes32 => uint) bval; bytes32 a = admin[r]; require(bval[a] <= 5)` 에 `bval[0x22…]` 를 3·9 로 넣어도 결과가 같다(⊤).
- 원인(확인): 디버그 입력의 리터럴 키는 `Storage.resolve`(debug) 에서 정수로 평가돼 키 문자열이 **10진 정수**
  (`'15378636…'`)가 된다. 실행 중 bytes32 값으로 찾는 키는 `_concrete_key(BytesSet)` = `str(BytesSet)` =
  `'BytesSet({0x2200…}, size=32)'` 이다. 두 문자열이 달라 다른 칸이 된다.
  `Storage._coerce_key` 가 address 키에는 정수 → 주소 집합으로 맞추지만 bytesN 키에는 맞추지 않는다.
- 같은 원인으로 일반 해석에서도 상수 키(`m[K]`)와 값 키(`m[r]`, r = K)가 다른 문자열이 될 수 있다.
  시험(`probe_b32alias.py`)은 정상 종료 가능(건전)으로 나왔다 — 정밀도 손실인지 별칭 처리 덕인지는 아직 가르지 않았다.
- 고칠 방향(승인 필요, `Interpreter/Semantics/Storage.py` 코어): `_coerce_key` 에서 bytesN 키 타입이면 정수를 그 크기의 BytesSet 단일값으로 맞추고,
  키 문자열 정규형을 하나로(표시용 `__str__` 에 기대지 않는 키 함수) 둔다. `str(BytesSet)` 은 1000 미만 값을 10진으로 적어 정규형으로 부적합하다.
- 회귀: uint·address·bytes32·bytes4 키 × (리터럴 입력 / 상수 키 / 파라미터 키) 조합, forge 실측 대조.
- **2026-12-10 수정 완료(사용자 승인)** — `_coerce_key` bytesN 맞춤 + `_key_point` BytesSet 키 읽기. KNOWN_ISSUES I34, 회귀 `temp/test_bytes_keys.py`.
  정규형은 표시 함수 `BytesSet.__str__` 을 그대로 쓴다(양쪽이 같은 함수라 일치) — 별도 키 함수로 바꾸는 것은 범위 밖으로 남겼다.
  별칭 시험의 "정상 종료 가능"은 정밀도 손실이었다: 소스 리터럴 키 `m[0x22…]` 와 `m[r]` 이 같은 칸으로 묶이지 않았다(수정 뒤 정상 종료 불가로 정확).

## 4. 순서

1. §3 결함 수정(코어 승인) — AccessControl 계열 역할 키가 bytes32 라 §1 이 여기에 막힌다.
2. §1 키 식 바꿔 쓰기 — 회귀 테스트(지역 정의·getter 펼치기·먼저 쓰인 경우 거부) 후 파일럿 재생성, `unfilled` 감소 측정.
3. §2 반복 인덱스 펼치기 — 엔진 형식 + 생성기 키 규칙, 파일럿 측정.
4. §0 `unfilled[].by` 분류 — 생성기만 고치면 되므로 언제든.
5. I33 표시 수정(제안 (3))은 §1·§2 뒤에도 남는 번역 불가 접근에만 적용 — 그때 빈도를 다시 센다.

## 5. 2026-12-10 마무리 (사용자 승인 — §0·I33·I35·(+) UI)

- §0 `by` 분류: 생성기 d2-a.6. 빈 칸마다 `code`·`by`(분류표 `make_cases.UNFILLED_CODES`), CSV `evaluation/Dataset/export_cases_csv.py`
  (`cases_v2/_export/unfilled.csv`·`cases.csv`). 회귀 `test_gen_cases`(분류표 13 검사).
- I33: 옮길 수 없는 접근이 남은 뿌리는 키 칸이 있어도 전체 칸을 남긴다(순수 대입 왼쪽 제외) — KNOWN_ISSUES I33 해결.
- I35: 원소 하나인 괄호 식을 접근 사슬에서 벗긴다 — KNOWN_ISSUES I35 해결.
- (+) UI: `frontend/src/debug/slotTemplate.ts` `suggestKeys` — loopIndex 가 있으면 반복 머리대로 다음 키(`levels[1].start` → `levels[2].start`),
  없고 entryKey 가 있으면 진입 시점 키를 먼저 제안. 끝 값이 리터럴이면 "+ 반복 칸 N개" 로 한 번에. 칸 아래에 형식 힌트
  (`반복 i = 1 … i <= 4`, `진입 시점 키: …`). 값은 정하지 않는다. 회귀 `frontend/test/slotTemplate.test.ts`(`npm run test:nav`).
  남은 것: 키 자리의 타입 표시·자동완성(엔진이 키 타입을 슬롯에 싣지 않는다 — 필요하면 `keyTypes` 필드 추가).

## 6. 2026-12-10 Pool·Tribe 조사 뒤 (DECISIONS 27-19)

- Tribe `_moveDelegates`: B 쪽 읽기 `checkpoints[B][numCheckpoints[B] - 1]` 이 앞의 `numCheckpoints[A]` 쓰기 때문에 뿌리 단위로 거절됐다 →
  쓰기 키 채널(`wl_*`, before/pre 와 같은 순서 규칙)로 (뿌리, 키) 를 나르고, 키를 다 알면 `distinctFrom` 으로 생성기에 넘긴다. 처음엔 순서 없이
  모았다가 뒤의 쓰기(`numCheckpoints[B] = …`)가 충돌로 잡혀 순서 있는 채널로 바꿨다. 파일럿: Tribe.transferFrom 4 케이스 partial → full.
- Pool `calculateUserAccountData`: (나) 구조체 생성 인자 투영으로 `_eModeCategories[_usersEModeCategory[user]]`, while·`vars.i`·1 씩 규칙과
  반복 안 멤버 대입으로 `_reservesList[k]` 키(끝 값 `_reservesCount` — C0 값이 8 을 넘어 `loop_cap`). `_reserves[...]` 는 storage 포인터
  `currentReserve` 의 using-for 호출(`configuration.getParams()`)로만 읽혀 남는다.
- 함께 고친 원래 결함: 배열 리터럴 인자가 `xs[[1]]` 칸이 되던 것, 라이브러리 파라미터 이름이 같은 이름 상태변수의 전체 칸으로 새던 것(이름 충돌),
  같은 이름 `i` 의 뒤 반복 쓰기가 앞 반복 머리를 막던 것.
