# 알려진 엔진 오류

구현 세션 소유. 재현이 확인됐지만 아직 고치지 않은 오류를 적는다. 지원 범위 밖으로 **결정한** 구문은 여기가
아니라 `evaluation/reviews/round9_operations.md` §9 에 있다. 할 일 순서는 `evaluation/ROADMAP.md`.

수치 기준(I3~I16): 타깃 486(`evaluation/Dataset/targets_final.json`, 2026-11-19 폐기 · `temp/dataset_legacy/` 로 옮김), 2026-11-13 빌드·파일럿.
새 데이터셋(415 파일, `evaluation/Dataset/target_functions.json`) 기준 재측정은 `deps/` 재빌드 뒤에 한다.
번호는 바꾸지 않는다. 해결된 항목은 맨 아래 "해결됨" 으로 옮기고 번호를 남긴다.

---

## 알고 있지만 지금은 고치지 않는 것 (2026-12-21, v22 기준)

사용자 요청 2026-12-20: "나머지 항목들은 기록해놔줘 인지는 하고 있어야 하니까". v21 은 넷(I114, I6, I108, `{value: 1}` 의 틀린 글)만 고쳤고(DECISIONS D2-53, 2026-12-20 적용), v22 는 I120 만 고쳤다(D2-54, 2026-12-21 적용). 여기 있는 것은 버린 것이 아니다.
자세한 설계와 크기는 `reviews/runlogs/I-2026-12-19-208/OPEN_ISSUES.md`, 짜 둔 조각은 `reviews/runlogs/I-2026-12-19-212/mk_v21.py`. 번호가 있는 것은 아래의 같은 번호에 자세히 있다.
수를 읽는 법: **상한** = 그 꼴이 소스에 있는 선정 함수(닿는 함수까지). 실제로 값이 달라지는 수는 그보다 적다. 2,653 함수는 모두 상태를 내거나 Yul 미지원(259)으로 끝나므로, 오류로 멈추는 것은 실험 함수에서 **0** 이다(Yul 에서 먼저 멈춘 259 의 뒤쪽은 모른다).

### 1. 구간 분석의 한계 (값은 맞고 넓다)
- **I20-2 반복문을 하나로 합침**: `for` 로 1, 2, 3 을 더한 합이 6 이 아니라 모름. 반복문에 닿는 함수의 상한 466(2,503 기준). 사용자가 한계로 정함, 2026-12-19(D2-48).
- **값 사이의 관계를 들지 않음**: `if (c) { arr.push(5); arr.push(6); } arr.push();` 뒤에 길이가 1 이나 3 인데 [1, 3] 으로 알고, `arr[1]` 을 6 이 아니라 [0, 6] 이라고 한다(I103 의 남은 것도 같다). 수는 세지 않음. 구간으로 나타내는 방식의 한계.
- **enum 을 번호의 범위로 둠**: `A` 나 `C` 인 값을 `{A..C}` 로 보인다. 사용자가 한계로 정함, 2026-12-01.

### 2. 구현이 덜 정교한 것 (값은 맞고 넓다)
- **I115 삼항식**: `a < b ? a : b` 에서 조건으로 값을 좁히지 않아 큰 쪽까지 담는다. 상한 352(자기 본문 83). 범위 실험의 850 함수에서 이 때문에 넓어진 것으로 본 함수 7(검증 세션). v21 에서 뺌, 2026-12-20. 조각 `tern`.
- **I116 나머지 연산**: `[8, 12] % [18, 22]` 가 [8, 12] 가 아니라 [0, 12]. 상한 54 쯤(상수로 나눔 45, 아님 9). 범위 실험에서 이 때문으로 본 함수 2(검증 세션). v21 에서 뺌. 조각 `iv`.
- **I116 비트 연산**: 부호 있는 수의 `x & 1` 이 x 가 범위이면 모름. 상한은 상수와의 `&` 143, 그 밖의 `&` 74, 부호 있는 `&` 18, `|` 62, `^` 2. 범위 실험에서 갈 수 있다고 했지만 가지 않은 분기 169 가운데 124(exp_2 의 사본 둘, 검증 세션). v21 에서 뺌. 조각 `iv`.
- **I116 거듭제곱**: `10 ** d` 가 넘을 수 있으면 되돌리는 실행을 빼지 않고 모름. 상한 73. v21 에서 뺌. 조각 `pow`.
- **I118 수에서 온 bytesN 과 16진 글**(검증 세션 발견, 2026-12-20): a 가 10 일 때 `bytes32(a) == 0x…0a` 가 참이 아니라 [0, 1]. 수를 바꿔 만든 bytesN 값과 16진 리터럴을 견주면 늘 모름이다. 15 꼴 가운데 맞음 7, 넓음 8, 틀림 0(`reviews/runlogs/V-2026-12-19-2/bytes_num.py`). 화면에도 그런 값은 0x 없는 십진수로 나온다. 선정 함수에서 몇 번 나오는지는 세지 않음. v21 에 넣지 않음.
- **I106 길이가 다른 배열**: `if (c) { arr.push(5); }` 뒤의 `arr[0]` 이 5 가 아니라 모름. 상한 79(소스의 꼴), 실제 수는 재지 않음. v21 에서 뺌. 조각 `merge`(3,840 꼴에서 놓침 0, 새로 넓어진 것 0).
- **I87 unchecked 의 넘침**: `unchecked { x = a * 3; }` 이 넘으면 감아 돈 값이 아니라 모름. 상한 130(unchecked 가 있는 함수). 사용자가 한계로 정함, 2026-12-19(D2-48).
- **I85 정해진 상수**: `type(I).interfaceId` 가 모름. 상한 17(`type(…)` 를 쓰는 함수, 2,503 기준). `bytes("").length` 도 모름(소스 글자로 0). 사용자가 한계로 정함, 2026-12-19(D2-48).
- **I37 담아 둔 값을 열쇠로**: `cur = delegates[d]; delegates[d] = e; … checkpoints[cur]` 에서 cur 가 시작할 때의 `delegates[d]` 인 줄 모르고 칸을 비운다(partial). 27 함수, 38 칸(검증 세션이 셈), 이 꼴은 14. 화면에서는 사용자가 열쇠를 직접 더할 수 있다. v21 에서 뺌.
- **I133 함수 타입 지역 가림**: 함수 타입 지역이 같은 이름의 컨트랙트 함수를 가리면 칸 도출만 그 함수에 들어가 해석이 읽지 않는 칸이 남는다(건전 — 남는 칸). 미수정.

### 3. 오류로 멈추는 것 (조용히 틀리지 않는다. 실험 함수 0)
- **I117·I111 `push()` 가 돌려주는 칸에 바로 쓰기**: `ps.push().n = 1;`. v21 에서 뺌.
- **I88 의 남은 것**: `nest[a % 2].push() = 5;`. 기록만, 2026-12-19. 위와 같은 자리다.
- **I82 안쪽 블록의 같은 이름**: `{ uint256 out = 7; }` 이 상태변수 out 을 가림. solc 로 센 수 0. v21 에서 뺌.
- **I83 파라미터의 같은 이름**: 상태변수 s 가 있는데 `function g(uint256 s)` 가 있으면 **파일 전체**를 거부. solc 로 센 수 0. v21 에서 뺌.
- **I109 for 의 같은 이름**: 바깥에 i 가 있는데 안쪽이 `for (uint256 i …)`. solc 로 센 수 0. 확인함(2026-12-20): 49 꼴에서 **틀린 값은 없다.** 가려진 이름을 반복문 뒤에서 직접 쓰면 멈추고, 호출로 읽거나 쓰면 맞다. v21 에서 뺌. 조각 `forsh`.
- **I95·I40 자기 getter**: `this.balances(a)`. 불린 함수 안이면 오류 없이 입력 칸이 빠질 수 있다(I40). 선정 함수 0(AST). 사용자가 v20 에서 뺌, 2026-12-19(D2-52).
- **modifier 의 `_` 가 둘 이상**: `if (c) { _; } else { _; }`. 번호 없음. 아직 사용자에게 묻지 않았다.
- **한 문장에서 바꾸고 읽기**: `(x = a) > 4 ? x : 4`. 번호 없음. 2026-11-30 부터 명시적 거부. 아직 묻지 않았다.
- **부른 함수 안의 `selfdestruct`**(I68 의 남은 것): 선정 함수에 selfdestruct 0. 아직 묻지 않았다.

### 4. 화면과 기록의 표시 (값은 맞다)
- **I112 닿지 않는 자리의 글**: 늘 되돌리는 문장 뒤에서 `msg.data` 는 None, 다른 칸은 옛 값으로 보인다. 수는 세지 않음. v21 에서 뺌.
- **I113 모양이 같은 칸의 주인**: `votes[a]` 와 `votes[b]` 가 있을 때 더한 열쇠가 두 칸 아래에 모두 보이고, 기록은 첫 칸의 것으로 적는다. 기록의 빈칸 1,564 가운데 216 쯤과, 거꾸로 37 칸(검증 세션이 셈). v21 에서 뺌. 생성기 자리(많아야 48 함수)는 고치지 않기로 함.
- **해석 전에 건 breakpoint**(I108 을 고쳐도 남는 것): 해석하기 전에는 modifier 가 펼쳐지지 않아, 해석 뒤에 설 수 없게 되는 본문의 줄에도 breakpoint 를 걸 수 있다. 해석 뒤에 Continue 는 멈추지 않는데 표시는 보통의 breakpoint 그대로이고 까닭을 말하지 않는다(`isLineUnreachable` 은 설 수 있는 지점이 있는 줄만 본다). modifier 의 반복문 안에 `_` 가 있을 때만 생기고 데이터셋의 modifier 180 에 0. 2026-12-20 코드로 봄, 기록만.
- **I135 `symbolic_new_<id()>` 글**: `new bytes(n)` 꼴의 상태 글에 프로세스마다 다른 객체 id 가 나간다. 값·칸은 같다(견줄 때 이름 꼴로 지움).

### 5. 따로 정한 것
- **I77 편집**: 한 번에 여러 곳을 고치면 조용히 틀릴 수 있다. 대상이 아닌 함수(대상이 부르는 함수 등)의 문장은 하나만 지우거나 고쳐도 조용히 틀린다(2026-12-21 추가). 실험은 편집을 쓰지 않아 0. **틀린 값이 나오는 것이므로** 도구를 공개하거나 시연하기 전에 반드시 고친다. 사용자가 실험 뒤로 미룸, 2026-12-18(D-24).
- **I45 느린 반복문**: 노드마다 상태를 통째로 복사한다. 30 초를 넘는 함수 25(검증 세션이 셈). 설계상의 비용으로 둠, 2026-12-12(C-22), 2026-12-20 다시 확인("이건 안하기로 한거 아니었나?"). 값은 맞다.
- **I121 생성기의 컴파일러 폴더**(엔진이 아니라 입력 생성기, 2026-12-21 검증 세션 발견): `evaluation/Dataset/storage_paths.py` 는 `IQDEBUG_SOLC_DIR` 을 보지 않고 자기 폴더의 `evaluation/solc` 만 본다. 저장소를 복사해 컴파일러 없이 생성기를 돌리면 그 타깃은 멈추지 않고 `layout_error` 로 지나가며 입력이 달라진다(검증 세션의 사본에서 144 개). 본 폴더에는 컴파일러가 다 있어 실험 입력과 무관하다. 전체 기록을 앞두고 있어 고치지 않았다. 고칠 때: 환경 변수를 먼저 보고, 컴파일러가 없으면 멈춘다.
- **I122 지역 struct 를 거친 외부 호출의 반환값 칸이 빠진다**(2026-12-22 기록, 검증 세션이 slot 규칙 대조에서 발견, 7 함수, 850 에는 없음): 받는 쪽이 지역 memory struct 의 멤버인 인터페이스 호출에서 IReturn 칸이 생기지 않는다(반환값을 읽어도 ⊤). v23 에서 고친다(사용자 결정 2026-12-22 "아 그래 너가 제안한대로 하는게 더 낫겠다.", DECISIONS D2-55). 아래 절 I122.
- **I136 넘치는 시프트·unchecked 감기**: 모름(⊤)으로 두고 감기는 상수식의 칸 이름은 접지 않는다 — 한계(DECISIONS D2 절 69).
- **I140 대상 함수 자신의 storage 참조 파라미터**: 그 파라미터를 쓰는 함수는 해석 전에 멈춘다(StorageParamUnbound) — 지원 범위 밖(DECISIONS 27-73).

### 6. 데이터셋에 없는 한계 (2026-12-25, 사용자 결정 — 한계는 데이터셋 있음/없음으로 나눔, v24 뒤 재정리 때 이쪽으로 모은다)
- **I129 컨테이너를 고르는 삼항 바탕 뒤의 상태를 바꾸는 호출**(검증 §138–§141 의 C1): `a = (n > 5 ? m : mv)[inc()]` 에서 해석기가 조건을 호출 뒤의 값으로 센다(forge a = 2, 해석기 1). 칸 이름은 맞다. 데이터셋 고유 775 파일에 0 건. 학위논문에서 고친다. 아래 절 I129.
- **I130 후보가 여럿인 storage 참조를 통한 delete·객체 찾기**(검증 §180, random_cmp 의 앞과 같은 오류 4): `S storage s = c ? a[i] : b[j]; delete s.x;` 꼴에서 해석이 일반 ValueError 로 멈춘다(`Update.py` 222, 코어). v23 케이스 2,653 에 0(baseline B-441). 학위논문에서 고친다. 아래 절 I130.
  - 오류 글에 프로세스마다 다른 내부 객체 번호가 든다(`{ls[r␞21fd3f8ff70.k0] | …}` 의 `r␞<16 진수>`, 숨은 index 이름 구분자 Storage.REF_SEP 0x1e — 화면 글은 engine_api 가 가리지만 예외 글은 Update.py 222 가 식 글을 그대로 넣는다). 값은 같다 — random_cmp 의 두 판 답에서 다른 것은 이 넷의 번호뿐(2026-12-27 본 폴더 판, LOG_impl I-2026-12-24-218 이어서 219·220). I135(symbolic_new 번호)와 같은 꼴.

### 7. 입력 생성기의 기준점 z3 번역기가 옮기지 않는 꼴 (2026-12-27, gen25 기준)

사용자 결정(검증 세션 전달, 2026-12-27 19:59 이전): "1. 라랑 다-작음 정도 하고 다-중간, 다-큼은 별도로 인지해야될 이슈로 적어줘."
이어서(20:02 기록): "다-중간도 고치지 않고 인지해야되는 이슈로 적어줘".
기준점(B0)의 z3 단계가 검사를 옮기지 못하면, 그 검사는 값을 바꾸는 데 쓰이지 않는다. 대신 `base_point.z3.untranslated` 에 사유를 남긴다.
값이 틀리지는 않고, 기준점이 그 검사를 통과 쪽으로 맞추지 못할 뿐이다.
라·다-작음(enum·bytesN·대상 잔고 칸, 삼항·식 안 대입·`++`/`--`·enum·bytesN 형변환·튜플 분해)은 B-2026-12-15-532 에서 고쳤다.
수는 엔진 없이 낸 근사(LOG_baseline B-2026-12-15-532 reason_effect2, gen25 판, 엔진 칸 = w24 sweep 행)다. 정확한 수는 입력 재생성 뒤 다시 센다.

- **다-중간 — 비트 연산** (사용자 결정): `x >> 64`, `y & 1`, `self.data & ~MASK`, `int256(x) << 64` 를 옮기지 않는다(사유 `bitop:>>`·`bitop:&`·`bitop:<<`).
  - z3 의 정수(Int)와 비트벡터 사이 변환이 설계 점이다.
  - 수: 검사 `>>` 204(80 함수)·`&` 111(40)·`<<` 40(22), 산술 `>>` 76·`&` 17·`<<` 2.
  - 850 안: 검사 `>>` 50(32 함수)·`&` 3·`<<` 20(14), 산술 `<<` 1.
  - 예: ABDKMath64x64.muli `(uint256(int256(x)) * (y & 0xFF…FF)) >> 64`, BorrowLogic.executeRepay `dataLocal & ~ACTIVE_MASK`.
  - 외부 반환 행의 식(typed 단계)은 비트 연산을 이미 옮긴다(B-361). 바뀌지 않는 것은 z3 단계뿐이다.
- **다-중간 — 초기화 없는 지역** (사용자 결정): 선언에 값이 없고 뒤에서 갈래·반복으로 정해지는 지역(`uint L; if (…) L = …;`)을 옮기지 않는다(사유 `local_no_init`).
  - 수: 검사 392(273 함수), 산술 617(129). 850 안: 검사 14(11), 산술 106(15).
  - 예: AOC_BEP.transfer 의 `L`·`_year`·`_month`.
  - B-532 의 튜플 분해 고침으로 앞 판보다 줄었다(검사 645 → 392, 산술 1,121 → 617).
- **다-큼 — 갈래 있는 callee** (사용자 결정): 몸에 갈래·되돌림이 있는 내부 함수의 반환값을 옮기지 않는다(사유 `branchy_call`).
  - 예: AMPTChild.transfer `safeSub(balances[src], amount, "…")`, ABDKMath64x64.divu 의 `result`.
  - 수: 검사 1,430(397 함수), 산술 1,263(299). 850 안: 검사 184(59), 산술 218(45).
- **다-큼 — 직선 아닌 내부 호출** (사용자 결정): 라이브러리 사슬 호출의 반환값을 옮기지 않는다(사유 `internal_call`).
  - 예: BorrowLogic.rebalanceStableBorrowRate `(stableDebtToken.totalSupply() + variableDebtToken.totalSupply()).wadToRay()`, Borrowable.getBorrowerBalance `getBorrowIndex(loanId)`.
  - 수: 검사 151(82), 산술 188(60). 850 안: 검사 8(4), 산술 8(3).
- **다-큼 — 경로를 못 푼 이름** (사용자 결정): 엔진 칸 키로 옮기지 못한 멤버·index 경로(사유 `path_unresolved`).
  - 예: AMPTChild.deposit `checkpoints[dstRep][dstRepNum - 1].votes` 처럼 index 가 지역 식인 것.
  - 수: 검사 1,053(318), 산술 1,950(324). 850 안: 검사 41(30), 산술 50(31).
  - 꼴을 먼저 나눠 봐야 크기를 안다.
  - 라·다-작음을 고친 뒤 삼항 갈래 안에서 새로 드러난 사유도 대부분 이것이다(B-532 옮겨 감 셈: 850 검사 10·산술 21 자리).
- **마 — memory struct 필드의 자기 재대입** (검증 세션 판단 — 사용자는 말하지 않음, 고치지 않고 같은 곳에 적음): `vars.s = vars.s + a` 뒤에 `vars.s` 를 읽는 검사(사유 `alias_self_reassign`, B-521).
  - 예: BorrowLogic.executeBorrow `vars.totalCollateralInBaseCurrency`, ComptrollerG7.exitMarket `vars.sumCollateral`.
  - 수: 검사 45(27), 산술 38(19). 850 안: 0.

**다시 꺼내는 때**: 여기 있는 것에서 틀린 값이 나오는 것으로 드러날 때(바로 사용자에게 묻는다), 그리고 사용자가 다음 판을 열 때. 문장마다의 값을 견준 결과가 나오면 1 과 2 의 수를 까닭별 수로 바꾼다.
지원 범위 밖으로 정한 것(Yul, 재진입, ETH 송금 등)은 여기 적지 않는다: DECISIONS E 절, C-2, 27-46.

### 8. 입력 생성기의 기준점이 함수를 늘 죽게 하는 꼴 — 고치지 않고 기록만 (2026-12-28, gen25 기준)

사용자 결정(검증 세션 전달, VERIFY_I-2026-12-22-218 의 date 2026-12-28 02:39:11 항목): "응 그렇게 하자".
물음은 "입력 생성기 문제는 기록만 하고 넘어가고, 기준 실행 도구의 새 멈춤은 함수마다 결함인지 설계된 멈춤인지 나눠 결함이면 고쳐서 그 함수만 다시 돌리고, 엔진 문제와 값 점검에서 어긋나는 값은 고치는 것으로 정해도 될까요?" 였다.
앞선 말: "입력생성쪽 문제면 바로 넘어가는게 어때? 엔진쪽 문제만 아니면."
아래 셋은 엔진의 결함이 아니다. 기준점(B0)이 고른 값에서 함수의 모든 길이 되돌리거나(revert_only), 소스에 적힌 되돌림이 아닌 자리(checked 산술 넘침·0 나누기·길이 밖 index)에서 죽는다(none). 엔진은 그 값대로 실행한다.
근거: LOG_baseline B-2026-12-15-540, `reviews/runlogs/B-2026-12-15-540/` 의 LOST_NORMAL.md(7d33557b59a8)·count_a.out(3cfbb6199c7c)·count_bc.out(b00a3737095a). 함수 이름 목록은 그 폴더에만 둔다. 수는 v25 케이스와 post25 기록에서 셌다.

- **정상 출구를 잃은 함수의 무리**: post22 → post25 에서 정상 출구를 잃은 full·partial 31 = 상한 검사 경계 중심 16(아래 (B)) · v23 칸 도출이 새로 드러낸 "카운터 + 1" 번 칸의 빈칸 검사 실패 6(다-큼 `path_unresolved`) · 삼항 번역(B-532 라)으로 msg.value 가 0 에서 떨어져 뒤 뺄셈이 넘침 2(다-큼 `branchy_call`) · IRETURN_WHOLE 로 조회 행이 값을 받아 뒤 계산·검사가 실패 3(그 하나가 (A) 의 예) · 칸 사이 불변식(잔액 ≤ 표 합, index ≤ 길이)을 모름 4(그 하나가 (C) 의 예). 다시 얻은 함수는 20.
  - 엔진 바뀜이 까닭인 것은 찾지 못했다. 모두 케이스 입력이 바뀐 자리에서 갈린다. 다만 post22 입력을 지금 엔진으로 돌려 보지는 않았다.
- **(A) 기준점 z3 의 접미사 없는 사유 `z3_kind`**: `Dataset/z3_ast.py` 885 행은 번역 항을 만든 뒤 `StrictPlan.formula` 가 None 이고 사유도 남지 않았으면 대체 사유 `["z3_kind"]` 를 적는다. 그래서 어느 칸·식 때문에 옮기지 못했는지가 기록에 없다.
  - 수: v25 원자 59(require 7·arith* 32·arith/ 15·arith+ 3·arith- 2), 함수 full 16·partial 12·unsupported 2.
  - 글로 나눈 꼴(겹침 없음): SafeMath 파일 안(callee) 31 · 변수 지수 `10 ** x` 14 · 호출식(통짜 외부 조회) 9 · 그 밖 5.
  - 예: Genesis.mint. SafeMath.div 147 `require(b > 0)` 가 z3_kind 라 기준점이 이름 있는 조회 칸 `curveOracle.getPrice(…)` 를 맞추지 못한다. 조회 값 60 이면 getCurvePrice() = 60·1e6/1e18 = 0 이 되어 0 으로 나눈다.
  - 비슷하지만 다른 것: RewardsManager.withdraw 615 행 `… / 1e12 - user.sushiRewardDebt` 의 뺄셈 아래 넘침은 z3_kind 가 아니라 `base_point.z3.arith` 의 unresolved 다(27-58 한계, LOG_impl I-2026-12-24-218 이어서 229).
  - formula 가 None 인 까닭 자체는 생성기를 돌려야 안다. 아직 보지 않았다.
- **(B) 상한 검사의 경계 중심이 타입 최댓값급**: 27-31 의 기준점은 검사 경계 바로 옆이다. 그래서 `x <= 2^192−1`, `amount <= type(uint104).max` 같은 상한 검사에서는 중심이 최댓값급(c = 2^k−1·2^k)이 되고, 그 값으로 뒤의 산술이 넘치거나 뒤의 검사가 실패한다. 뒤의 산술·검사는 z3 가 옮기지 못한다(나·다-중간 비트 연산·27-58). 27-31 설계의 성질과 이 한계들이 겹친 것이다.
  - 수: `base_point.centers` 에 op `<=`·`<` 이고 c = 2^k−1 또는 2^k(k ≥ 8)인 center 가 있는 v25 케이스 52(full 39·partial 10·unsupported 3). k 는 192 가 21 로 가장 많다. 그 가운데 post25 에서 정상 출구가 없는 full·partial 은 24(full revert_only 21·full none 3)다.
  - 24 모두가 이 까닭으로 죽는지는 함수마다 보지 않았다. 위 31 의 무리 16 은 죽는 자리를 확인했다.
  - 예: ABDKMath64x64.divuu 는 입력이 2^192−1 이라 `(x << 64) / y` 뒤 840 행 `require(result <= 0xFF…FF)`(128 비트)가 실패한다. StakingModel.addVET 는 amount 가 2^104−1 이라 `users[addr].balance += uint104(amount)` 가 넘친다.
- **(C) EnumerableSet·EnumerableMap 의 `_indexes` 값이 짝 배열 길이보다 큼**: 기준점은 `_indexes[v]`(1 부터 세는 위치)와 `_values`·`_entries` 길이 사이의 불변식을 모른다. 값이 길이보다 크면 `_remove` 같은 곳에서 길이 밖 index 로 죽는다.
  - 수: 짝 배열 행이 있는 `_indexes` 행 가운데 값 > 길이가 full 5·partial 5 행, 6 함수다. 값 == 길이는 0 이다. 짝 배열 행이 없는 25 행(full 15·partial 10)은 판정하지 못했다.
  - 예: ERC721._burn 은 `_holderTokens[…]._inner._indexes[bytes32(tokenId)]` = 20 인데 `_values` 가 3 원소라 EnumerableSet._remove 90 행에서 죽는다(추론).

**다시 꺼내는 때**: 여기 있는 것에서 엔진 값이 소스와 다르게 나올 때(그러면 엔진 문제라 고친다), 값 점검(③ values post)에서 어긋나는 값의 까닭이 여기로 이어질 때, 사용자가 다음 생성기 판을 열 때.

---

## I3. constructor 의 EXIT 줄이 따라오지 않는다 — S2 위반 153 함수

**빈도 (2026-12-04, F0 d1-c.6 전체 2,653 함수).** 0 — constructor 는 선정 대상이 아니다. 에디터에서 constructor 를 디버깅할 때만 나온다.

**증상.** constructor 본문이 있으면 EXIT 의 `src_line` 이 닫는 `}` 가 아니라 **첫 문장 줄**에 남아 착지 노드 둘이
한 줄에 놓인다. 일반 함수·modifier·fallback·receive 는 정상이다.

**원인 (2026-11-13 확정, 2026-11-06 의 추정을 정정).** EXIT 는 함수와 constructor 모두 `line_info` 의 `}` 줄에
**등록된다**(`ContractAnalyzer.py` 1345–1356, 1398–1408). 문제는 줄 이동 순서다. `_insert_lines`·delete 는 줄마다
`_shift_source_meta(old,new)` 로 `line_info[old]` 를 먼저 `new` 로 옮긴 뒤 `_shift_cfg_meta(old,new)` 를 부른다.
그래서 `_shift_cfg_meta` ①(“`line_info[old]` 에 등록된 노드의 `src_line` 보정”)은 **항상 조건이 거짓인 죽은
코드**다(계측: 모든 호출에서 `old in line_info` 가 False). `src_line` 은 ③(`iter_all_functions()` 전수 스캔)으로만
갱신되는데, constructor 는 `ccf.functions` 가 아니라 `ccf.constructor` 에 있어 ③ 에서 빠진다. 결과적으로
`line_info` 키는 맞는 `}` 줄, `src_line` 은 첫 문장 줄로 두 저장소가 어긋난다.

**더 넓은 문제.** 노드의 줄 위치가 `line_info` 키, `CFGNode.src_line`, `Statement.src_line`, `recorder.ledger`,
노드 이름(`Assign_4`)에 따로 저장된다. 작은 계약 실측에서 constructor 외에도 `catch_join`(src_line 20, line_info
22), 두 줄에 등록된 `if_join`, `line_info` 에 없는 `if_true`·`for_init`·`try_true`·`catch_true` 가 있었다.

**상태.** 국소 수정(① 이 `line_info[new]` 를 보게 하기 → 파일럿 S2 138 → 1, 또는 ③ 에 constructor 추가)은
중복이 남아 임시방편으로 판단해 보류했다(2026-11-13 사용자). 근본 설계(SourceMap·LineAnchor)를 외부 검토했고
합의된 이행 순서는 ① I1 분리 수정(완료) ② 불변식·죽은 앵커 후보·증분↔새분석 차분 하네스 ③ Shadow SourceMap
④ SourceMap + 호환 View ⑤⑥ 노드·문장 앵커 + 죽은 앵커 재바인딩(같은 브랜치) ⑦ 평가 캐시 수명(ledger 의 문장 없는
줄·`_states_cache`) ⑧ 차분 하네스 재실행. `before_envs`·`return_vals` 는 평가마다 실행 사본에서 새로 만들어지고
(`Engine.interpret_function_cfg_for_debug`), `ContractAnalyzer.during_annotations`·`post_annotations` 는 쓰기만 하고
읽는 곳이 없다 — 둘 다 앵커 대상이 아니다.

---

## I10. Yul `x.slot` 등이 렉싱 오류를 낸다

**증상.** 파일럿 출력에 `token recognition error at: '.'` 가 약 25 줄 나온다. assembly 안의 `_preBytes.slot`,
`storageData.slot` 같은 Yul 멤버 접근을 Yul 렉서가 인식하지 못하는 것으로 보인다. I9 와 같은 경로로 분석은 계속된다.
미조사.

---

## I16. 변수를 안 쓰게 된 뒤에도 증분 쪽에 이전 입력이 남는다 — 재현 안 됨, 닫음(2026-11-30, I24-6)

`require(n > 3); total = 1;` → `require(n > 3);` 처럼 `total` 을 더 이상 참조하지 않게 되면, 새 분석은 `total` 슬롯이
없어 EXIT `total` 이 ⊤ 인데 증분은 입력값 `[0,0]` 이다. 이전 소스의 슬롯이나 `related_variables` 가 `update` 뒤에도
남는 것으로 보인다. 조사 전.

---

## I19. evaluate 실패 — 의존성이 풀린 뒤 드러난 것 (2026-11-25 표본, 함수 521 중 196)

표본 = 5 번째 파일마다(파일 83). 많은 순. 원인 조사 전이다.

1. `@IReturn: 'aclManager' is not an interface-typed variable` — 30 (Aave).
2. `using-for lookup: static type of receiver of '.mul(...)' is unknown` — 15.
3. `Cannot join intervals of different type lengths` — 12.
4. `This 'ERC721' is may be array or struct but may not be declared` — 9. 컨트랙트 이름을 식에 쓴 경우로 보인다.
5. `@IReturn: function 'balanceOf' not found in interface 'IERC20Metadata'` — 9. 부모 인터페이스의 함수를 찾지 않는다.
6. `states 없음 (입력 0개 또는 전부 입력 오류)` — 9. 입력이 하나도 없으면 해석하지 않는 구조(`evaluate({})` = 빈 상태) 때문일 수 있다.
   (→ 2026-12-04 F0 전체 0: 원인은 F0 기본 입력이 인덱스 변수에 전 범위를 넣어 규칙 A 로 거부된 것 — I25 6.)
7. `unresolved member '.sub' on UnsignedIntegerInterval` — 6, `Cannot resolve overload for 'mul_'` — 6.
8. 그 밖: Yul `if`·`for` 미지원(명시적 거부), `unsupported 'new' type`, `tuple assignment: right-hand side is not a tuple value`,
   `return join ... BytesSet with UnsignedIntegerInterval`, `'int' object has no attribute 'is_bottom'` 등 각 1~5.

시간 초과: `PeckShield-AaveV3 .../Pool.sol` 은 파일당 540 초 안에 7 함수가 끝나지 않는다(어느 함수인지 미확인).

---

## I20. 해석 결과가 부정확하거나 틀린 곳 — 2026-11-24~25 재현, 미수정

1. ~~빈 동적 배열 접근이 revert 하지 않는다~~ — ✅ 2026-11-26 길이 밖 접근 = 그 경로 ⊥, 빈 배열 pop 도. 함께 찾은 결함: `arr.push(v)` 의 v 를
   멤버 접근식에서 찾아 **push 한 원소가 늘 ⊤** 였다(이전부터) — 호출식의 인자를 넘기게 고쳤다. forge 15 경우 확인.
2. **루프 정밀도.** 길이 3·원소 1,2,3 을 넣은 합 루프가 6 이 아니라 ⊤(widening). mapping 칸 `m[0..2]` 도 같다. sound 하지만 부정확하다.
   **한계로 둔다.** 사용자 결정 2026-12-19 "5번은 둘다 한계로 두려고 하고"(검증 세션 전달). 합계와 반복하며 여러 칸에 쓴 값이 넓어지는 것 모두, DECISIONS D2-48.
3. ~~memory 별칭~~ — ✅ 2026-11-27 4단계: heap 객체 + 포인터(`SEMANTICS_LOCATIONS.md` §2.4). forge 17 경우.
4. ~~조건부 포인터~~ — ✅ 2026-11-26 후보 모음 join(I18).
5. ~~멤버 `++`~~ — ✅ 2026-11-26. `x++` 가 넘기는 정수 1 을 복합 대입이 왼쪽 타입의 값으로 바꾼다(`Update.compound_assignment`). `g.v++`·`m[k]++`·`a[1]++`·참조 경유·int·uint8 확인.
6. ✅ 2026-12-01(I24-6-6) `new L.Inner[](2)` 의 원소가 0 이 아니라 ⊤. return 변수를 거친 struct 값(`z = s; return`)은 그 사이 이미 고쳐져 있었다.
7. ✅ 2026-12-01(I24-6-6) `abi.decode(d, (L.Inner))`·`abi.decode(d, (uint256[], uint256))` 가 예외("unrecognised type-list element").
8. ✅ 2026-11-30(I24-6) **편집 중 struct 멤버 추가.** 기존 struct 에 멤버를 더하고 바로 쓰면 `Member 'w' not in struct 's'`. 선언 추가는 증분으로 적용하는데
   이미 만든 상태변수 객체가 옛 멤버를 가진다. 1단계 이전부터 같다.
9. ✅ 2026-11-30(I24-6-5) **S2(한 줄에 착지 노드 둘)** — 새로 해석까지 간 `StakefishERC20Wrapper.mintTo`, `VariableDebtToken.initialize`.
   원인 = 의존성 파일에 정의된 modifier 본문 노드가 그 파일의 줄 번호를 달고 타깃 파일 줄과 섞임.

---

## I18. storage 참조를 통한 쓰기가 원래 상태변수에 반영되지 않는다 — unsound, 2026-11-24 재현

**증상.** 진입 `s[x].v = [2,2]` 일 때 아래는 모두 마지막 `w` 가 `[1,1]` 이어야 하는데 `[2,2]` 다.

- 지역 storage 포인터: `D storage d = s[x]; d.v = 1; w = s[x].v;` (`d.v` 로 읽으면 `[1,1]` 로 맞다)
- 일반 상태 struct: `D storage d = g; d.v = 1; w = g.v;`
- callee 의 storage 파라미터: `function h(D storage p) internal { p.v = 1; }` 뒤 `h(s[x])`·`h(g)`
- 선택자 무효화도 빠진다: `m[s[x].v]` 를 읽고 `d.v = 1` 뒤 다시 읽으면 이전 칸의 값이 그대로 나온다.

직접 쓰기(`s[x].v = 1`)와 memory 파라미터(`h(D memory p)`)는 정상이다. 커밋 `0699ac7` 에서도 같다(2026-11-20 수정 이전).

**원인 (2026-11-24 확인).** (1) 노드 env 복사(`VariableEnv.copy_variables`)가 별칭을 끊는다 — 포인터와 상태변수가 서로 다른 사본이 된다.
(2) callee 는 `param_sources` 되쓰기 뒤에 exit env 의 상태변수 사본이 caller 를 다시 덮는다(`Engine._interpret_callee_body`).
(3) 선언의 데이터 위치가 기록되지 않았다(1단계에서 기록하게 했다). 2단계(storage 참조 = 위치)에서 고친다.

**진행 (2026-11-26).** 지역 포인터는 고쳤다 — `StorageRef`(Domain/Variable.py)가 묶을 때 고정한 경로를 갖고, 읽기·쓰기·선택자 해석에서
그 경로로 펼친다(`Storage.bind_ref`·`expand_refs`). 같은 날 callee storage 파라미터(위치로 넘김)·storage 반환·경로마다 다른 위치(후보 모음)도
고쳐 네 증상 모두 해결 — forge 예제로 확인, 규칙은 `SEMANTICS_LOCATIONS.md`. 이 항목은 해결됨으로 옮길 수 있다.

**규모.** 텍스트 집계로 선정 타깃 파일 중 지역 storage 포인터 선언이 있는 파일 41, 그 이름에 쓰기도 있는 파일 25.
callee storage 파라미터(EnumerableSet 류)는 세지 않았다. 실제 선정 함수에서 틀린 상태가 나오는지는 확인 전.

**상태.** 기록만(2026-11-24 사용자). 수정 전.

---

## I22. 3단계 슬롯 뒤 남은 것 — 2026-11-27

1. ✅ 2026-11-27 **callee 출구에 도달하지 않으면 튜플 대입이 예외** — `Pool.unlockAsset` 의 `(a, b) = unlockAssetInternal(..)` 에서
   기본 입력이 callee 의 `require` 를 모두 막으면 반환값이 None 이고 `Update._update_left_var` 가
   "tuple assignment: right-hand side is not a tuple value" 로 죽었다(3단계 전 코드도 단독 실행하면 같았다 — 표본의 ok 는 실행 순서 탓).
   수정: callee 출구가 ⊥ 이거나 어떤 경로도 닿지 않으면(`_interpret_callee_body`) caller 환경을 ⊥ 로 만들고, 튜플 대입은 ⊥ 경로에서
   반환값이 없으면 아무것도 하지 않는다. 스칼라 대입은 원래 이렇게 동작했다. 확인: 튜플 대입·지역 튜플·튜플 선언·분기 한쪽만 revert·뒤 문장.
2. 🔧 2026-11-27 **F0 기본 입력 생성기** — 새 슬롯 규칙에 맞췄다(`f0_measure.default_values`): 동적 배열은 원소 `F0_ARRAY_ELEMS`(기본 1)개,
   변수 방식이 안 되는 mapping·정적 배열의 변수 index 슬롯은 넣지 않음(= ⊤), 리터럴 index(형변환 상수 `bytes32(0)` 포함)는 그대로.
   표본 521(new13): 실패→ok 3, ok→실패 8. ok→실패는 (가) `.length` 키(아래 5, 생성기에서 다시 거름 → 2 개 복구) (나) 구체 원소 덕에 처음 도달한
   경로의 엔진 공백 — `Cannot join intervals of different type lengths`(Payments 2), `div_` overload 인자 None(claimComp), 재귀 요약의 enum ⊤
   (_aggregateAvailable), using-for `.transfer`·주소 `.balanceOf` 해석(FundsReceiver.drain, PoolToken.withdraw). 미수정.
   **주소 (2026-11-27 사용자 결정)**: 예전엔 주소 슬롯마다 다른 기호 id(= 모든 주소가 서로 다르다)를 줘서, 원소가 구체화되자
   `require(creditLines[id].borrower == msg.sender)` 같은 가드가 항상 거짓 → ⊥ 였다(Pool.closeCreditLine). 이제 주소는 넣지 않는다(⊤).
   `msg.sender` 는 엔진 기본 기호 주소({101}). `==` 는 통과 경로에서 좁혀지고 `!=` 는 좁히지 못한다(정밀도만 손해).
   그러자 주소 슬롯만 있는 함수가 입력 0개가 되어 해석이 건너뛰어졌다(24 함수) → 입력 0개도 ⊤ 로 해석하게 엔진을 바꿨다(`SEMANTICS_LOCATIONS.md` §4).
3. **storage 파라미터끼리의 별칭** — 타깃의 두 storage 파라미터가 같은 칸을 가리키는 입력은 후보에 없다(`SEMANTICS_LOCATIONS.md` §3.2).
4. ✅ 화면 확인 — 2026-11-27 브라우저에서 확인(컨테이너 블록·방식 토글·원소 추가·위치 선택·지금 → 칸). Debug 화면 들여쓰기, 참조 표시의 숨은 이름, length 표시를 함께 고쳤다.
5. ✅ 2026-11-27 **footprint 경로가 다른 struct 의 멤버를 붙인다** — 원인: using-for 호출 `_tokenOwners.length()` 의 후보를 수신자 타입 확인 없이
   모든 using 라이브러리에서 모았다(EnumerableSet.length(UintSet) 까지 따라가 `_tokenOwners._inner._values` 가 생김). 수신자 타입을 알면 첫
   파라미터 타입이 같은 후보만 따라가게 했다(`_derive_debug_slots.candidates`). frax ERC721 `tokenByIndex`·`tokenOfOwnerByIndex` 통과.
6. 🔧 2026-11-27 **표본에서 드러난 엔진 공백** (주소 ⊤·배열 원소 1 개 입력으로 새로 도달한 경로)
   - ✅ 삼항식 두 분기의 정수 폭이 다름(`c ? uint48 : uint256`) — 같은 부호면 넓은 폭으로 맞춰 join(Solidity 공통 타입). Payments 2.
   - ✅ 괄호식 수신자의 using-for(`(a.mul(b)).div(c)`) — 정적 타입이 괄호를 따라 들어간다. ArthPoolInvestorForV2.mintRedeemPart1.
   - ✅ 자기 컨트랙트 이름 한정 호출(`ERC721.ownerOf()`, I19 의 `This 'ERC721' …` 9 건의 원인) — 실행 중인 함수의 컨트랙트·그 조상도
     정적 호출 시작점으로 받는다. frax ERC721 `transferFrom`·`_transfer`·`_burn`.
   - ✅ string·bytes `delete` 의 0 값 = 빈 문자열(리터럴과 같은 표현). ERC721 `_burn`.
   - ✅ 2026-11-27 **enum 값 도메인** — 값 = 멤버 index 의 uint8 구간(`EnumVariable`): 한 멤버 [i,i], 모름 [0,n-1], 0 값 [0,0].
     상태변수·파라미터·입력 안 한 칸 = 모름, 지역 선언·named return·delete = 첫 멤버. `E(x)` 캐스트(범위 밖 = revert → ⊥),
     `type(E).min/max`, havoc = 모름, 디버깅 입력(API `{t:"enum", v}`·화면 select), 표시 = 멤버 이름(`B`, `{B..C}`, `⊤{A..C}`).
     예전: 값이 멤버 이름 문자열·256 비트 구간이 섞였고, 서로 다른 멤버의 합류는 `symbolicJoin(A,B)` 문자열, "모름" 은 첫 멤버(unsound),
     입력 안 한 상태변수·파라미터는 None·`symbolicUint256(None)`, 지역 `S z;` 는 `symbol_z`, `delete st` 예외, `S(x)`·`type(S)` 미지원.
     forge: 범위 밖 캐스트 revert·delete = 0·지역 기본값 0·type().max 확인. 한계: 구간이라 `{A, C}` 합류는 `{A..C}` 로 넓어진다.
   - ✅ 2026-11-27 **@IReturn 수신자 일반화 (사용자 결정 규칙)** — 입력 = "키에 맞는 외부 view 호출들의 반환값 범위", 인자는 키에 없다.
     키 = `<수신자>.f()<반환값 접근>`. 수신자 원문에 메서드 호출이 없으면 원문 그대로(`token`, `s.token`, `pools[pid]`, `IERC20(addr)`,
     `IERC20(s.addr)`; 호출 지점의 이름 — callee 안이면 callee 이름), 있으면 `IFace()`(원문 키로 이름 붙지 않는 그 인터페이스 호출 전부).
     규칙 한 곳: `Interpreter/Semantics/IReturnKey.py` — 슬롯 도출·입력 파싱(문법 `debugIReturn` 의 varRef·빈 캐스트)·실행 조회가 같이 쓴다.
     슬롯 도출은 호출 사슬의 메서드 호출마다 수신자의 정적 타입이 인터페이스이고 그 함수를 선언하면 지점으로 잡는다(예전엔 루트가
     인터페이스 핸들·캐스트일 때만 — `s.token.f()`·`pools[i].f()`·`getPool().f()` 는 슬롯이 없었다). 입력 검증은 수신자 타입을 알 때만
     (예전엔 타깃 범위에서 못 찾는 callee·modifier 지역 핸들을 "is not an interface-typed variable" 로 거부 — 표본 30 함수).
     여러 호출 지점에 걸리는 키는 화면에 "호출 n곳". `test_ireturn_cast` 의 `IF(feeds[t]).get()` 검사를 새 규칙(입력 반영)으로 바꿨다.

## I23. 엔진 실패 묶음 — 2026-11-27 (표본 성공 426 → 472)

✅ 고친 것:
1. `using SafeMath for uint;` — 키 `uint` 와 수신자 타입 `uint256` 을 다른 타입으로 봤다. 조회(`CFG.find_library_function`)에서
   `uint`=`uint256`·`int`=`int256`·`byte`=`bytes1` (의존성 pkl 은 이미 별칭 키로 저장돼 있다). BSB 11 함수.
2. 슬롯 키에 존재하지 않는 경로 — (a) 이름 옮기기가 메서드 호출 인자를 버려 `holders.at(i)` 의 지역 `i` 가 사라짐
   (`depositedTokens[holders.at()]`), (b) 오버로드를 인자 개수로만 골라 `div_(Exp a, ..)` 까지 따라가 `compAccrued[x].mantissa`.
   인자를 남기고, 후보를 인자 정적 타입으로 거른다(`_derive_debug_slots.type_fit`). index 에 함수 호출이 있는 mapping 슬롯은
   변수 방식 불가(사용자 결정 (가)). 규칙 정리 = `DEBUG_SLOTS.md`.
3. 이름 있는 반환의 타입 변환이 `return_types` 만 봐 "4 values for 0 return types" (`Engine._coerce_return`).
4. 정적 타입 계산 빈칸: 중첩 오버로드 `mul_(mul_(a,b),c)`(인자 정적 타입으로 반환 타입 결정), struct 생성자 `Exp({..})`,
   컨트랙트 타입 캐스트 `CToken(c)` = interface 범주, public 상태변수 getter 반환 타입, `payable(x)`, `super.f()`·`this.f()` 반환 타입.
5. 괄호로 싼 리터럴 `(10**9)` 을 상수식으로 보지 않아 연산 폭이 uint256 으로 넓어짐(VVET9 — 3 의 변환 검사로 드러남).

남은 표본 실패 49: Yul 여러 줄 식·`if` 14 · 외부 컨트랙트 타입 멤버(`.onERC721Received`·`.provisionPool`·`IERC721Receiver`·
`type(I).interfaceId`) 14 · `new` struct 배열 4 · callee 출구 막힘 다른 형태의 튜플 대입 3 · 기타 단발.

## I24. 남은 한계·버그 검토와 결정 — 2026-11-30 (4단계 memory 뒤 표본 성공 478 / 521, 실패 43)

측정: 표본 = 5 번째 파일마다(83 파일 · 521 함수). 도구·최신 결과는 `temp/f0_tools/`(`f0_new22` = 기준, `failcat.py`·`cmpgen.py`·`fresh_tb2.py`).
결정 = 2026-11-30 사용자. 표시: 🔧 고침 예정 · ⛔ 명시적 미지원 유지 · ⏸ 보류.

### 24-1. 표본 실패 43

1. **Yul 14** — 여러 줄 Yul 문장 8(전부 Seaport), Yul `if` 7(Seaport 6, GovernorBravo `delegateTo` 1).
   🔧 여러 줄 문장은 괄호 균형이 맞을 때까지 줄을 모아 한 문장으로 파싱(편집 시 그 문장을 다시 파싱, CFG 줄 = 문장 첫 줄).
   Seaport 는 Yul 로 memory 포인터를 직접 다뤄(`mload(add(ptr, 0x20))`) 파싱 뒤에도 막힐 수 있다 — 효과 불확실.
   🔧 Yul `if` = 조건 분기·합류. ⛔ 해석할 수 없는 assembly(`.slot` 등)는 지금처럼 CFG 는 만들고 evaluate 에서 이유를 밝혀 거부
   (건너뛰면 조용히 틀린다).
2. **외부 호출의 부가 형태 10 + 구체 컨트랙트 캐스트 호출 1** — `IERC721Receiver.onERC721Received.selector`(import 한 인터페이스 이름이
   `try` 안에서 미해결), `.onERC1155Received`·`.onERC1155BatchReceived`, `controller.provisionPool.address`·`controller.provisionPool()`
   (abstract 컨트랙트 타입), `type(I).interfaceId`, `UniswapPairOracle(addr).consult(..)`(ArthPool `getCollateralGMUBalance` — 인터페이스가
   아닌 컨트랙트로 캐스트한 외부 호출이 None, IReturn 슬롯 없음). 🔧 `.selector`·`interfaceId` = bytes4 ⊤, `.address` = 수신자 주소,
   컨트랙트 타입 수신자의 외부 호출 = 인터페이스 호출과 같은 IReturn 규칙.
3. **`new C(..)` 컨트랙트 생성 4**(Aave PoolConfigurator `initReserves`). 🔧 새 주소 ⊤, 생성자는 실행하지 않는다(다른 인스턴스의 storage —
   외부 호출과 같은 취급). 논문: 타깃 컨트랙트 밖 인스턴스의 모델링은 범위 밖.
4. **구현 없는 함수의 튜플 반환 None 3**(OracleAbstract `readLower` 의 `(rate, ) = _readAll(inBase)`). 🔧 요약이 named return·반환 타입을 보게.
5. **엔진 결함 9 — 원인 분석(작은 예제로 재현)**. 🔧 전부.
   1. FullMath `mulDivRoundingUp` — **조용히 틀림.** `Interval.modulo` 가 제수 구간에 0 이 있으면 결과 전체를 ⊥ 로 만든다
      (`x % [0,max]` = "항상 revert"; `divide` 는 0 을 빼고 계산한다). `mulmod`·`addmod` 도 이 경로. 그 결과 `if` 두 갈래가 모두 불가가 되고,
      `Engine._run_worklist` 가 이때 후속 노드에 ⊥ 도 넣지 않고 `continue` 해 불변식 오류. 고칠 곳: modulo(0 제외), 두 갈래 불가 시 ⊥ 전파
      (require 분기와 같은 패턴).
   2. MinHeap `addToHeap` — `uint256 index = self.heapSize++;` 식 안의 후위 증감이 None(`evaluate_unary_operator` 가 `++`/`--` 를 처리하지 않음).
   3. MinHeap `popFromHeap` — **조용히 틀림.** `self.heap[--self.heapSize]` 의 감소가 무시돼 heapSize 가 [1,max] 그대로 → 루프 본문 전체 ⊥ →
      while 출구 미해석 불변식 오류. 추가 의심: `A && B` 의 거짓 갈래도 ⊥ — B 를 단락 없이 평가하는 듯(2·3 수정 뒤 재확인).
   4. BorrowLogic `executeBorrow` — `while ((firstCollateralPosition >>= 2) > 0)` 조건 안 복합 대입이 실행되지 않아 `'id'` 미선언
      (UserConfiguration `_getFirstAssetAsCollateralId`; unchecked 와 무관함을 확인).
   5. BorrowLogic `executeRepay` 등 2 — `DataTypes.InterestRateMode(params.rateMode)` 라이브러리 이름이 붙은 enum 캐스트를 라이브러리 함수
      호출로 봐 `library call 'None'`.
   6. ArthPool — 위 2 의 컨트랙트 캐스트 외부 호출.
   7. VVET9 `transfer` → `transferFrom` — 조건 `allowance[src][msg.sender] != max` 로 좁힐 때 index `msg.sender` 까지 변수처럼 좁히려다
      `'str'.identifier`. 전역값 index 는 좁히지 않는다.
   8. AOC_BEP `initialize` — 몸체가 빈 함수에 modifier(`__Context_init_unchained() internal onlyInitializing {}`). modifier 합성
      (`Engine._compose_modifiers`)이 `fn_entry → fn_exit` 간선을 두 번 지운다(NetworkXError).
   - 2·3·4 는 **식 안의 부수효과**(`x++`·`--x`·`(x = e)`·`(x op= e)` 를 식으로 씀) 한 계열이다. 데이터셋 고유 파일 775 개에 약 30 줄:
     permit `nonces[owner]++`(NFTPermit, UniswapV2ERC20, AnyswapV4Token), `require(nonce == nonces[signatory]++)`(Comp, SushiToken),
     `babcde[k++] = ..`(StringHelpers), `if ((amount = balanceOf(token)) > 0)`(Payment). nonce 증가가 사라지면 상태가 조용히 틀린다 — 최우선.

### 24-2. 설계상 한계 — ⛔ 명시적 미지원 유지

1. ✅ (2026-12-03 해소 — 이 줄은 늦게 고침) **memory 객체를 확정되지 않은 index 에 별칭 저장** — 이제 거부하지 않고 고를 수 있는 칸마다
   "옛 객체 또는 새 객체"(DECISIONS D2-13(e), `Engine._store_memory_pointer`, `test_memory_model`).
2. **assembly `.slot`** — 데이터셋 고유 파일에 대입 15 · 읽기 14. 논문 예시 후보:
   - VotingPower `VotingPowerStorage.appStorage()`: `bytes32 position = keccak256("voting.power.app.storage"); assembly { app.slot := position }`
     (고정 위치 저장소 패턴 — 가장 짧고 전형적).
   - OpenZeppelin `StorageSlotUpgradeable.getAddressSlot(bytes32 slot)`: `assembly { r.slot := slot }`(AOC_BEP).
   - Element Finance `Storage.addressPtr(name)`: `offset = keccak256(abi.encodePacked(typehash, name)); assembly { data.slot := offset }`.
   - BytesLib(DistributorGovernance): `sload(_preBytes.slot)`·`sstore(_preBytes.slot, ..)` 슬롯 직접 읽기·쓰기.
3. **pop·delete 뒤 떠 있는 storage 참조 사용** — 데이터셋에서 참조를 묶은 뒤 같은 배열을 pop/delete 하는 함수 6 곳, **그 뒤 참조를 쓰는 곳 0**.
   가장 가까운 예 = OpenZeppelin `EnumerableMap._remove`: `MapEntry storage lastEntry = map._entries[lastIndex];` → `map._entries.pop();`
   (pop 뒤에는 쓰지 않아 안전). 논문 예시는 forge 로 검증한 합성 예제(참조로 쓴 값이 다음 `push()` 원소로 나타남, `SEMANTICS_LOCATIONS.md`).

### 24-3. 조용히 틀릴 수 있는 것 — 🔧 (24-1 의 부수효과·modulo 를 맨 앞에)

1. `bytes`·`string` memory 바이트 단위 수정 별칭(`b2 = b; b2[0] = x` 뒤 `b` 그대로) — 별칭이 생기는 문장을 감지해 명시적 거부.
2. `this.f()` 가 반환한 memory 를 포인터로 다룸 — 외부 호출이라 ABI 복사로 바꾼다.
3. I20-8 편집 중 struct 멤버 추가(증분 경로의 옛 객체).
4. I16 — 재현부터.

### 24-4. 건전하지만 덜 정밀한 것

1. 📝 enum 합류 `{A..C}` → 멤버 집합(≤256) — 하지 않음(2026-12-01, I24-6-6). 합류가 사이 멤버를 포함하는 정밀도 손실, 건전.
2. 🔧 주소 `!=` — 한쪽이 값 하나, 다른 쪽이 유한 집합이면 그 값을 뺀다.
3. 🔧 I20-6(`new S[](n)` 원소 0), I20-7(`abi.decode` struct·배열 타입 = 그 타입의 ⊤).
4. ✅ 2026-12-01(I24-6-7) 같은 칸 관계(`d = s[x]` 뒤 `s[x]`) — 숨은 index 변수 → 묶은 index 식 대응(`Storage.ref_alias`).
5. 📝 storage 파라미터끼리 별칭(I22-3) — 위치 입력이 "앞선 같은 타입 파라미터" 를 후보로 주므로 기본값(서로 다른 칸)을 가정으로 문서화만.
6. ⏸ 루프 widening 합(I20-2).

### 24-5. 탐색 불변식 — 🔧 B1(탐색 모듈 추출)과 함께: I3(S2 153), I8, I20-9.

진행 순서: 24-1-5 의 부수효과·modulo·두 갈래 ⊥ → 24-3 → 24-1 나머지(작은 것, Yul) → 24-4 → 24-5(B1).

### 24-6. 진행 기록

1. ✅ 2026-11-30 **식 안의 부수효과·나머지 연산 0 제수·두 갈래 불가·단락 평가** (24-1-5 의 1–4) — 표본 성공 478 → 482, 성공→실패 0
   (`temp/f0_tools/f0_new24`, 탐색 불변식 검사 포함), 둘 다 성공한 478 함수의 출구 ⊤ 변수 1842 → 1839.
   - `Interpreter/Semantics/SideEffects.py`(새): 문장·조건 노드를 해석하기 전에 효과를 평가 순서대로 실행하고 식을 부수효과 없는 식으로
     바꾼다(`++x`·`(x = e)`·`(x op= e)` → `x`, `x++` → `x - 1`). `&&`·`||` 오른쪽·삼항식 갈래 안의 효과는 **조건부 효과**
     (Guarded — "조건이 실행 극성인 env 에 효과" ⊔ "효과 없는 env"): DSMath/SafeMath `require(y == 0 || (z = x * y) / y == x)`.
     같은 자리를 한 식에서 두 번 바꾸거나 바꾸면서 읽으면 명시적 거부.
   - `Engine`: 문장 직전 효과 실행, 조건 노드는 출력 상태에 한 번 적용하고 정제·가능성 검사·루프 간선·반복 추정은 부수효과 없는 식
     (`_cond_expr`, 조건이 증분 modify 로 바뀌면 다시 만든다). 두 갈래 모두 불가 → 두 후속에 ⊥ 전파(예전 `continue`).
   - `Domain/Interval.modulo`: 제수가 정확히 0 일 때만 ⊥, 0 을 포함하면 0 을 빼고 계산, 결과 크기 ≤ 피제수 크기(unsigned·signed).
   - `Evaluation`: `A && B`·`A || B` 는 B 를 A 가 참(거짓)인 env 에서 평가(A 에 호출이 있으면 예전 방식). 폴백 대입식 평가가 연산자를 본다.
   - `engine_api._derive_debug_slots`: 식 안의 증감·대입도 "footprint 안에서 바뀌는 이름" 에 넣는다(mapping 변수 방식 판정).
   - 회귀 `temp/test_side_effects.py`(13 검사), forge 로 같은 예제의 실제 값 확인(c1·c2·c4·c5·c7).
   - 남은 표본 실패 39 = 24-1 의 1–4, 5-5(enum 한정 캐스트 2), 5-6(ArthPool), 5-7(VVET9), 5-8(AOC_BEP).
2. ✅ 2026-11-30 **24-3 조용히 틀릴 수 있는 것** — 표본 482 그대로, 성공→실패 0(`f0_new25`), 회귀 스크립트 전부 이전과 같음.
   - bytes 원소 쓰기(사용자 결정 (나)): 쓴 변수 ⊤ + memory 면 env·heap 객체 안의 모든 memory bytes·string ⊤ + callee 에서 썼으면 돌아와 호출자
     쪽도 ⊤(`Update.havoc_memory_bytes`, `Engine.invoke_callee`). 예전엔 `Literal context '0' not handled` 로 전부 실패(데이터셋 46 곳 ·
     8 파일 — Strings.toString, ERC721 tokenURI, RevertReasonParser 등).
   - **새로 찾아 고침 — bytes·bytesN 원소 읽기가 조용히 틀림**: `b[1]`·`h[3]` 이 원소가 아니라 index 값(1, 3)을 bytes1 로 돌려줬다
     (`evaluate_index_access_context` 의 폴백). 이제 bytes1 ⊤.
   - `this.f()` 의 memory 인자·반환: **이미 복사로 처리됨**(4단계에서 `kind == "this"` 를 별칭에서 뺐다) — 24-3-2 의 판단이 틀렸다. 회귀만 추가.
   - I20-8: struct·enum 본문 안의 추가도 선언 수준 편집처럼 전체 재분석(`engine_api.update`, `_struct_enum_body_lines`). 증분 = 새 분석.
   - I16: 재현 안 됨(증분·새 분석의 슬롯·출구 값 같음, 사라진 슬롯의 옛 입력은 무시) — 그 사이 변경으로 해소된 것으로 보고 닫는다.
   - 회귀 `temp/test_bytes_incremental.py`(9 검사).
3. ✅ 2026-11-30 **24-1 작은 수정 묶음** — 표본 482 → 504(`f0_new26`). 그 측정의 성공→실패 2(`bytes32` 0 값, 아래 마지막 항목)는 바로 고쳐
   두 함수 단독 재실행으로 확인(표본 재측정은 다음 묶음 때). 회귀 전부 이전과 같음 + `temp/test_engine_gaps.py`(8 검사).
   - 몸체가 빈 함수 + modifier: 합성이 같은 간선을 두 번 지움 → `_` 앞을 바로 `_` 다음으로(AOC_BEP).
   - 정제(assume) 중 바탕 칸을 못 찾으면 건너뜀(VVET9 — `src != msg.sender` 로 src 가 ⊥ 인 경로).
   - 라이브러리 한정 enum 캐스트 `DataTypes.Mode(x)`(BorrowLogic 2).
   - 이름 없는 반환을 선언하고 return 없이 끝나는 함수(빈 virtual 기본 구현) = 타입의 0(OracleAbstract 3). `_zero_of` 가 bytesN 심볼 값도 0 으로.
   - `new C(..)` = 새 주소 ⊤, 생성자 미실행(1단계 뒤 컨트랙트 타입 범주가 "contract" 인데 "userDefined" 만 봤다; Aave·Pool·TrancheFactory 4).
   - 함수 타입 멤버 `.selector`(bytes4 ⊤)·`.address`(수신자 주소)·`type(I).interfaceId`(bytes4 ⊤) — 바탕을 값으로 평가하지 않는다.
   - 외부 호출 반환 타입 조회·IReturn 조립이 이름 있는 반환(`returns (uint256 amountOut)`)을 void 로 봤다 → `declared_return_types`(ArthPool).
   - **새로 찾음 — `if` 안의 try/catch 가 해석을 끝내지 못함**(이전부터): revert 로 끝나는 catch 의 `catch_join` 은 들어오는 간선이 없는데
     합류 노드가 그것을 기다렸고, 기다리는 합류 노드가 둘 이상이면 서로 미루며 무한 반복(ERC1155 `_doSafeTransferAcceptanceCheck`,
     ERC721 `_checkOnERC721Received`). `_run_worklist` 가 도달 가능한 선행만 기다리고, 서로 기다리기만 하면 명시적 불변식 오류.
   - 남은 표본 실패 = Yul(Seaport·GovernorBravo·Proxy `switch`/`return`) — 24-7 검토.
4. ✅ 2026-11-30 **24-7 Yul 범위 확정(사용자 결정 (나))** — 표본 504 → 489(`f0_new27`), 성공→실패 17, 실패→성공 2(`bytes32` 0 값).
   - 해석하는 것: 산술·비트·비교 builtin, 환경값 읽기(`caller`·`timestamp` 등 → 전역 변수 값 또는 ⊤), `let`·Solidity 변수 대입,
     문장 수준 `revert`. 그 밖은 전부 **명시적 미지원**(CFG 는 만들고 evaluate 에서 이유를 밝혀 거부):
     memory·storage 직접 연산(`mload`·`mstore`·`mstore8`·`sload`·`sstore`·`tload`·`msize`·`*copy`), 외부 호출(`call`·`staticcall`·
     `delegatecall`·`callcode`)·생성(`create`·`create2`), 제어 흐름(`if`·`switch`·`for`·사용자 정의 `function`·`leave`·`break`·`continue`),
     `return`·`stop`, `.slot`·`.offset`, 참조 타입 변수에 대입.
   - 예전엔 읽기 = ⊤, 쓰기 = 겹칠 수 있는 memory 변수·상태변수 havoc 으로 근사했다(건전). memory·storage 모델을 Yul 에 연결하지 않는다는
     원칙에 맞춰 근사 대신 거부로 바꿨다(`YulEval._MEMORY_STORAGE`, `EnhancedYulVisitor` 의 파싱 실패 메시지가 구문 이름을 밝힘).
   - **대가**: 성공→실패 17 은 전부 `mload` — OpenZeppelin `Address.verifyCallResult` 의 revert 사유 전달
     (`let returndata_size := mload(returndata)  revert(add(32, returndata), returndata_size)`). 호출 성공 여부가 ⊤ 라 이 경로가 해석되므로
     SafeERC20·`functionCall*` 을 거치는 함수가 모두 실패한다(Address 8, Payments 7, StakingRewards 2). 전체 F0 에서 더 크게 나타날 것.
   - 남은 표본 실패 32: `mload` 21 · `sload` 5(Proxy) · Yul `if` 5(Seaport 4, GovernorBravo 1) · `mstore` 1.
5. ✅ 2026-11-30 **24-5 B1 탐색 모듈 추출 + 표본 S2 위반 8 함수**.
   - `frontend/src/debug/navCore.ts`(새): 탐색 연산의 의미론을 순수 함수로 — 설정 C = (stack, bps, F+, F-, folded, msg),
     연산마다 `(ctx, C, 인자) → C'`. `useNavigation.ts` 는 설정 하나를 React 상태로 들고 연산을 적용하는 얇은 훅(`NavState` 계약 그대로).
     B3 테스트 `frontend/test/navCore.test.ts`(19, `npm run test:nav` — Node 22 type stripping, 새 의존성 없음).
   - 표본 S2 위반 8 함수(f0_new27)의 원인은 I3·I8 이 아니라 **modifier** 두 가지였다:
     (가) 한 헤더 줄에 modifier 마다 인자 바인딩 노드(`M::ARGS`)가 하나씩 — StakingRewards `_stake` 22행에 셋.
     실행 순서(헤더 → modifier 본문 → 헤더 → …)는 실제 실행에 충실하므로 그대로 두고(사용자 결정), 위치를 (파일, 줄, modifier 호출 순번)으로
     세분했다. 줄만 주는 연산(breakpoint·Jump)은 첫 호출 = 함수 진입점(`navGraph.isLineAnchor`, K1 과 같은 원칙). [2026-12-18 개정: breakpoint 는 그 줄의 modifier 호출 모두에서 멈춘다, Jump 만 첫 호출 — DECISIONS D-17] 코드 창은 지금 들어가는
     modifier 호출 토큰을 표시한다.
     (나) 의존성 파일 부모의 modifier 본문(I20-9). 프레임은 그대로 두고 **노드 단위로 파일을 따라간다**(사용자 결정 — modifier 는 `_` 로 본문을
     감싸므로 호출 프레임이 아니다): 엔진이 펼친 modifier 노드에 출처(`origin` = 정의 컨트랙트·의존성 여부·줄 범위)를 붙이고
     (`Engine._compose_modifiers`, `ContractAnalyzer._find_in_ancestors(with_owner=True)`, `engine_api.NodeOrigin`·`ModifierSite`),
     프론트는 노드의 파일 = origin 이면 그 파일, 아니면 프레임 파일. 코드 창은 커서 노드의 파일(의존성이면 `depContents`)을 보이고,
     breakpoint 키도 그 파일. 같은 파일 부모의 modifier 도 같은 규칙(예전엔 함수 범위 밖이라 커서 줄이 안 보였다).
   - S2 정의 = **위치 단사성**: 위치 (파일, 줄, modifier 호출)마다 착지 노드 최대 1(`temp/test_nav_symmetry.py`, f0_measure 의 nav 단계가 공유).
     8 함수 모두 S1–S4 위반 0. ⚠ 논문 쪽 S2 서술(`paper/SEMANTICS_AUDIT.md`)은 논문 세션이 맞춰야 한다.
   - I3(constructor EXIT 줄)·I8(`} catch {}`)은 표본에 나오지 않았다 — 전체 F0 에서 빈도를 보고 다시 판단.
   - 2026-12-01 Previous Breakpoint 버튼·연산 제거(D4 결정대로 — 코드에 남아 있었다).
6. ✅ 2026-12-01 **24-4 정밀도 (2·3)** — 회귀 전부 이전과 같음 + `temp/test_engine_gaps.py` 13 검사. 표본 재측정은 아직(CPU 부하로 중단, 다음 측정 때).
   - **24-4-2 의 실제 원인 = 도달 불가 갈래가 합류를 오염**. 주소 `!=` 좁히기 자체는 이미 있었다(한쪽 값 하나 · 다른 쪽 유한 집합이면 뺀다).
     정제는 불가능한 갈래를 "변수 하나를 ⊥" 로 나타내는데, 합류(`VariableEnv._merge_by_mode`)가 그 환경을 변수별로 합쳐 실행되지 않은 경로의
     낡은 값이 살아 있는 갈래에 섞였다 — `a == owner` 일 때 `if (b != owner) r = 1; else r = 2;` 뒤 r = 전 범위(정답 [2,2]). 이제 도달 불가 환경
     (변수 하나라도 ⊥ — 엔진의 infeasibility 기준과 같다)은 join·widen 의 항등원. 건전성은 그대로다: 그런 환경에서는 원래 문장을 실행하지 않는다.
     주소만이 아니라 모든 정제 갈래에 해당한다(표본의 부분 ⊥ 노드 431 이 후보).
   - I20-6: `new S[](n)` 의 struct·주소·bytes·enum 원소 = 0(`delete` 와 같은 0 만들기). I20-7: `abi.decode` 타입 목록의 struct·배열·enum·컨트랙트 타입
     = 그 타입의 ⊤(`Evaluation._soltype_of_type_expr`).
   - 새로 찾음(미수정): **한 줄 struct 선언**(`struct S { uint a; uint b; }`)이 있으면 뒤 컨트랙트가 인식되지 않는다("target contract 'C' is not
     defined"). 평가 데이터셋(`norm_sources`)에는 0 건 — 에디터 입력 경로만. I6(여러 줄 문장의 주석)과 같은 슬라이서 계열로 보인다.
   - 📝 **24-4-1 enum 멤버 집합은 하지 않는다(2026-12-01 사용자 결정 — 덜 정밀하지만 건전, 한계로 문서화)** — enum 은 11-27 에 멤버 번호 구간(uint8)으로 바꿔 합류·비교·좁히기를 정수 구간 연산에 맡겼다.
     멤버 집합으로 가려면 도메인을 하나 더 두고(구간 + 멤버 비트마스크의 축소 곱) 합류·`==`/`!=` 평가·정제·표시·복사를 손봐야 한다.
     데이터셋 소스 2,387 파일 중 enum 선언 78 파일, 표본 슬롯 4,096 중 enum 7 — 효과에 비해 비용이 크다.
7. ✅ 2026-12-01 **24-4-4 storage 참조의 같은 칸 관계** — 회귀 전부 이전과 같음 + `temp/test_engine_gaps.py` 18 검사.
   - `D storage d = s[x]` 의 숨은 index 변수 `d␞k0` 는 x 를 다시 대입하기 전까지 x 와 같은 값 → 그동안 `d.v` 와 `s[x].v` 를 같은 선택자 칸으로 해석
     (`Storage.ref_alias`, 호출 대응과 같은 must-alias). `e = d` 는 대응을 잇는다. 끊는 때: index 식이 읽는 변수·숨은 변수 재대입, callee 진입·복귀.
     예전: `d.v = 1` 뒤 `s[x].v` = `[1,2]`, `s[x].v = 7` 뒤 `d.v` = ⊤(입력 없는 요약과 join) — 둘 다 이제 정확.
   - 건전성 확인: 분기·루프에서 x 가 바뀌는 경우·다시 묶기·callee 안 재대입은 넓게 남는다. forge Cases.sol 범위 입력 7 경우 전부 구체 결과와 같은 구간.
   - 남은 손실: callee 파라미터를 index 로 묶은 참조(`g(x)` 안 `s[k]`)는 대응을 잇지 않는다(파라미터 재대입 추적이 호출 대응과 따로 — 잇다가 틀리지 않게).
   - 표본(`temp/f0_tools/f0_new31`, 24-6-6·24-6-7 모두 반영) vs `f0_new28`: 성공 489 그대로, 성공↔실패 0, S1–S4 위반 0, 출구 ⊤ 1871 → 1868
     (Payments `claimableBalance` 6 → 3), 출구 변수 14973 → 14948(같은 칸으로 합쳐져 따로 보이던 선택자 칸이 준 것 — ComptrollerG7 5 함수 등).
     24-6-6 만 넣은 `f0_new30` 은 출구 ⊤ 그대로(기본 입력이 전 범위라 ⊥ 갈래가 드묾 — 좁힌 입력의 RQ2·RQ3 에서 드러날 개선).
     ⚠ `f0_new30_mixed` 는 측정 준비 실수로 17 파일이 f0_new31 판으로 덮인 디렉터리 — 쓰지 않는다.
8. ✅ 2026-12-01 **immutable 확인·정리** — 회귀 전부 이전과 같음 + `temp/test_engine_gaps.py` 19 검사.
   - immutable 은 **이미 디버깅 입력(슬롯)이다**. 선언 줄은 상수 문맥으로 분류되지만 실제 파싱은 `stateVariableDeclaration` 이라
     `process_state_variable` 로 간다(상수 경로는 `constant` 키워드만). `baselines/EXPERIMENT_PLAN.md` 0.6-2 의 "엔진이 isConstant 로 슬롯에서 뺀다"
     는 지금 코드와 다르다(그 문서는 baseline 세션 소관 — 사용자가 전달).
   - 고친 것: immutable 에 `isImmutable` 표시(`EnhancedSolidityVisitor.visitStateVariableDeclaration`) → 대상을 모르는 호출의 요약(구현 없는 internal
     함수·internal 함수 포인터, `Evaluation._unimplemented_call_summary`·`_call_function_pointer`)이 ⊤ 로 지우지 않는다(건전 — 배포 뒤 바뀌지 않음).
     외부 호출(CG3)은 원래 상태를 지우지 않는다(효과 미모델링) — immutable 이 유지된 것은 그래서였다.
   - 초기화식이 **컴파일 타임 상수식**인 immutable(`uint256 immutable fee = 30;`, `= BASE * 2 + 1`)은 constant 처럼 고정하고 슬롯에서 뺀다
     (2026-12-01 사용자 결정 — 배포 뒤 값이 그것 하나뿐). 판정 = `ContractAnalyzer.compile_time_constant` 성공. 생성자 대입·`msg.sender`·
     생성자 인자 등에 기대는 immutable 은 입력 슬롯.
   - **측정 도구 결함(표본만)**: 측정 사본에 `evaluation/DAppSCAN`·`evaluation/solc` 가 없어 F0 의 AST 단계가 늘 `ModuleNotFoundError: select_targets`
     였다 — 표본(f0_new22~31)의 `ast`(미구현 함수 도달·immutable 참조·abstract) 항목은 전부 비어 있다. 저장소에서 돌린 11-20 전체 F0 는 정상.
     `temp/f0_tools/mkf0.py` 가 사본의 `compile_survey.R` 을 실제 저장소로 바꾸게 고쳤다(이미 바꾼 사본에 다시 쓰면 거부).
9. ✅ 2026-12-01 **D1 입력 생성기(d1-a.2)와 외부 검토 라운드 10 반영** — `evaluation/Dataset/make_cases.py`·`CASE_SCHEMA.md`,
   검토 요청 `evaluation/reviews/REVIEW_PROMPT_round10_input_generator.md`. 회귀 전부 이전과 같음 + `temp/test_engine_gaps.py` 21 검사.
   - 생성기: 값 → 경로 두 단계(상태변수 index 의 순서 의존 제거), 주소 별칭 id 를 엔진 예약값(0·1=`address(this)`·100·101)과 겹치지 않게(1000+N —
     예전엔 a1 = 1 = `address(this)` 라 `balanceOf[_from]`·`balanceOf[address(this)]` 가 "디버그 입력 모순"), mapping 한 개에 한 방식(리터럴 index 와
     변수 방식이 섞이면 값 방식 `m[address(id)]` 로), 범위 실험용 `index_sources`·`reinstantiate`(폭 w > 0 에서 baseline 이 조합마다 경로를 다시 만든다),
     입력 거부 케이스 분리(`_invalid/`), 시간 초과·비정상 종료 함수 보충(기록 수 = 선정 함수 수), overload 해석 근거 확인, 메타데이터(엔진 커밋·
     슬롯 fingerprint·소스 해시), `completeness`(full / partial), 다른 슬롯을 읽는 index(`numCheckpoints[delegates[user]]`)의 구체 경로.
   - F0: 성공 = 분석 완료 — S1–S4 위반이 있으면 `nav_violation`(예전엔 위반이 있어도 `ok`). `_literal_indexes` 가 index 없는 키를 리터럴로 보던 것.
   - **엔진 결함 2 — 구체 입력이 드러낸 "도달 불가 경로를 계속 해석"**: (1) 루프 본문이 늘 revert 하면(길이 0 배열 읽기) 루프 출구 env 가 빈 `{}` 라
     ⊥ 로 판정되지 않아 뒤 문장이 "may not be declared" 로 죽음(`Engine.fixpoint` — 출구 흐름이 없으면 ⊥ env, BSB `getStakersList`).
     (2) 대입 오른쪽의 호출이 정상 출구 없이 끝나도 왼쪽을 ⊥ env 에 써 memory struct 를 "묶기 전에 쓴 storage 참조" 로 보고 죽음
     (`Engine._interpret_assignment` — 오른쪽 평가 뒤 env 가 ⊥ 면 건너뜀, Pool `unlockAsset`). 둘 다 F0 의 전 범위 입력에서는 경로가 살아 있어 숨어 있었다.
   - 검토가 남긴 것(미착수): F0 AST 호출 추적의 `super.f()`·library 멤버 호출 누락, 시간 초과를 함수 초과·파일 예산 소진으로 구분,
     탐색 검사를 실제 TypeScript 모듈로, IReturn mock 의 호출 지점 식별자(D1-c), RQ1 주 결과 = D1 입력(F0 입력은 보조).

## I25. 전체 케이스 생성(d1-c.3) 실패 묶음 — 2026-12-03 (415 파일 · 2,653 함수 → 유효 케이스 2,170)

기준: 의존성 전체 재빌드(2026-12-03, 415 전부 Complete) 뒤 `make_cases.py --validate` 전체. 기록은 `evaluation/Dataset/cases/_validate/rows.jsonl`.
같은 날 고친 것(해결): 규칙 A 분석 이름 폭주(VotingEscrow 165 s·Aave 로직 라이브러리 3 GB → 1–2 s), using-for 한정자 타입 이름(놓침),
타깃 오버로드 한정자 타입 이름(Compound `mul_` 8 함수 structure 실패), `Refine.py` ⊥ 구간 TypeError, 의존성 빌드가 엔진보다 오래돼 상수 immutable 이 슬롯으로 샘.

1. **인라인 어셈블리 — 235 함수(evaluate).** Yul 메모리·저장소 연산(`mload`·`sstore` …) 111, Yul 제어 흐름 62, `.slot`/`.offset` 62.
   지원 범위 결정 사항(round9 §9)이라 버그가 아니다 — 케이스에서 빠지는 수로 보고한다.
2. **엔진 버그 — 49 함수(evaluate, 미수정).**
   - 주소 멤버를 못 찾음(`.sendValue`·`.update` 등 using-for 라이브러리 함수 미해석) 15 — Keep3rV2OracleFactory 등.
   - 이름 미해결(`UnresolvedName: … may be elementary variable`) 5, `… may be array or struct` 1 — Consideration(Seaport) 계열.
   - 값 객체에 멤버 없음(`unresolved member … on Variables`) 4 — DateString, (`on MappingVariable`) 2 — PrimitiveEngine.
   - `AttributeError` 3 — CompoundLens.getGovBravoProposals, ConsiderationPure._convertOrdersToAdvanced, StringHelpers.parseAddr.
   - 외부 호출 반환 타입 미해결(GovernorAlpha.proposals()·Comp.delegates()) 4 — CompoundLens(인터페이스가 아니라 컨트랙트 타입 수신자).
   - 디버그 입력 위치를 못 찾음(`VarRefMemberAccess (member: mantissa|selector) (base: None)`) 4 — Controller, RewardsManager.
   - callee capture 실패 2(ProxyFactory), using-for 수신자 정적 타입 미상 1(CDaiDelegate.accrueInterest), Yul 의 enum 대입 1,
     storage 참조를 묶기 전에 씀 1, `TypeError: - None` 1(MinHeap.removeExpiryFromHeap — Refine 과 다른 곳), memory 에 StorageRef 대입 1,
     BytesSet 시프트 1, 리터럴 좌변 1, return join str↔BytesSet 1, `type(UniswapV2Pair).creationCode` 1.
3. **메모리 상한(3 GB) — evaluate 단계 5 함수.** `Multicall.multicall`(두 판, 최대 4.5 GB), `StringHelpers.strConcat`, `TemplateUtils.getTemplates`,
   `DepositContract.get_deposit_root`, `AaveProtocolDataProvider.getAllReservesTokens`. 공통점: bytes·string·배열을 루프에서 다룬다 — 해석 쪽 폭주 의심
   (규칙 A 단계 상한 6 함수는 이름 폭주 수정으로 해결). 생성기는 상한을 넘은 함수만 빼고 같은 타깃의 나머지는 이어서 처리한다(2026-12-03).
4. **시간 초과 5 함수**(타깃 하나 15 분 상한), **입력 거부 119**(대부분 인덱스 진입 값 미정 — 원인 셋, 사용자 결정 대기: keccak 상수 키·주소→정수 형변환·
   거부 키 처리 정책).

5. **경과 — d1-c.4 → d1-c.5 → d1-c.6 (2026-12-04).** 유효 케이스 2,358 → 2,398 → **2,409**, 메모리 상한 7 → 0 → 0, 입력 거부 2 → 0 → 0.
   - d1-c.6 의 evaluate 실패 241 은 **전부 인라인 어셈블리**(1 의 지원 범위 결정). 위 2 의 엔진 버그 묶음은 d1-c.4~c.6 사이에 모두 고쳤다
     (DECISIONS D2-24–31: 블록 닫기·라이브러리/리터럴 오버로드·지역변수 0 기본값·do-while·구문 오류·입력 칸·시그니처).
   - 함수 시간 초과 3(PrimitiveEngine `swap` evaluate, VariableDebtToken `initialize`·`balanceOf` analyze)은 **엔진 원인이 아니다**:
     단독 재실행 64 s·1 s·1 s. VariableDebtToken 두 건의 기록 시간(4,453 s·8,436 s)은 PC 절전 구간과 맞는다(Windows Kernel-Power 506→507,
     07:27:14 → 09:47:53 = 8,439 s) — 감시 스레드가 깨어난 뒤 경과 시간을 재서 끊었다. 측정용 생성은 절전을 끄고 다시 돌려야 한다.
     `swap` 은 원래 무거운 함수(d1-c.5 165 s, B5 대상).
   - completeness full 1,430 → 1,697, partial 968 → 712(D2-30 입력 칸 정리). 슬롯 합 20,670 → 19,484, 미입력 3,246 → 1,980.
   - **입력 값이 불변식을 어겨 늘 revert 하는 케이스 24**(정상 출구 도달 가능 → 불가): 예전엔 그 칸이 비어(⊤) 두 갈래가 다 살았는데,
     이제 채워지면서 생성기의 구체값이 계약 불변식과 어긋난다. 엔진 결과는 그 입력의 실제 실행과 같다 — 예: EnumerableSet `_indexes[v] = 10`
     인데 `_values.length = 3` → `_values[9]` 범위 밖 Panic(AccessControl·ERC721·MerkleDistributor 계열), Aave `dropReserve` 의
     `totalSupply() = 120 ≠ 0` → `validateDropReserve` revert. 생성기 품질 문제(케이스 가치)이지 엔진 버그가 아니다 — baseline 세션이 정상 출구 비율을
     볼 때 참고. 반대로 불가 → 가능 3(Quickselect 2 — do-while, Vesting `_claim`).
   - **긴 해석 시간 = 255주 루프의 설계상 비용, 엔진 결함 아님 (B5, 2026-12-04).** VotingEscrow(Amplify) `_delegate` 의 시간 초과(단독 82–680 s,
     기계 부하로 흔들림)와 F0 `ve.sol`(veMULTI) 파일 제한 900 s 초과는 Curve 계열 `_checkpoint`·`_supply_at` 의 `for (i = 0; i <= 255 / < 255; …)`
     를 지연 widening 규칙(d = min(N̂, 300), 2026-10-23 결정)대로 끝까지 도는 비용이다 — 본문이 매 반복 `timeIndex += WEEK`·`epoch += 1` 로 값을
     바꿔 그 전에 수렴하지 않는다. forge 실행(같은 케이스 입력, solc 0.8.4)도 두 `_checkpoint` 모두 256 회 다 돈다(break 없음, epoch 10 → 522, gas 1,750 만).
     `ve.sol` 900 s 의 내역: 분석 110 s + 평가 770 s, 그중 `_checkpoint` 를 부르는 11 함수가 약 740 s(함수당 35–166 s), `balanceOfAtNFT` 2(128 회
     이분 탐색) 약 30 s. 제한에 걸려 못 잰 7 함수는 단독(케이스 입력)으로 6 정상(`totalSupply` 계열 15–22 s), `_tokenURI` 1 은 Base64 Yul 미지원.
     d1-c.6 생성기는 함수당 제한이라 `ve.sol` 케이스 35 가 정상 생성됐다. 지연 시간 지표는 생성 중 기록(`eval_sec`)을 쓰지 말고 같은 조건에서 따로 잰다.
     (참고: F0 기본 입력(전 범위)은 인덱스 변수에서 규칙 A 로 거부돼 states 없음이 된다 — `totalSupply` 계열 등 F0 "states 없음" 109 의 원인.
     → 아래 6 에서 해소.)

6. **F0 재측정 (2026-12-04, S3·I8 수정 + 규칙 A 기본 입력, 2,653 함수).** 이전 ok 2,236 / evaluate 406 / 시간 초과 7 / S1–S4 위반 4
   → **ok 2,357 / evaluate 296 / 시간 초과 0 / 위반 0**(S1–S4 전부 0).
   - `f0_measure` 기본 입력이 규칙 A 를 지킨다: 인덱스 변수(`index_vars_info`)의 정수 칸은 전 범위 대신 값 하나(GlobalVar 는 `make_cases.CONTEXT`
     값, 나머지 0). "states 없음" 109 → 0: 108 ok, 1(VestingVault `claim`)은 실행이 진행돼 Yul `.slot` 미지원이 드러났다.
   - 이전 시간 초과 7 = `ve.sol` 함수(위 B5) — 이번엔 끝까지 돌아 6 ok, `_tokenURI` Yul 미지원.
   - 실행 중 ComptrollerG7 이 900 s 를 넘겨 마지막 4 함수가 빠졌으나 **엔진 원인 아님**: 13:30–14:30 에 돈 파일만 분석·평가가 일제히 3–4 배
     느렸고(인덱스 변수 없는 함수도 4.5 → 18 s) 14:32 이후는 이전과 같다. 단독 재실행 43 함수 모두 ok, 268 s(이전 269 s). 위 수치는 재실행 반영.
     이 실행의 시간 기록은 지연 시간 지표로 쓰지 않는다.
   - 경로가 바뀐 경우: Consideration 계열 3 함수가 Yul `mload` 실패 → ok(인덱스가 값 하나로 정해져 assembly 에 닿지 않음 — EXIT ⊥ 변수 16–33 개로,
     대부분 revert 경로로 끝났을 가능성; ok ≠ 본문 전체 실행). ConsiderationInternal `_performFinalChecksAndExecuteOrders` 는
     `merge: 변수 종류가 다르다 (Variables vs StorageRef)` → Yul `mstore` 로 실패 이유가 바뀌었다 — **merge 결함은 고쳐진 게 아니라 가려졌을 수 있다**(미조사).
   - solc 호출 대상 대조(`evaluation/Dataset/solc_resolution_check.py`, 393 타깃): 정확 일치 5,988 · 느슨 일치 304(modifier 안 호출 — 실행 중 함수
     표기 차이로 줄·호출 이름 대응) · **mismatch 0 · unmatched 0** · 오류 0. 이전 mismatch 195·unmatched 305 는 대조 스크립트 개선 전 실행
     (`array` vs `address[]` 표기, modifier 호출 지점)이었다. 데이터셋 안에서 엔진이 solc 와 다른 함수를 조용히 고른 경우는 없다.

## I32. 결정성 수정(D2-42) 뒤 남은 것 — 2026-12-05

외부 LLM 검토가 지적한 것과 D2-42 가 다루지 않은 것. 우선순위 순.
1. ~~참조 의미론 검증~~ — ✅ 2026-12-05 확인: forge 6 경우(`temp/ref_semantics/RefSem.sol`, `test_ref_semantics`) 전부 건전. 3 정확(같은 함수
   두 번 호출이 돌려준 참조, 별칭 대조군, 묶은 뒤 인덱스 변경), 3 넓음(`saved = r` 뒤 재바인딩 total [10,20]/forge 10, 루프 뒤 불확실한 참조로 쓰기
   [7,10]/10·[7,20]/7 — weak 로 됨, 복사해 둔 참조로 쓰기 [10,99]/99). 넓은 것은 루프 머리가 모든 반복의 i 를 합치는 비관계형 손실 — saved 가 r 을
   "따라 움직이는" 위험은 틀린 값이 아니라 정밀도 손실로만 나타났다(루프 본문이 머리의 합친 i 로 해석되므로). 정밀도를 올리려면 루프 펼치기·관계형 도메인.
2. **주소로 짓는 다른 이름** — 24 비트 자르기는 2026-12-05 전부 없앴다(`Storage.heap_name`, 호출 인자 객체 `arg:…@id`, 호출 프레임 `@id` —
   서로 다른 지점이 겹치는 위험). 남은 것: 이름이 주소라 실행 간 비교 불가(`heap_name(site)`·shadow `@{id(stmt)}`·`symbolic_index_`·`new_`·`temp_`).
   원래 객체를 넘기는 한 실행 안에서는 안정 — **결과에는 영향 없음**(결정성 회귀로 확인). 프로그램 위치 기반 이름(함수·문장·식 경로)으로 한 번에
   정리하는 것은 다음 단계(외부 검토 권고안).
3. narrowing 종료(N_MAX 30) — 2026-12-05 구현 확인: 수렴 상태에서 transfer 를 다시 적용하는 표준 하강 반복이고 join 노드는 위 경계만 좁힌다
   (`Interval.narrow`) → transfer 가 단조면 어디서 끊어도 건전. 결함이 아니라 보증용 검사(post-fixpoint 단언) 후보로 남긴다.
4. `.k<n>` 번호 — 후보 순서가 바뀌면 다른 index 가 같은 번호를 공유해 index 범위가 넓어질 수 있다 → 정밀도 위험(값이 넓어질 뿐, 범위 밖 index 는
   그 경로 ⊥). 후보 순서는 이제 결정적(D2-42). 확인만.
5. ~~`traverse_loop_nodes` 가 루프 밖 노드를 담는가~~ — 2026-12-05 확인: 함수 출구 sink(`RETURN`·`ERROR`)가 루프 노드 집합에 들어가지만 엔진이
   처리한다 — 루프 안 `return`/`break`/`revert` 5 경우(n 구체·범위) 값이 정확([7,100]·[100,107]·revert 경로 제외 등).

---

## I30. F0 비-Yul 실패 — 남은 것 (2026-12-04)

F0 d1-c.6 재측정의 evaluate 실패 296 중 Yul 288 을 뺀 8 과 가려진 1. 1–4 는 해결(아래 해결됨 I30), 남은 것:
1. ~~D2-41 최소 재현 회귀 사례~~ — 작은 예제 15 개로는 재현 못 함(수정 전에도 통과) → 실제 함수로 회귀(`test_dataset_regressions`: Seaport
   `_applyCriteriaResolvers` 이유가 포인터 오류가 아니라 Yul — 수정 전 코드로는 실패 확인, 2026-12-05). 같은 테스트가 I28·I30 의 고친 함수 7 개를
   F0 조건(기본 입력·새 의존성 빌드)으로 다시 돌린다 — 전부 기대대로(ok).
2. ConsiderationInternal `_performFinalChecksAndExecuteOrders` 의 `merge: Variables 와 StorageRef` 는 같은 계열로 추정 — 지금은 Yul `mstore` 에
   가려져 확인할 수 없다.
3. Yul — Seaport 2(함수 타입·enum 변수에 Yul 대입)와 288 은 명시적 미지원(DECISIONS E-14).

---

## I77. 편집(증분 update)이 조용히 틀린다 (2026-12-18, 검증 세션 발견) — 미수정, 설계 있음

한 번의 편집에 "위에 끼우기 + 아래 고치기" 가 함께 있으면 엉뚱한 줄을 고치고, 있는 절 앞에 `else if`·`catch` 를 끼우면 뒤 절이 떨어지거나 줄이 어긋난다. 무작위 편집 시험에서 적용된 307 중 70 이 새 분석과 달랐다.
원인: `reviews/runlogs/I-2026-12-18-187/DESIGN_V19C.md` E-2. 고치는 설계: `reviews/runlogs/V-2026-12-17-1/DESIGN_EDIT.md`(DECISIONS D-22·23). 실험은 편집을 쓰지 않으므로 실험 기록과 무관하다.
**실험 뒤에 고친다(사용자 결정 2026-12-18, DECISIONS D-24).** 도구를 공개하거나 시연하기 전에 반드시 고친다. 고친 뒤 290 함수와 전체 기록으로 결과가 그대로인지 확인한다. 이어 쓸 것: 무작위 시험 `I-2026-12-18-187/random_edits.py`, 시제품 `V-2026-12-17-1/proto_chain.py`.

**더한 꼴: 대상이 아닌 함수의 본문을 지우거나 고치면 옛 문장이 남는다 (2026-12-21, 검증 세션 발견) — 미수정, 기록만.** 때는 위와 같다(D-24).
1. 증상: 대상 함수가 부르는 함수에서 문장을 지우거나 고치면 옛 문장이 그 함수의 그래프에 남는다. 오류도 경고도 없다. 끼우기, 더하기, 조건식 고치기는 맞다(do-while 본문은 빼고, 아래 4).
2. 재현(검증 세션이 돌림): `reviews/runlogs/V-2026-12-19-2/callee_edit.py`. g 의 본문이 `t = t + 10; t = t + 100;` 이고 f 가 `t = 1; g();` 일 때, 앞 문장을 지우면 새 분석은 101, 편집한 세션은 111 이다. `+ 10` 을 `+ 20` 으로 고치면 새 분석은 121, 편집한 세션은 131 이다(옛 문장과 새 문장이 둘 다 있다).
3. 원인(구현 세션이 코드로 확인): `engine_api._apply_delete` 는 줄이 어느 함수의 것인지 보지 않고 늘 지금 대상 함수의 그래프를 넘긴다. `DynamicCFGBuilder.delete_cfg_range` 는 그 줄의 지점이 넘겨받은 그래프에 없으면 "이미 제거됨" 으로 보고 빈 목록을 돌려준다. 단순 문장의 고치기는 지우기 + 더하기라 같이 틀린다. 절과 return 을 지우는 길(`_delete_else_clause`, `_delete_else_if_clause`, `_delete_early_exit`)도 찾지 못하면 똑같이 조용히 돌아온다.
4. 같은 뿌리의 다른 꼴(검증 세션이 돌림, 2026-12-21, `reviews/runlogs/V-2026-12-19-2/callee_edit2.py`, 출구의 t 를 편집한 세션 / 새 분석으로 적음):
   - 틀림: modifier 의 문장 지우기 1012 / 12. 불린 함수의 else 절 지우기 1007 / 1002. 불린 함수의 do-while 본문에 끼우기 1012 / 1017, 고치기 1012 / 1022. do-while 은 끼우기도 틀린다. `update` 가 do-while 의 앞 사본을 떼고 다시 만드는 일도 대상 함수의 그래프에만 해서 앞 사본이 옛 문장으로 남기 때문이다.
   - 가르지 못함(값은 같지만 맞다고 볼 수 없다): modifier 의 `t = 1;` 을 `t = 2;` 로 고치기(1013, 대입이라 옛 문장이 남아도 덮였을 수 있다). 불린 함수 끝의 `return;` 지우기(남아 있어도 값이 달라지지 않는 자리다).
   - 같음: modifier 에 문장 끼우기(1015).
5. 고칠 때: 줄이 든 함수나 modifier 의 그래프를 골라 지우고(이름이 아니라 그 줄의 지점이 든 그래프로 고른다. 오버로드가 있다), do-while 의 사본도 편집이 닿은 그래프마다 한다. 지점이 어느 그래프에도 없으면 오류로 알린다. 다만 바깥 복합문을 지우면서 함께 사라진 지점은 정상이므로 그 경우와 갈라야 한다.
6. `random_edits.py` 는 함수가 하나라 이 꼴을 볼 수 없다. 위의 "307 중 70" 에도 들어 있지 않다.

---

## I82. 맨 블록과 unchecked 안에서 바깥 이름을 가리는 선언은 해석하지 않는다 (2026-12-18) — 명시적 미지원

**사용자가 v21 에서 뺌(2026-12-20, "우선 네개만 고치는 방햐으로 가자.", DECISIONS D2-53).** 설계 `OPEN_ISSUES.md` 8-1.

`{ uint256 s = a; out = s; }` 처럼 맨 블록이나 `unchecked` 블록 안의 지역변수가 바깥 이름(상태변수 등)을 가리면 evaluate 가 오류로 멈춘다("shadows an outer name inside a block without a scope-exit node … not supported"). 조용히 틀리지 않는다. 가리지 않는 선언은 괜찮다.
재현 `runlogs/I-2026-12-18-187/shadow_forms.py`. 원인: 블록이 끝나는 지점이 그래프에 없어 바깥 이름을 되돌릴 자리가 없다. I78 과 뿌리가 다르다.

## I83. 파라미터나 이름 있는 반환이 상태변수를 가리는 함수가 하나라도 있으면 파일 전체를 거부한다 (2026-12-18 기록) — 명시적 미지원

**사용자가 v21 에서 뺌(2026-12-20, "우선 네개만 고치는 방햐으로 가자.", DECISIONS D2-53).** 설계 `OPEN_ISSUES.md` 9.

`uint256 s; function g(uint256 s) …` 나 `… returns (uint256 s)` 가 있으면 분석이 `UnsupportedShadowing` 으로 멈추고, 같은 파일의 다른 함수도 디버깅할 수 없다. 컴파일러는 경고만 한다. 재현 `shadow_forms.py`. 라이브러리 함수의 파라미터는 이 검사에 걸리지 않는다(I78 의 꼴).
데이터셋에서 빌드한 2,387 단위는 모두 빌드됐으므로 해당이 없다. 푸는 비용은 `runlogs/I-2026-12-18-187/DESIGN_V19C.md` C1. 그 함수만 거부하게 하는 것은 v19 의 일이 아니다(검증 세션 2026-12-18).

---

## I85. 정해진 상수인데 계산하지 않는 것: type(I).interfaceId, 빈 문자열의 길이 (2026-12-19) — 한계로 둔다

`type(I).interfaceId` 는 bytes4 의 모름이고 `bytes("").length` 는 [0, 최대] 다. 실제 값을 담으므로 틀린 값은 아니고 넓다. v19 에 넣지 않는다. 사용자 결정 2026-12-19 "5번은 둘다 한계로 두려고 하고"(검증 세션 전달), DECISIONS D2-48. 예제 `runlogs/V-2026-12-19-1/mini.py`.

## I87. unchecked 에서 넘친 합·곱이 감아 돈 값이 아니라 모름이다 (2026-12-19) — 한계로 둔다

사용자 결정 2026-12-19 "2번은 한계로 두고"(검증 세션 전달), DECISIONS D2-48.

`unchecked { out = uint256(int256(-5)) * 3; }` 이 [0, 최대] 다. 넓은 쪽이다. 일부러 둔 것이다: 잘라 붙이면 작은 값을 놓치므로 넘으면 모름으로 했고(`_fit_unsigned`, `_fit_signed` 의 주석, D2-45), 감아 도는 계산은 부호 없는 뺄셈에만 넣었다.
같은 뿌리의 다른 꼴: 합, 곱, `+=`, `*=`, `++`, 부호 있는 합·차·곱. 왼쪽 시프트(unchecked 와 무관하게 감아 돈다)와 unchecked 의 거듭제곱도 넘으면 모름이다.
고친다면: 구간 전체가 한 바퀴 안에서 넘으면 그만큼 옮기고 경계를 걸치면 모름으로 둔다. Yul 의 `YulEval._wrap` 과 부호 없는 뺄셈이 이미 쓰는 규칙이다. addmod, mulmod 는 `checked=False` 로 넘지 않은 중간값을 구하므로 인자를 따로 두어야 한다. 시제품은 폭 4 비트 전수에서 놓침 0, 값 하나끼리는 모두 정확하다.
규모(대상 함수의 글): unchecked 가 있는 함수 130, 그 안에 합이 보이는 것 29, 곱 27, `++` 19. 실제로 넘치는 입력이 있는 수는 세지 않았다.

---

## I95. 자기 호출 getter `this.pm(a)` 를 해석이 오류로 거부한다 (2026-12-19) — 이번 판(v20)에서 뺌(사용자 2026-12-19)

`pm` 이 public 상태변수일 때 `this.pm(a)` 는 컴파일되는 코드인데 "no function of that name" 으로 멈춘다. 조용한 오분석은 아니다. 재현 `runlogs/I-2026-12-19-195/getter.py`. 선정 2,653 함수와 닿는 함수에 0(`getter_scan.py`).

뺀 까닭: 실험 함수에 0 이고 조용히 틀리지 않는다. 두 가지를 나눠 적는다. 자동 getter 는 본문이 소스에 없어 **들어가 볼 수 없는 것**이며 이것은 소스 수준의 한계가 맞다. 그러나 그 **값을 못 읽는 것**은 한계가 아니라 아직 지원하지 않는 형태다(값은 상태변수의 칸으로 정해진다). 짜 둔 조각은 `runlogs/I-2026-12-19-203/mk_v20.py` 의 5번이고 실험 뒤에 쓴다. 불린 함수 안의 `this.x()` 에 입력 칸이 없는 I40 도 같은 자리라 함께 뺐다.

## I106. 길이가 다른 배열을 합치면 한쪽에만 있는 칸이 모름이 된다 (2026-12-19) — 값은 맞고 넓다, v20 에서 기본은 뺌

**사용자가 v21 에서 뺌(2026-12-20, "우선 네개만 고치는 방햐으로 가자.", DECISIONS D2-53).** 조각 3 은 `test_merge_push` 3,840 꼴에서 놓침 0, 새로 넓어진 것 0 이다(LOG_impl I-2026-12-19-211).

`if (c) { arr.push(x); }` 뒤의 arr[0] 이 x 가 아니라 모름이다. 그 칸이 길이 밖인 쪽이 선언 기본값(모름)을 보탠다(`Helper._merge_element`). v18 에도 있다. 좁히는 조각은 3번이고, 실험 함수에서 몇 칸이 좁아지는지 재고 나서 정한다.

## I109. 겹친 반복문이 같은 이름의 변수를 쓰면 오류로 멈춘다 (2026-12-19) — 미수정, 기록만

**사용자가 v21 에서 뺌(2026-12-20, "우선 네개만 고치는 방햐으로 가자.", DECISIONS D2-53).** 조각 `forsh`. 틀린 값이 나오는지 확인했다(2026-12-20, `scope_gen.py` 49 꼴, 기대값 forge): 놓침 0. 아래의 "틀린 값이 될 수도 있다" 는 걱정은 맞지 않았다.
조각은 `reviews/runlogs/I-2026-12-19-212/mk_v21.py`.

`for (uint256 i …) { for (uint256 i …) { … } }` 에서 "Variable 'i' not declared" 로 멈춘다. 컴파일러는 이름이 가려진다는 경고만 한다. 조용히 틀리지 않는다. 안쪽 블록의 선언이 바깥 이름을 가리는 I82 의 다른 꼴로 보인다(원인은 확인하지 않음). 검증 세션이 찾았다.
원인(2026-12-20, 코드로 봄, 돌려 확인하지 않음): I82 와 다르다. 반복문을 나갈 때 남길 이름에 초기식이 만든 보관 이름(`이름␟shadow@…`)이 들어 있어, 가린 바깥 이름이 되돌려지지 않고 사라진다(`Engine._scope_keys`, `_anchor_keys`). 겹친 반복문만이 아니라 초기식이 상태변수나 바깥 지역변수를 가리는 꼴도 같은 길이다.
그 뒤에 그 이름에 쓰기만 하면 함수의 끝에서 옛 값으로 되돌려질 수 있어 틀린 값이 될 수도 있다. 설계와 확인할 꼴 `reviews/runlogs/I-2026-12-19-208/OPEN_ISSUES.md` 8-2, `scope_gen.py`.

## I110. 다른 계약의 호출을 이름이 같은 라이브러리 함수로 따라가 쓰지 않는 칸이 생길 수 있다 (2026-12-19) — 미수정, 기록만

칸 도출이 `x.f(…)` 의 받는 쪽 타입을 모르면 이름이 f 인 라이브러리 함수(using 으로 붙인 것, 라이브러리 안이면 그 라이브러리 자신)를 모두 후보로 본다(`engine_api` 의 candidates). 해석은 이 후보를 쓰지 않으므로 값은 맞고, 칸이 넉넉하게 나오는 쪽이다.
규모(solc AST, 선정 2,653 함수와 닿는 함수, `runlogs/I-2026-12-19-203/ext_scan.py`): 2, 모두 ConfiguratorLogic 의 `pool.initReserve(…)` 이고 자기 자신이라 v20 에서는 경로로 끊긴다. 고친다면 받는 쪽 식의 정적 타입을 해석기와 같은 방법으로 구해 거른다.

## I111. 삼항 안의 `a.push()` 를 참조로 받으면 오류로 멈춘다 (2026-12-19) — 명시적 미지원, 기록만

**사용자가 v21 에서 뺌(2026-12-20, "우선 네개만 고치는 방햐으로 가자.", DECISIONS D2-53).** I117 과 같은 자리.

`P storage r = c ? ps[1] : ps.push();` 에서 "cannot join branch values" 로 멈춘다. v18 부터 같다. 조용히 틀리지 않는다. `test_ref_choice` 를 만들며 봤다. 데이터셋에 있는지는 세지 않았다(415 파일은 모두 분석된다).

## I112. 닿지 않는 지점의 글이 고르지 않다: msg.data 는 `None`, 다른 칸은 옛 값 — 화면 (2026-12-19) — 미수정, 기록만

**사용자가 v21 에서 뺌(2026-12-20, "우선 네개만 고치는 방햐으로 가자.", DECISIONS D2-53).**

늘 되돌리는 문장 뒤처럼 닿지 않는 지점의 상태에서 다른 칸은 ⊥ 인데 `msg.data` 만 `None` 이다. 값과 판정은 맞고 글만 틀리다. v20 이전부터 같다.
원인: 환경을 도달 불가로 만드는 `Engine._make_bottom` 에 글(심볼)로 된 값의 ⊥ 가 없어 값을 None 으로 둔다. v20 을 만들며 봤고, 범위를 넓히지 않으려고 넣지 않았다.
같은 묶음(검증 세션): 닿지 않는 지점의 글이 고르지 않다. 늘 되돌리는 문장이 값을 변수에 담는 꼴(`L storage c = ls[10];`, `L memory m = ls[10];`, `uint256 c = ls[10].a;`)이면 그 뒤의 지점에서 담은 변수만 ⊥ 이고 다른 칸은 옛 값으로 남는다. 닿지 않는다는 판정은 "하나라도 ⊥" 이라 맞다. memory 로 복사하는 꼴은 v19 도 같고, 참조를 잡는 꼴은 v19 가 되돌림 자체를 놓쳤다.
확인(검증 세션): 잡는 꼴 6 × 감싸는 꼴 9 와 modifier, 부른 함수까지 58 가지에서, 담은 변수가 블록과 함께 사라진 뒤에도 정상 종료 판정이 모두 맞다.

## I113. 모양이 같은 칸이 여럿이면 넣은 열쇠를 모두 첫 칸의 것으로 본다 — 기록과 화면의 표시 (2026-12-20) — 미수정, 실험 뒤에 고침

**사용자가 v21 에서 뺌(2026-12-20, "우선 네개만 고치는 방햐으로 가자.", DECISIONS D2-53).** 설계 `OPEN_ISSUES.md` 11.

증상 1(기록): 값을 준 칸이 `inputs.blank` 에 빈칸으로 적힌다. v20 전체 기록(post20)에서 blank 1,564 가운데 216 쯤(검증 세션이 셈). 거꾸로 케이스의 unfilled 에 있는데 준 칸으로 적힌 것이 37 칸(12 함수 안쪽, 검증 세션이 셈)이다. 그 가운데 15 칸은 정말 빈 칸이고(`SpaceMonkey.deliver` 의 `_rOwned[sender]` 에 `_rOwned[_excluded[0..2]]` 가 적힘), 22 칸은 앞의 몇 원소만 채운 칸이다.
증상 2(화면): `numCheckpoints[srcRep]` 과 `numCheckpoints[dstRep]` 이 있을 때 (+) 로 열쇠 하나를 더하면 두 칸 아래에 같은 줄이 나온다. 묶음 제목의 "입력 N" 도 두 번 센다. 한쪽에서 온 열쇠가 다른 쪽 아래에서는 "원본 코드의 인덱스와 다릅니다" 라는 글을 단다.
원인: `EngineSession.match_slot` 은 열쇠의 index 자리를 지운 모양이 같은 **첫** 칸을 돌려준다. 어느 칸에서 온 열쇠인지는 보지 않는다. `measure/common.py` 의 `slots_of` 가 그 칸을 주인으로 적는다. 화면의 `slotTemplate.matchesTemplate` 은 모양이 같은 칸 **모두**에 참이라 겹쳐 나온다.
영향: 표시뿐이다. 값은 준 열쇠의 자리에 놓인다. 엔진의 입력 거부 판정은 돌려받은 칸에서 값의 종류, 폭, 부호, enum 멤버만 쓰고, 모양이 같은 칸끼리는 이것이 같다. 칸마다 다를 수 있는 성질(변수 방식, 지역변수 index)은 열쇠가 그 칸의 것과 똑같을 때만 본다. 진단의 줄 번호는 칸에 줄이 없어 늘 0 이다.
함께 볼 것: (가) 생성기 `_fill_array` 는 원소 열쇠로 `match_slot` 을 부르고 `value_for` 가 돌려받은 칸의 이름으로 경계 계획의 값을 고른다. 배열 전체 칸과 모양이 같은 원소 칸이 함께 있을 때만 닿는다. 닿아도 고르는 값이 달라질 뿐 자리는 맞다. 그런 자리가 있는 함수는 많아야 48(full 3, partial 17, unsupported 28, 검증 세션이 셈)이고, 값이 실제로 달라지는 수는 세지 않았다. 값은 엔진과 실제 실행에 같게 들어가 비교의 맞고 틀림에는 영향이 없다. 고치면 입력이 바뀌어 케이스와 기록을 다시 떠야 하므로 실험 전에는 고치지 않는다. (나) 화면의 같은 글이, 엔진이 알려 준 진입 시점 열쇠(`u[_msgSender()]` 의 `u[msg.sender]`)에도 붙는다. `differentSelector` 가 `entryKey` 가 아니라 소스의 열쇠와 견주기 때문이다.
고칠 방향: 주인을 정하는 순서를 한 곳에 둔다. 열쇠가 똑같은 칸, `entryKey` 가 똑같은 칸, 반복 머리(`loopIndex`)를 펼치면 나오는 칸, 그래도 여럿이면 후보 모두. 기록과 화면이 같은 규칙을 쓴다. 원소만 일부 받은 칸을 준 칸이나 빈칸과 따로 적는 것도 그때 함께 정한다. 고친 뒤 화면을 띄워 확인한다.

## I115. 삼항식이 조건으로 갈래의 값을 좁히지 않는다 (2026-12-20, 검증 세션 발견) — 값은 맞고 넓다, 미수정, 설계 있음

**사용자가 v21 에서 뺌(2026-12-20, "우선 네개만 고치는 방햐으로 가자.", DECISIONS D2-53).** 조각 `tern`.
조각은 `reviews/runlogs/I-2026-12-19-212/mk_v21.py`.

`a < b ? a : b` 에서 a = [1, 9], b = [0, 4] 면 실제 [0, 4] 인데 두 갈래를 좁히지 않고 합친다. `Math.min` 처럼 흔한 꼴이다. if 문은 좁힌다. storage·memory 참조를 고르는 삼항식도 같다.
규모(AST 의 상한, 닿는 함수까지): 조건의 이름이 갈래에도 있는 삼항식이 있는 선정 함수 352(자기 본문 83). 프로세스 안에서 바꿔 끼운 안으로 600 에서 꼭 맞음 362 → 557, 새로 놓친 것 0(`tern_probe.py`). 설계 `OPEN_ISSUES.md` 5.

## I116. 나머지·비트·거듭제곱이 필요보다 넓다 (2026-12-20, 나머지는 검증 세션 발견) — 값은 맞고 넓다, 미수정, 설계 있음

**사용자가 v21 에서 뺌(2026-12-20, "우선 네개만 고치는 방햐으로 가자.", DECISIONS D2-53).** 조각 `iv`, `pow`.
조각은 `reviews/runlogs/I-2026-12-19-212/mk_v21.py`.

`[8, 12] % [18, 22]` 는 [8, 12] 인데 [0, 12] 다. 나누는 수가 범위이면 늘 0 부터로 둔다. 같은 꼴: 부호 있는 `&`·`|`·`^` 는 값 하나끼리가 아니면 모름, 부호 없는 `&`·`|`·`^` 는 한쪽 끝이 헐겁고, `**` 는 넘는 실행이 되돌리는데도 모름이다.
4 비트의 모든 구간 쌍으로 연산 20 가지를 견줬다(`interval_all.py`): 놓친 값 0, 넓은 쌍의 수와 고친 안은 `OPEN_ISSUES.md` 6. 규모(AST 의 상한): `%` 54 함수쯤(상수로 나눔 45, 아님 9), `**` 73, 비트 연산은 상수와의 `&` 가 143 으로 가장 많다.

## I117. 인자 없는 `push()` 가 돌려주는 참조를 쓰면 오류로 멈춘다: `ps.push().n = 1` (2026-12-20) — 미수정, 기록

**사용자가 v21 에서 뺌(2026-12-20, "우선 네개만 고치는 방햐으로 가자.", DECISIONS D2-53).** 설계만.

자리가 하나로 정해져도 멈춘다("호출이 storage 위치를 반환하지 않았다"). 조용히 틀리지 않는다. 일부러 정한 규칙이 아니라 push 의 자리가 늘 값 없음(None)을 내는 탓이다(`Evaluation` 의 "Solidity push 는 값 반환 X" — 인자 없는 push() 에는 맞지 않는다). I111(삼항 안의 push())과 I88 에 남은 것(`nest[i].push() = 5`)도 같은 자리다.
규모: 소스 글자로 `push()` 바로 뒤에 필드·칸·대입이 오는 줄 0. 시험 `test_merge_push.py` 의 160 꼴이 모두 이 오류다. 고칠 크기 `OPEN_ISSUES.md` 3-0.

---

## I122. 지역 struct 를 거친 외부 호출의 반환값 칸이 빠진다 (2026-12-22, 검증 세션 발견) — 미수정, v23 에서 고침

재현: 검증 세션이 slot 규칙(1층)만 보고 짠 프로그램과 지금 칸 도출을 2,653 함수에서 견주어 7 함수를 찾았다(850 에는 없음, paper/STRUCTURE_V3_PENDING 24 의 "구현의 결함 하나"). 꼴: 지역 memory struct 에 담은 값의 멤버를 받는 쪽으로 하는 인터페이스 호출(`vars.token.balanceOf(a)` 처럼 멤버가 인터페이스 타입인 경우로 본다). 반환값을 읽는데 IReturn 칸이 없어 값이 ⊤ 이고 케이스에 빈칸 행도 없다.
원인(코드로 본 판단, 7 함수를 직접 보고 확인해야 함): 받는 쪽 타입을 정하는 `engine_api._derive_debug_slots` 의 `iface_of`(2384)가, 받는 쪽에 메서드 호출이 없으면 `_parse_label` 로 뿌리를 찾고 함수의 `related_variables` 에서 뿌리의 typeInfo 를 꺼내 `_type_at` 으로 멤버를 따라간다. 지역 memory struct 의 멤버 타입을 이 길로 찾지 못하면 None 이 되어 IReturn 지점이 아니다. 받는 쪽에 메서드 호출이 있을 때만 `evaluator._static_type_of` 를 쓴다.
고침 자리: `iface_of` 가 모든 받는 쪽에 `evaluator._static_type_of(recv, env)` 로 타입을 구한다(evaluation/SLOT_START_NAME_DESIGN.md 11 절 3). 사본 시험 때 7 함수 확인 스크립트(출력은 수와 까닭만)를 검증 세션에 넘긴다.
같은 뿌리: 칸 도출의 받는 쪽 타입 판정이 해석기의 정적 타입 판정과 두 길로 나뉘어 있다(해석은 `_ireturn_iface` 가 `_static_type_of` 를 쓴다 — Evaluation 469). 고친 뒤 두 판정이 같은 함수를 쓰게 한다.

## I123. 들어가지 않는 호출(재귀·본문 없음·함수 변수)이 돌려준 storage 참조를 묶으면 해석이 멈춘다 (2026-12-23, 칸 덮기 감사 재정의 중 확인) — 미수정, 기록

재현(사본 IQDebug_w23, `IQDebug_w23_aux/skipped_ref_check.py`, 출력 `skipped_ref_out.txt`): storage 참조를 돌려주는 내부 함수를 해석기가 들어가지 않는 세 꼴로 부른다 — (1) 재귀(`rec(k, d - 1)` 이 돌려준 참조), (2) 본문 없음(abstract 의 `getS(k)`), (3) 함수 변수(`fp(k)`). 세 꼴 모두 그 참조를 지역 storage 변수에 묶는 자리에서 "storage 참조 'p' = `getS(k)`: 호출이 storage 위치를 반환하지 않았다"(`Interpreter/Semantics/Storage.py` 618)로 멈춘다. 조용히 틀리지 않는다 — ⊤ 로 두지도, 진입 칸을 읽지도 않는다.
뿌리: 해석기는 들어가지 않는 호출(C-45, test_skipped_calls)의 반환값을 요약하는데, storage 참조 반환에는 "위치를 모르는 참조" 가 없다. 같은 오류 문구가 I117(인자 없는 `push()` 의 참조)에서도 나오지만 뿌리가 다르다 — 그쪽은 push 의 자리가 늘 값 없음(None)을 내는 탓이다.
케이스 판정: 생성기(`evaluation/Dataset/gen_cases.py` 436–441)는 이 ValueError 를 `engine_check.status = engine_error` 로 잡아 completeness unsupported, 까닭 `engine_error`(DECISIONS 27-17)로 둔다 — Yul(`YulUnsupported`)처럼 전용 예외로 가른 까닭 있는 미지원이 아니다.
칸 덮기 감사(SLOT_COVERAGE_DEFINITION 8-6 의 7): 버려짐이 아니라 해석이 멈추는 자리 — `covered_by_runtime_unsupported`, 까닭 `skipped_call_storage_ref`(검증 세션 2026-12-23).
고치는 길(코어, 사용자 결정 전에는 고치지 않음): 해석기에 "위치를 모르는 참조" 를 두어 읽기는 ⊤, 쓰기는 같은 타입 경로에 ★ 를 약하게 더한다(5층 "들어가지 않는 호출은 쓸 수 있는 이름에 ★" 과 같은 꼴). 또는 이 멈춤을 전용 예외로 바꿔 까닭 있는 미지원으로 둔다. 규모(2,653 AST 정적)는 baseline 세션이 센다 — 수가 나오면 검증 세션이 규모·대안을 붙여 사용자에게 묻는다.
- (2026-12-24) 사용자 결정 DECISIONS 58(검증 세션 전달, "…전용 예외로 해야 하지 않을까 싶긴 한데 2번"): 뒤의 길(전용 예외)을 골랐다. 사본 IQDebug_w23 에 적용 — 세 꼴은 `Utils/Errors.SkippedCallStorageRef(why = recursion · no_body · variable)` 로 멈추고(그 밖의 같은 자리 ValueError 는 그대로), 생성기는 그 예외 타입으로 까닭 `skipped_call_storage_ref` 의 unsupported 로 가른다(engine_error 가 아님). 시험 `temp/test_literal_keys.py` [58]·`temp/test_slot_audit.py` skr·fvr. 본 저장소에는 ⑥ 병합 때 들어간다(LOG_impl I-218 이어서 96·97). 위치를 모르는 참조를 두는 앞의 길은 하지 않는다.

## I124. intent 문장 식 안의 intent 전용 단어 이름을 읽지 못한다 (2026-12-24, 칸 도출 훑기 ③ 이 디버그 값 줄에서 찾음) — 알려진 문제로만 기록

intent·디버그 값 줄은 렉서를 intent 모드로 만들어(`ParserHelpers.new_lexer(src, intent=True)`) `array`·`any`·`not`·`Entry` 등 intent 전용 단어 18 개를 키워드 토큰으로 읽는다. 이름 자리(`intentIdentifier`·`intentMemberName`)는 그 키워드를 이름으로도 받지만, 그 안의 코드 식 규칙(`expression` — 예: `[ … ]` 의 index 식)은 받지 않는다. 그래서 Solidity 이름이 intent 단어와 같으면 식 안에서 쓸 때 문법 오류가 난다(보기: `x[array.length - 1]`).

- 디버그 값 줄(@StateVar·@Param·@GlobalVar·@IReturn 의 칸 이름 구간)은 고쳤다: 렉서가 그 머리 토큰부터 `=` 앞까지를 칸 이름 구간으로 보고 그 안의 intent 단어를 이름(Identifier)으로 읽는다(사용자 결정 2026-12-23 "응 그렇게 하고 intent 쪽은 학위논문 때 고치자", 3 차 묶음 — LOG_impl 이어서 87). 2,653 함수에서 이 꼴의 칸은 Array.remove 의 `array[array.length - 1]` 하나였다(이어서 75·76).
- intent 문장(@During·@Post)의 같은 구멍은 고치지 않는다. 사용자 결정(2026-12-23, 검증 세션 전달): "intent 쪽도 뭐 굳이 싶긴 해 array.length 이런걸로 intent를 달진 않을 것 같긴 해서. 상용화 할 것도 아니고", "응 그렇게 바꿔서 적어줘" — 알려진 문제로만 기록하고, 학위논문 실험에서 실제로 걸리면 그때 고칠지 정한다(고칠 약속 없음).

## I125. v23 칸 도출이 깊은 호출 나무에서 수십 초 걸린다 (2026-12-24, 결함 P 를 닫으며 남은 것) — 설계 변경 없이 둠(사용자 결정)

결함 P(v23 칸 도출의 memo 가 거의 맞지 않아 시간·메모리가 곱으로 커짐, LOG_impl 이어서 76)를 결과를 바꾸지 않는 네 단계(P1–P4, 설계 문서 SLOT_START_NAME_DESIGN 10 절 1-1·1-2·1-3)로 줄이고 닫았다. 사용자 결정(2026-12-24 04:02 이전, 검증 세션 전달): "응 설계 변경 없이 4단계 끝나면 닫자" — 부른 곳마다 따로 걷는 설계를 바꾸는 일(파라미터 자리 요약·깊이 상한 등)은 하지 않는다.

남은 시간(선정 2,653 함수, 사본 v23 P4 판, sweep 시드 0, structure() 의 칸 도출 시간 — LOG_impl 이어서 86): 중앙 0.017 초, 90% 0.189 초, 99% 1.562 초, 최대 28.1 초, 합 362.5 초. 멈춤 0(첫 판에서 메모리 부족으로 멈추던 두 함수가 끝남).

큰 일곱(v23 첫 판 → P4 판, v22 — 함수마다 새 프로세스로 잰 v22 값, 이어서 76):
- Consideration.matchAdvancedOrders: 메모리 부족으로 멈춤 → 28.1 초 (v22 0.47 초)
- Consideration.matchOrders: 135.7 → 24.4 초 (v22 0.54)
- Consideration.fulfillAvailableAdvancedOrders: 146.5 → 21.3 초 (v22 0.63)
- ConsiderationInternal._fulfillAdvancedOrders: 메모리 부족으로 멈춤 → 19.4 초 (v22 0.30)
- ConsiderationInternal._fulfillAvailableOrders: 116.3 → 13.9 초 (v22 재지 않음)
- FlashLoanLogic.executeFlashLoan: 19.5 → 7.8 초 (v22 0.64)
- Pool.flashLoan: 10.9 → 4.6 초 (v22 재지 않음)

까닭: 맥락(callee 가 읽을 수 있는 Γ)이 실제로 다르면 다시 걷는다. memory 구조체를 많이 넘기는 코드(Seaport)는 별칭을 모르는 쓰기가 다른 memory 를 모두 바꿔(설계된 꼴 mem_top) 다시 걷는 맥락이 많다. v22 는 문맥을 가리지 않고 함수마다 몇 번씩만 훑었다.

## I126. 같은 칸을 가리키는 열쇠의 글이 아직 둘로 갈릴 수 있는 꼴 — 16진 숫자 대 문자열·끝 0 바이트·한정 상수 이름 (2026-12-24, DECISIONS 57 뒤 남은 것) — 기록만

DECISIONS 57(사용자 "문자열은 고치자")은 문자열 리터럴 열쇠를 풀어낸 바이트 값의 정규 글(`Utils/StringLit`: 큰따옴표, 0x20–0x7E 는 그대로, `"`·`\` 는 앞에 `\`, 나머지 바이트는 `\xNN`)로 맞췄다. 따옴표 종류·escape·이어 붙인 조각·`unicode`/`hex` 접두가 달라도 칸 이름과 해석기의 칸 찾기가 같다. 초기식이 문자열 리터럴인 상수 이름(상속 줄의 상태 상수와 파일 수준 상수, 맨 이름 `P` 만)도 그 정규 글로 바꾼다 — `a[P]`(P = 'P')와 `a["P"]` 가 칸 하나다. 시험 `temp/test_literal_keys.py` [57 A–D](A 는 forge 실측, D 는 칸 이름을 그대로 입력 줄로 다시 넣는 되읽기).

남은 꼴(정규 글로 맞추지 않는다 — 같은 칸인데 칸 이름이 다를 수 있다):
- 16진 숫자 대 문자열: bytesN 열쇠 mapping 에서 `m[0x6100…00]`(숫자)과 `m["a"]`(문자열)은 같은 bytes32 값이지만 글이 다르다.
- 끝 0 바이트: bytesN 열쇠에서 `"a"` 와 `"a\x00"` 은 같은 bytes32 값이지만 정규 글은 적힌 바이트를 그대로 두어 다르다.
- 한정 상수 이름: `Lib.POOL`·`C.POOL` 처럼 이름 앞에 라이브러리·컨트랙트가 붙은 상수는 리터럴로 바꾸지 않는다(StartFlow 는 맨 이름 식별자만 상수 표 `const_literal` 에서 찾는다, 사본 `Analyzer/StartFlow.py` 401–404·`engine_api.py` 5034–5047). 초기식이 리터럴이 아닌 상수(`bytes32("P")` 등)도 그대로 이름이다.

규모(선정 2,653 함수, 사본 v23 의 57·58 적용 판 sweep `IQDebug_w23_aux/sweep3/out_f57`, 셈 `IQDebug_w23_aux/sweep3/count_samecell.py`, 출력 `samecell_f57.txt`): 같은 함수에서 열쇠 하나만 다르고 나머지 경로가 같은 칸 짝 가운데 값이 같다고 확정되는 짝(둘 다 리터럴이고 bytes32 값이 같음) 0, 한쪽이 리터럴이고 다른 쪽이 상수 이름(대문자 이름·`Lib.NAME`)인 후보 짝 0. 셈 스크립트는 가짜 행으로 확정 2·후보 1 을 잡는 것을 확인했다(이어서 97).
셈의 한계: sweep 행에는 읽는 칸만 있다. 한 함수 안에서 한쪽 글로 쓰고 다른 글로 읽는 꼴은 칸이 하나만 생겨 이 셈에 잡히지 않는다.
처리: 검증 세션 67 절("0 이면 KNOWN_ISSUES 에 적고 둡니다")에 따라 기록만 한다. 실험 데이터에서 이 꼴이 나오면 그때 다시 본다.

## I128. 자유 함수(파일 수준 function)와 파일 수준 `using … for … global` 은 분석이 명시적으로 멈춘다 (2026-12-24, 검증 77 절 같은 뿌리 물음에서 확인) — 명시적 미지원, 실험 뒤 고침(사용자 결정)

지금 동작: 소스에 자유 함수(`function addOne(uint256 v) pure returns (uint256) { … }` 처럼 컨트랙트 밖의 함수)나 파일 수준 `using L for T global;` 이 있으면 줄 문맥 판정(`Analyzer/ContractAnalyzer.py` — 감싸는 컨트랙트를 찾지 못함)에서 `ValueError: Contract context not found` 로 멈추고, 파일 전체의 분석이 `IncrementalSurgeryError` 로 반영되지 않는다. 조용히 넘어가거나 틀린 칸을 내지 않는다. 시험 `temp/test_file_level.py` [멈춤] 두 줄(사본 v23, LOG_impl I-218 이어서 116)이 이 동작을 고정한다.

데이터셋: 선정 415 파일 폐포의 정규화 소스(norm_sources 2,387 파일)에 자유 함수 0, 파일 수준 using global 0 — 구현 세션 셈(이어서 116)과 검증 세션의 따로 센 수(VERIFY_I 78 절)가 같다. 실험 결과에는 영향이 없다.

고칠 자리와 규모(이어서 116 의 2 (나)(다), 코드 읽기):
- 자유 함수: 줄 문맥(컨트랙트 문맥을 요구하는 자리 17 곳), 자유 함수를 담을 자리(합성 컨테이너)와 CFG, 맨 이름 호출의 대상 풀기(engine_api `candidates`·`Analyzer/IndexDeps.dispatch_overloads`·해석기 쪽 호출 풀기), 의존 단위(`Dependencies/registry.py` 가 파일 수준 struct 를 싣는 꼴로 자유 함수도). 어림 반나절–1 일 + 시험. 코어(visitor·Interpreter)를 건드린다.
- 파일 수준 using global: 줄 문맥 풀기, 전역 using 표에 싣고 그 타입을 쓰는 모든 컨트랙트의 using 찾기에 더함(using 표를 읽는 곳: `Utils/CFG.py` 37·`ContractAnalyzer` 13·`engine_api` 4·`Evaluation` 3·`Engine` 2·`IndexDeps` 2·`registry` 2). `using {f} for T` 꼴은 자유 함수 지원에 기댄다. 어림 2–3 시간 + 시험. 코어 포함.
- 주의: 파일 수준 using 을 고칠 때 `ContractAnalyzer.process_using_directive` 의 "컨트랙트 밖 using 은 무시" 갈래(`if not contract_cfg: return`)를 함께 고친다. 줄 문맥만 풀면 그 갈래에 닿아 using 이 조용히 버려진다.

처리: 사용자 결정(2026-12-24 15:13 뒤, 검증 세션 전달 — VERIFY_I 79 절) "1. 실험 뒤에 고치는 걸로 하자" — 물음 "이 두 가지를 실험 뒤에 고치는 것으로 정해도 될까요?"(지금 고치기 = 코어 승인·반나절–1 일 + 2–3 시간, 실험 뒤 고치기 = 지금은 명시적 미지원으로 적고 실험 뒤 화면 작업과 함께). 지금은 명시적 미지원으로 두고 실험 뒤 고친다.

## I129. 컨테이너를 고르는 삼항이 접근 사슬의 바탕이고 그 뒤에 상태를 바꾸는 호출이 오면 해석기가 조건을 호출 뒤의 값으로 센다 (2026-12-25, 구현 세션 RMW 행렬에서 발견, 검증 §138–§141 의 C1) — 데이터셋에 없는 한계(사용자 결정), 학위논문에서 고침

꼴: `a = (n > 5 ? m : mv)[inc()]` (inc 는 `n += 1` 하고 0 을 돌려주는 내부 함수, n = 5). Solidity 는 바탕을 먼저 셈한다 — n = 5 라 mv 를 고르고 그 뒤 inc 를 실행해 a = mv[0] = 2(forge, `temp/rmw/rmw_evm.json` 의 f_tbm_tb). 해석기는 a = 1 — 조건을 inc 뒤의 n = 6 으로 세어 m 을 고른다. 입력 칸(`m[0]`·`mv[0]`·`n`)은 맞고 바탕 컨테이너 칸은 없다(v23 칸 도출, StartFlow 는 바탕을 먼저 셈한다).

원인(코드 읽기, 구현 세션·검증 세션이 따로 같은 결론): `Interpreter/Semantics/CallOnce.py` 의 순서 표는 IndexAccess 를 (바탕, 열쇠) 차례로 세지만, 문장 안의 호출을 먼저 실행할 때 바탕의 값을 떠 두는 `_hold` 가 삼항의 조건 값을 떠 두지 않는다. 바탕인 삼항은 호출이 없어 미리 실행하는 대상(active)이 아니고, role "place" 로 만나면 `_PATH` 가 아니라 아무것도 떠 두지 않으며, role "value" 여도 고른 것이 컨테이너(mapping·struct·배열)면 `Held(None)` 만 둔다. 그래서 마지막 평가(`Semantics/Evaluation.py` 의 moved 조회)가 조건을 바뀐 상태로 다시 센다.

같은 뿌리의 꼴: 컨테이너를 고르는 삼항이 접근 사슬(`[…]`·`.멤버`)의 바탕이고, 같은 문장에서 그 뒤에 조건이 읽는 상태를 바꾸는 호출이 오는 모든 꼴 — 예 `(c ? sm[n] : sm[1]).w[inc()]`. 같은 자리의 쓰기 식(`(n > 5 ? sm[n] : sm[1]).w[n++]`)은 해석이 `SideEffectUnsupported` 로 명시적으로 멈추므로 조용히 틀리지 않는다(f_tbs_tb). 값 타입 바탕(`mm[n][inc()]`)은 떠 둔 값을 써서 맞다.

데이터셋: 괄호로 싼 삼항이 접근 사슬의 바탕인 꼴 `( … ? … : … )[` · `( … ? … : … ).` 은 deps 소스 2,387 파일(고유 775)에 0 건 — 검증 세션 스캔 `evaluation/reviews/runlogs/V-2026-12-25-1/tern_base/scan_tern_base.py`(d2e91fda3713, 주석·문자열을 지우고 괄호 짝을 맞춰 셈, 자체 시험 `selftest.out` 2 건 잡음), 결과 `out_dataset.txt`(d2ecd9ee84b0). 실험 결과에는 영향이 없다.

시험: `temp/test_rmw_slots.py` 의 f_tbm_tb 출구 a 는 지금 값 1 을 "알려진 한계 C1" 기대값으로 둔다(`KNOWN_C1`, 주석에 forge 값 2). 고치면 이 단언이 뒤집혀 드러난다(test_message_calls 와 같은 방식). 칸·바탕 컨테이너 칸 없음·f_tbs_tb 의 멈춤 단언은 forge 기준 그대로다.

고치는 길(코어, 학위논문 때): `_hold` 가 삼항 바탕을 만나면 조건 값(또는 고른 갈래)을 떠 두고, 마지막 평가가 그 갈래를 쓰게 한다.

처리: 사용자 결정(2026-12-25 23:32:28 이전, 검증 세션 전달 — VERIFY_I 141 절) "데이터셋에 없으니 한계로 두고 학위논문에서 고치자". 코어(CallOnce)는 건드리지 않는다.

## I130. 후보가 여럿인 storage 참조를 통한 delete·객체 찾기에서 해석이 일반 ValueError 로 멈춘다 (2026-12-26, 검증 세션이 random_cmp 의 "앞과 같음" 오류 4 를 풀어 봄 — VERIFY_I §180) — 데이터셋에 없는 한계(v23 케이스 0), 학위논문에서 고침

지금 동작: `Interpreter/Semantics/Update.py` 222 행. `update_left_var` 가 왼쪽 식에서 후보 위치(`RefChoiceContext` — `split_choice`, `Storage.py` 1441)를 만나고 값이 없을 때(rVal is None — 객체만 찾는 `resolve_lhs_expr`, 1288–1298) `ValueError("…: 후보가 여럿인 storage 참조를 통한 delete·객체 찾기는 지원하지 않는다")` 를 낸다. 값을 쓰는 대입(rVal 있음)은 후보마다 쓰고 합친다(같은 갈래 바로 아래). 전용 미지원 예외(`Utils/Errors` 의 SkippedCallStorageRef·YulUnsupported 꼴)가 아니라 일반 ValueError 라 SLOT_RULES 10 절(명시적 멈춤)에 없고, 하네스·생성기는 engine_error 로 센다.

꼴: 후보가 둘 이상인 storage 참조(`S storage s = c ? a[i] : b[j];` 또는 갈래마다 다시 묶음)를 통해
- `delete s.x;`·`delete s;` (`handle_delete` 가 `resolve_lhs_expr` 로 객체를 찾는다),
- bytes 의 `push`·`pop`(`Evaluation.py` 2641–2650 이 `resolve_lhs_expr(expr.base)` — 배열 push·pop 은 `Storage.py` 1155 근처가 후보마다 나눠 처리하므로 해당 없음),
- 그 밖에 `resolve_lhs_expr` 로 객체를 찾는 자리(디버그 입력 패치 `Update.py` 1536 근처는 입력 키라 후보 위치가 오지 않는다 — 코드로 읽음, 확인 못함).
random_cmp 의 넷: hk2001 13·37, hk2002 18, hk3 15(`{ls[..] | ls[..]}.xs` 꼴의 delete). v21(LOG_impl 이어서 5768 행 근처)부터 같은 4 다.

같은 뿌리: 후보가 여럿인 참조의 "값 없는 쓰기"(객체를 찾아 호출자가 직접 바꿈)를 후보마다 나누는 갈래가 없다. 값 있는 쓰기(`Update.py` 223–233)와 배열 push·pop(`Storage.py` 1150–1158)은 후보마다 사본 환경에 적용하고 합치는 갈래가 있다.

고치는 길(코어 — 고치지 않음): handle_delete·bytes push/pop 이 후보마다 환경 사본에서 객체를 찾아 바꾸고 `_merge_by_mode(…, "join")` 으로 합친다(값 있는 쓰기와 같은 꼴). 또는 전용 미지원 예외로 바꿔 10 절에 올린다.

데이터셋: 이 문구가 나온 선정 함수 0·케이스 0 — baseline 세션 셈(LOG_baseline B-2026-12-15-441, `runlogs/B-2026-12-15-441/count_i130.py` 5f45e72044d5, 출력 count_i130.out 06bc4b635d9a). v23 케이스(baselines/full_v23/cases, 2,653)의 engine_check 는 ok 2,393·yul_unsupported 259·diagnostic_error 1(다른 글)·engine_error 0 이고, full_v23 폴더 전체 grep 도 0 파일. 한계: 함수마다 기준 입력 한 벌만 해석한 결과라 v24 케이스에서 다시 센다. 처리: 데이터셋에 없는 한계(사용자 방침 2026-12-25 — 논문은 "구현 오류가 있을 수 있음" 한 문장, 학위논문에서 고침). 위 요약 6 절에 올림.

## I133. 함수 타입 지역이 같은 이름의 컨트랙트 함수를 가리면 칸 도출만 그 함수에 들어간다 (2026-12-25, B-388 정정 중 확인) — 미수정, 남는 칸(건전)

`function(uint256) internal view returns (uint256) h = k2; r = h(x);` 에서 해석기는 env 의 함수 타입 `h` 로 함수 변수 호출(요약, Evaluation)을 하고,
칸 도출은 이름으로 컨트랙트 함수 `h` 를 찾아(engine_api `candidates` — 지역 이름을 보지 않음) 그 본문을 걷는다. 그래서 해석이 읽지 않는 칸 `m[x]` 가
남는다(탐침 `IQDebug_w23_aux/pending/fnvar/probe_fv_main.txt`, `m[x]`=7 을 넣어도 r = ⊤). 건전하다(남는 칸). 안: 이름 호출에서 그 자리에 보이는
선언(`_vis`·`_scoped_env`)의 그 이름이 함수 타입이면 함수 변수 호출로 본다. forge 기대값 `pending/fnvar/forge_fv` 3/3.

## I135. 상태 글에 프로세스마다 다른 `symbolic_new_<id()>` 가 나간다 (2026-12-25, runVd 견줌에서) — 값은 같음, 기록만

`bytes memory buffer = new bytes(n)` 꼴의 상태 글에 파이썬 객체 id 가 그대로 들어가 같은 입력도 프로세스마다 글이 다르다(Strings.toHexString 등). 값·칸은 같다.
견줄 때는 이름 꼴로 지운다(shift_count v4e, test_determinism 정규화 — I-2026-12-14-127 의 (s) 꼴).

## I136. 넘치는 `<<` 와 unchecked 산술의 감기를 모름(⊤)으로 두고, 감기는 상수식의 칸 이름은 접지 않는다 (2026-12-25) — 한계(사용자 결정 "3번은 한계로 두자", DECISIONS D2 절 69)

해석기(Domain/Interval)는 넘치는 시프트·unchecked 의 넘치는 덧셈·곱셈을 감은 값이 아니라 ⊤ 로 둔다(I87 과 같은 뿌리). 칸 이름 접기(Utils/ConstFold)는 감기는 결과를
접지 않아 `uint8 t = 255; unchecked { t += 1; } g[t]` 의 칸 이름이 `g[255 + 1]` 이다(실제로 읽는 칸 g[0], 해석은 g 전체 — 넣은 값이 결과에 닿지 않는 칸, SLOT_RULES 11.1 (가)).
수치(runVe, LOG_impl 이어서 154): 넘치는 `<<` 가 닿는 evaluate 함수 19·자리 18, 감아도 evaluate 결과가 바뀌는 함수 0, analyze 상수 1(SafeMathInt `MIN_INT256 = int256(1) << 255`),
감기 이름 꼴의 데이터셋 함수 0. 까닭: 구간 하나로는 경계에 걸친 감기를 담을 수 없고, 값 하나·통째 넘침만 감는 것은 구현하지 않는다. 고칠 안은
`IQDebug_w23_aux/probe_wrap/FIX_PLAN.md`(해석기 감기와 이름 접기를 함께).

## I140. 대상 함수 자신의 storage 참조 파라미터를 쓰는 함수는 해석하지 않는다 (2026-12-26) — 지원 범위 밖(사용자 결정, DECISIONS 27-73)

사용자 결정(2026-12-26, "응 그렇게 미지원으로 하고 회귀에 같이 넣자"): 대상 함수 자신의 storage 참조 파라미터를 거치는 접근(읽기·쓰기·다른 함수에 넘기기)이 하나라도 있으면 입력과 상관없이 해석 전에 멈춘다(`StorageParamUnbound`).
그 참조가 가리키는 상태변수는 소스만으로 정해지지 않는다(같은 함수가 여러 자리에서 불림). 라이브러리 대상도 같다(27-20). 쓰지 않는 storage 파라미터와 대상이 부른 함수의 storage 파라미터(인자로 묶임)는 지원한다.
생성기는 unsupported 사유 `storage_param_unbound` 로 센다. 어디든 가리킬 수 있음(may-alias)으로 해석하는 길은 학위논문(27-20 과 함께). 규모(DECISIONS 27-72 의 셈 — 엔진 없이 AST, 선정 2,653 함수, runlogs/B-2026-12-15-449/count_sparam.py): 이 파라미터에 접근이 있는 함수는 라이브러리 안 107·밖 7 이다. 라이브러리 안 107 은 v23 에서 이미 unsupported 이고, 새로 unsupported 가 되는 것은 4 함수다. 850 묶음 안은 0 이다.
확인: `temp/test_storage_param_unbound.py`, `temp/test_param_dyn_array.py` 「P7」·「P8」, `temp/test_zero_init.py` t1–t4. 설계·규칙: SLOT_RULES 7.5, DEBUG_SLOTS 7, SEMANTICS_LOCATIONS 3.2.

## 해결됨

### I139. 조건 모으기가 `#k` 칸 키가 든 조건 글을 식으로 다시 읽다 구문 오류가 나고, 부르는 자리가 그것을 삼켜 조건이 빠진다 (2026-12-26, 구현 세션이 w24 sweep 비교에서 발견) — ✅ 2026-12-26 해결(v24, engine_api 22ea7f706835 → 7aa5e293dccc — engine_api 는 엔진 지문 밖이라 지문은 그대로)

증상: v24 사본 sweep 에서 앞 판(본 폴더 v23)에 있던 조건 원자 44 개(40 함수)가 `entry_conditions()` 에서 말없이 빠졌다.
뿌리: 조건 옮기기(`_v23_cond`, DECISIONS 55)가 Γ 로 옮긴 조건 글의 조회 자리표시를 칸 키로 바꾼 뒤(StartFlow.untok) 그 글을 `parse_expression_text` 로 다시 읽었다. 같은 글의 이름 없는 조회가 둘 이상이면 칸 키가 `<글>#k`(IRETURN_WHOLE_DESIGN 2.3·2.4)라 렉서가 `#` 를 읽지 못해 GrammarGapError → ValueError 가 났고, `collect_conditions` 를 부르는 자리의 `except Exception: pass` 가 그것을 삼켜 그 노드의 조건이 통째로 빠졌다. 본 폴더 v23 엔진은 같은 노드에서 옛 번역(gamma 없음)을 써서 이 예외가 0 이다 — v23 케이스는 영향 없음.
확인: 조건 모으기에 닿은 예외를 2,653 함수에서 셈(sys.settrace) — v24 44(모두 parse_expression_text, `_v23_cond` 를 부르는 줄), v23 0, 빠진 조건 44 = 예외 44(LOG_impl 이어서 196).
**고친 것(검증 승인 2026-12-26, LOG_impl 이어서 196·197).** 바뀐 파일은 `engine_api.py` 하나(코어 아님). (1) 조회 자리표시(이름 있는 자리·없는 자리 모두)를 칸 키 글로 다시 읽지 않는다 — 내부 잎 식별자로 파싱한 뒤 대상 틀의 이름 표로 칸 키에 옮겨, 원자 라벨·gamma·text 가 칸 키와 글자까지 같다(IRETURN_WHOLE_DESIGN 2.3-3 구현 메모). (2) 부르는 자리는 예외를 삼키지 않고 `EngineSession.entry_condition_errors()` 에 `[{fn, line, kind, depth, exc, msg}]` 로 남긴다 — 빈 목록이어야 한다(생성기 쪽 뜻은 CASE_SCHEMA (8)). (3) 칸 도출 출구 불변식이 조건 기록의 모든 필드를 보고, 그 도출에서 쓴 잎 이름이 남아도 멈춘다.
확인: `temp/test_cond_site_keys.py`(고치기 전 원자 빠짐 재현, 고친 뒤 41 단언 통과 — 같은 글 두 자리 `#1`·`#2`, 이름 있는 자리와 섞임, 선택자 칸, 펼친 칸, 받는 쪽 형변환, 잎 이름이 소스 이름과 겹치는 꼴, 되돌리기를 끈 누출). v24 2,653 함수 — 예외 0·기록 0·칸 같음·원자 19,560 → 19,604(빠졌던 44 모두 돌아옴)·그 밖의 차이는 19 함수 글의 쉼표 뒤 빈칸(칸 키 글 꼴)뿐(이어서 197). 저장된 5,553 함수 놓침 0·넓어짐 0(이어서 198).

### I127. 이름 없는 외부 반환값 지점에는 입력 칸이 없다 — 설계 3 절 3 의 (+) 상수 항목을 만들지 않음 (2026-12-24) — 한계(사용자 결정) → ✅ 2026-12-27 해결(v24 적용, 엔진 지문 6c6fa0ab9902 → 9ba6f6bb117c)

설계(SLOT_START_NAME_DESIGN 3 절 3)는 이름 없는 외부 반환값 지점(받는 쪽·인자 가운데 시작 식 하나로 적을 수 없는 자리가 있는 호출, 틀 `oracle.getPrice(<?>)`)에도 사용자가 상수만 넣은 항목(`oracle.getPrice(0xA1)`)을 더해, 실행 때 그 자리의 값이 항목의 상수와 같으면 그 값을 쓰게 했다(구체 키 칸 I33 과 같은 규칙). v23 구현은 그 항목을 만들지 않는다. 이름 없는 지점은 화면에 `DebugSlot(kind="IReturn", unnamed=True, key=틀)` 로만 보이고 입력 칸이 없다. 실행은 그 지점의 반환값을 모름(⊤)으로 둔다. 이름 없는 칸에 값을 넣으면 오류(Diagnostic)로 거부한다(LOG_impl I-218 이어서 101).

사용자 결정(2026-12-24, 검증 세션 전달 — VERIFY_I 74·75 절): "응 그렇게 숫자랑 까닭 적고 한계로 하자". 처리: 한계. 설계 메모는 `IQDebug_w23_aux/PLUS_ITEM_DESIGN.md` 에 남긴다(구현하지 않음 — 7 절에 검증 조건 셋).

규모(선정 2,653 함수, 사본 v23 의 A 묶음 판 sweep `IQDebug_w23_aux/sweep3/out_A`, 셈 `IQDebug_w23_aux/sweep3/count_unnamed.py`, 출력 `sweep3/unnamed_A.txt` — 엔진 없이 sweep 행만 읽음):
- 이름 없는 IReturn 칸이 있는 함수 139 / 2,653.
- 이름 없는 IReturn 칸 391 / 모든 IReturn 칸 1,528.
- 호출 자리로 세면(함수마다 호출 글로 묶고 그 글의 자리 수 ireturnSites 를 더함 — 칸이 글로 묶이는 방식에 덜 기댐): 이름 없는 자리 322 / 모든 IReturn 자리 1,167(호출 글로는 280 / 1,106).
- 까닭(이름 없는 자리/꼴, 칸 수 — 칸 하나에 까닭이 여럿이면 각각 셈, 합 445): 받는 쪽이 ★(시작 식으로 적을 수 없는 값) 180, 첫 인자가 ★ 126, 반복마다 바뀜(받는 쪽 43·인자 46) 89, 시작 식이 둘 이상(받는 쪽 41·인자 9) 50. 까닭별 함수 수는 받는 쪽 ★ 90, 첫 인자 ★ 46, 반복(받는 쪽 25·첫 인자 25 등), 둘 이상(받는 쪽 23 등).
- 섞인 호출 글(같은 칸에 다른 틀) 0.

이 수는 ⑥ 의 마지막 엔진으로 다시 센다(DECISIONS 65 와 같은 뜻). (라) 넓힘(내부 함수가 돌려준 memory 를 따라감)과 파일 수준 struct·enum 고침(LOG_impl I-218 이어서 114)은 ★ 를 이름으로 바꾸기만 하므로 이름 없는 호출 자리 수는 늘지 않는 쪽이다. 그러나 이름 없는 칸 수는 늘 수도 있다 — 칸은 호출 글로 묶이므로, 한 틀의 자리 가운데 일부가 이름(인자 등)을 더 얻으면 이름 없는 칸 하나가 둘로 갈린다(FlashLoanLogic.executeFlashLoan 의 balanceOf 꼴, 이어서 113). 그래서 칸 수와 호출 자리 수를 함께 낸다.

**고친 것(v24, 사용자 결정 2026-12-26 "응 모두 제안한대로", VERIFY_I §162).** 이름 없는 지점도 소스 자리마다 `글#k` 칸이 값을 받는다. 입력 거부를 지웠다. 바뀐 파일은 `Analyzer/StartFlow.py`·`engine_api.py`(코어 아님). 확인: `temp/test_ireturn_whole.py` T5–T8, `test_unnamed_expand`. 규모는 w24 sweep 비교의 ②(새 `#k` 칸 수 — LOG_impl 이어서 195: IReturn 이름 없음 301 → 0)로 다시 셌다.

### I134. 가리는 선언의 초기화식이 바깥 이름이 아니라 새 바인딩을 읽었다 — ✅ 2026-12-25(사용자 결정 "응 그렇게 고치고…") (DECISIONS D2 절 70)
해석기 `_interpret_var_decl` 이 새 바인딩을 먼저 넣어 enum 은 첫 멤버(`St st = st;` → A, forge C), 튜플 선언 `(uint a, uint b) = (b, a)` 는 (0, 0)(forge (2, 1)),
storage 는 명시 멈춤이었다(값 타입은 ⊤). 이제 초기화식을 새 바인딩 전에 한 번 계산하고(storage 는 바깥 환경에서 bind_ref), 튜플 선언은 가리는 이름이 있으면
숨은 임시(`a<1E>tupN`)로 받은 뒤 이름마다 가리는 선언으로 옮긴다(오른쪽은 한 번). 칸 도출(StartFlow)은 가림 뿌리의 범위를 문장 뒤부터로 옮겼다.
숨은 임시는 화면에 나가지 않는다(대상 상태 글은 0x1E 이름을 빼고, callee 상태 글도 `<1E>tup` 을 뺀다 — 고치기 전엔 callee 화면에 `?` 이름으로 보였다).
초기식 안의 상태를 바꾸는 호출은 한 번(forge 대조). 회귀: `temp/test_shadow_init.py`(SH.sol 13 꼴, forge `IQDebug_w23_aux/pending/shadow_init/forge_sh` 3/3).
데이터셋: 칸 표에서 VestingVault.addGrantAndDelegate 의 `_delegatee` 칸이 새로 생김(A4). random_cmp 묶음에는 가리는 선언이 0 이라 이 고침을 지나지 않는다(solc 2519 셈, 그물 12/12).

### I132. 상태 깃발 뒤에 강하게 쓴 자리도 ★ 를 받았다 — ✅ 2026-12-25 (DECISIONS D2 절 68)
Γ 깃발(`all_state_top`)이 그 뒤의 강한 쓰기에도 read 에서 ★ 를 붙였다. Γ `fresh`·`hcount` 로 고치고 memo(_pkey·_apply)에 넣었다. 회귀: `temp/test_havoc_fresh.py`,
`test_startflow_determinism` [C].

### I131. Yul 대입·let 을 해석하지 않는 Yul 로 보아 상태 전체에 ★ 를 더했다 — ✅ 2026-12-25 (DECISIONS 27-69)
`x := e`·`let x := e` 가 `_is_yul` 에 걸려 havoc 였다(SLOT_RULES 2.10 과 어긋남 — PoolConfigurator initialize 의 modifier `isConstructor()` 안 extcodesize).
이제 안쪽만 지나간다. 회귀: `temp/test_yul_cast.py`.

### I138. 값 자리의 형변환·단항 안에 호출이 있으면 칸 이름이 ★ 였다 — ✅ 2026-12-25 (merge7 초안 번호 I130 — 본 폴더 I130 은 다른 주제, merge9/KNOWN_ISSUES_NUMBERING.md)
StartFlow `ex` 에 형변환·단항 갈래가 없어 일반 갈래가 ★ 를 냈다(PoolConfigurator `IACLManager aclManager = IACLManager(_addressesProvider.getACLManager())` →
`<?>.isPoolAdmin(msg.sender)` 등 55 함수). 회귀: `temp/test_yul_cast.py`.

### I137. 입력 열쇠의 멤버 이름·문자열 리터럴 글을 이름으로 셌다 — ✅ 2026-12-25 (merge7 초안 번호 I129 — 본 폴더 I129 는 다른 주제)
engine_api `_idents_in` 이 `.` 뒤 멤버를 이름으로 세어 멤버가 지역과 같으면 진입 시점 키를 거부했다(c16 Consideration.validate `_nonces[orders[0].parameters.offerer]`,
Vesting `entryIdsByRecipient[entry.recipient][0..2]`). `_name_spans` 하나로 모았다(숫자에 붙은 글자·문자열 리터럴 안·멤버는 이름 아님) — `_idents_in`·`_rename_all`·
위치 index 검사가 같이 쓴다. intent 진입 값(`bal[cfg.owner]`)도 칸이 생긴다. 회귀: `temp/test_member_key_names.py`.

### I120. 같은 함수를 다시 부르면 이름 있는 반환 변수가 0 이 아니라 앞 호출의 값에서 시작한다 — unsound (2026-12-20, baseline 세션 발견, 검증 세션이 엔진으로 확인) — ✅ 2026-12-21 해결(v22 적용, 엔진 지문 fa6316e1b52a → dc51da0146be)

`function f(uint256 x) internal returns (uint256 r) { if (x > 5) { r = x; } }` 를 `a = f(10); b = f(1);` 로 부르면 b 는 실제로 0 인데 엔진은 앞 호출의 값을 쓴다. 앞 호출이 늘 되돌리면 다음 호출도 되돌린다고 본다. 첫 커밋부터 있었다.
뿌리: 호출의 결과를 모든 호출이 같이 쓰는 그래프(`return_vars`)에 적고, 그 객체가 시작 값(`related_variables`)과 같은 것이다(`Engine._sync_named_return_vars`).
확인: `reviews/runlogs/V-2026-12-19-2/ret_twice.py` 19 꼴 가운데 11 이 틀림. 부른 함수 안의 값을 견준 것에서 틀린 답 6(함수 1, LOG_baseline B-2026-12-15-248). 설계 `reviews/runlogs/I-2026-12-20-213/DESIGN_RETVARS.md`.
같은 고침으로 없어진 것 둘(검증 세션이 확인, `V-2026-12-19-2/ret_reeval.py`): 화면에서 입력을 바꿔 다시 해석하면 의존성 라이브러리의 함수에 앞 해석의 값이 남는다. 이름 있는 **calldata** 배열 반환은 한 번만 불러도 길이가 0 으로 나온다(데이터셋 소스에 0).

**고친 것(v22, 사용자 승인 2026-12-20 "응 제안한대로 해줘", DECISIONS D2-54).** 그래프의 `return_vars` 는 이름과 타입의 선언으로만 쓰고, 호출의 결과는 이번 호출의 출구에서 꺼낸다(`Engine._named_return_values`). 바뀐 파일은 `Interpreter/Engine.py` 와 `Analyzer/RecordManager.py` 둘.
확인(기대값 forge): 3,118 꼴에서 놓침 456 → 0, 놓치지 않던 꼴이 넓어진 것 0(`temp/test_return_reset.py`). 같이 쓰는 그래프의 필드는 노드에 원래 적는 결과 칸(시험에 까닭과 함께 나열)을 빼고 모두 해석 앞뒤로 같다(`temp/test_cfg_shared.py`). 저장된 5,553 함수에서 달라진 것 0. 그 5,553 함수에는 이름 있는 반환의 도우미를 두 번 부르는 꼴이 없어서 전에는 잡지 못했다.
값이 달라질 수 있는 선정 함수는 많아야 263(이름 있는 반환을 가진 함수에 닿는 것, `reviews/runlogs/I-2026-12-20-214/retvar_ast.py`).

### I6. 여러 줄 문장 안의 라인 주석이 뒤를 삼킨다 — 에디터 경로 — ✅ 2026-12-20 해결(v21 적용, 엔진 지문 b4fae2ac9727 → fa6316e1b52a)

**사용자가 v21 에서 고치기로 함, 2026-12-20(D2-53).**

**증상.** 슬라이서가 줄을 공백으로 잇는데 `//` 를 지우지 않아 `g(n, // first` ⏎ `1, 2);` 가 `function(⊤)` 이 된다. 예외가
없다. 데이터셋 경로는 `normalize_source` 가 주석을 비워 해당 없다. **에디터 입력만** 남는다.

solc 컴파일 게이트로는 막을 수 없다. 이 소스는 합법이기 때문이다. `engine_api.Diagnostic` 주석에 따르면 solc
게이트는 구현됐다가 꺼진 것이 아니라 **보류**된 상태고 코드가 없다.

**더 넓은 증상 (2026-11-16 관찰).** 여러 줄 문장만이 아니다. 문장 **뒤에 붙은** 줄 주석도 같다. `total = 2; // c` 는
줄이 `;` 로 끝나지 않아 다음 줄들과 합쳐져, `total = 2; // c } g(1, 2);` 한 레코드(9–12행)가 됐다 — 닫는 `}` 와
다음 문장까지 삼켰다. 에디터 입력에서는 흔한 형태다. 미수정.

**다시 확인 (2026-12-20, v20, `reviews/runlogs/I-2026-12-19-208/comment_probe.py` 18 꼴).** **틀린 값이 나온다**: `out = 2; // c` 다음 줄의 `out = out + 1;` 이 조용히
사라져 실제 3 이 2 로 나온다. `require(c); // c` 뒤와, 주석 안에 `;` 가 있는 꼴도 같다(셋). 열은 오류로 멈춘다: 여러 줄 `/* */`, `if (c) { // c`, `} // c`, `else { // c`, 함수 머리·상태변수·마지막 문장 뒤의
주석 등. 실험 함수는 주석을 지운 소스라 0 이다. 고칠 방향: 소스를 자르기 전에 주석을 같은 길이의 빈칸으로 바꾼다(`evaluation/Dataset/normalize_source.py` 의 `blank_comments` 와 같은 일). 사용자에게 미루겠다고 물은 기록은 없다.

**고친 것(v21).** `Dependencies/main.py` 의 `blank_comments` 가 소스를 자르기 전에 주석을 같은 길이의 빈칸으로 바꾼다. 줄과 칸이 그대로라 줄 번호가 지켜진다. 글(문자열) 안의 `//` 는 두고, 줄 전체가 옛 어노테이션이면 남긴다.
확인: 18 꼴 가운데 맞는 것 5 → 18. 시험 `temp/test_comments.py`(879 곳, 어긋남 0). 데이터셋 소스 2,387 은 글자까지 같아 실험 값은 바뀌지 않는다.

### I108. `_` 가 modifier 의 반복문 안에 있으면 본문에 설 수 있는 것으로 나온다 (2026-12-19) — ✅ 2026-12-20 해결(v21 적용, 엔진 지문 b4fae2ac9727 → fa6316e1b52a)

**사용자가 v21 에서 고치기로 함, 2026-12-20(D2-53). 뿌리: `_` 자리의 지점을 만들 때 반복문 본문 표시를 물려주지 않는다. 그래서 본문만이 아니라 반복문 안에서 `_` **뒤에 오는 문장**에도 표시가 없다(2026-12-20 코드로 봄).**

`modifier m() { for (…) { _; } }` 를 붙인 함수의 본문은 반복문의 본문인데 노드에 `loop_body` 꼬리표가 없다. 걸어서는 갈 수 없지만 breakpoint 는 걸리고, OPERATION_RULES 2.1(4)와 3 절 끝의 규칙과 어긋난다. 검증 세션이 찾았다(`runlogs/V-2026-12-19-2/mod_loop_body.py`). 전부터 있던 것이다.
규모: 데이터셋의 modifier 180 개에 0(검증 세션). 이번 판에는 넣지 않는다.

**고친 것(v21).** `_` 자리의 지점이 반복문 본문 표시를 물려받고(`DynamicCFGBuilder`), 펼칠 때 그때까지의 본문과 안쪽 modifier 에도 표시한다(`Engine._compose_modifiers`). 확인: 9 꼴 가운데 틀린 것 6 → 0(`temp/test_modifier_loop.py`).
남은 것: 해석하기 **전에는** modifier 가 펼쳐지지 않아 그 본문의 줄에 breakpoint 를 걸 수 있다(맨 위 4 절).

### I114. `&&` 의 왼쪽에 호출이 있고 오른쪽이 늘 되돌리면 식 전체를 되돌림으로 본다 — unsound (2026-12-20) — ✅ 2026-12-20 해결(v21 적용, 엔진 지문 b4fae2ac9727 → fa6316e1b52a)

**사용자가 v21 에서 고치기로 함, 2026-12-20(D2-53).**

`bool r = id(a) < b && b - a > 0;` (a 는 5–7, b 는 2–3)은 실제로 왼쪽이 거짓이라 오른쪽을 계산하지 않고 r = false 로 끝나는데, 엔진은 늘 되돌린다고 한다. 오른쪽에 호출이 있으면 맞고, 왼쪽에 호출이 없어도 맞다. `||` 는 맞다.
뿌리: `Evaluation._short_circuit` 이 포기하면(왼쪽에 호출, 왼쪽이나 오른쪽의 값이 bool 구간이 아님) 옛 길로 가고, 그 길은 오른쪽에 호출이 있을 때만 단락을 지킨다(`_guarded_right`). 나머지는 오른쪽의 ⊥ 가 식 전체의 ⊥ 가 된다. C-42 를 고칠 때 "호출이 있는 오른쪽" 만 보았다.
규모: 실험 함수 0 으로 본다. 2,653 과 닿는 함수의 AST 에서 이 꼴이 될 수 있는 것은 LedgerUtils.isConsistent 하나이고 그 왼쪽의 호출은 `type(uint8).max` 라 엔진은 호출로 보지 않는다. 검증 세션이 글로 따로 훑은 것(`&&` 687)도 같다. 엔진으로 돌려 확인하지는 않았다.
재현과 시험 `reviews/runlogs/I-2026-12-19-208/andor_gen.py`(기대값 forge): 1,024 꼴 가운데 놓침 44. 설계 같은 폴더의 `OPEN_ISSUES.md` 1-1.

**고친 것(v21).** `&&`·`||` 를 계산하는 길을 `Evaluation._short_circuit` 하나로 모았다. 왼쪽을 한 번만 계산하고, 왼쪽에서 멈추는 실행과 오른쪽까지 가는 실행을 나눠 합친다. 오른쪽이 ⊥ 이면 멈춘 실행만 남는다. 왼쪽에 호출이 있으면 조건으로 값을 좁히지 않는다(값은 맞고 넓을 수 있다).
확인(기대값 forge): 3,876 꼴에서 놓침 116 → 0, 꼴마다 견주어 넓어진 것 0(`temp/test_short_circuit.py`). 저장된 5,553 함수에서 달라진 것 0.

### I119. 부르지 않는 `a.call{value: 1};` 을 거부하는 글이 틀리다 (2026-12-20) — ✅ 2026-12-20 해결(v21 적용, 엔진 지문 b4fae2ac9727 → fa6316e1b52a)

호출 옵션만 있고 괄호가 없는 식을 "한 줄 블록" 이라고 알렸다. 이제 "호출 옵션(`{value: …}`)만 있고 부르지 않는 식" 이라고 한다. 거부하는 것은 그대로다(해석하지 않는다). 이 글은 전부터 거부하던 소스에서만 나온다.

### I92. 일곱째 단계부터 부른 함수가 읽는 것에 입력 칸이 없다 (2026-12-19) — ✅ 2026-12-19 해결(v20 적용, 엔진 지문 8060df0ef92a → b4fae2ac9727)

칸 도출이 부른 함수로 여섯 단계까지만 들어가고(`engine_api.py` 3560 `depth > 6`) 넘으면 표시 없이 멈춘다. 해석에는 깊이의 상한이 없다(D-18). 검증 세션이 찾았다(재현 `runlogs/V-2026-12-19-2/deep.py`).
원인: 넘긴 식이 자라는 재귀(`f(x)` 안의 `f(x + 1)`)가 끝나지 않는 것을 막는 숫자였다. 고칠 때는 해석과 같은 규칙(경로에 같은 함수가 다시 나오면 멈춤)을 쓴다. 생성기의 `EXT_DEPTH = 6` 도 같이.
규모: 선정 2,653 함수에서 한도에 걸린 것 13, 달라진 칸 0(검증 세션의 전수 조사). 설계 `runlogs/I-2026-12-19-195/DESIGN_SLOTS.md` 1절.

### I93. 호출 옵션 `{value: …}` 안의 식, 옵션이 붙은 호출, 식만 있는 문장을 칸 도출이 훑지 않는다 (2026-12-19) — ✅ 2026-12-19 해결(v20 적용, 엔진 지문 8060df0ef92a → b4fae2ac9727)

`a.call{value: balances[a]}("")` 의 `balances[a]`, `paused && _ping(a);` 의 `_ping` 이 읽는 것에 칸이 없다. 해석은 들어간다(`runlogs/I-2026-12-19-195/interp.out`). 대상 함수에서는 본문 글자 규칙이 전체 칸이라도 남기지만 불린 함수에서는 흔적이 없다. 옵션 붙은 view 호출은 `token.balanceOf()(a)` 라는 넣을 수 없는 칸이 된다.
`this.f{value: v}(x)` 에서 v18 은 해석도 오류로 멈췄다(I81). v19 는 해석이 들어가고 칸만 없다.
원인: 자식 식을 꺼내는 목록이 여러 벌이고, 칸 도출의 목록에 옵션(`options`)과 문장 종류 `expression` 이 빠져 있다. 고칠 때는 표 하나를 함께 쓰고 문법 파일에서 갈래를 읽는 시험을 붙인다.
규모(solc AST, 선정 2,653 함수와 닿는 함수, `opt_scan.py`): 옵션 안에서 저장 원소를 읽는 것 3(모두 ETH 전송이라 실험 밖), 옵션 안에서 함수를 부르는 것 0, 옵션 붙은 자기 호출 0, 옵션 붙은 view 호출 0, 식만 있는 문장이 함수를 부르는 것 0. 설계 같은 파일 2절.

### I94. 입력 칸의 키에서 괄호가 빠져 다른 칸을 가리킨다 (2026-12-19) — ✅ 2026-12-19 해결(v20 적용, 엔진 지문 8060df0ef92a → b4fae2ac9727)

`m[(a + b) * c]` 의 칸이 `m[a + b * c]` 로 나온다. 지역변수나 파라미터를 거쳐 만들어져도 같다(`g(a + b, c)` 의 `m[x * y]`). 넣은 값이 프로그램이 읽는 칸에 닿지 않고, 다른 두 접근이 한 칸으로 합쳐진다. `~(a + b)` 는 피연산자가 사라진다. 해석 결과는 실제 값을 포함한다(읽는 칸이 모름으로 남을 뿐).
원인: 키를 글로 옮기는 `lab` 이 괄호를 벗기고 우선순위를 따지지 않는다. 재현 `runlogs/I-2026-12-19-195/paren.py`.
규모: 2,653 케이스의 칸 이름에서 키 안의 연산이 둘 이상인 것 0(검증 세션 확인). 설계 같은 파일 3절.

### I97. 반복문 조건의 호출이 호출 목록에서 빠질 때가 있다 (2026-12-19) — ✅ 2026-12-19 해결(v20 적용, 엔진 지문 8060df0ef92a → b4fae2ac9727)

본문에 한 번도 들어가지 않거나 본문을 돌아도 값이 그대로인 반복문에서, 조건에 든 호출과 그 안의 되돌린 자리가 기록되지 않는다. 값은 맞다. 검증 세션이 찾았다(`runlogs/V-2026-12-19-2/loop_cond_call.py`).
확인(v20 후보): `test_loop_cond_calls` 18, 무작위 반복문 291 함수(`rand_loops.py`, 앞 판과 견줌): 호출 기록이 늘어난 함수 47, 줄거나 바뀐 것 0, 되돌림 판정이 바로잡힌 것 1. 기록이 새로 생긴 조건 마디 10 곳에서, 조건의 함수가 처음 읽어 생긴 모름 칸 하나가 그 마디의 출력 목록에서 빠진다. 다른 값과 마디는 같다.
원인: 조건 앞의 합류 노드가 한 번도 계산되지 않아 출력이 비고, 좁히기가 그 빈 출력으로 조건 노드의 입력을 덮어, 기록할 목록(입력이 있는 노드)에서 빠진다. 합류 노드의 출력을 시작할 때 채우면 된다(조각 `runlogs/I-2026-12-19-199/mk_b.py` 1, 사본에만 있다).
규모: 조건에 함수 호출이 든 반복문이 자기 본문에 있는 선정 함수 7, 첫 실험에서 실제로 빠진 것은 0(2026-12-19 정정, 검증 세션 — 처음에 셋으로 알린 BSB_Staking… 의 getRewardsLeft 는 입력에서 `ended` 가 참이라 반복문 쪽에 올 수 없다. baseline 이 조건 지점 499 를 모두 확인). 설계 같은 파일.

### I98. modifier 의 인자에 든 식을 칸 도출이 훑지 않는다 (2026-12-19) — ✅ 2026-12-19 해결(v20 적용, 엔진 지문 8060df0ef92a → b4fae2ac9727)

`only(ownerOf(id))` 의 `owners[id]`, `over(cap)` 의 `cap` 에 칸이 없다. 인자를 파라미터에 묶기만 하고 인자 식은 훑지 않는다(`engine_api` modifiers_of). 해석은 인자를 계산하고 그 안의 함수로 들어간다. 문법 갈래로 만든 시험(`test_slot_walk`)이 찾았다. 재현 `runlogs/I-2026-12-19-198/mod_args.py`.
규모(solc AST, 선정 2,653 함수와 닿는 함수, `mod_scan.py`): 인자가 함수를 부르는 것 23(`onlyRole(getRoleAdmin(role))` 18, `_msgSender()` 를 넘기는 것 5), 상태를 바로 읽는 것 0. 첫 실험: 18 은 이미 partial, 넷은 `msg.sender` 가 채워져 있어 full 이 맞고, 하나는 실험 밖이다(검증 세션, `runlogs/V-2026-12-19-2/mod23.py`). 틀린 판정은 없고 빈칸의 목록에 하나가 덜 적혔다. 고치면 18 함수의 칸이 늘어난다.

### I99. 식만 있는 문장 `~x;` `-y;` `!b;` 를 엔진이 거부한다 (2026-12-19) — ✅ 2026-12-19 해결(v20 적용, 엔진 지문 8060df0ef92a → b4fae2ac9727)

solc 는 받는다(효과가 없다는 경고뿐). 엔진은 분석에서 "Unsupported prefix operator" 오류로 멈춘다. 조용히 틀리지 않는다. 재현 `runlogs/I-2026-12-19-198/prefix_stmt.py`. 데이터셋의 415 파일은 모두 분석되므로 해당이 없다.
원인: 문법은 받는다. visitor(`visitInteractiveExpressionStatement`)가 앞에 붙는 연산자를 모두 `++`·`--`·`delete` 의 처리로 보낸다. 그 셋이 아니면 "값만 있는 문장"으로 보내면 된다(코어, 조각 `runlogs/I-2026-12-19-199/mk_b.py` 2).
이름 하나뿐인 문장(`x;`)도 노드가 없는데, 계산할 것이 없으므로 값은 맞다.
solc 는 값만 있는 문장 57 꼴을 모두 받는다(`value_stmts.py`). v20 후보로 확인: 어긋남 10 → 3. 남은 것은 `uint256;` 과 `a.call{value: 1};`(둘 다 명시적 오류, 앞 판과 같음), 그리고 스크립트의 기대값이 틀린 `b && gb();`(b 를 모르므로 [0,7] 이 맞다).

### I100. 문장 `payable(f());` 에서 f 가 바꾸는 상태가 조용히 사라진다 — 틀린 값 (2026-12-19) — ✅ 2026-12-19 해결(v20 적용, 엔진 지문 8060df0ef92a → b4fae2ac9727)

앞 판에서 `payable(ga());` 뒤의 값이 [0,0] 으로 틀리는 것을 확인했고, v20 후보는 실제 값 [7,7] 이다(`value_stmts.py`). `ContractAnalyzer.process_payable_function_call` 이 이 문장에 노드를 만들지 않는다("효과 없는 변환식" 이라고 보았다). 안에 함수 호출이 있으면 그 호출이 실행되지 않은 것이 되고, 알림도 없다. I99 의 거부와 달리 값이 틀린다.
고치는 법: 값만 있는 문장으로 보낸다(조각 `runlogs/I-2026-12-19-199/mk_b.py` 2). 규모: `payable(f());` 만 있는 문장은 정규화 소스 전체에서 0(검증 세션).

### I101. 호출이 돌려준 storage 참조나 삼항식을 storage 인자로 바로 넘기면 쓴 값이 조용히 사라진다 — unsound (v18 이전부터, 2026-12-19) — ✅ 2026-12-19 해결(v20 적용, 엔진 지문 8060df0ef92a → b4fae2ac9727)

`take(pick(0), 5); out = ls[0].q;` 의 실제 값은 5 인데 2 다. `take(c ? ls[0] : ls[1], 5)` 도 같다. 이름을 거치면(`L storage r = pick(0); take(r, 5);`) 맞다. 재현 `runlogs/I-2026-12-19-200/callarg.py`.
원인: 인자의 글이 경로(이름, 멤버, index)일 때만 위치를 넘기고 나머지는 값의 사본을 넘긴다(`Engine._invoke_callee`). 사본에 쓴 것은 남지 않는다.
고친 법: 같은 경우에도 위치로 묶는다. 조각 하나라 D5 와 따로 뗄 수 있다. 데이터셋에는 `VestingVault.changeUnvestedMultiplier` 하나이고 그 참조는 assembly 로 만들어져 해석이 미지원으로 멈춘다.

### I104. modifier 가 붙은 함수에서 반복문 안의 return 이 머리의 끝나는 길에서 빠진다 (2026-12-19) — ✅ 2026-12-19 해결(v20 적용, 엔진 지문 8060df0ef92a → b4fae2ac9727)

머리에 return 의 길이 보이지 않고 Step Forward 로 갈 수 없다. 늘 return 하는 반복문이면 "늘 되돌려진다" 로 잘못 안내한다. 값과 종료는 맞다. 재현 `runlogs/V-2026-12-19-2/loop_ret_full.py`(검증 세션).
원인: 끝나는 길로 RETURN 과 ERROR 로 가는 것만 모으는데, modifier 를 펼치면 return 의 간선이 `_` 뒤의 지점이나 함수의 끝으로 바뀐다. I62 에 "남는 것(화면)" 으로만 적혀 있었다. 고친 법: 이 반복문 밖으로 나가는 return 을 모두 모은다(조각 1).
규모: 꼴이 있는 선정 함수 1(MixOracle.unregisterEthUsdOracle)이고 assembly 때문에 미지원으로 끝나 영향 0.

### I105. 값이 모름 그대로인 채 바뀐 칸을 기록이 "건드리지 않음" 으로 적는다 (2026-12-19) — ✅ 2026-12-19 해결(v20 적용, 엔진 지문 8060df0ef92a → b4fae2ac9727)

본문 없는 함수·재귀·함수 타입 변수 호출이 모름으로 만든 배열과 mapping, 통째로 대입한 배열(v18 부터), 지운 뒤 키가 바뀐 mapping(v19 부터)이 해당한다. 값은 틀리지 않고 표시만 거짓이다. 재현 `runlogs/B-2026-12-15-209/keymove2.py`.
원인: 기록이 빈 요약을 "건드리지 않음" 으로 읽는데, 모름에 무엇을 해도 모름이라 바뀐 뒤에도 요약이 비어 있다. 고친 법: 건드렸는가를 값과 따로 든다(조각 2). 첫 실험의 값 비교는 이 표시가 붙은 칸을 건너뛰므로 보고한 수에는 영향이 없다(검증 세션).

### I107. 길이 밖의 index 로 참조를 묶기만 하면 되돌림을 놓친다 (2026-12-19) — ✅ 2026-12-19 해결(v20 적용, 엔진 지문 8060df0ef92a → b4fae2ac9727)

`P storage r = ps[9];` 는 실제로 되돌려지는데 정상으로 이어진다. I90 과 I61 의 "남는 것" 이었다. 고친 법: 묶을 때 index 의 최솟값이 길이의 최댓값 이상이면 도달 불가로 한다(조각 4). 길이를 모르면 최댓값이 2^256-1 이라 걸리지 않는다. 후보가 여럿이면 길이 밖인 후보만 빼고, 모두 빠질 때만 도달 불가다(첫 조각은 한 후보 때문에 정상인 실행까지 도달 불가로 만들어 같은 날 다시 짰다, 시험 `test_ref_choice` 430 꼴). 늘 되돌리는 함수를 삼항 안에서 불러 참조를 받는 꼴(`c ? bad() : ps[0]`)은 지금 판에서 오류로 멈췄는데 함께 풀린다.
남는 것: 길이를 모르는 배열의 index 2^256-1 을 읽거나 쓰는 자리는 되돌림을 놓친다(넓은 쪽, 예전부터). 시험 `test_out_of_range`(860 꼴, 기대값 forge. 그 가운데 46 이 이 넓은 꼴이다).
닿지 않는 배열의 길이(⊥): 길이 밖의 칸을 묶으면 그 안의 배열은 길이가 ⊥ 이다. 길이를 읽는 자리가 ⊥ 를 다루지 않아 후보 bc6fe07d2191 에서 `nest[5][0] = 1;` 이 TypeError 로 멈췄다(저장된 5,553 함수 가운데 21, 적용 전에 찾음). 이제 ⊥ 길이는 "어느 index 도 안에 있지 않다"로 읽는다. 화면과 기록에는 `[None,None]` 대신 ⊥ 로 적고, 측정의 ⊤ 표시(`common.env_tops`)에는 ⊥ 인 칸을 예전처럼 넣지 않는다.

### I75. bool 칸이 잘못된 글을 거부하지 않는다 (2026-12-18) — ✅ 2026-12-19 해결(v20 적용, 엔진 지문 8060df0ef92a → b4fae2ac9727)

**증상.** bool 칸의 입력이 `true`·`false`·`any` 가 아닌 글이면(예: 파이썬 `True` 를 그대로 넘긴 스크립트) 오류를 내지 않고 글자로 저장한다. 상태에 `[1,1]` 대신 `True` 가 보인다.
**원인.** `engine_api._debug_value_text` 가 bool 값을 검사 없이 넘기고, 입력 문법이 그 글을 enum 멤버 이름으로 읽는다. 정수와 주소 칸은 잘못된 글을 거부한다.
**범위.** 화면과 입력 생성기는 `"true"`·`"false"`·`"any"` 만 보내므로 걸리지 않는다. 첫 실험 기록과 무관하다. `"true"` 는 `[1,1]` 로 저장된다(검증 세션이 다시 돌려 확인, LOG_impl I-2026-12-18-185).

### I96. `unchecked { … }` 마다 줄도 글도 없는 지점에 커서가 선다 — 화면 (2026-12-19) — ✅ 2026-12-19 해결(v20 적용, 엔진 지문 8060df0ef92a → b4fae2ac9727)

Step 을 한 번 헛누르고, 화면에는 "함수 끝" 이라고 나온다. 검증 세션이 찾았다(`runlogs/V-2026-12-19-2/stmt_nav.out`). 블록의 시작을 나타내는 빈 노드에 줄도 꼬리표도 없는데, 화면은 꼬리표가 있는 것만 거른다. 노드를 만드는 자리를 모두 보았고 새는 것은 이것뿐이다.
영향: 값은 맞다. RQ1 의 설 수 있는 지점 수(`landable_live`)와 간선 수(`nav_edges`)가 블록마다 하나씩 많다. 선정 2,653 함수 가운데 128 함수, 135 블록(소스 글, 자기 본문의 반복문 밖). 줄로 세는 것과 들어갈 수 있는 호출의 수에는 영향이 없다. 저장된 기록에서 다시 세면 된다. 설계 `runlogs/I-2026-12-19-196/DESIGN_NAV.md`.

### I102. 배열의 칸을 잡은 뒤 같은 문장의 다른 호출이 그 배열을 줄이면 틀린 값이 나온다 — unsound, v19 가 만든 것 (2026-12-19) — ✅ 2026-12-19 해결(D5 적용, 엔진 지문 3cf85d32072e → 8060df0ef92a)

`ls` 의 길이가 2 이고 i 가 0 이나 1 일 때 `take(ls[i], cut()); ls.push(); out = ls[1].q;` 의 실제 값은 0 이나 5 인데 v19 는 [0,0] 이다. v18 에는 없다.
원인: 참조를 묶을 때 "길이를 검사했으니 index 는 지금 길이보다 작다" 로 index 의 범위를 자르는데(D4b), 인자의 자리는 먼저 계산되고 묶는 것은 나머지 인자를 다 실행한 뒤라 이미 줄어든 길이로 잘랐다.
고친 법: 자리를 계산한 뒤에 실행한 것이 그 배열을 바꿨을 수 있으면 길이로 말하지 않는다(`CallOnce.place_moved`). 빠짐없는 조합으로 확인했다: 검증 세션의 480(`V-2026-12-19-2/enum_args.py`), 시험 `test_bound_refs.py` 의 1,044. 데이터셋에 이 꼴은 0(`I-2026-12-19-200/affected2.py`).

### I103. 모르는 코드를 지난 뒤에 묶은 참조로 쓴 값을 잃는다 — 넓은 쪽, v19 가 만든 것 (2026-12-19) — ✅ 2026-12-19 해결(D5 적용, 엔진 지문 3cf85d32072e → 8060df0ef92a)

`hook(i); L storage r = ls[i]; r.p = 7; out = r.p;`(hook 은 본문 없음)에서 v18 은 7, v19 는 모름이다. 첫 전체 기록(post19)에서 Borrowable 의 세 함수로 드러났다(검증 세션).
원인 둘: (가) 묶인 참조가 빠진 칸을 가리킬 수 있는지를 참조마다가 아니라 배열마다 들었다. 모르는 코드가 배열을 줄였을 수 있으면 그 뒤에 새로 묶은 참조까지 그렇다고 보았다. (나) 빠졌을 수도 있는 칸에는 늘 옛 값과 합쳐 썼다.
고친 법: 배열마다 "마지막으로 짧아졌을 수 있는 때보다 뒤에 길이를 검사하고 묶은 참조" 를 든다. 빠졌을 수도 있는 칸은 길이 안일 때와 밖일 때의 값을 따로 들고 쓸 때 둘 다 바꾼다. 모르는 코드가 바꾼 자리의 기본 칸은 미리 만들지 않는다(건드리지 않은 칸이 기록에 나타나던 것도 없어진다).
같은 뿌리로 함께 고친 둘: (다) 빠졌을 수도 있는 참조를 조건이 좁히면(`if (r.p == 0)`) 좁히기를 통째로 건너뛰었다(repayInternal 의 중간 두 지점). 이제 두 경우의 칸을 각각 좁힌다. (라) `ls[i].p = 7; ls.push(); out = ls[i].p;` 를 입력 없이 돌리면 v18 은 7, v19 는 [0,7] 이었다. 방금 쓴 칸은 길이 안이라 새 원소가 아니므로 칸에 표시를 두고, 배열이 짧아졌을 수 있으면 지운다.
남는 것: index 가 범위이고 칸마다 값이 다르면 합친 값으로 조건을 본다. `ps.pop(); if (r.m == 2 || r.m == 0)` 에서 한 칸은 2, 빠진 칸은 0 이면 [0,2] 라 else 쪽도 남는다.
앞의 시험이 놓친 까닭: 무작위 시험이 놓친 값만 보고 넓어진 것은 보지 않았고, 영향 목록에 본문 없는 함수를 지나는 함수가 빠져 있었다. 이제 둘 다 본다(`rand_hook.py`, `affected2.py`).

I76, I78–I81, I84, I86, I88–I91 은 2026-12-19 본 폴더에 한 번에 적용했다(v19, 엔진 지문 36cb4fcf8b00 → 3cf85d32072e, 사용자 승인 "응 v19 적용하고 전체 기록까지 시작해줘"). 본문의 "엔진은 …" 과 "지금" 은 v18 이다. 적용 기록 runlogs/I-2026-12-19-197, LOG_impl I-2026-12-19-197.

### I76. `try` 의 실패한 길이 성공한 뒤의 상태로 이어진다 — unsound (2026-12-18, 검증 세션 발견) — ✅ 2026-12-19 해결(v19 적용, 조각 A)

**재현.** `runlogs/V-2026-12-17-1/try_this.py`. `s = 1; try this.bad(a) returns (uint256 r) { return r; } catch { return s; }`, `bad` 는 `s = 7; require(a > 10);`.
a = 3 이면 엔진은 revert_only 이고 출구가 ⊥ 다. 실제로는 catch 로 정상 종료하고 s = 1 이다(도달할 수 있는 길을 도달 불가로 낸다). a = [5, 15] 면 출구 s 가 [7,7] 인데 실제는 1 또는 7 이다.
**원인.** 호출은 try 노드의 문장이고, 그 문장을 실행한 **뒤의** 상태 하나를 성공 쪽과 catch 쪽에 똑같이 넘긴다(`Engine._run_worklist` 의 try/catch 갈래, 루프 안은 `_edge_flow_from_node_out`,
합류에서 다시 셈할 때는 `_edge_env_from_pred`). 이 구조는 "외부 호출은 본문을 실행하지 않고 되돌림도 없다" 를 전제로 했는데(`DynamicCFGBuilder.build_try_skeleton` 의 주석 ①), `this.f()` 와
자기 캐스트 `I(address(this)).f()` 는 본문을 실행한다. 그래서 (1) 늘 되돌리면 상태가 ⊥ 라 catch 도 죽고, (2) 되돌릴 수도 있으면 catch 가 성공한 실행의 상태를 본다 — 부른 함수가 쓴 값이 되돌려지지 않는다.
**같은 뿌리.** 본문을 실행하는 모든 try: `try this.f()`, 자기 캐스트, 라이브러리의 public·external 함수(`try L.f()`, Solidity 가 허용). 내부 함수에는 try 를 쓸 수 없다(solc 거부).
`try new C()` 는 입력 단계에서 거부한다(`Dependencies/main.py:99`). 다른 계약을 부르는 꼴은 본문을 실행하지 않으므로 상태가 그대로이고 두 길에 모두 닿는다(`try_ext.py`) — 해당 없음.
**범위.** 데이터셋 소스의 서로 다른 try 문 10 곳은 모두 다른 계약을 부른다(`runlogs/I-2026-12-18-186/try_forms.py`). 선정 함수 가운데 try 에 닿는 34 도 같다(검증 세션 `scan_try.py`). 옛 엔진도 같은 결함이 있다(검증 세션 확인).

### I78. 상태변수를 가린 지역변수가 내부 호출을 지나면 값이 틀린다 — unsound (2026-12-18) — ✅ 2026-12-19 해결(v19 적용, 조각 C1)

**재현.** `runlogs/I-2026-12-18-187/shadow_call.py`, `shadow_call2.py`. `s = 100; if (a > 0) { uint256 s = 7; out = id(1); out = s; }` 는 실제 7 인데 엔진은 [100,100] 이다. 불린 함수가 가려진 상태변수에 쓴 것도 사라진다(실제 55, 엔진 [100,100]).
**원인.** 가려진 상태변수의 보관 이름(`이름␟shadow@…`)을 공유 storage 로 여겨 불린 함수에 그대로 넘기고, 끝날 때 되돌려 부른 쪽의 같은 이름(지역변수)에 되쓴다.
**범위.** 타깃 파일의 함수 3,442 중 글로 어림해 44. 첫 실험의 값이 달라질 수 있다. 설계: DESIGN_V19C.md C1.

### I79. 블록 안의 한 이름만 ⊥ 이면 블록이 닫히며 되살아난다 (2026-12-18) — ✅ 2026-12-19 해결(v19 적용, 조각 C2)

`if (a < 5) { uint256 r = 100 / a; } out = out + 1;` 에서 a = 0 이면 실제는 되돌림인데 출구가 열린다(넓은 쪽). 재현 `runlogs/I-2026-12-18-186/revive.py`. 규모는 검증 세션이 첫 실험 기록에서 잰 대상 함수 1. 설계: DESIGN_V19C.md C2.

### I80. catch 의 파라미터가 함수의 모든 지점에 None 으로 보인다 (2026-12-18) — ✅ 2026-12-19 해결(v19 적용, 조각 C3)

재현 `runlogs/I-2026-12-18-187/n5_probe.py`. 검증 세션이 잰 "None 이 보이는 함수 50" 에는 I78 로 생긴 것도 있다(Comptroller 의 compAccrued). 설계: DESIGN_V19C.md C3.

### I81. 옵션을 붙인 자기 호출 `this.f{gas: …}(…)` 은 오류로 멈춘다 (2026-12-18) — ✅ 2026-12-19 해결(v19 적용, 조각 C4)

조용히 틀리지 않는다("call expression not found in call-site node"). 설계: DESIGN_V19C.md C4.

### I84. 변수에 담기지 않는 값이 ⊥ 이면 되돌림을 놓친다 — return, emit, 외부 호출의 인자, index (2026-12-18) — ✅ 2026-12-19 해결(v19 적용, 조각 C5)

`function f(uint256 a) returns (uint256) { return a - 10; }` 에서 a = 5 면 실제는 늘 되돌림인데 엔진은 normal_only 이고 출구가 열려 있다. `return 10 / (a - 5);`, 불린 함수가 그렇게 끝나는 `return sub(a);` 와 `sub(a);` 도 같다. 값을 변수에 넣는 꼴(`uint256 r = a - 10; return r;`)은 ⊥ 로 맞다.
재현 `runlogs/I-2026-12-18-188/return_bottom.py`. 넓은 쪽의 잘못이다(갈 수 없는 끝을 열어 둠). 원인: 올 수 없음의 판정이 환경의 변수만 본다. 그래서 `emit E(a - 10)`, 외부 호출의 인자, `m[a - 10]`, `arr[a - 10]` 도 같다(`value_bottom.py`). 규모: 반환값이 ⊥ 인 대상 함수 9 는 모두 이미 revert_only(검증 세션 scan_i84.py). 그 밖의 자리는 세지 않았다. 설계: DESIGN_V19C.md C5.
v19 에서 고치면 호출 인자 안의 배열 읽기도 원소 줄을 만든다(값은 모름). v18 의 `uint256 x = values[i];` 와 같은 동작이고 결함이 아니다(`runlogs/I-2026-12-18-187/read_cell.py`).

### I86. 이름 있는 memory 반환값이 0 이 아니라 모름에서 시작한다 (2026-12-19) — ✅ 2026-12-19 해결(v19 적용, 조각 D2)

사용자 승인 2026-12-19 "그렇게 하자."(검증 세션 전달). 설계 `runlogs/I-2026-12-19-190/DESIGN_D.md`, 시험 `test_zero_init`(기대값 forge). 지역변수 선언과 반환이 `Engine.zero_init` 하나를 쓴다. 함께 풀린 것: 이름 있는 storage 배열 반환(`returns (uint256[] storage r)`)은 호출이 오류로 멈추던 것이 된다.

`function f() returns (T memory t) { t.a = t.a + 5; }` 의 t.a 가 [5, 최대] 다(실제 5). 넓은 쪽이고 틀린 값은 아니다.
원인: 0 을 만드는 곳이 둘이다. 지역변수 선언은 `Engine._delete_composite` 와 `_zero_of` 하나로 0 을 만드는데, 반환 변수는 `StaticCFGFactory.make_param_variable` 이 타입마다 따로 만들고 struct 갈래는 `is_return_param` 을 보지 않는다. 예전에 enum(11-27)과 bytesN(12-04)을 하나씩 고친 것과 같은 뿌리다.
같은 뿌리의 다른 꼴(모두 재현): 동적 배열의 길이, 주소·bytesN·enum·struct·배열을 담은 고정 배열, interface 와 contract 타입, 이름 없는 struct 반환이 이름 있는 것과 섞인 꼴, 부른 함수의 반환. 이미 0 인 것: 정수·bool·address·bytesN·enum·정수와 bool 의 고정 배열. string 의 길이는 I85 다.
규모(대상 함수의 글): struct 9, 동적 배열 20, 그 밖의 꼴 0. 부른 함수 안은 세지 않았다.
고친다면: 반환 변수를 만든 뒤 지역변수와 같은 0 만들기를 부른다(storage 참조와 함수 포인터는 그대로). 자리는 한 곳이고 의존성을 다시 빌드해야 한다. 시제품에서 위의 꼴 21 이 모두 실제 값 하나가 됐다. 재현 `runlogs/I-2026-12-19-189/probe3.py`(`fix` 는 시제품).

### I88. 인자 없는 push() 로 늘린 칸이 0 이 아니라 모름이다 (2026-12-19) — ✅ 2026-12-19 해결(v19 적용, 조각 D3)

사용자 승인 2026-12-19 "그렇게 하자."(검증 세션 전달). 설계와 떠 있을 수 있는 참조를 알아내는 법 `runlogs/I-2026-12-19-190/DESIGN_D.md`, 시험 `test_zero_init`(기대값 forge), 가정 DECISIONS D2-49. 떠 있을 수 있는 참조를 찾아 모름으로 두던 방법은 D4b 가 빠진 칸을 직접 계산하면서 걷어 냈다(I90).

`delete arr; arr.push(); out = arr[0];` 이 [0, 최대] 다(실제 0). 배열의 길이를 모르면 값을 준 `push(7)` 도 모름이므로 길이를 아는 경우에만 드러난다.
일부러 둔 근거는 찾지 못했다. push 의 코드(Evaluation)는 인자가 없으면 값을 쓰지 않고 새로 만든 모름 칸을 그대로 두며, 첫 커밋부터 같다. 기록은 오히려 0 이라고 적는다: SLOT_COVERAGE_DEFINITION §2-2 의 6("0 으로 초기화된다"), DECISIONS D2-15(`bytes` 의 push 는 0 바이트). 떠 있는 참조는 pop 과 delete 쪽의 명시적 오류(`Storage.mark_dangling`)로만 다뤘다.
그러나 그냥 0 으로 바꾸면 틀린 값이 생긴다. 참조가 새 길이 밖을 가리키는지 확실하지 않으면 오류가 나지 않는데, 그 참조로 쓴 값이 다음 push() 의 원소로 나타난다. i 가 0 또는 1 일 때 `p = ps[i]; ps.pop(); p.n = 5; ps.push(); out = ps[1].n;` 의 실제는 0 또는 5 이고 지금 엔진은 모름, 0 으로만 바꾼 시제품은 0 이다. 지금의 모름이 우연히 이 경우를 덮고 있다.
고친다면: 새 원소를 0 으로 만들고(안의 mapping 은 그대로 모름), pop 이나 delete 때 길이 밖일 수도 있는 참조가 하나라도 있으면 그 배열의 다음 push() 는 지금처럼 모름으로 둔다. 부른 쪽이 가진 참조까지 보아야 한다.
규모: 데이터셋의 소스 전체에서 push() 문장 3, 대상 함수 2(AniaStake._addStaker, OrderedCallbacksArray._insertCallback). 둘 다 곧바로 그 칸에 쓴다.
같이 본 것: push() 가 돌려주는 참조를 쓰는 꼴은 이 글을 쓸 때 모두 명시적 오류였다. 지금은 배열의 자리가 하나로 정해지면 된다(2026-12-19 고쳐 적음). 남은 것은 `X.push() = 5;` 에서 X 의 자리를 하나로 정하지 못하는 꼴(`nest[i + 1].push() = 5;`, `hs[i].xs.push() = 5;`, 원소 struct 안에 mapping 이 있는 `ms[5].ys.push() = 5;`)이고, 명시적 오류(Update.py 의 "저장 위치가 아니다")다. 검증 세션의 1,388 함수(enum_inner.py)에서 20, 앞 판 8060df0ef92a 도 같다. 415 파일에 `push() =` 꼴은 0.

### I89. 부호 있는 나눗셈, 단항 -, 거듭제곱이 틀린 값을 낸다 — unsound (2026-12-19) — ✅ 2026-12-19 해결(v19 적용, 조각 D1)

사용자 승인 2026-12-19 "그렇게 하자."(검증 세션 전달). 시험 `test_signed_arith`(기대값 forge 와 폭 4 비트 전수). 닿는 함수까지 AST 로 다시 센 규모: 나눗셈 57, 부호 바꾸기 24, 거듭제곱 0(`runlogs/I-2026-12-19-190/affected.json`).

1. 나눗셈: 음수가 섞이면 0 쪽이 아니라 아래로 자른다. `-7 / 2` 가 -4 다(실제 -3). `a / 2 == 0` 에서 a = -1 이면 실제와 반대 갈래만 남는다. 원인: `IntegerInterval.divide` 가 파이썬의 `//` 를 쓴다. `/=` 도 같다. Yul 의 sdiv 는 맞다.
2. 최솟값: `-type(int256).min` 과 `type(int256).min / -1` 이 2^255 로 타입 밖의 값이 된다. checked 면 되돌려야 하는데 이어지고, unchecked 면 실제는 최솟값 그대로다. int8 등 작은 타입도 같다. 원인: `negate` 와 `divide` 가 결과를 타입 범위에 맞추지 않는다.
3. 거듭제곱: 밑이 음수일 수 있으면 사이 값을 놓친다. a 가 [-3, 2] 일 때 `a ** 2` 가 [4, 9] 다(실제는 0 과 1 도 있다). 원인: 끝점만 계산한다.
범위: 폭 4 비트에서 모든 구간 쌍을 실제 계산과 견줬다(`runlogs/I-2026-12-19-189/brute.py`). 실제 값을 놓치는 것은 이 셋뿐이고 부호 있는 나머지 연산과 부호 없는 연산 전부는 0 이다.
규모(글로 센 어림, 빠진 것이 있을 수 있다): 부호 있는 나눗셈이 보이는 대상 함수 10(ABDKMath64x64.div·inv, DateString·DateTimeLibrary 의 _daysToDate, SafeMathInt.div·mul, SignedSafeMath.div, ve._checkpoint), 부호 바꾸기 9(ABDKMath64x64, SafeMathInt.abs), 거듭제곱 0. 입력이 음수가 아니면 1 번은 나타나지 않는다. 첫 실험은 걸리지 않았다(검증 세션이 기록에서 세 연산이 해석된 59 함수의 문장을 모두 봄, 부른 함수 포함, `runlogs/V-2026-12-19-1/hit89.py`). 범위 실험에서는 걸릴 수 있다.
고친다면: 몫의 크기를 구한 뒤 부호를 붙이고, 세 연산 모두 합·곱처럼 checked 면 타입 범위와의 교집합, unchecked 면 감아 돈 값으로 맞춘다. 거듭제곱은 밑의 -1, 0, 1 과 이웃한 지수를 함께 계산한다. 시제품(`runlogs/I-2026-12-19-189/fix_signed.py`)은 같은 전수에서 놓침 0, 타입 밖의 값 0.
실제 값: 검증 세션이 `runlogs/I-2026-12-19-189/signed.py` 의 시험 소스를 forge(solc 0.8.38)로 돌려 확인했다. 예제 20 가운데 13(0–6, 9–14)에서 엔진이 실제 값을 놓치고, 나머지 7 은 실제 값을 담거나 실제가 되돌림이다(`runlogs/V-2026-12-19-1/forge_signed/forge.out`, `signed_engine.txt`). 전수 대조도 따로 짜서 같은 결과를 얻었다(`brute_mine.py`).

### I90. 배열에서 빠진 칸을 가리키는 참조를 쓰거나 읽으면 틀리고, 모르는 index 로 읽은 칸이 옛 값으로 남는다 — unsound (2026-12-19) — ✅ 2026-12-19 해결(v19 적용, 조각 D4b)

사용자 결정 2026-12-19(검증 세션 전달): "지금 고치는건 안돼? 너는 왜 미지원으로 두자고 하는거야?", 실제대로 계산하도록 고치자는 물음에 "응". 설계 `runlogs/I-2026-12-19-191/DESIGN_D4.md`, 구현 `Interpreter/Semantics/Removed.py`, 시험 `test_zero_init`(기대값 forge). 예전의 "미지원: 떠 있는 storage 참조" 오류는 없어졌다.

I88 의 설계를 하며 37 꼴을 forge 와 견주다 찾았다(`runlogs/I-2026-12-19-190/dangle_now.py`, `dangle.out`). 확실하게 떠 있는 참조는 대상 함수 안의 pop 과 delete 에서만 "미지원" 오류로 멈춘다.
- (가) 실제는 이어지는데 되돌림(⊥)으로 본다: 부른 함수가 pop 한 뒤 부른 쪽이 그 참조를 씀이나 읽음, `this.f()` 가 pop, 배열을 담은 struct 를 delete 하거나 통째로 대입한 뒤 그 안의 원소 참조를 씀. 원인: 길이 밖을 실제의 범위 검사처럼 다룬다. 참조로 하는 접근에는 범위 검사가 없다.
- (나) 떠 있는지 확실하지 않은 참조를 읽으면 배열 안에 있을 때의 값만 낸다(실제 0 과 1, 엔진 1).
- (다) 통째 대입으로 짧아진 배열을 push() 로 늘린 칸: v19 의 D3 로 모름이 되어 없어졌다.
- (라) `x = arr[i]; arr.pop(); arr.push(7); out = arr[i];`(i 는 0 이나 1)의 실제는 1 이나 7 인데 [1, 2] 다. 참조가 없어도 생긴다. 원인: pop 이 모르는 index 로 읽어 둔 칸을 버리지 않는다(delete 는 버린다).
규모(solc AST, 선정 2,653 함수와 닿는 함수, `runlogs/I-2026-12-19-190/ast_scan.py`): 배열의 칸이 빠지는 것에 닿는 함수 55. 그 뒤에 빠진 칸을 가리킬 수 있는 참조를 쓰는 것 0(도구가 짚은 셋은 GovernorAlpha 둘과 GovernorBravoDelegate 의 propose 이고, 참조가 배열 원소가 아니라 mapping 의 칸이라 해당 없음). (라)의 꼴 0(같은 함수 안에서 같은 글의 index 로 앞뒤에 읽는 것만 셈). 도구는 답을 아는 42 예제의 꼴을 modifier 하나 빼고 모두 짚었고, modifier 가 참조를 쥐고 본문 뒤에 쓰는 것은 소스 전체에서 0 이다.
고친 법: 배열이 빠진 칸을 별도 자리(`gone`)에 계속 들고, 묶인 참조로 하는 접근은 길이를 검사하지 않는다. (라)의 뿌리는 I91 이다.
남는 것: 길이나 index 를 모르면 넓다(놓치지 않는다). 길이 밖의 index 로 참조를 묶기만 하고 쓰지 않으면 실제는 되돌림인데 이어진다(`runlogs/I-2026-12-19-191/alias_probe.py` 12, 14, 예전부터, 넓은 쪽).

### I91. 모르는 index 나 키로 고른 배열의 push·pop 이 같은 칸일 수 있는 다른 칸에 반영되지 않는다 — unsound (2026-12-19) — ✅ 2026-12-19 해결(v19 적용, 조각 D4a)

`nest[i].push(9)` 뒤의 `nest[0].length`(i 가 0 이나 1)는 1 이나 2 인데 1 이었다. `m[x].pop()` 뒤의 `m[1].length`, 참조 `q = nest[i]` 로 한 것, 거꾸로 `nest[0].push(9)` 뒤의 `nest[i].length`, 읽어 둔 `arr[i]`(I90 의 (라))도 같다. 떠 있는 참조가 없는 보통 함수에서도 생긴다.
원인: 대입과 delete 는 겹칠 수 있는 칸에 값을 합치는데(`Storage.propagate`) push 와 pop 은 고른 배열 하나만 제자리에서 바꿨다. 이제 delete 와 같은 길로 보낸다(`Storage.resize`). 후보가 둘인 참조(`q = c ? a : b; q.push(1)`)의 push 가 사라지던 것도 함께 고쳐졌다.
재현 `runlogs/I-2026-12-19-191/alias_probe.py`(EVM 과 견줘 17 가운데 놓침 9). 규모: 대상 함수와 닿는 함수에서 배열이나 mapping 안의 배열, 또는 참조로 하는 push·pop 이 있는 것 35(`runlogs/I-2026-12-19-191/affected.json` 의 "안의배열"). index 와 키를 알면 값은 그대로다.

I49–I74 는 2026-12-17 21:57 본 폴더에 한 번에 적용했다(v18, 패치 core42_v18.patch 50a7f1fe4b74, 엔진 지문 f1edb4b7d4a1 → 36cb4fcf8b00, 사용자 최종 승인). 전체 시험 82 단계 통과(runlogs/I-2026-12-14-184/live18.log).
본문의 "이 폴더의 엔진"은 적용 전의 엔진(f1edb4b7d4a1)이고 "사본 vN"은 그때의 판 이름이다. 사용자용 요약은 runlogs/I-2026-12-14-184/FIX_LIST_v18.md 다.
남는 것: 자기 자신의 배열을 담는 struct 는 거부(I59), push 의 인자가 길이 밖일 때 값이 넓음(I61), 루프 출구 요약에 modifier 뒷부분으로 가는 return 이 없음(I62, 화면), 부른 함수 안의 selfdestruct 는 명시적 오류(I68), 건너뛴 오류 문구 함수 안의 되돌림은 세지 않음(DECISIONS C-45 의 예외).

### I49. 중첩 callee 를 여러 경로에서 부르면 마지막 호출의 상태만 남는다 — Step Into 가 틀린 값을 보이고 종료 양상이 틀린다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

재현(검증 세션 엔진 실행, VERIFY I-2026-12-14-167 회신, 엔진 지문 f1edb4b7d4a1):

```solidity
contract C {
    uint256 x;                                   // 입력 [0,10]
    uint256 public t;                            // 입력 [0,0]
    function h(uint256 z) internal {
        require(z > 5);
        t = z;
    }
    function g(uint256 y) internal {
        h(y);
    }
    function f() public {
        g(x);
        g(7);
    }
}
```

- 종료 양상이 `normal_only`, `sources` 가 빈 목록이다. 맞는 답은 `both`(첫 `g(x)` 에서 z ≤ 5 면 revert).
- `callees` 에 h 가 하나뿐이다. require 를 뺀 같은 계약에서 그 상태는 z = [7,7] 이다. `g(x)` → `h` 로 들어가도 [7,7] 이 보인다. 맞는 값은 [0,10].
- `g(7); g(x);` 순서이거나 h 를 바로 부르면(`h(x); h(7);`) `both` 로 맞다.

원인: `Engine._capture_callee_states` 의 저장 키가 (바로 위 함수의 호출 노드, 순번, 컨트랙트, 함수)라서 `g` 안의 h 호출은 어느 경로로 왔든 같은 키다.
`engine_api` 의 `callees`·`per_node`·C3 값이 모두 이 키를 쓴다.
영향: Step Into 로 보는 callee 상태, `may_fail`, `termination`. 대상 함수의 상태와 출구 상태는 이 저장소를 쓰지 않는다.
규모(solc AST 정적 상한, 선정 2,653): 겹치는 호출 자리가 있는 함수 375, 그중 겹치는 callee 에 직접 쓴 require·assert·revert 가 있는 함수 171.
고침 설계: `evaluation/CALLEE_PATH_KEY_DESIGN.md`(LOG_impl I-168). 같은 자리의 다른 결함은 I51·I52 다.

### I50. Continue 가 같은 함수의 두 호출을 구별하지 못해 도달 가능한 breakpoint 를 건너뛴다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

재현(Node 로 `navCore.ts` 를 바로 실행, 손으로 만든 CFG, `evaluation/reviews/runlogs/I-2026-12-14-168/continue_memo_probe.test.ts`):
대상의 두 줄이 같은 함수 h 를 부른다. h 안의 breakpoint 가 첫 호출에서는 도달 불가, 둘째 호출에서는 도달 가능하다.
Continue 는 함수 끝(EXIT)으로 간다. 맞는 답은 둘째 호출 안의 breakpoint 다. 도달 가능한 쪽이 첫 호출이면 맞게 멈춘다.
원인: `findNext` 의 `memoKey` 가 (파일, 노드, 깊이, `cfg.entry`)인데 같은 함수의 CFG 는 노드 uid 와 entry 가 같다. 첫 호출에서 얻은 "없음" 을 둘째 호출에 다시 쓴다.
고침: `memoKey` 에 프레임의 `cfgKey` 를 넣는다. 범위: 같은 함수를 두 경로 이상에서 부르는 함수 815(정적 상한). 엔진과는 무관하다.

### I51. 조건식 안에서 상태를 바꾸는 호출이 여러 번 실행되고 단락이 지켜지지 않는다 — 출구 상태가 틀린다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

재현(검증 세션 엔진 실행 2026-12-17, 엔진 지문 f1edb4b7d4a1, `evaluation/reviews/runlogs/I-2026-12-14-172/test_cond_calls.draft.py` 와 `…-168/test_callee_paths.draft.py`).
`inc()` 는 `t += 1; return true;`, `dec()` 는 `t -= 1; return t;` 다. 틀린 값 → 맞는 값:

1. `require(inc() && inc())`, t = 0 → 출구 t = [4,4]. 맞는 값 2.
2. `require(inc() && x < 100)` → t = [2,2]. 맞는 값 1.
3. `require(inc() && t == 1)`, t = 0 → 출구 ⊥. 맞는 값 1.
4. `require(t == 0 && inc())`, t = 0 → 출구 ⊥. 맞는 값 1.
5. `if (x > 5 && inc())`, x = 1 → t = [1,1]. 맞는 값 0(오른쪽은 실행되지 않는다).
6. `require(x == 1 || inc())`, x = 1 → t = [1,1]. 맞는 값 0.
7. `while (dec() > 0) { x += 1; }`, t = 3, x = 0 → x = [0,0]. 맞는 값 2.

조건 전체가 호출 하나이면(`require(inc())`, `if (add())`) 맞다.

원인: 조건식 하나를 여러 자리에서 평가하고, 평가할 때마다 안의 호출이 환경에 쓴다.
- `Refine._update_logical_condition` 이 정제 전에 왼쪽과 오른쪽을 모두 평가한다(단락 없음). `_update_comparison_condition`·`_update_single_condition` 도 평가한다.
- 정제한 그 환경에서 `Engine._branch_feasible` 이 조건 전체를 다시 평가한다. 루프는 지연값을 정하는 `_estimate_loop_iterations` 도 진입 환경에서 평가한다.
- 호출 하나뿐인 조건이 맞는 까닭: 호출식의 연산자는 `'()'` 라 정제가 아무것도 하지 않고 돌아간다. 그래서 `_branch_feasible` 의 한 번만 남는다. 한 번만 실행하는 장치가 따로 있는 것은 아니다.
- 반대 방향의 잘못도 있다. 오른쪽에만 호출이 있으면 `_short_circuit` 이 환경의 **사본**에서 오른쪽을 평가하고 버린다. 조건이 아닌 문장(`bool ok = x > 5 && inc();`)이면 쓰기가 사라진다(코드 읽기, 미재현).

규모(solc AST 정적 상한, 선정 2,653, `runlogs/I-2026-12-14-174/shapes_static.json`): 조건식에서 쓰는 내부 호출이 있는 함수 16. 그중 호출 하나뿐인 조건 9(지금도 맞다), 비교와 섞인 것 7(CToken 4, Borrowable·Pool 3 — 여러 번 실행된다),
`&&`·`||`·`!`·반복문과 섞인 것 0. 조건이 아닌 문장의 단락 오른쪽·삼항 갈래·대입 왼쪽에 쓰는 호출이 있는 함수 0.

### I52. callee 기록이 실제로 실행된 것과 다르다 — 조건식 안 호출의 값, 루프 탈출 요약, 오버로드·modifier 의 구조 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

재현(I51 과 같은 실행, `test_callee_paths.draft.py` S1–S3). 대상 함수의 상태에는 영향이 없고 Step Into 와 종료 양상에 영향이 있다.

1. **조건식 안 호출(S1):** `require(h(x) && x > 5)`, x = [0,10] → h 의 z 가 [6,10]. 맞는 값 [0,10]. 정제한 환경에서 다시 평가한 호출의 기록이 남는다. 정적 상한 736 함수.
2. **루프 탈출 요약(S2):** `h(x); h(7);` 에서 두 h 의 탈출 경로가 모두 `normal` 이다. 맞는 값은 첫 h 에 `return` 도 있어야 한다. 요약을 살아 있는 노드에서 마지막에 읽기 때문이다. 정적 상한 89 함수.
3. **오버로드(S3):** `h(x, 1)` 로 들어가면 다른 오버로드 `h(uint256)` 의 구조가 나오고 상태가 없다. 구조를 이름으로만 다시 찾기 때문이다. 정적 상한 548 함수.
4. **modifier(S3):** modifier 가 붙은 callee 로 들어가면 modifier 의 줄(require 노드)이 없다. 합치기 전 구조를 쓰기 때문이다. 정적 상한 118 함수.
실제 함수의 사례(1 의 꼴, 2026-12-17): Consideration.fulfillOrder 의 `if (!_verifyTime(..))`. 부른 함수가 늘 되돌리는 입력이면 좁힌 환경이 ⊥ 이고, 거기서 다시 잰 판정 unreachable 이 앞의 may_fail 을 덮어 종료 양상이 none 이 됐다. 작은 계약 셋에서 재현했다(runlogs/I-2026-12-14-184/cond_revert.py): 원래 엔진 none, 사본 revert_only.

### I53. 호출이 든 대입에서 쓰기가 사라진다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

재현(엔진 지문 f1edb4b7d4a1, 기대값은 forge 실측): `runlogs/I-2026-12-14-177/probe_pure.txt`·`probe_nested.txt`, `…-176/turn2/probe_memptr.txt`. 검증 세션이 다른 시험으로 21 꼴 가운데 15 꼴이 틀린 것을 따로 확인했다. 부른 함수가 아무것도 쓰지 않아도 난다.

1. 왼쪽 안쪽 index: `mm[1][2] = 1; mm[1][four()] = 7;` 꼴 → 옛값이 남는다. `ss.v[f()]`, `ms[1].v[f()]`, `al[address(7)][who()]`, `+=`·`++`·`delete`, 튜플 왼쪽, memory 배열 `q[f()]` 도 같다. 바깥 index 에만 있으면(`bal[who()]`) 맞다.
2. memory 안의 struct·배열 칸 = 호출: `q[0] = mk(); x = q[0].n;` → 실제 7, 엔진 [0,0].
3. 안쪽 배열에 push(호출): `delete s.l; s.l.push(id(7)); x = s.l[0];` → 길이가 늘지 않아 뒤의 코드가 도달 불가로 나온다.
4. 왼쪽 index 의 호출이 여러 번 실행된다: `mm[1][dec()] = 7`, t = 5 → 실제 4, 엔진 [3,3].

원인: 해석기가 쓸 칸의 객체를 먼저 찾고 그다음 식 안의 호출을 실행한다. 호출이 돌아올 때 환경의 안쪽 객체는 사본으로, memory 객체는 새 객체로 바뀐다. 먼저 잡은 객체는 환경에서 떨어져 나가 있고 쓰기는 거기로 간다. I51 과 같은 뿌리다 — 식을 "읽기만 하고 몇 번 평가해도 되는 것" 으로 다룬다.
튜닝에서 걸리지 않은 까닭: 값이 실제와 같은지를 규모 있게 견준 적이 없었다.
점검의 한계(2026-12-19, LOG_impl I-193): 기록의 held 에 든 갈래 가운데 lost_pointer 는 **v18 의 기록에서 보지 않은 것이지 없었던 것이 아니다**. 장치가 엔진의 안쪽 함수 이름에 기대는데, v18 에서 그 일이 `_memory_cell` 로 옮겨져 아무것도 잡지 못했다. lost_write, lost_push, repeat 는 이 일과 무관하다. 장치를 고쳤고, 갈래마다 실제로 들여다보는지는 `temp/test_measure_tap.py` 가 본다. 첫 실험의 기록은 고치지 않았다.

규모(선정 2,653, solc AST 정적 상한, callee 포함): memory 칸 53, 안쪽 push 10, 합 63. 왼쪽 안쪽 index 는 0(검증 세션이 원문 글자 검색으로도 0). 고침: `CALL_ORDER_DESIGN.md`.
더 무거운 꼴 — 도달할 수 있는 코드를 도달 불가로 낸다(2026-12-17, 검증 세션이 저장된 기록으로 확정): 쓰기가 사라져 값이 작아지고, 그 값으로 검사가 늘 실패한다. Rewards.getTotalBorrowReward, getTotalSupplyReward 의 getNewBorrowIndex 에서 `vars.ratio = .. ? fraction(..) : Double(..)` 와 `vars.index = add_(..)` 의 쓰기가 사라져 반환값이 [0,70] 이 되고(사본 v14 는 [70, 최대]), getBorrowerAccruedAmount 의 `sub_` 안 `require(b <= a)` 가 늘 거짓이 되어 원래 엔진은 함수 전체를 늘 되돌리는 것(revert_only)으로 기록했다. 사본은 both 다. 두 함수의 시간이 는 것(0.7 -> 3.3 초)은 끊기던 뒷부분을 이제 실행하기 때문이다. 크기: 견줄 수 있는 477 함수에서 종료 양상이 달라진 것 3(runlogs/V-2026-12-17-1/term_change.py a0504427baf1) — 이 둘과 Consideration.fulfillOrder(none -> revert_only, I52 의 1). 같은 꼴이 LiquidationLogic.executeLiquidationCall 에도 있다(입력 없이, revert_only -> both): validateLiquidationCall 의 튜플 대입 `(vars.principalReserveActive, , , , ..) = ..getFlags()` 의 쓰기가 사라져 뒤의 require 가 늘 실패했다.

### I54. 외부 호출·인코딩·해시의 인자 안에 있는 내부 호출이 실행되지 않는다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

코드를 읽어 안 것이고 엔진 실측은 아직이다. 해석기는 결과를 모름으로 두는 호출의 인자를 평가하지 않는다. `token.transfer(to, a.sub(b))` 에서 a < b 이면 실제는 되돌려지는데 엔진은 정상 종료만 낸다. 그 호출로 Step Into 할 수도 없다. require 의 글은 CFG 에 실리지도 않는다.
규모: 외부·low-level 65, 인코딩·해시 55(합 120), require 글·revert 글·try 에서 더 44(합 164). 그 안의 함수가 상태를 쓰는 것은 0 이고, 120 가운데 require·revert 가 든 것이 33 이다. 입력 칸 도출은 require·revert 의 글을 뺀 나머지 인자를 이미 따라간다.
(2026-12-17 실측, 검증 세션, runlogs/V-2026-12-17-1/old_values_live.out·old_values_v18.out) `token.transfer(to, sub(x, 5))`, x = [0,3]: 원래 엔진 normal_only, v18 revert_only, 실제 되돌림.

### I55. 한 문장 안의 실행 순서가 실제와 다르다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

코드를 읽어 안 것이고 엔진 실측은 아직이다. 기대값은 forge 실측(LOG_impl I-179·I-180).
1. 이항 연산은 오른쪽이 먼저 실행된다. t = 5 일 때 `t + dec()` 는 8. 엔진은 왼쪽부터 평가한다.
2. 값에 붙인 라이브러리 함수는 인자가 먼저, 이름 붙인 인자는 선언한 순서, addmod·mulmod 는 뒤부터, emit 은 indexed 를 뒤에서부터 먼저다. 엔진은 모두 적은 순서다.
3. 호출과 함께 있는 식 안의 `++`·대입을 엔진은 늘 먼저 실행한다. `t++ * 100 + dec()` 는 실제 404.
규모: 순서가 바뀔 수 있는 함수 174. 한쪽 호출이 쓴 상태변수를 다른 쪽이 읽는 함수는 0 이라 실험 함수의 상태값에는 닿지 않는다(정적 집계). 식 안의 쓰기와 호출이 함께 있는 함수는 문장 6, 조건 1 이다.
(2026-12-17 실측, 검증 세션, runlogs/V-2026-12-17-1/old_values_live.out·old_values_v18.out) `t + dec()`, t = 5: 원래 엔진 [9,9], v18 [8,8], 실제 8.

### I56. 튜플 대입의 자리와 쓰기 순서가 실제와 다르다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

코드를 읽어 안 것이고 엔진 실측은 아직이다. 실제는 왼쪽 자리를 앞에서부터 모두 정한 뒤 뒤에서부터 쓴다: `(m[1], m[1]) = (3, 4)` 뒤 3, `(t, m[t]) = (1, 7)` 은 옛 t 의 칸에 쓴다(forge 실측). 엔진은 앞에서부터 자리를 찾으며 쓴다. 규모: 같은 칸을 두 번 쓰는 선정 함수 0, 왼쪽 index 가 같은 대입의 다른 왼쪽 변수를 읽는 것 0.
(2026-12-17 실측, 검증 세션, runlogs/V-2026-12-17-1/old_values_live.out·old_values_v18.out) `(m[1], m[1]) = (3, 4)`: 원래 엔진 [4,4], v18 [3,3], 실제 3. `(t, m[t]) = (1, 7)`: 원래 엔진 모름(틀리지는 않음), v18 [7,7], 실제 7.

### I57. 호출이 돌려준 memory 객체를 인자로 넘기면 사본이 넘어간다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

재현(엔진 지문 f1edb4b7d4a1, forge 로 확인한 기대값): `N memory p = N(1); set(same(p), 4); x = p.n;`, same 은 받은 객체를 그대로 돌려주고 set 은 `p.n = v` 다 → 실제 4, 엔진 [1,1].
왜 생겼나: 인자가 이미 있는 memory 객체인지는 식의 꼴로 정한다(`Evaluation.memory_pointer`). 변수·멤버·index 만 알아보고 호출식은 "새 값" 으로 봐서 사본을 만든다.
같은 뿌리의 다른 꼴: 새로 만든 객체를 다른 객체에도 넣어 두고 돌려주는 함수(`q.a = o; return o;`)의 결과를 넘기는 것.
해결: 이미 실행한 호출이 돌려준 참조를 그대로 인자로 쓴다. 남는 것: 같은 할당 지점의 객체가 합쳐지면 값이 넓다(틀리지는 않다).
규모(solc AST 정적 상한, 2,653, callee 포함): 그렇게 넘기는 함수 25, 받는 함수가 그 인자에 쓰거나 다시 넘기는 것 20(대부분은 읽기만 하는 `mul_` 이 다시 넘기는 것이다).

### I58. 튜플로 받은 memory struct·배열 변수가 채워지지 않는다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

계기: 전후 대조에서 Lendable 의 환율이 [0,2e16] 에서 모름으로 바뀌었다. 원문은 `(mathErr, _exchangeRate) = getExp(cashPlusBorrows, _totalSupply);` 이고 환율은 정해진 상한이 없으므로 앞의 값이 틀리다고 본다.
재현(엔진 지문 f1edb4b7d4a1, 기대값은 forge): 튜플 대입 `(p, y) = pair(7)` [12,12], 튜플 선언 [2,2] (실제 72), callee 안의 튜플 선언 [1,1] (실제 301). 호출이 없는 `(p, y) = (N(7), 2)` 는 맞는다.
왜 생겼나(코드로 본 것): 튜플 대입은 왼쪽 원소마다 값을 넣는데, 원소의 값이 memory 참조일 때 변수를 그 객체에 다시 묶는 처리가 없다. 하나만 받는 대입(`p = mk()`)에는 있다.
해결: 튜플의 원소도 같은 규칙으로 다시 묶는다(`Engine._store_returned_ref`). 튜플 선언도 같은 꼴로 틀렸고, 사본 v11 에서 셋 다 실제 값과 같다.
고침이 만든 새 오류(v14 까지, 2026-12-17 전후 비교에서 찾음): 오른쪽이 외부 호출 하나면 원소마다 새 객체를 만들면서 지점 이름으로 문장 하나를 같이 써서, 돌려받은 배열들이 한 객체로 합쳐졌다. 타입이 다르면 `merge: 값 종류가 다르다` 로 멈추고(CompoundLens.getGovProposals·getGovBravoProposals), 같으면 값이 섞여 넓어진다. 사본 v15 에서 자리 번호를 이름에 넣어 나눴다(엔진에서 돌리기 전). 놓친 까닭: 앞의 정적 목록이 오른쪽이 내부 호출인 튜플만 셌다. 둘 이상을 받는 함수는 외부 호출 2, 내부 호출 7, 합 9(c47b08aa5460).
규모(정적 상한, 오른쪽이 내부 호출인 것만): 28 함수(e5fd466567ee). Compound 계열의 `mulScalar`·`getExp`·`divScalarByExp` 가 많다. I53 의 63 과 겹치는 것 10, 새로 18. 고친 뒤 값이 바뀔 수 있는 함수의 묶음에 이 28 을 더한다.
실제 값과 견주어 나온 사례(2026-12-17, baseline B-2026-12-15-141 의 값 비교, 검증 세션이 이 결함으로 가름): Pool.withdrawAward, Exponential.divScalarByExpTruncate. 고치기 전 엔진에서 틀리고 사본에서는 틀림이 없다.

### I59. memory 구조체 안에 구조체 배열이 있으면 합칠 때 멈춘다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

재현(엔진 지문 f1edb4b7d4a1, 호출 없는 꼴, 기대값은 forge):
`A[] memory r = new A[](2); for (i < 2) { P[] memory t = new P[](i + 1); t[0] = P(i + 5); r[i] = A(O(t, i), 1); } x = r[1].o.items[0].n * 100 + r[0].o.items[0].n;` → 실제 605, 엔진은 `merge: 변수 종류가 다르다 — StructVariable 와 StorageRef`.
왜 생겼나: memory 객체 안의 struct·배열 칸은 늘 참조여야 하는데, 배열에 기본 원소(요약)가 없으면 아직 없는 원소를 읽을 때 참조가 아니라 struct 본체를 만든다(`ArrayVariable.fresh_element`). `new A[](n)` 의 안쪽 배열(길이 0)이 그런 배열이다. 한쪽에는 원소가 참조로 있고 다른 쪽에는 없을 때 둘을 합치면 종류가 어긋난다.
같은 뿌리의 다른 꼴: 갈래의 한쪽에서만 채운 안쪽 배열(실제 9, 오류), 길이를 모르는 배열의 원소, storage 에서 복사한 배열의 기본 원소, 화면에 보일 값을 만드는 자리(`_display_materialize`).
I53 에 가려져 있던 것: 같은 꼴을 호출로 채우면(`r[i] = mkA(..)`) 고치기 전 엔진은 오류 대신 ⊥(여기까지 오지 못함)를 냈다(실제 1407·303). 쓰기가 사라져 안쪽 배열의 길이가 0 으로 남고 그 원소를 읽는 것이 길이 밖으로 보인 것으로 본다(길이를 직접 재는 점검은 다음 차례). I53 을 고치면 이 오류가 드러난다 — ConsiderationPure._convertOrdersToAdvanced 가 그 예다.
해결(사본 v12): 복합 원소를 가진 memory 배열은 길이가 0 일 때만 기본 원소가 없다. 그 밖에는 기본 원소도 참조다. 길이 밖의 원소는 합칠 때 아무것도 보태지 않는다. 정해진 칸에 처음 닿으면 그 칸의 객체를 따로 만들되, 기본 원소를 가리키는 참조가 이미 나갔으면 나누지 않는다(쓰기를 잃지 않게).
남는 것: 자기 자신의 배열을 담는 struct 는 명시적으로 거부한다(데이터셋 415 단위에 0). 요약으로 처리하는 호출은 I60.
규모(solc AST 정적 상한, 2,653, callee 포함): 복합 원소의 memory 배열에 닿는 함수 43(6c3ea03bed9d), 그 원소 struct 안에 다시 복합 원소의 배열이 있는 것 14(858f445fcab0).

### I60. 요약으로 처리하는 호출이 memory 인자 안쪽의 객체를 모름으로 만들지 않는다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

꼴: 본문을 펼치지 않는 내부 호출(재귀, 본문 없는 함수, 함수 타입 변수)에 안쪽에 다시 struct·배열이 든 memory struct·배열을 넘길 때.
왜 생기나(코드로 본 것): 요약은 인자 객체의 칸을 모름으로 만드는데(`Engine._havoc`), 안쪽의 struct·배열은 다른 객체를 가리키는 참조라 그 객체까지 따라가지 않는다. 맞다면 부른 함수가 안쪽에 쓴 값이 빠져 낡은 값이 남는다(틀리는 쪽).
규모(solc AST 정적 상한, 2,653, callee 포함): 그런 인자를 넘기는 함수 0. 안쪽에 struct·배열이 없는 memory 인자를 넘기는 것은 8(f0640751fc9c). 함수 타입 변수로만 닿는 함수의 안쪽은 세지 않았다.
같은 뿌리의 다른 꼴(v13 을 만들며 찾음): 부른 함수가 안쪽 참조를 다른 배열로 바꿔 끼움, 인자로 받은 객체를 돌려줌(반환값이 별칭), 재귀 요약이 그 함수가 직접 대입하는 파라미터만 봐서 다른 함수에 넘겨 쓴 것을 놓침, 후보가 둘인 변수를 넘기면 합친 사본만 모름이 됨. memory bytes·string 인자의 내용은 v13 에서도 모름으로 만들지 않는다(그런 인자를 넘기는 선정 함수 0).
재현(test_summary_args 25 꼴, 기대값 forge): 이 폴더의 엔진(f1edb4b7d4a1) 19 실패, v12 15 실패, v13·v14 는 모두 통과. 안쪽에 참조가 없어도 인자의 후보가 둘이면 이 폴더의 엔진이 오류 없이 틀린다([0,0], 실제 9).
데이터셋에서는: 8 함수를 입력 없이 돌리면 4 는 Yul 미지원, 4 는 v12 와 v13 의 결과가 같다. 고침의 근거는 시험 꼴이지 데이터셋의 함수가 아니다.
해결(사본 v13): 인자에서 닿는 객체를 모두 모름으로 하고, 그 안의 참조와 같은 타입의 반환값은 닿는 객체와 새 객체 가운데 아무거나를 가리키게 한다. 배열의 길이는 지킨다. 시험 temp/test_summary_args.py 25 꼴(기대값 forge). 넣을지는 사용자가 정한다.

### I61. memory 객체의 struct·배열 칸 — 없는 원소, 통째로 넣기, 지우기 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

I59 와 같은 뿌리(memory 객체 안의 struct·배열 칸은 늘 참조여야 한다)의 남은 자리다. 시험 temp/test_memory_elements.py 의 83 꼴(기대값 forge)을 이 폴더의 엔진(f1edb4b7d4a1), v13, v14 로 돌려 나눴다.
원래 있던 결함(이 폴더의 엔진, I59 의 꼴을 포함한 수): 오류 22, 틀린 값 6(그중 ⊥ 4). 오류 없이 틀리는 둘:
1. `P memory p = ps[0]; p.n = 5; delete ps[0]; x = ps[0].n * 10 + p.n;` → 실제 5, 엔진 [0,0]. delete 는 그 칸이 새 0 객체를 가리키게 하는 것인데, 가리키던 객체를 0 으로 만들었다.
2. 길이가 1 인 배열과 3 인 배열이 후보인 t 에 `t[2] = P(9); x = t[2].n;` → 실제 9, 엔진 [0,0]. 후보를 합친 사본에 넣어 쓰기가 사라졌다.
오류의 예: 길이 밖의 원소에 쓰기(`q[5].n = 1`, 실제는 revert), 후보가 둘인 배열에 객체 넣기(`t[0] = P(9)`), 후보가 둘인 배열의 원소 delete.
이번 수정(v12·v13)이 드러낸 것: 이 폴더에서 맞던 9 꼴이 오류가 되고 2 꼴이 넓어졌다 — 길이 0 일 수 있는 배열의 원소를 묶기, 두 겹 struct 의 안쪽 묶기, memory 원소·멤버의 delete. 원소를 늘 참조로 바꾸면서 "없는 원소" 와 "통째로 쓰기" 의 자리가 아직 본체를 만들거나 기대했기 때문이다.
해결(사본 v14): 없는 원소의 값은 ⊥ 참조(합류에서 아무것도 보태지 않음). 길이 밖 쓰기의 중간 단계는 어디에도 매이지 않은 ⊥ 본체를 받는다. 통째로 넣기는 후보마다 저장하고 합친다. 길이 밖에 객체 넣기는 값 쓰기와 같이 revert 다. delete 는 새 0 객체의 참조를 넣는다. 참조가 든 칸에 값을 덮어쓰면 오류를 낸다. v14 는 83 꼴을 모두 통과한다.
남는 것: `so.items.push(q[5])` 처럼 push 의 인자가 길이 밖이면 되돌리는 경로를 거르지 못해 값이 넓다(실제 7, 엔진 [1,7], 이 폴더도 같다).
만드는 자리의 목록: reviews/runlogs/I-2026-12-14-184/composite_sites.md.
규모: 복합 원소의 memory 배열에 닿는 함수 43(I59 의 묶음). 그 안에서 이 꼴이 실제로 나오는 수는 세지 않았다.

### I62. modifier 의 `_` 뒤에서 만나는 길들이 합쳐지지 않는다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

계기: 고친 사본과 실제 값의 비교(502 함수)에서 Pool.createCreditLine 의 일곱 칸이 틀렸다(_status 실제 1, 엔진 [2,2]). 입력 없이 돌린 앞선 기록에서 이 폴더의 엔진(f1edb4b7d4a1)도 _status [2,2] 다.
왜 생겼나(검증 세션이 기록에서 찾고 코드로 확인): 본문의 모든 정상 출구는 modifier 의 `_` 다음 노드 하나로 이어지는데, 작업 목록은 만든 쪽이 `join_point_node` 표시를 단 노드만 앞 노드들을 기다린다. 이 노드에는 표시가 없어 먼저 온 return 하나만으로 실행하고, 나중에 온 return 이 이미 실행한 결과를 실행 전 값으로 덮는다. 뒷부분의 문장(`_status = 1`)이 한 일이 사라지고, 다른 return 의 상태도 빠진다(틀리는 쪽, 오류 없음).
같은 뿌리의 다른 꼴: `_` 뒤가 if·for·선언인 것, 수식어가 겹친 것, 부른 함수 안의 것, 루프 안의 return(뒷부분까지 루프의 노드로 들어가고 그 길이 합류에서 빠진다 — 이 폴더의 엔진에서 오류 없이 x 가 [1,1], 실제 4·5·6·1), `_` 가 반복문 안에 있는 수식어(본문에 반복문이 있으면 이 폴더의 엔진은 오류, 데이터셋에는 0).
해결(사본 v16): 기다릴지를 그래프로 정한다 — 도달 가능한 앞 노드가 둘 이상이면 모두 기다린다. 이미 실행한 노드에 값을 주면 불변식 오류로 멈춘다. 루프 안 return 의 다음은 그 루프로 돌아오지 않으면 루프 밖이다.
남는 것: 루프의 출구 요약(loop_exits)에 modifier 뒷부분으로 가는 return 이 적히지 않는다(화면 표시).
규모(검증 세션, solc AST 정적 상한, 2,653, callee 포함): 5 — createCreditLine 과 StandardToken 의 넷(modifier swapping). 시험: temp/test_modifier_exits.py 28(이 폴더의 엔진 22 실패, v16 모두 통과). 간선마다 앞 노드의 값이 뒤 노드의 들어오는 값에 담기는지도 본다. 입력 없이 돌린 createCreditLine 의 _status 는 v16 에서 [1,1] 이다.

### I63. 두 갈래의 글이 다른 삼항식이 엉뚱한 글을 만든다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

계기: 같은 비교에서 tokenURI 다섯의 반환 글이 틀렸다. `bytes(baseURI).length > 0 ? string(abi.encodePacked(..)) : ""` 에서 조건을 모르면 두 글을 합친다.
왜 생겼나: 합칠 수 있는지를 `hasattr(a, 'join')` 으로 본다. 글 값은 파이썬 문자열이고 문자열에도 join 이 있어, 한 글을 다른 글의 글자 사이에 끼운 글이 나온다. 맞는 값은 "모르는 글" 이다.
같은 뿌리의 다른 꼴: 같은 검사가 다섯 곳에 있었다. 반환값 합치기(`Engine._join_return_value`)는 2026-12-03 에 글만 따로 고쳤고 나머지 네 곳(`Evaluation` 의 삼항식, struct 필드, 배열 원소, mapping 값)은 남아 있었다.
해결(사본 v16): 조건을 `VariableEnv.joinable` 하나로 모으고 합치기는 `_merge_values` 로 한다.
규모(solc AST 정적 상한, 2,653, callee 포함): 값이 string·bytes 인 삼항식이 있는 함수 7(a0d8876b8935), 모두 tokenURI.

### I64. 평가기가 모르는 종류의 식에 오류 없이 빈 값을 낸다 — 배열 리터럴, 슬라이스, 삼항식의 타입 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

왜 생겼나: 방문자가 만드는 식의 종류 이름과 쓰는 쪽이 찾는 이름이 어긋나도 드러나지 않는다. 평가기(`Evaluation._evaluate_expression`)는 어느 이름에도 걸리지 않으면 아무것도 돌려주지 않았다.
1. 배열 리터럴 `[a, b]`: 만드는 이름은 InlineArrayExpressionContext, 찾는 이름은 InlineArrayExpression. 뒤에서 "값이 struct·배열이 아니다" 로 멈춘다. 선정 함수 0.
2. 슬라이스 `d[a:b]`: 받는 자리가 없다. 선정 함수 1(DepositContract.deposit, sha256 의 인자 안이라 값은 바뀌지 않을 것으로 본다).
3. 삼항식에 붙인 라이브러리 호출 `(c ? y : 2).plus(3)`: 타입을 정하는 코드가 있었지만 만들지 않는 이름(ConditionalContext, TernaryContext)을 찾고 있었다. 받는 쪽의 타입을 모른다는 오류로 멈춘다. 선정 함수 0.
해결(사본 v17): 모르는 종류는 명시적 오류. 리터럴은 원소의 공통 타입을 가진 새 memory 배열(규칙은 solc 0.8.0·0.8.38 로 확인, solc_rules.py), 슬라이스는 되돌리는 조건과 길이·원소, 삼항식은 두 갈래의 공통 타입이다. 비교·논리식의 정적 타입이 피연산자의 타입으로 나오던 것도 bool 로, `E.A` 의 정적 타입(모름이었다)은 그 enum 으로 고쳤다. 리터럴을 storage 배열에 넣을 때(`uint256[2] s; s = [1, 2];`) 왼쪽의 선언 타입이 오른쪽 것으로 바뀌던 것을 막았다.
이름의 대조표: reviews/runlogs/I-2026-12-14-184/context_names.md. 시험: temp/test_language_gaps.py.

### I65. 이름 없는 파라미터를 가진 함수를 부르면 인자 수가 맞지 않는다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

`function un(uint256) …; x = un(1);` 이 `Argument count mismatch` 로 멈춘다. 파라미터 목록에 이름 있는 것만 넣어, 이름 없는 자리가 있으면 인자와 파라미터가 어긋난다. 파라미터를 자리로 맞추는 곳이 30 곳쯤이다.
해결: 목록에서 빼지 않고 소스에서 쓸 수 없는 숨은 이름으로 자리를 지킨다(화면과 입력 칸에는 나오지 않는다). 수식어의 파라미터와, 이름 있는 것과 섞인 반환(지금까지 명시적 미지원)도 같은 방식이다.
규모: 그런 함수를 부르는 선정 함수 0, 섞인 반환 0. 선정 함수 자신의 이름 없는 파라미터 6 은 지금도 된다.

### I66. 호출이나 삼항식의 결과에 바로 쓰지 못한다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

`ptr(2).n = 7`, `delete gm()[k]`, `(c ? s : t).n = 1` 이 내부 예외로 멈춘다. 쓰는 자리의 뿌리가 변수인 경우만 구현돼 있다.
해결: 이미 한 번 실행한 호출의 결과가 가리키는 위치로 바꾼 뒤 쓴다(`P storage d = ptr(2); d.n = 7;` 과 같다). 대입·복합 대입·증감·delete·튜플이 같은 길을 쓴다.
규모: 2 — VestingVault.addGrantAndDelegate, removeGrant(둘 다 그 전에 Yul 미지원으로 멈춘다). 처음에 0 으로 센 것은 mapping 을 돌려주는 호출을 빠뜨렸기 때문이다.

### I67. 자기 호출 안의 msg.sender 로 고르는 입력 칸이 부른 사람의 칸으로 나온다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

`this.f()` 나 `I(address(this)).f()` 안에서 msg.sender 는 이 컨트랙트다. 해석기는 그렇게 실행하는데, 칸의 이름을 만드는 쪽은 `balances[msg.sender]` 라고 적어 부른 사람의 칸으로 묶고, 이 컨트랙트의 칸이 빠진다(검증 세션이 TimeLock.release 에서 찾음).
해결: 그 안의 msg.sender 는 `address(this)`, msg.value 는 0 으로 옮긴다. `_msgSender()` 같은 함수를 거쳐도 같다.
규모(검증 세션): 자기 호출에 닿는 선정 함수 7, 그 안에서 msg.sender 로 칸을 고르는 것 1(release). 입력이 바뀌는 케이스는 그 하나여야 한다.

### I68. 내장 이름의 값 — 남의 잔고, 보낸 뒤의 잔고, block.coinbase, msg.sig, code.length 와 빠진 여섯 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

계기: 사용자가 공식 문서의 내장 목록을 조사해 모두 모름으로 두자고 제안했고, 검증 세션이 0.8.0–0.8.39 의 목록을 코드와 맞댔다. 아래는 모두 이 폴더의 엔진(f1edb4b7d4a1)에서 실행해 확인했다(runlogs/I-2026-12-14-184/turn6/builtins_live.out).
틀린 값: `who.balance` 가 입력한 address(this).balance 를 돌려준다(내 잔고 1000 이면 둘의 합이 2000). transfer·send·`call{value: ..}` 뒤에도 잔고가 입력 그대로다. block.coinbase 가 주소 0 으로 고정돼 `block.coinbase != address(0)` 이 거짓이 된다. msg.sig 가 bytes4 가 아니라 글이라 bytes4 와 합치면 멈춘다. `who.code.length` 가 [0,24000] 인데 실제 상한은 24,576 바이트다.
멈추는 것(오류를 낸다): bytes.concat, string.concat, blobhash, erc7201, block.slotnum, selfdestruct.
왜 생겼나: 내장 이름마다 값이 여러 파일의 갈래에 흩어져 있어, 타입에 맞는 모름인지와 빠진 것이 있는지를 한 번에 볼 수 없었다. block.coinbase 는 2026-12-16 에 msg.sender·tx.origin 을 모름으로 바꿀 때 남은 것이다.
해결(사본 v17): 이름과 반환 타입, 효과를 표 하나(Domain/Builtins.py)로 두고 값은 그 타입의 모름이다. 표에 없는 이름은 명시적 오류다. 입력한 잔고는 주소가 이 컨트랙트 하나로 정해질 때만 쓰고, ETH 를 보낸 뒤에는 모름이다. 잔고는 다른 전역 값처럼 모든 함수의 환경에 처음부터 있다(예전엔 입력했을 때만 컨트랙트의 표에 생겨, 첫 초안에서는 갈래의 합류와 부른 쪽으로의 되쓰기가 모름을 잃었다). 그래서 모든 함수의 상태에 이름이 하나 는다. 본문을 펼치지 않는 호출(재귀, 함수 변수) 뒤에도 모름이다. selfdestruct 는 실행을 끝낸다(뒤의 문장과 modifier 의 뒷부분으로 가지 않는다). 
남는 제한: 부른 함수(내부 함수, `this.f()`) 안에서 selfdestruct 를 만나면 명시적 오류로 멈춘다. 그 종료는 부른 쪽의 나머지까지 끝내는데 엔진의 호출은 돌아오는 것만 표현한다. 선정 함수에 selfdestruct 는 0 이다.
하지 않는 것: 잔고의 변화(얼마가 줄었는지, 잔고 부족의 되돌림, 외부 호출이 보내 오는 ETH)는 모델링하지 않는다 — DECISIONS 27-46, I43 그대로. 잔고를 읽으면서 값을 보내지 않는 외부 호출도 하는 선정 함수는 4(CEther)다.
규모(검증 세션, 정적 상한): 기록이 바뀔 수 있는 함수 116(code 16, 잔고를 읽고 보냄 98 — 모두 unsupported, 남의 잔고 3). 시험: temp/test_builtins.py(목록의 모든 항목을 한 번씩).

### I69. storage 에 있는 struct 의 struct·배열 멤버에 통째로 대입하면 쓰기가 사라진다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

꼴: `newProposal.targets = targets;`, `pool.info = Info(..);`. 오류 없이 옛 값이 남는다. 실제 함수에서 확인(baseline B-133, 고치기 전 엔진): AniaStake.unstakeTokens 의 address_stake 세 칸이 옛 값이다(amount 엔진 40, 실제 461).
왜 생겼나: 대입의 왼쪽을 따라가는 코드(`Update`)의 갈래마다 "더 깊은 접근이 이어지는 중간 단계" 와 "대입의 끝자리" 를 따로 가리는데, 멤버 갈래는 struct·배열이면 늘 중간 단계로 보고 객체만 돌려준다. index 로 끝나는 자리와 변수 자신은 가린다. 같은 모양으로 조용히 나가는 길이 더 있었다: 오른쪽 값이 없을 때(빈 값이 "객체 찾기" 로 읽힌다), 값이 이미 구간인 원소, 요소 타입이 아닌 대상.
해결(사본 v17): 멤버 갈래가 끝자리면 내용을 바꾼다. 그리고 대입 하나를 실행하고도 실제로 쓴 것이 없으면 오류로 멈춘다(`Update._expect_write`) — 남은 갈래가 있어도 조용히 사라지지 않는다. 오른쪽 값이 없는 대입과 선언도 오류다.
규모(solc AST 정적 상한, 2,653, callee 포함): 7(73e5c9ec0d00) — GovernorAlpha.propose 둘, GovernorBravoDelegate.propose, AniaStake 넷. 시험: temp/test_language_gaps.py.
(2026-12-17, baseline 의 값 비교) 7 함수 모두 v18 은 실제 값과 맞다. 원래 엔진이 어긋나던 것은 4: unstakeTokens(값), propose 셋(바뀐 칸을 건드리지 않은 것으로 냄).

### I70. 같은 함수가 돌려준 두 storage 참조가 같은 칸이 된다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

꼴: `P storage d = ptr(i); P storage e = ptr(j); d.n = 1; e.n = 2;` 뒤의 d.n. index 를 모르면 엔진은 2 로 굳히는데, i 와 j 가 다르면 실제는 1 이다.
왜 생겼나: 돌려준 참조의 숨은 index 이름은 return 자리마다 하나다. 부른 쪽은 그 이름을 칸의 선택자(글)로 삼는데, 같은 함수를 다른 인자로 다시 부르면 같은 글이 다른 칸을 뜻한다. index 가 한 값으로 정해지면 닿지 않는다.
해결(사본 v17): 돌려주는 참조가 부른 쪽의 선택자(`i`)를 함께 들고 나온다. 그래서 `ptr(i).n` 과 `s[i].n` 은 같은 칸이다. 들고 나온 뒤 i 가 바뀌었거나 선택자로 쓸 수 없는 인자면 대응을 두지 않는다. 호출 결과를 바로 읽을 때는 그 이름에 새로 대입한 것으로 보아 앞 호출의 칸을 버린다(Storage.receive).
함께: 칸 이름 속에 숨은 이름이 그대로 보이던 것(`proposals[newProposal..k0]`)을 그 값으로 적는다(engine_api._plain_names).
규모(solc AST 정적, 2,653): storage 참조를 돌려주는 호출이 있는 함수 64(12badc91f540), 한 함수에서 같은 함수를 둘 이상 부르는 것 6, 그 인자가 다른 것 1(swap). 시험: temp/test_language_gaps.py.
이름의 후속(2026-12-17, 사본 v17 최종판): 위의 고침이 memory 객체의 내부 이름까지 값으로 바꾸려다 `reserves[None.asset]` 을 냈다. 객체를 가리키는 보이는 변수가 하나면 그 이름(`reserves[params.asset]`), 아니면 `?` 로 적는다. 시험: temp/test_output_text.py.

### I71. 실행을 끝내는 문장 뒤의 죽은 문장이 실행된다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

꼴: `if (c) { return; x = 2; }` 뒤에 x = 2 가 보인다. 함수 끝의 `return; x = 9;` 는 x = 9 가 함수 맨 앞에 붙는다. break, continue, revert 도 같은 배선이다.
왜 생겼나: 새 문장은 앞 문장과 그 다음 자리 사이에 끼운다. 종료문의 다음 자리는 함수의 출구라서, 뒤의 문장이 종료문과 출구 사이에 들어간다.
해결(사본 v17): 종료문이 원래의 다음 자리를 기억하고, 그 뒤에 붙는 문장은 선행이 없는 빈 노드에서 시작한다(DynamicCFGBuilder.get_current_block). 죽은 문장은 닿지 않는 것으로 표시된다. 종료문을 지우면 뒤의 문장이 살아난다.
규모(solc AST 정적, 2,653, callee 포함): 0. 시험: temp/test_language_gaps.py, temp/test_delete_fallthrough.py.

### I72. Step Into 로 들어간 함수의 화면에 내부 이름이 보인다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

꼴: `g(P memory q)` 로 들어가면 변수 창에 `q : → @heap…`, `@heap….asset`, `reserves[@heap….asset].idx`, `z : → reserves[z….k0]` 가 나온다. 값은 맞다.
왜 생겼나: 대상 함수의 상태는 화면용으로 풀어 적지만(_serialize_node_state), 부른 함수의 상태는 실행 중에 글로 떠낸 것(Engine._capture_callee_states)이라 풀지 않는다.
해결(사본 v18): 화면으로 보내는 두 자리(to_analysis_result, engine_server 의 /evaluate)에서만 글을 풀어 적는다(engine_api._callee_view). evaluate 의 결과, 곧 실험 기록은 그대로다(케이스 4 개의 해시가 같음). 시험: temp/test_callee_view.py.

### I73. 인자 이름이 다른 파라미터 이름과 엇갈리면 입력 칸이 빠진다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

꼴: `function w(uint a, uint b) { d[a][b] = 1; }` 를 `w(b, a)` 로 부르고 `z[d[b][a]]` 를 읽는 함수. 전체 칸 `z` 가 나와야 하는데 빠지고, distinctFrom 에 있지도 않은 쓰기 `d[a][a]` 가 적힌다. 파라미터 이름만 p, q 로 바꾸면 맞다.
왜 생겼나: 부른 함수의 쓰기 키를 부른 쪽 이름으로 옮길 때 이름을 하나씩 차례로 바꾼다(engine_api wl_call, wl_to_target). a 를 b 로 바꾼 것이 다음 차례에 다시 a 로 바뀐다. 이름의 길이가 같으면 바꾸는 순서도 실행마다 다르다.
해결(사본 v18): 한꺼번에 바꾼다(_rename_all). 시험: temp/test_label_names.py — 이름만 다른 같은 코드의 칸과 distinctFrom 이 같은가.
규모(solc AST 정적, 2,653, callee 포함): 인자 글에 다른 파라미터의 이름이 있는 내부 호출에 닿는 함수 142(4aef7fdc3ece), 그중 쓰기 키 하나에 엇갈린 두 이름이 함께 있는 것 0. 그래서 케이스의 칸은 바뀌지 않을 것으로 본다(runlogs/I-2026-12-14-184/scan_cross_names.py).

### I74. 되돌림 자리의 목록 순서가 실행마다 다르다 (2026-12-17) — ✅ 2026-12-17 해결(v18 적용)

termination.sources 와 unknown 을 노드 uid 로 정렬했는데 uid 는 실행마다 무작위다(Utils/CFG.py). 값은 같고 나열만 달라, 되돌리는 자리가 둘 이상이면 기록의 해시가 실행마다 바뀔 수 있었다. 대상은 노드의 순서, callee 는 실행한 순서로 적는다. 시험: temp/test_output_text.py.

### I33. 같은 mapping 에 구체 키 칸이 있으면 옮길 수 없는 접근의 "전체" 칸이 사라진다 — 완전성 표시 누락 (2026-12-07) — ✅ 2026-12-10

**증상.** 함수가 같은 mapping 을 진입 시점 칸으로 옮길 수 없는 키(지역변수 등)와 옮길 수 있는 키 둘 다로 읽으면, 슬롯 도출이
옮길 수 없는 쪽의 "mapping 전체" 칸(valueKind array)을 만들지 않는다. 예: OZ `_burn` 의 `address owner = ERC721.ownerOf(tokenId);
… _balances[owner] -= 1;` 과 `_beforeTokenTransfer(owner, address(0))` → `ERC721.balanceOf(address(0))` 의 `_balances[address(0)]` —
`_balances[address(0)]` 칸만 남고 `_balances` 전체 칸이 없다. 구체 키 접근을 빼면 전체 칸이 다시 생긴다(이름 없는 호출·`B.f()` 모두 같음).

**영향.** 값의 효과는 같다(그 접근은 IQDebug ⊤, baseline 0). 그러나 전체 칸이 있으면 생성기가 `unfilled`("mapping 전체 슬롯")로 적어
케이스가 partial 이 되는데, 이 경우엔 표시가 없어 **full 로 잡힐 수 있다** — 완전성 집계가 실제보다 좋게 나온다.

**재현.** 2026-12-07 D2-43(기반 이름 호출) 대조에서 TestNFT.burn(`_balances` → `_balances[address(0)]`). 최소 예는
`temp/i33_whole_slot/`(based·plain·plain_without_keyed — 마지막 것만 `_balances` 전체 칸이 나온다, 함수 `burn`) — 고칠 때 회귀 테스트로 옮길 것. 원인 위치(슬롯 정리 단계의 규칙)는 아직 찾지 않았다.

**다음.** 원인 규칙을 찾아, 옮길 수 없는 접근이 남아 있으면 구체 키 칸과 함께 전체 칸(또는 그 접근의 unfilled 사유)을 남기게 한다.

**2026-12-10 조사.** 원인 = `engine_api._derive_debug_slots` 2 단계(상태변수 스칼라)의 규칙 — 뿌리가 `compound_roots`(키 경로 칸이 하나라도
있는 뿌리)면 mapping·배열 전체 칸을 만들지 않는다(10-28 최초 복사 때부터, "원소 접근 칸이 없을 때만 전체 칸" 설계). 옮길 수 없는 접근은
라벨이 None 이 되어도 뿌리를 `scalars` 에 넣으므로, 전체 칸이 사실상 "옮길 수 없는 접근이 있다" 표시였고 구체 키 칸(죽은 코드의 것이라도)이
생기면 그 표시가 사라졌다. 영향은 완전성 표시뿐(입력·해석 무관). 옮길 수 없는 키에 사용자가 구체 키 칸을 더하면 실행이 그 값을 쓴다
(`temp/test_i33_dynamic_key.py`). 같은 날 키 식 바꿔 쓰기(`evaluation/KEY_REWRITE_DESIGN.md` §1)로 옮길 수 있는 접근이 늘었고, 바꿔 쓴 칸을
만들 때는 같은 뿌리에 "먼저 쓰여" 바꾸지 못한 문맥이 있으면 새 칸을 만들지 않아 이 결함을 키우지 않게 했다. 남은 수정(옮길 수 없는 뿌리를
기록해 2 단계 규칙에서 빼기)은 미적용.

**수정(2026-12-10, 사용자 승인).** `untranslatable_roots` — 어느 칸으로도 옮기지 못한 접근(동등 라벨도 없음, 또는 먼저 쓰여 동등이 아님)이 남은
상태변수 뿌리는 키 칸이 있어도 전체 칸을 남긴다(생성기가 채우지 못해 `whole_mapping` → partial). 순수 대입 `m[k] = v` 의 왼쪽은 읽지 않으므로
세지 않는다(`pure_lhs`) — 그 뿌리를 참조 상태변수(`scalars`)로도 넣지 않아, 쓰기만 하는 callee 접근 때문에 전체 칸이 생기던 예전 과대근사(ve `_addTokenToOwnerList`)도 없앴다. 키 식 바꿔 쓰기 때 넣은 임시 규칙(먼저 쓰인 문맥이 있는 뿌리엔 새 칸을 만들지 않음)은 이 수정으로 대체했다.
파일럿 d2-a.6: 드러난 옮길 수 없는 읽기 — SushiToken `numCheckpoints`, VotingEscrow `slopeChanges`, ve `slope_changes`(전부 이미 partial 이던 케이스). 케이스 full 112 → 115(182 케이스 기준, 쓰기만 하던 전체 칸이 사라짐: ve `_transferFrom` 등).
회귀 `temp/test_key_rewrite.py`(burn · writeOnly).

### I48. 자기 주소로 하는 저수준 호출(call·delegatecall·transfer·send)의 상태 변화를 모델링하지 않는다 — `address(this).call(…)` 뒤 상태가 입력 그대로 (2026-12-16) — 한계(사용자 결정: 고치지 않음, DECISIONS C-2 넓힘)

재현(VERIFY_I-2026-12-14-161 §4, 검증 세션 엔진 재현, 엔진 HEAD 51cdbe0): bal [10,10] 에서 `address(this).call(abi.encodeWithSignature("pay(uint256)", 5))` 를 돌리면
IQDebug 출구 bal 은 [10,10] 이다. 실제로는 호출이 성공해 bal = 5 다.
원인: `Evaluation.evaluate_member_access_context` 의 주소 내장 멤버 길(3-A AddressSet)은 call·delegatecall·staticcall 결과를 (bool ⊤, returndata 심볼)로,
send 를 bool ⊤ 로, transfer 를 None 으로 돌릴 뿐 호출 대상의 상태 효과를 두지 않는다. 대상이 자기 자신이면 자기 함수·receive·fallback 이 자기 storage 를
바꿀 수 있으므로 비건전하다. staticcall 은 상태를 바꿀 수 없어 해당하지 않는다. I-157 전부터 있던 동작이다(회귀 아님).
범위(사용자 결정 2026-12-16, DECISIONS C-2 넓힘): "외부 호출을 거쳐 대상 계약으로 다시 들어오는 호출이 만드는 상태 변화는, 다시 들어온 함수가 같은 함수든 다른 함수든 모델링하지 않는다. 다른 계약이 대상을 다시 부르는 경우와 대상이 자기 주소로 저수준 호출(call·delegatecall·transfer·send)을 하는 경우가 여기에 든다. 소스에 직접 적힌 내부 호출, this.f(), I(address(this)).f() 는 해석한다."
다른 계약을 거쳐 대상으로 다시 들어오는 재진입도 같은 문장에 든다(외부 코드가 없어 원래부터 모델링하지 않았다).
풀이(2026-12-16 덧말, 출처: 검증 세션 풀이 — 논문 세션 P-105, LOG_impl I-162 덧붙임. 뜻을 바꾸지 않는 풀이이며 사용자 확정 문장은 고치지 않는다): 수신자가 정적으로 this 로 보이지 않는 호출(예: 자기 주소를 담은 변수로 부르는 I(self).f() — self_cast_receiver 는 값으로 this 를 담은 변수를 보지 않음, D2-47)은 외부 호출로 다루므로 첫 절(외부 호출을 거쳐 대상 계약으로 다시 들어오는 호출)에 든다.
규모(선정 2,653 함수, 엔진 없음, solc AST 걸음 — LOG_impl I-2026-12-14-161, `evaluation/reviews/runlogs/I-2026-12-14-161/addrthis_static.json` a45b01b3d42f):
`address(this)`·`payable(address(this))` 수신자의 call 0·transfer 0·send 0, delegatecall 2 자리(2 함수, Multicall.multicall). Multicall 은 상태변수가 없는 abstract 라
바뀔 자기 상태가 없어 실험 영향은 0 이다(검증 세션 확인). 같은 걸음에서 staticcall 은 9 자리(해당 없음).
정밀한 고침 설계(나중 작업의 출발점, 지금 구현하지 않음):
1. call·delegatecall 의 데이터가 정적으로 풀리면(`abi.encodeWithSignature("리터럴")`·`abi.encodeWithSelector(this.f.selector, …)`·`abi.encodeCall(this.f, …)`)
   그 시그니처의 자기 함수를 this.f() 처럼 실행한다.
2. 맞는 함수가 없으면 fallback 을 실행하고, fallback 도 없으면 호출이 실패한다(상태 그대로, 결과 false).
3. 안쪽 실행이 revert 할 수 있으면 상태는 실행 뒤 상태와 호출 전 상태(되돌림)의 join, 결과 bool 도 그에 맞춘다.
4. transfer·send 는 receive(없으면 fallback)를 실행한다. 둘 다 없으면 transfer 는 revert, send 는 false 이고 상태는 그대로다.
5. 데이터를 정적으로 모르면 변경 가능한 상태변수 전체 ⊤(D2-37 미구현 요약과 같은 장치).
초안(wip, 5 번만 — 늘 상태 ⊤, 엔진 실행·시험 없음): `evaluation/reviews/runlogs/I-2026-12-14-162/wip/` Evaluation.py 668d7854f3a3 · IReturnKey.py 5cd60ba9ba72.
수신자 판정 `IReturnKey.self_address_receiver`(I-161 의 바깥 형변환 규칙과 반대쪽 — 바깥이 address·payable 이고 벗기면 this)와
상태 ⊤ 함수 `Evaluation._havoc_mutable_state` 는 정밀한 고침에도 그대로 쓸 수 있다. 엔진 파일은 HEAD 판으로 되돌렸다(LOG_impl I-2026-12-14-162).
경위: 사용자는 처음 "엔진 고침"(자기 주소 저수준 call·delegatecall 뒤 상태 ⊤)을 골랐다가 범위를 다시 물었고, "fallback 이 없으면 상태는 그대로일 수 있지 않나" 와 "외부 호출로 내 상태가 바뀌는 재진입도 모델링하지 않았다" 를 짚은 뒤 한계로 바꾸었다.

### I47. IReturn 키 규칙이 `payable(x)` 를 메서드 호출로 본다 — `IFace(payable(x)).f()` 의 키가 `IFace().f()` 로 묶인다 (2026-12-16) — 기록(사용자 결정: 고치지 않음, 영향 0)

꼴: 외부 호출의 수신자 식 안에 `payable(x)` 가 있고, 그 밖에는 형변환 아닌 호출이 없는 interface 호출(`IERC20(payable(a)).balanceOf(u)`).
원인: visitor 는 `payable(x)` 를 `PayableFunctionCallContext` 호출 모양(function = 식별자 `payable`, 문맥 없음)으로 만든다. `Interpreter/Semantics/IReturnKey.is_cast` 는
`TypeConversion` 문맥이나 `IdentifierExpContext` 함수 이름이 타입 이름일 때만 형변환으로 보므로 `payable(x)` 를 형변환으로 보지 않고,
`has_method_call` 이 참이 되어 `receiver_key` 가 원문 대신 `IFace()` 를 낸다. 그래서 수신자가 서로 다른 두 호출이 한 칸으로 묶일 수 있고,
하네스 짝짓기(cg2_callsite — 칸의 수신자 글을 원문 호출식과 짝지음)가 원문 `IFace(payable(a))` 를 찾지 못할 수 있다.
DECISIONS D2-23("@IReturn 키의 캐스트 수신자는 기본 타입·인터페이스 캐스트의 중첩을 받는다") 과 어긋난다 — `payable(x)` 는 주소 형변환이다.
생성기 d2-b.17(DECISIONS 27-66)은 키를 엔진 규칙에 맞추므로 이 규칙도 그대로 따른다(`ast_conds._has_engine_call`). 자기 캐스트 판정(D2-47 `self_cast_receiver`)은 payable 을 형변환으로 벗긴다.
규모(선정 2,653 함수, 엔진 없음, solc AST 걸음 — LOG_impl I-2026-12-14-158, `evaluation/reviews/runlogs/I-2026-12-14-158/payable_static.json` 9f25647ae9cc):
payable 때문에만 IFace() 키가 되는 IReturn 칸 후보(view·pure, 결과 씀)가 있는 함수 0, 그중 다른 수신자가 한 칸으로 묶이는 함수 0, 하네스 짝짓기에 닿을 수 있는 함수 0.
수신자에 payable 이 든 interface 호출은 4 자리(4 함수)뿐이고 모두 nonview 이거나 결과를 버려 칸 키가 생기지 않는다 — 이 데이터셋에서 영향 0.
고친다면: `is_cast`(또는 has_method_call)가 `PayableFunctionCallContext` 한 인자 호출을 형변환으로 보게 하고(코어 — Interpreter/Semantics), 키 `label` 은 지금처럼 `payable(x)`,
생성기 `_has_engine_call` 의 payable 예외를 함께 지운다. 엔진 변경이라 deps 재빌드·회귀·250 재생성 비교가 필요하다.
사용자 결정 2026-12-16: "payable 문제는 제안한대로 해줘"(검증 세션 권고 "KNOWN_ISSUES 기록만", 검증 세션 전달). LOG_impl I-2026-12-14-159.

### I46. 예약 주소 id 가 실제 주소 값과 겹친다 — `0x…01`·`0x…64`·`0x…65` = this·tx.origin·msg.sender 기본값 (2026-12-15) — ✅ 2026-12-17 해결(v18 적용)

주소 리터럴의 id 는 그 160 비트 값이고(DECISIONS 26), 예약 기호 id 는 1 address(this) · 100 tx.origin 기본값 · 101 msg.sender 기본값이다.
그래서 소스의 주소 상수 `0x0000000000000000000000000000000000000001`(ecrecover precompile)·`…0064`·`…0065`, 또는 화면에서 넣은 `0x1`·`0x64`·`0x65` 는
엔진에서 this·tx.origin·msg.sender 기본값과 같은 주소가 된다. 26-2 는 주소 → 정수 변환에서 예약 id 를 ⊤ 로 보지만, 같음 비교·mapping 키는 같은 주소로 본다.
화면은 이런 값을 받되 경고를 띄운다(사용자 결정 2026-12-15, `evaluation/ADDRESS_INPUT_DESIGN.md` §2-7, LOG_impl I-147). 겹침 자체를 없애려면 엔진 id 체계(코어)를 바꿔야 한다.
표본 데이터셋의 소스 상수 중 이 값은 아직 세지 않았다.
(2026-12-16 갱신, 사용자 결정 안 B, LOG_impl I-2026-12-14-155, ADDRESS_INPUT_DESIGN §7) 엔진은 빈 msg.sender·tx.origin 을 이제 ⊤ 로 둔다 — 100·101 은 엔진 기본값이 아니라
화면이 두 칸에 미리 채우는 값(그리고 생성기 이전 판·사용자가 넣는 값)이다. 겹침은 이 값을 쓸 때 그대로 남는다(미리 채운 값을 지우지 않으면 예전과 같은 겹침).
화면 경고는 호출자 두 칸에서 100·101 에 띄우지 않고(자기 칸 기본값·"호출자 = 원 발신자" 는 뜻 있는 값), 다른 주소 칸과 1(this)에는 띄운다(§7-3).
(2026-12-17 갱신, 크기 — 검증 세션의 정적 상한, runlogs/V-2026-12-17-1/scan_addr1.py b28d6c622599) 선정 2,653 가운데 주소 1 상수에 닿는 함수 20, 그 길에 this 도 있는 함수 4 이고 넷 다 Yul 미지원이라 엔진이 돌리지 않는다. 0x…64·0x…65 는 세지 않았다. 입력 쪽(runlogs/V-2026-12-17-1/count_id1.py e0187d6fb1e5): 2,653 케이스에서 번호 1 인 별칭은 self 하나뿐이고(lit 별칭이 1 인 케이스 0), self 를 입력에 쓰는 케이스는 많아야 57 이며 그 가운데 주소 1 상수에 닿는 함수는 0 이다. 그래서 실험 2,653 의 결과가 이 겹침으로 바뀌는 함수는 없다. 사용자 결정으로 고친다(아래).
(2026-12-17 해결, v18 적용 — 사용자 결정 "2번은 한계 까지는 아닌것 같은데 더군다나 실험 함수가 이때문에 달라지는게 없으면 디폴트 주소 그냥 밖기만 하면 되는거 아니야?") address(this) 의 번호를 실제 주소와 겹치지 않는 상수 `Domain/AddressSet.py` THIS_ADDRESS = 0xf104d9013875ebcd124b5eda47022de8b004b8c5 로 바꿨다. 번호를 쓰던 일곱 자리가 이 이름을 쓴다. 상수는 의존 소스 2,387 파일의 16진·십진 글과 겹치지 않는다(runlogs/I-2026-12-14-184/self_addr_check.py). 주소 칸에는 `this` 로 넣고 `0x1` 은 실제 주소 1 이다. 케이스는 고치지 않고 engine_values.for_engine 이 값과 칸 이름(`bal[address(1)]`)의 1 을 옮긴다(옮겨지는 케이스 2). 100·101 은 화면이 미리 채우는 보통의 입력 값이라 그대로다. 시험: temp/test_self_address.py(기대값 forge).
(2026-12-17 실측, 검증 세션, runlogs/V-2026-12-17-1/old_values_live.out·old_values_v18.out) `address(this) == address(1) ? 1 : 2`: 원래 엔진 [1,1], v18 [2,2], 실제 2.

### I45. 루프 노드 방문마다 환경 전체를 깊은 복사한다 — ve.merge evaluate ≈ 300 s (2026-12-12) — ⏸ 기록(사용자 결정: 일단 설계상 비용)

ve.merge(`19028:707:0`)의 evaluate 가 265–325 s 였다(d2-b.2·d2-b.3 입력, 인덱스 변수까지 전 범위인 입력 285.8 s). D2-44·45 뒤 d2-b.2 입력 104 s.
- 두 `_checkpoint` 루프(`for (uint i = 0; i < 255; ++i)`, merge 가 직접 한 번·`_deposit_for` 경유 한 번)가 각각 조건식 지연 d = 255 그대로 노드 35 개를 255–260 회씩 방문한다(W_MAX 강제 widening 없음, narrowing 30).
- 방문당 시간은 방문 순번과 무관하게 일정하다(환경 크기도 그대로).
- cProfile(`runlogs/I-2026-12-12-66/merge_b2.prof`): transfer 18,044 회에 `copy_variables` 140,315 회 — 노드 방문마다 환경 전체 깊은 복사 약 7.8 회(전이·간선 흐름·합류·비교·스냅샷). 비율은 복사 48 %, ⊥ 검사(`is_bottom_env`) 11 %, 나머지 join.
- 이 비용은 지연 widening 의 반복 수 자체가 아니라 방문당 구현 비용이고 모든 루프에 공통이다(환경 크기 × 방문 수).
- 복사를 없애도(추정 2–3 배) 30 s 측정 기준(DECISIONS C-20) 안에는 들지 않는다.

F0 기록의 0.08 s(⊥ 노드 14/20)는 엔진 오해석이 아니다. F0 기본 입력은 규칙 A 인덱스 변수 칸에 값 하나(0)를 넣는데(`f0_measure._index_value`),
ve.merge 의 `_from`·`_to` 가 둘 다 0 이라 `require(_from != _to)` 에서 항상 revert 한다(Solidity 에서도 `merge(0, 0)` 은 revert). 지금 엔진도 F0 와
같은 순서로 돌리면 0.14 s·⊥ 노드 14/20(`runlogs/I-2026-12-12-66/f0_exact.log`). 12월 5일 커밋(b40c323) 엔진에 인덱스 변수까지 전 범위인 입력을 주면
루프를 다 돌아 114 s(`old_engine_b40c323_f0.log`) — 그 사이 ⊥ 를 없앤 엔진 변경은 없다.
- 그러므로 F0 시간 분포(p50·p99)는 케이스 입력의 시간 추정으로 쓰기 어렵다 — 인덱스 변수 0 이 진입 검사를 막아 본문을 돌지 않는 함수가 섞여 있다.
- F0 기록 중 partial_bottom_nodes > 0 인 함수: 2,362 개 중 260 개(그 evaluate p99 34.0 s, 나머지 2,102 개 p99 12.5 s).
- 사용자 결정(DECISIONS C-22): 일단 설계상 비용으로 둔다. 전수 점검(27-45 (아))의 시간 분포를 본 뒤 다시 판단한다.
- 진단 중 드러난 값 버그 둘은 D2-44·D2-45 로 고쳤다.

### I44. 기준점 규칙 밖의 검사 실패 — 칸+파라미터 대 칸·칸끼리 불변식 (2026-12-12) — 한계(기록)

기준점(27-31)은 칸(또는 칸 길이) 대 상수의 직접 비교만 통과 쪽으로 맞춘다. 다음 꼴은 규칙 밖이라 B0 가 입구에서 되돌려질 수 있다(baseline ⑶, VERIFY_B-2026-12-12-38 §4): AgriUTToken `require(_balances[_to] + _value <= _totalSupply)`(칸+파라미터 대 칸), VotingEscrow.withdraw `_totalSupply -= value` 의 underflow(칸끼리 불변식 — 사용자 잔고 합 ≤ 총량). 관계 제약을 푸는 것은 정수 관계 변형(27-15 (ㄷ), 채택 안 함)·솔버(27-14 로 중단)의 영역이라 한계로 적는다 — 사용자 결정 2026-12-12(VERIFY_B-38, 검증 세션 전달).

### I43. value 전송에서 잔고 부족 revert 를 모델링하지 않는다 (2026-12-12) — 한계(논문 범위 밖, unsupported eth_transfer)

`.transfer(amount)`·`.send`·`call{value: v}` 에서 엔진은 대상 잔고를 보지 않고 성공으로 본다. 구체 실행은 잔고가 모자라면 되돌린다(Staking.unstake·SpaceMonkey — 잔고 칸도 없다). ~~생성기는 잔고 칸 없는 value 전송을 `value_transfer_balance`(by tool) 빈칸으로 드러낸다(DECISIONS 27-40 (아)).~~ **2026-12-12 사용자 결정(DECISIONS 27-46)**: 이번 논문은 ETH 송금·수신을 모델링하지 않는다 — 폐포에 ETH 를 보내는 코드가 있는 함수는 `unsupported(eth_transfer)` 로 비교에서 빼고 한계로 보고한다. 엔진의 잔고 부족 revert 모델링(코어)은 하지 않는다.

### I42. Yul 의 caller·address·selfbalance 가 기존 입력과 이어지지 않는다 (2026-12-12) — ⏸ 보류(파일럿 필요 0)

YulEval 은 `caller`·`address`·`selfbalance` 를 `_VALUE_TOP`(⊤)으로 둔다 — msg.sender·address(this)·address(this).balance 입력과 잇지 않는다. 잇는 것은 YulEval(코어) 수정이다. 시범 100 함수 폐포에서 필요한 곳은 caller 1(Consideration.fulfillAdvancedOrder — 27-41 로 정적 unsupported)뿐이라 미룬다(LOG_impl I-60, DECISIONS 27-42).

### I41. IReturn 키가 캐스트 수신자의 인자를 버린다 — `IKeep3rV1Helper().getQuoteLimit()` (2026-12-12) — ⏸ 기록(지금 영향 없음)

엔진 IReturn 키의 수신자가 호출 결과를 캐스트한 꼴이면(`IKeep3rV1Helper(KP3R.KPRH()).getQuoteLimit()` 류) 캐스트 안의 식이 빠진 원문 `IKeep3rV1Helper().getQuoteLimit()` 이 된다. 다른 주소를 같은 인터페이스로 캐스트한 두 호출이 한 칸으로 겹칠 수 있다(값 하나 강제 — DECISIONS 27-35 가 피하려는 꼴). 생성기의 AST 호출 기록(`ast_conds._raw`)은 인자를 넣은 원문이라 이 키와 맞지 않아, 인자 차이 판정에서도 빠진다(시범 IReturn 키 60 중 이 1 건, LOG_impl I-48 (d)). 시범에서는 호출 지점이 하나라 영향이 없다. 고칠 때는 엔진 키에 캐스트 안 식을 남기는 쪽(엔진 `IReturnKey`)이 근본이다 — 검증 세션 지적(VERIFY_I-2026-12-12-48 (다)).

### I40. callee 안에서 `this.x()` 로 부르는 public getter 는 칸이 없다 — 말없이 full 가능 (2026-12-12) — ⏸ 보류(고칠 방식 미정)

public 상태변수 getter(본문 없는 자동 함수)는 칸 도출이 따라가지 않는다. 대상 함수 본문에 `this.total()` 이 있으면 본문 글자 참조로 전체 칸 `total` 이 생겨 덮이지만,
callee 안(`_cg()` 안 `this.total()`)이면 칸도 감사 기록도 없다(검증 세션 VERIFY_I-2026-12-12-33 권고 1). 회귀 `temp/test_slot_audit.py` cgt 가 지금 동작을 고정한다.
고칠 방식(getter 를 그 상태변수 읽기로 보고 칸을 낼지, D2-37 요약과 맞출지)은 엔진 실행 의미 확인과 함께 정한다 — `evaluation/SLOT_COVERAGE_DEFINITION.md` §4 한계 5.

### I39. 지역 storage 포인터를 다른 지역 포인터(의 접근)로 묶으면(`Q storage r = p;`, `R storage r = p.rs[u];`) 그 포인터를 거친 접근이 버려진다 (2026-12-12) — ✅ 2026-12-15

`pointer_bindings` 는 묶음 오른쪽을 진입 이름으로 옮긴다. callee(strict) 에서 오른쪽이 지역 포인터 `p` 면 옮길 수 없고, 뿌리도 정할 수 없어(`uroot_of` 가 상태변수·uroot 파라미터만 본다) 묶음이 빠진다.
`r.b` 는 칸도 빈칸 표시도 없다 — 감사가 `dropped_storage_ref` 로 잡는다(회귀 `test_slot_audit` alias, LOG_impl I-35 에서 찾음). 대상 함수(깊이 0)에서는 지역 이름을 그대로 적어 이 꼴이 아니다.
고치려면 포인터 묶음을 포인터의 묶음으로 이어야 한다(D2-30 (b) 의 합집합을 전이적으로). 파일럿·전체 데이터셋 감사에서 건수를 보고 정한다.

(2026-12-15 정정, LOG_impl I-143) 위의 "대상 함수(깊이 0)에서는 이 꼴이 아니다" 는 틀렸다. 깊이 0 에서는 라벨이 지역 이름 그대로(`proposal.receipts[voter]`)라 뿌리 분류가 없어(classify None) 역시 묶음이 빠진다. 감사 v6 의 dropped 19 중 GovernorAlpha 6·GovernorBravoDelegate 4 가 이 꼴(`Proposal storage proposal = proposals[proposalId]; Receipt storage receipt = proposal.receipts[voter];`)이고, 깊이 0 인 _castVote·castVoteInternal 대상도 칸이 없었다. 칸 없는 receipt.hasVoted 를 엔진은 [0,1](⊤)로 읽었다(건전, 입력 자리 없음).

**해결 (2026-12-15, 사용자 결정 "고친다 (추천)", DECISIONS 27-64, LOG_impl I-144).** `pointer_bindings` 가 오른쪽 뿌리가 다른 지역 포인터인 묶음을 미뤄 두었다가 그 포인터의 묶음마다 치환해 다시 옮긴다. 옮길 수 없으면 뿌리 전체 칸(G2)이다. 서로 닿는 순환(`r = p; p = r;`)만 예전처럼 버려짐으로 남아 감사가 잡는다. 회귀 `test_slot_audit` alias(기대값 뒤집음)·gv(깊이 0)·gvc(callee)·gu(G2)·cy(순환). 생성기 d2-b.16.

### I38. 동적 배열 원소 안의 mapping 은 원소 입력 형식이 받지 못한다 (2026-12-11, 2026-12-11 범위 좁힘 — DECISIONS 27-25) — ⏸ 보류

원소 안 배열은 27-25 (가)로 원소 목록이 되었고, 남는 것은 원소 안 mapping(`qs[i].m[k]`)이다. mapping 은 원소처럼 0 부터 다 채울 수 없고 키 칸이 따로 있어야 해서 배열 칸의 원소 형식(`arrayElements`)에 넣지 않았다.
- 접근을 진입 이름으로 옮길 수 있으면 예전 원소 칸 `qs[i].m[k]` 을 둔다. 생성기는 첫 index 를 0..2 로 바꿔 `qs[0].m[k]` … 를 채우고 바깥 길이 행 3 을 낸다. mapping 에는 길이가 없으므로 하네스 위치와 맞는다. 리터럴 바깥 index(`qs[5].m[k]`)도 길이 행 index + 1 을 낸다.
- 어느 index 든 옮길 수 없으면(callee 지역 `qs[jj].m[k] = v` 포함, 27-25 (다)) 전체 칸 `qs` 에 원소 형식을 붙이지 않고 빈칸 사유 `elem_inner_mapping`(tool)으로 둔다 — 케이스는 partial.
- 원소 안 mapping 의 값이 다시 배열인 꼴(`qs[i].m[k][j]`)은 그 안쪽 배열 길이 행이 없다(파일럿 0 건).
고치려면 원소 형식에 mapping 키 칸(원소마다 mapping 규칙, INPUT §3.2)을 넣어 엔진·생성기·화면이 함께 받아야 한다.

관찰(이번 변경과 무관한 기존 동작): 리터럴 index 로 길이 밖 원소를 **읽으면**(`values[5]`, 원소 3 개) 엔진은 revert 를 확정하지 않고 정상 종료 "도달 가능" 으로 둔다(건전한 쪽 — 값만 ⊥, `Storage.read`; 쓰기는 경계 검사로 revert 를 확정한다). 회귀 `temp/test_dyn_array_slot.py` 를 만들며 봤다.

### I37. 먼저 쓴 칸을 다시 읽어도 index 가 접근 전에 쓰였으면 전체 칸이 생긴다 — 27-22 의 보수(과대 partial) (2026-12-11) — ⏸ 보류

**사용자가 v21 에서 뺌(2026-12-20, "우선 네개만 고치는 방햐으로 가자.", DECISIONS D2-53).** 설계 `OPEN_ISSUES.md` 10.

(2026-12-11, DECISIONS 27-28) 이 경로로만 남은 mapping 전체 칸은 빈칸 사유 `entry_index_written` 으로 따로 센다 — 전체 데이터셋에서 건수를 보고 must-write 로 고칠지, 한계로 적을지 정한다. → 2026-12-20 검증 세션이 셈: 27 함수, 38 칸(이 사유만으로 partial 인 것 11). 정말 진입 값을 읽는 것 등 세 종류가 섞인 수다. 설계 `OPEN_ISSUES.md` 10.

DECISIONS 27-22 의 '먼저 쓰임' 판정은 index 가 읽는 진입 이름(`cnt`)이 접근 전에 쓰였는지만 본다. `cnt++; ids[cnt] = 1; return ids[cnt];` 처럼 그 칸을 같은 함수에서 먼저 쓰고 다시 읽으면
입력이 필요 없는데도 전체 칸 `ids` 가 남아 케이스가 partial(`whole_mapping`)이 된다(`temp/` 탐침 g5 로 확인). 파일럿 d2-a.10 에서는 GovernorAlpha(ee535697).propose 의 `proposals` 하나이고
그 케이스는 원래 dynamic_bytes 로 partial 이라 completeness 는 바뀌지 않았다. 건전성 문제는 아니다(과대 근사). 고치려면 '그 칸이 모든 경로에서 먼저 쓰였다'(must-write)를 알아야 한다 — 지금은 may-write 만 있다.

### I36. 효과 표에 없는 Yul 이름은 모두 control(사용자 정의 함수)로 분류된다 — 표 누락이 결손이 아니라 미지원으로 집계될 수 있다 (2026-12-11) — ⏸ 보류(사용자 결정)

`Interpreter/Semantics/YulEval.py` `builtin` 의 마지막 갈래는 `_ENV_GLOBALS`·`_MEMORY_STORAGE`·`_op_*`·`_VALUE_TOP`·`_NO_EFFECT` 어디에도 없는 이름을
`YulUnsupported("control")`(사용자 정의 Yul 함수 호출)로 멈춘다. 표에서 어떤 builtin 이 빠지면 그것은 엔진 결손인데도 "정해 둔 미지원 control" 로 집계된다(DECISIONS 27-21).
지금 표에 없는 이름은 `clz`(데이터셋 pragma 범위 밖 EVM)와 Yul 객체 전용 builtin(`loadimmutable`·`setimmutable`·`linkersymbol`·`memoryguard`·`verbatim_*` —
인라인 어셈블리에서 solc 가 거부)뿐이라, 컴파일되는 데이터셋 코드에서 실제 오분류는 없다고 본다(VERIFY_I-2026-12-11-02 §7). 근본 수정은 visitor 가 같은
assembly 블록의 `function` 정의 이름을 넘기고, 정의된 이름만 control·그 밖은 일반 ValueError(결손)로 두는 것이다 — 코어 수정이라 보류.
확인 방법(엔진 실행 없이): 케이스 `engine_check.first` 에 "builtin 효과 표에 없음" 이 든 케이스 수 — 0 이어야 한다(전체 생성 전에 센다).

### I35. 괄호로 감싼 접근의 바깥 index 를 놓친다 — `(m[a])[b]` (2026-12-10) — ✅ 2026-12-10

**증상.** ve `(ownerToOperators[owner])[_spender]` 에서 칸이 `ownerToOperators[owner]`(값이 mapping — "mapping 전체" 로 unfilled)로 잡히고
바깥 `[_spender]` 가 없다. 완전성 표시는 맞다(partial). 키 식 바꿔 쓰기 뒤 파일럿에서 `ownerToOperators[idToOwner[_tokenId]]` 로 드러났다
(ve `_transferFrom`·`merge`). **수정.** 원소 하나인 괄호(튜플) 식을 벗기는 `_ap_unparen` 을 접근 사슬(`_ap_spine`·`_ap_side_exprs`)·라벨(`_ap_label`·`lab`)에 넣었다. 해석은 원래 맞게 읽었다(`ops[o][sp]` 입력 false → 정상 종료 불가). 회귀 `test_key_rewrite`(I35).

### I34. bytesN 키 mapping 의 구체 키가 두 문자열로 갈린다 — 구체 키 입력 무시·별칭 정밀도 손실 — ✅ 2026-12-10

**증상.** `mapping(bytes32 => …)` 에 구체 키 칸(`bval[0x22…]`)을 입력해도 실행이 그 값을 쓰지 않고 ⊤ 로 본다. 소스의 리터럴 키
`m[0x22…] = 5` 뒤 `m[r]`(r = 0x22…)를 읽어도 같은 칸으로 보지 않는다(건전 — "정상 종료 가능" — 하지만 정밀도 손실).
**원인.** 정수로 평가되는 키(리터럴·디버그 입력 키)는 `_concrete_key` 가 10진 정수 문자열을, bytes32 값으로 평가되는 키는
`str(BytesSet)` = `BytesSet({0x22…}, size=32)` 를 만들었다. `Storage._coerce_key` 가 address 키에만 정수 → 주소 집합 맞춤을 했다.
**수정.** `_coerce_key` 가 bytesN 키 타입이면 정수(단일 구간 포함)를 그 크기의 BytesSet 으로 맞춘다(범위면 ⊤, ⊥ 는 ⊥).
`_key_point` 가 BytesSet 키 문자열을 alias 판정 값으로 읽는다(예전엔 None = 모든 칸과 겹칠 수 있음).
키 정규형은 여전히 `BytesSet.__str__` 이다 — 표시용 함수라 바꾸면 키가 깨진다는 점을 주의(작은 값은 10진으로 적는다, 양쪽이 같은 함수를 쓰므로 일치).
**발견.** 입력 생성기 키 바꿔 쓰기 설계 중 AccessControl 형 `_roles[getRoleAdmin(role)]` 시험(`evaluation/KEY_REWRITE_DESIGN.md` §3).
**회귀.** `temp/test_bytes_keys.py`(10 검사 — 수정 전 4 실패: 키 안 함수 호출·지역변수 키·bytes4 작은 값 키·리터럴 키 별칭).

### I31. 같은 코드·입력에서 실행마다 해석 시간(종료 여부)이 달라진다 — ✅ 2026-12-05

입력 없는 memory 구조체 배열 루프 `for (i = 0; i < rs.length; ++i) { R memory r = rs[i]; total = r.oi; }` 가 실행마다 1.6 s ~ 끝나지 않음
(transfer 207/519/621/…, `PYTHONHASHSEED` 고정해도 갈림). 원인: `memory_pointer` 가 숨은 index 변수 이름을 참조를 펼친 **사본**의 주소로
지어 반복마다 새 숨은 변수가 생겼다(바퀴마다 그때의 i 범위를 담은 새 칸 A=[0,0], B=[0,1], …, 옛 칸은 남음) → 환경이 계속 커져 수렴 실패,
해제된 주소가 우연히 재사용될 때만 멈춤. `id()` 를 순번으로 바꾸는 실험은 효과 없음(새 객체엔 새 번호) — 원인과 맞는다. 부수 원인:
`traverse_loop_nodes` 의 `set` 순회 순서(transfer 41/42). 수정: 이름 자리 = 원래 식, 주소 자르기 제거, 루프 노드 발견 순서 — DECISIONS D2-42.
외부 LLM 검토 동의. 결과 transfer 41 고정·0.1–0.3 s. 회귀 `temp/test_determinism.py`. 기존 회귀 34 통과. 남은 것 I32.
VotingEscrow `_delegate` 의 82–680 s 흔들림(I25 B5)과의 관계는 미확인(F0 기본 입력으로는 수정 전후 모두 1 s — 흔들림은 케이스 생성기 입력에서였다).

### I30. F0 비-Yul 실패 1–4 + 루프 밖 조건부 부수효과(I29) — ✅ 2026-12-04

조사·수정안은 몽키패치로 실제 실패 함수와 회귀 전체(34)를 먼저 확인한 뒤 적용했다. 최종 코드로 실패 함수 재실행은 F0 재측정에서(I31 뒤).
1. 주소 리터럴이 정수로 평가됐다(Harvester `getHarvestTransaction`, 예외 없는 오답 + 합류 시 merge 오류) — DECISIONS D2-38.
2. `this.f()` 가 구현 없는 함수면 예외(Lender `redeemInternal`) — 이름 호출과 같은 미구현 요약. DECISIONS D2-37.
3. 부수효과 검사 오탐(Aave Pool·BridgeLogic `mintUnbacked`, `uint256 unbacked = reserve.unbacked = reserve.unbacked + x;`) — DECISIONS D2-40.
   이 두 함수는 고친 뒤 옛 의존성 pkl 의 `(a = b) = e`(ReserveLogic) 에서 D2-35 의 새 오류로 멈췄다 → 엔진 지문 검사와 재빌드(D2-36).
4. memory 구조체 필드의 포인터를 위치 고정이 따라가지 못했다(Seaport `_applyCriteriaResolvers` — 고친 뒤 Yul enum 대입에서 멈춤) — DECISIONS D2-41.
5. (I29) 루프 밖 일반 문장의 조건부 부수효과가 버려졌다 — `total = a > 0 ? (b = 3) : 4;` 가 b·total 을 그대로 뒀다(예외 없음). 루프 밖 worklist
   경로가 문장 처리의 반환값(조건부 효과는 새 환경 객체)을 노드에 넣지 않았다. 데이터셋 해당 ProxyFactory 1 문장. — DECISIONS D2-39.
회귀 `temp/test_expr_fixes.py`(A–E 18 검사). 회귀 전체 34 통과(`test_transaction` T8 은 기존).

### I28. `**`·삼항·대입이 왼쪽 결합으로 파싱된다 — ✅ 2026-12-04

문법에 `<assoc=right>` 가 없어 `a = b = 9` 가 `(a = b) = 9` 로 묶여 대입이 예외 없이 사라졌다(Aave StableDebtToken `mint`·`burn`, ReserveLogic
`x = y = e` — F0 에서 ok 로 집계됐다). 중첩 삼항은 첫 조건이 참일 때만 실패(Counters `decrement`, F0 evaluate 실패 1), `2**3**2` 는 64.
재측정: Counters `decrement` ok, StableDebtToken 12·ReserveLogic 7 함수 ok. — DECISIONS D2-35, 회귀 `temp/test_assoc.py`(forge 실측값).

### I27. do-while 본문의 증분 편집이 조용히 틀린다 — ✅ 2026-12-04

D2-28 의 loop peeling 이 만든 루프 앞 사본 B′ 를 증분 수술이 고치지 않아 옛 문장이 남았다(`t = 1` → `t = 7` 수정: 증분 [1,7] / 새 분석
[7,7], 추가·삭제도 같음, 예외 없음). 꼬리 `} while (c);` 수정은 delete+add 로 가 do_end 를 지우고 실패했다. `update` 가 B′ 를 떼고 B 만
수술한 뒤 다시 만든다. 꼬리 조건 수정은 in-place. — DECISIONS D2-34, 회귀 `temp/test_do_while_incremental.py`(증분 ≡ 새 분석 13 경우).

### I26. 루프 본문 안 안쪽 루프의 머리·출구가 착지 노드로 샌다 — ✅ 2026-12-04

F0(d1-c.6, 전 범위 입력)에서 S3 위반 3 함수(Comptroller·ComptrollerG7 `claimComp`, Rewards `claimAMPT` — d1-c.6 에서 처음 성공해 처음 검사됨).
while·for 머리·출구가 감싸는 블록의 `is_loop_body` 를 물려받지 않아, 바깥 루프 본문 안에서 안쪽 루프 출구 → if_join → 본문 안 다음 if 조건
(후속 2)으로 land closure 가 샜다. 루프 본문 안 try/catch 에서 예전에 고친 것과 같은 결함. 재측정 세 함수 ok. — DECISIONS D2-32, 회귀
`test_nav_symmetry`("loop in if in loop" — 수정 전 S3 로 실패 확인).

### I8. 블록이 헤더 줄에서 닫히면 착지 노드 둘 — ✅ 2026-12-04

`} catch {}`(IncentiveController `updateOracle`, F0 d1-c.6 의 S2 위반 1 함수)만이 아니라 `if (c) {}`·`} else if (c) {}`·`while (c) {}` 도
같았다 — 블록을 닫는 merge·loop_exit 노드가 마지막 `}` 줄 = 조건 헤더 줄에 놓인다. 그 노드는 착지하지 않고 통과한다(탐색 규칙). 재측정 ok.
— DECISIONS D2-33, 회귀 `test_nav_symmetry`(한 줄 빈 블록 4).

### I9. 코드 줄의 ANTLR 구문 오류가 콘솔에만 찍힌다 — ✅ 2026-12-04

코드 줄의 렉서·파서 오류를 모아 `GrammarGapError`(엔진 내부 실패, `SourceError` 아님)로 올린다(`Utils/Helper.generate_parse_tree`). 해석하는
코드는 solc 게이트를 통과했으므로 ANTLR 오류는 우리 문법·문맥 판정의 결손이다. 드러난 숨은 오류 둘을 고쳤다: do-while 꼬리 `} while (c);`
(문맥 `doWhileWhile`), 데이터셋 13 타깃의 함수 안 단독 블록 `{ … }`(문법 `interactiveBareBlock`, 문맥 판정의 키워드 단어 경계).
고친 뒤 데이터셋 415 타깃 분석 예외 0. — DECISIONS D2-29, 회귀 `temp/test_grammar_gap.py`.

### I21. 도달 불가 경로·bytesN 값 표현 — ✅ 2026-11-26

배열 진입 길이를 "입력한 원소 수"(기본 0)로 바꾸자 도달 불가(⊥) 경로가 자주 생겨, 이전부터 있던 결함이 드러났다. 모두 이전 코드에서도
같은 입력(길이 0 을 직접 입력)으로 재현됐다.

- **루프 탈출 요약이 도달하지 않은 본문 노드를 빈 env 로 평가**: `for (i < arr.length) require(arr[i] != c);` 에서 길이 0 이면
  `'arr' may not be declared`. `Engine._fixpoint_impl._pred_src` 가 도달하지 않은 루프 노드에 `{}` 대신 None(제외)을 준다.
- **도달하지 않은 안쪽 루프가 "loop nodes not interpreted" 로 멈춤**(ComptrollerG7.claimComp): 미해석 노드를 ⊥ 로 판정할 때 선행이
  먼저 판정되기를 기다려, 서로 순환하는 노드들이 끝내 판정되지 않았다. 수렴 후에는 "도달한 선행의 feasible 흐름이 없으면 도달 불가".
- **bytes32 배열 원소 기본값이 문자열 심볼**이었다(mapping 값은 BytesSet ⊤). push 값이 반영되자 경로마다 BytesSet·문자열이 섞여 join 이
  깨졌다(ERC721 `_holderTokens`). 원소 기본값 = BytesSet ⊤.
- **bytesN 칸에 정수 구간이 저장**됐다(경로에 따라 같은 칸이 구간·BytesSet). `coerce_to_declared` 가 선언 bytesN 이면 BytesSet 으로
  맞춘다(한 값이면 그 값, 아니면 ⊤). 덤으로 EIP712 `_domainSeparatorV4`·Seaport `_domainSeparator` 의 "cannot join BytesSet with Interval" 4 함수가 풀렸다.


### I5·I7. 의존성 빌드·분석 실패 — ✅ 2026-11-25

새 데이터셋 빌드에서 미완 83 타깃(선정 함수 913)이었다. 단위마다 첫 오류로 나누고 최소 예제로 재현해 고쳤다. 지금 415 / 415 Complete.

- **A. 본문이 빈 한 줄 함수**(`constructor() {}` 뒤의 선언, I7). `find_contract_context` 가 줄 안의 `{`·`}` 순서를 보지 않고 개수로 세어
  `contract C {` 를 닫힌 것으로 봤다 → 괄호 순서를 보는 `_enclosing_open_brace_line` 을 쓴다.
- **B. 여러 줄 enum.** 슬라이서가 멤버를 한 줄로 합치면서 레코드 끝 줄을 첫 줄로 적어 뒤의 선언이 한 줄씩 밀렸다(ErrorReporter 의 `event Failure`).
- **C. 소수 상수**(`0.95 * 1e27`). 리터럴만으로 된 식을 Solidity 처럼 유리수로 계산한다(`_fold_literals`). `1 / 2 * 4` = 2.
- **D. 뒤에 선언된 타입**(struct·enum·interface·contract, Aave `DataTypes`). 줄 분석 전에 소스 전체의 선언을 먼저 등록한다
  (`Analyzer/Declarations.py`, `analyze_source`·`update`·레지스트리). 서로를 쓰는 인터페이스처럼 순서로 풀 수 없는 경우도 된다.
- **E. 여러 줄 Yul `for`**(`} lt(i, n) {` · `} {`). 그 줄을 새 블록으로만 세어 assembly 가 끝나지 않았고, 뒤의 함수가 Yul 로 읽혔다
  (`else: target join not found` 도 이것). 오류 없이 Complete 로 판정되는 경우도 있었다.
- **F. 파일 수준 상수**(`uint256 constant OneWord = 0x20;`). 파일 수준에 등록하고 값은 읽을 때 계산한다(`ContractAnalyzer.file_constant`).
- **G. 컨트랙트 뒤의 `pragma`·`import`.** 앞 줄의 함수 컨텍스트가 남아 문장으로 읽혔다.
- **H. 배열 초기화**(`uint256[2] a = [1, 10000]`). 상태변수 초기화식은 진입값이 아니라는 원칙(⊤)을 모든 타입에 적용한다.

함께 고친 것: 1단계에서 struct 선언을 세션 사본에서 공유하게 해 **실패한 편집이 원래 세션의 선언을 바꿀 수 있었다** — 선언도 사본에서 함께 복사한다.


### I17. `this.f()` 의 callee 가 호출자의 `msg.sender` 를 쓴다 — ✅ 2026-11-16

`this.f()` 는 메시지 호출이라 callee 안의 `msg.sender` 는 컨트랙트 자신이어야 하는데, `Engine._interpret_callee_body` 가
호출자 환경의 전역(`msg.*` 포함)을 그대로 넘겼다. 그래서 `require(msg.sender == address(this))` 가 거짓 → EXIT ⊥
(거짓 unreachable), 반대로 callee 의 `require(msg.sender == owner)` 는 호출자 기준으로 통과해 실제로는 revert 하는 경로를
도달 가능으로 냈다(거짓 reachable). 1차 외부 검토(2.1절)가 지적해 실측으로 확인했다. 이제 `invoke_callee` 가 호출 종류를
`frame_kind` 로 넘기고, `kind == "this"` 이면 callee 프레임의 `msg.sender = address(this)`(symbolicAddress 1), `msg.value = 0` 으로
두며, 복귀 시 callee 의 `msg.*` 를 호출자에게 되쓰지 않는다(호출자의 값은 그대로). 내부 호출은 같은 프레임이라 바꾸지 않는다.
남은 한계: `this.f{value: x}()` 의 값 전달은 미지원(0). 타깃 486 중 `this.f()` 는 4 파일 5 회. 회귀: `temp/test_this_context.py`.

### I1. 증분 `update` 가 `⊥` 를 낸다 — ✅ 2026-11-16

원인은 줄 메타가 아니라 삭제 수술이었다. `DynamicCFGBuilder.delete_cfg_range` 가 지운 구간 뒤의 노드 중 공유
sink 를 모두 버렸는데 함수 EXIT 도 포함돼, 함수 끝 `}` 바로 앞 문장·블록을 지우면 앞 노드가 EXIT 에 다시 이어지지
않았다. 원래 사례(앞 추가 + 뒤 삭제)는 그 한 경우다. 이제 지운 문장의 제어 효과(require/assert → ERROR,
return → RETURN, break → loop exit)만 빼고 EXIT 로 흘러 지나가는 간선은 잇는다. 회귀: `temp/test_delete_fallthrough.py`.

### I13. 루프 안 블록을 지우면 바깥 루프가 통째로 사라진다 — ✅ 2026-11-16

삭제 구간 `descendants(entry) ∩ ancestors(exit_)` 가 exit_ 에서 멈추지 않아, 블록이 루프 안이면 바깥 루프 back edge 의
사이클 전체가 들어갔다(루프 안 if 삭제 → 함수 전체 ⊥). 반대로 블록 안 `return` 처럼 exit_ 에 닿지 않는 노드는 빠져
고아로 남았다. `DynamicCFGBuilder._delete_region` 이 entry 에서 따라가되 sink 로 가는 간선(return·revert·require/assert
실패)은 따라가지 않고, break·continue 노드와 exit_ 에서는 멈춘다. 블록 밖으로 나가는 간선은 이 둘뿐이다(sink 간선을
만드는 빌더는 return·revert·require·assert 넷). 단일 진입 검사로 새는 경우를 수술 실패로 올린다.

### I14. 감싸기·벗기기가 조용히 틀린다 — ✅ 2026-11-16

`x;` → `if (c) { x; }`(감싸기)는 diff 가 "if 헤더 추가"만 내 `x` 가 if 밖에 남았고, 반대(벗기기)는 "if 헤더 삭제"가 블록
전체를 지워 `x` 도 사라졌다. diff 가 텍스트가 같은 `x` 를 equal 로 짝지었기 때문이다. `incremental.diff_records` 가
추가·삭제된 블록 헤더 안의 equal 레코드를 delete + add 로 낸다 — 모든 op 가 연속 범위 하나만 건드린다. 블록 범위는
레코드에서 구한다(어떤 레코드도 덮지 않는 줄 = 단독 `}`). 못 구하면 `IncrementalSurgeryError`.

### I15. `} else {` 삭제가 줄을 하나 더 지운다 — ✅ 2026-11-16

else·else-if 절 삭제가 `ok` 로 끝나면서 엔진 줄 공간을 소스보다 한 줄 짧게 만들었다(`if_join` 이 `line_info` 에서 사라지고,
그 뒤 if 아래 추가가 `No CFG node found after line N` 로 실패). `_apply_delete` 가 레코드 범위 `[startLine, endLine]` 을 그대로
지웠는데, 헤더 레코드의 endLine 은 가짜 `}` 줄이고 본문이 먼저 지워진 뒤에는 그 줄이 절의 실제 닫는 `}` 와 겹친다. 일반 헤더는
그 줄까지 지우는 게 맞지만 `} else {`·`} else if (…) {` 는 그 줄의 `}` 가 앞 블록을 닫으므로 헤더 줄만 지운다
(`engine_api._apply_delete`). 회귀: `temp/test_delete_fallthrough.py` 의 else·else-if 삭제 사례(수정 전 5 실패). `} catch {` 는
증분 편집 자체가 미지원(`_is_risky_op`)이라 해당 없다.

### I2. 식별자 `from` 이 키워드로 파싱된다 — ✅ 2026-11-09

`identifier` 에 `'from'` 을 추가했다. 같은 문맥 키워드 `'error'`(`uint256 error`)도 2026-11-13 추가.

### I4. `revert CustomError()` 가 한 줄에 착지 노드 둘을 만든다 — ✅ 2026-11-13

원인은 `revert` 일반이 아니라 경로가 붙은 `revert Errors.X()` 였다. 문법이 `revert identifier …` 만 받아 I9 경로로
두 문장이 됐다. `revertStatement` 를 공식 문법 `'revert' expression callArgumentList ';'` + 도구 확장
`'revert' '(' expression? ')' ';'`(내장 `revert(...)`)로 바꿨다. 오류 이름은 저장만 되고 해석되지 않으므로
분석기·빌더·엔진은 고칠 것이 없었다.

### I11. 작은따옴표 문자열과 상속 지정 인자 — ✅ 2026-11-13

`SingleQuotedPrintable` 이 큰따옴표 범위를 복사해 `'a', 'b'` 가 한 토큰이 됐다(`x > '9' && y < 'a'` 가 조건 하나로
조용히 바뀜). 공식 범위로 고쳤다. `inheritanceSpecifier` 가 괄호를 두 번 요구하던 것(`ERC20(('a'))`)도 공식
`identifierPath callArgumentList?` 로 고쳤다.

### I12. intent 전용 키워드가 Solidity 이름과 충돌한다 — ✅ 2026-11-13

`array`(159 토큰)·`not`·`Entry` 등이 코드에서도 키워드로 렉싱됐다. 렉서 action(B′)으로 `intentMode=False` 일 때
토큰 타입을 `Identifier` 로 바꾸고, intent 의 이름 자리에는 `intentIdentifier`·`intentMemberName` 을 둔다(`arg` 는
`f.arg[i]` 와 겹쳐 멤버 자리에서 뺀다). 렉서는 `ParserHelpers.new_lexer(src, intent=…)` 로만 만든다. `Current`·
`Unchanged` 토큰은 삭제했다. 회귀: `temp/test_intent_keywords.py`. 외부 검토 반영.
