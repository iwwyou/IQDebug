# slot을 만드는 규칙 모음 (지금 코드 기준, 2026-12-19)

이 글은 함수 하나를 디버깅할 때 **어떤 입력 칸(slot)이 저절로 생기는지**를 빠짐없이 모은 목록이다. 논문 문장이 아니라, 무엇을 어떻게 정리할지 고르기 위한 재료다.

읽는 법은 이렇다.

- **대상 함수**는 개발자가 디버깅하려고 고른 함수, **불린 함수**는 그 안에서 (몇 단계든) 불리는 함수다.
- 예의 화살표 오른쪽이 생기는 slot이다. `balances[a]`처럼 코드 글자로 쓴다.
- 예는 따로 적지 않으면 실제로 돌려 확인한 것이다. 코드만 읽고 적은 것에는 **(코드로 읽음)** 이라고 붙였다.
- 코드 위치와 실행 기록은 글을 끊지 않게 맨 끝 "근거"에 모았다.
- 지금 코드가 잘못하고 있는 것은 본문에 섞지 않고 9절에 모았다.

---

## 0. 한눈에 보기

규칙 전체는 다음 한 문장에서 나온다.

> 대상 함수가 실행되는 동안 **읽을 수 있는 값** 가운데, **함수가 시작할 때 이미 정해져 있는 것**마다 slot을 하나 만들고, 그 이름은 **대상 함수에서 쓸 수 있는 이름**으로 적는다.

여기서 일곱 묶음의 규칙이 갈라진다.

1. **어디를 훑는가.** 대상 함수의 모든 식과, 거기서 불리는 함수들의 모든 식을 훑는다. (1절)
2. **이름을 어떻게 바꾸는가.** 불린 함수 안의 이름은 대상 함수의 이름으로 바꾼다. (2절)
3. **읽기와 쓰기.** 쓰기만 하는 곳도 대개 slot이 생긴다. 생기지 않는 경우는 하나뿐이다. (3절)
4. **바꿀 수 없을 때.** 개발자가 고르는 칸, 배열 하나, mapping 전체, slot 없음 가운데 하나로 간다. (4절)
5. **거르고 합치기.** 상수, 배열 길이, 지역변수를 빼고, struct는 멤버로 펴고, 같은 이름은 하나로 합친다. (5절)
6. **종류와 모양.** GlobalVar, Param, StateVar, IReturn, 그리고 storage 파라미터가 가리킬 곳. (6절)
7. **넣을 수 있는 값.** slot의 종류가 아니라 값의 타입이 정한다. (7절)

slot은 **코드만 보고** 만든다. 값은 보지 않는다. 그래서 실제로는 실행되지 않는 줄(`return` 뒤의 줄, 늘 거짓인 갈래)의 읽기도 slot이 된다. 남는 slot은 비워 두면 되지만 빠진 slot은 넣을 방법이 없기 때문에, 모르면 만드는 쪽으로 기운다.

---

## 1. 식의 문법으로 본 규칙

### 1.1 문법 표

`Solidity.g4`의 `expression`이 가진 모든 갈래다. "하는 일"은 네 가지다.

- **slot**: 이 식 자체가 slot이 될 수 있다.
- **안쪽**: 이 식은 slot이 아니고, 안에 든 식만 훑는다.
- **들어감**: 불린 함수의 본문으로 들어가 다시 훑는다.
- **없음**: slot이 생기지 않고 더 볼 것도 없다.

| 문법 갈래 | 쓰는 꼴 | 하는 일 | 예 |
|---|---|---|---|
| IdentifierExp | `x` | **slot** — 파라미터, 상태변수일 때. 지역변수와 상수는 없음 | `total` → `total` |
| MemberAccess | `e.m` | **slot** — struct의 멤버, `msg.…`, `block.…`, `tx.…`, `address(this).balance`일 때. 그 밖은 안쪽 | `g0.amount` → `g0.amount`와 나머지 멤버 |
| IndexAccess | `e[i]` | **slot** — mapping이나 배열의 원소. index 안의 식도 따로 훑는다 | `balances[next[a]]` → `balances[next[a]]`, `next[a]` |
| IndexRangeAccess | `e[i:j]` | 안쪽 — 배열과 두 끝 | `xs[nums[a]:]` → `xs`, `nums[a]` |
| FunctionCall | `f(x)` | 안쪽(인자, 받는 쪽) + **들어감**(이 계약의 함수, 라이브러리). 다른 계약의 view 호출이면 **slot**(IReturn) | `_credit(msg.sender, v)` → `balances[msg.sender]` |
| FunctionCallOptions | `f{value: v}` | **아무것도 안 함** — 9절의 결함 (나) | `a.call{value: balances[a]}("")` |
| TypeConversion | `uint256(x)` | 안쪽 | `uint256(n)` → `n` |
| PayableFunctionCall | `payable(x)` | 안쪽 | `payable(owner)` → `owner` |
| MetaType | `type(T)` | 없음 | `type(uint256).max` |
| UnaryPrefixOp | `++x` `--x` `!x` `~x` `-x` `delete x` | 안쪽 | `!paused` → `paused`, `delete nums[c]` → `nums[c]` |
| UnarySuffixOp | `x++` `x--` | 안쪽 | `nums[b]++` → `nums[b]` |
| Exponentiation | `a ** b` | 안쪽 | 양쪽 |
| MultiplicativeOp | `a * b` `a / b` `a % b` | 안쪽 | 양쪽 |
| AdditiveOp | `a + b` `a - b` | 안쪽 | 양쪽 |
| ShiftOp | `a << b` `a >> b` `a >>> b` | 안쪽 | 양쪽 |
| BitAndOp, BitXorOp, BitOrOp | `a & b` `a ^ b` `a \| b` | 안쪽 | 양쪽 |
| RelationalOp | `<` `>` `<=` `>=` | 안쪽 | 양쪽 |
| EqualityOp | `==` `!=` | 안쪽 | 양쪽 |
| AndOperation, OrOperation | `a && b` `a \|\| b` | 안쪽 — 오른쪽이 실행되지 않을 수 있어도 양쪽 다 | `paused && nums[a] > 1` → `paused`, `nums[a]` |
| ConditionalExp | `c ? a : b` | 안쪽 — 세 식 모두 | `paused ? nums[a] : nums[b]` → `paused`, `nums[a]`, `nums[b]` |
| Assignment | `a = b` `a += b` … | 안쪽 — 양쪽. 왼쪽은 3절 | `total = cap` → `total`, `cap` |
| NewExp | `new T[](n)` `new C(x)` | 안쪽 — 길이와 인자. 만든 계약의 생성자로는 들어가지 않는다 | `new uint256[](nums[n])` → `nums[n]` |
| TupleExp | `(x)` `(a, b)` | 안쪽 — 원소마다. 괄호 하나는 없는 것으로 본다 | `(nums[a], total) = (nums[b], cap)` → 넷 모두 |
| InlineArrayExp | `[a, b]` | 안쪽 — 원소마다 | `[a, owner]` → `a`, `owner` |
| LiteralExp | `3` `"s"` `true` `hex"…"` | 없음 | |
| LiteralSubDenomination | `1 days` `2 ether` | 없음 | |
| TypeNameExp | `uint256` (타입 이름만) | 없음 | `abi.decode(d, (uint256))`의 둘째 인자 |

표로 보면 **slot이 될 수 있는 갈래는 넷뿐이다.** 이름(`x`), 멤버(`e.m`), 원소(`e[i]`), 그리고 다른 계약의 view 호출. 나머지는 모두 "안쪽을 훑는다"이거나 "없다"이다. 이 넷을 이어 붙인 것을 **접근 경로**라고 부르면, 규칙은 "가장 긴 접근 경로마다 slot 하나"가 된다. `grants[i].amount`에서는 `grants[i].amount`가 slot이고 `grants[i]`는 따로 slot이 되지 않는다.

### 1.2 식이 놓이는 자리

문법 표는 식 하나를 본 것이다. 식이 문장의 어느 자리에 있는지에 따라 훑는 범위가 정해진다.

1. **선언의 초기화식**은 훑는다. `uint256 x = nums[a];` → `nums[a]`
2. **대입의 양쪽**을 훑는다. (3절)
3. **`return`의 식**을 훑는다.
4. **조건식**을 훑는다. `if`, `while`, `for`, `do while`, `require`, `assert`가 모두 같다.
5. **`emit`의 인자**를 훑는다. `emit E(nums[a], _num(b));` → `nums[a]`, `balances[b]`
6. **`revert 이름(인자)`의 인자**를 훑는다. `revert Bad(nums[a]);` → `nums[a]`
7. **modifier의 본문**을 훑고, 파라미터는 넘긴 식으로 바꾼다. `modifier lim(uint256 k) { require(nums[k] > 0); _; }`를 단 함수가 `lim(a + 1)`로 쓰면 → `nums[a + 1]`. **인자 식 자체는 훑지 않는다.** `only(ownerOf(id))`에서 `ownerOf`가 읽는 `owners[id]`는 생기지 않는다(9절의 결함 (마)).
8. **`try`의 호출식**과 성공, 실패 양쪽 블록을 훑는다.
9. **`for`의 초기화와 증감**은 보통 문장으로 훑는다.
10. **`require`와 `revert`의 문구는 훑지 않는다.** `require(a > 0, _name(a));`에서 `_name`이 읽는 것은 slot이 되지 않는다. 해석 엔진도 문구를 만드는 함수는 실행하지 않는다(일부러 그렇게 정한 것이다).
11. **`assembly` 블록**에서는 산술과 변수 이름만 보고, `callvalue()`, `timestamp()`, `chainid()` 같은 환경 값만 GlobalVar로 만든다. `assembly { r := add(a, chainid()) }` → `a`, `block.chainid`. 저장소나 메모리를 직접 다루는 assembly(`sload`, `mload`, `.slot`)가 실행되면 해석이 "미지원"으로 멈추므로 slot을 만들지 않는다.
12. **식만 있는 문장**(`paused && _ping(a);`)은 훑지 않는다. 9절의 결함 (다)이다.

### 1.3 본문의 글자로 한 번 더 본다

식을 훑는 것과 별개로, **대상 함수 본문의 글에 상태변수 이름이 나오면** 그 변수의 slot을 만든다. 대입의 왼쪽에만 나오는 변수에도 slot이 생기는 이유 가운데 하나다. 따옴표 안의 글자는 먼저 지운다(`require(total > 1, "cap")`은 `cap`을 만들지 않는다). 이 규칙은 대상 함수에만 있고 불린 함수에는 없다.

---

## 2. 불린 함수 안의 이름을 대상 함수의 이름으로 바꾸기

불린 함수는 같은 저장소를 읽으므로 그 읽기도 slot이 되어야 한다. 그런데 거기서 쓰는 이름(파라미터, 지역변수)은 대상 함수에 없다. 그래서 이름을 바꾼다.

### 2.1 어떤 함수로 들어가는가

1. **이 계약의 함수**는 실제로 실행될 것을 고른다. 부모 계약의 선언이 있어도 상속 순서에서 본문이 있는 첫 함수로 들어간다.
2. **`super.f()`** 는 지금 함수가 든 계약의 **다음** 부모부터 찾는다.
   ```solidity
   function who(address a) internal view override returns (uint256) {
       return balances[a] + super.who(a);      // 부모는 bb[a] 를 읽는다
   }
   ```
   `who(a)`를 부르면 → `balances[a]`, `bb[a]`
3. **`Base.f()`** 는 그 부모에서 시작한다. `Base.who(a)` → `bb[a]`만.
4. **`this.f()`와 `I(address(this)).f()`** 도 들어간다. 같은 계약이기 때문이다. (2.6)
5. **라이브러리 함수**는 `L.f(x)`로 부르든 `x.f()`로 부르든 들어간다. `x.f()`에서는 점 앞의 `x`가 첫 파라미터가 된다. 받는 쪽의 타입을 알면 첫 파라미터의 타입이 같은 함수만 본다.
6. **이름이 같은 함수가 여럿이면** 인자의 타입이 맞는 것만 들어간다. `_over(a)`에서 `a`가 address면 `_over(uint256)`으로는 들어가지 않는다. 인자의 타입을 모르면 그 자리는 아무 타입이나 맞는 것으로 친다. 이름 붙인 인자(`_over({k: a})`)로 부르면 타입을 가리지 않고 모두 들어간다(slot이 남을 수 있다).
7. **modifier**로 들어간다.
8. **들어가지 않는 것**: 다른 계약의 함수(인터페이스, `Other o; o.get()`, `new Other()`), `call`·`delegatecall`·`staticcall`, 함수를 담은 변수. 이때도 인자에 든 식은 훑는다.
9. 같은 함수라도 **넘긴 인자가 다르면 따로** 들어간다. `_deep(a)`와 `_deep(b)`를 부르면 → `balances[a]`, `balances[b]`

### 2.2 파라미터는 넘긴 식으로 바꾼다

가장 기본이 되는 규칙이다. 단계가 깊어도 되풀이해서 바꾼다.

```solidity
function _credit(address user, uint256 amt) internal { balances[user] += amt; }
```

- `_credit(msg.sender, v)` → `balances[msg.sender]`
- `_credit(address(uint160(v + 1)), v * 2)` → `balances[address(uint160(v + 1))]`

불린 함수가 **자기 파라미터에 다시 대입하면** 바꾼 이름이 더는 맞지 않을 수 있다. 그때는 바꾼 이름의 slot을 만들되 mapping 전체 slot도 함께 남긴다. (4.3)

```solidity
function _re(address q) internal returns (uint256) { q = owner; return balances[q]; }
```
`_re(a)` → `balances[a]`, 그리고 전체 `balances`

### 2.3 지역변수는 초기화식으로 바꾼다

지역변수가 **한 번만 정해지고 다시 쓰이지 않으면** 초기화식으로 바꾼다.

```solidity
address k = a;
total = balances[k];
```

- 불린 함수 안이면 → `balances[a]` 하나가 생긴다.
- 대상 함수 안이면 → `balances[k]`가 그대로 생기고, 거기에 "**대신 `balances[a]`로 넣으면 된다**"는 표시가 붙는다. 대상 함수의 코드에 적힌 글자를 그대로 보여 주려는 것이다.

바꾸지 않는 경우는 셋이다.

1. 두 번 이상 정해진다(`k = a;` 뒤에 `if (…) k = b;`).
2. 초기화식이 읽는 상태변수가 그 앞이나 사이에 쓰인다(`owner = a; address k = owner;`).
3. 바꾸는 단계가 너무 길다. (8절)

초기화식이 상태변수를 읽어도 된다. `address k = owner;` → `balances[k]`에 "대신 `balances[owner]`"

### 2.4 함수 호출이 키이면 `return`의 식으로 바꾼다

```solidity
function _msgSender() internal view returns (address) { return msg.sender; }
total = balances[_msgSender()];
```
→ `balances[_msgSender()]`에 "대신 `balances[msg.sender]`"

본문이 `return E;` 하나이거나, 그 앞에 `require`나 `assert`만 있을 때 그렇게 한다. `if`가 있거나 다른 문장이 있거나 modifier가 달린 함수이면 바꾸지 않고 `balances[_pick(a)]`만 남는다. 그러면 개발자가 칸을 직접 골라 넣는다(4.1).

외부 호출(`grants[token.balanceOf(owner)]`), 해시(`grants[uint256(keccak256(…))]`), `x.add(1)`처럼 점으로 부른 라이브러리 함수도 바꾸지 않는다.

### 2.5 struct와 배열을 거친 키

1. **struct 생성식**에서 꺼낸다. `Grant memory m = Grant(1, 2, a); balances[m.to]` → "대신 `balances[a]`". 생성식을 인자로 넘겨도 같다. `_two(Grant(1, a))`에서 `balances[g.to]` → `balances[a]`
2. **배열 리터럴**에서 꺼낸다. `address[2] memory m = [a, owner]; balances[m[0]]` → "대신 `balances[a]`". index가 숫자일 때만 된다.
3. **지역 struct의 멤버**는, 그 멤버에 대입하는 문장이 하나뿐이고 읽기 전에 반드시 지나가면 그 오른쪽 식으로 바꾼다. `v.cur = next[a]; balances[v.cur]` → "대신 `balances[next[a]]`"

### 2.6 `this.f()`로 들어가면 보낸 사람이 바뀐다

```solidity
function pub(address q) external view returns (uint256) { return balances[q] + balances[msg.sender]; }
total = this.pub(a);
```
→ `balances[a]`, `balances[address(this)]`

`this.`로 부르면 안에서 본 `msg.sender`는 이 계약 자신이다. 그래서 `address(this)`로 바꾼다. `msg.value`는 0으로 바꾼다. `I(address(this)).f()`도 같다.

### 2.7 storage 참조

1. **지역 storage 포인터**는 가리키는 곳으로 바꾼다. `Grant storage p = grants[i]; total = p.amount;` → `grants[i].amount`
2. **사슬**도 따라간다. `Deep storage d = deeps[i]; Grant storage g = d.g; g.amount` → `deeps[i].g.amount`
3. **갈래로 갈리면 가리킬 수 있는 곳마다** 만든다. `p = grants[i]`이고 어떤 갈래에서 `p = grants[j]`이면 → `grants[i].amount`, `grants[j].amount`
4. **반복 변수로 묶은 포인터**는 `grants[i].amount`와 반복 정보(2.8)가 된다.
5. **storage 파라미터**는 넘긴 위치로 바꾼다. `_sref(grants[i], 3)`에서 `s.amount += v` → `grants[i].amount`. 넘긴 것 자체는 읽는 것이 아니므로 struct 전체가 slot이 되지 않는다. mapping이나 배열을 통째로 넘겨도 같다. `_mm(balances, a)`에서 `q[a]` → `balances[a]`
6. **storage를 돌려주는 함수**는 돌려주는 위치 전체가 slot이 된다. `_get(i).amount`(본문이 `return grants[i];`) → `grants[i].amount`, `grants[i].expiration`, `grants[i].to`. 읽지 않는 멤버까지 생기지만 빠지는 것은 없다.
7. 서로를 가리키는 포인터(`r = p; p = r;`)는 바꾸지 않는다. **(코드로 읽음)**

### 2.8 반복 변수가 키일 때

```solidity
for (uint256 i = 0; i < n; i++) total += grants[i].amount;
```
→ `grants[i].amount`에 "i는 0부터 n 전까지"라는 정보가 붙는다. 개발자는 `grants[0].amount`, `grants[1].amount`처럼 칸을 골라 넣는다.

1. `for`와 `while`에서, 조건이 `i < 끝`이나 `i <= 끝`(뒤집어 쓴 것도)이고 본문이 `i`를 늘리기만 할 때 이 정보를 붙인다. 시작 값은 숫자여야 한다.
2. `i += 3`이어도 1씩 센 목록을 준다. 실제로 쓰는 값이 그 안에 있기 때문이다.
3. 거꾸로 세는 반복(`i--`)이면 정보 없이 "칸을 직접 고르라"만 남는다.
4. 끝이 `holders.length`여도 된다. `balances[holders[i]]`도 같은 방식이다.
5. 불린 함수의 반복도 같다. 끝 값은 대상 함수의 이름으로 바꾼다.

### 2.9 외부 호출의 반환값(IReturn)은 이름을 바꾸지 않는다

```solidity
function _ext(IToken t, address w) internal view returns (uint256) { return t.balanceOf(w); }
total = _ext(token, a) + _ext(IToken(a), a);
```
→ `t.balanceOf()` 하나

StateVar와 달리 불린 함수에 적힌 글자를 그대로 쓴다. `token.balanceOf()`로는 넣을 수 없다. 서로 다른 함수에 `t.balanceOf()`가 있어도 slot은 하나이고 값 하나가 모두에 쓰인다(몇 곳에 쓰이는지는 화면에 나온다).

---

## 3. 읽기와 쓰기

원칙은 "읽는 값만"이지만, 코드는 **쓰는 자리에도 대개 slot을 만든다.** 남는 slot은 해가 없고, 쓰기인지 읽기인지 가르다가 읽기를 놓치면 넣을 방법이 없어지기 때문이다.

1. **키를 대상 함수의 이름으로 적을 수 있으면**, 쓰기만 해도 slot이 생긴다.
   - `balances[a] = 3;` → `balances[a]`
   - `grants[i].to = a;` → `grants[i].to`
   - `grants[d] = Grant(1, msg.sender);` → `grants[d].amount`, `grants[d].to`
   - 불린 함수 안의 쓰기도 같다.
2. **상태변수 하나에 쓰기만 해도** slot이 생긴다. `cap = a;` → `cap`. 불린 함수 안에서도 같다.
3. **`+=`, `++`, `--`** 는 읽고 쓰는 것이므로 당연히 생긴다.
4. **`delete nums[c]`** 도 생긴다.
5. **`push`와 `pop`** 은 그 배열의 slot을 만든다. `users.push(a)` → `users`. 길이를 알아야 하기 때문이다.
6. **왼쪽의 index 안**은 읽는 것이므로 따로 생긴다. `balances[next[a]] = 1;` → `next[a]`도.
7. **slot이 생기지 않는 유일한 쓰기**: 불린 함수 안에서, `=`로 대입하기만 하고, mapping의 키를 대상 함수의 이름으로 **바꿀 수 없을 때**이다.
   ```solidity
   function _wr(uint256 n) internal {
       uint256 c = n + total;
       c = c + 1;
       nums[c] = 3;                 // slot 없음
   }
   ```
   예전 값을 읽지 않으니 넣을 것도 없다. 같은 자리가 `nums[c] += 3`이면 읽으므로 전체 `nums`가 남는다. 배열이면 `=`만 있어도 배열 slot이 생긴다. 범위를 검사하느라 길이를 읽기 때문이다.

   대상 함수 안이면 바꿀 수 없어도 생긴다. `nums[c] = 3;` → `nums[c]`(칸을 직접 고르는 slot). 본문에 보이는 글자이기 때문이다.

---

## 4. 이름을 바꿀 수 없을 때 어디로 가는가

### 4.1 개발자가 칸을 고르는 slot

**대상 함수에 적힌 키**가 지역변수이거나 함수 호출이면, 적힌 글자대로 slot을 만들고 그 글자로는 값을 받지 않는다.

- `balances[k]`(k가 지역변수) → 그대로 넣으면 "진입 시점 값이 없다"고 거절한다.
- `balances[_pick(a)]` → 그대로 넣으면 "칸을 정할 수 없다"고 거절한다.

대신 `balances[a]`나 `balances[0xB2]`처럼 **대괄호 안을 바꾼 이름**을 받는다. 바꿔 쓸 이름을 코드가 알아낸 경우(2.3–2.5)에는 그것을 함께 알려 준다. 반복 변수면 반복 범위를 알려 준다(2.8).

### 4.2 배열 하나

**동적 배열**은 index가 무엇이든 배열 하나가 slot이다. 원소는 개발자가 0번부터 넣고, 넣은 개수가 길이가 된다.

- `users[i]`, `users[3]`, `users.length` → `users` 하나
- `lists[a][i]` → `lists[a]`
- `nested[i][j]` → `nested`(원소마다 다시 원소를 넣는다)
- `ds[i].g.amount` → `ds`(원소마다 멤버를 넣는다)
- `users[5]`처럼 숫자로 읽으면 "원소가 6개는 있어야 한다"가 붙는다.
- 불린 함수의 지역변수가 index여도 배열까지는 이름을 적을 수 있으므로 `users`가 된다.

예외로, **배열의 원소 안에 mapping이 있으면**(`ds[i].m[j]`) 원소를 넣는 형식이 없어서 `ds[i].m[j]`가 따로 남고, `ds[0].m[1]`처럼 숫자로 바꾼 이름으로 넣는다.

### 4.3 mapping 전체

**불린 함수에서** 키를 대상 함수의 이름으로 바꿀 수 없으면 `grants`처럼 mapping 전체가 slot으로 남는다. 이것은 "여기에 넣을 수 없는 읽기가 있다"는 표시이고, 그 자체에는 값을 넣지 못한다. 다만 개발자가 실제 키를 안다면 `grants[7].amount`처럼 칸을 적어 넣을 수 있다.

전체 slot이 남는 경우는 다음과 같다.

1. 키가 불린 함수의 지역변수이고 2.3–2.5로 바꿀 수 없다.
2. 키가 외부 호출의 결과를 담은 지역변수이다. `uint256 b = token.balanceOf(a); return nums[b];` → 전체 `nums`
3. **키가 읽는 값이 그 접근보다 먼저 쓰였을 수 있다.** 이때는 이름을 적을 수 있어도 전체를 함께 남긴다. `balances[owner]`가 뜻하는 것은 "함수가 시작할 때의 `owner`가 가리키는 칸"인데 프로그램이 읽는 것은 다른 칸일 수 있어서다.
   ```solidity
   owner = a;
   total = balances[owner];
   ```
   → `balances[owner]`, 그리고 전체 `balances`
   - 파라미터에 다시 대입한 경우도 같다(`a = b; balances[a]`).
   - 같은 mapping의 **다른 칸**을 먼저 썼을 수도 있는 때는 조건을 붙인다. `nums[a] = 1; total = grants[nums[b]].amount;` → `grants[nums[b]].amount`에 "`nums[b]`와 `nums[a]`가 다른 칸일 때만 맞다"
   - 불린 함수와 modifier가 먼저 쓴 것까지 센다. 실제로 그 길을 지나는지는 따지지 않으므로, 먼저 쓰이지 않는데도 전체가 남는 일이 있다.
   - 쓰기만 하는 자리(`=`의 왼쪽)에는 이 검사를 하지 않는다.
4. 바꿀 수 없는 곳을 가리키는 storage 포인터나 storage 파라미터를 거쳐 읽는다.

정적 배열도 같은 규칙으로 전체 `fixedArr`가 남는데, 길이를 알기 때문에 원소를 넣을 수 있다.

### 4.4 slot이 없음

1. 3절 7번의 쓰기.
2. 지역변수, memory에 새로 만든 값. 함수가 시작할 때는 없는 것들이다.
3. `msg.data`의 일부를 assembly로 읽는 것처럼 값을 추적하지 않는 것.

---

## 5. 거르고 합치는 규칙

1. **`constant`는 만들지 않는다.** 값이 코드에 있다.
2. **`immutable`은 만든다.** 값이 배포할 때 정해져 코드에 없다. 다만 선언에서 값을 적은 것(`uint256 immutable cap = 5;`)은 `constant`처럼 만들지 않는다.
3. **배열의 길이는 따로 만들지 않는다.** 길이만 읽어도 배열 slot이 생기고, 넣은 원소의 수가 길이다. 빈 배열은 `users.length = 0`으로 넣는다.
4. **struct는 멤버로 편다.** struct 변수나 파라미터를 하나라도 읽으면 **모든 멤버**가 slot이 된다. `g0.amount`만 읽어도 `g0.amount`, `g0.expiration`, `g0.to`. mapping 원소의 struct는 **읽은 멤버만** 생긴다. `grants[i].amount` → 하나. 단, 통째로 읽으면(`Grant memory g = grants[i];`) 모든 멤버가 생긴다.
5. **struct 안의 배열과 mapping**은 편 자리에 하나의 slot으로 남는다(`deep.arr`, `deep.m`). 배열에는 원소를 넣을 수 있고 mapping은 전체 slot이다.
6. **지역변수는 만들지 않는다.** 이름이 있는 반환 변수도 지역변수다.
7. **이름이 같은 것**: 불린 함수의 지역변수나 파라미터가 상태변수와 이름이 같으면 상태변수로 보지 않는다. 대상 함수의 **파라미터**가 상태변수와 이름이 같은 함수는 분석 자체를 "미지원"으로 멈춘다. 대상 함수의 **지역변수**가 그런 경우에는 남는 slot이 하나 생긴다(1.3의 글자 규칙 때문).
8. **이름 없는 파라미터**는 만들지 않는다. 읽을 수가 없다.
9. **같은 이름은 하나로 합친다.** 여러 곳에서 `balances[a]`를 읽어도 하나다. `balances[a]`와 `balances[msg.sender]`는 값이 같을 수 있어도 이름이 다르므로 둘이다. 두 값이 어긋나면 넣을 때 "같은 칸인데 값이 겹치지 않는다"고 알려 준다.
10. **정적 배열**은 적힌 index마다 따로 생긴다. `fixedArr[i] + fixedArr[1]` → `fixedArr[i]`, `fixedArr[1]`. `fixedArr[i]` 그대로는 받지 않고 `fixedArr[0]`처럼 숫자로 바꾼 것을 받는다. mapping 안의 정적 배열(`pairs[a][i]`)은 그대로 받는다.
11. **동적 `bytes`와 `string`**은 slot은 생기지만 넣는 형식이 없다. mapping의 키로 쓴 것(`sm[s]`)도 slot은 생긴다.
12. **다른 주소의 잔고**(`owner.balance`)와 `gasleft()`는 만들지 않는다. `address(this).balance`는 만든다.
13. **의도(intent)에만 나오는 상태변수와 전역 값**도 slot이 된다. `@Post weiRaised(Entry) > weiRaised(Exit)`라고 적으면 함수가 `weiRaised`를 읽지 않아도 만든다. 시작할 때의 값이 있어야 견줄 수 있기 때문이다. **(코드로 읽음)**

---

## 6. slot의 종류와 모양

### 6.1 GlobalVar

`msg.sender`, `msg.value`, `msg.sig`, `msg.data`, `block.…`(`timestamp`, `number`, `chainid`, `coinbase` …), `tx.origin`, `tx.gasprice`, `address(this).balance`. 대상 함수나 불린 함수가 쓰는 것만 생긴다.

### 6.2 Param

| 파라미터의 타입 | 생기는 이름 |
|---|---|
| 정수, bool, address, enum, `bytesN`, 계약·인터페이스 | `a` |
| struct | 멤버마다 `s.amount`, `s.to` |
| 동적 배열 | `xs` 하나(원소를 넣는다) |
| 정적 배열 | `ys` 하나, 그리고 숫자나 식으로 읽은 자리마다 `ys[1]` |
| `bytes`, `string` | `d`(넣는 형식 없음) |
| storage 참조(internal 함수를 대상으로 골랐을 때) | 가리킬 곳 `s`, 그리고 멤버마다 `s.amount` |

파라미터는 **본문이 읽지 않아도** 모두 생긴다.

### 6.3 StateVar

| 꼴 | 예 |
|---|---|
| 값 하나 | `total` |
| struct의 멤버 | `g0.amount`, `deep.g.to` |
| mapping의 원소 | `balances[a]`, `allowed[a][b]`, `grants[i].amount`, `balances[next[a]]` |
| 동적 배열 | `users`, `lists[a]`, `gs` |
| 정적 배열의 원소 | `fixedArr[i]`, `fixedArr[1]`, `pairs[a][1]` |
| 전체 | `grants`(4.3) |

부모 계약의 상태변수도 같다. 계약이나 인터페이스를 담은 변수(`token`)는 주소 하나로 생긴다.

mapping의 대괄호 안에 남을 수 있는 것은 파라미터, 상태변수, `msg.…` 같은 전역 값, 숫자, 이것들의 산술·비교·삼항, 형변환, 그리고 다시 mapping의 원소이다.

### 6.4 IReturn

**다른 계약을 인터페이스로 부르고, 그 함수가 `view`나 `pure`일 때** 생긴다. 이름은 `받는 쪽.함수()`이고 **인자는 적지 않는다.** `token.balanceOf(a)`와 `token.balanceOf(owner)`는 `token.balanceOf()` 하나이고 값도 하나다.

| 받는 쪽 | 이름 |
|---|---|
| 변수, 지역변수, 파라미터 | `token.balanceOf()`, `t.balanceOf()` |
| struct의 멤버, 원소 | `tg.tok.balanceOf()`, `tokens[i].balanceOf()` |
| 형변환 | `IToken(a).balanceOf()` |
| 호출의 결과 | `IToken().balanceOf()` — 받는 쪽을 이름으로 적을 수 없으므로 인터페이스 이름만 쓴다. 이름을 적을 수 없는 같은 종류의 호출 모두에 쓰인다 |

| 돌려주는 값 | 이름 |
|---|---|
| 값 하나 | `token.balanceOf()` |
| 값 여럿 | `token.getReserves()[0]`, `token.getReserves()[1]` |
| struct | `token.quote().p`, `token.quote().t` |
| 배열 | `token.list()`와 읽은 자리 `token.list()[0]`(둘 다 넣을 형식이 없음) |

만들지 않는 것: 상태를 바꾸는 외부 호출(`token.transfer(…)`), 인터페이스가 아니라 본문이 있는 계약 타입으로 부른 것(`other.get(1)`), 만든 계약(`new Other()`), `call`로 부른 것, `this.f()`, `I.f.selector`처럼 부르지 않고 이름만 쓴 것.

### 6.5 storage 파라미터가 가리킬 곳

대상 함수의 파라미터가 `Grant storage s`이면 부르는 쪽이 없어 어디를 가리키는지 모른다. 그래서 `s`에 **위치를 고르는 slot**을 만든다.

- 후보는 같은 타입의 저장 위치다. 그 타입의 상태변수(`g0`), mapping이나 배열의 원소(`grants[]`, `gs[]`, 두 겹이면 `m[][]`), struct 변수의 멤버.
- 빈 대괄호에는 개발자가 시작할 때 정해지는 식을 적는다. 타입이 맞는 파라미터, 상태변수, 전역 값을 보기로 보여 준다.
- 고르지 않으면 **어느 상태변수와도 겹치지 않는 새 자리**로 본다. 그때는 `s.amount` 같은 멤버 slot에 값을 넣는다.

---

## 7. 넣을 수 있는 값

**값의 타입이 정한다.** 같은 `uint256`이면 파라미터든 상태변수든 외부 호출의 반환값이든 넣는 방법이 같다.

1. **정수**: 범위 `[아래, 위]`. 한쪽을 비우면 그쪽은 타입의 끝까지다. 둘 다 비우면 넣지 않은 것이다.
2. **bool**: `true`, `false`, `any`.
3. **address**(계약·인터페이스 변수 포함): 주소 하나(`0xA1`, 십진수, `this`). 범위는 없다.
4. **enum**: 멤버 하나.
5. **`bytes1`–`bytes32`**: 16진수 하나.
6. **동적 배열**: 원소마다 그 타입의 값. 빈 배열은 길이 0.
7. **storage 파라미터**: 가리킬 곳.
8. **`bytes`와 `string`, mapping 전체, 돌려받은 배열**: 넣을 수 없다.

넣지 않은 slot은 "모름"이다. 0이 아니다.

타입 말고 하나가 더 있다. **mapping의 키를 정하는 데 쓰이는 정수는 범위로 넣을 수 없고 값 하나만** 받는다. `vals[i + 1]`을 읽는 함수에서 `i`를 `[1, 2]`로 넣으면 거절한다. 키가 어느 칸인지 정해지지 않기 때문이다. 같은 이유로 `balances[a]`를 넣으려면 `a`도 넣어야 한다. 숫자로 적은 칸(`balances[0xB2]`)은 다른 것 없이 넣을 수 있다.

---

## 8. 지금 코드의 한도

코드 안에 숫자로 박힌 한도를 모두 적는다. 넘으면 어떻게 되는지가 중요하므로 실제로 넘겨 보았다.

1. **불린 함수로 여섯 단계까지만 들어간다.** 일곱째 단계가 읽는 것은 **아무 표시 없이 사라진다.** 9절의 결함 (가)이다.
2. **struct는 세 겹까지 편다.** 네 겹째는 `a.s.s.s`처럼 값을 넣을 수 없는 slot으로 남는다(표시가 남는다).
3. **배열의 원소 안 struct는 두 겹까지 편다.** 세 겹째는 "넣는 형식 없음"으로 남는다.
4. **배열 안의 배열은 네 겹까지** 원소를 넣을 수 있다. 다섯 겹이면 `xs[i][i][i][i][i]`가 따로 남고 숫자로 바꿔 넣는다.
5. **외부 호출이 돌려준 struct는 네 겹까지 편다.** 그 뒤는 넣을 수 없는 slot으로 남는다.
6. **지역변수의 초기화식은 지역변수 다섯 개를 이은 것까지** 따라간다. 더 길면 불린 함수에서는 mapping 전체가, 대상 함수에서는 칸을 직접 고르는 slot이 남는다.
7. **`return E;`로 이어진 함수는 다섯 개까지** 따라간다. 더 길면 칸을 직접 고르는 slot이 남는다.
8. **struct 생성식을 인자로 넘긴 것은 여섯 단계까지** 따라간다. 1번이 먼저 걸리므로 따로 드러나지 않는다.
9. **storage 파라미터의 후보는 상태변수에서 세 단계 안쪽까지** 찾는다. `m[][][]`까지이고, 그보다 깊은 위치는 후보에 나오지 않는다. **(코드로 읽음)**
10. 식 자체의 깊이에도 안전장치가 있다(40, 60, 80). 사람이 쓰는 식은 닿지 않는다. **(코드로 읽음)**

정리하면 1번만 말없이 사라지고, 나머지는 넘었다는 흔적이 slot으로 남는다.

---

## 9. 지금 코드가 잘못하는 것

규칙이 아니라 결함이다. 아직 고치지 않았다. 원인과 고칠 방법은 `reviews/runlogs/I-2026-12-19-195/DESIGN_SLOTS.md`에 있다.

1. **(가) 일곱째 단계부터 사라진다.** 선정한 2,653개 함수 전체에서 이 때문에 달라진 slot은 없다.
2. **(나) 호출 옵션 `{value: …}`과, 옵션이 붙은 호출을 훑지 않는다.** `a.call{value: balances[a]}("")`에서 `balances[a]`가 생기지 않는다. 대상 함수에서는 글자 규칙(1.3) 때문에 전체 `balances`라도 남지만, 불린 함수에서는 아무것도 남지 않는다. `this.pay{value: 1}(a)`는 불린 함수로 들어가지 않고, 옵션이 붙은 view 호출은 `token.balanceOf()(a)`라는 넣을 수 없는 이름이 된다.
3. **(다) 식만 있는 문장을 훑지 않는다.** `paused && _ping(a);`에서 `_ping`이 읽는 것이 생기지 않는다.
4. **(라) 키를 글자로 옮길 때 괄호를 잃는다.** `nums[(a + b) * c]` → `nums[a + b * c]`. 이것은 다른 칸이다. 넣은 값이 프로그램이 읽는 칸에 닿지 않는다.
5. **(마) modifier의 인자에 든 식을 훑지 않는다.** `only(ownerOf(id))`의 `owners[id]`, `over(cap)`의 `cap`이 생기지 않는다. 첫 실험에서는 이 때문에 틀린 판정은 없었다(검증 세션 확인). `onlyRole(getRoleAdmin(role))`을 쓰는 18 함수는 이미 일부만 채운 것으로 적혀 있다.
6. **(바) 사소한 것.** 함수를 담은 상태변수가 정수 slot으로 나온다. `msg.data`를 쓰면 이름이 `data`인 상태변수의 slot이 생긴다. 타입이 다른 값을 넣으면 알리지 않고 버린다. 이름 붙인 인자로 부르면 맞지 않는 함수까지 들어간다. `this.f()` 안의 `msg.sender`는 `address(this)`로 바뀌어 쓰이지 않는데도 `msg.sender` slot이 남는다. `nums[b++]`처럼 값을 바꾸는 키에 "그대로 넣을 수 있다"는 표시가 붙는다.

---

## 10. 정리할 때 고를 수 있는 세 가지 틀 (제안)

1. **문법으로 정리.** 1.1의 표가 뼈대가 된다. 빠진 것이 없다는 것을 보이기 쉽고 실제로 이번에 (나)와 (다)를 이 표가 찾아냈다. 이 표로 만든 시험이 (마)도 찾아냈다. 그러나 갈래의 대부분이 "안쪽을 훑는다"라서 표는 길고 내용은 적다. 2절의 이름 바꾸기가 표에 들어가지 않는 것도 약점이다.
2. **이름 바꾸기로 정리.** 대상 함수의 이름으로 적는 함수 하나를 정의하고, 파라미터, 지역변수, `return E`, 포인터마다 한 줄씩 규칙을 준다. 이 도구에 특유한 내용이 여기에 있다.
3. **둘을 합침.** 접근 경로의 문법(이름, 멤버, 원소, 외부 호출) 네 줄과 이름 바꾸기 규칙 몇 줄만 적고, 나머지 문법은 "안쪽을 훑는다" 한 문장으로 묶는다.

저는 3번을 권한다. 1번의 표는 빠짐없음을 보이는 부록이나 시험으로 쓰고, 본문에는 네 줄짜리 문법과 바꾸기 규칙을 두는 것이다.

---

## 근거

코드 위치는 따로 적지 않으면 `engine_api.py`이다(v19, 지문 3cf85d32072e).

| 절 | 위치 |
|---|---|
| 1.1 식 훑기 | `scan` 3027, `_ap_children` 1443, `_ap_side_exprs` 1426, 문법 `Parser/Solidity.g4` 617–648 |
| 1.2 문장에서 식 꺼내기 | `_ap_node_exprs` 1453, `scan_node` 3378, assembly `_yul_footprint_items` 1847 |
| 1.3 글자 규칙 | `_referenced` 1343, 상태변수 slot 만들기 4573 |
| 2.1 들어갈 함수 | `candidates` 3412, `type_fit` 4061, `is_base_name` 3472, `follow_call` 4109, `modifiers_of` 4127, `Analyzer/IndexDeps.dispatch_overloads` |
| 2.2 파라미터 | `bind` 3500, `bind_eq` 4035, `lab` 1940 |
| 2.3–2.5 바꿔 쓰기 | `eq_local` 2251, `local_value_def` 2073, `eq_call` 2036, `Analyzer/EntryEquiv.py`, `construction_of` 2326, `member_def` 2222 |
| 2.7 포인터 | `pointer_bindings` 3268, `pointer_variants` 4091, `scan_location` 3215, `uroot_of` 2934 |
| 2.8 반복 | `loop_var_info` 2154 |
| 2.9, 6.4 외부 반환 | `Interpreter/Semantics/IReturnKey.py`, `ireturn_sites` 2999, `add_ireturn` 4694 |
| 3 쓰기 | `scan`의 `pure_write`, `pure_lhs` |
| 4.2 배열 | `dyn_trunc` 2819, `dyn_prefix` 2878, `_array_schema` 1668 |
| 4.3 먼저 쓰임 | `eq_stale` 2497, `finalize_entry_eq` 2526 |
| 5, 6 만들기 | `emit_path` 4465, `add` 4502, `_valuekind_of` 1304 |
| 6.5 가리킬 곳 | `_location_candidates` 1575 |
| 7 값 | `_debug_value_text` 1063, `_queue_debug_values` 5031, `match_slot` 5436, `_element_slot` 5461, 키를 정하는 정수 `Analyzer/IndexDeps.py` |
| 8 한도 | 3566, 2330, 4468, 1673, 1662, 4699, `eqd > 4`(1966, 2055, 2256), 1581 |

실행 기록은 `evaluation/reviews/runlogs/V-2026-12-19-2/`(`slot_forms.out`, `slot_forms2.out`, `slot_vals.out`, 검증 세션의 63꼴)와 `evaluation/reviews/runlogs/I-2026-12-19-195/`(`forms3.out`, `forms4.out`, `limits.out`, `paren.out`, `interp.out`, `doc_check.out`)에 있다. 결정의 이유는 `DECISIONS.md`의 A절과 27번대, 예전 정리는 `DEBUG_SLOTS.md`(2026-11-27, 달라진 줄에 표시)에 있다.
