# 설계 변화 소재 — annotation workflow 에서 pipeline 으로 (근거 기반)

- 작성일: 2026-11-30. 조사 패스(survey pass)가 만든 "변경 카드 12장" 초안을 메인 세션이 검토(`[메인 세션 검토 2026-11-30]`)한 뒤,
  **저자의 2026-11-30 framing 결정(§1)에 맞춰 재구성**했다. 논문 문장이 아니라 저자용 근거 모음이다.
- 용도: ISSTA '27 원고의 background / overview / structure·interpretation·navigation 절 / 구현·threats 절의 재료.
- 원칙: "이전"·"지금" 서술마다 근거(파일:행, 절, 커밋)를 붙인다. 근거를 찾지 못한 것은 `(근거 미확인)` 으로 표시한다.
  본문은 "이전 workflow" 로 쓰고, 시스템 이름(SolQDebug, IntentChecker)은 근거 줄에만 쓴다.
- 옛 카드 번호는 추적용으로 `(옛 카드 n)` 으로 남긴다.
- **행 번호 주의**: `engine_api.py`·`Interpreter/Engine.py` 는 2026-11-30 작업 트리에서 미커밋 수정 중이라 조사 패스 때의 행 번호가
  밀렸다. 이 문서에서 두 파일의 행 번호는 **2026-11-30 작업 트리 기준으로 재확인한 값**이다(옛 값은 괄호로 병기).

## 0. 근거 약어

- **[SQ]** SolQDebug 원고 `IntentKeeper/paper/temp/solqdebug.tex` (같은 파일이 `SolidityGuardian/paper/backup/solqdebug.tex`, 2,377행 동일 길이).
- **[IC]** IntentChecker 리비전 원고 `SolidityGuardian/paper/first_revision/main.tex`. (초기 초안 `IntentKeeper/paper/temp/intentchecker.tex` 도 있으나 리비전본을 기준으로 한다.)
- **[TH]** 학위논문 `IntentKeeper/paper/Phd_thesis/main.tex`. 파일 수정 시각 2026-10-20 22:06, 마지막 커밋 IntentKeeper `2bbc56b`(2026-10-21). 디버깅 절(2957–3098)은 `4f27c15`(2026-10-05)에도 이미 있다.
- **[PG]** `IQDebug/docs_ref/PROGRESS.md` (IntentKeeper 의 진행 로그 사본; 부록 = 2026-10-05 이전 decision #1–#51).
- **[RP]** `IQDebug/docs_ref/REFACTOR_PLAN.md` (2026-10-21 확정 D1–D11, §6 진행 기록, §7 future work).
- **[RM]** `IQDebug/evaluation/ROADMAP.md`. **[DS]** `evaluation/DEBUG_SLOTS.md`. **[SL]** `evaluation/SEMANTICS_LOCATIONS.md`. **[KI]** `evaluation/KNOWN_ISSUES.md`.
- **[SA]** `paper/SEMANTICS_AUDIT.md`. **[IP]** `paper/ISSTA_PLAN.md`. **[R9]** `evaluation/reviews/round9_operations.md`.
- 시점 버킷: **(A)** 이전 논문·학위논문 서술, **(B)** IntentKeeper 구현에서 2026-10-26 이전에 바뀜(학위논문 미반영), **(C)** IQDebug 에서 2026-10-26 이후 바뀜.
- IntentKeeper 커밋 메시지는 전부 날짜뿐이라("261021 1855 push") 내용 근거는 [PG]·[RP] 의 날짜 기록과 `git show <커밋>:<파일>` 비교로 잡았다.

---

## 1. Framing (저자 결정, 2026-11-30)

이 문서가 왜 이렇게 짜였는지의 기록이다. 아래는 저자 결정이며 이 문서 안에서 재논의하지 않는다.

1. **"technical challenge → solution" 목록으로 쓰지 않는다.** 옛 카드 대부분은 이전 도구도 처리했어야 할 결함의 정정이지 의도된 설계 변화가 아니다.
   - 옛 카드 3("미지정 = ⊤"): 주석이 없는 값은 이전 workflow 에서도 ⊤ 였다([SQ] 492–509 의 예시 env `{bal: ⊤, delta: ⊤}`, 1254 "conservatively models uninitialized variables as ⊤"). 실제 변화는 **상태변수 초기화식을 진입 값으로 쓰지 않게 된 것** 하나다(§3.2).
   - 옛 카드 10(storage 참조·memory 별칭): 결함이었다. 이전 annotation 도 `balances[msg.sender]` 같은 접근 경로를 이름으로 지정했다([SQ] 1757–1777, [IC] 619–624).
   - 옛 카드 4(snapshot → 실행용 사본): 구현 정정.
   - 옛 카드 7·8·9·11: 대부분 구현 정정.
   - 옛 카드 12: 새롭지 않다 — 이전 도구도 multi-contract(상속·라이브러리·dependency CFG)였다([IC] 417–418, 497–525).
2. **slot 은 새 개념이 아니다.** 종류(GlobalVar, StateVar, LocalVar/Param, IReturn)는 annotation 방식에도 있었다. 바뀐 것은 둘이다.
   - 누가 목록을 만드는가: 사용자가 소스에 annotation 을 쓰던 것 → 엔진이 구조 분석의 산물로 slot 목록을 낸다.
   - 언제: 목록이 해석 **전에** 고정된다(값과 무관).
3. **채택한 framing = pipeline.** 소스 분석 → (CFG, Slots) → slot valuation(디버깅 입력) → 추상 해석 → CFG-with-states → navigation operation(엔진 호출 0).
   - 동기는 **재계산 범위** 한 문단: 편집은 CFG·slot 만, 입력 변경은 해석만, navigation 은 아무것도 재계산하지 않는다. RQ2(재사용·응답성)와 연결.
   - 형식 객체 이름: Structure = (CFG, Slots); Input = Slots → 추상값; Eval(Structure, Input) = CFG-with-states; operation = CFG-with-states 위의 configuration 전이.
   - novelty 는 pipeline 자체가 아니라 **navigation operational semantics 와 evaluation** 에서 나온다.
4. **논문 개요(안).** Background(Solidity 디버깅 모델과 annotation 기반 workflow) → Overview(세 트리거 그림) → Structure phase(CFG + slots) →
   Interpretation phase(입력의 의미와 건전성: 미지정 = ⊤, 초기화식은 진입 값 아님) → Navigation semantics(operation).
   구현 정정은 threats 나 구현 절 소재로만 쓴다(부록 A).

---

## 2. Background 소재: annotation 기반 workflow

이전 workflow 를 처음부터 끝까지. 출처는 옛 카드들의 "이전" 부분.

1. **소스 이벤트 단위 증분 처리.** 소스 조각이 들어올 때마다 부분 파싱해 증분 CFG 에 넣고, 그 자리에서 추상 해석을 재개했다(편집 시점 해석). 디버그 annotation 이 있으면 별도로 함수 진입점부터 다시 해석했다. 즉 해석 모드가 둘(편집 시점 증분 + 입력 시점 전체)이었고 둘 다 해석이었다.
   - [SQ] 321–340("Each parsed statement is inserted into an incremental CFG, and abstract interpretation resumes from the edit point"), 531–552(Step 9 삽입 후 worklist 재해석), 891–893("for debug annotations, SolQDebug performs full interpretation from the function entry node").
   - [IC] 453–468(Analysis Module 의 "incremental abstract interpretation ... as source-code events are processed"), 2059("analysis is resumed from the affected source location"), 3949–3963(소스 이벤트 = 코드·debug annotation·intent annotation; "abstract interpretation and intent validation are not implemented as two completely separate runtime passes").
   - [TH] 895–897, 1101–1103, 1237, 1284–1286, 1294, 1386–1389(소스 편집 = 영향 지점 seed 증분 재해석, 입력 편집 = 진입부터), 2976–2980.
   - 구현 근거: IntentKeeper `4f27c15`(2026-10-05) `Analyzer/ContractAnalyzer.py` 에 `self.engine.reinterpret_from(...)` 호출이 문장 처리 경로마다 있다(1224, 1511, 1627, 1727, 1761, 1798, 1846, 1907행).
2. **소스 안 annotation 블록.** 사용자가 함수 본문 맨 앞에 `// @Debugging BEGIN` … `// @Debugging END` 블록을 쓰고 대상 경로와 값을 직접 적었다(`// @StateVar balances[msg.sender] = [100,200]`, `// @LocalVar amount = [50,70]`). 대상 선택(어떤 변수·경로)도 사용자 몫이었다.
   - [SQ] 343–356("developers can write annotations at the top of the function"), 554–608(예시와 파이프라인), 1757–1777(`debugUnit` 문법 `'//' '@StateVar' lvalue '=' value ';'`).
   - [IC] 407–415(Debug Annotation 종류), 530–533(BEGIN/END 를 함수 본문 처음에), 558–561, 619–624(예시 `// @IReturn IERC20(baseToken).balanceOf() = [...]`).
3. **annotation 종류.** `@StateVar`, `@GlobalVar`, `@LocalVar`(파라미터와 지역변수, [SQ] 1766), `@IReturn`(IntentChecker 의 기여, [IP] 87). 학위논문은 `@LocalVar` 대신 `@Param`(파라미터만, [TH] 1356; 2026-10-20 대체 [PG] 91–96)과 `debugInput` 문법·네 종류를 서술한다([TH] 1296–1369). `@IReturn` 수신자는 식별자 또는 `identifier(identifier)` 캐스트만([TH] 1325–1330).
   - 학위논문 설계 장에는 "derive" 나 "slot" 이라는 말이 없다. 평가 장 3307행만 "IQDebug derives these inputs from the target function" 이라 쓴다(부록 B-2 주의: 평가 장은 작성 중 초안).
4. **overlay/restore.** annotation 값은 분석 실행 동안 원래 추상 메모리를 **대체**했고, 끝나면 저장해 둔 비주석 메모리로 복원했다(Snapshot Manager). 상태변수는 선언 초기화식 값으로 시작했다(예: `totalSupply = 1000` → `[1000,1000]`).
   - [SQ] 401–403, 558, 592–596(초기값 `[1000,1000]` 사용), 603–607("The unannotated abstract memory is saved, and the annotated values replace it" / "restored"), 704–706(`ContractCFG` 가 상태변수 초기화 → 생성자 순서로 구성).
   - [IC] 462–468, 3984–3989. [TH] 901–902("The State Snapshot Manager preserves the analysis state before debugging inputs are applied ... can be restored"), 1381–1382("initialized variables ... are propagated").
5. **intent 도 소스 주석.** `// @During ...`, `// @Post ...` 한 줄 주석으로 문장 옆·함수 안에 두고, 디버그 주석과 같은 소스 이벤트 흐름으로 처리했다. 검증은 fixpoint 진행 중 관찰 지점에서 inline.
   - [IC] 565·639(예시), 813–820(문법이 `// @During`, `// @Post` 로 시작), 949("embedded in single-line comments so that they coexist with Solidity code").
6. **출력 = 줄별 인라인 요약.** 에디터에 줄별 구간 요약과 intent 판정(Result·Violated Region·Warning Shape)을 표시했다. step/breakpoint 탐색은 원고에 없다.
   - [SQ] 406–410("line-level summary ... displayed inline within the editor"; "breakpoint"/"navigat" grep 0건). [IC] 418–440.
   - 학위논문은 탐색을 서술한다 — [TH] 2957–3098(Step Forward/Backward, Into/Out, Breakpoint, Continue, Next/Previous Breakpoint, 분기·join·루프, loop delta). 구현과의 차이는 부록 B-7.
7. **소스 게이트(서술).** 부분 조각에서 복원한 소스를 공식 Solidity 컴파일러로 검증한다고 서술한다 — [SQ] 389–393, [IC] 453–459, [TH] 890, 1268–1271. 구현 실태는 부록 A-6.
8. **범위.** 첫 시스템은 single-contract·single-transaction([SQ] 371, 1061–1063, 1325–1330). 두 번째는 상속·라이브러리를 타깃 실행 문맥에서 분석하고 미리 분석한 dependency CFG 를 로드(별도 배포 컨트랙트는 범위 밖) — [IC] 417–418, 497–525. 학위논문은 concrete contract type 변수 + CFG 존재 시 Step Into 가능이라 쓴다 — [TH] 899–900, 3010–3017.

---

## 3. Pipeline 단계별 소재

### 3.1 Structure phase — CFG + slot 목록 (옛 카드 2 중심)

1. **이전 workflow 에서는.** slot 종류는 같았지만(§1-2) 목록은 사용자가 소스 annotation 으로 만들었다. 무엇을 입력할지 사용자가 열거해야 했고, 빠뜨린 대상은 조용히 ⊤ 가 됐다([DS] §11 첫 행). 주석이 코드 줄에 섞여 라인이 밀렸다([PG] 494–498, 828).
2. **지금은.** `analyze`/`analyze_source`/`update` 가 CFG 구조·slot 목록·진단만 만든다(식 평가·inline 호출 해석·`reinterpret_from`·루프 fixpoint 없음 — [RP] D1 23–28행). slot 목록은 **구조 분석의 산물**이며 값과 무관하므로 이 단계에 속한다([DS] §10.4-5). 사용자는 값만 넣는다.
   - 목록이 만들어지는 방식(메커니즘, 새 challenge 로 쓰지 않음): 엔진이 타깃 함수의 **footprint**(타깃 + 내부 호출·modifier·라이브러리·`super`/`this`, 타입이 맞는 오버로드)를 따라가며 접근 경로를 모으고, callee 안의 접근은 호출 지점 인자로 **타깃 진입 이름으로 옮긴다**(경로 변환; 옮길 수 없으면 slot 아님) — [DS] §0, §3, §4, §5(라벨 함수·규칙 A/B), §10.1(알고리즘), §13(`engine_api._derive_debug_slots`, 현재 1374행).
   - slot 종류 = Param/StateVar/GlobalVar/IReturn + 타깃 storage 파라미터의 location("가리킬 곳", 기본 = 별도 칸 — [DS] §7, [SL] §3.2) + intent 가 참조하는 진입 값(M8, [RP] 504–505).
   - 컨테이너 입력 형태: mapping 은 코드에 적힌 키(`m[x]`)와 구체 키(`m[3]`)를 섞어도 된다(2026-12-01 개정 — 예전엔 하나만; 코드에 적힌 키는 index 에 지역변수·호출이 없을 때만) — [DS] §6.1, [RM] 결정 3(111–112). 동적 배열은 원소 목록(길이 = 넣은 최대 index+1, 넣지 않으면 길이 모름 — 2026-12-01 개정, 예전엔 빈 배열) — [DS] §2-3, §6.2, [RM] 결정 4.
   - IReturn 키: `<수신자>.f()<반환값 접근>`, 수신자에 메서드 호출이 섞이면 `IFace().f()`, 인자 무시 — [DS] §8, `Interpreter/Semantics/IReturnKey.py`(IQDebug `89e199a`, 2026-11-27).
   - 지역변수는 디버깅 입력이 아니다 — [DS] §4 제외 목록; `@LocalVar` → `@Param`(2026-10-20, [PG] 91–96).
   - 실측(목록을 엔진이 만들어야 하는 이유의 정량 근거로만): 2026-10-22 api 이전 때 케이스가 지정한 입력 중 엔진이 slot 을 못 만든 것 172개(37 케이스 — callee·modifier 전용 변수 63, 복합 경로 96, 기타 13), 판정 일치 15/48 — [RP] 345–349. footprint 도출 후 172 → 70, 일치 15 → 19 — [RP] 384–398. 슬롯 도출 시간 함수당 평균 약 0.26초 — [DS] §12.
   - 가정·한계: 과대 근사 쪽 완전성(남는 slot 은 비우면 ⊤); 오버로드 과대 추적 결함(Compound `div_` → `compAccrued[x].mantissa`)을 타입 맞춤으로 고침([DS] §3, §5.2 끝); 지역 복사 뒤 다른 이름의 접근은 연결 안 됨([RP] 430–431); 자동 slot 추천 없음([RM] 결정 5).
3. **intent 의 위치(보조, 옛 카드 5).** intent 는 코드에 삽입하지 않고 패널 메타데이터 + lineRef 로 두며 캐논 텍스트로 직렬화해 엔진이 파싱·등록한다(`//` 접두 없음, 대상 함수 명시). intent 변경은 `set_intents`(CFG 유지, slot 만 재도출; `engine_api.py` 2479, 옛 2424) → `verify`(보존 states 위 판정, 호출자가 싣고 온 debug 값 사용; 2851–2873, 옛 2792–2806). 디버그 값은 세션성, intent 는 persist.
   - [PG] 435–438(#7, #8), 113–114·501–502(#37 이후 문법에 `'//'` 없음), 619(standalone P2, inline 과 등가 5/5). [RP] 340–341(`intent_target`), 504–505(M8), 537–539(`/set_intents`, 2026-10-24). `frontend/src/state/store.ts` 44, 375, 389–395.
   - 이전 문제(정정 소재): 해석·검증 용접으로 intent 만 바꿔도 재해석, verdict 가 restore 로 소거([PG] 467 #23, 475 #27); 코드 뒤 `@Post` 가 파일 마지막 함수에 붙어 12 케이스 판정 누락([RP] 338–341).
   - 주의: CLAUDE.md 의 "intent = 코드의 영구 일부" 는 개념상 표현(물리적으로 소스 텍스트에 없음, store.ts 44). `verify` docstring(2856–2858)은 아직 "Stage 1 inline, Stage 2 예정" 이고 `interpret_function_cfg_for_debug` 가 해석 끝에 `_process_post_annotations(run)` 을 부른다(Engine.py 1690, 옛 1617) — 부록 C-6.
   - 논문에서는 한 문단(intent 는 operation 의 소비자, [IP] §3); intent 모델·판정 자체는 IntentChecker 인용([IP] 34–35).
4. **시점.** (A) 주석 작성 모델([SQ]/[IC]). (B) "분석-주도 slot, 값만 입력" decision #6(2026-06-19, [PG] 431–434); 삽입 없는 적용 #8([PG] 438); 스칼라 State/Global slot 2026-06-22([PG] 640–644); 통합 접근-경로 스캐너 #34([PG] 887, 950); footprint·이름 옮기기·조상 상태변수 2026-10-23(13)([RP] 384–397); 구체 index 키 2026-10-23(14)([RP] 412–431); intent 참조 slot M8 2026-10-23(18). (C) mapping 두 방식·배열 원소 목록·location slot·IReturn 키 일반화·enum 입력(2026-11-24~27, [RM] 103–139, 단계 3 ✅ 2026-11-27); 메서드 호출 인자 누락 결함 수정(2026-11-27, [DS] §5.2 끝); intent 전용 키워드 렉서 모드(2026-11-13, [KI] I12). IntentKeeper `5f75fad` 의 `engine_api.py` 에는 `varMode`·`location`·`solc_gate` 문자열이 없다(확인).

### 3.2 Interpretation phase — 입력의 의미와 건전성 (옛 카드 1·3·4 일부)

1. **이전 workflow 에서는.** 입력 = 해석 동안 추상 메모리를 덮어쓰는 값(overlay), 끝나면 restore. 상태변수 진입 값 = 선언 초기화식 값. 주석 없는 값은 ⊤(§1-1). 입력이 없으면 디버그 해석 자체가 없었다([SL] 208).
   - [SQ] 558, 592–596, 603–607; [TH] 901–902, 1381–1382.
2. **지금은 — 진입 제약.** 입력 = "타깃 진입 시점에 이 위치의 값은 이 범위 안". 대입이 아니라 meet, 순서 무관, 같은 칸 두 입력이 겹치지 않으면 "디버그 입력 모순" 오류. 의미: ∀σ⊨D: σ(m)[σ(a)] ∈ v.
   - [DS] §2(1–4), §10.3, §10.4-1·2; [SL] §1(24–27행), §4 "디버깅 입력" 행; [RP] 352–366(2026-10-23 (12)), D5(64–69행).
3. **미지정 = ⊤ (연속성).** 정수 전 범위, bool any, 모든 주소, enum 전 멤버. 이전에도 주석 없는 값은 ⊤ 였으므로 새 주장이 아니다; 건전성 서술의 전제로만 쓴다. 성질: 입력이 없어도 건전(모든 진입 상태 포함), 입력은 정밀도 수단. 대가: 입력이 적으면 대부분 ⊤ — ⊤ 비율과 함께 제시(`paper/CLAUDE.md` "논문의 주장" 2). 동적 배열도 같다(2026-12-01 개정 — 예전엔 미입력 = 빈 배열이라는 예외가 있었다, [DS] §6.2, DECISIONS A-30).
4. **초기화식은 진입 값이 아니다 (유일한 실질 변화).** mutable 상태변수 진입 값 = ⊤. constant 는 예외(값 사용), immutable 은 ⊤. 이유: 초기화식은 "배포 직후" 라는 특정 시나리오를 강요한다(배포 후 트랜잭션으로 바뀌었을 수 있음) — [RP] D5(64–66행), [DS] §11.
   - 시점 (B): elementary 상태변수 ⊤ 2026-10-20(`ContractAnalyzer.process_state_variable`, [RP] 68행), 초기화식 있는 mutable 도 10-20 부터 ⊤([RP] 275–276).
   - ⚠ 긴장: [PG] 109(2026-10-20)은 "상태변수 0 은 맞다(Solidity 기본값)", 같은 날 [RP] 68 은 ⊤ 로 바꿨다. 현재 구현·[DS] 는 ⊤ (부록 C-3).
5. **실행용 사본.** 해석은 live CFG 가 아니라 pickle 로 복사한 실행용 사본에서 하고 그 사본이 그대로 frozen 결과(CFG-with-states)가 된다. live CFG 는 구성 결과로 불변. pipeline 에서 "Eval 은 Structure 를 바꾸지 않는다" 의 구현 근거.
   - `Interpreter/Engine.py` 1610–1694(docstring 1611–1618, 1626 `run = _pickle.loads(_pickle.dumps(fcfg))`, 1694 `an._frozen_debug_fcfg = run`) — 옛 행 1537–1621.
   - 이전 절차의 결함과 시점은 부록 A-2.
6. **입력 0개 = 전부 ⊤ 해석.** 입력이 하나도 없어도 Apply 하면 모든 진입 값 ⊤ 로 해석한다(예전엔 해석 안 함) — [SL] 208행, [DS] §2-2. 입력 0개와 "전부 오류" 는 구분(2026-11-27, [SL] 208).
7. **evaluate 의 위치.** 해석은 `evaluate` 가 타깃 진입점부터 전체 fixpoint 로 수행(`engine_api.py` 2787–2841, 옛 2728–2782: `_interpret` → freeze). 호출·modifier·재귀는 이 단계에서 해석(부록 A-3).
8. **시점.** (A) [SQ]/[TH]. (B) mapping/array 진입 제약 재작성 2026-10-23(12)([RP] 352–383); 실행용 사본 Phase 1a(F55, 2026-10-21). (C) 동적 배열 진입 = 입력 원소 목록(2026-11-26, [SL] 25–26), 입력 0개 = 전부 ⊤(2026-11-27, [SL] 208), enum 진입 = 모든 멤버(2026-11-27, [SL] 207).

### 3.3 Navigation phase — frozen CFG-with-states 위 operation (옛 카드 6)

1. **이전 workflow 에서는.** 원고 출력은 줄별 요약뿐, 탐색 없음(§2-6). 학위논문 서술([TH] 2957–3098)은 구현과 여러 곳에서 다르다(부록 B-7).
2. **지금은.** 탐색은 navigation graph `NG`(back edge·루프 본문 간선·비착지 노드 제거 후 land-closure, DAG), feasibility(변수 하나라도 ⊥ 면 dead, error_exit 항상 dead), (focus, frontier) 커서, 프레임 스택 `Frame=(cfgKey,node,fileKey,calleeIdx)` 위의 operation 으로 정의된다. 표시 상태는 IN(EXIT 만 OUT), 변화 집합 Δ(n) 인라인. **어떤 operation 도 엔진을 부르지 않는다.**
   - `frontend/src/debug/useNavigation.ts` 1–3("step/back/into/out/continue 어느 것도 엔진을 호출하지 않음"), 5–16(규칙 요약), 28–40(`Frame`), 44(`MAX_CALL_DEPTH = 16`); `navGraph.ts`.
   - [SA] §0–§2(operation 카탈로그 O1–O15), §4(P1–P6 "탐색은 경로가 아니라 관계"), §5(D3 Δ, D4 Prev Breakpoint 제거, D5 실패 경로 비착지, D8 루프 본문 Step Into 불허, D10 스택 리셋, O11 intent operation 포함).
   - 엔진 쪽 지원: 노드 고유 `uid`, `in_variables`(IN), `display_line` — [RP] 259–265. 루프 탈출 요약(K3)·`for_init` 비착지(K1)·EXIT 표시 줄(K2)·try/catch 조건 체인 — [RM] 175, [R9] §4.1, §5.2.
3. **왜 정식화가 필요한가(논문 novelty 의 자리).** 구체 trace 디버거의 "다음 명령" 은 path-insensitive 추상 상태와 맞지 않는다(여러 feasible 후속, 루프 fixpoint, 같은 줄 여러 호출). 실측: Step Out 을 "호출 다음 지점" 으로 옮기면 그 줄의 남은 호출로 Step Into 를 못 하고(호출 보유 줄의 21.7% 가 non-builtin 호출 2개 이상, 중첩 호출 1,332/6,209), 호출이 분기 꼬리면 merge 로 가서 다른 분기 값이 섞인다(꼬리 `s=[1,1]` vs 합류 후 `s=[1,99]`) — [SA] 214–218.
4. **범위·대가.** 루프 본문은 양방향 블랙박스(착지·breakpoint·Step Into 불가, D8); revert 경로 환경 미보존(D5); Previous Breakpoint 없음(D4); 깊이 상한 16; 재귀 재진입 지점 진입 불가([PG] 353). L2 불변식은 런타임 assert 로만 강제, 데이터셋 전수 확인 미수행([SA] 319–323). 브라우저 실측 미확인([SA] 315–318).
5. **시점.** (A) 학위논문 서술. (B) "navigation 전적으로 로컬, 엔진 호출 0" 과 step 의미 재정의 decision #3·#4(2026-06-19, [PG] 423–429); 탐색 규칙 재구성 2026-10-22 (6)([RP] 259–269, [PG] §6 294–374). (C) 2026-10-29 D3/D4/D5/D8/D10/O11, Δ(B7)·K1–K3·try/catch 조건 체인·`navEdges` 단일 관계 — [SA] §5, [RM] 187–192·208, [R9] §5.2. 남은 것: B1 순수 모듈 추출·B3 테스트 가드 미착수([RM] 202–204).

### 3.4 Edit handling — 증분 update 와 소스 게이트 (옛 카드 8·9 의 현재 메커니즘)

1. **이전 workflow 에서는.** 원고는 삽입·삭제·수정 알고리즘과 SyntaxValid, 영향 지점부터 재해석을 서술([TH] 1099–1294 Alg. Dependent/Independent-Context Lookup, Code Deletion: `SyntaxValid` → `FindBoundary` → 재연결 → `RemoveNodes` → `ShiftIndex` → `IncrementalInterpretation`; [SQ] 531–552). 게이트는 solc 로 서술(§2-7). 실제 구현 상태는 부록 A-5·A-6.
2. **지금은 — update 경로.** `update(new_source)`: ANTLR `syntax_valid` → solc 게이트(`_compile_errors`) → slice → prev/new record 시퀀스 순수 함수 diff(`incremental.py`) → modify(조건 헤더 in-place, 단순 문장 delete+add) → delete(SESE 수술, 아래부터) → add(위부터). 해석은 하지 않고 `_states_cache` 만 비운다.
   - `engine_api.py` 2614–2696(`update`, 옛 2559–2637), 2624–2631(두 게이트), 2681–2695(적용·캐시 비움).
3. **fail loud + 트랜잭션.** 미지원 수술(try/catch·do-while·break/continue 의 삭제·수정, 감싸기·벗기기 판정 불가)은 **수술 전에** `IncrementalSurgeryError`. 모든 연산은 세션 사본에 적용하고 전부 성공해야 교체; 사용자 소스 오류는 진단으로 돌려주고 직전 정상 상태 유지; 엔진 내부 예외는 숨기지 않고 올린다. 사본 비용 6–10ms([RP] 280).
   - `engine_api.py` 2071–2082(`IncrementalSurgeryError`, `_is_risky_op`, 옛 2016–2027), 2639–2642(`BlockExtentError` → 오류), 2672–2680, 2698–2743(트랜잭션 주석·`_run_transaction`, 옛 2639–2684). [RP] 244–247(fail loud, 2026-10-22 (5)), 277–281(트랜잭션, (7)).
4. **⚠ 선언 수준 편집은 전체 재분석으로 라우팅된다.** 컨트랙트 수준 선언(상태변수·struct/멤버·enum/멤버·event·modifier·함수 헤더 등)의 삭제·수정은 증분 수술 대신 **현재 소스 전체를 의존성만 올린 빈 세션 사본에서 새로 분석**한다(`fresh=True`). 이유: 수술은 CFG 노드만 떼고 등록된 정의는 지우지 않았다(struct P 를 지워도 f(P) 가 옛 P 로 처리됨).
   - **2026-11-30 추가**: struct·enum **본문 안의 추가**(멤버 추가)도 같은 경로 — 증분으로 넣으면 이미 만든 상태변수 객체가 옛 멤버만 가져 `Member 'w' not in struct 's'`([KI] I20-8). `engine_api.py` 2024–2054(`_struct_enum_body_lines`), 2647–2670(라우팅 조건·rebuild), 2704–2712(`_DECL_BLOCKS`, `_is_declaration_level`).
   - [RP] 292–294(2026-10-22 (8)). 이것은 오류 은폐용 폴백이 아니라 결정된 라우팅 규칙이지만, "증분" 을 주장할 때 이 경로를 따로 세어야 한다([IP] 57–58 수술 종류별 분해).
5. **소스 게이트.** `update` 와 `analyze_source`(2467) 모두 solc 게이트를 먼저 거친다. 컴파일되지 않는 소스는 해석하지 않으며, 그 동안 evaluate/verify 는 거부(`_require_valid_source`, 2843–2849, 옛 2784–2790 — 엔진 CFG 는 직전 정상 버전). 소스·import 폐포의 pragma 를 모두 만족하는 설치된 최신 solc, 의존성 원본 배치를 manifest `origin` 으로 복원.
   - `solc_gate.py` 1–10(2026-11-24 결정), `engine_api.py` 2745–2752(`_compile_errors`, 옛 2686–2693). [RM] 결정 1(109행: 415 파일 전부 통과, 중앙값 0.04초).
   - 대가: 설치된 solc 버전 의존; 편집 중 컴파일 안 되는 중간 상태에서는 직전 정상 CFG 유지; 프론트의 "직전 정상 코드 기준" 표시는 future work([RP] 623). 코드 줄의 ANTLR 구문 오류 조용한 복구는 여전히 남음([KI] I9).
6. **시점.** (A) [TH]/[SQ]. (B) record-space diff·SESE 삭제·조건 in-place·ANTLR SyntaxValid(2026-06-22, [PG] 667–758); 안전망 폐기 + fail loud·트랜잭션·선언 수준 전체 재분석(2026-10-22). (C) 증분 결함 수정(2026-11-16, [KI] I1·I13·I14·I15, `temp/test_delete_fallthrough.py`), `BlockExtentError`(2026-11-13), solc 게이트(IQDebug `1602786`, 2026-11-24 — `solc_gate.py` 최초 커밋), struct/enum 본문 추가 라우팅(2026-11-30, 미커밋 작업 트리). 참고: `incremental.py` 는 IQDebug 에선 `b4f6509`(2026-10-28) 첫 커밋이나 내용은 IntentKeeper 2026-06-22 산물([PG] 704).

### 3.5 동기 한 문단(재계산 범위 ↔ RQ2)과 형식 객체 이름

1. **동기 문단 소재.** 세 트리거의 재계산 범위가 서로 겹치지 않는다.
   - 편집 → CFG·slot 만 재계산(`update` 는 수술 후 `_states_cache.clear()` 만, 해석 없음 — `engine_api.py` 2669, 2695). intent 편집 → CFG 유지, slot 만 재도출(`set_intents`).
   - 입력 변경 → 해석만(`evaluate`; slot 은 값과 무관해 what-if 반복 때 재계산 안 함 — [DS] §10.4-5).
   - navigation → 재계산 없음(엔진 호출 0, `useNavigation.ts` 1–3).
   - RQ2(재사용·응답성) 계측 지점은 [IP] 57–58. 증분 이득의 정량 근거(수술 종류별 시간, C4)는 미수행([RM] 223, 부록 C-11).
   - 커밋 근거: IntentKeeper `5f75fad`(2026-10-26) `Interpreter/Engine.py` 에 `def reinterpret_from` 0개, `ContractAnalyzer.py` 해석 호출 패턴 1개(`4f27c15` 에서는 각각 1개·25개). 구성/해석 분리 = D1(2026-10-21) + Phase 3a(F58) — [RP] 3, 173. 3단 API(analyze/evaluate/verify)는 decision #13–#14(2026-06-19, [PG] 449–455)이나 그때 analyze 는 편집 시점 해석 포함(decision #2, [PG] 422).
2. **분리의 부수 효과(동기로 쓰지 않음; 구현 절·threats 소재).** 편집 순서 무관(forward reference 의 callee·modifier 가 CFG 를 손상시키던 문제와 "pending reinterpretation"·⊤ 폴백 제거 — [RP] §0 8–16행, D3 47–53행, §4 Phase 3 불변조건, §5 "구성 동등성"); 구성 시점 RETURN `return_vals` 로 @Post 를 판정하던 버그 제거(3_H_04, [RP] 166–167); 48 케이스 하네스 451s → 130s([RP] 173).
3. **대가(threats).** 편집 직후 값 피드백 없음(Apply 전에는 상태가 비어 있음). `evaluate` 는 항상 진입점부터 전체 fixpoint — 학위논문이 주장한 "영향 지점부터의 증분 재해석" 은 실현되지 않음; 2026-06-22 "단일 함수 fixpoint 이득 작고 widening 건전성 위험" 으로 보류 — [PG] 474(#26), 756–758.
4. **형식 객체 이름(저자 결정).** Structure = (CFG, Slots); Input = Slots → 추상값; Eval(Structure, Input) = CFG-with-states; operation = CFG-with-states 위의 configuration 전이. 구현 대응: `Structure` dataclass(`engine_api.py` 297), `evaluate` 반환 `CfgWithStates`, `frontend/src/types/result.ts` 와 1:1 계약(루트 CLAUDE.md). operation 의 configuration = (focus, frontier) 커서 + `Frame` 스택 + breakpoint 집합([SA] §0–§2, `useNavigation.ts`).

---

## 부록 A. 구현 정정 (threats·구현 절 소재)

이전 도구도 처리했어야 할 결함의 정정. 설계 변화로 서술하지 않는다.

1. **A-1 (옛 카드 3, 초기화식 외) mapping/array 입력 의미의 unsound.** 입력을 "쓰기" 로 다루던 구현에서: 정수 범위 키 mapping 쓰기 무시, 범위 키 읽기가 첫 구체 키 하나 선택, 표본 21개만 join, ⊤ 주소 두 선택자 alias 무시, 동적 배열 길이 = 구체화한 원소 수, 읽기가 영속 CFG 를 바꾸던 경로 — [RP] 355–358(재현 15 중 FAIL 9·ERR 1). `@StateVar` 입력 오류를 출력만 하고 삼킴 — [RP] 373–374. 정정 = 진입 제약 의미론(§3.2, 2026-10-23 (12)).
2. **A-2 (옛 카드 4) snapshot/restore → 실행용 사본.** restore 가 노드 states 를 지워 결과 보존 불가([PG] 475 #27, 625–627; 소거 위치 당시 `Engine.py:769`). 회차 간 누수: `@IReturn`·`ireturn_registry`·`return_vals`·`before_envs`·`_states_cache` 키 스코프 오염([RP] Phase 1 129행, 166–167); 캐시 키가 값만이라 다른 함수 states 재사용(`engine_api.py` 2085–2089 주석, 옛 2030–2034). 정정: decision #24(2026-06-20, [PG] 468) → Stage 1 restore 직전 freeze([PG] 625–629) → Phase 1a 실행용 사본(F55, 2026-10-21; IntentKeeper `5f75fad` Engine.py 1293·1304행에 같은 주석). 편집 트랜잭션도 같은 원리(§3.4-3). 잔재: `DebugBatchManager.flush` 의 snapshot/restore 는 남아 있음(`Analyzer/DebugUnitAnalyzer.py` 40, 63). (C) `_call_site_node` 회차 잔류 수정(2026-11-20, Engine.py 1644–1646, 옛 1571–1573). 학위논문 불일치 B-3.
3. **A-3 (옛 카드 7) 호출·modifier·재귀.** 편집 시점 해석에서 callee 가 없으면 ⊤ 폴백 또는 pending 재해석(IntentKeeper `4f27c15` `ContractAnalyzer.py` 1224 `reinterpret_from(caller_fcfg, call_node)`; [RP] D3 47–53, D6 72–81). 증상: 뒤에 정의된 modifier 예외, modifier 미실행(counter [5,5], 기대 [6,6]), forward internal call ⊤ 폴백, 재귀 RecursionError([RP] 152–159); library·this 호출 `except Exception` 이 오류를 삼킴([RP] 161–162). 정정: 구성 시점엔 호출식 IR·modifier 참조만 보존, 디버깅 시점에 정적 이름/타입 해석(오버로드, C3 선형화, using-for, super)으로 callee 를 찾아 inline; modifier 는 실행 사본 위 합성(Engine.py 1630, 옛 1556–1557); 재귀 재진입 즉시 요약(반환 ⊤, 쓰기 집합 havoc; 재귀 감지 프레임 Engine.py 1678, 옛 1605); 함수 포인터 ⊤; 미해결 호출 예외 — [RP] D3, D6, D7(84–89), D9(96–100), Phase 4a(F61, 183–184), 2026-10-23 (16)(451–460). 한계: 다중 `_` modifier·do-while 미완([RP] §7.1 602–603, [RM] B10). (C) `this.f()` msg.sender/msg.value 문맥(2026-11-16, [KI] I17), storage 파라미터 위치 전달(2026-11-26, [SL] §3.1). 원고 수준에서 이전 workflow 가 forward reference 를 어떻게 다뤘는지는 (근거 미확인).
4. **A-4 (옛 카드 10) 값 모델 결함 정정.**
   - storage 참조 쓰기가 원 상태변수에 미반영(unsound): `D storage d = s[x]; d.v = 1; w = s[x].v;` → `[2,2]`(기대 `[1,1]`), callee storage 파라미터도 같음 — 원인 env 복사가 별칭을 끊음 등 — [KI] I18(2026-11-24 재현, IQDebug `0699ac7` 에서도 같음). 텍스트 집계: 지역 storage 포인터 선언 파일 41, 그 이름에 쓰기 25. 정정: storage 참조 = 위치(경로 index 고정, 사용 시 펼침, 후보 join strong/weak, callee 파라미터·반환도 위치) — [SL] §2.2, §2.3, §3.1, §3.3, [RM] 결정 6, 단계 2 ✅ 2026-11-26.
   - memory: callee 의 memory struct 수정이 caller 에 미반영([RP] 178); `D memory f = e; f.v = 9; r = e.v` 가 예전엔 `[1,1]`([SL] 70). 정정: 할당 지점별 heap 객체(재할당 weak), memory 변수 = 포인터, memory→storage 깊은 사본, 타깃 memory 파라미터 비별칭 가정 — [SL] §2.4, [RM] 결정 7, 단계 4 ✅ 2026-11-27(forge 17 경우; 커밋 여부 부록 C-7).
   - enum: mapping 기본값이 첫 멤버였음([RP] 611) → 멤버 index uint8 구간, 진입 = 모든 멤버, `E(x)` 범위 밖 revert([SL] 207).
   - mapping/배열 칸: 선택자 칸·summary·희소 원소, 범위 밖 revert([SL] §1.1, §4; [RP] 520–532 희소 배열 + 지연 widening). 정적 배열 원소 단위 생성으로 `Observation[16777215]` 8GB 초과([RP] 517–518).
   - IReturn: 캐스트 조회 Pattern B 미실행, 대체 조회가 주소 무시([RP] 557–560, 2026-10-25); 수신자가 식별자·캐스트 안 식별자일 때만 받아 `s.token.f()`·`pools[i].f()`·`getPool().f()` slot 없음(표본 30 함수 실패) — [DS] §8 끝.
   - 검증 관행: 단계마다 작은 예제를 forge(실제 EVM)로 실행해 포함 여부 확인 — [RM] 결정 11, [SL] 7행. 커버리지: 표본 성공 426 → 472 → 478/521([KI] I23·I24 제목).
   - 가정·한계(threats): 타깃 memory 파라미터 비별칭, storage 파라미터끼리 별칭 미지원([DS] §7, [KI] 24-4-5), `bytes`/`string` memory 바이트 단위 별칭 미모델링([SL] 108, [KI] 24-3-1), `this.f()` 반환 memory 포인터 취급([KI] 24-3-2), 같은 칸 관계 상실(sound·비정밀, [SL] 90–91), assembly `.slot`·pop 뒤 dangling 참조 명시 거부([SL] §6).
   - 주의: unsound 재현은 IQDebug 에서만 했다([KI] I18) — SolQDebug/IntentChecker 구현에서 재현한 것은 아니다.
5. **A-5 (옛 카드 8) 증분 편집 구현 결함.** 2026-06-22 검증에서 논문의 Code Deletion/Modification 알고리즘이 엔진에 구현돼 있지 않았다(`update_code` delete 분기는 라인·장부 pop 과 메타 시프트뿐, `RemoveNodes`/재연결/재해석 없음; slice 가 전부 `add` 라 add-only 만 실전 검증) — [PG] 681–686. Alg. 은 이상화(블록·루프·else/else-if·early-exit 삭제 별도 처리 필요 — [PG] 699–701, 715–725). 이후 full-rebuild 안전망이 수술 버그를 가림(`engine_api.py` 2672–2673 주석, [RP] 244–247) → 2026-10-22 폐기. (C) ⊥ 결함·루프 안 블록 삭제가 바깥 루프를 지움·감싸기/벗기기·`} else {` 삭제 줄 수 결함(2026-11-16, [KI] I1·I13·I14·I15; `} else {` 처리 `engine_api.py` 2770–2775). 선언 삭제 후 옛 정의 잔존(struct P) → 전체 재분석 라우팅(§3.4-4).
6. **A-6 (옛 카드 9) 소스 게이트 실태.** 원고는 solc 검증을 서술(§2-7)하지만 IntentKeeper 구현은 solc 게이트를 보류하고 ANTLR 만 썼다(#20, 2026-06-19 "런타임 무겁고 의미검사는 분석 선결조건 아님"; [PG] 460 "과거 compile-first 실패 이력").
   - [메인 세션 검토 2026-11-30] IntentKeeper 에는 `SolidityAnalyzer.compile_check()` 가 있다(`5f75fad`:Analyzer/SolidityAnalyzer.py 264–281 — solcx, 버전 0.8.0 고정, 결과를 출력만 하고 막지 않음). 그러나 IntentKeeper 저장소 이력 전체에서 이 메서드를 **호출하는 코드가 없다**(`git log -S".compile_check()"` 결과 없음). 즉 서술에 대응하는 구현은 남아 있으나 실행 경로에 연결된 적이 (적어도 이 저장소에서는) 없다.
   - 결과: ANTLR 이 통과시키는 의미 오류(미선언 이름, 타입 오류)가 예외나 조용한 오분석으로 나타날 수 있었다; 코드 줄 ANTLR 구문 오류는 콘솔에만 찍히고 복구 트리가 분석된다([KI] I9, 미해결). `//` 접두 주석 문법 시절에는 첫 줄 `// SPDX-…` 때문에 게이트가 실제 .sol 을 거부해 증분 편집이 조용히 실패([PG] 406–409, decision #37, 07-13 발견 → 07-18 해결). 다중 시딩 충돌(startLine 키 dict 에 모든 지시자가 key 0 → 마지막만 생존, [PG] 825–829 #29)도 소스 주석 모델의 잔재.
   - 정정: ANTLR + solc 전체 컴파일(2026-11-24, §3.4-5).
7. **A-7 (옛 카드 11) 조용한 폴백 제거.** 이전 구현의 폴백: 미해결 호출 ⊤([RP] D3), library·this 오류 삼키기([RP] 161–162), 하드코딩 pkl 폴백 4곳([RP] 196–197, 302 "멤버 하나 빠진 struct 가 조용히 pkl 로 저장"), slot 아닌 입력 키를 조용히 @Param 으로([RP] 416–417), 어노테이션 ANTLR 오류 후 복구 트리 진행([RP] 548), IReturn fail-open(M5, [RP] 502–503), Yul 미지원 내장 None → ⊥ 전파 → 거짓 Unreachable(62_H_03/10, [RP] 331–333), 증분 수술 실패를 full-rebuild 로 덮음(A-5). 증상: 거짓 Unreachable(62_H_03/10; 47_H_02·78_H_02 빈 본문 callee, [RP] 439–441), IReturn 입력 조용히 미적용(52_H_04/34, [RP] 541–543).
   - 규칙: ⊥ 는 "도달 가능한 concrete 상태 없음" 에만, 처리 못 한 것을 ⊤ 로 숨기지 않고 예외로 — [RP] D2 30–45, D4 55–62. 명시적 오류: `IncrementalSurgeryError`, `SourceError`/`UndefinedType`/`UnresolvedName`([RP] 478), `AnnotationSyntaxError`([RP] 548), `UnsupportedShadowing`([RP] 568–570), Yul 제어 흐름 미지원([RP] 465–466), 디버그 입력 모순·섞기 거부([DS] §2-1, §6.1), `.slot`·dangling 거부([SL] §6), slice 단계 미지원 구문(`try new C`, import 별칭, [R9] §9.1). 평가 원칙 "Failed = 0 — 실패는 결과가 아니라 고칠 결함"([PG] 56–57, [RM] 0.A-3) — 평가 전제이지 범용성 증거가 아님([PG] 57).
   - **threats 에 반드시 정직하게 넣을 예외**: 외부(주소) 호출 효과 미모델링(CG3, 반환만 ⊤ — [SL] 200, [RM] 0.A-6·8; 외부 호출 뒤 `address(this).balance` 불변 → sound 하지 않은 Satisfied 실측(EthereumGod) — [RP] 118–121, 401, 585–586); try 안 호출 효과를 revert 후 catch 경로에 남김(롤백 미모델링, [R9] §9.2); 코드 줄 ANTLR 오류 조용한 복구([KI] I9); `bytes`/`string` memory 별칭·`this.f()` 반환 memory([KI] 24-3); 재진입·multi-transaction 미고려([RM] 0.A-7). 즉 "명시적 미지원" 은 엔진이 의미를 다루지 않는 구문에 대한 규율이고, 모델 범위 밖 의미는 가정으로 남는다.
   - 시점: 가장 이른 근거 "fallback 정책 = 전부 제거, fail-loud"(2026-06-20, [PG] 631); D2/D4·Phase 1b(10-21), 증분 fail loud(10-22), F49 폐기·M3·M4·M5(10-23 (18)), 어노테이션 오류·IReturn(10-25); (C) solc 게이트(11-24), `.slot`·dangling 거부(11-26), 입력 0개 vs 전부 오류 구분(11-27), forge 대조(11-24~).
8. **A-8 (옛 카드 12) 의존성 빌드.** 새롭지 않음(§1-1). 결함: 의존성 빌드가 순서 하드코딩·위상정렬 의존(`_con_order`, [PG] 511), 순환(interface 간 타입 참조)·한정 타입 간선 누락으로 pkl 이 비거나 멤버가 빠진 채 저장, 전역 공용 트리 폴백이 이를 가림([RP] 196–199, 299–302, 433–436). 정정: 타깃 import 폐포 단위 레지스트리(원본 파일 = 단위, SCC 순서 고정점, Pending/Invalid/Complete, 이름 기반 persistent id, Complete 게이트) — [RP] 471–487(R0–R3, 2026-10-23 (17)), 489–491(R4·R5), 510–511(F49 폐기), 535–536(`REQUIRE_COMPLETE = True`, 10-24); 루트 CLAUDE.md "함정"(`load_project_deps`, `build_deps.py`), [RM] E1c(249행), 0.A-6(46–52행). 범위: 컨트랙트 타입(본문 있는) 외부 호출은 실행 안 하고 반환 ⊤, IReturn 은 인터페이스 view/pure 전용, 호출 지점 분류 CG1/CG2/CG3. 한계: `new C()` 인스턴스 하강 미구현([R9] §9.4), 주소 접근 외부 호출 미하강, 같은 파일 안 전방 참조는 전처리 재배치로 회피([RP] 479–481, §7.3 F1(b)), 이름 공간 전역이라 같은 이름 두 단위 = Invalid. (C) 데이터셋 폐포 단위 deps 재빌드(2026-11-06 → 11-19 → 11-25 415/415 Complete, [RM] 136, 249), 서버가 첨부 원문 deps 를 내용 해시로 빌드(2026-11-27, [RM] 138).

---

## 부록 B. 학위논문 서술 ↔ 구현 불일치

> [메인 세션 검토 2026-11-30] 아래 평가 장(3293–3313, 3600–3654) 근거는 **완성된 서술이 아니라 작성 중인 초안**이다 — 같은 곳에
> `[TODO(protocol): …]`, `% For IQDebug, record …` 같은 미완 표시가 붙어 있고, 평가 장은 이미 "IQDebug" 를 이름으로 쓴다(3307).
> 따라서 학위논문 평가 장은 "이전(A)" 기준이 아니라 학위논문 세션이 IQDebug 를 반영하며 쓰는 중인 문서로 봐야 한다. "이전" 기준으로는
> 설계 장(864–3099)과 이전 원고([SQ]/[IC])만 쓴다. 불일치 2(3307·3313)는 그 TODO 가 이미 같은 의문을 적어 둔 상태다.

학위논문 텍스트는 2026-10-20 이전 상태다(파일 mtime 2026-10-20, 디버깅 절은 `4f27c15`(10-05)에 이미 존재). IntentKeeper 구현은 그 뒤(10-21~26)와 그 전(06-19~)에 서술과 다른 결정을 했다.

1. **편집 시점 해석.** [TH] 897, 1103, 1237, 1286, 1294, 1387–1389, 2976–2980 은 소스 편집 후 영향 지점부터 재해석한다고 쓴다. 구현은 D1(2026-10-21) 이후 편집 시 해석하지 않는다(§3.5). [TH] 1381–1382 "입력이 없어도 해석" 도 현재와 다르다(Apply 전에는 해석 없음, Apply 시 입력 0개 = 전부 ⊤).
2. **디버깅 입력 범위.** [TH] 3307 "State values read only within a callee are not introduced as additional debugging inputs" ↔ 구현은 2026-10-23 부터 footprint 전체의 상태변수를 slot 으로 만든다([RP] 390–393, [DS] §3). [TH] 3307 은 2026-10-20 결정([PG] 110 "callee 의 상태변수는 채우지 않는다")을 반영한 것으로 보인다.
3. **Snapshot Manager.** [TH] 901–902 는 보존·복원 메커니즘을 쓴다 ↔ 구현은 실행용 사본(Phase 1a, 10-21; Engine.py 1610–1618, 옛 1537–1545). (restore 경로가 `DebugBatchManager` 에 남아 있긴 하다.)
4. **컴파일러 게이트.** [TH] 890, 1270 "Solidity compiler" ↔ IntentKeeper 구현은 ANTLR 만(#20; `compile_check()` 는 있으나 호출되지 않음, 부록 A-6). IQDebug 에서 solc 가 다시 들어왔다(2026-11-24). 즉 학위논문은 IntentKeeper 구현과 다르고, 오히려 지금 IQDebug 와 (게이트 존재 여부만) 맞는다.
5. **증분 편집 폴백.** [TH] 3604·3611·3619·3654 는 full-rebuild 폴백 경로를 기록한다고 쓴다 ↔ 폴백은 2026-10-22 폐기, 지금은 `IncrementalSurgeryError`. 단 선언 수준 편집(2026-11-30 부터 struct/enum 본문 추가 포함)의 전체 재분석 경로는 존재한다(§3.4-4).
6. **삭제 알고리즘.** [TH] Alg. Code Deletion 은 단일 `FindBoundary`/`pred→succ` 재연결로 서술한다 ↔ 구현은 SESE 영역 수집 + else/else-if/early-exit 전용 처리 + 미지원 구조 거부([PG] 709–727). 2026-06-22 이전에는 알고리즘 자체가 미구현이었다([PG] 681–686).
7. **탐색 서술 차이**(전부 [SA] §3.1·§3.2 에 근거·권고 있음):
   - Step Forward 다중 후보: [TH] 2993 "모두 동시 표시" ↔ 첫 후보로 이동 + 하이라이트 + Select([SA] 147, [PG] 358–360).
   - 루프: [TH] 3085–3086 "루프 헤더나 루프 안 문장에서 Step Forward → 루프 뒤 첫 문장" ↔ 루프 본문은 착지 불가, 헤더 → loop exit 노드([SA] 148).
   - loop delta: [TH] 3088–3089 일반 ↔ 최외곽만, 2026-10-29 이후 Δ 에 흡수([SA] 149, 238–240).
   - Step Into 대상: [TH] 3012–3016 컨트랙트 타입 외부 호출 포함 ↔ 엔진이 실제 하강한 호출만, 컨트랙트 타입 외부 호출은 반환 ⊤ + opaque([SA] 150, [RP] 510–511).
   - Step Out: [TH] 3035–3036 "호출 다음 지점, 반환값 반영" ↔ 호출 지점 유지 + Δ(D3).
   - Continue: [TH] 3053 "첫 reachable breakpoint" ↔ callee 안까지 하강, 분기점 정지, 없으면 루트 EXIT 로 스택 리셋([SA] 116, 152).
   - Previous Breakpoint: [TH] 3059–3062 ↔ 현재 프레임 안에서만 동작하다가 2026-10-29 operation 목록에서 제거(D4).
   - breakpoint 키: [TH] 3041 소스 줄 ↔ (파일, 줄)([SA] 153).
   - 표시 상태: [TH] 2958–2959 IN/OUT 구분 없음 ↔ IN, EXIT 만 OUT([SA] 160).
   - feasibility: [TH] 3073 "state reduced to ⊥" ↔ "변수 하나라도 ⊥", 빈 환경은 feasible(엔진 불변식 의존)([SA] 161).
8. **@IReturn 문법.** [TH] 1325–1330 은 수신자 = 식별자 또는 `identifier(identifier)` 캐스트만 ↔ 현재는 원문 경로·`IFace()` 일반화([DS] §8, 2026-11-27).
9. **`@LocalVar`.** [SQ] 1766(파라미터와 **지역변수**) ↔ [TH] 1356 `@Param`(파라미터만) — 학위논문은 2026-10-20 대체를 반영했다(불일치 아님, 이전 원고와의 차이).
10. **문서 내부 낡은 서술(참고).** `engine_api.py` 모듈 docstring(1–30행)은 "코어 불변", "edit-time", "스켈레톤, 본문 NotImplementedError", restore 전 직렬화를 말한다 — 현재 구현과 다르다. `evaluate` docstring(2789–2799, 옛 2730–2740)도 restore 기반 설명이다. `verify` docstring(2856–2858, 옛 2797–2799)은 Stage 1 inline 이라 쓴다. `EngineSession` 클래스 docstring(2098–2103)도 "DebugBatchManager snapshot/restore 로 감쌈" 이라 쓴다. 논문 근거로 docstring 을 인용하지 말 것.

---

## 부록 C. 미해결 질문·확인 불가 주장

framing 결정으로 무의미해진 항목은 뺐다(끝의 "삭제한 항목" 참조).

1. 이전 구현이 실제로 solc 검증을 돌렸는가 — 부분 해소: IntentKeeper 에 `compile_check()` 가 있으나 호출 이력 없음(부록 A-6). [PG] 460 "과거 compile-first 실패 이력" 의 내용은 미확인. SolQDebug/IntentChecker 투고 시점 구현이 별도 저장소였다면 그쪽은 미확인.
2. [IC] 의 **게재(accept) 판**이 `first_revision/main.tex` 와 같은지 확인하지 못했다. `paper/CLAUDE.md` 는 accept 되었다고만 적는다. 인용할 "이전" 서술은 게재판과 대조해야 한다.
3. 상태변수 진입 값: [PG] 109(2026-10-20 "상태변수 0 은 맞다")와 [RP] 68(같은 날 ⊤ 로 변경)이 충돌한다. 현재 코드·[DS] 는 ⊤. §3.2-4 가 "유일한 실질 변화" 이므로 결정 경위를 확정해 둘 가치가 있다.
4. 탐색 결정 F1·F4 의 내용은 기록에 없다([PG] 369–371). U4(modifier 흐름 모델)도 미확인([PG] 372–374).
5. 탐색 동작의 브라우저 실측 미확인(Continue 하강·분기점 정지·Select·Apply 후 커서) — [SA] 315–318, [RP] 635.
6. `verify` 가 지금 standalone(보존 states) 경로인지, inline 재해석인지 — [PG] 619 는 standalone 구현을 기록하지만 docstring(`engine_api.py` 2856–2858)과 `Engine.py` 1690(`_process_post_annotations(run)`)에 inline 흔적이 남아 있다. 코드 경로로 확인 필요.
7. memory heap(4단계)의 커밋 여부 — [RM] 139 는 ✅ 2026-11-27 이나 작업 트리에 미커밋 변경이 있다(`git status`: `Interpreter/Engine.py` 등). struct/enum 본문 추가 라우팅(2026-11-30)도 미커밋. 논문에서 "구현됨" 을 주장할 시점의 커밋을 확정해야 한다.
8. try 의 revert 롤백 미모델링([R9] §9.2)이 건전성에 미치는 영향 — 문서는 "모델링하지 않는다" 로만 적고, catch 경로 상태가 실제 상태를 포함하지 못할 수 있는지 판정이 없다.
9. 증분 편집 "이득" 의 정량 근거 — 수술 종류별 시간 측정(C4)은 미수행([RM] 223). §3.5 동기 문단과 RQ2 에 필요.
10. IntentKeeper 커밋 메시지가 날짜뿐이라 (B) 시점은 진행 로그 날짜에 의존한다. 로그 날짜와 커밋 시각의 교차 확인은 편집 시점 해석 제거(`reinterpret_from`)와 실행용 사본만 했다.

삭제한 항목(옛 §3): 옛 8 "원고 수준에서 이전 workflow 가 forward reference 를 어떻게 다뤘는가" — forward reference 는 이제 동기가 아니라 구현 정정(부록 A-3)이라 background 주장에 필요 없음(근거 미확인 표시는 A-3 에 남김). 옛 9 "이전 workflow 에 storage/memory 별칭 의미론이 없었다는 주장의 근거" — 저자 결정으로 이를 설계 변화로 주장하지 않음(결함 정정, 부록 A-4 에 재현 범위 주의만 남김).

---

## 리뷰어 예상 질문

1. **"slot 도출은 그냥 변수 목록 아닌가?"** — 새 기여로 주장하지 않는다. slot 종류는 annotation 방식에도 있었다(§1-2). 주장은 "목록이 구조 분석의 산물로 해석 전에 고정된다" 는 pipeline 상의 위치뿐이고, 172 → 70 누락 실측([RP] 345–398)은 엔진이 목록을 내야 하는 실용적 이유로만 쓴다.
2. **"왜 단계를 나누는가?"** — 재계산 범위(§3.5): 편집 = CFG·slot, 입력 = 해석, navigation = 없음. RQ2(재사용·응답성)로 측정한다. 단 증분 이득 측정(C4)이 아직 없다(부록 C-9).
3. **"design 절이 시스템 기술일 뿐 아닌가?"** — novelty 는 navigation operational semantics(§3.3, [SA])와 evaluation 에서 나온다. pipeline 은 그 semantics 가 정의되는 대상(CFG-with-states)을 고정하는 틀로만 제시한다.
4. **"추상 상태 위의 step/continue 는 무엇을 보장하는가?"** — [SA] §4 P1–P6 성질과 L2 불변식. 약점: L2 는 런타임 assert 만, 데이터셋 전수 확인 미수행([SA] 319–323), 브라우저 실측 미확인(부록 C-5).
5. **"입력이 없거나 적으면 결과가 대부분 ⊤ 아닌가?"** — 그렇다. 건전성(모든 진입 상태 포함)의 대가이며 ⊤ 비율을 함께 보고해야 한다(§3.2-3). 동적 배열도 예외가 아니다(2026-12-01 개정, DECISIONS A-30).
6. **"초기화식을 버리면 정밀도를 잃지 않는가?"** — 배포 직후 시나리오만 보는 것이 아니라 임의 시점 호출을 다루기 위한 선택([RP] D5). constant 는 값 사용. 필요한 시나리오는 사용자가 입력으로 좁힌다.
7. **"편집 직후 값을 보여 주던 이전 도구보다 퇴보 아닌가?"** — 편집 직후 값 피드백은 없다(Apply 필요). threats 에 명시(§3.5-3). 대신 navigation 은 엔진 호출 0.
8. **"증분 update 라면서 선언 편집은 전체 재분석인가?"** — 그렇다. 선언 수준 삭제·수정과 struct/enum 본문 추가는 결정된 라우팅 규칙으로 전체 재분석한다(§3.4-4). RQ2 에서 수술 종류별로 따로 센다([IP] 57–58).
9. **"건전성 주장의 범위는?"** — 외부 호출 효과·try 롤백·재진입·multi-transaction 은 모델 밖 가정이며 실측된 sound 하지 않은 Satisfied 사례가 있다(부록 A-7 예외 목록). threats 에 반드시 포함.
10. **"이전 도구(SolQDebug/IntentChecker)와 무엇이 다른가? 같은 저자 계열의 증분 개선 아닌가?"** — background 에서 annotation workflow 를 기술하고(§2), 차이는 pipeline 위치(slot 생산 주체·시점, 해석 트리거 분리)와 navigation semantics 로 한정해 말한다. 구현 정정(부록 A)은 기여로 세지 않는다. (이중 맹검: 이전 도구는 3인칭 인용.)
