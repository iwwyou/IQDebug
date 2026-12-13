# I-2026-12-13-95 — survey v2(B-2026-12-13-133) 검토: I-92 지적 해소 여부와 치환 의미

읽은 것: `shape_survey.py` c9746f8dfb96, `shapes_a.py` 880d601d03fd, 고치기 전 판(runlogs/B-2026-12-13-132/before/)과의 diff,
생성기 `ast_conds._walk_function`(201–212)·`_callee`(165–199). 엔진·scan 실행 없음.

## 1. I-92 지적별 해소
1. 폐포 — public·external 라이브러리: **해소**(`_callees` 292, visibility 조건 삭제).
2. M7 Yul selfdestruct: **해소**(A9 sub selfdestruct, A11 terminate 와 함께 — 의도대로).
3. M4 오분류(bytes[]·string[]·bytes32): **해소**(`_len_kind` 정규식 — `[]`+위치로 끝나면 동적 배열, `bytes|string`+위치만 dynamic_bytes, bytesN·정적 배열 None. `elem_bytes_string` 표시).
4. M4 X 출처: 걸렀다 — 단 아래 2-(나) 참고(전부-경로 조건이라 과소).
5. M4 push/pop: **해소**(`_pushed_before`, 같은 본문 안만 — callee 안 push 는 못 봄, 작은 차이).
6. M5 동적 배열·출처·string[] 표시·group_sizes: **해소**(함수 단위 union-find, 키 (노드 id, 식)). 출처 조건은 2-(나)와 같은 문제.
7. M2 storage 읽기 범위: **해소**(초기화식이 접근 경로 식이고 뿌리가 상태변수일 때만). index 사슬 제외: **해소**.
8. M2·M9 callee 파라미터: 치환을 넣었다 — 2 참고.
9. M9 SafeMath .sub(0.8 미만·trySub 제외·빼는 값 조건): **해소**. 단 3-(가)(나).
10. M8 A11 builtin 분류: **해소**(엔진 표 `yul_builtin_kind` 이름 조회, 블록 안 정의된 Yul 함수 호출 제외).

## 2. 치환 의미 — "모든 호출 지점 합집합" 대 생성기 "경로별"
`_origins` 는 callee 파라미터를 폐포 안 **모든** 호출 지점 인자의 출처 **합집합**으로 돌려준다. 각 경로는 뿌리 하나를 주므로 합집합 원소 = 경로들의 출처다.
- (가) "어느 한 경로라도" 를 묻는 곳은 합집합으로 충분하다 — M9 `pl`(`"param" in …`)은 생성기와 같은 결과.
- (나) **"모든 경로가" 를 묻는 곳은 생성기와 다르다(과소)**:
  - M4 `o_ <= {"state","param"}`, M5 같은 조건: 한 경로는 타깃 파라미터·상태, 다른 경로는 지역이면 표지가 없다. 생성기는 진입 이름 경로에서 M4 를 적용한다. → `o_ & {"state","param"}`(한 경로라도)로 바꾸고, 섞이면 sub `mixed_origin` 을 남기기를 권한다.
  - M2 초기화식 `_origins(init) == {"state"}`: 같은 이유로 `"state" in` 이 맞다.
  - M2 "풀 수 있음" `ok = all(식별자마다 출처 ⊆ ENTRY)`: 식별자마다 따로 합집합을 내므로 경로 상관이 사라진다. 경로1(a=param, b=param)·경로2(a=local, b=local)이면 생성기는 경로1 을 resolvable 로 기록하지만 survey 는 unresolvable 만 낸다. → 섞인 경우 sub `mixed`(또는 resolvable·unresolvable 둘 다)로 표시를 권한다. 정확히 하려면 경로를 열거해야 하는데(호출 지점 곱), 수가 작으면 그렇게 해도 된다.
- (다) **modifier 인자를 치환하지 않는다(과소)**. `call_sites` 는 FunctionCall 만 모으므로 ModifierDefinition 파라미터는 호출 지점이 없어 `other` 가 된다. 생성기는 `_walk_function` 201–212 에서 `ModifierInvocation.arguments` 로 modifier 파라미터를 치환한다. → (해소된 modifier id, `mi.arguments`, shift 0, 타깃/호출 함수, mi)를 call_sites 에 넣기를 권한다. 영향: modifier 파라미터로 된 M4·M5 X, M9 파라미터 산술, M2 초기화식, M7 value(드묾).

## 3. 남은·새 과소
- (가) M9 (b) `-=`·`-` 와 (a) 의 상태변수 판정이 여전히 `_state_ids`(직접 참조)다. 라이브러리 storage 포인터 파라미터(`self.total -= v`, 호출 지점 인자가 상태변수)는 출처가 state 인데 잡히지 않는다. 라이브러리 폐포를 넓힌 v2 에서 이 꼴이 많아진다. → 왼쪽·양쪽 상태 판정에 `"state" in _origins(...)` 를 쓰기를 권한다.
- (나) M9 SafeMath `.sub` 를 0.8 미만으로 한정했다(정의 문구 그대로). 그런데 0.8 이상에서도 SafeMath.sub 는 underflow 에서 revert 한다(본문이 checked `-`). 0.8 이상에서는 그 본문의 `a - b` 가 callee 파라미터라 (b) 로도 안 잡힌다(3-(가)) → 0.8 이상 SafeMath.sub 는 어디에도 안 잡힌다. 정의의 "(0.8 미만)" 은 "0.8 미만에서 checked `-` 의 대응" 이라는 설명이었고 판 제한 의도는 아니었다 — 구현 세션 의견: 판 제한을 빼는 것이 정의 취지에 맞다. 정의 문구를 고칠지는 검증 세션 판단에 맡긴다(고치면 이 세션이 SHAPE_DEFINITIONS 를 고친다).
- (다) M5 묶음 키가 (노드 id, 식)이라 대상 함수와 modifier 가 같은 상태 배열을 쓰면 다른 묶음으로 센다(group_sizes 과소, 드묾). 상태변수 뿌리면 (state id, 경로)로 키를 잡을 수 있다.

## 4. 새 과대
- 찾지 못했다. M8 은 엔진 표를 따르므로 엔진이 모르는 builtin 이 control 로 잡히는 것은 엔진 기준으로 맞다. A9 Yul selfdestruct 가 A11 terminate 와 겹치는 것은 의도다.
