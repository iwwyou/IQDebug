# 디버깅 슬롯 도출 — 규칙·알고리즘 정리 (구현 기준, 2026-11-27)

> ⚠ 2026-12-19 — **지금 코드의 규칙은 `SLOT_RULES.md` 에 있다.** 이 문서는 2026-11-27 의 정리이고, 그 뒤 달라진 곳에 아래처럼 표시를 붙였다. 결정의 배경과 이유(§2, §11)는 그대로 쓸 수 있다.

논문 원고의 **소스 자료**다. 논문 문체가 아니라 "무엇을 왜 그렇게 하는가" 를 빠짐없이 적는다. 구현 위치는 마지막 절.
관련 문서: `SEMANTICS_LOCATIONS.md`(데이터 위치·문장 의미론), `ROADMAP.md` 결정 2~12, `KNOWN_ISSUES.md` I22.

---

## 0. 한 문단 요약

IQDebug 는 함수 하나(**타깃**)를 추상 해석한다. 사용자는 실행 전에 "이 함수가 시작할 때 세상이 어떤 상태인가" 를 값의 **범위**로
준다 — 이것이 **디버깅 입력**이고, 입력을 받을 수 있는 자리 하나하나가 **디버깅 슬롯**이다. 슬롯은 사용자가 고르지 않는다.
분석기가 코드에서 **"이 함수가 실행 중에 읽을 수 있는, 함수 시작 시점에 이미 정해져 있는 값"** 을 전부 찾아 만든다.
사용자는 값만 채운다. 채우지 않은 슬롯은 "모름(⊤)" 이다. 따라서 슬롯 도출의 목표는 두 가지다:
**(완전성)** 진입 상태 중 실행에 영향을 주는 부분은 빠짐없이 슬롯이 있어야 하고, **(정당성)** 슬롯 하나는 진입 상태의
**한 위치**를 가리켜야 한다(실행 중 계산되는 값, 존재하지 않는 경로가 슬롯이 되면 안 된다).

---

## 1. 용어

| 용어 | 뜻 |
|---|---|
| 타깃 함수 | 디버깅할 함수 하나. 해석은 이 함수에서 시작한다 |
| 진입 상태 | 타깃이 호출되는 순간의 값 전부 — 파라미터, 컨트랙트 storage(상태변수), 전역(`msg.*`, `block.*`, `tx.*`), 외부 호출이 돌려줄 값 |
| 진입 이름 | 진입 시점에 값이 정해져 있는 이름: 타깃 파라미터·상태변수·전역. **지역변수는 아니다**(진입 시점에 없다) |
| footprint | 타깃이 실행 중 들어갈 수 있는 함수 전체: 타깃 본문 + 내부 호출·modifier·라이브러리·`super`/`this` 호출로 이어지는 함수들 |
| 슬롯 | 진입 상태의 한 위치(또는 위치들의 틀) + 값 종류. 키 문자열로 식별한다(`balance`, `userInfo[pid][msg.sender].amount`) |
| 입력 키 | 사용자가 값을 주는 키. 슬롯 키 그대로이거나, 슬롯 키의 index 자리를 구체값으로 바꾼 키(§6) |
| 칸(cell) | 실제 저장 위치 하나(`userInfo[0][address 1].amount`) |

---

## 2. 디버깅 입력의 의미 (슬롯이 무엇을 위한 것인가)

1. **입력 = 진입 제약.** "타깃 진입 시점에 이 위치의 값은 이 범위 안에 있다" 는 가정이다. 대입(쓰기)이 아니다.
   여러 입력은 **동시에 성립**해야 한다 — 같은 칸을 두 입력이 가리키고 범위가 겹치지 않으면 "디버그 입력 모순" 오류.
2. **입력하지 않은 슬롯 = ⊤(모름).** 타입의 전체 범위(정수), `any`(bool), 모든 주소, enum 의 모든 멤버. 그래서 입력을 하나도
   안 줘도 해석은 **건전(sound)** 하다 — 가능한 모든 진입 상태를 포함한다. 입력은 그 집합을 좁혀 정밀도를 얻는 수단이다.
   - 상태변수의 진입 값도 ⊤ 다(배포 직후 0 이 아니라 "알 수 없는 이전 상태"). 2026-10-20 결정.
   - 입력 0 개로 적용하면 모든 진입 값 ⊤ 로 해석한다. "적용 전"(해석 없음)과는 구분한다(`appliedInputs = 0`). 넣은 값이 **전부**
     입력 오류면 ⊤ 로 조용히 대신하지 않고 오류만 돌려준다.
3. **동적 배열도 입력하지 않으면 모름(길이 ⊤)이다**(2026-12-01 개정, §6.2 — 예전엔 빈 배열). 원소를 넣으면 진입 배열 =
   **사용자가 넣은 원소 목록**이다(길이 = 넣은 가장 큰 index + 1). 범위 밖 접근은 revert(그 경로 ⊥). 빈 배열은 `.length = 0` 으로 적는다.
4. **입력은 놓는 순서와 무관.** 경로가 얕은 것부터 놓는다(`[` 개수 순) — `m[i]` 가 칸을 고를 때 `i` 의 입력값이 이미 있어야 하므로.

---

## 3. 슬롯의 범위: 왜 footprint 전체인가

진입 상태는 타깃 본문이 직접 읽는 것보다 크다. 타깃이 내부 함수를 부르면 그 함수는 **같은 storage** 를 읽는다.
```solidity
function getRewardsLeft() public view returns (uint) {      // 타깃
    for (uint i = 0; i < holders.length(); i++)
        total += getPendingRewards(holders.at(i));            // callee 가 depositedTokens[_holder] 를 읽는다
}
```
`depositedTokens` 는 타깃 본문에 한 번도 나오지 않지만 타깃 실행 결과를 바꾼다 → 진입 상태의 일부 → 슬롯이 있어야 한다.
그래서 슬롯 도출은 **footprint 를 따라간다**: 내부 호출, modifier, 라이브러리 함수(using-for 포함), `super.f()`, `this.f()`.
외부 컨트랙트의 본문은 따라가지 않는다(그 반환값은 IReturn 슬롯, §8).

**오버로드 처리.** 이름이 가리킬 수 있는 callee 가 여럿이면 **인자 정적 타입과 맞는 것만** 따라간다(타입을 모르는 인자는 아무 타입이나
받는다; 다 걸러지면 원래 후보를 모두 둔다).(⚠ 2026-12-19 달라짐: 다 걸러지면 따라가지 않는다, 2026-12-03) 원칙은 "과대 근사 쪽" — 남는 슬롯은 비워 두면 그만이지만(⊤), 빠진 슬롯은 입력할 방법이
없다. 다만 맞지 않는 오버로드까지 따라가면 **존재하지 않는 경로**가 슬롯이 된다(실측: Compound `div_(uint, Exp)` 호출에
`div_(Exp a, ..)` 까지 따라가 `compAccrued[x].mantissa` — `uint` 에 멤버가 생김). 그래서 타입이 맞는 것만 따라간다.

---

## 4. 슬롯의 네 종류

| 종류 | 무엇 | 예 |
|---|---|---|
| **Param** | 타깃 파라미터. 복합 타입이면 멤버 leaf 까지 펼친 경로 | `amount`, `order.price`, `self.balances[account]` |
| **StateVar** | footprint 가 읽는 상태변수(상속 조상 포함). 스칼라면 이름, mapping·배열·struct 면 **접근 경로** | `totalSupply`, `balances[to]`, `poolInfo[pid].acc` |
| **GlobalVar** | footprint 가 쓰는 `msg.*`·`block.*`·`tx.*`·`address(this).balance` | `msg.sender`, `block.timestamp` |
| **IReturn** | 외부 인터페이스의 view/pure 호출이 돌려줄 값(본문이 없으므로 입력으로 받는다) | `token.balanceOf()`, `oracle.quote().p`, `pair.getReserves()[0]` |

추가로 **storage 파라미터 위치 슬롯**(§7)과 **intent 가 참조하는 진입 값**이 있다: `@Post weiRaised(Entry) > weiRaised(Exit)` 처럼
함수가 읽지 않고 intent 만 참조하는 상태변수·전역도 진입 값이 있어야 Entry 와 Exit 의 관계를 표현할 수 있으므로 슬롯을 만든다.

**제외하는 것.**
- 지역변수 — 진입 시점에 없다. 디버깅 입력이 아니다.
- constant 상태변수 — 값이 코드에 정해져 있다.
  (⚠ 2026-12-19 더함: 선언에서 값을 적은 immutable 도 뺀다. SLOT_RULES §5)
- 동적 배열의 `.length` — 길이 = 넣은 원소 수(§2-3). (mapping 을 지나는 경로도 **타입**으로 판정해 거른다.)
  (⚠ 2026-12-19 더함: 길이만 읽어도 배열 슬롯이 생긴다, 빈 배열은 `.length = 0`)
- 본문이 있는 컨트랙트 타입의 외부 호출 — 그 본문을 실행해야 하는 대상이지 입력이 아니다(다른 인스턴스 storage 모델은 future work).
- `keccak256` 등 계산값 — 계산하지 않고 ⊤.

---

## 5. 경로 슬롯과 이름 옮기기 (callee 안의 접근을 타깃 이름으로)

### 5.1 왜 옮기는가
callee 안의 접근식은 callee 의 이름으로 적혀 있다. 사용자는 타깃만 보고 입력하므로, 슬롯 키는 **타깃 진입 이름**이어야 한다.
```solidity
function deposit(uint256 pid) { ... _update(pid); }          // 타깃
function _update(uint256 id) internal { poolInfo[id].acc += 1; }
```
callee 의 `poolInfo[id]` → 호출 지점 인자 `pid` 로 옮겨 슬롯 `poolInfo[pid].acc`. 엔진도 실행 중 같은 대응을 쓴다(호출자의
선택자 ↔ callee 파라미터 alias) — 그래서 이 슬롯에 준 값이 callee 의 접근에 실제로 쓰인다.

### 5.2 프레임과 치환
footprint 의 각 함수는 **프레임** `F = (sub, locs, …)` 로 방문한다.
- `sub : callee 파라미터 → (타깃 라벨, 분류)` — 호출 지점 인자를 라벨로 옮긴 것.
  (⚠ 2026-12-19 더함: `this.f()` 로 들어간 프레임에서는 `msg.sender` → `address(this)`, `msg.value` → 0, I67)
- `locs` — 그 함수의 지역변수(값을 옮길 수 없는 이름).

라벨 함수 `lab(e, F)` (구조적 재귀):

| 식 | 라벨 |
|---|---|
| 식별자 `x`, `x ∈ sub` | `sub[x].label` (없으면 **옮길 수 없음**) |
| 식별자 `x`, callee 지역(`x ∈ locs`, 깊이 > 0) | **옮길 수 없음** |
| 식별자 `x`, 그 밖 | `x` (상태변수·타깃 파라미터·전역·타깃 지역) |
| `b[i]` | `lab(b)[lab(i)]` |
| `b.m` | `lab(b).m` |
| 호출 `f(a₁..aₙ)` | `lab(f)(lab(a₁),..,lab(aₙ))` — **인자도 옮긴다** |
| 캐스트 `T(e)` | `T(lab(e))` |
| 이항식 `a op b` | `lab(a) op lab(b)` |

**규칙 A (옮길 수 없으면 슬롯이 아니다).** 라벨에 callee 지역변수가 필요하면 그 경로는 진입 상태의 한 위치가 아니다 → 슬롯 없음.
(⚠ 2026-12-19 달라짐: callee 지역변수도 초기화식·`return E;`·struct 생성식으로 옮겨 본다(SLOT_RULES §2.3–2.5). 그래도 옮길 수 없으면 슬롯 없음이 아니라 **컨테이너 전체 슬롯**이 남는다(§4.3). 슬롯이 없는 것은 mapping 에 `=` 로 쓰기만 할 때뿐이다.)
**규칙 B (타깃 지역변수가 index 에 남으면 "원소 지정 필요").** 타깃 루프의 `i` 처럼 타깃 지역변수가 index 에 남는 경로는 진입 시점에
`i` 의 값이 없어 그대로는 칸을 정할 수 없다 → 슬롯은 남기되 `requiresIndex`: 사용자가 index 를 구체값으로 바꾼 키로만 입력.
(⚠ 2026-12-19 더함: 바꿔 쓸 키를 알면 `entryKey`, 반복 변수면 `loopIndex` 를 함께 준다. storage 포인터는 가리키는 위치로 옮긴다. SLOT_RULES §2.7, §2.8)

(2026-11-27 고친 결함) 예전엔 메서드 호출의 인자를 라벨에서 버려(`holders.at(i)` → `holders.at()`) 규칙 B 의 `i` 가 사라졌고,
`depositedTokens[holders.at()]` 라는 **존재하지 않는 키**가 슬롯이 됐다.

### 5.3 struct 는 leaf 까지
struct 값 경로는 멤버 leaf 까지 펼친다(`order` → `order.price`, `order.amount`; 깊이 3). 값을 넣는 단위는 leaf 다.

---

## 6. 컨테이너(mapping·배열) 칸을 고르는 법

경로의 **첫 index 가 고르는 컨테이너**(`userInfo`, `s[x].list`)마다 입력 방식이 정해진다. 화면은 컨테이너별로 묶어 보여 준다.

> **2026-12-01 개정 — `INPUT_KEY_MODEL_DESIGN.md` v0.5 P0 구현.** 변수 방식·값 방식 구분과 "섞기 금지" 는 폐지됐다. 아래 6.1·6.2 가 현재 규칙이다.

### 6.1 mapping: 키 = 진입 시점의 구체 칸 하나
- 키는 변수 형태(`userInfo[pid][msg.sender].amount`)든 구체 형태(`userInfo[0][address(1001)].amount`)든 **진입 시점에 그 식이 가리키는 칸**이다.
  엔진은 입력을 놓을 때 index 식을 진입 값으로 평가해 칸을 정한다. 프로그램이 뒤에 index 를 바꿔도 제약은 진입 칸에 남는다
  (예전의 "index 가 함수 안에서 바뀌면 변수 방식 불가" 는 없앴다).
- **규칙 B — 최종 위치가 칸 하나여야 받아들인다**(`Storage.assume_select`). 아니면 그 키만 거부한다:
  index 값이 ⊤(위치를 정할 입력이 아직 없다 — `bal[to]` 에서 `to` 미입력, `m[n[x]]` 에서 `n[x]` 미입력) → `missing_dependency`,
  ⊤ 는 아닌데 값이 여럿(`x = [3,4]` 인 `m[x]`) → `index_var_range`.
- **섞어도 된다.** 모든 키가 구체 칸이라 두 키는 반드시 같은 칸이거나 반드시 다른 칸이다. 같은 칸에 겹치지 않는 값이면 **두 키 모두** Contradictory 로 거부.
- 여전히 불가(슬롯 키 그대로 입력할 때): index 에 타깃 지역변수 — "진입 시점 값이 없다"(구체 키로 지정), index 에 형변환이 아닌 함수 호출.
  (⚠ 2026-12-19 더함: index 가 읽는 값이 접근 전에 쓰였을 수 있으면 키 슬롯과 함께 컨테이너 전체 슬롯을 남긴다, DECISIONS 27-22)
- **키 단위·트랜잭션식** — 거부된 키만 빠지고 나머지 입력으로 다시 적용한다(`DebugBatchManager.flush`). 진단에 `inputVerdict`·`inputReason`.

### 6.2 동적 배열: 원소 목록 · 미설정 / 빈 배열
변수 index 슬롯(`poolInfo[pid].acc`)으로는 입력하지 않는다. 사용자가 원소를 0 번부터 추가한다(`poolInfo[0].acc`, `poolInfo[1].acc`).
길이 = 넣은 가장 큰 index + 1. 비운 중간 원소는 ⊤. 컨테이너 안 배열(`h[3][0]`)도 같다.
(⚠ 2026-12-19 달라짐: 동적 배열은 index 식마다 슬롯을 내지 않고 배열 하나가 슬롯이다. `poolInfo[pid].acc` 라는 키는 이제 없다, DECISIONS 27-23)
**원소를 하나도 넣지 않은 배열 = 미설정(길이 ⊤)**, "빈 배열" 은 `<배열>.length = 0` 으로 명시한다(2026-12-01 — 예전엔 그 함수에 입력이
하나라도 있으면 0, 없으면 ⊤ 로 갈렸다). 길이만 읽는 배열(`arr.length`)도 배열 슬롯이 생긴다.

### 6.3 정적 배열·리터럴 index
- 정적 배열의 변수 index 슬롯은 입력하지 않는다(입력 안 한 원소 = ⊤). 길이는 선언대로.
- index 가 전부 **상수**인 슬롯(`xs[1]`, `nodes[0]`, `_indexes[bytes32(0)]` — 형변환 이름은 이름이 아니다)은 이미 구체 칸이다.
  바로 입력한다.

### 6.4 구체 index 로 바꾼 키의 허용 범위
값 방식 키의 index 는 **진입 시점에 부작용 없이 평가되는 식**만: 리터럴·파라미터·상태변수·전역·형변환과 그 접근식
(`[0]`, `[_token]`, `[address(vaderPairs[0])]`). 지역변수·형변환이 아닌 호출·`++`/대입은 거부. 의미는 "그 식의 진입 시점 값이
고르는 칸에 대한 제약" — 프로그램이 뒤에 선택자를 바꿔도 제약은 원래 칸에 남는다.

---

## 7. 타깃 자신의 storage 파라미터 — 가리킬 곳 슬롯

```solidity
function _deposit(uint pid, uint amount, PoolInfo storage pool, UserInfo storage user) internal
```
호출자가 없으므로 `pool` 이 **어느 칸을 가리키는지**가 진입 상태의 일부다. 슬롯 종류 `location`.
- 기본 = **별도 칸**(어떤 상태변수와도 겹치지 않는 새 칸). 이때 `pool.acc` 등 멤버 슬롯이 그 칸의 값이다.
- 후보 = 같은 타입의 상태변수 자신·그 원소(`poolInfo[]`, `userInfo[][]`, 깊이 3)·한 단계 멤버. `[]` 자리는 사용자가 진입 시점 식으로 채운다.
  화면은 `[]` 자리마다 **키 타입이 맞는 진입 이름**을 제안한다(파라미터 → 상태변수 → 전역 순, 정수는 폭 무관·주소는 payable 무관). 자동으로 채우지 않는다.
- 의미: 진입 환경(다른 입력이 다 놓인 뒤)에서 index 를 **그 시점 값으로 고정**해 묶는다 — 호출자가 `poolInfo[pid]` 를 넘긴 것과 같은 규칙.
- 미지원: 두 storage 파라미터가 같은 칸(별칭)인 진입 상태.

---

## 8. IReturn 슬롯의 키 규칙 (2026-11-27 사용자 결정)

외부 인터페이스는 본문이 없어 반환값을 모른다. IReturn 입력 = "**키에 맞는 외부 view 호출들의 반환값이 이 범위**". 인자는 키에
넣지 않는다(코드가 없으니 인자별로 다른 값을 줄 근거가 없다).

**키** = `<수신자>.f()<반환값 접근>`
1. 수신자 원문에 메서드 호출이 없으면(식별자·멤버·index·그 캐스트) → **원문 그대로**:
   `token.balanceOf()`, `s.token.price()`, `feeds[i].price()`, `IERC20(addr).balanceOf()`, `IERC20(s.addr).f()`.
   원문 = **호출 지점의 이름**(callee 안이면 callee 이름 — 옮기지 않는다; 엔진도 호출 지점 원문으로 찾는다).
2. 수신자에 메서드 호출이 섞여 있으면(`IFace(x.g()).f()`, `getPool().f()`) → **`IFace().f()`** — 그 인터페이스의 `f` 호출 중
   원문 키로 이름 붙지 않는 것 **전부**에 적용된다. 이름 붙은 호출에는 적용되지 않는다(겹침 없음).
3. 반환값 접근: struct 멤버 `.m`(struct 반환은 leaf 까지 펼친다), 튜플 원소 `[k]`(원소 타입대로), 이어지는 외부 호출은 그 호출의
   수신자가 다시 규칙 1·2 로 키를 만든다.

**지점 판정** — 접근 사슬의 메서드 호출마다: 수신자의 **정적 타입**(캐스트면 그 타입, 경로면 선언 타입, 호출 결과면 반환 타입)이
본문 없는 인터페이스이고 그 함수를 (부모 포함) 선언했으면 IReturn 지점. 선언하지 않았으면 using-for 라이브러리 호출이다.
같은 키가 여러 호출 지점에 걸리면 화면에 "호출 n곳".

(예전 규칙의 결함) 수신자가 식별자 하나·캐스트 안이 식별자일 때만 받았고, 입력 검증이 타깃 범위에서 수신자를 찾아 callee·modifier
의 지역 핸들을 거부했다(표본 30 함수 실패). `s.token.f()`·`pools[i].f()`·`getPool().f()` 는 슬롯이 아예 없었다.

---

## 9. 값 종류

| 값 종류 | 입력 | ⊤ |
|---|---|---|
| interval (정수, 폭·부호) | `[lo, hi]`, 한쪽 비우면 그 방향 무제약 | 타입 전 범위 |
| bool | true / false / any | any |
| address | 기호 주소 id 하나(`symbolicAddress N`) | 모든 주소 |
| (⚠ 2026-12-19 달라짐) address | 실제 주소 하나(`0x…`, 십진수, `this`) | 모든 주소 |
| bytesN / string | 기호 값 | 모름 |
| (⚠ 2026-12-19 달라짐) bytesN | 16진수 하나. 동적 bytes·string 은 입력 형식이 없다 | 모름 |
| enum | 멤버 하나(멤버 목록에서 고름) | 모든 멤버(`[0, n−1]` uint8) |
| location | 가리킬 곳(§7) | 별도 칸 |

---

## 10. 알고리즘 (논문용 제안)

### 10.1 도출 `DeriveSlots(T)`
(⚠ 2026-12-19 달라짐: 아래에는 이름을 바꿔 쓰는 단계(지역변수·`return E;`·포인터), 전체 슬롯, 먼저 쓰임 판정이 없다. Untranslatable 이면 건너뛴다는 줄도 지금과 다르다.)
```
입력: 타깃 함수 T, 컨트랙트 C(상속 포함 상태변수 SV), 인터페이스 집합 I, intent 텍스트들
출력: 슬롯 집합 S

Frames ← [(T, sub = {p ↦ (p, Param) | p ∈ params(T)}, depth = 0)]       ; 작업 큐
Visited ← ∅                                                          ; (함수, sub) 쌍 — 같은 바인딩 재방문 금지, 깊이 ≤ 6
Paths, Scalars, Globals, IRet, Modified ← ∅

while Frames ≠ ∅:
    (f, F, d) ← pop(Frames)
    for each 접근식 e in body(f) ∪ modifiers(f):
        ; ① 외부 호출 지점
        for each 메서드 호출 c = r.g(..) on the access chain of e:
            if StaticType(r) ∈ I and declares(StaticType(r), g):
                IRet ∪= { IReturnKey(c) ⧺ trailing member/index of c }
        ; ② 상태·파라미터 경로
        root ← 루트 이름(e);  cls ← Classify(root, F)          ; Param | StateVar | IReturn | 지역(⊥)
        if cls ∈ {Param, StateVar} and e 에 호출 없음:
            try  Paths ∪= { (lab(e, F), cls) }                  ; §5.2
            catch Untranslatable: skip                         ; 규칙 A
        Globals ∪= msg/block/tx 접근(e)
        ; ③ footprint 확장
        if e 가 내부 호출 h(args):
            for each g ∈ TypeFit(Candidates(h, F), args):     ; §3 오버로드
                push(Frames, (g, sub = {param_g ↦ lab(arg, F)}, d + 1)) unless Visited
    Modified ∪= 좌변 루트(f 의 대입·++·--·delete)                ; §6.1 판정용

Paths ∪= IntentReferencedPaths(intents)                        ; §4
S ← ParamSlots(T) ∪ ScalarStateSlots(Scalars) ∪ PathSlots(Paths) ∪ GlobalSlots(Globals) ∪ IReturnSlots(IRet)
     ∪ LocationSlots(storage params of T)
for each s ∈ S with index: annotate s with Container(s), Mode(s)   ; §6
remove .length of dynamic arrays, constants, struct 비-leaf
return S
```

### 10.2 키 그대로 적을 수 있는가 `Mode(s)` (mapping 컨테이너, 2026-12-01 개정)
```
if 모든 index 가 상수            → 구체 칸 (바로 입력)
elif index ∩ TargetLocals ≠ ∅    → 구체 키로만 (requiresIndex)
elif index 에 호출(형변환 제외)    → 구체 키로만
else                             → 키 그대로 적을 수 있다 (구체 키와 섞어도 된다)
```

### 10.3 입력 적용 `Apply(inputs)`
```
검사: 입력 키 → 슬롯(정확히, 또는 index 자리만 바꾼 템플릿) / 값 종류 / 키 그대로 적을 수 있는지 / location 후보·index 식
정렬: 경로 깊이(‘[’ 수) 오름차순
for each 입력 (k, v):
    칸 ← Resolve(k) at entry env          ; index 식을 진입 값으로 평가
    Assume(칸 ∈ v)                         ; 기존 값과 meet — 비면 "모순" 오류
동적 배열 길이 ← 넣은 가장 큰 index + 1 (넣은 원소가 없으면 ⊤ 그대로)
location 입력 → 진입 환경에서 index 고정 후 참조로 묶기
입력 0 개(오류 없음) → 모든 진입 값 ⊤ 로 해석;  전부 오류 → 해석 안 함
```

### 10.4 논문에 쓸 만한 성질(제안 — 증명 스케치 수준)
1. **건전성(입력 없음).** 입력하지 않은 슬롯은 ⊤ 이고, 슬롯이 없는 진입 값(지역 index 경로 등)도 엔진에선 ⊤ 로 읽는다 → 입력 집합이
   비어도 해석 결과는 모든 실제 실행을 포함한다. 입력은 진입 상태 집합 Σ₀ 를 Σ₀ ∩ γ(입력) 으로 **좁히기만** 한다.
2. **입력 = 진입 제약.** 입력은 쓰기가 아니라 meet 이므로 순서 무관·결합적이다; 같은 칸에 대한 두 입력은 교집합(비면 모순으로 거부).
3. **위치 정당성.** 모든 경로 슬롯은 진입 이름만으로 된 라벨이다(규칙 A)(⚠ 2026-12-19 주의: 괄호가 빠져 다른 칸이 되는 결함이 있다, SLOT_RULES §9 (라)) → 진입 상태의 한 위치(또는 진입 값이 고르는 위치)를 가리킨다.
   키 그대로 적은 입력은 진입 시점에 그 식이 고르는 칸에 놓인다. index 가 나중에 바뀌면 실제 접근 칸은 다를 수 있고, 제약은 진입 칸에 남는다(2026-12-01 개정).
4. **완전성(과대 근사).** footprint 를 (타입이 맞는) 모든 후보 callee 로 따라가므로, 진입 상태 중 해석이 읽을 수 있는 위치 중
   진입 이름으로 표현 가능한 것은 모두 슬롯이 있다. (⚠ 2026-12-19 주의: 일곱째 단계, 호출 옵션, 식만 있는 문장에서는 지금 성립하지 않는다, SLOT_RULES §9) 표현 불가능한 것(지역 index)은 값 방식(구체 칸)으로만 줄 수 있다.
5. **값과 무관.** 슬롯 도출은 코드 구조만 본다(값을 계산하지 않는다) → 코드가 바뀔 때만 다시 계산하고, 값을 바꾸는 반복(what-if)마다
   다시 하지 않는다. (트리거 분리: analyze/update → 슬롯, evaluate → 상태)

---

## 11. 설계 결정과 그 이유 (논문의 discussion·threats 후보)

| 결정 | 이유 | 대안과 기각 사유 |
|---|---|---|
| 슬롯 자동 도출, 사용자는 값만 | 사용자가 진입 상태를 빠짐없이 아는 것은 불가능 | 사용자가 슬롯을 고름 → 누락 시 조용히 ⊤ |
| 입력 안 함 = ⊤ | 건전성 유지, 입력은 정밀도 수단 | 기본값 0 → "배포 직후" 라는 특정 시나리오를 강요 |
| 동적 배열 기본 = 모름(길이 ⊤, 2026-12-01 개정) | 미입력 = ⊤ 에 예외를 두지 않는다 | 기본 = 빈 배열 → 미입력 ≠ ⊤ 인 가정이 하나 생김 |
| mapping 은 두 형태를 섞어도 된다(2026-12-01 개정) | 모든 키가 진입 시점의 구체 칸 하나라 같은 칸인지 판정된다 | 섞기 금지 → 앞의 입력을 지워야 다른 칸을 적을 수 있음 |
| index 에 호출 → 키 그대로는 적지 않음 | 호출이 읽는 상태가 함수 안에서 바뀌면 진입 칸 ≠ 접근 칸 | 진입 시점 평가 → 구현 크고 어긋남 위험 |
| IReturn 인자 무시 | 외부 코드가 없어 인자별 값의 근거가 없음 | 인자별 키 → 슬롯 폭증, 대부분 ⊤ |
| footprint 과대 근사(타입 맞는 후보 전부) | 빠진 슬롯은 입력 수단이 없다 | 정확한 디스패치만 → 정적 시점에 불가능한 경우 존재 |
| storage 파라미터 기본 = 별도 칸 | 가정 없는 쪽 | 같은 타입 상태변수 칸으로 자동 추측 → 확인 안 된 가정 |

---

## 12. 실측 (표본 = 415 타깃 파일 중 5 번째마다 83 파일 · 함수 521, 2026-11-27)

- 슬롯 도출 시간: 함수당 평균 약 0.26 초(구조 단계 합 137 초 / 521) — 값 반복마다 다시 하지 않는다.
- IReturn 일반화 전후: 성공 388 → 426. 실패하던 원인 — callee·modifier 지역 핸들 거부 30, 부모 인터페이스 선언 8.
- 존재하지 않는 경로 슬롯 결함(옮기기 인자 누락, 오버로드 과대 추적) 수정으로 BSB·Compound 계열 실패 해소(재측정 진행 중).
- 입력 오류(생성기 기본 입력이 규칙에 걸림) 함수: 18 → 0.
- F0 기본 입력 생성기(실험용): 일반 슬롯 전 범위, 키 그대로 적을 수 없는 mapping·정적 배열 변수 index 는 비움(⊤), 동적 배열 원소 1 개,
  주소 비움(⊤ — "모든 주소가 서로 다르다" 가정을 피함), enum 비움.

---

## 13. 구현 위치

| 내용 | 위치 |
|---|---|
| 슬롯 도출 전체 | `engine_api.py` `_derive_debug_slots` (프레임 `enqueue`·`lab`·`scan`·`follow_call`·`type_fit`, 지점 `ireturn_sites`) |
| 슬롯 자료형 | `engine_api.DebugSlot` (`container`·`containerKind`·`varMode`·`varModeReason`·`locationOptions`·`enumMembers`·`ireturnSites` …) ↔ `frontend/src/types/result.ts` |
| 입력 검사·적용 | `EngineSession._queue_debug_values`, `match_slot`, `_entry_index_ok` / `Interpreter/Semantics/DebugInitializer.py` |
| IReturn 키 규칙 | `Interpreter/Semantics/IReturnKey.py` (슬롯·입력 문법·실행 조회 공용), 문법 `Parser/Solidity.g4` `debugIReturn` |
| 배열 진입 길이 | `DebugInitializer.finalize_entry_arrays` |
| storage 파라미터 묶기 | `Engine.interpret_function_cfg_for_debug` (`_pending_ref_bindings`) |
| 화면 | `frontend/src/debug/DebugInputPanel.tsx` |
| F0 기본 입력 | `evaluation/Dataset/f0_measure.py` `default_values` |
