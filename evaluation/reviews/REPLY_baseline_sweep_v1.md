# baseline 세션 전달 — (라) 생성 전수 점검 sweep_v1 의 실패·표시 대상 (2026-12-13, baseline 세션)

근거: LOG_baseline B-2026-12-13-136·137·139, 검증 회신 `VERIFY_B-2026-12-13-136.md`(통과). 대상 집합은 확인 묶음을 뺀 2,503 함수다. 이 문서와 보고 폴더에는 실패·표시 대상과 집계만 있다.

## 1. 실행

1. 커밋 3d40026f, 생성기 gen_cases d2-a.17·base_point d2-b.5, deps 엔진 지문 46c58074a66e. 함수 상한 1200 s, 타깃 상한 1800 s. 벽시계 6,603.2 s, 종료 코드 0.
2. 실행 결손은 없다. stage 는 모두 ok, invalid 0, 케이스 없는 함수 0, 상한 도달 0 이다.
3. 보고 폴더는 `evaluation/reviews/runlogs/B-2026-12-13-136/sweep_v1_report/` 다. `report.json` e15f1d02e4e9 와 표시 케이스 사본 61 개가 있다.
   - 오류 문구는 케이스 사본의 `engine_check.first` 에 있다. report 의 flagged_cases 행에는 문구 칸이 없다.

## 2. 집계

1. completeness: full 1,388, partial 662, unsupported 453. unsupported 사유는 yul 275, library_storage_param 104, eth_transfer 71, engine_error 3 이다.
2. engine_check: ok 2,269, yul_unsupported 231, engine_error 3.
3. 빈칸 수:
   - 도구 쪽 빈칸은 칸 2,244 개, 함수 903 개에 걸쳐 있다.
   - 생성기 쪽 빈칸은 칸 697 개, 함수 290 개에 걸쳐 있다.
4. baseline_ready = false 인 케이스는 30 개다(11 타깃). completeness 로는 full 10, partial 11, unsupported 9 다.
   - 사유는 path_expr 108 줄과 self 키 10 줄이다.
   - DECISIONS 27-3 에 따라 따로 센다. 하네스는 이 칸을 0 으로 실행하므로(no_storage) 확인 묶음 집계에서도 따로 센다.
5. evaluate 가 60 s 를 넘은 함수는 7 개로, ve.sol 3 개와 VotingEscrow.sol 4 개다. 최댓값은 267.9 s 다.

## 3. 표시 대상과 구분

구분은 baseline 판독과 검증 세션 의견이다. 사용자 결정은 아니다. 고칠지와 어떻게 고칠지는 구현 세션이 판단한다.

1. 결함 후보(생성기): `UniswapV2ERC20.transferFrom` 의 판단 기준 B 위반 1 건.
   - 칸은 `allowance[from][msg.sender]` 이고 검사는 `!= uint(int(-1))` 이다(0.8.0).
   - 계획에는 c = −1, 기준점 0, bounds_w1 [0, 2] 가 들어갔다. 2^256−1 로 접지 않은 것으로 보인다.
2. 타입 끝 성질(결함 아님으로 보임): 판단 기준 B 위반 2 건.
   - `ConfiguratorLogic.initReserve` 의 `input.underlyingAssetDecimals` 와 `PoolConfigurator.setAssetEModeCategory` 의 `categoryId` 다.
   - 둘 다 uint8 칸에서 `<= 255` 라 거짓 쪽 값이 없다.
3. 엔진 쪽 가능성이 큰 것: engine_error 3 건. 고치려면 코어 수정 승인이 필요할 수 있다.
   - `ArthLendingAMO.showAllocations`·`ArthPoolInvestorForV2.showAllocations`: "ValueError: call to 'mul': expected 2 arguments, got 1".
   - `Controller.removeStableCoin`(Amplify): "ValueError: storage 참조 'self' 를 묶기 전에 썼다".
4. 기준점 겹침(base_conflicts): 55 케이스, 합 123 건이다. 29 타깃(14 프로젝트)에 걸쳐 있다.
   - kept/wanted 118 건: 같은 칸에 기준점 요구가 둘 이상 와서 먼저 정한 값을 남긴 것이다. 칸 하나에 경계 하나만 맞출 수 있는 성질로, 기록 대상으로 본다.
   - unsatisfiable 5 건: 비교를 만족할 값이 없다고 판정된 것이다. 생성기 판단을 확인해 달라.
   - 해당 케이스는 report.json 의 flagged_cases(base_conflicts > 0)에 있다.
