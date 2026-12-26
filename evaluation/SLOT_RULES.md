# slot을 만드는 규칙 모음 (v24 코드 기준, 2026-12-27)

이 글은 2026-12-19 판(`evaluation/SLOT_RULES.md`, sha256 앞자리 b229d155b92c, 머리말 "지금 코드 기준, 2026-12-19")을 대신한다. 그 판은 v23 이전 엔진(식을 문법으로 훑고 불린 함수의 이름을 바꿔 쓰던 판)을 적었다. 이 판은 v23 칸 도출(`Analyzer/StartFlow.py` + `Analyzer/StartNames.py`)을 적는다. v23 판을 쓸 때의 엔진 지문은 fdc259f8892b 였다. v24(2026-12-26–27, MERGE_LIST_9)에서 바뀐 규칙은 본문의 그 절과 12 절 끝의 'v24' 에 적었고, 지금 엔진 지문은 9ba6f6bb117c 이다.

이 글은 함수 하나를 디버깅할 때 **어떤 입력 칸(slot)이 저절로 생기는지**를 빠짐없이 모은 목록이다. 논문 아티팩트의 규칙 표가 이 글을 바탕으로 한다.

읽는 법은 이렇다.

- **대상 함수**는 개발자가 디버깅하려고 고른 함수, **불린 함수**는 그 안에서 (몇 단계든) 불리는 함수다.
- 예의 화살표 오른쪽이 생기는 slot이다. `balances[a]`처럼 코드 글자로 쓴다.
- 예마다 출처를 붙였다.
  - **[시험 `파일` 「경우」]** 는 그 시험 파일의 그 경우가 실제로 돌아 기대값과 맞은 것이다. 시험들은 지문 9ba6f6bb117c 의 본 폴더 회귀 전체(134 개 — 통과 133·건너뜀 1, 새 실패 0 — LOG_impl I-2026-12-24-218 이어서 208)에서 돌았다(v23 판은 지문 fdc259f8892b 의 117 개, 이어서 130).
  - **[검증 실행 기록]** 은 시험 파일이 아니라 검증 세션이 탐침으로 돌린 결과를 적은 기록이다(출처를 함께 적는다).
  - **(코드로 읽음 — 위치)** 는 돌려 보지 않고 코드만 읽고 적은 것이다.
- 코드 위치는 따로 적지 않으면 지금 본 폴더 파일의 줄 번호다. 모아 둔 표는 맨 끝 "근거"에 있다.
- 지금 코드가 잘못하거나 정밀도를 잃는 것, 설계 문서와 코드가 다른 곳은 본문에 섞지 않고 11절에 모았다. 옛 판과 달라진 것은 12절에 하나씩 적었다.

---

## 0. 한눈에 보기

규칙 전체는 다음 한 문장에서 나온다.

> 대상 함수가 실행되는 동안 값을 **읽는 자리마다**, 그 자리가 **함수가 시작할 때의 값을 볼 수 있으면** slot을 하나 만든다. 이름은 그 자리를 **함수가 시작할 때의 식**(시작할 때 있는 이름과 상수만으로 적은 식)으로 적는다.

이 한 문장을 엔진은 **이름 맥락 Γ** 하나로 계산한다. Γ 는 이름(자리)마다 "지금 값이 될 수 있는 시작 식들의 모음"을 들고 있다. 엔진이 만든 CFG 위로 Γ 를 문장 차례대로 흘리고(고정점), 읽는 자리마다 그때의 Γ 를 남긴다. 그 기록에서 두 가지를 묻는다.

1. **입력인가.** 읽는 자리의 모음에 그 자리 자신의 시작 값이 들어 있으면 입력이다. 들어 있지 않으면(함수가 이미 덮어썼으면) slot이 아니다.
2. **이름은 무엇인가.** 자리의 열쇠(index)마다 모음이 시작 식 하나이면 그 글로 적는다. 하나로 정해지지 않는 열쇠가 있으면 그 뿌리의 **전체 칸**이 남는다.

여기서 아홉 묶음의 규칙이 갈라진다.

1. **어디를 훑는가.** 대상 함수에서 진입부터 닿는 모든 문장과, 그 안에서 들어가는 함수·modifier 의 문장. (1절)
2. **값의 모음 Γ.** 대입·선언·갈래·반복·열쇠 있는 쓰기·포인터·memory 를 어떻게 따라가는가. (2절)
3. **호출.** 들어가는 함수, 인자 묶기, 반환값, 들어가지 않는 호출의 ★ 규칙. (3절)
4. **입력 판정.** 읽기와 쓰기. 쓰기만 하는 곳은 slot이 아니다. (4절)
5. **이름이 없을 때.** 전체 칸, 반복 변수 자리표시자, 자리를 모르는 참조. (5절) 이름 없는 외부 반환은 v24 에서 없어졌다 — 소스 자리마다 `글#k` 칸이 값을 받는다(7.4 의 5) (근거: DECISIONS 73 — 통째 조회·자리 번호 이름, IRETURN_WHOLE_DESIGN 2.3·2.4).
6. **거르고 합치기.** (6절)
7. **종류와 모양.** GlobalVar, Param, StateVar, IReturn. (7절)
8. **넣을 수 있는 값.** (8절)
9. **한도와 명시적 멈춤.** (9절, 10절)

slot은 **코드만 보고** 만든다. 조건식의 값은 보지 않는다. 그래서 늘 거짓인 갈래(`if (false) { … }`)의 읽기도 slot이 된다. 다만 진입부터 CFG 로 닿지 않는 문장(`return;` 뒤의 문장)은 지나가지 않으므로 slot이 생기지 않는다 (코드로 읽음 — `StartNames.run` 598–647 가 진입 노드에서만 출발).

---

## 1. 어디를 훑는가

### 1.1 흐름의 뼈대

1. 대상 함수의 CFG 위로 Γ 를 앞으로 흘린다. 처음 Γ 는 비어 있다(모든 이름이 자기 시작 값). 반복문은 고정점까지 돈다. (코드로 읽음 — `StartFlow.run_target` 365, `StartFlow.body` 2153–2266, `StartNames.run` 598)
2. 노드마다 그 노드의 문장을 차례대로 지나가고, 그다음 조건식을 지나간다. require 의 문구 식(`message_expr`)도 지나간다 (코드로 읽음 — `StartFlow.body` 2211–2232). revert 의 문자열 문구는 지나가지 않는다 (코드로 읽음 — `IrWalk` 의 `string_literal` 24).
3. 한 문장 안의 차례는 해석기와 같은 실행 순서다. 이항식은 오른쪽을 먼저, 대입은 오른쪽 → 왼쪽 자리 순서다 (코드로 읽음 — `StartFlow.ex` 720–724, `assign` 913–917).
4. 읽은 자리마다 (식, 그때의 Γ)를 남기고, 흐름이 끝난 뒤 그 기록을 하나씩 판정한다 (코드로 읽음 — `StartFlow._val` 565–568, `_start_slots` 2605).

### 1.2 문법으로 본 빠짐없음

`Solidity.g4` 의 식 갈래와 문장 갈래 모두에서, 그 자리의 식이 읽는 것이 slot이 된다. 대상 함수 안과 불린 함수 안 양쪽 모두 그렇다. [시험 `test_slot_walk` — 문법 파일에서 갈래를 읽어 예제 표와 견주고, 자리마다 서로 다른 상태변수를 읽는 함수를 넣어 칸이 있는지 본다]

예제 표에서 옛 판이 빠뜨리던 갈래가 v23 에서는 모두 훑어진다(같은 시험).

- 호출 옵션: `this.pay{value: u(), gas: u()}(u())`, `a.call{value: u()}("")` — 옵션 식 안의 읽기도 slot.
- 식만 있는 문장: `t() && put(u());`, `t() ? put(u()) : put(u());`
- modifier 인자: `function f() public lim(u()) { … }` 에서 `u()` 가 읽는 것.
- 겹친 식 60 개(무작위), 깊이 5·7·12 의 호출 사슬, 재귀 세 꼴.

### 1.3 식의 갈래가 하는 일

slot이 될 수 있는 것은 여전히 **접근 경로**(이름 `x`, 멤버 `e.m`, 원소 `e[i]`)와 **외부 조회의 반환값**이다. 나머지 갈래는 안쪽 식을 지나갈 뿐이다. 경로는 가장 긴 것만 slot이다. 앞부분은 위치로만 쓰인다.

- `checkpoints[k(p)][q]` → `checkpoints[p][q]`, 그리고 앞부분 `checkpoints[k(p)]` 는 읽기가 아니다. [시험 `test_start_flow` 「열쇠에 호출이 든 접근의 앞부분(index)은 읽기가 아니다」·「열쇠에 호출이 든 접근 — 끝의 읽기 이름」]
- `ss[k(p)].a` 의 앞부분 `ss[k(p)]` 도 읽기가 아니다. [시험 `test_start_flow` 「열쇠에 호출이 든 접근의 앞부분(member)은 읽기가 아니다」]

갈래마다의 처리 가운데 옛 판과 다른 것은 이렇다.

1. `&&`·`||` 는 오른쪽이 실행될 수도 안 될 수도 있으므로 두 길의 Γ 를 합친다. 삼항식도 두 갈래를 합친다 (코드로 읽음 — `StartFlow.ex` 699–713).
2. 삼항식의 값은 조건·두 갈래가 모두 시작 식 하나이면 `c ? a : b` 글 하나다(이름이 된다), 아니면 두 갈래의 합집합이다 (코드로 읽음 — `_ternary` 185–193). 외부 호출의 받는 쪽 `(y > 0 ? t : u).m(2, x)` → `(y > 0 ? t : u).m(2,x)` [시험 `test_ireturn_sites` — 받는 쪽 `tern`].
3. `++`·`--`·`delete`·대입은 쓰기다(2절).
4. 호출은 3절.

### 1.4 식이 놓이는 자리

선언의 초기화식, 대입의 양쪽(왼쪽은 열쇠만 읽음), `return`, 조건식(`if`·`while`·`for`·`do while`·`require`·`assert`), `emit` 의 인자, `revert 이름(인자)` 의 인자, require 의 문구 식, `try` 의 호출식과 두 블록, `for` 의 초기화와 증감, 식만 있는 문장 — 모두 지나간다. [시험 `test_slot_walk` 의 STMT 표] require 문구는 (코드로 읽음 — `StartFlow.body` 2230–2232).

이름만 적은 문장(`x;`, 예: Comptroller `*Verify` 의 `cToken;`)은 CFG 에 문장이 생기지 않는다. visitor 가 `IdentifierExpContext` 를 `ContractAnalyzer.process_identifier_expression`(2383–2404)으로 보내고(`EnhancedSolidityVisitor` 의 `IdentifierExpContext` 1774–1775), 거기서는 modifier 의 `_` 만 처리한다. 그래서 칸 도출도 해석기도 이 이름을 읽지 않는다(파라미터라면 4.6 의 읽지 않는 파라미터다). (코드로 읽음)

- modifier 인자는 함수에 들어올 때 대상 문맥에서 계산하고, modifier 의 파라미터는 그 값으로 묶는다. `onlyRole(a) onlyRole(b)` 를 단 함수가 `roles[role][msg.sender]` 를 읽으면 → `roles[a][msg.sender]`, `roles[b][msg.sender]`, `a`, `b`, `msg.sender` [시험 `test_v23_slots` 「(바)」]
- 반복문 안에서 부른 함수의 본문도 따라간다. `for (…) { _credit(a, 1); }` → `bal[a]`(입력이다. 값은 바퀴마다 자라 이름이 없지만 칸 이름은 경로 글 `bal[a]` 다) [시험 `test_start_flow` 「반복문 안에서 부른 함수」]
- assembly 는 2.10·3.8.

---

## 2. 값의 모음 Γ

### 2.1 모음과 이름

1. Γ 의 값은 **시작 식들의 모음**이다. 시작 식은 시작할 때 있는 이름(대상 파라미터, 상태변수, `msg.…`·`block.…`·`tx.…`)과 상수로만 적은 식이다. 시작 식으로 적을 수 없는 값은 **★** 하나로 적는다 (코드로 읽음 — `StartNames` 1–14·`MAX_SET`·`STAR` 38–39).
2. Γ 에 없는 자리는 시작 값 그대로다 — 모음 {자기}. [시험 `test_start_names_domain` 「없는 자리 = 시작 값 {자기}」]
3. **이름은 모음이 시작 식 하나(★ 아님)일 때만** 선다. 그 밖(둘 이상, ★ 포함)이면 이름이 없다. [시험 `test_start_names_domain` 「★: 이름은 시작 식 하나일 때만」]
4. 식의 값은 원소마다 계산한다. 식 안의 이름마다 그 모음의 원소를 넣어 글을 만든다. 하나라도 ★ 이면 ★ 다 (코드로 읽음 — `_combine` 142–159).
5. 모음이 상한 8 을 넘으면 자기 시작 값만 남기고 나머지를 ★ 하나로 접는다. 그래서 상한을 몇으로 잡아도 이름·입력 판정이 같다. [시험 `test_start_names_domain` 「★: 상한 2 와 8 의 이름·입력 결과가 같고 ⊤ 가 나오지 않는다」, `test_start_flow` 「모음이 커지면 접는다」 — `cnt` 에 9 갈래로 다른 상수를 쓰면 `cnt` 읽기는 입력이고 그 값은 이름이 없다]

이 글에서 "값의 이름이 없다" 는 그 자리의 모음이 시작 식 하나가 아니라는 뜻이다. 그 자리 자신의 칸은 입력이면 여전히 생긴다(칸 이름은 경로 글이다). 이름이 없는 값을 **열쇠로 쓰는** 다른 자리가 전체 칸이 된다(5.1).

### 2.2 대입·선언·복합 대입

1. **바뀐 이름을 따라간다.** `owner = a; y = bal[owner];` → `bal[a]` [시험 `test_start_flow` 「(나) 바뀐 이름」]
2. **담아 둔 지역변수도 따라간다.** `address old = owner; owner = a; y = bal[old];` → `bal[owner]`(시작할 때의 owner) [시험 `test_start_flow` 「(가) 담아 둔 지역변수」]
3. `x op= e` 는 `x op e`, `x++` 는 `x + 1` 이다. `cnt += d; y = m[cnt];` → `m[cnt + d]`, `cnt++; y = m[cnt];` → `m[cnt + 1]` [시험 `test_start_flow` 「x op= e」·「x++ 뒤의 열쇠」]
4. 튜플 대입은 성분마다. `(u, v) = (q, p); y = m[u];` → `m[q]` [시험 `test_start_flow` 「튜플 대입」]
5. 대입은 모음 전체를 넘긴다. Γ(y) = {a, b} 이면 `x = y` 뒤 Γ(x) = {a, b}(이름 없음). [시험 `test_start_names_domain` 「대입은 모음 전체를 넘긴다」]
6. `delete x` 는 x 의 타입대로 기본값을 쓴다(2.9). `delete owner; y = bal[owner];` → `bal[address(0)]` [시험 `test_start_flow` 「delete 는 0」]
7. 초기화식 없는 값 지역변수는 그 타입의 0 이다. `uint256 t; t++; y = g[t];` → `g[1]` [시험 `test_const_fold` 「incr」]
8. **가리는 선언의 초기화식은 바깥 이름을 읽는다**(이름은 선언 문장 뒤부터 보인다, DECISIONS D2 절 70). `uint256 tot = tot + 1;` → 칸 `tot` [시험 `test_shadow_init`] — KNOWN_ISSUES I134

### 2.3 갈래와 반복

1. 갈래가 합쳐지면 합집합이다. `if (c) owner = a; else owner = b;` 뒤 `owner` → 이름 없음 [시험 `test_start_flow` 「두 갈래가 다르면 이름 없음」]. 한 갈래만 바꾸면 {owner, a} — 입력이고 이름 없음 [시험 같은 파일 「한 갈래만 바꾸면 입력이고 이름 없음」].
2. `return`·`revert`·`require` 실패로 끝난 길은 뒤에서 합치지 않는다. `if (c) { owner = a; revert(); } y = bal[owner];` → `bal[owner]` [시험 `test_start_flow` 「되돌림으로 끝난 길은 합치지 않는다」]
3. 반복 머리에서는 세 번까지 합치기만 하고, 그 뒤에도 모음이 자라면 넓힌다 — 자기 시작 값은 남기고 나머지는 ★ 하나 (코드로 읽음 — `StartNames.WIDEN_AFTER` 594, `widen`·`_widen` 564–590).
   - 반복에서 자라는 값은 이름이 없다: `uint256 t = 0; for (…) { t += m[i]; } y = numCheckpoints[t];` → 전체 칸 `numCheckpoints` [시험 `test_start_flow` 「반복에서 자라는 값은 이름도 입력도 아니다」]
   - 반복에서 같은 값을 다시 쓰면 자라지 않으므로 이름이 선다: `owner = a; for (…) { owner = a; } y = bal[owner];` → `bal[a]` [시험 `test_start_flow` 「반복에서 바뀌지 않는 대입은 이름이 선다」]
   - `total = 0;` 뒤 반복 `+=` 의 total 은 {★} — 입력이 아니다. 시작 값에서 바로 `+=` 하면 {t, ★} — 입력이다. [시험 `test_start_names_domain` 「★: total = 0 뒤 반복 += …」·「★: 시작 값에서 반복 += …」]
4. `try` 의 catch 쪽은 호출 전의 Γ 다. `try this.g2() { } catch { } y = bal[owner];`(g2 는 `owner = admin`) → `owner` 는 입력이고 이름 없음 [시험 `test_start_flow` 「try 의 catch 쪽은 호출 전 Γ」]
5. do-while 은 앞 바퀴 사본과 본문을 노드마다 따로 본다. `do { x = m[idf(n)]; n = 0; } while (x > 0);` → `m[n]`, `m[0]` [시험 `test_start_flow` 「do-while 앞 바퀴와 본문의 열쇠 안 호출 값」]

### 2.4 열쇠가 있는 쓰기 — 강한 쓰기와 약한 쓰기

1. 같은 열쇠 글로 쓰면 강하게 덮는다. `bal[a] = 0; y = m[bal[a]];` → `m[0]`(그리고 `bal[a]` 는 입력이 아님) [시험 `test_start_flow` 「같은 열쇠는 강한 갱신」]
2. **확실히 다른 열쇠는 서로 다른 상수뿐**이다(정수·bool, 형변환을 벗긴 값). 그 밖의 열쇠로 쓰면 겹칠 수 있는 자리에 **약하게** 더한다(자기 시작 값은 남는다). (코드로 읽음 — `StartNames.keys_may_equal` 150–157) [시험 `test_start_names_domain` 「서로 다른 상수 = 겹치지 않음」·「이름·식 = 겹칠 수 있음」(`a+1` 과 `a+2` 도 겹칠 수 있음)]
   - `m[1] = 5; y = m[2];` → `m[2]` [시험 `test_start_flow` 「(다) 서로 다른 상수 열쇠는 그대로」]
   - `numCheckpoints[a] = 1; y = checkpoints[b][numCheckpoints[b] - 1];` → `numCheckpoints[b]` 칸은 있다(입력). 그 값 {numCheckpoints[b], 1} 은 시작 식 하나가 아니므로, 그 값을 열쇠로 쓰는 `checkpoints[b][…]` 는 전체 칸 `checkpoints` [시험 `test_start_flow` 「(다) 겹칠 수 있는 열쇠 — 약한 갱신」·「(다) 그 열쇠로 읽는 칸은 이름이 없다」]. 후보가 둘 이상이면 이름이 없다는 원칙에 예외를 두지 않는다(DECISIONS 60).
3. 열쇠를 하나로 정할 수 없는 쓰기(`m[?]`)는 그 뿌리의 모든 자리에 약하게 더한다. [시험 `test_start_names_domain` 「ANY 열쇠 쓰기 = 모든 항목에 약하게」]
4. 통째로 쓴 뒤 멤버를 읽으면 쓴 값의 멤버다. 멤버만 쓴 뒤 통째로 읽으면 {자기, ★} 다(입력). [시험 `test_start_names_domain` 「통째로 쓴 뒤 멤버 = 시작 식의 멤버」·「★ 멤버만 쓴 뒤 통째 읽기 = {s, ★}」]
5. **상태 깃발 뒤의 강한 쓰기는 쓴 값이다**(DECISIONS D2 절 68). 상태 전체에 ★ 를 더하는 일(2.10·3.7 의 `sstore`·`delegatecall` 류, 들어가지 않는 비-view 호출, 자리를 모르는 쓰기)
   뒤에 열쇠가 정해진 자리를 강하게 쓰면, 그 자리(와 그 아래)를 읽을 때 ★ 를 다시 붙이지 않는다. 깃발이 다시 서면 다시 ★ 다. 두 갈래를 합칠 때는 둘 다 깃발이면
   두 쪽 모두 강하게 쓴 자리만, 한쪽만 깃발이면 그쪽에서 강하게 쓴 자리를 그대로 둔다(합친 값이 시작 식 하나여야 이름이 선다 — 2.1 의 3). (코드로 읽음 — `StartNames.Gamma.fresh`·`_fresh_cover`·`_join`,
   memo 를 다시 쓸 때 `StartFlow._apply` 의 `havocked`) [시험 `test_havoc_fresh` 17 단언, `test_yul_cast` 「storeThenWrite」·「writeThenStore」·「joinBoth」·「joinBothOneWrite」·「joinOne」·「viaCallee」·「memoReflag」] — KNOWN_ISSUES I132

### 2.5 storage 참조

1. 지역 storage 포인터는 가리킬 수 있는 경로들을 Γ.ptr 에 둔다. 포인터로 읽고 쓰면 그 경로로 읽고 쓴다. `S storage s = ss[k]; s.a = p; y = m[ss[k].a];` → `m[p]` [시험 `test_start_flow` 「storage 포인터로 쓴 필드」]
2. 포인터를 묶거나 다시 묶는 오른쪽은 위치로만 쓰인다 — 열쇠만 읽는다. `S storage s = ss[k]; s = ss[p]; y = s.a;` 에서 `ss[p]` 는 읽기가 아니다 [시험 `test_start_flow` 「storage 포인터 다시 묶기의 오른쪽은 읽기가 아니다」]. 실제로 읽는 칸만 남는다: `c` 를 `cfgs[id + 1]` 로 다시 묶은 뒤 읽으면 → `cfgs[id + 1].amount` 하나 [시험 `test_slot_containers` 「ptr2」]
3. 갈래로 갈리면 가리킬 수 있는 곳이 여럿이다. 고르는 조건은 읽기다: `S storage s = c ? ss[k] : ss[p];` 의 `c` → `c` [시험 `test_start_flow` 「삼항식으로 고른 storage 참조 — 고르는 조건은 읽기」]. 그 포인터로 읽는 `s.a` 는 경로 하나로 적을 수 없다 [시험 같은 파일 「… 두 갈래 자리의 합」]. 칸 모으기는 가리킬 수 있는 경로마다 따로 판정하므로 `ss[k].a`, `ss[p].a` 둘이 생긴다 (코드로 읽음 — `_start_slots` 2691–2738 이 경로마다 돈다).
4. 경로가 여럿인 참조로 쓰면 모두 약하게 쓴다 (코드로 읽음 — `write_paths` 849–853).
5. storage 파라미터를 거친 접근은 넘긴 위치로 읽힌다. 넘긴 식 자체는 읽기가 아니다(3.2).
6. storage 를 돌려주는 내부 함수의 값은 그 경로다. 호출 결과의 멤버를 읽으면 그 멤버만 읽는다 (코드로 읽음 — `stmt` 2349–2362 가 `PtrVal` 을 돌려주고 `places` 410–413 가 그것으로 자리를 푼다).

### 2.6 memory 참조 — 별칭, 새 객체, 0 값

1. memory → memory 대입과 internal 함수의 memory 인자는 **별칭**이다. 쓴 이름의 경로는 강하게, 같은 객체일 수 있는 다른 이름의 경로는 약하게 쓴다.
   - `S memory j = i; j.a = 1; y = m[j.a];` → `m[1]` [시험 `test_start_flow` 「memory 별칭 — 쓴 이름은 강하게」]
   - 같은 꼴에서 `y = m[i.a];` 의 `i.a` 는 {i.a, 1} — 입력이고 이름이 없다 [시험 같은 파일 「memory 별칭 — 다른 이름으로 쓴 필드」]. 그래서 열쇠 `m[i.a]` 는 이름이 없고 전체 칸 `m` 이 남는다 (코드로 읽음 — `places` 428–433).
2. storage·calldata → memory 는 **복사**이고 새 객체다. 원본의 모든 멤버를 읽는다.
   - `S memory j = sv; j.a = 5; y = m[sv.a];` → `m[sv.a]`(복사본에 쓴 것은 원본에 닿지 않음) [시험 `test_start_flow` 「storage → memory 복사는 별칭이 아니다」]
   - `S memory j = sv; y = m[j.b];` → `m[sv.b]` [시험 같은 파일 「storage → memory 복사의 필드」]
   - 원본 경로 안의 열쇠도 읽기다: `S memory s = ss[k]; y = s.a;` → `k` [시험 같은 파일 「storage → memory 복사의 열쇠도 읽기」]
3. struct 생성식은 필드마다 값을 둔다. `C memory c = C(sa, 4); y = g[c.b] + g[c.a];` → `g[sa]`, `g[4]` [시험 `test_ra_widen` 「ctorLocal」]. 배열 리터럴 `[a, b]` 은 원소마다와 길이를 둔다 (코드로 읽음 — `bind_memory` 1210–1217).
4. **초기화식 없는 memory 참조는 0 값 새 객체다**(멤버마다 0, 중첩 struct, 동적 배열 길이 0, 정적 배열 원소마다 0). 반복 안의 선언이면 바퀴마다 다시 0 이다.
   - `S memory s; y = g[s.b];` → `g[0]` [시험 `test_zero_mem` 「structMember」], `g[s.inn.q]` → `g[0]` 「nestedMember」, `uint256[] memory d; g[d.length]` → `g[0]` 「dynLen」, `g[s.d.length]` → `g[0]` 「memberDynLen」, `uint256[3] memory f; g[f[2]]` → `g[0]` 「staticElem」, `g[s.f[1]]` → `g[0]` 「memberStaticElem」
   - `S memory s; s.a += x; y = g[s.a];` → `g[0 + x]`(변수가 든 식은 접지 않는다) [시험 `test_zero_mem` 「accumX」]
   - 반복 안의 선언: `for (…) { S memory s; s.a += 1; y += g[s.a]; }` → `g[1]` [시험 `test_const_fold` 「loopDecl」]
   - 이름 있는 memory 반환 변수도 0 값으로 시작한다 — callee 의 것 [시험 `test_zero_mem` 「namedRetCallee」 → `g[0]`, `g[5]`], 대상 자신의 것 [「namedRetTarget」 → `g[0]`]. 이름 없는 반환의 끝 도달도 0 값이다 [「unnamedRetCallee」 → `g[0]`].
   - 별칭으로 쓴 뒤: `S memory s; S memory t = s; t.a = 7; y = g[s.a];` → s.a ∈ {0, 7} 이라 전체 칸 `g` [시험 `test_zero_mem` 「aliasWrite」]
5. **내부 함수가 돌려준 memory 를 따라간다(DECISIONS 64).** 세 갈래다.
   - (가) callee 가 새로 만든 객체면 필드 값의 출처를 옮긴다. 지역 새 객체 `_mkLocal()` → `g[sa]` [시험 `test_ra_widen` 「newLocal」], 이름 있는 반환의 끝 도달 → `g[sa]`, `g[3]` 「newNamed」, `g[_mkCtor().a]` 처럼 호출 결과의 멤버를 바로 읽기 → `g[sa]`, `g[4]` 「newCtor」, storage 복사를 돌려줌 → `g[cs[k].b]` 「newCopy」, 사슬 `return _mkLocal()` 「newChain」, 튜플의 memory 자리 `(C memory c, uint256 n) = _pair()` 「newTuple」, 선언 뒤 대입 `c = _mkLocal()` 「newAssign」 — 모두 `g[sa]`.
   - (나) 받은 memory 파라미터를 돌려주면 결과는 인자의 별칭이다. `C memory r = _id(q); r.b = 5;` 뒤 `g[q.b]` 는 이름 없음(전체 칸 `g`), callee 가 쓴 `r.a = 9` 는 `g[9]` [시험 `test_ra_widen` 「aliasRet」]
   - (다) 모르면(callee 안에서도 별칭을 모름 — 배열 원소를 돌려줌, 재귀, 본문 없음) 예전처럼 ★: `_el(xs)` → 전체 칸 `g` [시험 `test_ra_widen` 「unknownRet」]
   - 여러 return 길은 모은다. 이름 둘이면 이름 없음 「twoPaths」, 별칭 길과 새 객체 길이 섞이면 별칭 쪽 쓰기가 남는다 「pickPaths」 [시험 `test_ra_widen`].
   - `this.f()` 가 돌려준 memory 는 ABI 사본이라 별칭이 아니다 → `g[q.b]` 이름 있음 [시험 `test_ra_widen` 「extCopy」]
6. 외부 view·pure 호출(이름 있는 IReturn 지점)이 돌려준 memory 는 새 객체이고, 값 = 그 지점의 칸 이름이다. `IT.Q memory r = tA.rq(a); z = m[r.arr[i]];` → `m[tA.rq(a).arr[i]]` [시험 `test_ireturn_array_input` 「f1 열쇠 칸 …」]. 튜플로 나눠 받으면 원소마다 `키[i]` [시험 같은 파일 「f3 …」의 `tA.two(a)[0]`].
7. 별칭을 모르는 memory 참조에 쓰면, 다른 memory 뿌리 가운데 **같은 타입이 들 수 있는 경로에만** ★ 를 약하게 더한다(A2). [시험 `test_design_gaps` [A2] 「aliasT」 — `r = _id(s.t)` 가 모르는 별칭일 때 `r.a = 5` 뒤 `g[s.t.a]`·`g[arr[0].a]` 는 이름 없음(전체 칸 `g`), T 를 품지 않는 `u` 의 `g[u.z]` 는 이름 그대로] 깊이 5 를 넘는 곳에 그 타입이 있을 수 있으면 그 뿌리 전체 [시험 같은 파일 「deep」].
8. 대상의 memory 파라미터들은 서로 다른 객체로 본다(DECISIONS A-35 의 가정) (코드로 읽음 — `run_target` 367–369).

### 2.7 이름의 글 — 형변환, UDVT, 상수 접기, 리터럴

1. **값을 바꾸지 않는 형변환은 이름에서 뺀다**(DECISIONS 63). 사슬 전체로 값이 그대로이고 바깥 종류가 안쪽과 같으면 안쪽 식으로 줄인다.
   - `bal[payable(msg.sender)] = 5; y = bal[msg.sender];` → 같은 칸이라 `bal[msg.sender]` 는 입력이 아니다 [시험 `test_start_flow` 「값을 바꾸지 않는 형변환 — payable(msg.sender) …」], `address(owner)` 「… address(owner)」, `uint256(cnt)` 「… 같은 타입 uint256(cnt)」, `address(IOracle(owner))` 「값 자리의 interface 캐스트 …」, `address(uint160(owner))` 「값이 그대로인 캐스트 사슬 …」도 같다.
   - 폭을 줄이는 것은 남긴다: `m[uint8(cnt)]` → `m[uint8(cnt)]`, `m[uint256(uint8(cnt))]` → 그대로 [시험 `test_start_flow` 「폭이 바뀌는 형변환은 남긴다」·「폭을 줄이는 사슬은 남긴다」]
   - 외부 호출 받는 쪽의 interface 캐스트는 지운다 (근거: DECISIONS 73 (6) — 같은 호출인데 이름 글이 갈리는 꼴은 결함, IRETURN_WHOLE_DESIGN 2.4 — 이름 있는 키는 받는 쪽 형변환·interface 이름을 뺀다) — 받는 쪽은 형변환을 지운 주소의 시작 식(IRETURN_NAME_DEFECT 2 판 4 절): `IOracle(owner).price(admin)` → `m[owner.price(admin)]` [확인: 시험 `test_start_flow` 「받는 쪽 interface 캐스트는 키에서 지운다」]. 이 규칙은 7.4 의 3 과 같다.
   - 값 자리의 형변환 안에 호출이 있어도 같은 규칙이다: `IACL a = IACL(p.getACL()); a.isAdmin(msg.sender)` → 받는 쪽 이름 `p.getACL()`, 칸 `p.getACL().isAdmin(msg.sender)` [시험 `test_yul_cast` 「direct」 — 기대 칸 `_addressesProvider.getACLManager().isPoolAdmin(msg.sender)`]. 단항도 같다: `bool ok = !t.paused(); y = mb[ok];` → `mb[!t.paused()]` 「notPaused」. (코드로 읽음 — `StartFlow.ex` 의 형변환·단항 갈래, 예전엔 일반 갈래가 ★ 를 냈다 — KNOWN_ISSUES I138)
2. **UDVT 의 `P.wrap(x)`·`P.unwrap(p)` 는 값을 바꾸지 않는다.** `P p = P.wrap(s); y = g[P.unwrap(p)];` → `g[s]` [시험 `test_file_level` 「udvtFile」], 컨트랙트 안 UDVT 「udvtContract」, 라이브러리 안에서 거쳐도 `g[s * 2]` 「udvtLib」.
3. **상수식은 접는다**(DECISIONS 67, `Utils/ConstFold.py`).
   - 소스의 리터럴끼리는 solc 의 임의 정밀 규칙: `g[7 / 2 * 2]` → `g[7]` 「litDiv」, `g[2**256 - 1]` → `g[115…935]` 「litMax」, `g[1 ether]` → `g[1000000000000000000]` 「litEther」, `g[1e3]` → `g[1000]` 「litSci」, `g[1 << 4]` → `g[16]` 「litShift」 [시험 `test_const_fold`]
   - 정수 열쇠의 16진은 10진: `g[0x10]` → `g[16]` 「hexKey」, `uint256 t = 0x0f; g[t + 1]` → `g[16]` 「hexOp」. bytes32 열쇠의 16진은 그대로 「bytesKey」. [시험 `test_const_fold`]
   - 대입으로 생긴 상수식은 그 연산의 정적 타입으로: `uint256 t = 7; g[t / 2 * 2]` → `g[6]` 「assignDiv」, `uint8 t = 255; g[t << 4]` → `g[240]` 「shiftTrunc」, `int256 t = -7; gi[t / 2]` → `gi[-3]` 「signedDiv」, `gi[-t]`(t = 5) → `gi[-5]` 「negUnary」, `s.a += 1; s.a += 2;` → `g[3]` 「accumConst」 [시험 `test_const_fold`]
   - 리터럴로 묶인 callee 파라미터도 접힌다: `_at(0)` 안의 `g[i + 1]` → `g[1]` 「calleeParam」, `_div(7)` → `g[6]` 「calleeDiv」, `_nest(0)` 의 `g[h[i + 1]]` → `g[h[1]]` 「calleeNested」 [시험 `test_const_fold`]
   - 결과가 범위 밖이면(감김) 접지 않는다: unchecked `uint8 t = 255; t += 1; g[t]` → `g[255 + 1]` 「wrapKeep」 [시험 `test_const_fold` — 칸 이름만 보고 실행은 보지 않는다. 11.1 의 (가) 참고]
   - 순서 바꾸기(`i + 1 + 1`)와 항등식(`0 + x`)은 하지 않는다 (코드로 읽음 — `ConstFold.py` 머리말 (다)).
4. **이름 있는 constant 는 이름 그대로다.** `g[KC]`(파일 수준 constant) [시험 `test_file_level` 「fileConst」], `g[KC2]` 「contractConst」, `g[KC + 1]` [시험 `test_const_fold` 「constName」]
5. **문자열 리터럴 열쇠는 풀어낸 바이트의 정규 글이다**(DECISIONS 57, `Utils/StringLit.py`). 큰따옴표, 0x20–0x7E 는 그대로(`"`·`\` 는 `\` 를 붙임), 나머지 바이트는 `\xNN`.
   - `x = m['a']` → `m["a"]` [시험 `test_literal_keys` [57 B]]. `m["a"] = 1; x = m['a']` 등 같은 값의 리터럴(`"\x61"`·`"\u0061"`·`"a" "b"`·`unicode"a"`·`hex"61"`)은 한 칸이라 읽는 자리에 칸이 없다 [시험 같은 파일 [57 A]]. 다르면(`"a"` 로 쓰고 `"b"` 를 읽음) `m["b"]` [같은 곳 「diff」].
   - 문자열 리터럴로 초기화한 constant 는 그 정규 글로 적는다: `bytes32 constant P = 'P';` 의 `a[P]` → `a["P"]`(`a["P"]` 를 읽는 함수와 같은 칸) [시험 `test_literal_keys` [57 C]]
   - 정규 글을 그대로 입력 줄로 넣으면 같은 칸이다: `m["a\n"]` → `m["a\x0a"]`, `unicode"é"` → `m["\xc3\xa9"]` 등 [시험 `test_literal_keys` [57 D]]
6. 글의 꼴: 경로는 `m[a].f`, 이항 연산자는 양쪽 한 칸(`cnt + 1`), 괄호는 우선순위에 필요할 때만 (코드로 읽음 — `IrWalk.operand`·`atom` 185–192, `StartNames.ptext` 83). 외부 반환값 키의 인자는 쉼표 뒤 빈칸 없이 붙인다(`tV.m(2,x)`) [시험 `test_ireturn_sites` 의 키 글].
7. 밖으로 나가는 글(칸 이름, IReturn 표 키, 조건 글)에 내부 표시(지역 뿌리, 가림, 반복 자리표시자, `[?]`, ★)가 남으면 명시 오류로 멈춘다 (코드로 읽음 — engine_api `_outs` 6231–6253). [시험 `test_ireturn_sites` 「어느 칸 이름에도 내부 표시 글자(\x00–\x03)가 없다」]

### 2.8 파일 수준 선언

파일 수준 struct·enum·constant 도 컨트랙트 안의 것과 같다.

- 파일 수준 struct 생성식 `C(sa, 4)` → `g[sa]`, `g[4]` [시험 `test_ra_widen` 「ctorLocal」]
- 파일 수준 enum 형변환 `g[uint256(E(se))]` → 그대로(컨트랙트 안 enum `E2` 와 같은 꼴) [시험 `test_ra_widen` 「enumFile」·「enumContract」]
- 파일 수준 constant `g[KC]` [시험 `test_file_level` 「fileConst」]
- 자유 함수와 파일 수준 `using … global` 은 분석이 멈춘다(10절).

### 2.9 복합 타입의 delete

`delete x` 는 x 의 타입대로 쓴다(설계 2 절 10). 값 타입은 기본값(`0`·`false`·`address(0)`·`bytesN(0)`), struct 는 멤버마다(안의 mapping 은 그대로), 동적 배열·bytes·string 은 길이 0(원소는 길이 밖이라 이름 없음), 정적 배열은 원소마다다. [시험 `test_design_gaps` [A1]]

- `delete t; y = t.m[k];` → `t.m[k]`(안의 mapping 은 시작 값) 「dStructMap」
- `delete t; y = g[t.a];` → `g[0]` 「dStructVal」, `g[t.fix[1]]` → `g[0]` 「dFix」, `g[t.arr.length]` → `g[0]` 「dStructArrLen」, `delete darr; g[darr.length]` → `g[0]` 「dArrLenKey」
- `delete ms[k]; y = ms[k].mm[j];` → `ms[k].mm[j]` 「dEntryMap」, `g[ms[k].a]` → `g[0]` 「dEntryVal」
- mapping 이 든 struct 의 정적 배열(길이 2·상수 이름 길이 N = 2)은 원소마다 펼친다 「dWaVal」·「dWaMap」·「dWnVal」. 길이가 33 이상이면 통째 ★ — 전체 칸 `g` 「dWbVal」.

### 2.10 Yul

1. Yul builtin 의 효과: 상태 전체에 ★ 를 더하는 것은 `sstore`·`tstore`·`delegatecall`·`callcode` 뿐이다. memory 를 쓰는 것(`mstore` 류, `calldatacopy`·`returndatacopy`·`codecopy`·`extcodecopy`·`mcopy`, 반환 데이터를 memory 에 쓰는 `call`·`staticcall`·`delegatecall`·`callcode`)은 memory 뿌리마다 ★ 를 약하게 더한다. 보통의 `call`·`staticcall` 은 상태를 바꾸지 않는다(DECISIONS C-3). [시험 `test_design_gaps` [A7]]
   - `call` 뒤 `y = m[k]` → `k`, `m[k]` 「yCall」, `staticcall` 「yStatic」, `mstore` 「yMstore」 모두 같다.
   - `sstore` 뒤 → `k`, 전체 칸 `m` 「ySstore」
   - memory 파라미터 열쇠 `m[p.a]` 는 `sstore` 뒤 그대로 「yMemKeySstore」, `mstore`·`call` 뒤 전체 칸 `m` 「yMemKeyMstore」·「yMemKeyCall」
2. 엔진이 해석하지 않는 Yul(제어 흐름, Yul 함수, `.slot`/`.offset` 등 — `YulUnsupportedStatement`)을 지나면 상태 전체에 ★ 를 더한다. 해석은 그 문장을 실행하려 할 때 `YulUnsupported` 로 멈춘다(10절) (코드로 읽음 — `StartFlow.ex` 669–677).
3. Yul 의 환경 값 builtin(`chainid()`·`timestamp()`·`callvalue()` …)은 GlobalVar 칸이 된다(DECISIONS 27-42) (코드로 읽음 — engine_api `_yul_seen` 5626–5633, `_yul_footprint_items` 2213–2247).
4. **Yul 대입 `x := e` 와 `let x := e` 는 상태를 바꾸지 않는다**(DECISIONS 27-69). 안쪽 식만 지나간다 — 그 안에서 읽는 Solidity 이름은 읽기이고, builtin 의 효과는 1 을 따른다.
   대입받는 이름의 값은 ★ 다(word 와 대상 타입 사이의 cleanup 을 이름으로 옮기지 않는다). `sload` 는 읽기라 상태를 바꾸지 않는다(해석은 실행 때 `YulUnsupported` 로 멈춘다 — 10 절).
   (코드로 읽음 — `StartFlow.ex` 의 YulAssignValue·YulWordContext·YulAssignmentContext 갈래 — KNOWN_ISSUES I131)
   - `assembly { let t := extcodesize(address()) cs := t } y = m[s];` → `m[s]` 「yulRead」, `cs := sload(0)` 도 `m[s]` 「slotRead」, modifier 안 `cs := extcodesize(address())` 뒤 `_addressesProvider = provider; _addressesProvider.getPool()` → `provider.getPool()` 「initialize」 [시험 `test_yul_cast`]

---

## 3. 호출

### 3.1 어떤 함수로 들어가는가

들어갈 후보는 해석기의 디스패치와 같은 규칙으로 고른다 (코드로 읽음 — engine_api `candidates` 4023–4095, `type_fit` 4719–4761).

1. 이름 호출 `f(…)` 은 C3 선형화에서 본문 있는 첫 함수다. 앞 부모에 본문 없는 interface 선언이 있어도 그렇다 → `_owners[id]` [시험 `test_dispatch_slots` 「1a」]
2. `super.f()` 는 호출이 든 함수의 소유 컨트랙트 **다음**부터다 → `y[k]`, `x[k]` [시험 `test_dispatch_slots` 「2a」·「2b」]
3. `Base.f()` 는 Base 의 선형화에서 시작한다 (코드로 읽음 — `candidates` 4048–4054).
4. `this.f()` 와 자기 캐스트 `I(address(this)).f()` 도 들어간다(3.5). `this.ownerOf(id)` → `_owners[id]` [시험 `test_dispatch_slots` 「1f」]
5. 라이브러리 함수는 `L.f(x)` 로도 using-for `x.f()` 로도 들어간다. using-for 는 받는 쪽 식의 정적 타입으로 그 타입의 using 항목만 본다 (코드로 읽음 — `candidates` 4055–4094). `c.a.inc()`(`inc(v) = v + 1`) → `g[sa + 1]` [시험 `test_ra_widen` 「usingFor」]
6. 이름이 같은 함수가 여럿이면 인자의 정적 타입이 맞는 것만 들어간다. 이름 붙인 인자도 타입으로 거른다. 인자 타입을 모르면 그 자리는 아무 타입이나 받는다 (코드로 읽음 — `type_fit` 4719–4761).
7. 본문 없는 함수(abstract·virtual 선언)는 그래프가 있어도 들어가지 않는다(3.6) (코드로 읽음 — `IrWalk.has_body` 83–88, `StartFlow._call` 1484–1493).
8. 들어가지 않는 것: 다른 계약의 함수(interface 호출, 컨트랙트 타입 인스턴스 호출, `new`), `call`·`delegatecall`·`staticcall`, 재귀, 함수 변수, 본문 없는 함수(3.6·3.7).

### 3.2 인자 묶기

callee 에 들어갈 때 파라미터를 묶는다 (코드로 읽음 — `StartFlow.enter` 1917–1928).

1. 값 파라미터 = 인자의 값(시작 식 모음). `_credit(msg.sender, v)` 안의 `bal[u]` → `bal[msg.sender]` 꼴. `function _get(address a) … return bal[a]; } … owner = p; y = _get(owner);` → `bal[p]` [시험 `test_start_flow` 「callee 안의 읽기는 부른 쪽 이름으로」]
2. storage 참조 파라미터 = 인자의 위치(경로). 그 인자 식은 **위치로만 쓰이고 읽기가 아니다** — 안의 열쇠만 읽는다. (코드로 읽음 — `_location_args` 1644–1661, `call` 의 `one` 1584–1587) 원소 하나를 넘기는 꼴 → `cfgs[id].amount` 만 [시험 `test_slot_containers` 「ptrArg」]
3. memory 파라미터 = 인자의 별칭(2.6). this 호출이면 사본.
4. 이름 붙인 인자는 파라미터 이름으로 묶는다 (코드로 읽음 — `_call` 1623–1625).
5. **부른 곳마다 따로 지나간다.** 맥락(묶은 값·인자 식·callee 가 볼 수 있는 Γ)이 같을 때만 한 번이다. `_credit(a, 5); _credit(b, 5);` → `bal[a]`, `bal[b]`(둘째는 앞 쓰기와 겹칠 수 있어 값은 이름 없음) [시험 `test_start_flow` 「부른 곳마다 따로」]
6. 들어가는 깊이에 상한은 없다. 경로에 같은 함수가 다시 나오면(재귀)만 들어가지 않는다. [시험 `test_slot_walk` — 깊이 5·7·12 에서 `bal[a]`·`deep` 칸]

### 3.3 callee 가 쓴 것과 돌려준 값

1. callee 가 상태변수·항목에 쓴 것은 부른 쪽 Γ 에 남는다. `function _set(address a) internal { owner = a; } … _set(p); y = bal[owner];` → `bal[p]` [시험 `test_start_flow` 「callee 가 쓴 상태변수」]
2. 앞에서 쓴 칸을 callee 가 읽으면 입력이 아니다. `bal[a] = 0; _credit(a, 5);` 의 `bal[u]` → 입력 아님 [시험 `test_start_flow` 「앞에서 쓴 칸을 callee 가 읽으면 입력이 아니다」]
3. **내부 함수의 값 = 빠져나가는 모든 길의 모음**이다(DECISIONS 55). `return E` 마다 E 의 값, 본문 끝 도달은 이름 있는 반환 변수의 끝 값이거나 반환 타입의 기본값, modifier 가 `_` 를 건너뛴 길은 기본값이다 (코드로 읽음 — `body` 2257–2266, `_through_mods` 2088–2090).
   - 이름 있는 반환: `function _o() … returns (address o) { o = owner; }` → `bal[_o()]` = `bal[owner]` [시험 `test_start_flow` 「내부 함수의 반환값(이름 있는 반환)」]
   - 길마다 다르면 이름 없음: `if (a > 1) return a; return 0;` → `m[_r(p)]` 는 전체 칸 `m` [시험 같은 파일 「내부 함수의 반환값 — 모든 길의 모음」]
   - 반환값을 열쇠로 쓴 사슬도 그대로 풀린다: `checkpoints[k(p)][q]` → `checkpoints[p][q]` [시험 `test_start_flow` 「열쇠에 호출이 든 접근 — 끝의 읽기 이름」]
4. 외부 조회를 돌려주는 callee 도 부른 쪽 이름으로 적힌다: `_bal(oracle, msg.sender)`(본문 `return t.price(u)`) → `m[oracle.price(msg.sender)]` [시험 `test_start_flow` 「callee 파라미터를 인자로 쓴 외부 조회」]
5. callee 가 나갈 때 그 문맥의 지역은 지운다 (코드로 읽음 — `enter` 2033–2045).

### 3.4 modifier

1. modifier 는 바깥부터 지나가고, `_` 자리에서 안쪽(다음 modifier 또는 본문)을 지나간다 (코드로 읽음 — `_through_mods` 2053–2098).
2. modifier 가 쓴 것도 남는다. `modifier mo() { owner = msg.sender; _; }` → `bal[owner]` = `bal[msg.sender]` [시험 `test_start_flow` 「modifier 가 쓴 것」]
3. modifier 파라미터·지역이 받는 쪽인 외부 조회도 시작 식으로 적힌다: `mq(tV)` 안의 `q.m(2, x)` → `tV.m(2,x)` [시험 `test_ireturn_sites` 「[modifier 파라미터·지역 받는 쪽]」]
4. 같은 modifier 를 인자만 달리해 두 번 붙이면 두 자리 모두 칸이 나온다 [시험 `test_v23_slots` 「(바)」].

### 3.5 `this.f()` — 메시지 호출로 들어가는 프레임

`this.f()` 와 `I(address(this)).f()` 안에서 `msg.sender` 는 `address(this)`, `msg.value` 는 그 호출이 보낸 값(없으면 0), `msg.data`·`msg.sig` 는 ★ 다. 그 안의 `msg.…` 읽기는 대상의 GlobalVar 칸이 아니다 (코드로 읽음 — `_call` 1574–1578, `_start_slots` 2712).

- `function g() public { y = bal[msg.sender]; } function f() public { this.g(); }` → `bal[address(this)]` [시험 `test_start_flow` 「this.g() 안의 msg.sender」]

### 3.6 들어가지 않는 내부 호출 — ★ 규칙

재귀, 함수 변수 호출, 본문 없는 함수에는 들어가지 않는다. 그 뒤에는 그 호출이 쓸 수 있는 이름에 ★ 를 **약하게** 더한다(자기 시작 값은 남으므로 여전히 입력이다). 돌려준 값은 ★ 다 (코드로 읽음 — `unfollowed` 1686–1702).

1. view·pure 가 아니면 상태변수 전체에 ★ 를 더한다. 재귀 뒤의 `owner` → 입력이고 이름 없음 [시험 `test_start_flow` 「재귀는 들어가지 않는다 — 상태변수에 ★」]
2. 넘긴 참조 인자(memory·storage)의 경로에도 ★ 를 더한다. view·pure 면 memory 인자 경로에만 더한다.
3. **값 타입 인자는 복사로 넘어가므로 ★ 를 더하지 않는다.** 그래서 호출 뒤에도 그 변수로 만든 열쇠에 이름이 선다. [시험 `test_unfollowed_args`]
   - 본문 없는 비-view `ext(a); y = m[a];` → `m[a]` 「f1」, 값 지역 `b = a; ext(b); m[b]` → `m[a]` 「f3」, 재귀 `f4(a, n - 1)` → `m[a]` 「f4」, 본문 없는 view 「f6」, 이름 붙인 인자 `ext({a: a})` 「f7」
   - memory struct 인자 `extm(s); y = m[s.x];` → 전체 칸 `m` 「f2」, storage 인자 `exts(st); m[st.x]` → 전체 칸 `m` 「f8」
   - 함수 변수 호출은 callee 를 모르므로 인자 식의 정적 타입으로 가른다: 값 `g(a)` → `m[a]` 「f9」·「f11」, memory `g(s)` → 전체 칸 `m` 「f10」
4. 재귀 호출의 값은 ★ 다: `y = m[rr(p)]` → 전체 칸 `m` [시험 `test_start_flow` 「재귀 호출의 값은 ★」]
5. 들어가지 않는 호출이 **storage 참조를 돌려주면** 그 참조의 자리를 모른다. 칸 도출은 그 참조를 거친 읽기에 칸을 만들지 않고, 해석은 `SkippedCallStorageRef` 로 멈춘다(10절). [시험 `test_literal_keys` [58] — 재귀·본문 없음·함수 변수 세 꼴]

### 3.7 외부 호출과 저수준 호출

1. 보통의 외부 호출(interface 호출, 컨트랙트 타입 인스턴스 호출, `call`·`staticcall`·`transfer`·`send`)은 Γ 를 바꾸지 않는다. 재진입은 다루지 않는다(DECISIONS C-3). `t.call(""); y = bal[owner];` → `owner` 이름 그대로 [시험 `test_start_flow` 「보통의 외부 호출은 Γ 를 바꾸지 않는다」]
2. `delegatecall`·`callcode` 는 상태 전체에 ★ 를 더한다. `t.delegatecall(""); y = bal[owner];` → `owner` 는 입력이고 이름 없음 [시험 `test_start_flow` 「delegatecall 뒤의 상태변수」]
3. interface 로 부른 view·pure 함수의 반환값은 그 조회의 slot 이름이다(IReturn, 7.4). 그 조회의 **받는 쪽과 인자는 읽기로 세지 않는다**(7.4 의 2). view·pure 가 아닌 함수의 결과는 ★ 다 — 부를 때마다 다를 수 있다. 비-view 조회의 받는 쪽·인자는 지금처럼 읽기다. [시험 `test_ireturn_sites` 「[비-view 결과의 이름]」 — `mp[t.v(1)]` 칸 하나, 비-view `t.n(1)` 은 전체 칸 `mp`]
4. 컨트랙트 타입 인스턴스 호출(`c.k.get()`)에는 들어가지 않고 반환값은 ★ 다. IReturn 칸도 없다(DECISIONS 27-34). [시험 `test_ra_widen` 「recvContract」 — IReturn 칸 없음]
5. 주소의 내장 멤버(`balance`·`code`·`codehash`·`transfer`·`send`·`call`·`staticcall`·`delegatecall`)는 IReturn 지점이 아니다 [시험 `test_ireturn_sites` 「[주소 내장 대조]」]. interface 타입 받는 쪽의 같은 이름 함수는 그 interface 의 함수다 [같은 시험의 이름 축 11 개].

### 3.8 그 밖의 호출 꼴

1. 형변환·struct 생성식은 호출이 아니다(2.6·2.7).
2. `keccak256`·`sha256`·`ecrecover`·`addmod`·`mulmod`·`gasleft`·`blockhash` 등 내장 함수와 `abi.…`·`bytes.…`·`string.…` 의 결과는 ★ 다. 인자는 지나간다 (코드로 읽음 — `_call` 1442–1445·1476–1479).
3. `push`·`pop` 은 4.4.

---

## 4. 읽기와 쓰기 — 입력 판정

### 4.1 원칙

**읽는 자리의 모음에 자기 시작 값이 있을 때만 입력이다.** 입력인 읽기만 slot이 된다(DECISIONS 55 3층). 쓰기만 하는 자리는 slot이 아니다(DECISIONS 56).

- `owner = a; y = bal[owner];` 의 `owner` 읽기는 입력이 아니다 → `owner` 칸 없음 [시험 `test_start_flow` 「(나) 바꾼 뒤 읽은 owner 는 입력이 아니다」]
- 담아 둔 지역변수 `old` 자체는 칸이 아니다 [시험 같은 파일 「(가) 담은 지역변수 자체는 입력이 아니다」]
- `fParamAssign(a) { a = 5; return a; }` → 칸 없음, `fTwice` (`fee = 1; fee = 0; return fee;`) → 칸 없음 [검증 실행 기록 — `paper/reviews/VERIFY_P-2026-12-23-193.md` 45 절 probe11]

### 4.2 무엇을 읽는가

1. 값으로 쓰이는 식과 그 안쪽을 읽는다. `x = e` 의 x 는 읽지 않지만 경로 안의 열쇠는 읽는다. `x op= e`·`x++`·`x--` 는 x 도 읽는다. `fPlus`(`fee += 1; return fee;`) → `fee` [검증 실행 기록 — 같은 곳 probe11]
2. `delete x` 는 쓰기만 한다 — x 는 읽지 않고 x 안의 열쇠만 읽는다 (코드로 읽음 — `unary` 1239–1253). `fDel`(`delete fee`) → `fee` 칸 없음 [검증 실행 기록 — 같은 곳 probe11]
3. storage 포인터를 묶을 때와 storage 참조로 넘길 때는 열쇠만 읽는다(2.5·3.2).
4. memory 로 복사하면 원본의 모든 멤버를 읽는다(2.6, 6.4).
5. 외부 조회는 받는 쪽과 인자를 읽는다 (코드로 읽음 — `_call` 1496–1514).
6. 동적 배열의 원소를 읽거나 쓰는 자리는 경계 검사로 길이를 읽는다(4.4).

### 4.3 쓰기만 하는 자리

1. `cap = a;`(상태변수에 쓰기만) → `cap` 칸 없음 (코드로 읽음 — 읽기 기록이 없으므로 `_start_slots` 가 칸을 내지 않음) [시험 `test_slot_containers` — `r`·`ok` 는 쓰기만 해 칸이 아님(시험 머리 주석, 칸 집합을 정확히 비교)]
2. `balances[a] = 3;` → `balances[a]` 칸 없음, `a` 만 (코드로 읽음). mapping 만 지나는 순수 대입 `mv[c] = v` → `mv…` 칸 없음 [시험 `test_dyn_array_slot` 「mvW」·「sM」]
3. callee 가 옮길 수 없는 키로 쓰기만 하면 그 mapping 칸 자체가 없다 [시험 `test_key_rewrite` 「writeOnly2」]
4. 쓰기만 하는 변수의 시작 값은 모름(⊤)이다 — 받지 않은 값이므로 어떤 값이든 될 수 있다(DECISIONS 56).
5. 한 길에서만 쓰면 다른 길에서는 시작 값이 남으므로 입력이다 [시험 `test_start_flow` 「한 갈래만 바꾸면 입력이고 이름 없음」]. callee·modifier 가 쓴 뒤의 읽기도 같은 규칙이다: `fCallee`·`fMod`(fee = 0 을 쓴 뒤 fee 를 읽음) → `fee` 칸 없음, `fRecMay`(재귀 뒤) → `n`·`s` [검증 실행 기록 — probe11]

### 4.4 길이 읽기 — 동적 배열과 push·pop

1. 동적 배열의 원소 자리(읽기든 쓰기든)는 길이를 읽는다. 그 길이가 시작 값이면 배열 칸이 생긴다. `arr[i] = 1;` → `arr` [시험 `test_design_gaps` [A6] 「wrPlain」]. callee 지역 키의 순수 대입 `values[j] = v` 도 배열 칸 `values` [시험 `test_dyn_array_slot` 「a4」]
2. `push`·`pop` 은 길이를 읽고 길이를 강하게 바꾼다(push 는 +1, pop 은 −1). 원소는 모두 ★ 를 약하게 더한다 — 다른 원소의 읽기는 여전히 입력이다. [시험 `test_start_flow` 「push 뒤의 길이」(`arr.length` → 입력 아님, 값 `arr.length + 1`)·「push 뒤의 다른 원소는 입력이고 이름 없음」]
   - `arr.push(x);` → `arr` [시험 `test_design_gaps` [A6] 「lenPush」]
   - `delete arr; arr.push(x);` → `arr` 칸 없음(길이가 시작 값이 아님) 「lenAfterDelete」
   - `delete arr; arr.push(1); arr[0] = x;` → `arr` 칸 없음 「wrAfterDelete」
   - `arr.push(x); arr.pop();` → `arr`(첫 push 가 시작 길이를 읽음) 「popAfterPush」

### 4.5 struct 파라미터 — 읽은 멤버만, 통째 사용이면 모두

struct 파라미터도 상태변수 struct 처럼 읽은 멤버만 칸이다(DECISIONS A-32 갱신). 통째로 쓰이면 모든 멤버다. [시험 `test_design_gaps` [A3]·[A3b]]

- 멤버만: `return q.a;` → `q.a` 「pm」, calldata `q.b + q.c` → `q.b`, `q.c` 「pcd」, `(q).c` → `q.c` 「pParen」
- 통째 사용 → `q.a`, `q.b`, `q.c`: storage 로 복사 「pWhole」, 다른 함수 인자 「pArg」, `keccak256(abi.encode(q))` 「pEnc」, memory 별칭 `Q memory r = q` 「pCopy」, `return q` 「pRet」, `emit E(q)` 「pEmit」, 외부 호출 인자 「pExt」, using-for `q.sumA()`·`q.pick()` 「pUse」·「pUseExt」
- 안쪽 struct 통째: `abi.encode(q.inner)` → `q.inner.x`, `q.inner.y` 「pInner」, 대조 `q.inner.x` 하나 「pInnerMember」
- 대조: 상태변수 struct `st.a` → `st.a` 하나 「sv」

### 4.6 읽지 않는 파라미터

**파라미터도 읽힐 때만 slot이다**(DECISIONS A-6 갱신, 사용자 결정 2026-12-22). storage 파라미터의 위치 칸과 위치 힌트도 같은 집합을 따른다 (코드로 읽음 — engine_api `_read_params` 5764·`params` 5965–5973).

- `fUnread(a, b) { return a; }` → `a` 만 [검증 실행 기록 — `paper/reviews/VERIFY_P-2026-12-23-193.md` 45 절 probe11]
- `fParamAssign(a) { a = 5; return a; }` → 칸 없음 [같은 기록]
- `f(a) { y = g(a); }`(g 는 `return a`) → `a` [시험 `test_v23_slots` 「(라) callee 를 고치기 전 칸 = [a]」]

---

## 5. 이름이 없을 때 어디로 가는가

### 5.1 뿌리의 전체 칸

입력인데 열쇠 가운데 시작 식 하나로 정해지지 않는 것이 있으면 그 뿌리의 **전체 칸**이 남는다 (코드로 읽음 — `_start_slots` 2718–2721, engine_api `whole` 5691–5697).

- `checkpoints[b][numCheckpoints[b] - 1]`(겹칠 수 있는 쓰기 뒤) → `checkpoints` [시험 `test_start_flow` 「(다) 그 열쇠로 읽는 칸은 이름이 없다」]
- `sstore` 뒤 `m[k]` → `m` [시험 `test_design_gaps` 「ySstore」]
- 반복 안에서 끝 값이 바뀌는 반복 변수 열쇠 → `feeds` [시험 `test_key_rewrite` 「반복 안에서 끝 값이 바뀌면(pairs.push) 전체 칸 feeds …」]
- (v24 에서 빠짐) 이름 없는 외부 반환값을 열쇠로 읽으면 전체 칸이던 꼴은 없어졌다 — 자리 번호 조회 결과를 열쇠로 읽으면 선택자 칸 `mp[tV.m(list[i],2)#1]` 하나다(7.4 의 5) (근거: DECISIONS 73 — 통째 조회·자리 번호 이름, IRETURN_WHOLE_DESIGN 2.3·2.4) [확인: 시험 `test_ireturn_sites` 「fk: 자리 번호 조회 결과를 열쇠로 읽으면 선택자 칸 …(전체 칸 mp 없음)」]

전체 칸 자체에는 값을 넣지 못한다. 그것은 "여기에 이름으로 적을 수 없는 읽기가 있다"는 표시다. 개발자가 실제 키를 알면 구체 키 칸(`_balances[address(1001)]`)을 더해 넣을 수 있고, 실행 중 그 값이 그 키일 때 쓰인다. [시험 `test_i33_dynamic_key`]

**용어 대응(논문·화면).** mapping 의 전체 칸은 논문·화면의 **틀**이다 — `balances[<?>]` 로 보이고 개발자가 상수 열쇠로 항목(구체 키 칸)을 채운다. 동적 배열의 전체 칸은 논문의 **변수 전체의 slot** 이다 — 배열 칸 그 자체이고 원소 목록을 넣는다(아래 문단). 논문 3.2 의 "틀이나 변수 전체의 slot 으로 보이며, 개발자가 값을 넣으면 그 값" 은 이 둘을 함께 말한 것이고, 위의 "전체 칸 자체에는 값을 넣지 못한다" 는 mapping 의 틀 자리에 값 하나를 넣을 수 없다는 뜻이다(항목을 채워 넣는다).

동적 배열이면 전체 칸이 배열 칸과 같은 이름이다(`users`) — 원소 목록으로 넣는다(DECISIONS 27-23) (코드로 읽음 — engine_api `whole` 5691–5695 이 뿌리를 스칼라 칸으로 넣고 `statevars` 5977–5993 이 그 뿌리 칸을 만든다. 원소 형식이 붙는지는 이 글에서 따라가지 않았다).

### 5.2 반복 변수 자리표시자

열쇠에 이름이 없는 까닭이 반복 변수 하나뿐이면, 자리표시자 칸과 반복 머리 정보(loopIndex)를 낸다(DECISIONS 27-18 §2 유지). 조건이 `i < 끝`·`i <= 끝`(뒤집은 꼴 포함)이고 본문이 i 를 늘리기만 하며 시작 값이 정수 리터럴이고, 반복 머리에서 끝 값이 시작 식 하나일 때다. 증가량은 따지지 않고 1 씩 센 목록을 준다. (코드로 읽음 — `StartFlow._loop_key` 488–519, engine_api `loop_var_info` 2722–2766)

- `levels[i].start` → loopIndex `i` 1..4(`<=`), step 1 [시험 `test_key_rewrite` 「levels[i].start: loopIndex …」]
- 지역 memory 구조체 멤버 반복 변수 `vars.i` 도 된다 → `list2[vars.i]` loopIndex 끝 값 `cnt2` [시험 같은 파일 「list2[vars.i] …」]
- 거꾸로 세는 반복(`i--`)이나 머리가 문맥마다 다르면 자리표시자가 없고 전체 칸이 남는다 (코드로 읽음 — `loop_var_info` 2755–2761, engine_api `loops` 5773–5778).
- 반복 변수가 IReturn 인자에 들면 자리표시자를 쓰지 않고 자리 번호 칸이다(7.4 의 5) (근거: DECISIONS 73 — 통째 조회·자리 번호 이름, IRETURN_WHOLE_DESIGN 2.3·2.4) — `tV.m(list[i], 2)` → `tV.m(list[i],2)#1`(값을 받음) [확인: 시험 `test_ireturn_sites` 「fl: tV.m(list[i], 2) = 자리 번호 칸 하나 tV.m(list[i],2)#1 …」]

### 5.3 자리를 모르는 참조

storage 참조의 자리를 모르면(Yul `.slot` 으로 정한 참조, 들어가지 않는 호출이 돌려준 storage 참조, storage 자리가 될 수 없는 값을 묶음) 그 참조를 거친 읽기에는 칸이 없다. 앞의 두 꼴은 해석이 실행할 때 명시적으로 멈춘다(10절). 칸 덮기 감사는 이것을 `covered_by_runtime_unsupported`(까닭 `yul_slot`·`skipped_call_storage_ref`) 또는 `spurious_binding` 으로 나눈다. (코드로 읽음 — `top_reason` 952–980, `_start_slots` 2669–2690, `_TOP_KIND` 2594)

### 5.4 이름 없는 외부 반환 지점

이름 없는 외부 반환 지점은 이제 없다. 받는 쪽이나 인자를 시작 식 하나로 적을 수 없는 조회도 소스 자리마다 값을 받는 칸이 된다 — 이름은 `글#k` 다(7.4 의 5).

---

## 6. 거르고 합치는 규칙

1. **`constant` 는 칸이 아니다.** 값이 코드에 있다 (코드로 읽음 — engine_api `statevars` 2464). 열쇠 안에서는 이름 그대로 적는다(2.7 의 4·5).
2. **`immutable` 은 칸이다**(배포 때 정해짐). 다만 초기화식이 컴파일 시점 상수식이면 constant 처럼 칸이 아니다 (코드로 읽음 — `EnhancedSolidityVisitor` 의 `immutable` 387–397).
3. **배열의 길이는 따로 칸을 만들지 않는다.** 길이를 읽으면 배열 칸이 생기고, 넣은 원소 수가 길이다. 빈 배열은 `users.length = 0` 으로 넣는다 (코드로 읽음 — engine_api `accs` 6030–6039).
4. **struct 는 읽은 멤버만 칸이다**(상태변수·파라미터 모두, 4.5). 통째로 읽으면(memory 복사, 통째 사용) 모든 멤버다. [시험 `test_design_gaps` [A3] 「sv」·「pWhole」 등]
5. **struct 안의 배열과 mapping** 은 펼친 자리에 하나의 칸으로 남는다(`deep.arr`, `deep.m`) (코드로 읽음 — `emit_path` 5820–5851).
6. **지역변수는 칸이 아니다.** 이름 있는 반환 변수, callee·modifier 의 파라미터·지역도 그렇다 (코드로 읽음 — `_start_slots` 2620–2629 의 `cls_of`).
7. **이름이 겹칠 때.** 블록 안 지역이 상태변수를 가리면 블록 범위대로 푼다 — for-init·try returns·catch 파라미터·반복 본문의 선언 뒤의 이름은 상태변수다. [시험 `test_v23_slots` 「(나)」 네 꼴 — for-init·반복 본문 선언 → `i`·`m[i]`, try returns → `r`·`m[r]`, catch 파라미터 → `data`] 함수의 파라미터·이름 있는 반환이 그 컨트랙트(부모 포함)의 상태변수와 이름이 같으면 그 함수의 CFG 를 만들 때 미지원으로 멈춘다(10절). 그래서 StartFlow 의 "대상 파라미터가 가린 상태변수" 뿌리(`SHADOW`, `root_of` 389–391)는 대상 함수에서는 닿지 않는 것으로 보인다 (코드로 읽음, 확인 못함).
8. **이름 없는 파라미터는 칸이 아니다** (코드로 읽음 — engine_api `params` 2467).
9. **같은 이름은 하나로 합친다.** 여러 곳에서 `balances[a]` 를 읽어도 하나다. `balances[a]` 와 `balances[msg.sender]` 는 값이 같을 수 있어도 이름이 다르므로 둘이다 (코드로 읽음 — engine_api `add` 5886–5889).
10. **정적 배열** 은 읽은 index 마다 따로 칸이다(`fixedv[i]`) [시험 `test_dyn_array_slot` 「fx」]. 숫자로 바꾼 칸(`fixedArr[0]`)으로 넣는다.
11. **동적 `bytes` 와 `string`** 은 칸은 생기지만 넣는 형식이 없다(DECISIONS E-4) (코드로 읽음 — engine_api `_valuekind_of` 1359). `msg.data.length` 는 칸이 아니고 `msg.data` 칸만 있다(DECISIONS 62) (코드로 읽음 — `_start_slots` 2726–2733).
12. **다른 주소의 잔고**(`owner.balance`)는 칸이 아니다 — 그 주소 `owner` 가 칸이 된다. `address(this).balance` 는 GlobalVar 칸이다(담은 변수를 거쳐도). `gasleft()` 는 칸이 아니다. (코드로 읽음 — engine_api `labels` 5673–5682, `StartFlow._val` 600–604, `_BUILTIN_CALLS` 76)
13. **의도(intent)에만 나오는 상태변수와 전역 값** 도 칸이 된다. `@Post weiRaised(Entry) > weiRaised(Exit)` 라고 적으면 함수가 `weiRaised` 를 읽지 않아도 만든다. 이 규칙은 Γ 와 무관하게 의도 글을 정규식으로 훑는다. (코드로 읽음 — engine_api `intent` 5787–5811)
14. **닿지 않는 문장의 읽기는 칸이 아니다**(0절) (코드로 읽음).

---

## 7. slot의 종류와 모양

뿌리로 종류를 정한다. 상태변수는 StateVar, 대상 파라미터는 Param, `msg`·`block`·`tx` 는 GlobalVar, 외부 조회의 값은 IReturn 이다 (코드로 읽음 — `_start_slots` 2620–2629).

### 7.1 GlobalVar

`msg.sender`, `msg.value`, `msg.sig`, `msg.data`, `block.…`(`timestamp`·`number`·`chainid`·`coinbase` …), `tx.origin`, `tx.gasprice`, `address(this).balance`, 그리고 Yul 환경 값 builtin 이 가리키는 전역. 이름은 뿌리와 멤버 하나까지다(`msg.data.length` → `msg.data`). 대상 문맥과 들어간 callee 에서 **입력으로 읽은 것만** 생긴다. `this.f()` 안의 `msg.…` 는 아니다. (코드로 읽음 — `_start_slots` 2712·2726–2733·2739, engine_api `globals_used` 5667)

### 7.2 Param

읽힌 파라미터만 생긴다(4.6).

| 파라미터의 타입 | 생기는 이름 |
|---|---|
| 정수, bool, address, enum, `bytesN`, 계약·인터페이스 | `a` |
| struct | 읽은 멤버마다 `q.a`, 통째로 쓰면 모든 멤버(4.5) |
| 동적 배열 | `xs` 하나(원소를 넣는다) |
| 정적 배열 | `ys` 하나, 그리고 읽은 자리마다 `ys[1]` |
| `bytes`, `string` | `d`(넣는 형식 없음) |
| storage 참조(internal 함수를 대상으로 골랐을 때) | 읽은 멤버마다 `s.amount`. 멤버가 동적 배열이면 배열 칸 하나(`self.heap`, 원소 목록) — 원소 칸 `self.heap[i]` 는 없다(27-23). 가리킬 곳 칸은 없다 — 이 파라미터를 쓰는 함수는 해석하지 않는다(7.5) |
| storage 참조이고 그 자체가 동적 배열(`uint[] storage a`) | 배열 칸 `a` 하나(원소 목록) — 원소 칸 `a[i]` 는 없다(27-23). 해석하지 않는다(7.5) |

표의 struct 행은 [시험 `test_design_gaps` [A3]], 나머지 행은 (코드로 읽음 — engine_api `params` 5965–5973).

### 7.3 StateVar

| 꼴 | 예 |
|---|---|
| 값 하나 | `total` |
| struct 의 멤버 | `st.a`, `deep.g.to` |
| mapping 의 원소 | `bal[a]`, `allowed[a][b]`, `ss[k].a`, `bal[owner]`, `m[cnt + 1]` |
| 동적 배열 | `users`, `lists[a]`, `lu[c0 + 1]` |
| 정적 배열의 원소 | `fixedArr[i]`, `fixedArr[1]` |
| 전체 | `checkpoints`(5.1) |

부모 계약의 상태변수도 같다. 계약이나 인터페이스를 담은 변수(`oracle`)는 주소 하나로 생긴다.

mapping 의 대괄호 안에 남을 수 있는 것은 **시작 식**이다: 파라미터, 상태변수, `msg.…` 같은 전역 값, 상수(접은 정수, 정규 글 문자열, 주소·bytesN 리터럴), constant 의 이름, 이것들의 산술·비교·삼항, 값을 바꾸는 형변환, 다시 mapping 의 원소, 외부 조회의 반환값 이름(`m[oracle.price(t)]`), 반복 변수 자리표시자(5.2). 지역변수 이름은 남지 않는다. (코드로 읽음 — `StartFlow._clean` 129–139, `_ir_part` 2398–2405)

- callee 지역을 따라간 예: `jj = j + 1` 로 `qs[jj].m[k] = v` → `qs[j + 1].m[k]` [시험 `test_dyn_array_slot` 「qW」], `c = c0 + 1` 로 `lu[c][0] = v` → `lu[c0 + 1]` 「luW」, `c = k + 1` → `lu[k + 1]` 「rw」·「sR」·「sW」, `count++` 뒤 `ids[count]` → `ids[count + 1]` 「stIdx」
- 열쇠에 외부 반환값이 들면 그 칸은 "진입 시점 칸을 정할 수 없는" 칸이다(varMode = False, `indexIReturns` 에 그 IReturn 칸 이름). 구체 키로 넣는다. `mp[t.v(1)]` [시험 `test_ireturn_sites` 「[비-view 결과의 이름]」], `m[tA.rq(a).arr[i]]` 의 indexIReturns = `[tA.rq(a).arr]` [시험 `test_ireturn_array_input` 「f1 열쇠 칸 …」]

### 7.4 IReturn

1. **언제 생기는가.** interface 로 부른 외부 호출이고, 그 함수가 `view`·`pure` 일 때다. 결과를 쓰지 않는 자리(식만 있는 문장, `try`)에서도 생긴다. [시험 `test_ireturn_sites` — view 는 자리 11 가지 모두에서 칸 하나, 비-view·반환 없음은 칸 없음]
2. **조회는 통째로 한 칸이다(사용자 결정 2026-12-26, VERIFY_I §162).** 조회의 받는 쪽과 인자 안의 읽기는 칸을 만들지 않는다. 값은 조회 칸 하나로 넣는다.
   - `uint r = t.v(q); return r;` → 칸 `t.v(q)` 하나. `q`·`t` 는 칸이 아니다 — 넣으면 "디버그 슬롯이 아니다" 오류다. [시험 `test_ireturn_whole` 「T1」]
   - 같은 변수를 조회 밖에서도 읽으면 그 읽기의 칸은 남는다: `require(address(t) != address(0))` 의 `t`, `t.v(q) + q` 의 오른쪽 `q`, 내부 함수에 넘긴 `q`. [「T2」 셋]
   - 효과 있는 부분식(대입·`++`·`--`·`delete`·들어가는 내부 호출·들어가지 않는 내부 호출·비-view 외부 호출) 안의 읽기는 그대로 읽기다: `t.v(n++)` → 칸 `n` 과 `t.v(n)`. [「T3」]
   - 인자 안의 다른 view 조회(`t.v(u.w(x))`)는 칸을 내지 않는다 — 그 값은 바깥 조회의 인자로만 흐르기 때문이다. 바깥 칸 `t.v(u.w(x))` 하나뿐이고 `x` 칸도 없다. 찾기 표에는 그 지점이 남고(`arg_only`) 실행은 모름(⊤)으로 둔다. [「T4」]
   - 되돌림이 걸린 인자 연산(길이 밖 배열 index·0 나누기·산술 넘침)의 피연산자도 칸이 아니다(S1 (가)). `t.v(arr[i])` → 칸 `t.v(arr[i])` 하나, `arr`·`i` 없음. [「T9」] 한계: 인자 계산이 늘 되돌려지는 실행을 엔진이 정상으로 보일 수 있다(IRETURN_WHOLE_DESIGN 2.1).
   - 건너뛴 읽기는 칸 덮기 감사에 kind `ireturn_operand` 로 남는다(SLOT_COVERAGE_DEFINITION 8-3). (코드로 읽음 — StartFlow `_note_read` 313–321, `call` 1360–1369, `_start_slots` 2740–2756)
3. **이름 = `받는 쪽.함수(인자,…)<반환 접근>`.** 받는 쪽과 인자는 **시작 식**으로 적는다(DECISIONS 55). 이 글은 이름일 뿐이고, 그 안의 변수는 따로 넣지 않는다(2).
   - 받는 쪽은 형변환을 지운 주소의 시작 식이다. interface 이름은 글에 넣지 않는다. 그래서 지역 변수·받는 쪽 형변환·내부 함수 반환을 거친 같은 호출은 한 칸이다: `IA a = IA(und); a.f()`·`IA(und).f()`·`tk().f()`(tk 가 `IA(und)` 를 돌려줌) → `und.f()` 하나(ireturnSites 3). 서명이 같은 다른 interface 의 같은 호출도 한 칸이다. [「T10」 앞 둘]
   - 한 대상 함수 안에서 같은 글이 서로 다른 서명 σ 로 나오면 서명을 붙여 가른다: `und.g{g(uint256)}(y)`·`und.g{g(uint8)}(y)`. [「T10」 셋째]
   - 같은 σ 인데 반환 모양 ρ 가 다르면 소스 자리마다 칸이다(5 의 `#k`). [「T10」 넷째]
   - 이름 붙인 인자는 선언 차례로 적는다(`m({b: x, a: 2})` = `t.m(2,x)`). 내부 함수가 돌려준 memory 의 필드, storage 포인터 파라미터를 지난 필드를 따라가는 것은 옛 판과 같다. [시험 `test_ireturn_sites` 의 받는 쪽 축 11·이름 붙인 인자 축, `test_ra_widen` 「recvNew」·「recvPtr」]
   (코드로 읽음 — StartFlow `_ir_sig` 1400, `ireturn_text` 2408, engine_api `_ireturn_final_keys` 2075(몸은 StartFlow `ireturn_final_keys` 2478–2511))
4. **같은 이름 = 같은 칸.** 같은 키의 지점이 여럿이면 칸 하나에 지점 수(`ireturnSites`, 2 이상일 때)를 적는다. 한 실행 안에서 같은 호출은 같은 값으로 본다. 한계: 두 호출 사이에 외부 상태가 바뀌어 다른 값을 돌려주는 실행은 나타내지 못한다(IRETURN_WHOLE_DESIGN 5 의 3 — 예 A). [시험 `test_ireturn_sites` 「view: 같은 서명의 두 결과는 같은 이름 …」, `test_ireturn_whole` 「T12」 — 자리 표 행 수 = ireturnSites]
5. **자리 번호 이름(옛 이름 없는 지점).** 받는 쪽이나 인자 가운데 시작 식 하나로 적을 수 없는 자리가 있거나, 서명을 정하지 못하거나, 한 지점에 문맥마다 다른 키가 부딪히면 그 조회의 이름은 `글#k` 다(`t.v(list[i])#1`). 글은 호출식의 정규 렌더(`IrWalk.render` — 공백·불필요한 괄호·리터럴 정규형, IRETURN_WHOLE_DESIGN 2.4)이고, k 는 같은 글의 소스 자리(호출식) 가운데의 차례다(1 부터, 칸 도출의 표 걸음 차례 — 대상 → modifier → callee, 깊이 우선). [「T7」 같은 글 두 자리 #1·#2, 대상 #1·callee #2 와 siteLines, 「T13」 렌더 갈래 열다섯]
   - 이 칸은 **값을 받는다**(`siteNamed = True`, `opaque = False`). 넣은 값은 "이 자리에서 조회가 돌려주는 값" 이다. 반복 안의 자리는 모든 바퀴에 같은 값을 가정한다 — 바퀴마다 다르면 범위로 넣는다. [「T5」 — 값 4 → r = 4, 범위 [4,6] → r = [4,6]]
   - 한 소스 자리가 여러 문맥으로 닿아도 칸은 하나다. 같은 틀의 두 자리는 `#1`·`#2` 로 따로다. [「T7」]
   - 펼친 칸(struct 필드·튜플 원소·배열 원소)은 키 뒤에 접근을 붙인다: `t.info(k)#1.a`, `t.pair(k)#1[0]`. 모두 siteNamed 이고 값을 받는다. [「T6」, `test_unnamed_expand`]
   - 줄 번호는 키에 넣지 않는다. 다른 줄을 고쳐도 키가 그대로다. [「T8」]
   - 이름이 정해지지 않는 까닭(받는 쪽·인자 자리 × ★·반복·둘 이상)은 옛 판과 같다 (코드로 읽음 — `_ir_part`).
   - 결과를 열쇠로 읽으면 그 칸의 이름이 열쇠에 들어간다(`mp[t.v(a)#1]`, indexIReturns, varMode = False — 구체 키로 넣는다). 옛 판처럼 뿌리 전체 칸으로 가지 않는다(설계 2.3-3, 이어서 187 고침).
     구현: 칸 도출은 view 조회의 결과를 (문맥, 식)마다 자리표시 글로 두고, 표 전체로 칸 키가 정해진 뒤 바꾼다(StartFlow.site_names) — 서명 붙임 `{σ}`·반환 모양이 갈린 자리·사슬마다 다른 키도 같은 길. 범위도 받는다(DECISIONS 9 — 규칙 A 출처 아님·범위 허용·선택자 칸). [시험 `test_ireturn_whole` 「T15」 — 구체 키 mp[5] 7 → y 7, 범위 [5,6] → y [7,8], 반복 안 자리 `mp[t.v(list[i])#1]`]
   (코드로 읽음 — engine_api `_ireturn_final_keys` 2075 → StartFlow `ireturn_final_keys` 2478–2511, engine_api 칸 메타 `siteNamed` 6214–6219, 입력 거부를 지움 `siteNamed` 6586)
6. **돌려주는 값의 모양.** 옛 판의 표 그대로다(값 하나·튜플·struct 네 겹·배열 원소 목록).
7. **만들지 않는 것.** 옛 판 그대로다(비-view·컨트랙트 타입·`new`·`call` 류·`this.f()`·자기 캐스트·using-for·주소 내장 멤버·`I.f.selector`). 비-view 조회의 받는 쪽·인자 읽기는 칸이다.
8. **칸 메타.** `ireturnCanon`(찾기 표·입력 줄과 견주는 호출 부분 키), `ireturnSig`(σ = `m(ABI 타입,…)`), `ireturnReturns`(ρ = 반환 ABI 타입 목록), `siteLines`(그 칸이 덮는 모든 자리 — `{contract, fn, line}`, contract 는 그 자리가 든 함수·modifier 를 선언한 컨트랙트라 한 분석 안에서 파일을 정한다; 화면 정보, 키 아님). [「T1」 σ·ρ·canon, 「T11」 siteLines 두 자리, 「T11b」 부모 컨트랙트(의존성 파일)의 modifier 안 자리 → contract = 부모 이름]
9. **실행 때 찾기.** 옛 판 그대로다 — (문맥 사슬, 노드 번호, 호출식 번호) → 키 표. 해석기는 바꾸지 않았다. 표에 없는 지점은 명시 오류로 멈춘다. (코드로 읽음 — StartFlow `ireturn_table` 2427, Evaluation `_ireturn_lookup_v23` 510)

### 7.5 대상 함수 자신의 storage 참조 파라미터 — 지원하지 않는다

대상 함수의 파라미터가 `Grant storage s` 이고 그 파라미터를 거치는 접근(읽기·쓰기·다른 함수에 넘기기)이 하나라도 있으면, 입력과 상관없이 **해석 전에 명시적으로 멈춘다**(`StorageParamUnbound`). 실험에서는 "지원 안 됨" 으로 센다.

- 까닭: 그 참조가 어느 상태변수를 가리키는지는 소스만으로 정해지지 않는다(같은 함수가 여러 자리에서 불림 — ERC20Snapshot._updateSnapshot). 사용자 결정(2026-12-26, "응 그렇게 미지원으로 하고 회귀에 같이 넣자"): 가리킬 곳을 골라 해석하는 길은 무엇은 되고 무엇은 안 되는 것이 일관되지 않아 두지 않는다.
- 가리킬 곳 칸(위치 입력)은 없다. 그 파라미터 이름으로 입력을 넣어도 받지 않는다(그 함수는 해석하지 않는다). [시험 `test_storage_param_unbound` 「U1」–「U4b」·「U8」·「U8b」, `test_param_dyn_array` 「P7」·「P8」, `test_zero_init` t1–t4]
- 멈추지 않는 것: 쓰지 않는 storage 파라미터(칸도 없음), 대상이 부른 함수의 storage 파라미터(부르는 자리의 인자로 묶임 — 지원). [「U5」·「U6」·「U9」, `test_zero_init` w1·w3]
- 라이브러리 대상 함수도 같다(27-20). [「U7」, `test_param_dyn_array` 「P2」·「P5」·「P6」]
- 어디든 가리킬 수 있음(may-alias)으로 해석하는 길은 학위논문에서(27-20 과 함께).

(코드로 읽음 — engine_api `_storage_params_used`, `_interpret` 의 멈춤, Utils/Errors.StorageParamUnbound — 줄 번호는 합칠 때 grep -n 으로)

---

## 8. 넣을 수 있는 값

**값의 타입이 정한다.** 같은 `uint256` 이면 파라미터든 상태변수든 외부 반환값이든 넣는 방법이 같다.

1. **정수**: 범위 `[아래, 위]`. 한쪽을 비우면 그쪽은 타입의 끝까지다. 둘 다 비우면 넣지 않은 것이다.
2. **bool**: `true`, `false`, `any`.
3. **address**(계약·인터페이스 변수 포함): 주소 하나(`0xA1`, 십진수, `this`). 범위는 없다.
4. **enum**: 멤버 하나.
5. **`bytes1`–`bytes32`**: 16진수 하나.
6. **동적 배열**: 원소마다 그 타입의 값. 빈 배열은 길이 0. 외부 반환 배열도 같다 — 원소 키는 리터럴 index 만(`tA.rq(a).arr[0]`), 길이 = 넣은 가장 큰 index + 1, 띄운 원소는 ⊤, 원소를 넣지 않으면 길이 ⊤, `.length` 는 값 하나만, 정적 배열의 `.length` 는 칸이 아니다. 외부 반환 배열의 원소는 범위도 받는다. [시험 `test_ireturn_array_input` 「f1 원소 두 개 …」·「f1 변수 index 원소 키는 거부」·「f2 띄운 원소 …」·「f5 `.length = 0` = 빈 배열」·「f5 `.length` 범위는 진단으로 거부」·「f4 정적 배열의 `.length` 는 입력 칸이 아니다」, 상태변수 배열 「상태변수 xs.length 범위도 진단」]
7. **storage 파라미터**(대상 함수 자신의 것): 넣을 수 없다 — 그 함수는 해석하지 않는다(7.5) (근거: DECISIONS 27-73).
8. **`bytes` 와 `string`, 전체 칸**: 넣을 수 없다. 자리 번호 IReturn 칸(`글#k`)은 값을 받는다(7.4 의 5 — v24, 예전엔 이름 없는 IReturn 칸에 값을 넣으면 오류였다) (근거: DECISIONS 73 — 통째 조회·자리 번호 이름, IRETURN_WHOLE_DESIGN 2.3·2.4).

넣지 않은 칸은 "모름"이다. 0 이 아니다(DECISIONS A-1).

종류가 다른 값, 모르는 종류, 잘못된 글은 오류로 알린다. 빈칸은 조용하다. [시험 `test_slot_keys` 2 부]

**mapping 의 키를 정하는 데 쓰이는 정수는 범위로 넣을 수 없고 값 하나만** 받는다(규칙 A, DECISIONS A-13). 같은 이유로 `balances[a]` 를 넣으려면 `a` 도 넣어야 한다. 숫자로 적은 칸(`balances[0xB2]`)은 다른 것 없이 넣을 수 있다. 칸 이름에 무작위 산술식이 든 열쇠에 넣은 값이 그 칸에 그대로 읽힌다. [시험 `test_slot_keys` 1 부]

입력 줄의 칸 이름 구간(`@StateVar`·`@Param`·`@GlobalVar`·`@IReturn` 부터 `=` 앞까지)에서는 intent 전용 단어(`array`·`any` 등 18 개)도 이름으로 읽는다(DECISIONS 61). [시험 `test_debug_key_words` A·C]

열쇠 글의 이름은 `.` 뒤의 멤버 이름과 문자열 리터럴 안의 글을 빼고 센다 — 멤버 `offerer` 가 지역 `offerer` 와 같아도 `_nonces[orders[0].parameters.offerer]` 를 받는다, 원소 키 `ids[entry.recipient][0]` 도 같다 [시험 `test_member_key_names`]. (코드로 읽음 — engine_api `_name_spans`·`_idents_in` — KNOWN_ISSUES I137)

---

## 9. 지금 코드의 한도

코드 안에 숫자로 박힌 한도다. 넘으면 무엇이 남는지를 함께 적는다.

1. **들어가는 깊이에는 상한이 없다.** 재귀만 들어가지 않는다. [시험 `test_slot_walk` — 깊이 5·7·12]
2. **Γ 모음의 상한 8.** 넘으면 자기 시작 값만 남기고 ★ 로 접는다 — 이름은 잃지만 입력 판정은 같다. [시험 `test_start_names_domain` 「상한 2 와 8 …」] 원소마다 조합한 수가 64(8 × 8)를 넘으면 그 식은 ★ 다 (코드로 읽음 — `_combine` 148–150).
3. **반복 머리에서 세 번까지는 합치기만** 하고 그 뒤 넓힌다(`WIDEN_AFTER = 3`). 고정점이 200 바퀴 안에 서지 않으면 명시 오류로 멈춘다. (코드로 읽음 — `StartNames.WIDEN_AFTER` 594, `StartFlow.body` 2240)
4. **struct 는 세 겹까지 펼친다.** 네 겹째는 통째 칸으로 남는다. (코드로 읽음 — `emit_path` 5823)
5. **배열 원소 안 struct 는 두 겹까지**, 그 아래는 "넣는 형식 없음". **배열 안 배열은 네 겹까지** 원소를 넣을 수 있다. (코드로 읽음 — `_array_schema` 1761·1784, `_element_leaves` 1750)
6. **외부 반환 struct 는 네 겹까지 펼친다.** (코드로 읽음 — engine_api `add_ireturn` 6107)
7. **모르는 memory 별칭의 타입 경로는 깊이 5 까지** 찾는다. 더 깊으면 그 뿌리 전체에 ★. [시험 `test_design_gaps` 「deep」]
8. **정적 배열 delete·0 값은 원소 32 개까지** 원소마다 쓴다. 33 개 이상이면 통째 ★. [시험 `test_design_gaps` 「dWbVal」] 타입을 7 겹 넘게 따라가지 않는다 (코드로 읽음 — `_sf_delete_plan` 5196).
9. (v24 에서 빠짐) storage 파라미터 후보의 깊이 한도 — 가리킬 곳 칸이 없어졌다(7.5) (근거: DECISIONS 27-73).
10. **IReturn 실행 표의 문맥 사슬은 64 단계까지.** 그보다 깊은 지점은 표에 없고 실행이 명시 오류로 멈춘다. (코드로 읽음 — `ireturn_table` 2443)

옛 판의 한도 가운데 "불린 함수 여섯 단계", "지역변수 다섯 개를 이은 것", "`return E` 다섯 개", "struct 생성식 여섯 단계" 는 없어졌다(12절).

---

## 10. 명시적으로 멈추는 것

조용히 틀린 칸을 내지 않고 이유와 함께 멈추는 꼴이다.

1. **해석하지 않는 Yul**(`YulUnsupported(kind)` — control·terminate·pointer·state_op·value·unparsed, DECISIONS 27-21). 칸 도출은 멈추지 않고 그 자리 뒤 상태 전체에 ★ 를 더한다(2.10). 호출 폐포에 그런 Yul 이 있으면 생성기가 정적으로 unsupported(yul) 로 단다(27-41). (코드로 읽음 — `Utils/Errors.py` `YulUnsupported` 76–93, `StartFlow.ex` 669–677)
2. **들어가지 않는 호출이 돌려준 storage 참조**(`SkippedCallStorageRef(why)`, why = recursion·no_body·variable, DECISIONS 58). 해석이 그 참조를 쓰려 할 때 멈춘다. [시험 `test_literal_keys` [58] 세 꼴]
3. **자유 함수(파일 수준 function)와 파일 수준 `using … for … global`** — 분석이 "Contract context not found" 로 멈춘다(DECISIONS 66, KNOWN_ISSUES I128, 실험 뒤 고침, 데이터셋 0). [시험 `test_file_level` 「[멈춤]」 두 꼴]
4. **파라미터·이름 있는 반환이 상태변수와 같은 이름**(`UnsupportedShadowing`). (코드로 읽음 — `StaticCFGFactory` 의 `_locals` 259–267, `ContractAnalyzer._reject_param_shadowing` 362–367)
5. **칸 이름에 내부 표시가 새어 나감**(`InternalMarkerLeak`), **열쇠 안 IReturn 출처가 칸과 맞지 않음**(`SlotProvenanceError`) — 칸 도출 자신의 불변식이다. (코드로 읽음 — engine_api `_outs` 6231–6261)

해석 쪽에서만 멈추는 꼴(칸 목록은 나온다): for-init 이 상태변수를 가린 뒤 그 이름을 읽음(UnresolvedName, KNOWN_ISSUES I109), unchecked 블록 안에서 가림 [시험 `test_v23_slots` 「(나) for-init …」·「(나) unchecked 블록 …」].

---

## 11. 지금 코드가 잘못하는 것, 그리고 설계와 다른 곳

### 11.1 결함이거나 결함일 수 있는 것 (아직 고치지 않음)

1. **(가) 감기는 상수식의 칸 이름이 다른 칸을 가리킬 수 있다 — 확인 필요.** unchecked `uint8 t = 255; t += 1; y = g[t];` 의 칸 이름은 `g[255 + 1]` 이다 [시험 `test_const_fold` 「wrapKeep」 — 이름만 보고 실행은 보지 않음]. 실제로 읽는 칸은 g[0] 이다(forge). 글 `255 + 1` 에는 uint8 이라는 타입이 없으므로, 이 글을 열쇠로 계산하면 256 이 되어 다른 칸일 수 있다. 입력 쪽(규칙 B)이 이 글을 어떤 타입으로 계산하는지는 확인하지 않았다. (코드로 읽음 — `StartFlow._bin_mk` 460–474, `ConstFold` (마)) 데이터셋에서의 규모(검증 세션의 정적 셈, VERIFY_I 104 절 — 실행 확인은 아님): 본 폴더 sweep out_M 의 칸 19,441 가운데 열쇠가 리터럴만의 산술인 칸은 0 이다. 산술 열쇠는 62 칸(24 함수)이고, 그 가운데 unchecked 가 든 소스는 AMPT·AMPTChild `_writeCheckpoint` 의 `nCheckpoints - 1` 셋뿐이며 `nCheckpoints > 0` 가드 뒤에 있다. 확인 탐침은 `IQDebug_w23_aux/probe_wrap/`(LOG_impl I-2026-12-24-218 이어서 145). 한계로 정함(2026-12-25, DECISIONS D2 절 69, KNOWN_ISSUES I136).
2. **(나) require 문구 식 안의 읽기도 칸이 된다 — 해석기는 그 함수를 실행하지 않는다.** StartFlow 는 노드의 `message_expr` 을 지나가고 그 안의 내부 호출에 들어간다(`StartFlow.body` 2230–2232). 해석기는 오류 문구를 만드는 view·pure 함수를 실행하지 않는다(DECISIONS C-45 의 예외, `Interpreter/Engine.py` 의 `message_expr` 152). 그래서 해석이 읽지 않는 칸이 남는다. 남는 칸이라 건전성에는 해가 없다. 옛 판은 이 자리를 훑지 않았다. (코드로 읽음)
3. **(다) `immutable` 이 모르는 호출 뒤 ★ 를 받는다.** 들어가지 않는 비-view 호출·`sstore`·`delegatecall` 뒤 상태 전체 ★ 는 immutable 에도 닿는다(`StartNames.Gamma.read` 390–397 가 `is_state` 인 모든 뿌리에 ★, engine_api `is_state` 5339–5340 의 `is_state` 에 immutable 이 듦). 해석기는 immutable 을 그런 요약이 지우지 않게 표시한다(`EnhancedSolidityVisitor` 의 `immutable` 387–389). 그 뒤 immutable 로 만든 열쇠는 이름을 잃고 전체 칸이 된다(건전, 정밀도 손실). (코드로 읽음)
4. **(라) 상수 인자의 `keccak256` 열쇠가 이름을 잃는다.** 해석기는 인자가 상수 바이트열이면 keccak256 을 계산한다(DECISIONS A-26-1). 칸 도출은 keccak256 결과를 늘 ★ 로 본다(`_BUILTIN_CALLS` 76, `_call` 1442–1445). 그래서 `m[keccak256("R")]` 을 읽으면 전체 칸 `m` 이 남는다. 이름 있는 constant(`ROLE`)로 쓰면 이름 그대로라 이 문제가 없다. (코드로 읽음)
5. **(마) 값을 바꾸는 열쇠(`nums[b++]`)는 이름을 잃는다.** 열쇠 식의 값을 `val` 이 ★ 로 보아(`StartFlow._val` 643–645) 전체 칸 `nums` 가 남는다. 시작 식으로는 `nums[b]` 이다. 건전하다. 옛 판은 "그대로 넣을 수 있다" 표시를 잘못 붙였다. (코드로 읽음)
6. **(바) 해석기가 쓰지 못하는 칸 이름.** 칸 이름은 맞지만 해석기가 그 값을 쓰지 못하는 꼴이 둘 있다 — 해석기(코어) 쪽 빈틈이다. 넘치는 `<<`(`uint8 255 << 4` 의 칸 `g[240]` — 해석기는 TOP) [시험 `test_const_fold` 「shiftTrunc」 — 구간 안인지만 봄], 초기화식 없는 memory `bytes`·`string` 의 길이(칸 도출은 해석기에 맞춰 전체 칸으로 둠) [시험 `test_zero_mem` 「bytesLen」·「bytesNamed」].
7. **(사) 해석하지 않는 Yul 안의 memory 쓰기.** Yul 미지원 문장을 지나면 상태 전체에만 ★ 를 더하고 memory 뿌리에는 더하지 않는다(`StartFlow.ex` 669–671). 설계(10 절 1)는 "그것이 쓸 수 있는 이름에 ★" 다. 해석이 그 문장에서 멈추므로 실행 결과에는 닿지 않는다. (코드로 읽음, 영향 확인 못함)
8. **(아) Yul 환경 값 칸은 Γ 가 아니라 옛 스캔의 footprint 로 낸다.** 그래서 닿지 않는 자리의 `chainid()` 도 GlobalVar 칸이 된다(engine_api `_yul_seen` 5626–5633 — 옛 `enqueue` 걸음이 들어간 함수 집합). 남는 칸이다. (코드로 읽음)

옛 판 9절의 결함 (가)–(마)는 v23 에서 없어졌다(12절 29–33). (바)의 "함수를 담은 상태변수가 정수 칸으로 나온다" 는 v23 에서 확인하지 않았다.

### 11.2 설계와 다른 곳

설계 = `evaluation/SLOT_START_NAME_DESIGN.md`. 규칙 본문은 코드를 따랐다.

1. (v24 에서 해결) **이름 없는 IReturn 지점의 (+) 상수 항목** — 이름 없는 지점이 없어져(소스 자리마다 `글#k` 칸이 값을 받음, 7.4 의 5) 이 다름도 없어졌다(KNOWN_ISSUES I127 해결) (근거: DECISIONS 73 — 통째 조회·자리 번호 이름, IRETURN_WHOLE_DESIGN 2.3·2.4).
2. **결과를 쓰지 않는 view 외부 호출의 IReturn 칸** — 설계 5 절 0(78 행)은 "IReturn 칸이 생기는 호출은 view·pure 이고 반환값을 쓰는 호출뿐(27-40)" 이라 적었다. 코드는 결과를 버리는 문장·`try` 자리에서도 칸을 낸다 [시험 `test_ireturn_sites` 의 `stmt`·`try` 자리 기대 = view 칸 하나]. 남는 칸이다.
3. **IReturn 키의 빈칸** — 설계 3 절 1(36 행) "공백은 지금처럼 뺀다". 코드는 인자 사이 쉼표 뒤 빈칸은 빼지만 인자 안 이항 연산자 양쪽에는 빈칸을 둔다(`StartFlow._bin_mk` 473·`ireturn_text` 2417). 입력은 칸 키를 그대로 싣으므로 동작은 같다(DESIGN_GAP B6).
4. **들어가는 깊이 상한** — 설계 2 절 5(27 행)는 상한이 없다. IReturn 실행 표만 문맥 사슬 64 에서 자른다(`ireturn_table` 2443, DESIGN_GAP B7).
5. **문구 함수** — 11.1 (나). 설계는 require 문구를 따로 말하지 않는다. 코드(StartFlow)와 해석기(C-45)가 다르다.
6. **Yul 미지원 문장의 ★ 범위** — 11.1 (사). 설계 10 절 1(180 행) "그것이 쓸 수 있는 이름에 ★" 대 코드 "상태 전체만".
7. **struct 묶음 접기(structGroup)** — 설계 11 절 1(232 행)은 읽지 않는 멤버를 화면에 접어 보이게 한다. 엔진·화면 모두 없다(DESIGN_GAP C3). 칸 규칙(읽은 멤버만)은 같다.
8. **entryKey·distinctFrom 필드** — 설계 12 절 2(259 행)는 없앤다. v23 에서는 값이 늘 비지만 DebugSlot 필드와 출력 코드는 남아 있다(engine_api `eq_distinct` 5909–5910, DESIGN_GAP B4). 칸 규칙에는 영향이 없다.
9. **옛 스캔이 계속 돈다** — 설계 12 절 2·5 는 옛 이름 옮기기를 바꿔 끼운다. 코드는 옛 스캔을 여전히 돌리고(engine_api `enqueue` 5620–5648) 칸 목록에서는 결과를 버린다(`compound` 5663–5666). IReturn 의 반환 접근 꼬리와 칸 메타, 감사의 세는 쪽, 조건 모으기의 옛 번역, Yul 환경 값(11.1 (아))은 아직 옛 스캔에서 온다. StartFlow 와 옛 스캔의 IReturn 지점이 어긋나면 `_v23_ireturn_unmatched` 에 남는다 [시험 `test_ireturn_sites` 단언 4 — 빈 목록].
10. **`StartNames.Gamma.resize` 의 머리말** 은 "길이는 강한 쓰기(보통 {★})" 라 적었지만 부르는 쪽(`push_pop` 1674–1680)은 `길이 + 1`·`길이 − 1` 을 넘긴다. 코드가 설계 2 절 2(24 행)와 같고 머리말만 옛 글이다.

---

## 12. 옛 판과 달라진 것

옛 판 = `evaluation/SLOT_RULES.md`(b229d155b92c). 줄 번호는 옛 판의 것이다.

1. **머리말(1 행)** — "지금 코드 기준, 2026-12-19" → "v23 코드 기준, 2026-12-25". 엔진 v19(지문 3cf85d32072e) → v23(fdc259f8892b).
2. **한 문장(19 행)** — "읽을 수 있는 값 가운데 시작할 때 이미 정해져 있는 것마다 slot, 이름은 대상 함수에서 쓸 수 있는 이름" → "읽는 자리마다, 그 자리가 시작 값을 볼 수 있으면 slot, 이름은 시작할 때의 식"(0절). 근거: DECISIONS 55.
3. **실행되지 않는 줄(31 행)** — "return 뒤의 줄도 slot" → 닿지 않는 문장은 slot 이 아니다, 늘 거짓인 갈래는 여전히 slot(0절). 근거: `StartNames.run`(코드로 읽음), 설계 12 절 4 (가).
4. **식을 훑는 방식(35–76 행)** — "모든 식을 문법으로 훑는다" → Γ 를 CFG 위로 흘리고 읽기마다 판정한다(1절). 빠짐없음은 `test_slot_walk` 가 문법 갈래마다 본다.
5. **호출 옵션(53 행, 431 행 결함 (나))** — "아무것도 안 함" → 옵션 식을 지나간다(1.2). 근거: `test_slot_walk` 의 FunctionCallOptions·`a.call{value: …}`.
6. **modifier(88 행, 434 행 결함 (마))** — "인자 식 자체는 훑지 않는다" → 인자를 대상 문맥에서 계산하고 그 안의 읽기·호출도 slot(1.4·3.4). 근거: `test_slot_walk` modifierInvocation, `test_v23_slots` (바).
7. **require 문구(91 행)** — "훑지 않는다" → require 의 문구 식은 Γ 가 지나간다(1.1, 11.1 (나)). revert 의 문자열은 그대로 훑지 않는다. 근거: 코드로 읽음.
8. **assembly(92 행)** — "환경 값만 GlobalVar, 저장소를 다루면 slot 없음" → builtin 효과 규칙(2.10), 미지원 Yul 은 상태 전체 ★. 환경 값 GlobalVar 는 그대로. 근거: `test_design_gaps` [A7].
9. **식만 있는 문장(93 행, 432 행 결함 (다))** — "훑지 않는다" → 지나간다. 근거: `test_slot_walk` expressionStatement.
10. **본문의 글자 규칙(1.3, 95–97 행)** — 없어졌다. 상태변수·전역 값은 Γ 의 읽기로만 칸이 된다. 근거: engine_api `scalars` 5988·`_V23_SLOTS` 6046(코드로 읽음), `test_slot_walk` 머리 주석.
11. **이름 바꾸기(2절, 101–220 행)** — 파라미터·지역·`return E`·포인터마다 따로 둔 바꿔 쓰기 규칙(eq_local·eq_call·member_def·construction_of·pointer_bindings) → Γ 하나(2절). 근거: 설계 12 절 2, DECISIONS 55.
12. **이름 붙인 인자(118 행)** — "타입을 가리지 않고 모두 들어간다" → 타입으로 거른다(3.1 의 6). 근거: engine_api `type_fit` 4744(코드로 읽음).
13. **넘긴 인자가 다르면 따로(121 행)** — → 부른 곳마다 따로, 맥락이 같으면 한 번(3.2 의 5). 근거: `test_start_flow` 「부른 곳마다 따로」.
14. **파라미터에 다시 대입(134–139 행)** — "`balances[a]` 와 전체 `balances`" → 바뀐 값을 따른다(`q = owner; balances[q]` → `balances[owner]`). 근거: 2.2 의 1, `test_start_flow` 「(나) 바뀐 이름」.
15. **지역변수(141–159 행)** — "대상 함수 안이면 `balances[k]` 그대로 + '대신 `balances[a]`' 표시(entryKey)", "두 번 정해지면·초기화식의 상태변수가 먼저 쓰이면 바꾸지 않음" → 칸 이름 자체가 시작 식(`balances[a]`), entryKey 없음. 두 갈래가 같은 값이면 이름이 서고 다르면 없다. 먼저 쓰인 상태변수는 쓴 값을 따른다. 근거: `test_start_flow` 「(가)」, `test_key_rewrite` 의 v23 기대(400–418 행 주석).
16. **호출이 키(161–171 행)** — "본문이 `return E;` 하나일 때만, modifier 달린 함수는 바꾸지 않음, 라이브러리 `x.add(1)` 은 바꾸지 않음, 외부 호출은 바꾸지 않음" → 모든 나가는 길의 모음(하나면 이름), modifier 도 지나감, using-for 라이브러리도 따라감(`g[sa + 1]`), 외부 조회는 IReturn 이름으로 열쇠에 든다. 해시는 여전히 이름 없음. 근거: 3.3, `test_ra_widen` 「usingFor」, `test_ireturn_sites` 「[비-view 결과의 이름]」.
17. **struct·배열 리터럴(173–177 행)** — "숫자 index 일 때만", "지역 struct 멤버는 대입이 하나뿐이고 지배할 때만" → Γ 가 필드마다 값을 들고 간다(2.6). 근거: `test_ra_widen` 「ctorLocal」, 코드로 읽음.
18. **`this.f()`(179–187 행)** — `msg.sender` → `address(this)`, `msg.value` → 0 은 같다. `msg.value` 는 옵션으로 보낸 값이 있으면 그 값이다. 옛 결함 "쓰이지 않는데 `msg.sender` slot 이 남는다"(435 행)는 없어졌다. 근거: 3.5, `test_start_flow` 「this.g() 안의 msg.sender」.
19. **storage 를 돌려주는 함수(196 행)** — "돌려주는 위치의 모든 멤버" → 읽은 멤버만(2.5 의 6). 근거: 코드로 읽음.
20. **반복 변수(199–210 행)** — 자리표시자는 같다. 거꾸로 세는 반복은 "칸을 직접 고르라" 표시 → 전체 칸. 끝 값이 반복 안에서 바뀌면 전체 칸. 근거: 5.2, `test_key_rewrite` 「… 전체 칸 feeds」.
21. **외부 반환값(2.9, 212–220 행; 6.4, 358–376 행)** — "불린 함수에 적힌 글자 그대로, 인자는 적지 않는다, 서로 다른 함수의 `t.balanceOf()` 는 칸 하나, 받는 쪽이 호출이면 `IToken().f()`" → 받는 쪽·인자를 시작 식으로 적는다, 인자가 다르면 다른 칸, 묶음 없음, 이름 없는 지점은 입력 칸이 아님(7.4). 배열 반환은 "넣을 형식 없음" → 원소 목록. 근거: DECISIONS 55(A-8 바꿈), `test_start_flow` 「callee 파라미터를 인자로 쓴 외부 조회」, `test_ireturn_sites`, `test_ireturn_array_input`.
22. **쓰기(3절, 224–248 행)** — "쓰는 자리에도 대개 slot, 생기지 않는 유일한 경우는 불린 함수의 `=` + 옮길 수 없는 mapping 키" → **쓰기만 하는 자리는 slot 이 아니다.** 상태변수 하나에 쓰기(`cap = a`), `balances[a] = 3`, `grants[d] = Grant(…)`, `delete nums[c]` 모두 칸이 없다(열쇠만 읽음). 예외는 동적 배열의 경계 검사 길이와 push·pop 의 길이(4.4). 근거: DECISIONS 56, `test_slot_containers`, `test_dyn_array_slot` 「mvW」, `test_key_rewrite` 「writeOnly2」, probe11.
23. **개발자가 칸을 고르는 slot(4.1, 254–261 행)** — 대상 함수의 지역변수·함수 호출 키의 "그 글자로는 값을 받지 않는" 템플릿 칸 → 없어졌다. 이름이 서면 그 이름, 아니면 전체 칸(5.1). 반복 변수 자리표시자만 남는다(5.2).
24. **먼저 쓰임(4.3 의 3, 284–293 행)** — "이름을 적을 수 있어도 전체 칸을 함께 남긴다", "다른 칸을 먼저 썼을 수 있으면 distinctFrom 조건" → 쓴 값을 따라 이름이 서고(`owner = a; balances[owner]` → `balances[a]`) 전체 칸은 남지 않는다. 겹칠 수 있는 쓰기 뒤 후보가 둘 이상이면 이름 없음(전체 칸). distinctFrom 은 없어졌다. 근거: DECISIONS 55·60, `test_start_flow` 「(나)」·「(다)」, `test_label_names`(v23 기대 `z[1]`·`z`).
25. **struct(5 의 4, 311 행)** — "struct 변수나 파라미터를 하나라도 읽으면 모든 멤버" → 읽은 멤버만(상태변수·파라미터 모두), 통째로 쓰면 모두. 근거: DECISIONS A-32 갱신, `test_design_gaps` [A3]·[A3b].
26. **이름이 같은 것(5 의 7, 314 행)** — "대상 함수의 지역변수가 상태변수와 같은 이름이면 남는 slot 하나(글자 규칙)" → 블록 범위대로 풀고 남는 칸이 없다. 파라미터 가림은 여전히 미지원. 근거: `test_v23_slots` (나), 10절 4.
27. **파라미터(6.2, 341 행)** — "파라미터는 본문이 읽지 않아도 모두 생긴다" → **읽힐 때만 생긴다**(4.6). `fUnread(a, b) { return a; }` → `a` 만, `fParamAssign(a) { a = 5; return a; }` → 칸 없음. 위치 칸·위치 힌트도 같은 집합. 근거: 사용자 결정 2026-12-22, DECISIONS A-6 갱신, 설계 11 절 2(235 행), engine_api `_read_params` 5764, 검증 실행 기록 probe11(VERIFY_P-2026-12-23-193 45 절).
28. **값(7절, 388–403 행)** — 외부 반환 배열을 넣을 수 있게 됐다, 이름 없는 IReturn 칸은 입력을 거부한다, 종류가 다른 값은 알린다(옛 결함 (바) "알리지 않고 버린다"). 근거: `test_ireturn_array_input`, `test_unnamed_expand` [I], `test_slot_keys` 2 부.
29. **한도(8절, 407–422 행)** — "불린 함수로 여섯 단계까지, 일곱째는 말없이 사라진다"(결함 (가)) → 상한 없음. "지역변수 다섯 개", "`return E` 다섯 개", "struct 생성식 여섯 단계" → 없어졌다. 새 한도: Γ 모음 8, 넓힘 3, 고정점 200 바퀴, delete·0 값 32 원소, 모르는 별칭 깊이 5, IReturn 표 사슬 64(9절). struct 세 겹·원소 struct 두 겹·배열 네 겹·외부 반환 struct 네 겹·위치 후보 세 단계·식 깊이 안전장치는 같다. 근거: `test_slot_walk` 깊이 12, 코드로 읽음.
30. **결함 (나)·(다)·(마)(431–434 행)** — 없어졌다(5·6·9 번 항목). 근거: `test_slot_walk`.
31. **결함 (라) 괄호(433 행)** — 글은 우선순위에 맞춰 괄호를 둔다(`IrWalk.operand`). 근거: `test_slot_keys` 1 부(무작위 산술식 열쇠에 넣은 값이 그대로 읽힘).
32. **결함 (바)(435 행)** — `msg.data` 가 `data` 상태변수 칸을 만들던 것은 글자 규칙이 없어져 없어졌다(코드로 읽음). 이름 붙인 인자는 12 번. `this.f()` 안 `msg.sender` 는 18 번. 타입이 다른 값은 28 번. `nums[b++]` 는 이제 전체 칸(11.1 (마)). 함수를 담은 상태변수의 정수 칸은 확인하지 않았다.
33. **정리 틀 제안(10절, 439–445 행)** — 뺐다. v23 의 규칙은 Γ 한 장치에서 나오므로 "문법 + 이름 바꾸기" 틀이 맞지 않는다. 빠짐없음은 여전히 `test_slot_walk` 가 문법 갈래마다 본다.
34. **근거(449–472 행)** — 코드 위치를 v23 의 것으로 바꿨다(아래).

**v24(2026-12-26–27, MERGE_LIST_9):** interface 조회는 통짜 한 칸 — 받는 쪽·인자 읽기는 칸이 아님(7.4 의 2), 이름 없는 지점은 `글#k` 로 값을 받음(7.4 의 5),
받는 쪽 형변환을 지운 이름과 σ·ρ 로 가름(7.4 의 3, 2.7 의 1), storage 파라미터의 동적 배열 = 배열 칸(7.2), 대상 함수 자신의 storage 참조 파라미터를 쓰는 함수는
해석하지 않음(StorageParamUnbound, 7.5 — DECISIONS 27-73), 이름 없는 조회의 결과도 열쇠 이름(5.1·5.2), 깃발 뒤 강한 쓰기·Yul 대입·let·가리는 선언(2.4 의 5·2.10 의 4·2.2 의 8 — merge7 초안에서 옮김).

---

## 근거

### 코드 위치 (지문 9ba6f6bb117c, 본 폴더)

본 폴더 `engine_api.py` 는 사본과 줄끝(CRLF)만 다르고 줄 번호가 같다(LOG_impl I-2026-12-24-218 이어서 139). 줄 번호는 2026-12-27 v24 판으로 옮겼다 — v23 판(커밋 5e6004d)의 줄을 지금 파일과 difflib 로 맞추고, 맞지 않은 일곱 곳은 grep -n 으로 정했다(`IQDebug_w23_aux/merge9m/docs/map_basis.py`·`apply_basis_lines.py`, LOG_impl 이어서 209). 10 절의 `YulUnsupported` 는 옛 판부터 80 이었으나 class 줄은 76 이다.

| 절 | 위치 |
|---|---|
| 0, 1.1 흐름 | `Analyzer/StartFlow.py` `run_target` 365, `body` 2153–2266, `stmt` 2290–2377; `Analyzer/StartNames.py` `run` 598–647 |
| 1.3 자리·읽기 | `StartFlow.places` 395–434, `val`·`_val` 528–645, `ex` 648–777, `_ex_place` 932–950(v24 — 옛 `_ex_loc` 가 없어지고 접근 사슬 앞부분의 위치 실행도 맡음, `ex` 734); `Analyzer/IrWalk.py` `_SINGLE`·`call_options` 15–109(표·`children`·`node_exprs`·`has_body`·`callee_expr` 등 걷기 도우미) |
| 2.1 모음 | `StartNames` `MAX_SET`·`STAR` 38–39, `fold` 57, `single` 74, `read`·`_read` 390–437, `is_input` 439–442; `StartFlow._combine` 142–159, `_clean` 129–139 |
| 2.2–2.4 쓰기 | `StartFlow.assign` 891–925, `assign_value` 982–1021, `unary` 1239–1259, `write_paths` 843–875; `StartNames.write` 445, `weak_write` 465, `keys_may_equal` 150, `may_alias` 160, `join` 530, `widen`·`_widen` 564–590, `WIDEN_AFTER` 594 |
| 2.5 storage | `StartFlow.stmt` 2303–2316, `assign` 907–912, `top_reason` 952–980 |
| 2.6 memory | `StartFlow.bind_memory` 1161–1221, `_alias_bind` 1033, `_zero_obj` 1058, `_bind_callmem` 1078, `_callres_val` 1104, `_bind_rets` 1124, `_ret_fallthrough` 1149, `mem_targets` 831, `_typed_subpaths` 806; engine_api `zero_writes` 5514, `same_type` 5485 |
| 2.7 글 | `StartFlow._value_cast_base` 1329–1358, `_same_type_cast` 1306, `_bin_mk` 460–474, `_wrap_arg` 203, `_ternary` 185; `Utils/ConstFold.py` 1–20; `Utils/StringLit.py` 1–9; engine_api `_sf_const_lit` 5250–5260·`const_literal` 5418, 출구 검사 6229–6253 |
| 2.8 파일 수준 | engine_api `struct_defs`·`enum_names` 2855–2874 |
| 2.9 delete | engine_api `_sf_delete_plan` 5194–5233, `delete_writes` 5525 |
| 2.10 Yul | `StartFlow._yul_builtin_effect` 89–101, `ex` 654–677; engine_api `_yul_footprint_items` 2213–2247, 5626–5633 |
| 3.1 후보 | engine_api `candidates` 4023–4095, `is_base_name` 4097, `type_fit` 4719–4761; `IrWalk.has_body` 83 |
| 3.2–3.4 들어가기 | `StartFlow.call`·`_call` 1360–1642, `enter` 1900–2047, `_through_mods` 2053–2098, `_merge_rets` 2138, `_location_args` 1644 |
| 3.6 들어가지 않음 | `StartFlow.unfollowed` 1686–1702, `_by_value` 1713, `_arg_is_value` 1704; engine_api `unfollowed_internal` 5602 |
| 3.7 외부 | `StartFlow._call` 1468–1475·1494–1569(저수준·외부) |
| 4 입력 판정 | `StartFlow._start_slots` 2605–2784; engine_api `_V23_SLOTS` 5657–5779(칸 모으기, 읽지 않는 파라미터 `_read_params` 5764, struct 파라미터 5765–5772), `_whole_use_names` 1488 |
| 5 이름 없음 | `_start_slots` 2718–2721, `StartFlow._loop_key` 488–519; engine_api `loop_var_info` 2722–2766, 5773–5778 |
| 6 거르기 | engine_api `statevars` 2464(constant)·`params` 2467(이름 없는 파라미터)·`intent` 5787–5811·`emit_path` 5820–5851·`add` 5885–5962·`footprint` 5975–5993(상태변수, 글자 규칙 끔 `scalars` 5988); `EnhancedSolidityVisitor` 의 `immutable` 387–397 |
| 7.4 IReturn | `StartFlow.ireturn_text`·`ireturn_template`·`ireturn_table` 2408–2475, `_ir_part` 2398; engine_api `add_ireturn` 6102–6119, 6121–6219 |
| 7.5 storage 파라미터 미지원 | engine_api `_storage_params_used` 1448, `_interpret` 의 멈춤 6667–6670; `Utils/Errors.py` `StorageParamUnbound` 96 |
| 8 값 | engine_api `match_slot` 6994, `_array_schema` 1756–1798 |
| 10 멈춤 | `Utils/Errors.py` `UnsupportedShadowing` 26, `SkippedCallStorageRef` 58, `YulUnsupported` 76; `Interpreter/Semantics/Storage.py` 의 `SkippedCallStorageRef` 623–626; `Analyzer/StaticCFGFactory.py` 의 `_locals` 259–267 |

### 시험 (본 폴더 회귀 전체 — LOG_impl I-2026-12-24-218 이어서 208, 134 개(건너뜀 1), 새 실패 0, 지문 9ba6f6bb117c)

v23 시험: `temp/test_start_flow.py`, `test_start_names_domain.py`, `test_v23_slots.py`, `test_design_gaps.py`, `test_unfollowed_args.py`, `test_ra_widen.py`(+`temp/ra_widen/RA.sol`), `test_file_level.py`(+`temp/file_level/FL.sol`), `test_zero_mem.py`(+`temp/zero_mem/ZM.sol`), `test_const_fold.py`(+`temp/const_fold/CF.sol`), `test_literal_keys.py`, `test_unnamed_expand.py`, `test_ireturn_sites.py`, `test_ireturn_array_input.py`, `test_debug_key_words.py`. v23 기대로 고친 앞 시험: `test_slot_walk.py`, `test_slot_keys.py`, `test_slot_containers.py`, `test_dyn_array_slot.py`, `test_label_names.py`, `test_key_rewrite.py`, `test_dispatch_slots.py`, `test_i33_dynamic_key.py`. 실행 값 기대가 forge 실측인 꼴은 시험 머리말에 그 출처(`IQDebug_w23_aux/forge_*`)가 적혀 있다. v24 에서 더한 칸 규칙 시험: `test_ireturn_whole.py`(7.4), `test_site_tok_loop.py`(7.4·5.1), `test_cond_site_keys.py`(조건 모으기의 조회 칸 키), `test_param_dyn_array.py`(7.2), `test_storage_param_unbound.py`(7.5), `test_yul_cast.py` 의 깃발 뒤 강한 쓰기(2.4 의 5, D2-68).

### 그 밖의 기록

- 검증 세션 탐침 probe11(읽지 않는 파라미터·쓰기 뒤 읽기 아홉 꼴): `paper/reviews/VERIFY_P-2026-12-23-193.md` 45 절.
- 규칙 변경의 기록: LOG_impl I-2026-12-24-218 이어서 103–120(A 묶음 A7·A3·A6·A3b·A1·A2, (라) 넓힘, 파일 수준 struct·enum, UDVT, 자유 함수·using global 멈춤, 0 값 memory, 상수식 접기).
- 설계와 구현의 차이 목록: `IQDebug_w23_aux/DESIGN_GAP_v23.md`(A 묶음은 이어서 103–110 에서 고쳐짐, B·C·D 는 11.2 에 반영).
- 결정: `evaluation/DECISIONS.md` A-6·A-32(갱신 표시), 27-18·27-21·27-23·27-34·27-41·27-42, D2-55–67. 이름 없는 IReturn: `evaluation/KNOWN_ISSUES.md` I127(v24 에서 해결 — DECISIONS 73). 자유 함수·using global: I128.
