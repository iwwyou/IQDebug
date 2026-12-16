# LOG_baseline — baseline 세션 작업 로그

덧붙이기만 하고 지우지 않는다. 항목 형식: 번호(B-날짜-순번) · 무엇을 바꿨나(파일, 코어 여부) · 왜(사용자 결정 / 세션 판단) · 검증할 주장(확인 가능한 문장) · 상태(검증 대기 / 검증됨 / 반려).
검증 회신은 `evaluation/reviews/VERIFY_<번호>.md`. 반려된 항목은 다음 항목에서 처리한다.
baseline 세션은 `evaluation/baselines/` 만 수정한다(예외: 이 로그 파일, `evaluation/reviews/REPLY_baseline_*.md` 회신).

B-2026-12-11-01 ~ 05 는 로그 체계(2026-12-11 도입) 이전 작업을 소급 기록한 것이다. 세부 수치의 원 출처는 `REPLY_baseline_inputs_c0c2c3.md` §9–§11.

---

## B-2026-12-11-01 — 실행 하네스: struct·배열 파라미터, 외부 라이브러리 링크, storage 참조 파라미터 (2026-12-08)

1. 무엇을: `evaluation/baselines/harness/case_v2.py`, `evaluation/baselines/harness/exec_record.py`. 코어 아님(엔진·`evaluation/Dataset/` 은 바꾸지 않았고 `storage_paths.py` 는 import 해서 읽기만 한다).
   - 하네스 빌드에 `extra_output = ["storageLayout"]` 추가, 산출물 dict 에 `link_refs`(bytecode.linkReferences)·`storage_layout` 추가.
   - storage 참조 파라미터(`T storage x`) i 번째를 하네스 상태변수 `__s<i>` 로 선언하고, 케이스 `params[].fields` 경로의 뿌리 이름을 `__s<i>` 로 바꿔 하네스 storageLayout 으로 `storage_paths.resolve` 해 slot 에 주입한다. 외부(public/external) 라이브러리 함수는 하네스 `__exposed` 에서 `Lib.f(__s0, …)` 로 부른다(DELEGATECALL).
   - struct·배열 파라미터는 fields 로 cast 튜플/배열 문자열을 만든다. 동적 길이는 `length` 행, 빠진 잎은 0 으로 채우고 `param_defaulted` 에, 쓰이지 않은 경로는 `param_unused` 에 기록한다.
   - 라이브러리 링크: `linkReferences` 를 따라 라이브러리를 재귀적으로 먼저 배포하고 hex 를 패치한다. 실패는 `library_not_built`·`library_cycle`·`library_deploy_failed`·`library_link_unresolved` 로 멈춘다(조용한 재시도 없음).
2. 왜: 사용자 결정(2026-12-08 "응 진행해줘"). §8 실행에서 이 세 가지가 실패 원인이었다.
3. 검증할 주장:
   - (a) storage 참조 파라미터 칸의 slot 은 엔진과 같은 경로 해석기(`evaluation/Dataset/storage_paths.resolve`)로 계산된다. 하네스가 따로 slot 공식을 갖지 않는다(`case_v2.py` 의 `sref_rows`).
   - (b) storage 참조 파라미터를 받는 비라이브러리 함수는 실행하지 않고 `storage_ref_param_external` 로 멈춘다. storage 참조 반환 함수는 `storage_ref_return` 으로 멈춘다.
   - (c) 바꾼 뒤에도 S0 3/3, synthetic 19/19 가 통과한다(`run_exec_s0.py`, `run_exec_synth.py`).
   - (d) 0 으로 채운 잎은 모두 결과 JSONL 의 `param_defaulted` 에 남는다 — 케이스에 없는 값을 하네스가 말없이 만든 경우가 기록 밖에 없다.
4. 상태: 검증 대기.

## B-2026-12-11-02 — `run_exec_v2.py --only <파일>` 옵션 (2026-12-08)

1. 무엇을: `evaluation/baselines/harness/run_exec_v2.py`. 정의 id 목록 파일로 표본을 거른다. 코어 아님.
2. 왜: 세션 판단 — 실패 함수만 다시 돌리기 위한 보조 기능.
3. 검증할 주장: `--only` 없이 돌린 결과는 옵션 추가 전과 같은 표본(앞 100 함수)을 고른다.
4. 상태: 검증 대기.

## B-2026-12-11-03 — d2-a.6 파일럿 실행 결과 (2026-12-10, `results/exec/pilot_v2_100_a6.jsonl`·`.log`)

1. 무엇을: 산출물만(코드 변경 없음). 메모 `REPLY_baseline_inputs_c0c2c3.md` §11.
2. 왜: 사용자 요청(구현 세션 d2-a.6 재생성 뒤 재실행).
3. 검증할 주장(모두 `pilot_v2_100_a6.jsonl` 에서 다시 셀 수 있어야 한다):
   - (a) 앞 100 함수 182 케이스 중 162 케이스가 실행까지 간다. H1 통과 99 함수, H2–H4 통과 90 함수.
   - (b) 실행 못 한 20 케이스는 ctor_revert 9 함수 18 케이스(PrimitiveEngine ×4, ArthPool, RewardsManager, UniswapPairOracle, Tranche, ArthLendingAMO)와 abstract_unimplemented 1 함수 2 케이스(CToken.seizeInternal)뿐이다.
   - (c) 종료: normal 78, revert 72, panic 12. 원인: target 64, target_on_env_value 20.
   - (d) C0 에서 E2 실패 21/90(23.3%).
   - (e) 케이스 칸 밖 slot 을 SLOAD 한 케이스 14 개(partial 6, unsupported 8)이고, completeness=full 인 케이스 중에는 0 개다. 이 주장은 구현–baseline 계약(full 이면 실행이 읽는 칸이 모두 케이스에 있다)의 실측 근거다.
4. 상태: 검증 대기.

## B-2026-12-11-04 — BorrowLogic.executeRepay panic 0x21 은 하네스 결함이 아니라는 판단 (2026-12-08)

1. 무엇을: 판단만(코드 변경 없음).
2. 왜: 세션 판단.
3. 검증할 주장: panic 0x21(enum 변환 실패)은 케이스 입력 `params.rateMode = 140` 이 `DataTypes.InterestRateMode(...)` 로 변환될 때 난다. 같은 함수에 rateMode 를 enum 범위 안 값으로 주면 0x21 이 나지 않는다. 즉 원인은 생성기의 enum 범위 미반영이다(구현 세션에 관찰로 전달함).
4. 상태: 검증 대기.

## B-2026-12-11-05 — 미해결 계약 차이: 하네스가 `unsupported_reason`·`unsupported_detail` 을 옮기지 않는다 (2026-12-11 발견)

1. 무엇을: 아직 없음(발견 기록). `case_v2.py` 는 결과에 `completeness` 만 옮기고, d2-a.8 `unsupported_reason`, d2-a.9 `unsupported_detail`·`engine_check.status = "yul_unsupported"` 는 옮기지 않는다.
2. 왜: 세션 판단. 구현 세션이 전한 계약 변경(CASE_SCHEMA d2-a.8·d2-a.9).
3. 검증할 주장(수정 후): 결과 JSONL 의 케이스마다 `unsupported_reason`·`unsupported_detail` 이 케이스 파일 값과 같다. 특히 `library_storage_param` 110 함수는 엔진에서는 미지원이지만 하네스는 B-01 경로로 실행할 수 있으므로, 비교표에서 "엔진 미지원 · 실행 가능" 으로 따로 셀 수 있어야 한다.
4. 상태: 수정 승인 대기(사용자).

## B-2026-12-11-06 — 결과 레코드에 미지원 사유 필드 옮기기 (B-05 처리)

1. 무엇을: `evaluation/baselines/harness/case_v2.py` 에 `_case_rec` 를 추가했다. 결과 레코드에 `unsupported_reason`·`unsupported_detail`·`engine_check_kind` 를 넣는다. 정상 경로와 하네스 예외 경로가 같은 함수를 쓴다. 코어 아님.
2. 왜: 사용자 결정(2026-12-11 "그렇게 해줘"). 구현 세션이 바꾼 계약은 CASE_SCHEMA d2-a.8·d2-a.9 이다.
3. 검증할 주장:
   - (a) `pilot_v2_100_a9.jsonl` 의 모든 레코드에서 세 필드가 같은 case_id 케이스 파일 값과 같다.
   - (b) a9 의 unsupported 27 케이스는 yul 16, library_storage_param 11 이고 manifest summary 의 `unsupported_reason` 집계와 같다.
   - (c) 그중 26 케이스가 H1–H4 를 통과한다. 남은 1 은 RewardsManager.rescueTokens#C3(ctor_revert)이다.
4. 상태: 검증 대기. B-05 는 이 항목으로 처리했다.

## B-2026-12-11-07 — d2-a.9 파일럿 실행 결과와 칸 밖 SLOAD 지표의 거짓 양성 (2026-12-11)

1. 무엇을: 산출물 `results/exec/pilot_v2_100_a9.jsonl`·`.log` 와 메모 `REPLY_baseline_inputs_c0c2c3.md` §12. 코드 변경은 B-06 뿐이다.
2. 왜: 사용자 요청으로 다시 실행했고, 거짓 양성 판단은 세션 판단이다.
3. 검증할 주장:
   - (a) 196 케이스 중 175 가 실행된다. 실패 21 은 ctor_revert 19 와 abstract_unimplemented 2 이다. 종료는 normal 81·revert 82·panic 12, C0 E2 실패는 21/90 이다.
   - (b) 칸 밖 SLOAD 는 15 케이스다. 그중 completeness=full 은 Tribe.transferFrom#C0 하나다.
   - (c) 그 두 slot(0x9a2017b9…, 0xe814ce2e…)의 첫 SLOAD 는 Tribe.sol:350 의 묶인 구조체(uint32+uint96) 대입이 만든 read-modify-write 이다. 읽은 값은 실행 결과에 영향을 주지 않는다. 두 slot 에 0 이 아닌 값을 넣어 다시 실행해도 exit·path_sig·반환값이 같아야 한다. 이 재실행은 아직 하지 않았다.
   - (d) 따라서 "full 이면 칸 밖 읽기 0" 계약은 이 사례로 깨지지 않는다. 다만 현재 지표(`sload_summary.target_not_in_case_unwritten`)는 read-modify-write 를 구별하지 못한다.
4. 상태: (a)·(b) 는 검증 대기. (c)·(d) 는 주장이고 확인 재실행은 하지 않았다. 지표 수정은 승인 대기(사용자).

## B-2026-12-11-08 — 케이스 로딩을 manifest 기준으로 바꾸고 판 확인 추가

1. 무엇을: `evaluation/baselines/harness/run_exec_v2.py` 에 `load_cases()` 를 추가했다. 이제 `cases_v2/manifest.json` 의 `cases` 목록만 읽고, 폴더의 다른 파일은 개수만 알린다. 다음 경우에는 멈춘다(SystemExit): 목록의 파일이 없을 때, 파일의 case_id 가 목록과 다를 때, 케이스의 `generator.version` 이 manifest `summary.generator` 와 다를 때. 코어 아님.
2. 왜: 구현 세션의 요청(I-2026-12-11-07)을 사용자가 전달했다. 폴더 전체를 읽다가 d2-a.8 CR 파일 14 개가 B-07 숫자에 섞였다.
3. 검증할 주장:
   - (a) `pilot_v2_100_a9m.log` 첫 줄은 "manifest d2-a.9, 182 케이스, manifest 밖 파일 0 개"이다.
   - (b) `pilot_v2_100_a9m.jsonl` 의 case_id 집합이 manifest `cases` 키 가운데 앞 100 함수에 속하는 것과 같다(182 개, CR 0 개).
   - (c) 함수 안 케이스 순서는 예전 glob 정렬과 같다(상대 경로 정렬).
4. 상태: 검증 대기.

## B-2026-12-11-09 — B-07 정정: CR 을 뺀 숫자와 Tribe 확인 재실행

1. 무엇을: 산출물 `results/exec/pilot_v2_100_a9m.jsonl`·`.log`, 확인 스크립트 `results/exec/tribe_rmw_check.py`, 메모 §12-정정. 하네스 코드는 바꾸지 않았다. 스크립트는 `storage_words` 를 실행 중에만 감싸 두 slot 을 추가한다.
2. 왜: 사용자 요청(구현 세션 전달). B-07 (a)·(b) 의 숫자는 오래된 CR 14 케이스가 섞인 것이었다.
3. 검증할 주장:
   - (a) B-07 (a) 대신: 182 중 162 가 실행된다. 실패는 ctor_revert 18·abstract_unimplemented 2 이다. 종료는 normal 77·revert 73·panic 12, C0 E2 실패는 21/90 이다.
   - (b) B-07 (b) 대신: 칸 밖 SLOAD 는 14 케이스(unsupported 9, partial 4, full 1)이다. full 1 은 Tribe.transferFrom#C0 이다.
   - (c) B-06 (b)·(c) 는 그대로 성립한다. unsupported 27 은 yul 16·library_storage_param 11 이고, 그중 26 이 실행된다.
   - (d) B-07 (c) 확인: Tribe#C0 의 두 slot 에 0xabab…ab 를 넣어도 exit·반환값·path_sig·문장 목록이 같다. 쓴 뒤 읽은 값의 위쪽 비트에 넣은 값이 남는다(read-modify-write).
4. 상태: 검증 대기. B-07 (a)·(b) 는 이 항목으로 대체한다. 칸 밖 SLOAD 지표 수정(read-modify-write 구별)은 여전히 사용자 승인 대기다.

## B-2026-12-11-10 — 검증 회신 반영: B-01 ~ 09 상태 (VERIFY_B-2026-12-11-01 ~ 09)

1. 무엇을: 상태 기록만 했다(코드 변경 없음).
2. 왜: 검증 세션 회신(2026-12-11).
3. 번호별 상태:
   - B-01: (a)(d) 검증됨, (b) 검증됨(사유 이름·주석이 틀렸다는 지적 수용), (c) 판단 불가. 후속 B-11(제안).
   - B-02: 검증됨.
   - B-03: 검증됨. (e) 의 해석은 칸 밖 읽기 지표 정리를 전제로 한다.
   - B-04: 첫 문장 검증됨. 원인 귀속("생성기 enum 범위 미반영")은 반려를 수용하고 철회한다. params.rateMode 는 uint256 이고, 140 은 DECISIONS 27-15 C0 규칙대로 만든 값이다. 이 panic 은 결함이 아니라 정해진 입력 규칙의 결과이고, 27-14 에 따라 디버깅 대상인 실행이다. 둘째 문장(범위 안 값이면 0x21 없음)은 판단 불가로 남긴다.
   - B-05: B-06 으로 처리됨(검증됨). `unsupported_detail` 뜻의 불일치는 구현 쪽 문제(VERIFY_I-2026-12-11-06)이고, 하네스는 값을 그대로 옮긴다.
   - B-06: 검증됨.
   - B-07: (a)(b) 반려(B-09 로 대체), (c)(d) 는 B-09 를 따른다.
   - B-08: 검증됨. if/elif 가 판 검사를 가리는 보완점은 B-11 에 넣는다.
   - B-09: (a)(b)(c) 검증됨, (d) 판단 불가. 실행 출력이 파일로 없고, "350 행의 읽기"라는 위치 주장을 확인하지 않았다. 후속 B-11(제안).
4. 상태: 기록 완료. B-11 은 사용자 승인 대기다.

## B-2026-12-11-11 — 칸 밖 읽기 판정: 값 바꿔 다시 실행 + SLOAD 위치 기록

1. 무엇을 바꿨나(코어 아님).
   - `evaluation/baselines/harness/case_v2.py`: `perturb_out_of_case`, `_outcome`, `PERTURB_FILLS`, `PERTURB_GAS` 를 추가하고 `run_case` 에서 호출한다. 결과 필드는 `out_of_case_perturb` 다.
   - `evaluation/baselines/harness/exec_record.py`: SLOAD 레코드에 `stmt`(문장 위치)와 `next_sstore`(`same_slot`·`same_stmt`)를 추가했다. 원 지표 `target_not_in_case_unwritten` 은 그대로다.
   - 산출물: `results/exec/pilot_v2_100_a9p.jsonl`·`.log`, `s0_check.log`, `synthetic_check.log`. 메모는 §13.
2. 왜: 사용자 결정(2026-12-11 "칸 밖 읽기는 제안한대로 해줘"). 방향은 VERIFY_B-2026-12-11-09 §5 의 섭동 판정이다. 가스 상한은 세션 판단이다. History.find 에서 상한 없는 섭동 추적이 60 초를 넘겨 anvil 이 묶였다.
3. 검증할 주장:
   - (a) a9p 의 원 실행 결과(H 단계, exit, path_sig, statements, sload_summary)는 182 케이스 모두 a9m 과 같다. 판정을 더해도 원 실행은 바뀌지 않는다.
   - (b) 칸 밖 읽기는 14 케이스, 27 slot 이고 effect=true 는 11 slot 이다. completeness 별로 보면 full 1 케이스는 effect 0, partial 4 케이스는 모두 effect, unsupported 9 케이스 가운데 4 케이스가 effect 다.
   - (c) Tribe.transferFrom#C0 의 두 slot 은 first_read_stmt 가 Tribe.sol:350 이고, `first_read_next_sstore` 가 {same_slot: true, same_stmt: true} 이며, 두 시도 모두 same=true 다. 이것으로 VERIFY_B-09 (d) 의 실행 근거와 위치 근거가 파일에 남는다.
   - (d) RMW 꼴 slot 12 개는 모두 effect=false 다. 그러나 RMW 꼴이 아닌 slot 에도 effect=false 가 있다(VotingPower.sol:366·396). 따라서 위치 모양은 판정을 대신하지 못한다.
   - (e) trace_error 시도는 0 회다. 가스 상한 `gas_cap` 은 slot 마다 기록된다.
   - (f) 지금 코드로 S0 와 synthetic 이 PASS 다(로그 파일에 FAIL 0). 이것으로 B-01 (c) 를 다시 판정할 수 있다.
   - (g) 한계: 두 값(1, 0xab…ab)에서 같다는 것이지 모든 값에 대한 증명은 아니다. 가스 상한(원 실행 × 4, 최소 30 만)에 걸린 차이도 effect 로 센다.
4. 상태: 검증 대기.

## B-2026-12-11-12 — 검증 회신 반영: B-11, B-01 (c), B-09 (d) (VERIFY_B-2026-12-11-11, -01, -09 갱신 줄)

1. 무엇을: 상태 기록만 했다(코드 변경 없음).
2. 왜: 검증 세션 회신(2026-12-11). 반려 내용은 소스(`VotingPower.sol:330·331·366·396–402`)에서 직접 확인했다.
3. 번호별 상태:
   - B-01 (c): 검증됨.
   - B-09 (d): 검증됨. 350 행은 구조체 두 멤버를 모두 덮어쓰므로, 아래 한계와 무관하다.
   - B-11 (a)(c)(e)(f): 검증됨.
   - B-11 (b)(d): 숫자는 검증됨, 해석은 반려(수용).
     - `_outcome` 은 SSTORE(slot·값)와 LOG 를 비교하지 않는다. 그래서 읽은 값이 쓰는 값이나 쓰는 위치로만 흘러가면 effect=false 가 된다.
     - 실제 거짓 음성: VotingPower._stake#C0·#C2a 의 :330·:331(`x = x + t`), :366(`numCheckpoints` 가 쓰는 위치와 값을 정한다).
     - 따라서 지금의 effect=false 는 "반환·경로에 영향 없는 읽기"일 뿐이다.
     - §13-4 의 해석("RMW 꼴 12 개는 모두 영향 없음")도 철회한다. 그중 4 개는 복합 대입이다.
     - §13-5 의 "full 이면 영향 있는 칸 밖 읽기 0" 은 고치기 전까지 "반환·경로 기준" 이라는 단서를 붙인다.
     - 반려된 내용은 B-13 에서 처리한다(사용자 승인 대기).
   - B-11 (g): 한계 목록에 "비교 대상이 반환·경로뿐" 을 더한다(B-13 에서 해소 예정).
4. 상태: 기록 완료.

## B-2026-12-11-13 — 섭동 판정에 storage 쓰기·이벤트 비교 추가 (B-12 반려 처리)

1. 무엇을 바꿨나(코어 아님).
   - `evaluation/baselines/harness/exec_record.py`
     - SSTORE 값을 기록하고 `sstore_seq` 를 레코드에 넣는다.
     - `trace_logs`(callTracer withLog)를 추가했다.
   - `evaluation/baselines/harness/case_v2.py`
     - `_outcome` 에 logs·sstores 를 더했다.
     - `_writes_same`(섭동 slot 자신의 쓰기는 보존 비트만 다르면 같다)을 추가했다.
     - `PERTURB_FILLS` 에 2^256−1 을 더했다.
     - 시도마다 `hit_gas_cap` 을 남긴다.
   - 산출물: `results/exec/pilot_v2_100_a9q.jsonl`·`.log`(a9p 대체), `s0_check.log`·`synthetic_check.log` 갱신. 메모는 §14.
2. 왜: 사용자 결정(2026-12-11 "응", VERIFY_B-2026-12-11-11 §5 의 방향). 2^256−1 추가는 세션 판단이다. 첫 시험에서 비트 규칙이 덧셈(:330, t 짝수 → t|1)에 속았다.
3. 검증할 주장:
   - (a) a9q 의 원 실행(H, exit, path_sig, statements, sload_summary)은 182 케이스 모두 a9m 과 같다.
   - (b) 칸 밖 읽기는 14 케이스·27 slot, effect=true 는 16 slot 이다. full 1 케이스는 effect 0, partial 4/4, unsupported 6/9 이다.
   - (c) a9p → a9q 에서 판정이 바뀐 slot 은 VotingPower._stake#C0 의 :366·:330·:331 과 #C2a 의 :330·:331 다섯 개뿐이고, 모두 false → true 다.
   - (d) Tribe#C0 의 두 slot 은 세 시도 모두 diff 가 비어 있다(이벤트·쓰기 포함).
   - (e) _stake#C0 :331 은 1 과 0xab…ab 에서 same=true 이고 2^256−1 에서만 다르다. 비트 규칙이 값의 우연에 속는 한계가 남아 있다는 실측 근거다.
   - (f) VotingPower._writeCheckpoint#C0 :396(분기 조건 `fromBlock == blockNumber` 의 값)은 effect=false 다. 이 slot 은 진짜 입력인데 세 시도 값이 등호를 맞히지 않아서 놓친 것이다. 섭동 판정의 한계 사례다.
   - (g) trace_error 0 회, hit_gas_cap 6 회(SushiToken ×2·History.find, 0xab…ab·2^256−1). 그 세 slot 은 fill 1 에서도 effect 다.
   - (h) S0·synthetic PASS, FAIL 0.
4. 상태: 검증 대기.

## B-2026-12-11-14 — 검증 회신 반영: B-13 (VERIFY_B-2026-12-11-13)

1. 무엇을: 상태 기록만 했다(코드 변경 없음).
2. 왜: 검증 세션 회신(2026-12-11).
3. 번호별 상태:
   - B-13 (a)(b)(c)(d)(f)(g)(h): 검증됨.
   - B-13 (e): 숫자는 검증됨, 해석은 보완을 수용한다. :331 을 2^256−1 로 잡은 것은 쓰기 비교가 아니라 checked 덧셈의 overflow panic 이다. `_writes_same` 은 보존 비트를 값의 비트 일치로 추론하므로, 시도 값을 늘려도 우연을 줄일 뿐 없애지 못한다. 메모 §14-2 의 "모든 비트 1 은 이 우연을 깬다"는 설명은 이 범위로 좁힌다. checked 덧셈에서 overflow 경로로 잡힐 뿐이고, unchecked·뺄셈·곱셈에서는 보장이 없다.
   - 제안 두 가지는 사용자 판단 대기다(B-15 후보).
     - (가) 허용 차이 비트를 storage layout 으로 정한다. 쓰기 문장이 대입하지 않는 멤버 비트와 padding 비트만 허용한다.
     - (나) 원 실행에서 그 SLOAD 값과 비교되는 상대 피연산자를 시도 값에 더한다. :396 의 등호 분기 같은 꼴을 잡기 위해서다.
4. 상태: 기록 완료.

## B-2026-12-11-15 — 설계안: 실행 기반 입력 칸 완전성 정답지 (`evaluation/baselines/SLOT_COMPLETENESS_ORACLE.md`)

1. 무엇을: 설계 문서를 새로 만들었다(코드 변경 없음, 코어 아님).
   - 정답지 정의: 진입값 의존 소스 읽기, 필드 단위.
   - 엔진 계약 대응: DECISIONS 30·27-18·27-22.
   - trace 기반 SLOAD 이름표 붙이기와 비트 마스크 먼저 쓰임 판정.
   - 결과 분류 6 종과 함수 단위 요약, 한계, 합성 회귀 14 사례, 사용자 결정 4 건.
2. 왜: 사용자 요청(2026-12-11 "일단 그렇게 해줘"). 외부 LLM 검토 두 차례와 VERIFY_B-09·11·13 을 반영했다. 섭동 판정(B-11·13)을 주 판정에서 내리는 것은 세션 판단이고, 근거는 메모 §0-3 이다(결과와 무관한 중간 읽기).
3. 검증할 주장:
   - (a) 메모 §0-4 의 거짓 음성이 실제로 있다. `exec_record.analyze_trace` 의 `written_before` 는 (storage, slot) 단위이므로, 같은 slot 의 다른 멤버를 먼저 쓴 뒤 읽으면 칸 밖 읽기 지표에서 빠진다.
   - (b) §2 의 계약 대응이 DECISIONS 30 (a)–(d)·27-18·27-22 의 문구와 맞다.
   - (c) §3 알고리즘이 §6 의 14 사례에서 적힌 기대 판정을 낼 수 있다. 정보가 모자라 판정할 수 없는 사례가 있으면 지적해 달라.
4. 상태: 사용자 검토 대기(검증 요청은 사용자 확인 뒤에 보낸다).

## B-2026-12-11-16 — 설계안 §7 사용자 결정 반영과 공유 경로

1. 무엇을: `evaluation/baselines/SLOT_COMPLETENESS_ORACLE.md` 의 상태 줄과 §7 을 고쳤다.
   - memory 복사는 모든 멤버 읽기로 본다.
   - modifier·callee·라이브러리 안의 읽기도 판정에 넣는다.
   - bytes·string 의 칸 표현은 구현 세션이 확인한다.
   - DECISIONS 등록은 검증과 확인 뒤에 한다.
2. 왜: 사용자 결정(2026-12-11 "그렇게 해줘"). 공유 경로는 사용자 지정이다(검증 세션에만 보내고, 검증 세션이 검증한 뒤 구현 세션에 전달한다).
3. 검증할 주장: B-15 의 (a)–(c), 그리고 §7 의 결정 1·2 가 DECISIONS 30 과 충돌하지 않는다.
4. 상태: 검증 대기.

## B-2026-12-11-17 — 검증 회신 반영: B-15·16 (VERIFY_B-2026-12-11-15), 설계안 2판

1. 무엇을: `evaluation/baselines/SLOT_COMPLETENESS_ORACLE.md` 를 2판으로 고쳤다(문서만, 코드 변경 없음).
   - §0-4: 요약 수준의 거짓 음성은 `in_case` 가 slot 단위라서다. `written_before` 는 레코드 수준이다.
   - §2-1: "모든 후보 callee" 한정을 넣었다.
   - §2-2: 합집합 대응을 적었다.
   - §2-3: 3 단계 초과 단서를 넣었다.
   - §2-4: 경계 검사 길이는 결정 대기다(엔진 I33 과 어긋난다).
   - §2-5: 키 index 먼저 쓰임(27-18·22) ↔ §3-6, 필드 먼저 쓰임 ↔ §3-5 로 나눴다.
   - §3-3: 길이 slot 우선 규칙과 `write_support` 를 넣었다.
   - §3-4: `unmapped_write` 를 넣었다.
   - §3-5: M 의 출처를 적었다.
   - §3-6: 풀 수 없는 unfilled 행은 AST 뿌리 경로 이름표로 맞춘다(KECCAK 입력 수집은 안 한다).
   - §6: 사례 5 를 둘로 나눴다. 5-1·10-1·12-1 을 더했고, 9·10·12 의 기대를 보완했다.
   - §7-1: 배열 멤버는 원소 전체다.
   - §7-2: A.1-7 근거, `super`·`this.f()`, 미구현 요약을 넣었다.
   - §7-6: 결정 대기 항목을 더했다.
2. 왜: 검증 세션 회신(2026-12-11). 대부분 수용했다.
   - (a) "부분 성립"을 수용해 §0-4 를 정정했다. 내 원래 예는 요약 수준의 거짓 음성이 아니었다.
   - §3-6 에서 KECCAK 입력 대신 AST 이름표를 고른 것은 세션 판단이다. structLog 는 메모리를 끄고 있어 KECCAK 입력을 보려면 추적 설정을 바꿔야 하기 때문이다.
3. 번호별 상태:
   - B-15 (a): 부분 검증됨, 정정 반영. (b): 대부분 검증됨, §2-1·3·5 반영, §2-4 는 사용자 결정 대기. (c): 11/14 검증됨, 9·10·12 보완 반영.
   - B-16: 검증됨(결정 1·2 충돌 없음). 보완은 반영했다.
4. 상태: §7-6 사용자 결정 대기. 검증 세션이 메모(1판)와 VERIFY 를 구현 세션에 전달했다. 2판 변경분은 이 항목을 근거로 다시 검증을 받는다.

## B-2026-12-11-18 — 구현 세션 엔진 칸 확인 반영 (I-2026-12-11-21, VERIFY_I-2026-12-11-21 §5), 설계안 3판

1. 무엇을: `evaluation/baselines/SLOT_COMPLETENESS_ORACLE.md` 를 3판으로 고쳤다(문서만).
   - §7-1: 엔진도 모든 멤버 leaf 를 칸으로 낸다. 계약 차이는 없다.
   - §7-3: bytes·string 은 opaque unfilled(tool) 칸이다. 뿌리 경로 이름표로 `known_unfilled` 로 센다.
   - §7-6: 계약 차이 확정과 그 범위.
   - §4: `inconclusive(summarized_callee)` 를 더했다.
2. 왜: 구현 세션 확인 결과를 검증 세션이 전달했다(2026-12-11). 검증 세션의 질문 "하네스가 abstract 대신 하위 계약을 배포하는 경우가 있는가"에 대한 답은 없다는 것이다.
3. 검증할 주장:
   - (a) `case_v2.harness_for`(`case_v2.py:233-240`)는 `fullyImplemented = false` 인 계약을 `abstract_unimplemented` 로 멈추고 하위 계약을 만들지 않는다.
   - (b) `fullyImplemented = true` 인 abstract 계약은 `contract __H is <이름>` 으로 상속만 하고 함수를 override 하지 않는다. 그래서 하네스 실행이 엔진의 미구현 요약 callee 본문을 대신 실행하는 경우는 없다.
4. 상태: 검증 대기. §7-6 은 사용자 결정 대기다.

## B-2026-12-11-19 — 검증 회신 반영: B-17·18 (VERIFY_B-2026-12-11-17), 설계안 4판

1. 무엇을: `evaluation/baselines/SLOT_COMPLETENESS_ORACLE.md` 를 4판으로 고쳤다(문서만).
   - (1) §3-3 에 판정 순서(`write_support` → `length` → 나머지)를 넣었다. 사례 10-1 이 `write_support` 가 된다.
   - (2) §4 에 `contract_gap` 분류(5-1)와 함수 요약 `full_contract_gap` 을 더했다. 사례 9 기대값을 엔진 수정 전과 후로 고정했다(§7-6).
   - (3) §2-6 을 "§7 에서 결정됨" 으로 바꿨다.
   - (4) §3-4 bytes 줄을 §7-3 으로 고쳤다.
   - 사례 12 를 (가) internal(JUMP)과 (나) public/external(DELEGATECALL)로 나눴다.
   - §7-2 의 지난 판 흔적을 I-21 확인 결과로 바꿨다.
   - §3-6 이름표 대조에 지역 storage 포인터 번역(D2-30 (b))을 넣었다.
   - 파일럿 보고에 `alias_unknown` 비율을 넣기로 했다.
   - §5 한계에 B-18 (b) 단서(callee 해석이 solc 와 같다는 전제)를 더했다.
2. 왜: 검증 세션 회신(2026-12-11). 모두 수용했다.
3. 번호별 상태:
   - B-17: 검증됨(반영 확인). 3판 안의 어긋남 넷은 이 항목에서 고쳤다.
   - B-18 (a): 검증됨. (b): 검증됨(단서 반영).
4. 검증할 주장: 4판에 VERIFY_B-17 의 지적 (1)–(4) 와 남은 오류 셋이 모두 들어갔고, 새 어긋남이 없다.
5. 상태: 검증 대기. §7-6 은 사용자 결정 대기다.

## B-2026-12-11-20 — 검증 회신 반영: B-19 (VERIFY_B-2026-12-11-19), 설계안 5판

1. 무엇을: `evaluation/baselines/SLOT_COMPLETENESS_ORACLE.md` 를 5판으로 고쳤다(문서만).
   - §6-9 를 index 출처별로 나눴다. (가) 파라미터 → covered/known_unfilled, (나) 대상 함수 지역 → known_unfilled, (다) callee 지역 → contract_gap(엔진 수정 전), (라) 대조 사례 → missing_confirmed.
   - §4 5-1 에 contract_gap 판정 조건 (가)–(라)를 AST 규칙으로 넣었다. 조건이 하나라도 안 맞으면 missing_confirmed 다.
   - §4 논문 보고의 읽기 단위 분포에 contract_gap 을 넣고, 같은 문단에 inconclusive 사유별 수와 alias_unknown 비율을 적게 했다.
   - §7-6 은 §6-9 를 가리키게 했다.
2. 왜: 검증 세션 회신(2026-12-11). 모두 수용했다. "새 어긋남 없음"(B-19 의 4)은 반려를 수용한다. 사례 9 의 기대를 한 값으로 고정한 것이 I-21 probe 결과와 어긋났다.
3. 번호별 상태: B-19 — 반영은 검증됨, "새 어긋남 없음" 은 반려(이 항목에서 처리).
4. 검증할 주장:
   - (a) 5판의 contract_gap 조건 (다) 가 I-21 probe a4(callee 지역 키)에서만 성립하고, a1·a2·a3 에서는 성립하지 않는다.
   - (b) §6-9 의 (가)–(라) 기대가 §3·§4 규칙에서 나온다.
5. 상태: 검증 대기. §7-6 은 사용자 결정 대기다.

## B-2026-12-11-21 — 설계안 6판: 동적 배열 길이는 독립 입력이 아니다 (사용자 지적)

1. 무엇을: `evaluation/baselines/SLOT_COMPLETENESS_ORACLE.md` §2-4·§2-6·§3-4·§7-6 을 고쳤다(문서만).
   - 동적 배열의 길이는 따로 입력하는 칸이 아니다. 사용자가 + 로 넣은 원소 수다(DECISIONS A-29·A-30). 미설정이면 길이 ⊤ 이다.
   - 정답지는 길이 slot 읽기를 그 배열 칸의 읽기로 대조한다.
   - §7-6 의 질문을 바꿨다. "길이 칸을 만들지"가 아니라 "원소 쓰기의 경계 검사만으로 읽는 배열에 엔진이 배열 칸(원소 추가 자리)을 내야 하는지"다.
   - 엔진이 칸을 내지 않아도 배열이 미설정(길이 ⊤)이므로 건전성은 유지되고 정밀도만 잃는다는 점을 적었다.
2. 왜: 사용자 지적(2026-12-11 "length는 원래 디버깅 입력이 아니고 사용자가 동적배열에 원소를 추가하는 형태 아니야?"). 확인 결과 맞다. B-15 ~ B-20 의 "길이 칸" 표현은 이 항목으로 정정한다.
3. 검증할 주장:
   - (a) 6판의 §2-4 가 DECISIONS A-29·A-30(INPUT §3.2)과 맞는다.
   - (b) 엔진 칸이 없는 배열은 미설정(길이 ⊤·원소 ⊤)으로 해석되어, 경계 검사 갈래가 둘 다 가능해진다(건전). 엔진 쪽 근거 확인을 부탁한다.
   - (c) §6-9 의 기대(배열 칸 기준)가 이 정정과 어긋나지 않는다.
4. 상태: 검증 대기. §7-6 은 사용자 결정 대기다.

## B-2026-12-11-22 — 검증 회신 반영: B-20·21 (VERIFY_B-2026-12-11-20), 설계안 7판

1. 무엇을: `evaluation/baselines/SLOT_COMPLETENESS_ORACLE.md` 를 7판으로 고쳤다(문서만).
   - §4 5-1 (다): 27-18 예외를 지웠다. 판정 조건을 "그 배열의 엔진 칸이 하나도 없다(AST 뿌리 이름표)"로 바꿨다. 엔진은 순수 대입 왼쪽이면 `entry_eq_label` 을 시도하지 않는다(`engine_api.py:2199-2203`). 정답지는 엔진의 라벨 규칙을 다시 구현하지 않는다.
   - §6-9 (가): 생성기는 동적 배열 칸에 늘 원소 3 개를 넣는다(`make_cases.py:53·514`). 그래서 기대는 covered 다. 원소가 컨테이너면 known_unfilled 다(`:511-513`).
   - §6-9 (라): 같은 index 의 읽기 `x = values[j]`(엔진 칸 없음) → missing_confirmed 로 바꿨다.
   - §2-4·§7-6: 엔진 동작 서술을 사실대로 고쳤다. 길이 ⊤ 이면 경계 안으로 보고 정상 쪽으로만 계속하며, revert 갈래나 revert 가능 표시가 없다.
2. 왜: 검증 세션 회신(2026-12-11). 모두 수용했다.
   - B-21 의 "통과할 수도 revert 할 수도로 다룬다" 는 반려를 수용하고 철회한다.
   - B-20 (라) 의 기대 missing_confirmed 도 반려를 수용한다. 그 사례는 엔진 계약상 contract_gap 이었다.
   - (가) 의 생성기 동작은 내가 `make_cases.py` 에서 직접 확인했다.
3. 번호별 상태:
   - B-20 (a): 부분 검증, (다) 정정 반영. (b): (가)–(다) 검증됨, (라) 반려 → 이 항목에서 처리.
   - B-21 (a): 검증됨. (b): 건전성은 검증됨, 동작 서술은 반려 → 이 항목에서 처리. (c): 검증됨, 보완 반영.
4. 검증할 주장:
   - (a) 7판 5-1 (다) 의 "엔진 칸이 없으면" 조건이, 엔진이 같은 배열의 다른 칸을 낸 경우를 contract_gap 으로 분류하지 않는다.
   - (b) §6-9 (가) 의 생성기 근거가 맞다.
5. 상태: 검증 대기. §7-6 은 사용자 결정 대기다.

## B-2026-12-11-23 — 검증 회신 반영: B-22 (VERIFY_B-2026-12-11-22), 설계안 8판, 리터럴 index 길이 미해결 항목

1. 무엇을: `evaluation/baselines/SLOT_COMPLETENESS_ORACLE.md` 를 8판으로 고쳤다(문서만).
   - §4 5-1 (다): "그 배열"을 길이 slot 으로 정하는 배열 인스턴스로 정의했다. 엔진 칸은 `storage_paths.resolve` 로 기준 slot 을 푼다. 풀 수 없는 같은 모양 칸이 있으면 `alias_unknown` 이다.
   - §6-9 (가): 인용을 원소 칸 갈래 `make_cases.py:536-549` 로 고쳤다. 511-513 규칙은 배열 전체 칸 갈래로 한정했다.
   - §6-9 (마): 리터럴 index 사례를 더했다.
   - §7-7: 미해결 항목을 더했다. 리터럴 index 원소만 있는 동적 배열의 길이는 누가 정하는가.
2. 왜: 검증 세션 회신(2026-12-11). (a)(b) 는 수용했다. 리터럴 index 는 확인 권고를 따라 `make_cases.py:537-538` 을 직접 읽었다. 그 결과 생성기는 리터럴 index 칸이면 `array_lengths` 에 넣지 않는다. 그리고 하네스(`case_v2.storage_words`)는 길이 행이 있을 때만 길이를 심는다. 이것은 사례 하나가 아니라 생성기와 하네스 사이의 잠재적 계약 빈틈이라고 판단했다(세션 판단).
3. 검증할 주장:
   - (a) 생성기는 리터럴 index 원소 칸에 길이 행을 만들지 않는다(`make_cases.py:537-538`).
   - (b) 엔진 입력 해석(`DebugInitializer.finalize_entry_arrays`)이 이 경우 길이를 어떻게 정하는가. 가장 큰 index + 1 인가, ⊤ 인가. 확인을 부탁한다.
   - (c) 파일럿 a9q 의 0x32 panic 은 1 건(EnumerableMap._get#C0)이고, 그 케이스에는 `map._entries` 길이 행(3)이 있다. 그래서 이 빈틈 때문에 생긴 실행은 파일럿에서 확인되지 않았다.
4. 상태: 검증 대기. §7-6·§7-7 은 사용자 결정 대기다(§7-7 은 구현 세션 확인 뒤).

## B-2026-12-11-24 — 검증 회신 반영: B-23 (VERIFY_B-2026-12-11-23), 설계안 9판

1. 무엇을: `evaluation/baselines/SLOT_COMPLETENESS_ORACLE.md` §7-7 을 고쳤다(문서만).
   - 엔진 규칙을 적었다(`finalize_entry_arrays`: 리터럴 원소면 max+1, 변수 index 칸이 있으면 ⊤, `.length` 입력이 있으면 그 값).
   - 하네스와의 차이 (i)(ii) 를 적었다.
   - 방안 (가)(생성기가 길이 행을 만든다)를 권고했다.
2. 왜: 검증 세션 회신(2026-12-11). 차이 (ii) 는 검증 세션이 찾았다. 방안 (가) 권고는 검증 세션 의견과 내 판단이 같다. 하네스가 엔진 입력 해석을 다시 구현하지 않기 위해서다.
3. 번호별 상태: B-23 (a) — 검증 세션이 (가)(나)를 판정하지는 않았지만 8판 반영은 성립. (b): 확인됨(max+1). (c): 수 일치(케이스는 열어 보지 않음).
4. 상태: §7-6·§7-7 은 사용자 결정 대기다. 생성기 수정은 구현 세션의 일이다.

## B-2026-12-11-25 — 구현 세션 I-25 전달 반영(검증 세션 경유, VERIFY_I-2026-12-11-25), 설계안 10판

1. 무엇을: `evaluation/baselines/SLOT_COMPLETENESS_ORACLE.md` 를 10판으로 고쳤다(문서만, 코어 아님). 코드는 고치지 않았다.
   - 머리 상태: §1 → DECISIONS 27-24, §7-6·§7-7 → DECISIONS 27-23.
   - §2-4: 27-23 이후 상태변수 동적 배열은 배열 칸 하나. 칸이 여전히 없는 꼴 (A) I38 꼴 원소 index 순수 대입, (B) 앞부분을 옮길 수 없는 동적 배열 순수 대입(`lists[c][j] = v`)을 적었다. 리터럴 index 길이 밖 **읽기**는 값만 ⊥ 이고 출구가 남으므로 "길이 밖 읽기"를 엔진 도달성으로 판정하지 않는다고 적었다.
   - §4 5-1: contract_gap 목록 = (A)·(B).
   - §6-9: (가)(다)(마)의 기대를 27-23 기준으로 고쳤다. (나)는 `covered` 기대이지만 실행 확인이 필요하다고 적었다. (라)는 (A)·(B) 꼴로 다시 만든다. (바) (B) 꼴, (사) (A) 꼴 사례를 더했다.
   - §7-6·§7-7: 결정됨으로 표시했다. 남은 길이 차이 (iii) 파라미터 배열 `p[5]`, (iv) I38 꼴 바깥 리터럴 index 를 적었다(a11 0 건).
2. 왜: 검증 세션 전달(2026-12-11). 사용자 결정은 LOG_impl I-25 의 인용으로만 확인했다(검증 세션도 같다). 이 세션에서는 사용자에게 직접 받지 않았다.
3. 검증 가능한 주장:
   - (a) manifest `summary.generator` = d2-a.11, cases 182 (이 세션에서 읽어 확인). 하네스 `load_cases` 의 판 확인은 판 문자열을 고정하지 않으므로 고칠 것이 없다.
   - (b) 설계안 10판의 문장은 VERIFY_I-2026-12-11-25 §2·§3·§7 과 어긋나지 않는다.
   - (c) §6-9 (나)의 `covered` 기대는 추정이다(합성 사례 미실행).
4. 하지 않은 것: a11 파일럿 재실행(설계안 §8 에 따라 정답지 구현 뒤에 센다). (B) 꼴 파일럿 건수 세기(엔진 탐침 필요).
5. 상태: 검증 대기.

## B-2026-12-11-26 — 검증 회신 반영: B-25 (VERIFY_B-2026-12-11-25), 설계안 11판

1. 무엇을: `evaluation/baselines/SLOT_COMPLETENESS_ORACLE.md` 를 11판으로 고쳤다(문서만).
   - §2-4 (A): 원소 index 뿐 아니라 안쪽 키를 옮길 수 없는 순수 대입(`ps[i].m[k] = v`, k = callee 지역)도 칸이 없다고 넓혔다.
   - §6-9 (나)를 (나-1) 원소 index 자리 → `covered`, (나-2) 앞부분 키 자리 → `known_unfilled` 로 나눴다. (사)에 안쪽 키 사례를 더했다.
   - §7-7 에 (v)(I38 꼴 비리터럴 원소 칸의 안쪽 길이 행 없음, 27-23 전부터, a11 0 건)를 더했다.
2. 왜: 검증 세션 권고를 그대로 따랐다(내 판단도 같다).
3. 번호별 상태: B-25 (a) 검증됨. (b) 대체로 성립 → 두 곳을 넓혀 반영. (c) 검증됨(원소 index 자리에 한해, 나눠서 반영).
4. 상태: 문서 반영은 검증 권고 그대로라 따로 검증을 요청하지 않는다. (B) 꼴 엔진 처리와 (v) 생성기 처리 여부는 사용자 결정 대기.

## B-2026-12-11-27 — 사용자 결정 기록: §2-4 (B) 꼴 = 엔진이 전체 칸을 남긴다(검증 세션 경유)

1. 무엇을: `SLOT_COMPLETENESS_ORACLE.md` §7-6 과 §6-9 (바)에 결정과 "구현되면 바뀌는 기대"를 적었다(문서만). §4 5-1 목록과 (바)의 현재 기대(a11 = `contract_gap`)는 그대로 두었다. 구현 전이기 때문이다.
2. 왜: 사용자 결정(2026-12-11, 원문 "전자로 해줘" — 읽기처럼 전체 칸을 남겨 partial 로). 검증 세션이 전달했고, 이 세션에서는 사용자에게 직접 받지 않았다.
3. 할 일: 구현 세션의 구현이 끝나면 §4 5-1 목록에서 (B)를 빼고, (바) 기대를 `known_unfilled` 로 바꾸고, 기준 생성기 판을 적는다. (A)에 같은 규칙을 쓸지는 사용자 결정 대기다.
4. 상태: 기록 항목(검증 요청 안 함).

## B-2026-12-11-28 — 사용자 결정 기록: §2-4 (A) I38 꼴도 전체 칸(검증 세션 경유), contract_gap 존치 제안

1. 무엇을: `SLOT_COMPLETENESS_ORACLE.md` §7-6 에 (A) 결정과, 구현 뒤 §4 5-1 목록이 비는 것을 적었다. `contract_gap` 분류는 빈 목록으로 남기자고 제안했다(결정 대기). §6-9 (바)에 "(사)도 같다"를 더했다(문서만).
2. 왜: 사용자 결정(2026-12-11, 원문 "같은규칙을 적용해줘"). 검증 세션이 전달했고, 이 세션에서는 직접 받지 않았다. 존치 제안은 내 판단이다. a11 결과를 같은 분류로 읽을 수 있고, 새 계약 차이를 따로 보고할 자리가 생긴다.
3. 할 일: 구현 뒤 §4 5-1 목록에서 (A)·(B)를 빼고 (바)·(사) 기대를 `known_unfilled` 로 바꾼다.
4. 상태: 기록 항목. 존치 제안은 사용자 결정 대기.

## B-2026-12-11-29 — 구현 세션 I-27 전달 반영(검증 세션 경유, VERIFY_I-2026-12-11-27), a12 하네스 확인, 설계안 12판

1. 무엇을:
   - 하네스 실행(코드 수정 없음): `run_exec_v2.py --only <a12 에서 바뀐 4 함수> --out a12_changed_check`. 새 파일 `evaluation/baselines/harness/results/exec/a12_changed_check.jsonl` 이 생겼다. 함수 목록은 scratchpad `a12_changed_defs.txt` 에 있다.
   - `SLOT_COMPLETENESS_ORACLE.md` 12판(문서만): §2-4 에 (A)·(B) 전체 칸 반영과 엔진 칸 누락 후보(callee storage 파라미터가 옮길 수 없는 위치에 묶임)를 적었다. §4 5-1 은 d2-a.12 부터 목록이 비어 있다고 적었고, `qs[i].m[k][j]` 는 contract_gap 이 아니라고 적었다. §6-9 (바)(사)의 기대를 d2-a.12 에서 `known_unfilled` 로 바꾸고 (아) 누락 후보 사례를 더했다. §7-7 에 (iii)(iv)(v) 해결, (vi) 추가, `elem_inner_mapping`, 하네스 확인 결과를 적었다.
2. 왜: 검증 세션 전달(2026-12-11). 하네스 실행 확인은 VERIFY_I-27 이 이 세션의 일로 넘긴 것이다.
3. 검증 가능한 주장:
   - (a) 하네스가 manifest d2-a.12, 182 케이스, manifest 밖 파일 0 개로 읽었다.
   - (b) 6 케이스의 결과가 a9q 와 같다. Pool C0 revert panic 0x2 @ValidationLogic.sol:448. RewardsManager C0·C3 ctor_revert. Consideration C0·C2a revert @ConsiderationInternalView.sol:66·:90. ERC1155 normal. H 단계 실패는 RewardsManager 의 ctor_revert 뿐이다.
   - (c) Consideration C0·C2a 의 `materialize.param_unused` 가 빈 목록이다. 케이스마다 criteriaProof 행 12 개(길이 3 + 원소 9)가 모두 인코딩에 쓰였다는 뜻이다. `param_defaulted` 는 `advancedOrder.signature`·`extraData` 뿐이다.
   - (d) 실행 결과가 같은 것은 그 revert 가 criteriaProof 를 쓰기 전에 나기 때문이라고 추정한다. 이것은 확인하지 않았다(trace 의 revert 위치만 봤다).
   - (e) 설계안 12판의 문장은 VERIFY_I-27 1–6 과 어긋나지 않는다.
4. 하지 않은 것: a12 전체 파일럿 재실행(설계안 §8 대로 정답지 구현 뒤에 한다).
5. 상태: 검증 대기.

## B-2026-12-11-30 — 검증 회신 반영: B-29 (VERIFY_B-2026-12-11-29), 설계안 12판 정정

1. 무엇을: `SLOT_COMPLETENESS_ORACLE.md` 를 고쳤다(문서만).
   - §6-9: 안쪽 키 사례 `ps[i].m[k] = v` 를 (아)에서 (사)로 옮겼다. d2-a.12 의 기대는 `known_unfilled`(전체 칸 `ps`, `elem_inner_mapping`)다. 12판에서 내가 문장을 끼워 넣다가 (사)의 뒷문장이 (아)로 밀려난 것이 원인이다.
   - §7-6: "아직 구현되지 않았다"를 d2-a.12 구현으로 고쳤다. contract_gap 존치는 어느 세션에서도 정해지지 않았다고 적었다. 검증 세션의 동의와 조건 (가)·(나)를 제안에 더했다.
2. 왜: 검증 세션 회신(2026-12-11).
3. 번호별 상태:
   - B-29 (a) 확인 못 함. 실행 로그(.log)를 남기지 않았다. 앞으로 하네스를 실행하면 `results/exec/<out>.log` 에 출력을 남긴다.
   - B-29 (b) 성립, 정정 둘:
     - Pool C0 은 panic 0x2 가 아니라 require 문자열 "2" 의 revert 다(panic_code null). 내가 출력의 `revert 2` 를 panic 으로 잘못 읽었다.
     - "a9q 와 같다"는 경로와 결과에만 맞다. Consideration 은 n_steps 가 +603 이고, ERC1155 는 별칭 변화로 SLOAD slot 2 개가 다르다.
   - B-29 (c)·(d) 검증됨. (d) revert 뒤에 내용을 읽는지는 확인하지 않았다.
   - B-29 (e) 대체로 성립 → 위 1 에서 고쳤다.
4. 상태: contract_gap 존치는 사용자 결정 대기다. 문서 정정은 검증 권고 그대로라 따로 검증을 요청하지 않는다.

## B-2026-12-11-31 — 사용자 결정 기록: callee storage 파라미터 누락 후보를 엔진에서 고친다(검증 세션 경유)

1. 무엇을: `SLOT_COMPLETENESS_ORACLE.md` 의 §2-4(12판 누락 후보)와 §6-9 (아)에 결정과 고친 뒤 기대를 적었다(문서만). a12 판의 기대(`missing_confirmed`)는 그대로 두었다.
   - 고친 뒤 읽기는 `known_unfilled` 다.
   - 순수 대입 변형은 DECISIONS 27-25 (다)를 따른다. 동적 배열을 지나면 `known_unfilled` 이고, mapping 만 지나면 입력이 아니다.
2. 왜: 사용자 결정(2026-12-11, 원문 "(가)로 고쳐줘"). 검증 세션이 전달했고, 이 세션에서는 직접 받지 않았다.
3. 할 일: 구현되면 (아)의 기대를 바꾸고 기준 생성기 판을 적는다. contract_gap 존치는 사용자 결정 대기다(검증 세션이 사용자에게 예를 들어 설명하는 중).
4. 상태: 기록 항목(검증 요청 안 함).

## B-2026-12-11-32 — 사용자 결정 반영: contract_gap 분류 폐지(검증 세션 경유), 설계안 13판

1. 무엇을: `SLOT_COMPLETENESS_ORACLE.md` 13판(문서만).
   - §4 5-1 을 "없앰"으로 바꾸고 결정 원문을 적었다. 칸이 없는 입력 필드는 모두 `missing_confirmed`(확실한 읽기, 마스크·경로 확정), 그 밖은 `inconclusive` 다.
   - 12판 5-1 (다)의 배열 인스턴스 판정(길이 slot 비교, `alias_unknown`)은 일반 규칙 3-1 로 옮겼다.
   - `full_contract_gap` 을 지웠다. `full_no_counterexample`·`full_inconclusive` 의 조건과 논문 분포에서 contract_gap 을 뺐다.
   - §5-4 한계 문장을 "차이가 있으면 missing_confirmed 로 보고하고 엔진을 고친다"로 바꿨다.
   - §2-4·§6-9 (라)(바)(사)·§7-6 의 contract_gap 언급은 "12판까지"의 역사 기록으로 표시했다. (바)(사)의 d2-a.11 기대는 13판 규칙으로 `missing_confirmed` 라고 적었다.
2. 왜: 사용자 결정(2026-12-11, 원문 "contract_gap은 있으면 안되는 문제 같아. 엔진과 실제 forge등이 돌아가는 그거는 맞아야 하는 것 같은데"). 검증 세션이 전달했고, 이 세션에서는 직접 받지 않았다. 내 존치 제안(B-28)은 받아들여지지 않았다.
3. 검증 가능한 주장: 13판의 현재 규칙 문장(§4·§5)에는 contract_gap 이 판정 분류로 남아 있지 않다. 남은 언급은 모두 "12판까지"·"없앰"·역사 기록 표시가 붙어 있다.
4. DECISIONS 등록: 이 결정을 올릴지는 구현 세션에도 알린다는 것이 검증 세션 전달문의 내용이다. 이 세션은 DECISIONS 를 고치지 않는다.
5. 상태: 검증 대기.

## B-2026-12-11-33 — contract_gap 폐지 결정을 구현 세션에 전달 요청(검증 세션 경유)

1. 무엇을: 검증 세션에 SendMessage 를 보냈다. contract_gap 폐지 결정과 사용자 원문을 구현 세션에 전달하고, 구현 세션이 할 일 세 가지를 제안했다. (1) DECISIONS 27-24 보충 또는 새 항목, (2) KNOWN_ISSUES·LOG_impl 의 contract_gap 전제 문장 정리, (3) 앞으로의 차이는 엔진 수정 또는 명시적 미지원으로 처리. 파일 변경은 이 로그뿐이다.
2. 왜: 사용자 지시(2026-12-11, 원문 "관련해서 업데이트 하라고 전해줘 검증세션 통해서").
3. 상태: 기록 항목. 전달 성공(검증 세션 inbox 도착).

## B-2026-12-11-34 — 검증 회신 반영: B-32 (VERIFY_B-2026-12-11-32), 설계안 13판 정정

1. 무엇을: `SLOT_COMPLETENESS_ORACLE.md` 를 고쳤다(문서만).
   - §2-4 의 누락 후보 문장 "계약 차이 목록에 없으므로"를 "칸이 없으므로(§4 5-1 13판)"로 바꿨다.
   - §4 안에 있던 '3-1'(§3-1 과 번호가 겹쳤다)을 지우고, §3-6 의 하위 항목 6-1 로 옮겼다.
   - 6-1 에 "풀 수 없는 unfilled 행(전체 칸 `lists`·`ps`, `h[x].arr`)은 §3-6 대로 AST 이름표로 맞추고, 맞으면 `known_unfilled`, 이름표가 없을 때만 `alias_unknown`"을 넣었다. §4 5-1 의 참조도 "§3-6 6-1"로 고쳤다.
2. 왜: 검증 세션 회신이다. 13판 3-1 대로면 (바)·(사)의 `known_unfilled` 기대가 `alias_unknown` 이나 `missing_confirmed` 로 바뀌었다. 12판 (다)를 옮기면서 §3-6 과의 연결을 빠뜨린 내 실수다.
3. 번호별 상태: B-32 1 대체로 성립 → 60 행 정정. 2 핵심 같음, (가)(나) 어긋남 → 정정. 3 자리 → 옮김.
4. 상태: 검증 권고 그대로 반영해서 따로 검증을 요청하지 않는다.

## B-2026-12-11-35 — 구현 세션 I-29 전달 반영(검증 세션 경유, VERIFY_I-2026-12-11-29), a13 하네스 확인, 설계안 14판

1. 무엇을:
   - 하네스 실행(코드 수정 없음): `run_exec_v2.py --only <a13 에서 unfilled code 가 바뀐 함수 3 개> --out a13_changed_check`. 결과는 `results/exec/a13_changed_check.jsonl` 과 `.log` 다(이번부터 로그를 남김, B-30). 함수 목록은 scratchpad `a13_changed_defs.txt` 에 있다.
   - `SLOT_COMPLETENESS_ORACLE.md` 14판(문서만):
     - 머리: 27-27, d2-a.13.
     - §2-4: storage 파라미터 묶임 꼴은 27-26 으로 해결됐다고 적었다. 새 누락 후보(지역 storage 포인터를 옮길 수 없는 위치로 초기화)를 더했다.
     - §3-6: unfilled 전체 칸에 `entry_index_written` 을 더했다.
     - §6-9: (아)의 기대를 판별로 적었다(d2-a.12 까지 `missing_confirmed`, d2-a.13 부터 `known_unfilled`). (자) 새 후보 사례를 더했다.
2. 왜: 검증 세션 전달(2026-12-11).
3. 검증 가능한 주장:
   - (a) 로그 첫 줄: manifest d2-a.13, 182 케이스, manifest 밖 파일 0 개.
   - (b) 실행된 7 케이스(GovernorAlpha.propose 두 정의 C0·C2a 4 개, AOC_BEP.transferFrom C0·C2a·C2b) 모두 H 단계 실패가 없다.
   - (c) 7 케이스 모두 a9q 와 같다. 비교한 것은 exit kind, panic_code, error_string, path_sig, n_steps, SLOAD slot 목록이다.
   - (d) 검증 세션은 "GovernorAlpha.propose C0·C2a"(2 케이스)라고 했다. 그런데 pilot 에는 GovernorAlpha.propose 정의가 둘이라 4 케이스가 실행됐다. 어느 정의의 unfilled 가 바뀌었는지는 케이스 파일로 확인하지 않았다.
4. 상태: 검증 대기. 새 누락 후보를 엔진에서 고칠지는 사용자 결정 대기다.

## B-2026-12-11-36 — 검증 회신 반영: B-35 (VERIFY_B-2026-12-11-35)

1. 무엇을: `SLOT_COMPLETENESS_ORACLE.md` 머리(3 행)의 반영 목록에 VERIFY_B-29·32·35 와 VERIFY_I-29 를 더했다(문서만).
2. 왜: 검증 세션 회신(사소한 지적).
3. 번호별 상태: B-35 (a)(b)(c) 검증됨. (d) 답을 받았다. unfilled 가 바뀐 것은 GovernorAlpha_ee535697 의 C0·C2a 다. GovernorAlpha_d86ca7f9 의 C0·C2a 는 함께 돈 대조군이다. 그래서 바뀐 4 케이스와 대조군 3 케이스 모두 a9q 와 같다. 14판 본문은 VERIFY_I-29 와 어긋나지 않는다.
4. 상태: 기록 항목. 남은 것은 새 누락 후보(지역 storage 포인터)의 엔진 수정 여부이고, 사용자 결정 대기다.

## B-2026-12-12-01 — 검증 세션 전달 기록: cases_v2 d2-a.14 중간본, 하네스 보류

1. 무엇을: 파일 수정 없음. 결정만 기록한다. 검증 세션이 "a14 가 고쳐질 때까지 하네스를 돌리지 말라"고 전달했다(구현 I-2026-12-12-35, 검증 요청 전). 그래서 지금 `cases_v2` 로 하네스와 정답지 대조를 돌리지 않는다. 기준이 필요하면 a13(해시 ec2a5bc3…c5ce4)을 쓴다.
2. 왜: 검증 세션이 2026-12-12 에 전달했다. 구현 세션이 G1·G2 를 반영하고 a14 로 다시 만들었는데 Pool 두 케이스(getUserAccountData C0, setUserUseReserveAsCollateral C0)가 깨졌다. partial 이던 것이 unsupported(UnresolvedName 'vars')가 됐다. 이것이 B-35 의 a13 확인 결과를 바꾸지는 않는다.
3. 앞으로 할 일(검증된 a14 를 전달받은 뒤): G1·G2 로 포인터 경유 접근에 새 칸이 생긴다. 그러니 설계안 §2-4 의 누락 후보(지역 storage 포인터를 옮길 수 없는 위치로 초기화)와 §6-9 (자)의 기대값을 a14 판으로 다시 본다. G2 가 그 후보를 고친 것으로 보이지만 아직 확인하지 않았다.
4. 상태: 기록 항목. 검증 요청은 보내지 않는다.

## B-2026-12-12-02 — 구현 I-36 전달 반영(VERIFY_I-2026-12-12-36), a14 하네스 확인, 설계안 15판

1. 무엇을:
   - 하네스 실행(코드 수정 없음): `run_exec_v2.py --first 100 --only <a14 에서 바뀐 Pool 함수 2 개> --out a14_changed_check`. 결과는 `results/exec/a14_changed_check.jsonl` 과 `.log` 다. 함수 목록은 scratchpad `a14_changed_defs.txt` 에 있다. 처음에는 `--first` 를 빼서(기본값 10) 0 케이스가 돌았다. 그래서 `--first 100` 으로 다시 돌렸고, 로그는 두 번째 실행으로 덮였다.
   - `SLOT_COMPLETENESS_ORACLE.md` 15판(문서만):
     - 머리: d2-a.14, VERIFY_I-2026-12-12-36.
     - §2-4: 지역 storage 포인터 누락 후보가 G2 로 해결됐다(뿌리 전체 칸 → `known_unfilled`).
     - §3-6: 행 수가 아니라 (slot, 마스크) 칸 수로 센다(반복 키 중복 행).
     - §6-9 (자): 판별로 기대를 적었다(d2-a.13 까지 `missing_confirmed`, d2-a.14 부터 `known_unfilled`).
2. 왜: 검증 세션 전달(2026-12-12)로 "a14 로 돌리지 말라"(B-2026-12-12-01)가 풀렸다. 그래서 a12·a13 때와 같이 바뀐 케이스만 확인했다. (자)의 엔진 수정은 사용자 결정 "제안한대로 해줘"(구현 I-35 의 G1·G2)로 이미 반영됐다. 그래서 따로 결정할 것이 남지 않는다.
3. 검증 가능한 주장:
   - (a) 로그 첫 줄: manifest d2-a.14, 182 케이스, manifest 밖 파일 0 개.
   - (b) 2 케이스(Pool.getUserAccountData C0, setUserUseReserveAsCollateral C0) 모두 H 단계 실패가 없다.
   - (c) 두 케이스의 a9q 대비 차이는 `sec_function`(시간), 그리고 setUserUseReserveAsCollateral 의 `materialize`·`case_same_cell` 뿐이다. exit, path_sig, n_steps, sloads, sstore_seq 는 같다.
   - (d) setUserUseReserveAsCollateral C0 에서 `materialize.storage_words` 는 23→30 이다. `same_cell_merged` 는 9 개이고, 각 9 개가 같은 경로(`_reserves[a9].*`) 8 개씩이다(9×8 = 72 행 = 반복 키 72 행). `case_same_cell` 은 2→44 다. getUserAccountData C0 의 `materialize` 는 a9q 와 같다(새 72 행이 unfilled 라서).
   - (e) (자)의 기대 변경 근거는 `temp/test_slot_audit.py` 176–178 행이다. ptr 사례(`uint256[] storage p = lu[c]`)는 버려짐이 없고, kind whole 이 있고, 칸 목록에 `lu` 가 있다.
4. 상태: 검증 대기.

## B-2026-12-12-03 — 검증 회신 반영: B-2026-12-12-02 (VERIFY_B-2026-12-12-02)

1. 무엇을: `SLOT_COMPLETENESS_ORACLE.md` 15판 안에서 고쳤다(문서만, 판 번호는 그대로).
   - §2-4(61 행): 참조를 "§3-6 unfilled 규칙(길이 읽기는 6-1)" 으로 고쳤다. c 가 27-18 바꿔 쓰기로 옮겨지지 않을 때만 뿌리 전체 칸이 된다는 조건과, 옮겨지면 `covered` 라는 것을 더했다.
   - §6-9 (자): 꼴을 ptr 꼴로 고정했다(`mapping(uint => uint[]) lists`, `uint c = k; c += 1;`). 정의 꼴·호출 꼴이 G2 를 시험하지 못하는 이유를 적었다. 순수 대입 변형 `p[0] = v` 를 더했고, 기대는 `known_unfilled`(27-25 (다), 엔진 칸 미실측, 합성 회귀에서 확인)다.
2. 왜: 검증 세션 회신. (자) 조건 지적, 사소한 참조 지적, 선택 권고를 모두 받아들였다.
3. 번호별 상태: B-2026-12-12-02 (a)–(e) 검증됨. 관찰(케이스 same_cell 새 행은 6 멤버×7 = 42, 하네스는 9 묶음 병합)은 §3-6 중복 제거라 정답지 영향이 없다.
4. 상태: 기록 항목. 검증 권고를 그대로 반영해서 따로 검증을 요청하지 않는다. 순수 대입 변형의 실제 엔진 칸은 합성 회귀에서 확인한다.

## B-2026-12-12-04 — 입력 설계 재전환안 검토 회신(검증 세션 전달, 구현 세션 안)

1. 무엇을: `evaluation/baselines/REVIEW_input_redesign_2026-12-12.md` 를 새로 썼다(검토 문서, 코드 수정 없음). 다룬 것은 하네스·실행 기록 재사용 범위, 폭 w 전수·표본 비용, 정본 케이스 하나일 때 RQ 지표 영향, same_cell 오류화의 하네스 영향이다.
2. 왜: 검증 세션 전달(2026-12-12). 사용자 요청으로 두 세션이 각자 검토한다. 결정이 아니라 검토 의견이다.
3. 검증 가능한 주장:
   - (a) 하네스는 `range` 를 읽지 않는다. `case_v2.py`·`exec_record.py` 에 range·reinstantiate 처리가 없다.
   - (b) 함수마다 빌드·배포는 한 번이고, 케이스마다 snapshot → run_case → revert 다(`case_v2.py` 715–740 행 부근).
   - (c) a9q 182 기록(100 함수)에서 sec_function 을 케이스 수로 최소제곱 회귀하면 절편은 약 2.75 s, 기울기는 약 0.19 s 다.
   - (d) d2-a.14 시범 C0 100 개의 `range.vars` 수 분포는 0:31, 1:17, 2:14, 3:11, 4:8, 5:3, 6:2, 7:5, 8:1, 9:1, 12:2, 13:1, 14:1, 15:2, 62:1 이다. index_fixed 가 있는 함수는 25 개, reinstantiate 는 0 개다.
   - (e) 함수당 상한 10^4 점, 점 수 2w+1 일 때 모든 w(1..5)에서 전수가 되는 함수는 73 개다. 상한으로 자른 전체 점 수는 w = 5 에서 286,553(점 수 w+1 이면 196,709)이다.
   - (f) C0 중 same_cell 이 있는 케이스는 4 개다.
4. 상태: 검증 대기(수치 주장 a–f). 검토 의견 자체는 사용자 결정 전 자료다.

## B-2026-12-12-05 — 합성 회귀·oracle_reads.py 착수 보류(입력 설계 결정 뒤)

1. 무엇을: 파일 수정 없음. 결정만 기록한다. 합성 회귀 사례(설계안 §6)와 `evaluation/baselines/harness/oracle_reads.py` 작성, 그리고 파일럿 재집계는 입력 설계 재전환안(B-2026-12-12-04 검토 대상)이 정해진 뒤에 시작한다.
2. 왜: 사용자 결정 "응 입력 설계가 정해져야 될 것 같아"(2026-12-12). 기준점·범위 규칙이 바뀌면 재집계 기준 케이스와 정답지의 점 단위 실행 방식(기준점 전부 + 범위 점 표본)이 함께 바뀌기 때문이다.
3. 상태: 기록 항목. 입력 설계가 정해지면 검증 세션 전달을 받아 다시 승인을 묻는다.

## B-2026-12-12-06 — 검증 회신 반영: B-2026-12-12-04 (VERIFY_B-2026-12-12-04)

1. 무엇을: `REVIEW_input_redesign_2026-12-12.md` 를 고쳤다(문서만).
   - §2-1: 행 번호를 712–735 로 고쳤다.
   - §2-2 (라): reinstantiate 는 C0 4 케이스 8 행이다. 두 꼴(ERC721Enumerable 배열 index, Pool `_eModeCategories` mapping 키 = B.1-6 위반 후보)을 적었다.
   - §3-3: 회귀 조건(H1–H4 성공 90 함수), 다른 집계 기준의 값, 시간 불확실 범위(약 0.5–1.4 배), 점당 비용은 직접 재기를 더했다.
   - §1·§5-3: Pool 반복 별칭은 42 행(검증 세션 집계)이다.
2. 왜: 검증 세션 회신. (c)는 조건부, (d)의 reinstantiate 0 은 틀림.
3. 번호별 상태: B-04 (a)(b)(e)(f) 검증됨. (c) 조건부(조건을 문서에 적음). (d) 분포·index_fixed 는 검증됨, reinstantiate 는 반려 → 고침. 틀린 원인: `range` 최상위 키만 세고 줄 단위 표시를 보지 않았다.
4. 상태: 기록 항목. 검증 지적을 그대로 반영해서 따로 검증을 요청하지 않는다.

## B-2026-12-12-07 — 구현 I-39 전달 반영(VERIFY_I-2026-12-12-39): a15 하네스 확인, 입력 어긋남 표시, 시범 기준 (ㄱ)·(ㄴ) 재계산

1. 무엇을:
   - 하네스 실행(코드 수정 없음): `run_exec_v2.py --first 100 --only <a15 에서 값이 바뀐 6 함수> --out a15_changed_check`. 결과는 `results/exec/a15_changed_check.jsonl` 과 `.log` 다. 함수 목록은 scratchpad `a15_changed_defs.txt` 에 있다.
   - 새 문서 `evaluation/baselines/PILOT_CRITERIA_RECOUNT_a9q.md`: (ㄱ)·(ㄴ)를 a9q 기록으로 다시 계산했다. 분모별 값, C2 흡수 분류(기준점·범위·흡수 안 됨), C3 비교 꼴별 분류를 담았다.
   - 입력 어긋남 표시(문서만):
     - `SLOT_COMPLETENESS_ORACLE.md` 의 EnumerableMap._get 0x32 근거 문장.
     - `REVIEW_input_redesign_2026-12-12.md` §5-3. "하네스가 받는 값에는 영향 없음" 과 "수신자별 mock 으로 풀림" 은 틀렸다고 정정했다.
2. 왜: 검증 세션 전달(2026-12-12). 0 = 하네스 재확인, (A) = 어긋남 표시, (C) = 재계산 요청.
3. 검증 가능한 주장:
   - (a) 로그 첫 줄: manifest d2-a.15, 182 케이스, 밖 파일 0. 10 케이스 모두 H 실패 없음.
   - (b) a9q 대비 다음 7 케이스는 exit·E1·E2·path_sig·n_steps·sstore_seq·statements·SLOAD slot 집합이 같다: BorrowLogic ×4, Pool.setUserUseReserveAsCollateral C0, Payment.approve C0, EnumerableMap._get C0. 그래서 EnumerableMap 의 0x32 panic 은 맞춘 입력에서도 그대로다.
   - (c) 경로가 바뀐 것은 3 케이스다.
     - Payment.approve C2a: 문장 2 → 21, n_steps 918 → 3508, SLOAD slot 2 → 4, 둘 다 normal.
     - Pool.getUserAccountData C0: 29 → 62, revert 위치는 같고(GenericLogic:176), cause 는 target_on_env_value → environment, 기본 mock 1 → 3, 누락 칸 읽기 2 → 0.
     - Keep3rV2OracleFactory.work C0: 13 → 8, E2 True → False, revert 는 294 행 → 388 행 IfStatement(guard_revert), cause 는 environment.
   - (d) (ㄱ): C2 가 있는 함수 48, C0·C2 H 성공 44, 경로가 다른 함수 25(종료 양상만 다른 함수 14). 경로가 다른 C2 케이스는 28 이다. 흡수 분류는 기준점 3, 범위 8, 주소 실패 쪽 12, 폭 0 고정 2, 범위 밖 정수·문맥값 3 이다. 함수 단위로는 흡수 10, 흡수 안 됨 15 다.
   - (e) (ㄴ): C3 가 있는 함수 15, H 성공 11, 깊이 간 함수 6(모두 require 주소 `==`), 얕아진 함수 2(그 밖의 if: IncentivizedERC20, Tribe), 같은 함수 3. 꼴별로 require 9, assert 2, revert 전용 if 1, 그 밖의 if 3 이다.
   - (f) a15 입력 기준이면 (ㄱ)은 Payment.approve 가 더해져 26/44 다.
4. 상태: 검증 대기. (d)의 흡수 분류에는 확인하지 않은 전제가 셋 있다: 범위가 상수 양쪽을 덮음, WadRayMath `b` 가 범위 변수임, 기준점 규칙이 범위 밖 정수 칸·문맥값에도 값을 정함.

## B-2026-12-12-08 — 검증 회신 반영: B-2026-12-12-07 (VERIFY_B-2026-12-12-07)

1. 무엇을: `PILOT_CRITERIA_RECOUNT_a9q.md` 를 고쳤다(문서만).
   - §1-1: 분모 44 의 문구를 §0-2 정의에 맞췄다.
   - §1-2 (가): msg.value(B.2-17 고정값)와 `_reentrancyGuard`(range.excluded, rule_a_unknown)는 조건부 흡수다. 정하지 않으면 함수 단위 흡수는 10 → 8 이 된다.
   - §1-2 (나): WadRayMath `b` 가 범위 변수임을 적었다. "그 변수의 첫 비교일 때만 흡수" 조건과, 건마다 확인은 생성기 구현 뒤로 남긴다는 것을 적었다.
2. 왜: 검증 세션 회신. 수치는 (a)–(f) 모두 맞다. 문구 1 건과 전제 셋을 보완했다.
3. 번호별 상태: B-07 (a)(b)(c)(e)(f) 검증됨. (d) 수치는 검증됨이고, 문구와 전제는 위와 같이 고쳤다. 검증 세션은 "검사 실패 쪽 주소 입력은 다루지 않음" 을 따로 적자는 권고에 동의했다. 주소 칸에 {별칭, 0} 을 주는 선택지를 사용자 결정 후보로 구현 세션에 전했다.
4. 상태: 기록 항목. 검증 지적을 그대로 반영해서 따로 검증을 요청하지 않는다.

## B-2026-12-12-09 — 27-31 뒤 논의 요청 회신: 조합 줄이기 (마) 가능성 점검, (라) 기준, Keep3r 원인, 타입 범위 처리

1. 무엇을: `evaluation/baselines/REVIEW_combo_reduction_2026-12-12.md` 를 새로 썼다(검토 문서, 코드 수정 없음). scratchpad `rep_points.py` 는 생성기의 AST 순회만 읽어 범위 변수별 직접 비교 상수를 뽑았다(엔진 안 씀, solc 컴파일만).
2. 왜: 검증 세션 전달(2026-12-12). 사용자 지정: "조합을 줄이는 입력 생성은 구현 세션 담당, baseline 은 가능성 점검만 면밀히".
3. 검증 가능한 주장:
   - (a) 시범 100 함수 비교 761 = 직접 171 + 간접 590(`cases_v2/_validate/rows.jsonl`). 간접 비교가 있는 함수 66, 범위 변수가 있고 간접 비교도 있는 함수 50, 범위 변수만 있는 함수 19.
   - (b) 범위 변수 380 중 상수와 직접 비교되는 변수 40(23 함수), 칸 대 칸 비교에 든 변수 19(12 함수).
   - (c) 대표 점(직접 비교 경계만) 총 실행 수는 w 와 무관하게 209 다. 1 점 함수가 78 이다.
   - (d) 전수(2w+1, 상한 10^4) 총 점 수는 110,593 / 183,091 / 213,817 / 251,825 / 286,553 이고, 상한 안 함수는 91/83/81/81/73 이다(a15). 혼합 방식은 110,393 / 181,973 / 210,157 / 242,703 / 272,010 이다.
   - (e) Keep3r C0 의 a15 E2 하락 원인은 `case_v2.run_case` 의 mock 라운드 상한(attempt 3 에서 새 대상을 찾아도 멈추고 H3 ok)이다. a15 기록에 `codeless_calls` 1(0x…10007), `mock_rounds` 4 다. 같은 상태가 Pool.getUserAccountData C0(a15)에도 있다. a9q 182 기록에는 0 이다.
   - (f) `feeds` 타입은 컨트랙트 `Keep3rV2Oracle`(Keep3rV2OracleFactory.sol 44 행)이고 `updateable()` 은 88 행 view 다. 그래서 CG1 이고 IReturn 칸이 없는 것은 분류와 맞는다. baseline 은 그 주소에 기본 mock 을 놓는다.
4. 정정: B-07 회신 메시지에서 Keep3r 를 "기본 mock 값 때문에 guard revert" 라고 한 것은 틀렸다(원인은 (e)). B-07 (c) 의 Pool.getUserAccountData a15 경로도 상한에 걸린 경로다.
5. 상태: 검증 대기. 하네스 mock 상한 수정은 코드 수정이라 사용자 승인 대기다.

## B-2026-12-12-10 — 검증 회신 반영: B-2026-12-12-09 (VERIFY_B-2026-12-12-09)

1. 무엇을:
   - `REVIEW_combo_reduction_2026-12-12.md` §2-4 에 한계를 더했다(문서만). 직접 비교 수는 callee 파라미터 비교를 놓쳐 적게 셌을 수 있다. 그래서 대표 점 209 와 절감 0.2–5 % 는 하한이다. Pool.getUserAccountData 의 k 가 5 → 53 이 됐다.
   - **B-07 (c) 재표시:** 두 기록은 경로 변화가 아니라 **하네스 산물**이다. 하네스 mock 라운드 상한 때문에 코드 없는 주소가 남았다(B-09 (e)).
     - Pool.getUserAccountData C0: a15, 29 → 62 문장, cause environment.
     - Keep3rV2OracleFactory.work C0: a15, 13 → 8 문장, E2 True → False.
   - 입력 차이로 해석하지 않는다. 하네스를 고친 뒤 다시 돌려서 정한다. Payment.approve C2a(2 → 21)는 상한과 무관하다(codeless 0).
2. 왜: 검증 세션 회신. B-09 (a)(d)(e)(f) 맞음. (b)는 380 만 맞고 40·19 는 재현 안 됨. (c)는 재현 안 됨.
3. 번호별 상태: B-09 (a)(d)(e)(f) 검증됨. (b) 일부 검증. (c) 미검증(하한으로 표시). 검증 세션은 하네스를 고칠 때 상한에 닿으면 H3 를 실패나 별도 사유로 표시하기를 권했다. CG1 모델 차이는 27-27 범주로 구현 세션에 넘어갔다. 다른 계정 SLOAD 의 정답지 분류도 함께 정할 일로 남았다.
4. 상태: 기록 항목. 하네스 mock 상한 수정은 사용자 승인 대기다.

## B-2026-12-12-11 — 27-32 전달 반영: msg.value 하네스 확인, 상한 수치 제안

1. 무엇을:
   - 하네스 확인(코드 수정 없음): 기능은 이미 있다.
     - `case_v2.run_case` 는 케이스 최상위 `value` 를 tx value 로 쓰고, 0 이 아니면 `anvil_setBalance(sender, value)` 를 한다(847–850 행, gasPrice 0).
     - 하네스 래퍼는 대상이 payable 이거나 케이스 value 가 0 이 아니면 payable 이 된다(671 행).
     - a9q 의 Staking.stake C2a(value 2e24, `sender_balance_set` 기록, normal)가 이 경로로 돌았다.
     - 생성기는 `value` 와 `context["msg.value"]` 를 둘 다 쓰고, 하네스는 `value` 만 읽는다. 두 값이 같아야 한다.
   - `REVIEW_combo_reduction_2026-12-12.md` §8 에 상한 수치 제안을 더했다(10^4).
     - 앞선 "상한으로 자른 총 점 수" 는 상한 밖 함수도 상한만큼 돈다고 센 과대값이다. 그래서 정정했다.
     - C.5 대로 상한 안 함수만 돌면 10^4 에서 135,879 점이고, 공통 73 함수만이면 32,845 점이다.
2. 왜: 검증 세션 전달(DECISIONS 27-32, 2026-12-12). (가)는 조합 구동부가 [lo, hi] 를 읽어야 한다는 것이고, (다)는 msg.value 확인 요청이다. (마)는 상한 수치를 baseline 과 확정하라는 것이다.
3. 검증 가능한 주장:
   - (a) `case_v2.py` 847–850 행(value·setBalance), 671 행(payable 래퍼).
   - (b) a15 C0 100 개, 2w+1 일 때 공통 집합은 상한 10^3/10^4/10^5 에서 62/73/81 이다.
   - (c) 상한 안 함수만 w = 1..5 로 돌 때 합은 25,796 / 135,879 / 846,277 이다. 공통 집합만이면 4,740 / 32,845 / 227,317 이다.
4. 상태: 검증 대기. 상한 값은 사용자 확정 사항이다(baseline 제안 10^4). 조합 구동부는 [lo, hi] 를 읽는다(만들 때 반영, 코드 작성은 승인 뒤). 하네스 mock 상한 수정은 여전히 사용자 승인 대기다.

## B-2026-12-12-12 — 검증 회신 반영: B-2026-12-12-11 (VERIFY_B-2026-12-12-11)

1. 무엇을: 파일 수정 없음. 상태만 기록한다.
2. 왜: 검증 세션 회신.
3. 번호별 상태: B-11 (a)(b)(c) 검증됨.
   - d2-a.15 에서 context 에 msg.value 가 있는 7 케이스는 모두 `value` 와 같다(어긋남 0).
   - 과대 추정 정정(상한으로 자른 총 점 수는 C.5 와 맞지 않는 정의)도 맞다고 확인됐다.
   - 검증 세션은 value·context 일치 조건을 구현 세션에 전한다.
4. 상태: 기록 항목. 남은 사용자 결정은 둘이다. 상한 값(baseline 제안 10^4)과 하네스 mock 재시도 루프 수정이다. 조합 구동부를 만든 뒤 점당 비용을 직접 잰다.

## B-2026-12-12-13 — 하네스 mock 재시도 루프 수정(사용자 승인) + 27-33·Keep3r 꼴 전달에 대한 의견

1. 무엇을:
   - **코드 수정** `evaluation/baselines/harness/case_v2.py`:
     - `run_case` 의 mock 재시도는 상한 4 회(attempt 3 에서 새 대상이 있어도 멈춤)였다. 이것을 "새 코드 없는 대상이 나오지 않을 때까지" 도는 루프로 바꿨다.
     - 끝난 뒤에도 `codeless_calls` 가 남으면 H3 를 실패(`codeless_left`, detail = 주소 목록)로 기록한다.
     - `materialize.mock_rounds` 는 실제 라운드 수다.
     - 파일 머리말(H2 설명)을 고쳤다.
     - 확인 실행(a15 바뀐 6 함수 재실행)은 사용자가 중단해서 아직 돌리지 않았다.
   - 상한 값(10^4 또는 10^3)은 사용자가 다시 묻는 중이라 아직 확정이 아니다.
   - 27-33·Keep3r 꼴 전달에 대한 baseline 의견은 아래 2 이고, 검증 세션에 보낸다.
2. 의견:
   - (가) **인자별 외부 반환 mock(구현 세션 제안).** 하네스 쪽에서는 가능하다.
     - EnvMock 이 먼저 `keccak(msg.data)`(전체 calldata) 키를 찾고, 없으면 지금처럼 selector 키, 그것도 없으면 기본 1 을 돌려주게 하면 된다. 하네스는 케이스의 인자 값으로 calldata 를 만들어 그 키에 값을 둔다.
     - 조건이 둘 있다.
       - 인자가 진입 시점에 정해지는 값(케이스 입력·상수)일 때만 키를 만들 수 있다. 실행 중 계산되는 인자는 "any" 로 남는다.
       - 판 짝맞춤이 필요하다. 케이스가 인자별 행을 가졌는데 하네스가 그 형식을 모르면 H2 실패로 멈춰야 한다(조용히 selector 값으로 떨어지지 않게). 하네스는 지원하는 생성기 판을 기록에 남긴다.
     - 하네스 코드 수정이라 사용자 승인 뒤에 한다.
   - (나) **칸 없는 외부 반환 4 함수의 정답지·집계 처리.**
     - 이 4 함수는 엔진이 ⊤ 로 두고 하네스는 기본 mock 으로 한 값을 준다. 그래서 정답지(storage 읽기만 봄)는 이것을 잡지 못한다.
     - 하네스 기록의 `env_calls` 중 `cg2_mocks` 에 없는 수신자로 간 STATICCALL(view 호출)을 "칸 없는 외부 반환" 으로 표시하기를 제안한다.
       - CG3(non-view, 예: KP3R.keepers)의 기본 mock 은 C.3·C.4 대로 설계상 ⊤ 이므로 따로 센다.
       - 이 표시가 있는 함수는 completeness 가 full 이어도 주 비교(full)에서 빼고 "full(외부 반환 칸 없음)" 으로 따로 집계한다.
     - 엔진이 IReturn 칸을 두게 고쳐지면 이 표시는 사라진다.
3. 상태: 코드 수정은 사용자 승인(2026-12-12 "응 10^4로 하고 수정 진행해줘", 그 뒤 상한 값만 다시 물음). 확인 실행 전이라 검증 요청은 확인 실행 뒤에 한다. 의견 2 는 검증 세션 참고용이다.

## B-2026-12-12-14 — 조합 상한 10^3 확정(사용자 결정)

1. 무엇을: 파일 수정 없음. 결정을 기록한다.
   - 함수당 입력 조합 상한은 10^3 이다(점 수 2w+1, w = 1..5).
   - 시간 측정 안정화를 위해 baseline·구현 양쪽 실험을 상한 안 전체로 최소 5 회 반복한다.
   - a15 시범 기준 공통 집합은 62 함수이고, 그중 범위 정수 칸이 있어 폭 곡선에 기여하는 함수는 31 이다(k = 1: 17, k = 2: 14). 상한 안 함수만 w = 1..5 를 돌면 25,796 점(점당 0.105–0.256 s 추정으로 1 회 약 0.8–1.8 h)이다.
2. 왜: 사용자 결정 "10^3으로 전체를 반복하는 방향으로 하자"(2026-12-12). 근거는 시간 측정을 5 회 이상 반복해야 하는 비용이다. baseline 이 제안한 10^4(결과 1 회 전수 + 시간 표본 반복)는 채택되지 않았다.
3. 한계(보고할 것):
   - 폭 곡선은 범위 정수 칸 2 개 이하인 함수로만 그려진다. 칸 3 개 이상 함수(시범 38)는 상한 밖이라 비용만 보고한다(C.5).
   - 시간 측정 반복은 구현 세션 실험과 겹치지 않게 순서를 정해야 한다.
4. 상태: 기록 항목. 검증 세션을 거쳐 구현 세션에 전달한다.

## B-2026-12-12-15 — mock 재시도 루프 수정(B-13) 확인 실행

1. 무엇을: 하네스 실행 `run_exec_v2.py --first 100 --only <a15 바뀐 6 함수> --out a15_changed_check_mockfix`. 결과는 `results/exec/a15_changed_check_mockfix.jsonl` 과 `.log` 이고, 코드는 B-13 수정 그대로다.
2. 왜: B-13 수정 확인. 사용자 승인("수정 진행해줘", 상한 결정 뒤 이어서 진행).
3. 검증 가능한 주장:
   - (a) 로그 첫 줄: manifest d2-a.15, 182 케이스, 밖 0. 10 기록 모두 H 실패 없음. `codeless_calls` 가 남은 기록 0.
   - (b) 수정 전 a15 실행(`a15_changed_check.jsonl`)과 비교한다. exit·E1·E2·path_sig·n_steps·sstore_seq·statements·sloads 가 모두 같은 기록이 8 이다. 이 8 기록의 `mock_rounds` 는 4 이하다(Pool.setUserUseReserveAsCollateral 4, 나머지 1).
   - (c) 바뀐 것은 상한에 걸렸던 두 기록이다.
     - Keep3rV2OracleFactory.work C0: `mock_rounds` 5. exit 는 revert(294 행, target_on_env_value). E2 는 True 다.
       - a9q 와 exit·path_sig·n_steps·statements 가 같다. sloads 는 값만 다르다(a15 값 변경).
       - 그래서 B-07 (c)의 "13 → 8, E2 True → False" 는 하네스 산물이었음이 확인됐다.
     - Pool.getUserAccountData C0: `mock_rounds` 6, 기본 mock 5. exit 는 normal 이고 문장 75 다(a9q 29, 수정 전 a15 62).
       - a9q 와 다른 것은 a15 입력 변화(G2·반복 키 멤버 채움, k 5 → 53) 때문이다. 하네스 산물이 아니다.
4. 상태: 검증 대기.

## B-2026-12-12-16 — 검증 회신 반영: B-2026-12-12-15 (VERIFY_B-2026-12-12-15), B-14 한계 문장 정정

1. 무엇을: 파일 수정 없음. 정정과 상태를 기록한다.
   - **B-14 §3 첫 문장 정정.** "칸 3 개 이상 함수(시범 38)는 상한 밖이라 비용만 보고한다" 는 틀렸다.
     - 상한은 (함수, w) 설정마다 적용된다(C.5).
     - w 별로 상한 안에 드는 k ≥ 1 함수는 54 / 50 / 42 / 42 / 31 이다. 그중 k ≥ 3 함수는 23 / 19 / 11 / 11 / 0 이다.
     - 이 함수들은 25,796 점에 이미 들어 있다.
   - **바른 서술.** 폭 곡선(공통 집합)은 k ≤ 2 인 31 함수로 그린다. 건전성 검사는 설정마다 상한 안이면 한다. 상한 밖 설정은 비용만 보고한다.
   - 사용자에게 같은 잘못된 문장으로 보고했으므로 바로잡아 알린다.
2. 왜: 검증 세션 회신. B-15 (a)(b)(c) 맞음.
3. 번호별 상태:
   - B-15 (a)(b)(c) 검증됨. Pool.getUserAccountData 의 "입력 변화 때문" 은 확인하지 않은 판단으로 남는다.
   - B-14 수치(공통 62, 곡선 31, 25,796 점)는 검증됨. 한계 문장은 반려되어 위와 같이 정정했다.
4. 검증 권고(사용자 승인 필요):
   - mock 루프에 큰 안전 상한(예: 64)을 두고, 닿으면 H3 실패(`mock_rounds_exceeded`)로 두라는 권고다.
   - 근거: 기본 mock 반환이 다음 호출 대상 주소를 만들면 종료가 보장되지 않는다.
   - 조용한 폴백이 아니라 명시적 실패라서 근본 원인 규칙과 충돌하지 않는다. baseline 판단도 같다.
5. 상태: 기록 항목. 안전 상한 추가는 사용자 승인 대기다.

## B-2026-12-12-17 — 27-34·27-35·27-36 전달 반영: 인자별 mock 철회, 값 없는 IReturn 칸의 하네스 동작 확인

1. 무엇을: 파일 수정 없음.
   - (가) B-13 의 인자별 외부 반환 mock 은 하지 않는다(27-35, 사용자 결정). 하네스 EnvMock·externals 형식은 그대로다. 작업을 시작하지 않았으므로 되돌릴 것은 없다.
   - (나) 27-36 은 B-14 의 결정과 같다. B-14 의 한계 문장은 B-16 에서 이미 정정했다(건전성 검사 대상을 칸 2 개 이하로 좁히지 않음).
   - (다) 값 없는 IReturn 칸(`ireturn_varying_args`)이 있을 때 하네스 동작을 코드로 확인했다(`case_v2.run_case` 829–842 행).
     - 하네스는 `externals` 만 읽어 CG2 mock 을 놓는다. `unfilled` 는 읽지 않는다.
     - 그래서 그 칸이 `externals` 에서 빠지고 `unfilled` 에만 있으면, 그 호출은 다음 셋 중 하나로 기본 mock 반환(word 1)을 받는다.
       - 수신자 주소가 코드 없는 주소면 mock 루프가 기본 mock 을 놓는다.
       - 같은 수신자에 다른 selector 의 CG2 mock 이 있으면 EnvMock 이 없는 selector 로 기본 1 을 준다.
       - 수신자 주소를 모르면 지금과 같다.
     - H2 에서 멈추지 않는다.
     - 단, 그 칸이 `externals` 에 `value` 없이 남으면 `encode_value(e["value"], …)` 에서 KeyError 가 나고 H2 `harness_error` 로 멈춘다. 조용하지는 않지만 의도한 동작이 아니다.
     - d2-a.15 의 externals 는 모두 value 가 있다(0 건). 그러니 d2-a.16 형식이 "unfilled 에만" 인지 구현 세션 확인이 필요하다.
   - (라) completeness 는 생성기의 정적 표시(`contract_receiver_return`)가 정한다. 하네스의 동적 표시("칸 없는 외부 반환")는 대조용이다. 동적 표시는 정답지·집계 스크립트(`oracle_reads.py` 와 함께, 사용자 승인 대기)에서 만든다. 두 표시가 어긋나는 함수는 그때 보고한다.
2. 왜: 검증 세션 전달(DECISIONS 27-34·27-35·27-36, 2026-12-12).
3. 검증 가능한 주장: (다)의 코드 동작. `case_v2.py` 829–842 행의 externals 처리와 `encode_value(e["value"]…)`, d2-a.15 에 value 없는 externals 0 건.
4. 상태: 검증 대기((다) 확인). d2-a.16 이 오면 바뀐 케이스로 하네스를 돌린다. mock 루프 안전 상한(B-16 §4)은 사용자 승인 대기다.

## B-2026-12-12-18 — 검증 회신 반영: B-2026-12-12-17 (VERIFY_B-2026-12-12-17)

1. 무엇을: 파일 수정 없음. 상태를 기록한다.
2. 왜: 검증 세션 회신.
3. 번호별 상태:
   - B-17 (다) 검증됨. d2-a.15 externals 127 행 중 value 없는 행은 0 이다.
   - B-16 의 정정 수치(54/50/42/42/31, k≥3 은 23/19/11/11/0)도 검증됨.
   - 검증 세션은 d2-a.16 이 `ireturn_varying_args` 칸을 externals 에서 빼고 unfilled 에만 두는 것이 맞다고 보고, 구현 세션에 형식 확인을 전한다.
4. 다음 할 일: d2-a.16 하네스 확인 때 a15↔a16 비교에서 "값 → 기본 mock" 으로 바뀐 호출을 경로 변화와 짝지어 적는다(검증 세션 권고).
5. 상태: 기록 항목. mock 루프 안전 상한은 사용자 승인 대기다.

## B-2026-12-12-19 — d2-a.16 형식 확인 전달 기록

1. 무엇을: 파일 수정 없음. 전달 내용을 기록한다.
   - d2-a.16 은 값 없는 IReturn 칸(`ireturn_varying_args`)을 externals 에서 빼고 unfilled 에만 둔다. 구현 세션이 확인했고, 검증 세션이 make_cases.py 795·849 행과 1052–1053 행을 읽어 확인했다.
   - 그래서 B-17 (다)대로 하네스 수정은 필요 없다. 그 호출은 기본 mock(word 1)을 받는다.
   - 예정 변경: (수신자 주소, 함수, 반환 접근)으로 묶이는 외부 반환 칸들의 인자가 서로 다르면 그 칸들도 모두 ⊤ 로 비운다. 외부 반환 same_cell 은 인자가 같은 호출(Payment 꼴)만 남는다.
2. 왜: 검증 세션 전달(2026-12-12).
3. 다음 할 일: I-48(a15↔a16 비교, "CG2 값 → 기본 mock" 칸 열거)이 오면 바뀐 케이스로 하네스를 돌리고 그 열거와 짝지어 적는다.
4. 상태: 기록 항목.

## B-2026-12-12-20 — mock 루프 안전 상한 64 추가(사용자 승인)

1. 무엇을:
   - **코드 수정** `evaluation/baselines/harness/case_v2.py`:
     - 상수 `MOCK_ROUNDS_MAX = 64` 를 더했다.
     - `run_case` 루프는 새 코드 없는 대상이 남았는데 라운드가 상한에 닿으면 멈춘다. 그러면 H3 실패 `mock_rounds_exceeded`(detail = rounds, new_codeless)로 기록한다.
     - 판정 순서는 상한 초과 → `codeless_left` → 지금 판정이다.
     - 파일 머리말을 고쳤다.
   - 회귀 실행: `--only <a15 바뀐 6 함수> --out a15_changed_check_mockcap`(`.jsonl`·`.log`).
   - 분기 시험: 실행 중에만 `V.MOCK_ROUNDS_MAX = 2` 로 낮춰 Keep3rV2OracleFactory.work 하나를 돌렸다(`--out mockcap_branch_probe`, 코드 변경 없음). 이 결과는 시험용이고 집계에 쓰지 않는다.
2. 왜: 사용자 승인 "응 64로 넣어줘"(2026-12-12). 근거는 검증 권고(VERIFY_B-2026-12-12-15)다.
3. 검증 가능한 주장:
   - (a) 회귀: `a15_changed_check_mockcap` 10 기록이 `a15_changed_check_mockfix` 와 exit·E1·E2·path_sig·n_steps·sstore_seq·statements·sloads·H·materialize 모두 같다(10/10).
   - (b) 분기: 상한 2 에서 Keep3r C0 는 H3 `{"ok": false, "reason": "mock_rounds_exceeded", "detail": {"rounds": 2, "new_codeless": ["0x…10005"]}}`, `mock_rounds` 2 다.
4. 상태: 검증 대기.

## B-2026-12-12-21 — 검증 회신 반영: B-2026-12-12-20 (VERIFY_B-2026-12-12-20)

1. 무엇을: `case_v2.py` 의 안전 상한 주석만 고쳤다(동작 변경 없음).
   - 원래 주석은 "닿으면 결과를 쓰지 않고" 였다. 실제 동작은 마지막 trace 의 관찰 필드를 진단용으로 남기고 H3 를 실패로 두는 것이다. 주석을 이 동작에 맞췄다.
   - 집계는 H 성공만 쓰므로 그 관찰 필드는 집계에 들지 않는다.
2. 왜: 검증 세션의 사소한 지적. 필드를 비우는 대신 주석을 고친 이유는 상한에 닿은 경로(어디서 새 주소가 생겼는지)가 진단에 쓸모 있기 때문이다.
3. 번호별 상태: B-20 1·2·3 검증됨. 상한을 넘긴 경우에도 `perturb_out_of_case` 가 도는 것은 비용만 드는 것이고, 바꾸지 않는다(상한 초과는 실제로 생기지 않을 것으로 본다).
4. 상태: 기록 항목. 주석 수정이라 따로 검증을 요청하지 않는다.

## B-2026-12-12-22 — 실험 순서 조율은 검증 세션이 맡음(사용자 지정, 검증 세션 전달)

1. 무엇을: 파일 수정 없음. 운영 규칙을 기록한다.
   - 세팅이 끝나 실험만 남으면 실험 실행 순서는 검증 세션이 정한다. 27-36 의 시간 측정 5 회 반복과 그 밖의 실험이 다 해당한다.
   - baseline 은 일정을 따로 잡지 않는다. B-14 의 "겹치지 않게 순서" 도 검증 세션이 맡는다.
   - 실행 자체와 실행에 필요한 사용자 승인은 지금처럼 baseline 이 맡는다.
   - 원칙: 정확성 실행이 시간 측정보다 먼저다. 시간 측정 중에는 다른 엔진·forge 작업을 하지 않는다. 엔진 작업은 직렬이다.
   - baseline 세팅이 끝나면 "실험 준비 완료" 와 남은 실험 목록을 검증 세션에 알린다. 목록에는 예상 시간, 의존, 고정할 판(생성기·하네스·엔진 커밋)을 적는다.
2. 왜: 사용자 지정(검증 세션 전달, 원문 "현재 구현 / baseline 세팅 작업 끝나고 딱 실험만 남았을때는 너가 실험 순서를 조율하도록 하게 하려고", 2026-12-12).
3. 상태: 기록 항목. 지금은 세팅 단계다. 남은 세팅은 조합 구동부, 정답지 `oracle_reads.py`, 합성 회귀이고, 모두 사용자 승인 대기다. d2-a.16 하네스 확인도 남았다.

## B-2026-12-12-23 — 남은 세팅 착수 승인(조건부)

1. 무엇을: 파일 수정 없음. 결정을 기록한다.
   - 생성기 d2-a.16 이 나왔다는 알림(검증 세션 경유)을 받으면 아래 순서로 시작한다.
     1. d2-a.16 하네스 확인(바뀐 케이스 재실행, "CG2 값 → 기본 mock" 열거와 짝짓기).
     2. 범위 조합 구동부. 케이스의 [lo, hi] 를 읽고, 상한은 (함수, w) 마다 10^3 이다. 케이스 밖 섭동은 기준점에서만 돈다. 점당 비용을 직접 잰다.
     3. 정답지 `evaluation/baselines/harness/oracle_reads.py`. 설계안 14–15판, "칸 없는 외부 반환" 동적 표시를 포함한다.
     4. 합성 회귀 사례(설계안 §6).
   - 단계마다 로그와 검증 요청을 남긴다.
2. 왜: 사용자 승인 "생성기가 나왔다는 알림 받으면 제안한 순서대로 시작해줘"(2026-12-12).
3. 상태: 기록 항목. 알림을 기다린다.

## B-2026-12-12-24 — B-23 착수 조건 정정: 생성기 최종 확인 뒤

1. 무엇을: 파일 수정 없음. B-23 의 착수 조건을 바꾼다.
   - B-23 의 조건은 "d2-a.16 이 나왔다는 알림" 이었다. 이것을 **"생성기가 최종이라고 확인됐다는 알림"** 으로 바꾼다. 알림은 검증 세션을 거쳐 온다.
   - d2-a.16 이 나와도 최종 확인 전이면 네 작업(하네스 확인, 조합 구동부, `oracle_reads.py`, 합성 회귀)을 시작하지 않는다. 순서는 B-23 그대로다.
   - 최종 확인 전에 나오는 판(d2-a.16 등)의 전달은 지금처럼 기록하고 응답만 한다. 하네스 확인 실행도 최종 판에서 한다.
2. 왜: 사용자 결정 "생성기가 최종이라고 확인될 때"(2026-12-12). 근거는 d2-a.16 에도 오류가 남아 판이 더 바뀔 수 있다는 것이다.
3. 상태: 기록 항목. 생성기 최종 확인 알림을 기다린다.

## B-2026-12-12-25 — B-24 보완: 최종 전까지 판마다 구체 실행 비교는 한다

1. 무엇을: 파일 수정 없음. B-24 를 보완한다.
   - 생성기 최종 전에도 새 판(d2-a.16 등)이 검증을 거쳐 전달되면 바뀐 케이스를 하네스(forge·anvil 구체 실행)로 돌린다. 그리고 이전 판·IQDebug 입력과 비교한 결과를 보고한다. 지금까지 a12–a15 에서 하던 확인과 같다.
   - B-24 의 "하네스 확인 실행도 최종 판에서" 는 이것으로 바뀐다.
   - 조합 구동부, `oracle_reads.py`, 합성 회귀는 그대로 생성기 최종 알림 뒤에 한다.
2. 왜: 사용자 지정 "단, forge 등의 구체실행 결과와 비교해야하는것만 해주면 될 것 같아 그 전까지는"(2026-12-12). 판마다 구체 실행과 비교하는 것이 생성기 오류를 찾는 수단이기 때문이다(예: a15 의 입력 어긋남, Keep3r 하네스 상한).
3. 상태: 기록 항목.

## B-2026-12-12-26 — 최종 생성기(d2-b.N) 형식 변경에 대비한 하네스 읽기 지점 목록

1. 무엇을: 파일 수정 없음. 읽기만 했다.
   - 검증 세션 전달: d2-a.16 은 최종 후보가 아니다. 최종은 경계 중심 생성기 d2-b.N 이다. case_kind·variant 가 없어지고 range 에 [lo, hi] 가 들어간다.
   - 그래서 하네스가 그 필드를 읽는 곳을 목록으로 잡았다(최종 판 하네스 확인 때 함께 고친다. 코드 수정은 그때 승인을 받는다).
     - (a) `case_v2._case_rec` 630–631 행: `c["case_kind"]`(키가 없으면 KeyError → 함수 전체 H1 harness_error), `c.get("variant")`(None 이 됨, 무해). 고칠 것이다.
     - (b) `run_exec_s0.py` 38 행: `case.get("case_kind", "S0")`. 옛 S0 경로이고 기본값이 있어 무해하다.
     - (c) `results/exec/tribe_rmw_check.py` 12·25 행: `case_kind == "C0"`. 옛 일회성 진단 스크립트라 파이프라인 밖이다. 고치지 않는다.
     - (d) `case_v2._run_function` 은 `cases[0]` 을 대표로 빌드·배포한다. 함수당 케이스가 하나면 그대로 맞다.
     - (e) `run_exec_v2.py` 79–81 행은 케이스 파일 이름을 `rsplit("__", 1)` 로 잘라 작업 폴더 키로 쓴다. 파일 이름 꼴(`<contract>.<fn>__<hash>__C0.json`)이 바뀌면 확인해야 한다.
     - (f) `range` 는 지금 하네스가 읽지 않는다. [lo, hi] 는 새로 만들 조합 구동부가 읽는다.
     - (g) baseline 의 집계 스크립트(scratchpad 의 (ㄱ)(ㄴ) 재계산 등)는 case_kind·variant 를 쓴다. 이것은 지난 판 분석용이라 고치지 않는다.
2. 왜: 검증 세션 전달(구현 세션 회신, 2026-12-12).
3. 상태: 기록 항목. B-23·24·25 그대로다. d2-a.16 은 판정과 함께 오면 구체 실행 비교만 한다(B-25).

## B-2026-12-12-27 — "생성기 최종" 알림 절차(사용자 결정, 검증 세션 전달)

1. 무엇을: 파일 수정 없음. 절차를 기록한다.
   - 알림은 네 단계를 거쳐 온다.
     1. 구현 세션이 "d2-b.N = 생성기 최종 후보" 로 표시한다.
     2. 검증 세션이 그 판을 검증해 통과시킨다.
     3. 검증 세션이 사용자에게 최종 여부를 확인한다.
     4. 검증 세션이 baseline 에 "생성기 최종" 을 보낸다.
   - 이 알림 전에는 조합 구동부, `oracle_reads.py`, 합성 회귀를 시작하지 않는다(B-24·25 그대로).
   - 그 사이의 판은 B-25 대로 바뀐 케이스만 구체 실행으로 비교한다.
2. 왜: 사용자 결정 "응 확인 거치게해줘"(2026-12-12, 검증 세션 전달).
3. 상태: 기록 항목.

## B-2026-12-12-28 — d2-b case_kind 값에 대한 확인·의견

1. 무엇을: 파일 수정 없음. 읽기만 했다.
   - `evaluation/baselines/` 의 .py 중 값 "C0" 를 거르는 곳은 `results/exec/tribe_rmw_check.py` 12·25 행뿐이다. 옛 일회성 진단 스크립트라 파이프라인 밖이다.
   - 하네스(`case_v2`·`run_exec_v2`·`exec_record`)는 case_kind 를 옮기기만 하고 값으로 거르지 않는다.
   - scratchpad 의 지난 판 분석 스크립트(`rep_points.py` 등)는 case_id 꼬리 `C0` 로 거른다. 이것은 a14·a15 분석용이라 d2-b 에 쓰지 않는다.
2. 의견: 검증 세션 권고("B0" 같은 구별되는 값, 꼬리 `__B0`)에 동의한다.
   - 하네스 결과 기록(`case_kind`·`case_id`)이 a9q·a15 의 C0(임의 기본값)와 d2-b(경계 중심)를 값으로 가를 수 있게 된다.
   - 결과 파일을 섞어 집계하는 실수를 막는다.
   - 하네스 수정은 어느 쪽이든 필요 없다.
3. 왜: 검증 세션 전달(구현 세션 회신, 2026-12-12).
4. 상태: 기록 항목. 사용자 결정 대기(구현 세션 쪽).

## B-2026-12-12-29 — d2-a.16 구체 실행 비교(B-25) + 놓지 못한 CG2 행 발견

1. 무엇을: 하네스 실행(코드 수정 없음) `run_exec_v2.py --first 100 --only <a16 바뀐 8 함수> --out a16_changed_check`. 결과는 `results/exec/a16_changed_check.jsonl` 과 `.log`, 함수 목록은 scratchpad `a16_changed_defs.txt` 다.
2. 왜: 검증 세션 전달(d2-a.16, VERIFY_I-2026-12-12-48). B-25 에 따라 바뀐 케이스를 구체 실행으로 비교한다.
3. 검증 가능한 주장:
   - (a) 로그 첫 줄: manifest d2-a.16, 182 케이스, 밖 0.
   - (b) 10 기록 모두 직전 기록과 exit·E1·E2·path_sig·n_steps·sstore_seq·statements·SLOAD slot 집합·H 단계 ok 여부가 같다. 직전 기록은 Pool 두 함수와 Keep3r 가 `a15_changed_check_mockcap`, 나머지가 a9q 다. CToken.seizeInternal C0·C3 는 a9q 와 같이 H1 `abstract_unimplemented` 다. `mock_rounds` 도 같다.
   - (c) `contract_receiver_return` 6 케이스는 하네스 입력이 같아 결과가 같은 것이 예상대로다.
   - (d) `ireturn_varying_args` 4 케이스도 결과가 같다. 이유는 둘이다.
     - GovernorAlpha.queue C0·C2a: CG2 mock 에서 selector 0xf2b06537(queuedTransactions)이 빠졌다. 그러나 두 케이스 모두 그 호출 전에 revert 한다(186 행 / 236 행, E2 false).
     - Pool 두 C0: `IPriceOracleGetter(params.oracle).getAssetPrice()` 는 a9q·a15 에서도 `cg2_unresolved`(no_receiver)였다. 그래서 하네스는 그때도 기본 mock(1)을 줬다. a16 에서 IQDebug 쪽이 ⊤ 로 바뀌어 비로소 두 도구가 맞춰졌다.
   - (e) **발견: 놓지 못한 CG2 행은 IQDebug 입력과 어긋난다.**
     - d2-a.16 전체에서 externals 중 하네스가 mock 을 놓지 못하는 행은 71 행(16 케이스, 9 함수)이다. 사유는 `no_receiver` 56, `returns_member` 15 다. 케이스 completeness 는 full 6, partial 3, unsupported 7 이다.
     - 71 행 모두 `iqdebug` 입력에 값이 있다. 하네스는 기본 mock 반환(1)이나 튜플 첫 word 만 준다.
     - 그러니 이 케이스들에서 두 도구의 입력이 다르다. 27-27 범주이고, VERIFY_I-39 (A)의 입력 어긋남과 같은 꼴이다.
     - CASE_SCHEMA 183 행은 `receiver_address` 가 null 이면 "baseline 이 실행 때 수신자 값을 읽어 정한다" 고 적는다. 하네스는 이것을 구현하지 않았다(`run_case` 829–835 행이 건너뛰고 기록만 함). 튜플·struct 멤버 반환(`returns`)도 EnvMock 이 그 자리에 값을 두지 못한다.
     - 관련 미결: DECISIONS F-21(지역 별칭 수신자는 selector 가 같으면 baseline 이 구분 못 함).
4. 상태: 검증 대기. (e)의 처리 방식은 결정이 필요하다. 하네스가 실행 때 수신자를 읽어 mock 을 놓을지(스키마대로), 생성기가 그 행을 ⊤ 로 비울지 등이다. 하네스 수정이면 사용자 승인이 필요하다.

## B-2026-12-12-30 — 검증 회신 반영: B-2026-12-12-29 (VERIFY_B-2026-12-12-29), 입력 어긋남 목록 파일

1. 무엇을: `evaluation/baselines/INPUT_MISMATCH_RECORDS.md` 를 새로 썼다(목록 문서).
   - §1: 생성기 값 어긋남(EnumerableMap._get C0, Payment.approve C0·C2a, a9q ~ a14, a15 에서 해소).
   - §2: CG2 미적용 16 케이스 71 행(d2-a.16 externals 기준, 미해결)을 케이스·행별로 열거했다.
   - 하네스 결과 파일은 고치지 않는다. 집계 때 이 목록으로 거른다.
2. 왜: 검증 세션 권고("16 케이스의 기존 기록을 입력 어긋남(CG2 미적용)으로 표시하고 비교 집계에서 따로 두어 달라").
3. 번호별 상태: B-29 1·2 검증됨.
   - 검증 세션 판단으로 71 행은 넷으로 갈린다.
     - (1) 반복마다 바뀌는 수신자 → ⊤.
     - (2) 생성기가 풀 수 있는 수신자 → 생성기.
     - (3) 실행 중에만 정해지는 단일 수신자 → 하네스.
     - (4) 튜플 반환 → 하네스 조립.
   - 섞는 안으로 구현 세션에 결정 요청이 올라갔다.
4. 상태: 기록 항목. 하네스 쪽 (3)(4)는 사용자 결정 뒤 승인을 받아 한다.

## B-2026-12-12-31 — I-51 전달 기록(abstract 수신자, public getter)

1. 무엇을: 파일 수정 없음. 전달 내용을 기록한다.
   - 사용자 결정: IReturn 은 interface 로 부르는 호출에만 붙인다. abstract contract 도 인터페이스로 보지 않는다(27-34 문안 수정). CToken.seizeInternal 의 `comptroller.seizeAllowed()`, Comptroller 의 `oracle.getUnderlyingPrice()` 는 contract_receiver_return(⊤, partial)으로 남는다.
   - 생성기 수정 예정(d2-a.17): 컨트랙트 타입 수신자의 public getter 호출도 contract_receiver_return 이다. ComptrollerG7._setCompSpeed C0 가 full → partial 이 된다. 하네스 입력은 바뀌지 않는다.
   - d2-a.17 은 B-29(CG2 71 행) 결정과 묶어 재생성한다.
2. 왜: 검증 세션 전달(VERIFY_I-2026-12-12-51).
3. 다음 할 일(B-25): d2-a.17 이 오면 바뀐 케이스를 구체 실행으로 비교한다. `INPUT_MISMATCH_RECORDS.md` §2 를 그 판 기준으로 갱신한다.
4. 상태: 기록 항목.

## B-2026-12-12-32 — d2-a.17 구체 실행 비교(B-25), 입력 어긋남 목록 갱신

1. 무엇을:
   - 하네스 실행(코드 수정 없음) `--only <a17 바뀐 8 함수> --out a17_changed_check`. 결과는 `results/exec/a17_changed_check.jsonl`·`.log`, 함수 목록은 scratchpad `a17_changed_defs.txt` 다.
   - `INPUT_MISMATCH_RECORDS.md` 를 고쳤다. §2 제목을 "d2-a.16 기준 목록(a9q ~ a16 기록에 해당)" 으로 바꾸고, §3 "d2-a.17 기준 남은 행" 을 더했다(12 케이스 45 행).
2. 왜: 검증 세션 전달(DECISIONS 27-37, d2-a.17, VERIFY_I-2026-12-12-52).
3. 검증 가능한 주장(비교 기준은 직전 기록이다: a16_changed_check, a15_changed_check_mockcap, 없으면 a9q):
   - (a) 로그 첫 줄: manifest d2-a.17, 182 케이스, 밖 0. H 단계 ok 여부는 14 기록 모두 기준과 같다(RewardsManager 2 는 기준과 같이 H2 ctor_revert).
   - (b) exit·E·path_sig·statements·SLOAD slot 이 같은 기록은 13 이다.
     - 이 중 BorrowLogic 4 와 Pool.setUserUseReserveAsCollateral 은 n_steps 만 다르다. 새로 놓인 CG2 mock 이 케이스 값을 돌려주기 때문이다.
     - BorrowLogic 의 cg2_mocks 는 a2 에 0x79ce6b8c 가, a3 에 0xe0753986·0xb1bf962d 가 더해졌다.
     - Pool.setUser 는 a3·a5 mock 이 더해졌고 env 기본 mock 이 3 → 1 이다.
   - (c) 경로가 바뀐 것은 Keep3rV2OracleFactory.work C0 하나다. 기준(a16)은 revert(294 행) 13 문장이었고, 이번에는 normal 14 문장이다.
     - `KP3R.KPRH()` 가 이제 KP3R 상수 주소(lit1)에 CG2 mock(0x09aff02b → a4)으로 놓인다.
     - 앞서는 기본 1 이 돌아와 다음 호출 수신자가 주소 0x1 이 됐다. 그러니 a16 까지의 기록은 입력 어긋남이었다(INPUT_MISMATCH_RECORDS §2 에 있음).
   - (d) TokenVault._sendETHOrWETH C0 는 weth 상수 주소(…56cc2)에 balanceOf mock 이 놓였고 경로는 같다.
   - (e) d2-a.17 externals 중 하네스가 못 놓는 행은 12 케이스 45 행이다(검증 세션 수치와 같음).
4. 상태: 검증 대기. 27-37 (3)(4)의 하네스 수정은 사용자 승인 대기다.

## B-2026-12-12-33 — 검증 회신 반영: B-2026-12-12-32 (VERIFY_B-2026-12-12-32)

1. 무엇을: 파일 수정 없음. 상태와 덧붙임을 기록한다.
2. 번호별 상태: B-32 (a)–(e) 검증됨.
3. 덧붙임(검증 권고):
   - RewardsManager.rescueTokens C0·C3 는 a9q 부터 지금까지 H2 `ctor_revert` 다. 그래서 d2-a.17 의 입력 변화(`token.*` 반복 수신자 비움)가 실행에 주는 영향은 확인할 수 없다.
   - 하네스 (3)(4)를 고친 뒤에는 `INPUT_MISMATCH_RECORDS.md` §3 의 12 케이스를 다시 돌려 어긋남이 0 인지 확인한다(B-32 뒤 사용자에게 올린 확인 계획에 더한다).
4. 상태: 기록 항목. 하네스 (3)(4) 수정은 사용자 승인 대기다.

## B-2026-12-12-34 — 하네스 CG2 처리 수정(DECISIONS 27-37 (3)(4), 사용자 승인) + 확인 실행

1. 무엇을:
   - **코드 수정** `evaluation/baselines/harness/case_v2.py`(exec_record.py 는 고치지 않음):
     - EnvMock: storage[k] = word 수 n, storage[k+1+i] = word i 로 바꿨다. 반환은 word max(n, 8) 개이고 놓지 않은 word 는 1 이다. n = 1 이면 예전과 같은 반환 바이트다. 단, n = 0(기본 mock)이면 k+1 을 읽지 않는다.
     - `install_mock` 은 word 목록을 받는다.
     - `return_word_index`·`_type_words`: AST 의 FunctionDefinition(functionSelector) 반환 매개변수로 `[i]`·`.멤버` 의 word 자리를 정한다. 동적 타입이거나 정할 수 없으면 H2 `cg2_return_layout` 이다.
     - `call_targets`: callTracer 로 하위 호출 (주소, selector) 를 받는다.
     - `run_case`:
       - 수신자를 모르는 행은 루프에서 그 selector 를 받은 주소가 하나면 거기에 놓고 다시 실행한다.
       - 주소가 둘 이상이거나 같은 selector 행끼리 값이 다르면 H2 `cg2_receiver_ambiguous` 다. 후보 주소에 실제 코드가 있으면 `cg2_receiver_has_code` 다. 같은 자리에 다른 값이면 `cg2_value_conflict` 다.
       - 끝까지 호출되지 않은 행은 `materialize.cg2_not_called`, 실행 중에 찾은 행은 `cg2_runtime_resolved` 에 기록한다.
     - 파일 머리말을 고쳤다.
   - `INPUT_MISMATCH_RECORDS.md` §4 를 더했다.
   - 실행:
     - 45 행 12 케이스: `a17_cg2fix_mismatch12`.
     - 반환 word 탐침: `cg2fix_probe`·`cg2fix_probe2`. install_mock 을 실행 중에만 감싸 `eth_call` 로 확인했다. 집계 제외다.
     - 시범 100 함수 전체: `pilot_v2_100_a17_cg2fix`, 462.6 s.
2. 왜: 사용자 승인 "제안대로 해줘"(2026-12-12, B-32 뒤 제안). 결과를 검증 세션에 전달하라는 사용자 지시도 있었다.
3. 검증 가능한 주장:
   - (a) 12 케이스(45 행) 모두 H ok 다. 처리 결과는 셋이다.
     - 자리에 놓임 35: BorrowLogic 7×4, Pool.setUser 4, PoolConfigurator `.data` 3.
     - 실행 중 수신자 4: PoolConfigurator `aclManager.isRiskAdmin()` 3 은 a4(= `getACLManager()` 값), Keep3r `getQuoteLimit()` 1 은 a4.
     - 호출 안 됨 6: `isPoolAdmin` 3, `ProxyInterface(proxy).implementation()` 3.
   - (b) 탐침: BorrowLogic `calculateInterestRates` 는 [170,180,190], `getSupplyData` 는 [210,220,230,240] 가 eth_call 반환과 같다. PoolConfigurator `getConfiguration` 은 [10], 실행 중 놓인 `isRiskAdmin` 은 [1] 이다.
   - (c) 시범 전체 182 기록을 케이스마다 가장 최근 기준 기록과 비교했다. 기준은 a17_cg2fix_mismatch12 → a17 → a16 → a15 mockcap → a14 → a13 → a12 → a9q 순서로 찾았다.
     - H 단계(ok·사유)는 182 모두 같다. H 실패 20 = ctor_revert 18 + abstract_unimplemented 2 다.
     - H 성공 162 중 exit·E1·E2·path_sig·statements·sstore_seq 는 모두 같다.
     - SLOAD (주소, slot) 집합이 다른 기록은 17 이다. 차이는 모두 `by_env_code` 읽기(EnvMock 코드가 한 읽기, DELEGATECALL 포함)이고 모두 "예전에만 있음" 이다. 새 EnvMock 이 n = 0 일 때 k+1 을 읽지 않기 때문이다.
     - n_steps 가 다른 기록은 26 이다. mock 을 부르는 기록이고, EnvMock 바이트코드가 바뀌어 mock 실행 단계 수가 달라졌다. 그러니 n_steps 는 하네스 판 사이에 비교하지 않는다. 경로 지표는 statements·path_sig 를 쓴다.
4. 상태: 검증 대기.

## B-2026-12-12-35 — 검증 회신 반영: B-2026-12-12-34 (VERIFY_B-2026-12-12-34)

1. 무엇을: 파일 수정 없음. 상태와 권고를 기록한다.
2. 번호별 상태:
   - B-34 (a)(c) 검증됨.
   - (b) 탐침은 결과 파일 수준에서만 확인됐다. 구현 세션 엔진 작업 중이라 검증 세션이 다시 돌리지 않았다.
   - 덧붙임: 12 케이스는 수정 전 기록(a17·a9q)과도 경로가 같다. 새로 놓인 값이 이 입력에서 경로를 바꾸지 않았다. 바뀐 것은 두 도구가 같은 값을 본다는 점이다.
3. 검증 권고(사용자 승인 필요): 하네스 판(`case_v2.py`·`exec_record.py`·`run_exec_v2.py` 의 sha256 앞자리)을 실행 기록이나 로그 첫 줄에 남긴다. n_steps·by_env_code SLOAD 가 하네스 판에 따라 달라지므로, 실험 단계의 반복 측정에서 같은 판인지 확인하는 근거가 된다. baseline 판단도 같다.
4. 상태: 기록 항목. 하네스 판 기록은 사용자 승인 대기다. 승인되더라도 구현 세션의 엔진 작업이 끝난 뒤에 실행 확인을 한다.

## B-2026-12-12-36 — 전달 기록: DECISIONS 27-39, 재부팅 뒤 실행 대기

1. 무엇을: 파일 수정 없음. 검증 세션 전달 두 건을 기록한다.
   - DECISIONS 27-39: 경계 중심 생성기에서 두 칸의 기준점이 겹치면(예: ve.merge 의 `_from`·`_to` 가 둘 다 1) 나중 칸을 같은 비교를 만족하는 다음 값으로 옮기고 `moved_for_distinct` 로 따로 센다. d2-b.2 에 들어간다. 값만 바뀌므로 하네스 수정은 없다.
   - 재부팅 알림: 재부팅 전 약속은 그대로다.
     - d2-b.2 회귀 53 은 재부팅 전에 모두 통과했다(`runlogs/I-2026-12-12-56/summary.txt`).
     - cases_b 재생성은 50/75 에서 끊겼고, 구현 세션이 다시 시작했다(약 13 분). 끝나면 LOG_impl I-56 에 "d2-b.2 = 생성기 최종 후보" 검증 요청이 올라온다.
     - 그 뒤 검증 세션 회귀(53) → baseline 재개 알림 순서다. 재개 알림은 "생성기 최종" 통지가 아니다. 재개 뒤에도 최종 통지 전까지는 B-25 범위(바뀐 케이스 구체 실행 비교)까지만 한다.
     - 재생성이 끝나기 전에는 `cases_b` 와 `cases_b.building` 을 읽지 않는다(섞인 판을 볼 수 있음).
2. 왜: 검증 세션 전달(2026-12-12).
3. 상태: 기록 항목. 엔진·하네스·forge 실행 없이 파일 작업만 한다. 하네스 판 기록(B-35 권고)은 사용자 승인 대기다.

## B-2026-12-12-37 — 재개 알림 기록, d2-b.2 비교 준비(코드 수정 승인 대기)

1. 무엇을: 파일 수정 없음. 읽기만 했다(cases_b 는 재생성 완료 뒤에 읽음).
   - 검증 세션 재개 알림: d2-b.2 생성과 검증 회귀(53/53)가 끝났다. 엔진·하네스·forge 실행 차례는 baseline 이다. "생성기 최종" 통지는 아직 아니다(사용자 확인 대기).
   - d2-b.2 cases_b: 해시 ee0dc317…(101 파일), B0 100, _invalid 0(VERIFY_I-2026-12-12-56). B-25 비교 대상은 d2-b.1 대비 바뀐 7 함수다(ve.merge 의 `_to` 1→2 와 그 키 5 칸, 나머지 6 함수는 범위 변수 폭 0 으로 B0 값 그대로). externals 차이는 0 이다.
   - 읽어서 확인한 것:
     - `cases_b/manifest.json` 은 cases_v2 와 같은 꼴이다(`summary.generator` = d2-b.2, `cases` = case_id → 상대 경로 100 개). 케이스의 `generator.version` 도 d2-b.2 다. 그래서 `run_exec_v2.load_cases` 는 폴더만 바꾸면 그대로 읽는다.
     - 케이스 폴더 경로(`CASES_V2`)를 쓰는 곳은 `run_exec_v2.py` 25·29·30·34 행뿐이다. 파일 이름 꼬리는 `__B0.json` 이라 `rsplit("__", 1)` 로 작업 폴더 키를 잡는 것(B-26 (e))도 그대로 맞다. `case_kind` = "B0" 가 있으니 `_case_rec` 도 그대로 읽는다(B-26 (a) 해소).
   - 하네스 판 기록은 검증 세션이 사용자 승인("그렇게해줘")을 전했다. 다른 세션을 거친 승인이라 이 세션에서 사용자에게 다시 확인을 받는다. 수정안(사용자에게 올림):
     - 기존 `harness` 필드(`case_v2.py:825`)는 Solidity 감싸개를 썼는지 나타내는 bool 이라 뜻을 바꾸지 않는다. 새 필드 `harness_version` 에 `case_v2.py`·`exec_record.py`·`run_exec_v2.py`·`common.py` sha256 앞 12 자리를 넣는다.
     - 결과 jsonl 머리에 줄을 넣으면 한 줄 = 케이스 하나라는 가정이 깨지므로 `<이름>.meta.json` 을 따로 쓴다. 같은 내용을 로그 첫 줄에도 찍는다(하네스 판, 생성기 판·manifest 해시, forge·anvil·solc 판, 시각, 인자).
     - 엔진 커밋은 넣지 않는다. 하네스는 엔진을 쓰지 않고, 작업 트리가 커밋되지 않은 수정을 많이 갖고 있어 커밋 번호로 판을 가를 수 없다.
   - `--cases` 폴더 인자(27-38)도 같은 승인으로 묶어 올린다. 기본값은 cases_v2 그대로 둔다.
2. 왜: 검증 세션 재개 알림(2026-12-12). B-25 에 따라 d2-b.2 의 바뀐 케이스를 구체 실행으로 비교해야 하는데, 이 두 수정이 먼저 필요하다.
3. 상태: 기록 항목. 사용자 승인 뒤 고치고 실행한다.

## B-2026-12-12-38 — 하네스 판 기록·--cases·대상 잔고·msg.value 대조 + d2-b.2 B0 기준 실행(⑶)

1. 무엇을:
   - **코드 수정**
     - `run_exec_v2.py`(사용자 승인 "그렇게해줘"):
       - `--cases` 폴더 인자를 더했다. 기본값은 cases_v2 다.
       - 각 기록에 `harness_version` 필드를 넣는다. `case_v2.py`·`exec_record.py`·`run_exec_v2.py`·`common.py` 의 sha256 앞 12 자리다.
       - `<out>.meta.json` 과 로그 첫 줄 `meta:` 에 하네스 판, 케이스 폴더, 생성기 판, manifest sha256, forge·anvil 판, 시각, 인자를 남긴다.
       - 기존 `harness` 필드(Solidity 감싸개를 썼는지의 bool)는 뜻을 바꾸지 않았다.
       - 엔진 커밋은 넣지 않는다. 하네스는 엔진을 쓰지 않는다.
     - `case_v2.py`·`exec_record.py`, 대상 잔고(사용자 결정 C7, DECISIONS 27-40 (사), 검증 세션 전달):
       - `context["address(this).balance"]` = B 가 있으면 호출 전 대상 주소 잔고를 B − msg.value 로 놓는다(anvil_setBalance). EVM 이 실행 전에 value 를 더하므로, 실행 중에 보이는 값이 B 가 되게 하려는 것이다.
       - B < value 면 H2 `target_balance_below_value` 다.
       - `block_overrides` 는 이 키를 unsupported 로 세지 않는다.
       - 기록 필드는 `materialize.target_balance_set` 이다.
     - `case_v2.py`·`exec_record.py`, msg.value 대조(결함 수정):
       - `context["msg.value"]` 가 케이스 `value` 와 다르면 H2 `msg_value_mismatch` 다.
       - `block_overrides` 는 msg.value 를 unsupported 로 세지 않는다. 그 전까지는 payable 3 케이스에서 `context_unsupported: ['msg.value']` 가 잘못 기록됐다. 실제 전송 값은 `value` 로 맞게 들어갔다. 3 케이스 모두 value = context 였다(Staking.stake 2e24, 나머지 둘은 0).
   - **실행**(d2-b.2 cases_b, manifest sha256 01810e911ecc…, 실행 판 = 위 대상 잔고·msg.value 수정 전 판 d9355a1b1c77/7c312f52d62a/92b65aeace40/d3d02a49f6e4)
     - `pilot_v2_100_b2_aborted_merge.*`: 100 함수 실행을 시작했으나 ve.merge 에서 30 분 넘게 멈춰 중단했다. 2 기록이다(ve._transferFrom·_mint). 집계에서 뺀다.
     - `pilot_v2_b2_wo_merge.*`: ve.merge 를 뺀 99 함수, 490.1 s 다.
2. 왜: 검증 세션 재개 알림과 사용자 결정 D10(첫 실패 지점, 특히 입구 가드 수), B-25 비교, C7.
3. 검증 가능한 주장:
   - (a) 99 기록 모두 `harness_version` 이 같은 값이다. meta 의 generator 는 d2-b.2 다.
   - (b) H 실패는 10 이다: ctor_revert 9, abstract_unimplemented 1(CToken.seizeInternal). H 성공 89 의 결과는 정상 60, revert 22, panic 7 이다.
   - (c) **입구 실패 12.**
     - 본문 전(modifier) 실패가 2 다.
       - AOC_BEP.transferFrom: `whenNotPaused` → `require(!paused())`(PausableUpgradeable.sol:58).
       - FeeRegistry.setFees: modifier 의 `require(owner == msg.sender, "!auth")`(FeeRegistry.sol:28).
     - 본문 앞 가드 접두(`guard_revert`) 실패가 10 이다.
       - 함수 호출을 거치는 조건 7:
         - ComptrollerG7._setCompSpeed `adminOrInitializing()`.
         - AccessControl.renounceRole `_msgSender()`.
         - ERC721._transfer `ERC721.ownerOf(tokenId)`.
         - DepositSecurityModule._addGuardian `_isGuardian(addr)`.
         - GovernorAlpha.queue `state(proposalId)`.
         - GovernorAlpha.propose 2: Compound·Tribe 두 판이고, 조건은 `getPriorVotes(..) > proposalThreshold()` 다.
       - 두 칸과 파라미터의 합 비교 1: AgriUTToken._transfer `_balances[_to] + _value <= _totalSupply`.
       - 대상 잔고 1: Address.sendValue `address(this).balance >= amount`. C7 로 d2-b.3 에서 풀린다.
       - 서명 1: SushiToken.delegateBySig `ecrecover`. 기준점으로 맞출 수 없다.
     - 즉 getter·내부 함수·modifier 를 펼치면 풀릴 수 있는 후보는 9(호출 경유 7 + modifier 2)다. 나머지 3 은 펼치기와 무관하다.
   - (d) 가드 통과 뒤 실패는 17 이다(revert 10, panic 7).
     - 잔고 부족으로 보이는 ETH 전송 실패가 3 이다.
       - SpaceMonkey.transferToAddressETH `recipient.transfer(amount)`(668 행).
       - TokenVault._sendETHOrWETH `IWETH(weth).deposit{value: amount}()`(323 행).
       - ConsiderationInternal._transfer `EtherTransferGenericFailure`(1852 행).
     - Staking.unstake 는 전송 전에 `require`(99 행, "Number of validators can't be less than…")에서 되돌려져 잔고 문제는 확인하지 못했다.
     - AniaLottery.withdraw 는 정상 종료다. 잔고 0 을 보내고, IQDebug 쪽 잔고는 10 이라 입력 어긋남이다.
   - (e) **ve.merge B0 가 끝나지 않은 원인**(VERIFY_R-03 §4.1 과 같은 사실):
     - `epoch`=40 인데 `point_history[40]` 이 칸이 아니라 ts=0 이다. 그래서 `_checkpoint` 반복(ve.sol:829)이 255 회씩 두 번 돈다.
     - 반복이 읽는 칸 밖 slot(`slope_changes[t_i]`, `point_history[..]`) 수백 개마다 `perturb_out_of_case`(case_v2.py:908)가 PERTURB_FILLS 값별로 긴 trace 를 다시 받는다.
     - 결함은 아니고 비용 문제다. 섭동 방식은 사용자 결정 대상이다.
   - (f) B-25(d2-b.1 대비 바뀐 7 함수): d2-b.1 은 하네스로 돌린 적이 없어 직전 판 기록이 없다. 이번이 B0 첫 기준 기록이다.
     - 6 함수 결과:
       - ERC721Enumerable 두 함수, Strings.toHexString, Pool.getUserAccountData: 정상이다(getUserAccountData 는 75 문장, mock 5).
       - Pool.setUserUseReserveAsCollateral: callee `require(isActive)`(ValidationLogic.sol:448) revert 다.
       - EnumerableMap._get: panic 0x32 다(unsupported).
     - ve.merge 는 (e) 대로 결과가 없다.
   - (g) CG2: cg2_unresolved 0, 실행 중 수신자 3, 호출 안 됨 3. 칸 밖 섭동은 9 기록 17 slot 이고, 그중 effect 12 다.
4. 상태: 검증 대기. 섭동 비용 처리(ve.merge)는 사용자 결정 대기다. 대상 잔고·msg.value 수정 코드는 d2-b.3 실행에서 확인한다(지금 실행은 정지 순서다).

## B-2026-12-12-39 — 검증 회신 반영: B-2026-12-12-38 (VERIFY_B-2026-12-12-38), 문서 두 곳 갱신

1. 무엇을:
   - `INPUT_MISMATCH_RECORDS.md` 에 §5 를 더했다. 대상 잔고 미적용 어긋남이고, Address.sendValue·AniaLottery.withdraw 의 d2-b.2 까지 모든 기록이 해당한다. d2-b.3 부터 해소된다.
   - `EXPERIMENT_PLAN.md` §0.3-1 을 고쳤다. 비교군은 W1·W2·W3b 이고 W3a 는 제외다(DECISIONS 191·290 행). 아래 본문의 옛 W3·W3a 서술은 결정 전 기록이라고 적었다.
2. 번호별 상태:
   - B-38 (a)(b)(d)(e)(f)(g) 검증됨. (c) 수 12 와 목록도 검증됨.
   - 정정: 펼치기로 풀릴 후보는 9 가 아니라 **7** 이다.
     - GovernorAlpha.queue 의 `state()` 는 갈래가 많은 상태 기계라 27-11 직선 펼치기 밖이다.
     - FeeRegistry.setFees 는 `owner` 가 constant 주소다. 기준점이 msg.sender 를 고정 context 로 둔 생성기 결손(27-31 (가) 주소 검사 통과 쪽 미적용)이고 getter 와 무관하다.
   - 덧붙임:
     - Staking.unstake 실패는 `_validators.length > 4` 인데 길이가 기본 3 이라서다. 기준점이 길이 행을 다루지 않는 결손으로 구현 세션에 전달됐다. C8 확인은 이 케이스로는 할 수 없다.
     - TokenVault `deposit{value}` 가 C8 범위에 드는지는 구현 세션 확인 중이다.
   - 하네스 수정(대상 잔고·msg_value_mismatch·block_overrides 제외)은 코드 판독으로 확인됐다. 실행 확인은 d2-b.3 실행에서 `harness_version` 변경과 `target_balance_set` 으로 한다. IQDebug 칸 = 진입 시점 값(value 포함)인지는 구현 세션에 물었다.
   - 섭동: 검증 세션도 (나)+(가) 상한에 동의했다. K 는 "함수 하나가 나머지 99 전체(490 s)를 넘지 않는 정도" 를 제안했다. 사용자 결정 대기다.
   - ⑷ 첫 확인 대상 권고: W2 의 immutable 패치 코드 소스 대응, 블록 번호 맞추기.
3. 상태: 기록 항목. D10·섭동은 사용자 결정 대기다.

## B-2026-12-12-40 — 칸 밖 섭동: 묶음 + 이분 + 추적 수 상한(사용자 결정, 코드만)

1. 무엇을(코드 수정, `case_v2.py`, 실행 없음):
   - `perturb_out_of_case` 를 바꿨다.
     - 값(PERTURB_FILLS 셋)마다 칸 밖 읽기 slot 전체를 한 번에 바꿔 추적한다. 다르면 반으로 나눠 다시 본다.
     - slot 하나에서 다르면 그 slot 은 effect True 다. 같은 묶음에 든 slot 은 그 값에서 same 이고, 묶음 크기 > 1 이면 `by_group` 을 붙인다.
     - 추적 수 상한 `PERTURB_TRACES_MAX`(잠정 48)에 닿으면 멈춘다. 판정이 안 끝난 slot 은 effect = None("모름")이다.
   - 반환을 (slot 별 목록, 요약)으로 바꿨다. 기록 필드가 둘 늘었다.
     - `out_of_case_perturb_stat` = {n_slots, traces, sec, max_trace_sec, capped}.
     - `out_of_case_perturb_capped` = {n_slots, traces, cap, stopped_at_fill, undecided_slots} 또는 null.
   - `_writes_same` 은 섭동 slot 여러 개를 받도록 고쳤다(slot 마다 보존 비트를 따로 추적한다). slot 하나일 때의 판정은 예전과 같다.
   - K 는 잠정 48 이다. 사용자 결정 기준은 "함수 하나가 나머지 99 함수 실행(약 490 s)을 넘지 않는 정도" 다. ve.merge 의 추적당 시간을 아직 재지 않았으므로, d2-b.3 실행에서 `max_trace_sec` 을 보고 K = floor(490 / max_trace_sec) 쪽으로 다시 정해 기록한다.
2. 왜: 사용자 결정 2026-12-12(VERIFY_B-2026-12-12-38, 검증 세션 전달 "3. 제안한대로 해주고"). ve.merge B0 처럼 칸 밖 읽기가 수백 개인 케이스에서 slot 마다 추적하면 끝나지 않는다(B-38 (e)).
3. 검증 가능한 주장:
   - (a) 효과 있는 slot 이 하나도 없으면 추적 수는 값 셋 × 1 = 3 이다. 예전에는 slot 수 × 3 이었다.
   - (b) 묶음 판정은 한 slot 씩 바꾼 판정과 다를 수 있다(상쇄). 그래서 `by_group` 으로 구분해 집계할 수 있다.
   - (c) 실행 확인은 d2-b.3 실행 순서에서 한다. 이전 실행(pilot_v2_b2_wo_merge)의 칸 밖 slot 17 개(9 기록)와 effect 수가 새 판정에서 어떻게 되는지를 같이 비교한다.
4. 상태: 검증 대기(코드 판독). 실행 확인은 d2-b.3 뒤다.

## B-2026-12-12-41 — ⑷ 워크플로별 입력 주입 확인 코드(작성만, 실행 없음)

1. 무엇을(코드, 실행 없음):
   - `case_v2.py` `inject_plan`: 기준 실행이 tx 를 실행하기 직전 상태를 주입 계획으로 낸다.
     - 내용은 prestateTracer(비 diff)의 계정별 code·balance·nonce·읽거나 쓴 storage, 블록 문맥, chain id, tx, 기준 결과(종료·반환 데이터·storage 쓰기 순서열)다.
     - 섭동 전에 뜬다.
   - `run_exec_v2.py`:
     - 계획을 `results/exec/<out>.plans/<sha256(case_id)[:16]>.json` 으로 쓰고, 기록에는 `inject_plan{file, sha256}` 만 남긴다.
     - 기록에 `build_key` = [tid, key] 를 더했다(빌드 폴더).
   - 새 파일 `inject_v2.py`(도구별 주입·대조):
     - W1 = forge test(최소 프로젝트, solc 0.8.38). vm.etch·deal·setNonceUnsafe·store·warp·roll·chainId·prank(from, from) 다음에 call{value, gas}. 다시 읽기는 vm.load·.code 해시 비교·.balance·getNonce, 사후는 vm.load 다.
     - W2 = anvil(--chain-id) + anvil_set* RPC. 다시 읽기는 eth_get*, 호출은 `cast call --block.number --block.time --value --gas-limit` 다. 기준 빌드 폴더에서 `--trace --with-local-artifacts` 로 대상이 이름으로 풀리는지(immutable 패치 코드의 소스 대응)도 본다.
     - W3b = Hardhat 3 EDR. hardhat_set* 를 쓰고, `hardhat_mine` 으로 블록 번호를, `evm_setNextBlockTimestamp` 로 시각을 맞춘다(initialDate 를 목표 시각 앞으로 둔다). 사칭 tx 를 보내고 debug_traceTransaction 으로 종료·반환 데이터를 얻는다.
     - 블록 문맥·chain id 는 탐침 코드(TIMESTAMP·NUMBER·CHAINID 를 반환)로 다시 읽는다. W3b 는 tx 가 든 블록에서 읽는다.
     - 대조 항목은 넷이다: (a) 항목별 넣음 / 다름 / 못 넣음(사유), (b) 종료 형태, (c) 반환 데이터(revert 데이터 포함), (d) 사후 상태(기준 실행이 쓴 slot). W2 cast call 은 상태를 바꾸지 않으므로 사후 상태가 없다.
   - 새 파일 `run_inject_v2.py`(구동부):
     - 기준 실행 결과에서 H 가 모두 ok 이고 계획이 있는 기록을 쓴다. 계획 해시와, 케이스 폴더 manifest 해시가 기준 실행과 같은지 확인한다.
     - `--sample auto` 는 입력 종류 표지(storage 꼴·immutable·CG2 튜플·env mock·context·msg.value·대상 잔고·상속 하네스·private·completeness)를 탐욕으로 덮어 n 개를 고른다.
     - 출력은 `results/inject/<out>.jsonl` 과 `.meta.json`(하네스 6 파일 해시, 기준 실행 meta, forge·anvil·Hardhat 판)이고, 도구 × 입력 종류 집계를 함께 낸다.
   - 실행 없이 순수 함수(plan_items·reference_post·compare·_blob·탐침 코드)만 가짜 계획으로 점검했다.
2. 왜: 사용자 결정(⑷, "응 그렇게 baseline에 요청해줘", 검증 세션 전달)과 새 실행 순서(구현 세션이 d2-b.3 을 생성하는 동안 코드만 쓴다).
3. 설계 판단과 한계(검증 요청):
   - (a) 정본을 케이스가 아니라 기준 실행의 prestate 로 잡았다. 케이스 칸뿐 아니라 하네스가 구체화한 것(immutable 패치 코드, CG2·env mock 코드와 storage, 라이브러리 코드, 생성자 storage 를 지운 값)까지 세 도구가 같은 것을 받는지 보기 위해서다. 그 대신 이 대조는 "도구가 같은 상태를 넣을 수 있는가" 이지 "사람이 케이스만 보고 쓰는 준비" 가 아니다. 준비 비용 측정은 따로 정한다.
   - (b) W1 은 대상 소스 없이 코드 바이트를 etch 하는 최소 프로젝트다. 대상 solc 판과 무관하게 돌기 위해서다. W1 의 소스 대응(--debug)은 이 확인 범위 밖이다. W3b 의 console.log 계측 빌드에 기준 코드를 맞추는 것도 관찰 지점이 생길 때 한다(케이스 observe 는 exit 만 있다).
   - (c) msg.value 는 세 도구 모두 호출 인자로 넣으므로 다시 읽기 대신 인자를 그대로 적는다. 결과 대조(종료·반환)로 간접 확인한다.
   - (d) 첫 확인 대상(사용자 결정): W2 의 블록 번호(`cast call --block.number`)와 immutable 패치 코드 소스 대응(`trace_decoded`). Hardhat 설정 키(initialDate·initialBaseFeePerGas·allowUnlimitedContractSize)도 실행에서 처음 확인한다.
4. 상태: 검증 대기(코드 판독). 실행은 d2-b.3 검증 뒤 열린다.

## B-2026-12-12-42 — 검증 회신 반영: B-40·B-41 (VERIFY_B-2026-12-12-40), ⑷ 코드 세 곳 고침(실행 없음)

1. 번호별 상태: B-40 검증됨. B-41 은 설계 검증됨이고, 첫 실행 전에 고칠 것 셋을 받아 아래처럼 고쳤다. 검증 세션 주의도 적어 둔다.
   - 집계는 effect None 을 따로 센다.
   - 단일 slot 판정(a17·d2-b.2)과 묶음 판정(d2-b.3~) 기록을 섞어 셀 때는 harness_version·by_group 으로 나눈다.
2. 무엇을(코드, 실행 없음):
   - (1) 블록 문맥 전체(검증 1):
     - `common.py` 에 탐침 코드 `PROBE_CODE` 를 더했다. TIMESTAMP·NUMBER·CHAINID·COINBASE·GASLIMIT·BASEFEE·PREVRANDAO·CALLVALUE 를 word 0..7 로 반환한다. `probe_decode` 도 더했다.
     - `case_v2.inject_plan` 은 기준 anvil 에서 대상 tx 와 같은 from·value·blockOverrides 로 탐침을 불러 `exec_env` 를 계획에 싣는다. 계획 판은 2 다. 탐침 코드는 읽은 뒤 지운다.
     - `inject_v2.plan_items` 의 실행 환경 기대값은 이제 override 한 키만이 아니라 `exec_env` 8 값 전체다. 블록 값은 필드별 kind 다.
     - 도구별로 맞추는 수단:
       - W1: vm.chainId·warp·roll·coinbase·fee·prevrandao, foundry.toml `block_gas_limit`.
       - W2: `cast call --block.time/--block.number`, anvil 시작 옵션 `--gas-limit`·`--block-base-fee-per-gas`, `anvil_setCoinbase`. prevrandao 는 맞출 수단을 아직 모른다. 다르면 "다름" 으로 남는다.
       - W3b: hardhat_mine·evm_setNextBlockTimestamp·hardhat_setCoinbase·hardhat_setPrevRandao·hardhat_setNextBlockBaseFeePerGas, 설정 chainId·blockGasLimit. gasPrice = base fee 이고, 선불 가스비만큼 sender 잔고를 더 줘서 실행 중 sender 잔고가 계획 값과 같게 한다.
   - (2) msg.value 를 실제로 다시 읽는다(검증 2):
     - W1 은 같은 prank·value 로 탐침을 call 하고, 그 뒤 sender·탐침 잔고를 되돌린다.
     - W2 는 같은 `--from --value` 로 탐침을 cast call 한다.
     - W3b 는 tx 의 `value` 를 읽는다(eth_getTransactionByHash).
     - 예전처럼 계획 값을 그대로 적던 곳은 없앴다.
   - (3) 결과 분류 `outcome`(검증 3): same / exit_same_data_differs / exit_differs. 종료(정상·비정상)와 반환 데이터(revert 이유·panic 코드 포함)를 함께 센다. 구동부 집계도 outcome 으로 바꿨다.
3. 범위(검증 권고를 받아들임): ⑷ 의 결론은 "세 도구가 같은 상태를 넣을 수 있다(주입 가능성)" 로 한정한다. 실험 워크플로(소스 빌드 forge --debug, W3b 계측 빌드)도 같은 계획 파일을 입력으로 쓴다. 실험 때 확인 항목은 둘이다.
   - 소스 빌드 코드 = 기준 코드(immutable 제외)인지.
   - 계측 빌드 결과 = 기준 결과인지.
4. 상태: 검증 대기(코드 판독). 가짜 계획으로 compare·탐침 해독만 점검했다. 실행은 d2-b.3 검증 뒤다.

## B-2026-12-12-43 — 검증 회신 반영: B-42 (VERIFY_B-2026-12-12-42), 탐침에 GASPRICE·ORIGIN 추가(실행 없음)

1. 번호별 상태: B-42 검증됨(블록 문맥 전체, msg.value 다시 읽기, outcome 세 값).
2. 무엇을(권고 반영, 코드만):
   - `common.PROBE_FIELDS`·`PROBE_CODE` 에 `tx.gasprice`(GASPRICE 0x3a)와 `tx.origin`(ORIGIN 0x32)을 더했다. 필드는 10 개, 반환은 320 바이트다.
   - 오프셋이 0x100 을 넘으므로 모든 MSTORE 오프셋을 PUSH2 로 바꿨다. 디스어셈블해서 OP·PUSH2·MSTORE × 10 다음 PUSH2 0x0140 PUSH1 0 RETURN 인 것을 확인했다.
   - 도구별 gas price:
     - W1: `vm.txGasPrice(기준 값)`.
     - W2: `cast call --gas-price 기준 값`.
     - W3b: tx 의 gasPrice·from 을 다시 읽는다. W3b 는 gasPrice = base fee 라 기준(0)과 다를 수 있다. 다르면 "다름" 으로 드러난다(Hardhat 은 base fee 보다 낮은 가스 가격의 tx 를 받지 않는다).
   - W1 탐침 길이 검사와 읽는 횟수는 필드 수에서 계산한다.
3. 상태: 검증 대기(코드 판독). 실행은 d2-b.3 검증 뒤다.

## B-2026-12-12-44 — 검증 회신 반영: B-43 (VERIFY_B-2026-12-12-42 §5)

1. 무엇을: 파일 수정 없음. 상태와 해석 주의를 기록한다.
2. 번호별 상태: B-43 검증됨. 검증 세션이 탐침을 따로 디스어셈블해 10 필드·길이·RETURN(0, 0x140)이 맞음을 확인했다. W3b 의 gasprice "다름" 명시 기록도 맞다.
3. 해석 주의(⑷ 보고 때 지킨다): 항목 "다름" 이 곧 결과 차이는 아니다. 예를 들어 대상이 tx.gasprice 를 읽지 않으면 W3b 의 gasprice "다름" 은 결과에 영향이 없다. 그래서 보고는 항목별 상태(주입 차이)와 outcome·post_same(결과 차이)을 나란히 두고, 둘을 섞어 세지 않는다.
4. 상태: 기록 항목. 실행은 d2-b.3 검증 뒤다.

## B-2026-12-12-45 — 의견: 전수 생성 전 묶음 확대 계획(검증 세션 제안)

1. 무엇을: 파일 수정 없음. d2-b.2 기준 실행 기록(`pilot_v2_b2_wo_merge`)을 읽어 의견을 적는다.
2. (a) 정적 조사에 더할 하네스 쪽 모양
   - d2-b.2 실행 사실:
     - H 실패 10 은 ctor_revert 9 + abstract_unimplemented 1 이다.
     - ctor_revert 9 중 5 는 생성자 인자가 없는데도 되돌려졌다(PrimitiveEngine 4, Tranche 1, 시도 'zero' 하나). 생성자가 배포자(msg.sender)나 외부 주소를 부르는 꼴로 보인다(예: 팩토리가 배포하고 생성자가 `IFactory(msg.sender).args()` 를 읽는 꼴). 원인은 소스로 아직 확인하지 않았다.
     - 나머지 4(ArthPool, UniswapPairOracle, ArthLendingAMO, RewardsManager)는 인자 0·별칭·1 세 방식이 모두 되돌려졌다. 생성자가 인자를 검사하거나 인자로 받은 주소를 부르는 꼴로 보인다.
   - 그래서 더할 모양은 다음과 같다.
     - (1) 생성자 본문에 외부 호출이 있음. 수신자가 msg.sender 인지, 생성자 인자인지, 상수인지로 나눈다.
     - (2) 생성자 본문의 require·revert 가 인자나 msg.sender 에 걸림.
     - (3) 생성자 인자 개수·타입(address·배열·struct·string).
     - (4) 대상 컨트랙트가 abstract 이거나 구현 없는 함수를 물려받음.
     - (5) 대상 함수 가시성 internal·private(상속 하네스·private 패치가 필요). 파일럿 100 에서 하네스 43, private 8 이다.
     - (6) storage 참조 파라미터(파일럿 4).
     - (7) 외부 라이브러리 링크(파일럿 5).
     - (8) immutable 을 읽는 함수(파일럿 5).
     - (9) 런타임 코드 크기 > 24,576 B(optimizer off 기준. 기준 실행은 한도를 끄지만, W1·W3b 설정과 소스 빌드 실험에 영향이 있다).
     - (10) 블록 값·chainid·gasprice·origin·coinbase·prevrandao·selfbalance 를 읽는 함수(⑷ 에서 도구별 맞추기가 갈리는 입력. W2 prevrandao, W3b gasprice).
     - (11) 대상이 쓰는 저수준 call·delegatecall·create(코드 없는 대상 env mock, 주소 계산).
   - 하네스 개선 여지(결정 아님): (1)의 msg.sender 꼴은 배포자를 EnvMock 코드가 있는 주소로 두고 anvil 사칭으로 배포하면 풀릴 수 있다. 그러면 파일럿 기준 5/100 이 실행 가능해진다. 고칠지는 정적 조사 결과로 규모를 보고 정하자는 것이 의견이다.
3. (b) 묶음 하나(약 150 함수)를 돌리는 비용(추정, 이 기계 직렬)
   - 기준 실행: d2-b.2 의 99 함수가 490 s, 함수당 약 5 s 다. 150 이면 약 12–13 분이다.
   - 섭동 상한은 함수당 최악 490 s 기준이다. 상한에 닿는 함수가 m 개면 최대 m × 8 분이 더 든다. d2-b.2 에서는 ve.merge 1 개였다. d2-b.3 에서 잰 추적당 시간으로 K 를 정하면 실제는 이보다 작을 것이다.
   - 주입 표본: 25 케이스 × 3 도구가 약 15–25 분이다. 묶음 전체 150 × 3 이면 약 1.5–2 h 다(케이스·도구당 10–15 s 추정, 아직 실측 없음 — ⑷ 첫 실행에서 잰다).
   - 합계: 표본만 하면 약 40 분 + 섭동 상한분, 전체 주입이면 약 2–2.5 h + 섭동 상한분이다.
4. (c) 멈출 기준에 baseline 조건을 넣는 것에 찬성한다. 제안:
   - (i) 새 H 실패 종류 0. 종류는 H 단계 + reason 이다. 이미 아는 종류(ctor_revert 등)가 다시 나오는 것은 "새 종류" 가 아니라 비율로 따로 보고한다.
   - (ii) 새 주입 불가·다름 종류 0. 종류는 도구 × 항목 kind × 사유다.
   - (iii) outcome ≠ same 이면서 설명되지 않은 경우 0. 설명된 경우란 항목 "다름" 이 결과 경로에 닿은 것으로 확인된 경우다(VERIFY_B-42 §5 주의).
   - 이 기준이 잡는 범위(비판적 의견):
     - 무작위 150 에서 새 종류 0 이면, 함수 비율 p 인 결함 종류를 놓칠 확률은 (1−p)^150 이다. p = 2% 면 약 5%, p = 1% 면 약 22% 다.
     - 그러니 "새 결함 0" 이 보장하는 것은 대략 비율 2% 이상인 종류뿐이다. 더 드문 꼴은 정적 조사로 고른 100(모양 덮기)이 맡아야 한다.
     - 그래서 모양 덮기 100 의 선정 근거(모양별 모집단 수와 덮은 수)를 기록에 남기는 것이 중요하다.
   - 하네스 실행 불가(H 실패) 함수는 baseline 비교에서 빠진다. 전수에서 그 비율(파일럿 10%)과 모양별 분포를 따로 보고해야 한다. 빠진 함수가 특정 모양(팩토리 배포 등)에 몰리면 표본 편향이 되기 때문이다.
5. 상태: 기록 항목(의견). 결정은 사용자 몫이다. 지금 순서(d2-b.3 → 기준 실행 100 → 주입 25×3)는 그대로다.

## B-2026-12-12-46 — 사용자 결정 기록: 튜닝 묶음·멈출 기준·하네스 판 고정 규칙

1. 무엇을: 파일 수정 없음. 결정을 기록한다. 출처: 사용자 결정 2026-12-12, 검증 세션 전달("멈출 기준은 한묶음만 보지 말고 적어도 세 묶음 연속으로 한번 볼까? 나머지는 제안한대로").
2. 결정 내용(baseline 몫):
   - 정적 조사는 구현 세션이 d2-b.3 생성 뒤에 한다. baseline 이 제안한 하네스 쪽 모양 11 개(B-45)가 목록에 들어갔다.
   - 튜닝 묶음은 각 약 150 이다. 모양별로 3 개까지 채우고(파일당 최대 2, 고정 시드) 나머지는 무작위다. 묶음마다 생성 → 검증 → baseline 기준 실행 → 도구별 주입을 한다.
   - 멈출 기준: 새 결함 종류 0 인 묶음이 세 묶음 연속이어야 한다. baseline 조건은 (i) 새 H 실패 종류 0, (ii) 새 주입 불가·다름 종류 0, (iii) 설명 안 된 outcome ≠ same 0 이다. 아는 종류의 재발은 비율로 따로 보고한다.
   - **하네스 판 고정 규칙**: 결함을 고치면 연속 횟수가 0 으로 돌아간다. 세 묶음 동안 하네스도 바뀌지 않아야 한다. 하네스 판이 바뀔 때마다 이 로그에 판(`harness_version`)과 이유를 남긴다.
   - 기준을 통과하면 생성기·하네스를 함께 고정한다. 그 뒤 미리 고정한 무작위 100 이상 확인 묶음을 같은 깊이로 돌린다. 논문에는 확인 묶음 수치를 따로 내고, 전수는 "튜닝 포함" 으로 적는다. H 실패 함수의 모양별 분포를 함께 보고한다.
   - 보류: 배포자 EnvMock 사칭 배포는 정적 조사로 규모를 본 뒤 정한다.
3. baseline 쪽 할 일과 주의:
   - 섭동 추적 상한 K(`PERTURB_TRACES_MAX`, 잠정 48)는 d2-b.3 기준 실행의 실측으로 정한다. 튜닝 묶음 1 을 시작하기 전에 확정한다. 확정 뒤에 바꾸면 하네스 판 변경이다.
   - 하네스 판을 바꾸는 경우: 하네스 6 파일(`case_v2.py`·`exec_record.py`·`run_exec_v2.py`·`common.py`·`inject_v2.py`·`run_inject_v2.py`)의 내용이 바뀌는 경우다. 결과 기록의 `harness_version` 으로 판을 가른다. `run_exec_v2` 가 기록하는 판은 앞의 4 파일이고, `run_inject_v2` 는 6 파일 모두를 기록한다.
4. 상태: 기록 항목. 지금 순서는 그대로다(d2-b.3 → 검증 → 기준 실행 100 → 주입 25×3).

## B-2026-12-12-47 — 연속 판단의 "하네스 판" 에 외부 도구 판 포함(검증 세션 덧붙임)

1. 무엇을(코드, 실행 없음): `run_inject_v2.py` meta 에 외부 도구 판을 더했다.
   - `node`(`node --version`)를 더했다. `hardhat`(node_modules package.json 판)은 이미 있었다.
   - `w1_solc` = {version 0.8.38, 바이너리 sha256 앞 12 자리 3fb6699791d7}.
   - `forge_std` = {package.json 판 1.16.2, Test·Vm·console.sol 해시를 묶은 앞 12 자리 fab091741958}. forge-std 는 저장소 안 사본이라 git 판이 없다.
   - forge·anvil 판은 `run_exec_v2`·`run_inject_v2` meta 에 이미 있다.
2. 왜: 검증 세션 덧붙임(B-46 수신 확인). 도구 판이 바뀌어도 결과가 바뀔 수 있으므로 같은 규칙으로 본다. 바뀌면 연속 횟수는 0 이다.
3. 연속 판단에 쓰는 판의 정의: 하네스 파일 해시(`harness_version`)와 외부 도구 판(forge·anvil·Hardhat·node·W1 solc·forge-std)을 함께 본다. 대상 컨트랙트의 solc 는 타깃마다 evaluation/solc 의 고정 바이너리라 판에서 뺀다.
4. 상태: 기록 항목. 이 수정으로 `run_inject_v2.py` 해시가 바뀐다. 아직 실행 전이라 연속 횟수에는 영향이 없다.

## B-2026-12-12-48 — 정적 전수 조사(AST) 코드 + 파일럿 빌드로 판정·실행 대조 맞추기(forge 실행 없음)

1. 무엇을:
   - 사용자 결정(2026-12-12, 검증 세션 전달): 정적 전수 조사는 baseline 이 하고 검증 세션이 검증한다.
   - 모양 목록 원문: `evaluation/reviews/VERIFY_R-2026-12-12-04.md`(A1–A37, 구현 세션 4 포함, baseline 11 은 C 절)와 `evaluation/Dataset/SHAPE_DEFINITIONS_GENERATOR.md`(M1–M10 정식 정의. M 이 있는 A 줄은 M 을 따른다).
   - 새 파일 `evaluation/baselines/survey/shape_survey.py`(sha256 9bcbcfda2dce):
     - `build`: 타깃마다 `work/<tid>/survey/` 에 forge 빌드. case_v2 와 같은 규칙이고 ast·build_info 를 켠다. **아직 실행하지 않았다.**
     - `scan`: out/ artifact AST 를 읽어 함수별 표지를 낸다.
     - `compare`: 표지와 하네스 실행 사실을 대조한다.
     - baseline 11 표지는 B1–B11 이다. 하네스 대조를 위해 B4b_library 를 더했다.
   - 새 파일 `shapes_a.py`(da7703c320ac): A1–A37, 공통 정의(검사·진리 쪽·원자, "결과를 쓴다"), 폐포 깊이를 다룬다.
   - 독립성: 생성기 코드(gen_cases·ast_conds·base_point·make_cases)는 가져다 쓰지 않는다. 함수 찾기는 definition_id 의 원본 경로 → norm_sources 타깃·상대경로와 src start:len 이다. 파일럿 100/100 이 맞았다.
   - 폐포: 대상 함수 + modifier + 내부·라이브러리 internal·기반 이름·super 호출이다. 가상 함수는 대상 컨트랙트 선형화로 푼다. 깊이 제한은 두지 않고, 표지마다 최소 깊이와 함수마다 폐포 최대 깊이를 남긴다. 파일럿 빌드 995 함수의 폐포 최대 깊이 분포: 0:264, 1:337, 2:179, 3:122, 4:36, 5:37, 6:20.
   - 실행(파일 읽기만, forge·anvil 없음):
     - `scan --source exec_v2 --out pilot_exec_v2_all`. 파일럿 기준 실행이 남긴 75 타깃 빌드(ast 켬)에 든 선정 함수 995 개다. 나머지 340 타깃은 빌드가 없어 전수 빌드 뒤에 한다.
     - `compare --scan pilot_exec_v2_all --exec pilot_v2_b2_wo_merge --cases cases_b(d2-b.2)` 의 결과는 `survey/results/compare_pilot_exec_v2_all__pilot_v2_b2_wo_merge.json` 이다.
2. 왜: 사용자 결정. 실행 순서(d2-b.3 생성 중)상 forge 빌드는 뒤로 미루고, 이미 있는 빌드로 판정을 먼저 맞춘다(검증 세션 동의).
3. 검증 가능한 주장(파일럿 99 함수, d2-b.2 실행 사실):
   - (a) 생성자 외부 호출·가드(B1|B2) ↔ H2 ctor_revert: 맞음 9, 놓침 0, 헛짚음 5. ctor_revert 9 를 모두 잡는다. 헛짚음 5 는 생성자가 외부를 불러도 배포가 된 경우다.
   - (b) abstract·library·internal·private(B4|B4b|B5) ↔ 하네스 사용: 맞음 41, 놓침 0, 헛짚음 0.
   - (c) B4 ↔ H1 abstract_unimplemented: 맞음 1, 헛짚음 8. abstract 대부분은 상속 하네스로 실행된다. 실패는 구현 없는 함수가 경로에 있을 때뿐이다.
   - (d) B6 ↔ storage 참조 행: 4/0/2. B7c ↔ 라이브러리 링크: 4/1/0 이고, 놓침 BorrowLogic 은 library 자신이 아니라 호출 하네스가 링크를 요구한다. B8 ↔ immutable 패치: 5/0/0.
   - (e) 가드 표지(A16|A17|A18|A19) ↔ 입구 실패: 맞음 9, 놓침 3, 헛짚음 24.
     - 놓침 3 은 B-38 의 펼치기 무관 3 과 같다(Address.sendValue 잔고, SushiToken 서명, AgriUTToken 합 비교).
     - 헛짚음은 가드가 있어도 B0 가 통과한 경우다. 가드가 있다는 것이 곧 실패는 아니다.
   - (f) A11(Yul 해석 불가 근사, 엔진 필요) ↔ 케이스 unsupported yul(엔진 판정): 맞음 11, 놓침 0, 헛짚음 3(Payment.approve, History._clear, Consideration.fulfillAdvancedOrder). 근사는 상위 집합이다. Payment·Consideration 은 d2-b.3 에서 unsupported 가 될 예정이다.
   - (g) A30 ↔ unsupported library_storage_param: 6/0/0.
   - (h) A9|A10(value 전송·잔고 읽기) ↔ revert 문장이 ETH 전송·잔고: 맞음 3, 놓침 1, 헛짚음 5. 놓침 ConsiderationInternal._transfer 는 Yul `call` 로 value 를 보낸다. M7 정의(Solidity 꼴)에 Yul call value 가 없다 — 정의에 더할지 묻는다.
   - (i) 비교하지 못한 것:
     - B10·B11·A12–A14 ↔ trace opcode 는 실행 기록에 opcode 집계가 없다(하네스 기록 추가가 필요하고, 판 변경이 된다).
     - B9 은 기준 실행이 코드 크기 한도를 끄므로 실패로 드러나지 않는다.
4. 알려 둘 한계:
   - A28(M2)의 "풀 수 있음" 은 엔진 entryKey 가 먼저 풀 수 있어 AST 로는 과소 집계일 수 있다.
   - A11·A29·A31 은 [엔진 필요] AST 근사다(표지에 engine_needed).
   - A29 는 "같은 본문에서 그 이름에 대한 쓰기가 접근보다 앞" 으로 근사해 넓다.
   - A33 은 상태변수 단위(경로 단위 아님)다.
5. 상태: 검증 대기. 판정 구현은 구현 세션 검토가 필요하다(검증 세션 경유). 전수 빌드(415 타깃 × 약 2 s)는 d2-b.3 생성 뒤 알리고 실행한다.

## B-2026-12-12-49 — 검증 회신 반영(VERIFY_B-2026-12-12-48) + opcode 집계(사용자 결정, 하네스 판 변경) — 코드만

1. 번호별 상태(B-48): 함수 찾기와 audit_completeness 와 겹치는 모양(A1·A2·A3·A8·A10·Yul 유무·gasleft·A34·A36)은 함수 단위로 모두 같다는 확인을 받았다. 지적 셋은 아래처럼 고쳤다.
   - (가) A15 가 좁았다(ecrecover 결과를 지역 변수로 받아 비교하는 꼴을 놓침). 이제 지역 값(선언 또는 대입)을 한 단계 따라간다. sub 는 `:via_local` 이다. 파일럿 빌드 995 에서 A15 는 4 → 28 이고, 파일럿 덮음 0 → 2(SushiToken.delegateBySig·Consideration 계열)다.
   - (나) 분모: 쌍마다 `denominator`·`denominator_rule`·`denominator_why`·`excluded`(·sample)를 남긴다.
     - 규칙은 셋이다. all = 케이스 판정 대조와 빌드 사실, h1_ok = 배포 사실, h_all_ok = 실행 사실.
     - A11 ↔ yul 은 all 99 로 세서 12/0/3 이다.
     - B1|B2 ↔ ctor_revert 는 h1_ok 98 이다. 빠진 1 은 CToken.seizeInternal(H1 abstract_unimplemented, 배포 단계에 가지 않음)이다.
     - 입구 가드 쌍의 "헛짚음" 이름표는 "가드 있음·통과(기준점이 맞힘)" 다.
   - (다) ⑷ 코드 크기 한도: `run_inject_v2` meta `code_size_limit` 에 기준(anvil --disable-code-size-limit), W1(vm.etch 라 배포 한도 검사 없음), W2(anvil --disable-code-size-limit), W3b(allowUnlimitedContractSize, hardhat_setCode)를 적는다.
2. opcode 집계(사용자 결정 2026-12-12, 검증 세션 전달 "응 opcode 집계 넣도록 baseline에 요청해줘"):
   - `exec_record.analyze_trace` 가 기록에 `opcodes` = {target, mock, other} → {opcode: 실행 횟수} 를 넣는다.
     - 묶음은 실행 중인 코드 주소로 정한다. target = 대상 주소 코드(상속·호출 하네스면 하네스 컨트랙트), mock = 하네스가 놓은 mock, other = 라이브러리 DELEGATECALL·다른 실제 코드·CREATE 중 코드다.
     - CALL·CALLCODE 는 value ≠ 0 인 것을 `CALL_value`·`CALLCODE_value` 로 따로 센다.
     - 섭동 추적도 같은 함수를 지나지만, 기록에는 원 실행 집계만 남는다(섭동 결과는 비교 필드만 쓴다).
   - **하네스 판 변경**: `exec_record.py`(sha256 앞 12 자리 1ae8c5b30077)다. K(섭동 추적 상한) 확정과 함께 튜닝 묶음 1 전에 바꾸는 것이라 연속 횟수에는 영향이 없다. d2-b.3 기준 실행(100)이 이 판으로 돈다. K 를 실측으로 바꾸면 그때 한 번 더 판이 바뀐다(그것도 튜닝 묶음 1 전).
   - 대조 쌍을 넷 더했다(`shape_survey.py` 1489e665e70a). 이름표는 "있으나 실행 안 됨" 이다(정적 표지는 폐포 안 있음, 실행은 경로).
     - B10|A12|A13|A14 ↔ 환경 opcode(대상 코드).
     - A1|A2|A3|A8|B11|A9 ↔ 외부 호출 opcode.
     - A9 ↔ value 있는 호출.
     - A35 ↔ CREATE·CREATE2.
     - 환경 쌍에서는 컴파일러가 스스로 내는 GAS·EXTCODESIZE·RETURNDATASIZE 를 뺐다. 고수준 외부 호출마다 나오기 때문이다. 집계 자체에는 남는다.
     - opcode 가 없는 옛 기록(d2-b.2)에서는 이 쌍을 "건너뜀" 으로 표시한다.
3. 상태: 검증 대기(코드 판독). 실행은 d2-b.3 검증 뒤 순서대로다(기준 실행 100 → 주입 25×3 → 전수 AST 빌드·scan).

## B-2026-12-12-50 — 검증 회신 반영: B-49 (VERIFY_B-2026-12-12-48 §5)

1. 번호별 상태: B-49 검증됨. 확인된 것은 A15 via_local, 분모 규칙, B1|B2 의 빠진 1, A11 99 기준 12/0/3, code_size_limit 기록, opcode 집계(프레임 코드 주소 묶음, CALL·CALLCODE value = st[-3]), 판 1ae8c5b30077 로 d2-b.3 기준 실행을 돌리는 순서다.
2. 무엇을: `shape_survey.compare` 결과의 `not_compared` 에 한계를 적었다. 환경 opcode 쌍에서 GAS·EXTCODESIZE·RETURNDATASIZE 를 뺐으므로, A13 의 Yul gas()·extcodesize·returndatasize sub 는 opcode 로 확인되지 않는다("확인 불가 sub"). opcode 쌍은 B-49 판 이후 기록에서만 센다는 것도 적었다. 하네스 파일이 아니라 판 변경은 없다.
3. 상태: 기록 항목. Yul call value(M7)는 구현 세션 답을 기다린다.

## B-2026-12-12-51 — 사용자 결정 기록: ETH 송금 함수 = unsupported(eth_transfer), A9 에 Yul call value 추가

1. 결정(사용자 2026-12-12, 검증 세션 전달 "응 ETH 송금 함수는 unsupported로 바꾸고 두 세션에 전달해줘"): ETH 송금 함수는 unsupported(사유 `eth_transfer`)다. C8(partial `value_transfer_balance`)을 대체한다. 이번 논문에서는 ETH 송금·수신을 모델링하지 않고 한계로 적는다.
2. 무엇을(조사 코드, 하네스 판 변경 아님): `survey/shapes_a.py`(sha256 77b9c4f89f67)의 A9 에 sub `yul_call` 을 더했다. Yul `call`·`callcode` 의 셋째 인자(value)가 상수 0 리터럴이 아니면 해당한다. 구현 세션 M7 갱신과 같은 정의다. selfdestruct 는 A9 에 그대로 있다.
   - 파일럿 빌드 995 함수에서 A9 모집단은 53 → 67 이다(transfer 5, call_option_value 48, yul_call 14). 파일럿 덮음은 9 → 11 이다.
   - 실행 대조 A9|A10 ↔ ETH 전송·잔고 revert(파일럿 d2-b.2, 분모 89): 맞음 4, 놓침 0, 헛짚음 6. 예전 놓침 ConsiderationInternal._transfer 가 이제 잡힌다.
   - 전수 조사에서 A9 모집단 수를 따로 보고한다. 이 수가 논문 한계("ETH 송금 미모델링")의 규모다.
3. baseline 판단(결정 2 "하네스가 이 함수들을 계속 돌릴지"): 계속 돌린다. 집계에서는 케이스 `unsupported_reason == "eth_transfer"` 로 구분한다. 이유는 셋이다.
   - (가) 비용이 작다. 묶음 실행에 그대로 들어 있고 따로 빼는 코드가 필요 없다.
   - (나) baseline 단독 지표(실행 가능성·H 실패 분포·주입 가능성)는 IQDebug 비교와 무관하게 전체 표본에서 낸다.
   - (다) 한계 서술의 근거가 된다. 이 함수들이 구체 실행에서 실제로 어떻게 끝나는지(잔고 0 송금 실패 등)를 사실로 보여 줄 수 있다.
   - IQDebug 비교 집계(같은 입력 대조·성공률)에서는 뺀다.
4. 그대로인 것: 대상 잔고 주입(C7, `context["address(this).balance"]`)은 입력 모델이다. 잔고를 읽되 ETH 를 보내지 않는 함수는 비교에 남는다.
5. 상태: 기록 항목. d2-b.3 은 이 규칙으로 다시 생성될 수 있으므로 기준 실행은 검증 세션의 d2-b.3 검증 알림 뒤에 한다.

## B-2026-12-12-52 — 검증 회신 반영: B-51

1. 번호별 상태: B-51 검증됨. 검증 세션이 결과 파일로 다시 셌고 기록과 같았다: A9 67(transfer 5, call_option_value 48, yul_call 14), 파일럿 덮음 11. 새로 덮인 2 는 ConsiderationInternal._transfer, Consideration.fulfillAdvancedOrder 다.
2. eth_transfer 함수를 하네스로 계속 돌리고 집계에서 unsupported_reason 으로 나누는 방식에 검증 세션도 동의했다.
3. 상태: 기록 항목. d2-b.3 검증 알림 뒤에 기준 실행을 한다.

## B-2026-12-12-53 — 구현 세션 검토 반영: shapes_a.py 판정 고침(코드만, 정숙 중 재실행 없음)

1. 무엇을(`survey/shapes_a.py`, 77b9c4f89f67 → **fbea7cdf16f2**; 조사 코드라 하네스 판 변경은 아니다):
   - (a) 결함 M5 arity: 조건을 `(op == "==") == truth` 로 고쳤다. `if (a.length != b.length) revert()`(통과 쪽에서 같음)도 센다. 생성기와 같다.
   - (b) M7 갱신(DECISIONS 27-46):
     - 0 값 제외: `.transfer(0)`·`.send(0)`·`{value: 0}`(리터럴·0 상수)는 대상이 아니다.
     - value 식이 둘러싼 함수의 파라미터이고, 폐포 안 그 함수를 부르는 모든 지점의 해당 인자가 0 이면 대상이 아니다. using-for 호출은 인자 한 칸을 민다. 예: Payment.approve → functionCallWithValue(…, 0).
     - 호출 지점이 없는 파라미터(대상 함수 자신)는 0 이 아니라고 본다.
     - Yul value 는 리터럴 0 만 뺀다(그대로).
     - sub 이름은 정의대로다: call_value(주소 수신자 `.call{value}`), opt_value(고수준 `f{value}`), transfer, send, yul_call, selfdestruct.
     - `new C{value}` 는 뺀다. 정의상 대상 밖이고 사용자 확인 중이다. 검증 세션 grep 으로는 0 건이다.
   - (c) 작은 것:
     - M1 `_straight` 는 마지막이 `return 식;` 이어야 한다(식 없는 return 은 직선 아님).
     - M2 A28: 뿌리(초기화식이 읽는 이름)나 지역 변수 자신을 접근 전에 같은 본문에서 쓰면 unresolvable 로 둔다. A29 와 같은 쓰기 목록을 쓴다.
     - M4 A20: 통과 쪽에서 요구하는 최소 길이가 8 을 넘으면 sub `want_len_gt8` 을 붙인다. 계산은 ==·>= → c, > → c+1 이고, 진리 쪽과 좌우를 반영한다. dynamic_array 에만 붙인다.
     - M10 A23: Yul `eq/lt/gt/slt/sgt` 의 인자에 `callvalue()` 가 있으면 sub `yul_callvalue_check` 를 붙인다.
   - 나머지 M1(펼침 대상)·M3·M6·M8·M9 는 구현 세션이 정의와 맞는다고 판단했다. 고치지 않았다.
2. 왜: 구현 세션 검토 결과(검증 세션 전달). 정숙 요청(d2-b.3 생성 시간 재측정)에 따라 코드만 고치고 py_compile 만 했다. scan·compare 재실행과 전수 빌드는 정숙 해제 뒤에 한다.
3. 상태: 검증 대기(코드 판독). 파일럿 빌드 scan 수치(A9 67 등)는 이 수정 뒤 바뀔 수 있다. 0 값 송금 제외로 A9 가 줄 수 있다. 재실행 뒤 다시 보고한다.

## B-2026-12-12-54 — 검증 회신 반영: B-53 (VERIFY_B-2026-12-12-48 §6), M7 0 값 추적을 끝까지(코드만)

1. 번호별 상태: B-53 검증됨(코드 판독). 확인된 것은 M5, M7 송금 판정·sub 이름·`new C{value}` 제외, M1 `return 식;`, A28 먼저 쓰임, A20 want_len_gt8, A23 yul_callvalue_check 다.
2. 지적 반영(보고에 적는 대신 고쳤다): `_zero_value` 는 파라미터를 한 단계만 따라가서, 0 이 두 단계 이상 파라미터로 넘어오면 송금으로 셌다(생성기보다 과대). 이제 호출 지점의 인자가 다시 호출자의 파라미터면 끝까지 따라간다(생성기의 경로별 치환과 같은 결과). 되부름 고리는 (함수, 파라미터) 방문 집합으로 끊고, 고리 안 값은 0 이 아니라고 본다. 호출 지점은 (인자, using-for 이동, 호출자 노드)로 남긴다.
   - `survey/shapes_a.py` fbea7cdf16f2 → **95dfe8f16284**. 조사 코드라 하네스 판 변경은 아니다.
3. 남은 차이: `new C{value}` 포함 여부는 사용자 확인 중이다(데이터셋 0 건).
4. 상태: 검증 대기(코드 판독). 정숙 중이라 py_compile 만 했다. scan·compare 재실행은 정숙 해제 뒤에 한다.

## B-2026-12-12-55 — 검증 회신 반영: B-54 (VERIFY_B-2026-12-12-48 §7)

1. 번호별 상태: B-54 검증됨(코드 판독). 재귀로 거슬러 오르기, 경로별 방문 집합, 고리 = 0 아님, 호출 지점 없는 파라미터 = 0 아님은 생성기의 경로별 치환과 같은 결과를 내는 구조다. §6 차이는 풀렸다.
2. 남는 차이: 폐포 깊이다. 조사는 제한이 없고, 생성기는 비교·읽기 깊이 3, 외부 호출 깊이 6 이다. 수치 대조에서 갈리면 이것을 원인 후보로 적는다. 표지마다 최소 깊이가 남으므로 깊이 ≤ 3·≤ 6 으로 잘라 다시 셀 수 있다.
3. 상태: 기록 항목. 재실행·수치 검증은 정숙 해제 뒤에 한다.

## B-2026-12-12-56 — 사용자 결정 기록: 시간 초과 = 그 도구의 실패(빼지 않음), EXPERIMENT_PLAN §E 문구, 정숙 연장

1. 무엇을:
   - 정숙 연장을 받았다. 구현 세션이 ve.merge 해석 시간(케이스 입력 넣고 약 293 초, 생성 상한 300 초)을 진단하는 동안 엔진·하네스·forge·anvil·Hardhat·대량 AST 작업을 계속 멈춘다. d2-b.3 생성은 진단 뒤로 밀렸다. 해제는 검증 세션이 알린다.
   - 사용자 결정(검증 세션 전달, 원문 "빼면 안되긴 해."): IQDebug 가 시간 상한을 넘은 함수는 비교에서 빼지 않고 IQDebug 실패로 센다.
   - `evaluation/baselines/EXPERIMENT_PLAN.md` §E "실패" 항목 아래에 세 줄을 덧붙였다. 원래 문장은 그대로 두었다.
     - 상한을 넘은 함수는 그 도구의 실패로 센다(IQDebug 포함). 성공률에 시간 초과 수를 실패 사유 하나로 따로 적는다.
     - 시간 비교(쌍체 비율)는 공통 성공 집합 위에서만 한다. 그 집합 밖으로 나간 함수 수와 도구별 시간 초과 수를 같은 자리에 적는다.
     - 시간 분포 요약에는 시간 초과를 "상한 이상" 오른쪽 검열값으로 남긴다. 꼬리 지표는 미정(사용자 논의 중).
2. 왜: 검증 세션이 문구를 분명히 해 달라고 요청했다. "공통 성공 집합에서만 시간 비교" 만 남으면 IQDebug 시간 초과가 보고에서 사라질 수 있다.
3. 이 세션의 판단(사용자 확인 필요, 문서에는 아직 넣지 않음):
   - (a) 생성 시간 초과와 baseline 의 관계: 케이스 입력은 생성기가 엔진으로 만든다. 생성 단계에서 시간 초과가 나면 그 함수에는 케이스가 없다. 그러면 baseline 도 같은 입력으로 돌릴 수 없다. 이 함수의 baseline 칸을 무엇으로 둘지 정해야 한다. 이 세션의 제안은 "입력 없음(IQDebug 생성 실패)" 이라는 별도 상태다. baseline 실패로도 성공으로도 세지 않는다. 성공률 분모에는 넣고, 사유별 줄에서 보이게 한다.
   - (b) 상한 값의 비대칭: §E 의 baseline 케이스 타임아웃은 120 초(S1 에서 재조정)다. IQDebug 생성 상한은 300 초다. "상한 이상" 검열값을 도구끼리 견주려면 상한이 같거나, 다르면 그 차이를 표에 밝혀야 한다. 이 세션의 제안은 두 쪽을 같은 값으로 맞추는 것이다. 값은 K 보정(≈490 초 이하)과 함께 정한다. 다만 IQDebug 의 300 초가 "생성" 상한인지 "해석" 상한인지 구분이 필요하다. 생성 상한이면 실험 측정의 상한과는 다른 것이다.
4. 검증 가능한 주장: §E 의 기존 문장 "타임아웃은 검열 자료로 취급한다. 공통 성공 집합을 명시한다." 는 바뀌지 않았다. 덧붙인 세 줄은 그 아래 들여쓴 목록이다. 코드·하네스 변경은 없다.
5. 상태: 검증 대기(문서 판독). 3(a)(b) 는 사용자 결정 대기.

## B-2026-12-12-57 — 검증 회신 반영: B-56 (VERIFY_B-2026-12-12-56), 사용자 결정 기록: 꼬리 지표·지표 넓게 모으기

1. 번호별 상태: B-56 의 1·2·4–6 성립. 3 에는 권고가 하나 있었다. 첫째 줄의 출처 괄호가 "모든 도구" 규칙 전체에 붙어 있었다. 권고대로 범위를 나눠 고쳤다: "(IQDebug: 사용자 결정 … B-56. 다른 도구: 기존 `F_TIMEOUT`(B.1)과 같다)".
2. 사용자 결정(검증 세션 전달, 원문 "응. 그러고 논문에는 필요한 지표만 쓸게 어지간한거는 취합해달라 해줘"):
   - 꼬리 지표 네 가지를 §E 통계에 넣었다: 최댓값, p90, 60 초 초과 함수 수, 시간 초과 수. 평균은 보조 값이다.
   - 측정 쪽은 지표를 넓게 모은다. §E 통계 아래에 모을 목록을 적었다.
     - 반복 원시값 전부(warm-up 표지 포함), B.2 구간별 원시값.
     - 분포 요약: 중앙값, Q1·Q3·사분위 범위, 평균, 표준편차, 최솟값·최댓값, p90·p95·p99. 함수 대표값 위의 요약과 반복 사이 흩어짐(사분위 범위·변동계수)을 따로 낸다.
     - 10·30·60 초 초과 수와 시간 초과 수를 도구별·프로젝트별로 낸다.
     - 단계별 시간: 준비, 첫 실행, 재관찰(B.3).
     - 감도 분석 (i) 공통 성공 집합 쌍체 비율, (ii) 시간 초과를 상한값으로 넣은 쌍체 비율. (ii) 는 실제 시간이 상한 이상이므로 시간 초과가 난 도구에 유리한 쪽 추정이라고 적었다.
     - cold·warm 따로, micro·macro 따로.
   - 검증 세션 예시 목록에 이 세션이 더한 것: 표준편차, p99, 10·30 초 문턱, 반복 사이 흩어짐, 프로젝트별 계수, cold·warm 구분. 검열값에 분위수가 걸리면 "상한 이상" 으로 적는다는 문장도 더했다. 앞 판의 "꼬리 지표는 미정" 문장은 지웠다.
3. 검증 세션 확인 요청에 대한 답(측정 상한과 K 를 묶은 이유): 묶을 이유가 없다. 이 세션의 판단 착오였다.
   - K 는 하네스 기준 실행 안의 섭동 확인(케이스 밖 칸이 결과를 바꾸는지)의 trace 예산이다. 490 초는 기준 실행에서 함수 하나의 하네스 시간 상한(생성 상한과 비슷한 자원 한도)이다.
   - 시간 비교의 측정 단위(B.2 `T_cold`·`T_warm`·`T_dbg1`)는 baseline 워크플로로 첫 관찰까지 가는 시간이다. 섭동 실행은 들어가지 않는다.
   - 따라서 측정 상한은 K 와 따로 정한다. 3(b) 의 제안은 "모든 도구에 같은 측정 상한, 결과를 보기 전에 §E 에 기록" 으로 고쳐 둔다. 값은 사용자 결정 대기다.
4. 검증 가능한 주장:
   - §E 의 기존 문장 "타임아웃은 검열 자료로 취급한다. 공통 성공 집합을 명시한다." 는 그대로다.
   - §E 바깥은 바꾸지 않았다. 코드·하네스 변경은 없다.
   - 지표 목록은 계획이다. 현재 하네스(run_exec_v2)는 기준 실행 기록용이고 반복 시간 측정은 아직 구현되지 않았다. 집계 스크립트는 측정 하네스와 함께 만든다.
5. 상태: 검증 대기(문서 판독). 3(a)(b) 는 사용자 결정 대기, §E 에 반영하지 않았다.

## B-2026-12-12-58 — 검증 회신 반영: B-57 (VERIFY_B-2026-12-12-57)

1. 번호별 상태: B-57 주장 1–8 성립.
2. 권고 반영: §E "단계별 시간" 줄 아래에 IQDebug 대응 한 줄을 붙였다(§0.5-4 와 같은 짝). 준비 ↔ 소스 로드·폐포·입력 슬롯, 첫 실행 ↔ 추상해석, 재관찰 ↔ 재평가. 쌍체 비교는 같은 단계끼리 맞물린다.
3. 기존 불일치 기록(고치지 않음): 반복 횟수가 §0.5-7 "기본 5 회" 와 §E "케이스당 10회, 첫 회 warm-up" 으로 다르다. 측정 하네스를 설계할 때 제안 값과 근거를 붙여 검증 세션에 올린다.
4. 검증 가능한 주장: EXPERIMENT_PLAN.md 에 한 줄(604 행)만 더했다. §E 밖과 코드는 바꾸지 않았다.
5. 상태: 검증 대기(문서 판독). 3(a)(b) 는 사용자 결정 대기, 정숙 계속.

## B-2026-12-12-59 — 검증 회신 반영: B-58 (VERIFY_B-2026-12-12-58), 사용자 결정 기록: 반복 횟수·측정 상한 통일

1. 번호별 상태: B-58 의 1–3 성립.
2. 사용자 결정(검증 세션 전달, 원문 "반복 측정 횟수랑 상한은 통일할 필요가 있을 것 같아"). EXPERIMENT_PLAN.md 에 세 줄을 덧붙였다. 기존 문장은 그대로 두었다.
   - §0.5-7 아래(90 행): 반복 횟수는 문서 전체(§0.5-7, §E)에서 하나의 값으로 통일한다. 값은 사용자 결정 대기다. "기본 5 회" 와 §E "10회" 는 값이 정해질 때 함께 고친다.
   - §E 반복 아래(596 행): 반복 횟수는 §0.5-7 과 하나의 값으로 통일한다(값 대기).
   - §E 제한 아래(599 행): 측정 상한은 모든 도구(IQDebug, W1, W2, W3b)에 같은 값으로 통일한다(값 대기). 120 초는 값이 정해질 때 함께 고친다. 결과를 보기 전에 정해 적는다.
3. 반영하지 않은 것(사용자 결정 대기): 반복 횟수 값, 측정 상한 값, 생성 상한을 측정 상한과 같게 할지, "그 안에 끝난 비율" 의 문턱(검증 세션 제안: 주 30 초, 10·60 초 병기).
4. 검증 가능한 주장: 이번에 더한 줄은 90·596·599 행 세 줄이다. 누적 diff 는 +17 −1 이다(−1 은 B-39 §0.3). 코드는 바꾸지 않았다.
5. 상태: 검증 대기(문서 판독). 정숙 계속.

## B-2026-12-12-60 — 검증 회신 반영: B-59 (VERIFY_B-2026-12-12-59), 사용자 결정 기록: 5회+준비 1회, 생성 상한 분리, 측정 범위 원칙

1. 번호별 상태: B-59 의 1–3 성립.
2. 사용자 결정 반영(검증 세션 전달). EXPERIMENT_PLAN.md:
   - (1) 반복 = 5 회 + 준비 1 회. 88 행 "(기본 5 회)" 를 "(5 회 + 준비 1 회. 준비 회는 따로 기록하고 5 회의 중앙값을 쓴다)" 로 고쳤다. 90 행은 값을 적는 문장으로 고쳤다. §E 595 행 "케이스당 10회. 첫 회는 warm-up 으로 분리." 를 "케이스당 5회 + 준비(warm-up) 1회. 준비 회는 따로 기록하고 대표값에 넣지 않는다." 로 고쳤다. 596 행도 값이 정해졌다는 문장으로 고쳤다.
   - (2) 생성 상한은 측정 상한과 따로, 넉넉히 둔다(사용자 원문 "측정 상한 30초 생성 상한은 넉넉히 하자"). §E 제한 아래 601 행에 적었다. 값은 구현 세션이 정해 cases manifest 에 기록한다.
   - (3) 측정 범위 원칙(사용자 원문 "내꺼는 dependency pkl로 만드는 것은 포함 안하고 타깃 함수에 대해 분석하는 시간으로 … 단 다른 도구들과 공평하게"). §E 에 "측정 범위" 항목(597 행)을 새로 두고 원칙 한 줄만 적었다. 도구별 짝(검증 세션 제안: 양쪽 의존성 준비물을 미리 만들어 두고 측정에서 뺌, cold 는 보조 지표)은 사용자 확인 전이라 넣지 않았다.
   - 그대로 둔 것: §E "케이스 타임아웃 120초" 문구(측정 상한 값 확인 중). 357 행 "W2 warm (단일 프로세스 7회 중앙값)" 은 S0 실측 기록이라 반복 규칙과 무관하다.
3. 이 세션의 판단(측정 하네스 설계·사용자 확인 때 다룰 것):
   - (a) 측정 상한 30 초와 꼬리 지표의 충돌: 상한이 30 초면 §E 꼬리 지표 "60 초 초과 함수 수" 와 문턱 계수 "60 초 초과" 는 시간 초과 수와 같아져 정보가 없다. 사용자 답 중 "30초 주 기준, 재는 건 60초" 쪽이면 이 지표들이 살아난다. 상한 값이 정해지면 문턱 목록(10·30·60)을 상한 이하로 맞춰 고친다.
   - (b) 반복 중 일부만 시간 초과인 함수: 대표값이 5 회 중앙값이므로, 5 회 중 3 회 이상이 초과면 대표값은 "상한 이상" 검열값이고 그 도구의 실패로 센다. 2 회 이하면 중앙값이 정의된다. 이 규칙을 측정 하네스 설계 때 제안한다. 준비 회의 시간 초과는 대표값에 넣지 않고 따로 기록한다.
   - (c) 측정 범위 원칙과 B.2 의 짝: §E "cold 는 매회 캐시·산출물 삭제" 와 B.2 `T_warm`(같은 케이스 재실행)은 새 원칙(의존성 준비물은 미리, 타깃·하네스 처리부터 잰다)과 맞지 않는다. 측정 하네스 설계 때 새 시나리오 정의와 함께 고친다. forge·Hardhat 캐시에서 라이브러리 산출물은 두고 타깃·하네스만 다시 컴파일하는 방법도 그때 구체화한다.
4. 검증 가능한 주장: 누적 diff 는 +21 −3 이다(−3 = B-39 §0.3 1 줄, 88 행, 595 행. 90·596 행은 이번 판에서 다시 쓴 덧붙임 줄이다). "10회" 와 "기본 5 회" 문구는 문서에 남아 있지 않다. 코드는 바꾸지 않았다.
5. 상태: 검증 대기(문서 판독). 측정 상한 값·"입력 없음" 상태·도구별 짝은 사용자 결정 대기. 정숙 계속.

## B-2026-12-12-61 — 검증 회신 반영: B-60 (VERIFY_B-2026-12-12-60)

1. 번호별 상태: B-60 의 1–4 성립. 3(b)(c) 의견에 동의를 받았다.
2. 권고 반영: §0.5-7(88 행) "IQDebug · W1 · W2 · W3" 를 "IQDebug · W1 · W2 · W3b" 로 고쳤다(§0.3 의 W3a 제외 결정, B-39). 118·121 행의 "W1·W2·W3" 는 S0 실측 기록이라 그대로 두었다. §0.3-1 의 "이 아래 본문과 부록의 W3a·"W3" 서술은 그 결정 전의 것이다" 문장이 이미 덮는다.
3. 측정 하네스 설계 때 반영할 것으로 기록: 30/60 안이 채택되면 성공 판정(5 회 중앙값 ≤ 30 초)과 검열(측정 창 60 초)을 나눠 적는다.
4. 검증 가능한 주장: 바꾼 것은 88 행의 "W3" → "W3b" 한 단어다. 코드는 바꾸지 않았다.
5. 상태: 검증 대기(문서 판독). 측정 상한 값·도구별 짝·"입력 없음" 상태는 사용자 결정 대기. 정숙 계속.

## B-2026-12-12-62 — 검증 회신 반영: B-61 (VERIFY_B-2026-12-12-61)

1. 번호별 상태: B-61 의 1–4 성립. 88 행 W3b, 118·121 행 유지(§0.3-1 50 행이 덮음), 누적 diff +21 −3.
2. 상태: 기록 항목. 측정 상한 값·도구별 짝·"입력 없음" 상태는 사용자 결정 대기. 정숙 계속.

## B-2026-12-12-63 — 사용자 결정 기록: 측정 상한 30 초 성공 기준 + 60 초 측정 창, 도구별 측정 범위 짝, B.2 `T_tgt`

1. 무엇을(사용자 원문 "나머지는 제안한대로 해주면 될 것 같고", 검증 세션 전달). EXPERIMENT_PLAN.md 를 고쳤다.
   - §E "제한": "케이스 타임아웃 120초 (S1 에서 재조정)" 와 B-59 의 "값 대기" 줄을 지우고 새로 적었다. 모든 도구(IQDebug, W1, W2, W3b)에 같은 값을 쓴다.
     - 성공 기준 30 초: 5 회 중앙값 ≤ 30 초이면 성공, 넘으면 그 도구의 실패(사유 `시간 초과`). 논문 주 기준이다.
     - 측정 창 60 초: 회마다 60 초까지 잰다. 30–60 초는 실제 시간을 남기고, 60 초에 이르면 그 회를 끊고 "60 초 이상" 검열값으로 둔다.
     - 일부 회만 넘는 경우: 성공 판정은 중앙값 ≤ 30 초로만 한다. 검열은 회마다 60 초로 한다. 5 회 중 3 회 이상이 검열값이면 중앙값도 검열값이다. 준비 회는 판정에 넣지 않는다.
     - 생성 상한 줄(B-60)은 그대로 둔다.
   - §E "측정 범위": 도구별 짝을 덧붙였다. 양쪽 모두 의존성 준비물(IQDebug deps pkl, baseline import 라이브러리 컴파일 산출물)은 미리 만들어 두고 뺀다. 준비물 읽기, 타깃 처리(IQDebug 분석·입력 슬롯, baseline 타깃·하네스 컴파일), 배포·상태 주입·실행, 첫 관찰까지를 잰다. cold 는 양쪽 보조 지표다. 구체 캐시 방법은 측정 하네스 설계 때 정해 검증받는다.
   - §E "반복": "cold 는 매회 캐시·산출물 삭제" 를 "보조 지표 `T_cold` 는 매회 캐시·산출물 삭제(의존성 만들기 포함)" 로 고쳤다.
   - B.2 표: 주 지표 `T_tgt` 를 새로 두었다(위 측정 범위). `T_cold`·`T_warm` 은 "보조" 로 표시했다. `T_cold` 에 의존성 만들기 포함을 적었고 `T_warm` 은 "같은 케이스 재실행" 으로 적었다. 표 아래에 `T_tgt` 출처와 캐시 방법 미정 문장을 붙였다.
   - 꼬리 지표: 네 가지는 그대로 두고 측정 창에 맞춘 뜻을 붙였다. "시간 초과 수" = 중앙값 30 초 초과 함수 수이고, "60 초 초과 함수 수" = 중앙값이 검열값인 함수 수다. 최댓값·p90 이 검열에 걸리면 "60 초 이상" 이다.
   - 문턱 계수: 중앙값 기준 10 초 초과, 30 초 초과(= 실패), 60 초 이상(= 검열)으로 정리했다. 그 안에 끝난 비율(10·30·60 초)과 회 단위 검열 수도 더했다.
   - 감도 분석: (i) 공통 성공 집합(양쪽 중앙값 ≤ 30 초), (ii) 30 초를 넘은 함수까지 넣되 30–60 초는 실제 시간, 검열값은 60 초로 대체. (ii) 는 검열이 난 도구에 유리한 쪽 추정이다.
   - 보고 구분: "cold·warm 따로" 를 "`T_tgt`(주)·`T_cold`·`T_warm`(보조) 따로" 로 고쳤다.
   - §E "실패": "시간 상한을 넘은" → "성공 기준(중앙값 30 초)을 넘은" 으로, 분포 줄의 "상한 이상" → 30–60 초는 실제 시간·60 초 이상은 검열값으로 고쳤다.
2. 넣지 않은 것: "케이스를 못 만든 함수 = 입력 없음" 상태. 사용자가 되물어 설명 중이다.
3. 이 세션의 판단(측정 하네스 설계 때 다룰 것):
   - (a) `T_tgt` 의 프로세스 시작 비용이 공평해야 한다. baseline 은 forge·node 프로세스 시작이 매 회 들어간다. IQDebug 도 같은 조건이어야 한다. Python 인터프리터 시작과 엔진 import 를 매 회 넣을지 상주 프로세스로 뺄지를 양쪽 같은 규칙으로 정해야 한다(예: 양쪽 모두 새 프로세스, 또는 양쪽 모두 상주 서버·anvil 노드).
   - (b) 비용 상한: 함수 하나·도구 하나에 최악 6 회 × 60 초 = 6 분이다. 측정 대상 함수 수가 정해지면 최악 총시간을 계산해 일정에 적는다.
4. 검증 가능한 주장: "120" 은 문서에 남지 않았다. "값은 사용자 결정 대기" 문구도 남지 않았다. 코드·하네스 변경은 없다. 누적 diff 는 +33 −6 이다.
5. 상태: 검증 대기(문서 판독). "입력 없음" 상태는 사용자 결정 대기. 정숙 계속.

## B-2026-12-12-64 — 검증 회신 반영: B-63 (VERIFY_B-2026-12-12-63)

1. 번호별 상태: B-63 의 1–6 성립.
2. 문구 권고 반영: §E "실패" 의 "타임아웃은 검열 자료로 취급한다." 를 "60 초 측정 창을 넘은 회는 검열 자료로 취급한다(30–60 초는 실제 시간이 남으므로 검열 자료가 아니다)." 로 고쳤다. B-56·B-57 에서 "그대로 둔다" 고 한 기존 문장이 이번에 처음 바뀐 것이다. 측정 창 결정(B-63) 뒤 "시간 초과"(중앙값 > 30 초 실패)와 검열(회 > 60 초)이 갈라졌기 때문이다.
3. 하네스 과제 (a) 의견 반영: §E 원시값 줄 아래에 "프로세스 시작 구간(인터프리터·CLI 시작, 엔진 import, 노드·서버 기동)도 따로 남겨 두 기준('양쪽 같은 규칙'·'각 도구의 실제 사용 방식')을 모두 계산할 수 있게 한다" 를 적었다. 주 지표 기준은 측정 하네스 설계 때 제안을 붙여 올린다.
   - 이 세션의 예비 판단(제안 때 근거로 다듬는다): 주 지표는 "각 도구의 실제 사용 방식" 쪽이 자연스럽다. IQDebug 는 서버 상주, W1·W3b 는 매번 CLI, W2 는 anvil 상주 + cast CLI 다. 다만 상주 프로세스의 한 번 기동 비용은 보조로 따로 보고한다. 엔진 서버의 deps pkl 로드가 기동 비용에 들어가는지, 호출마다 들어가는지에 따라 측정 범위 원칙(준비물 읽기는 측정에 넣는다)과 맞물리므로 그 경계를 설계 때 확인한다.
4. 검증 가능한 주장: "타임아웃은 검열" 문구는 0 건이다. 바꾼 줄은 §E 615(덧붙임)·622 행이다. 누적 diff 는 +35 −7 이다. 코드는 바꾸지 않았다.
5. 상태: 검증 대기(문서 판독). "입력 없음" 상태는 사용자 결정 대기. 정숙 계속.

## B-2026-12-12-65 — 검증 회신 반영: B-64 (VERIFY_B-2026-12-12-64), 엔진 서버의 deps pkl 읽기 시점 확인(코드 판독만)

1. 번호별 상태: B-64 의 1–3 성립.
2. 확인 요청(세션마다 의존성을 다시 읽는가)에 대한 코드 판독 결과: 다시 읽는다. 세션을 새로 만들 때마다 디스크에서 다시 읽고, 세션 사이 메모리 캐시는 없다.
   - `engine_server.py:116` `_build` 는 호출마다 `EngineSession(_deps_root(r.deps))` 를 새로 만든다. `_session`(127 행)은 같은 키의 세션이 있으면 재사용하고, `/analyze` 쪽은 `_build` 로 항상 새로 만든다.
   - `engine_server.py:88` `_deps_root` 는 첨부 의존성 내용 해시별 빌드 디렉터리를 한 번만 빌드한다(`registry.current_build` 가 성공하면 재빌드 없음). 이것이 "의존성 만들기"(측정에서 뺄 것)에 해당한다.
   - `engine_api.py:4461` `EngineSession.__init__` 는 끝에서 `self._load_deps()`(4494 행)를 부른다. 5353 행 `_load_deps` 는 `Dependencies.main.load_project_deps`(main.py:446)를 거쳐 `registry.load` 를 부른다.
   - `Dependencies/registry.py:502–508` 은 단위마다 `units/<uid>.pkl` 을 `read_bytes()` 로 읽고 `pickle.Unpickler` 로 푼다. 모듈 수준 캐시는 없다. 전역 `_ENGINE_FP`(55 행)는 엔진 지문이라 로드 결과 캐시가 아니다.
   - 4497–4498 행에서 의존성만 올린 세션 사본(`_pristine`)을 만든다. 이 복사도 세션마다 든다.
3. 측정 범위와의 관계(이 세션의 판단):
   - "준비물 읽기는 측정에 넣는다"(§E 측정 범위)에 따르면, IQDebug 의 `T_tgt` 에는 세션 생성 시 deps pkl 읽기·풀기·사본 만들기가 들어간다. 실제 사용 방식(서버 상주, 분석마다 새 세션)과 같은 비용이므로 두 기준이 이 구간에서는 갈리지 않는다.
   - 갈리는 것은 서버 프로세스 기동과 엔진 모듈 import(한 번)뿐이다. 이것은 B-64 의 프로세스 시작 구간으로 따로 남긴다.
   - 남은 확인: 실험에서 IQDebug 를 HTTP 서버로 부를지, 같은 `EngineSession` 을 직접 쓰는 워커(F0 워커 방식)로 부를지 정해야 한다. 어느 쪽이든 세션 생성 = deps 로드는 같지만, HTTP 직렬화 비용이 다르다. 측정 하네스 설계 때 제안에 넣는다.
4. 검증 가능한 주장: 코드 판독만 했고 실행하지 않았다. 파일 변경은 이 로그뿐이다.
5. 상태: 검증 대기(코드 판독). 정숙 계속.

## B-2026-12-12-66 — 검증 회신 반영: B-65 (VERIFY_B-2026-12-12-65)

1. 번호별 상태: B-65 의 1–5 성립. 정정 하나: B-65 2 의 "전역 `_ENGINE_FP`(55 행)" 은 위치가 틀렸다. 변수는 registry.py 67 행이고, 55 행은 `engine_fingerprint()` 정의다. 서술 내용(로드 캐시가 아님)은 그대로다.
2. 의견 반영: §E 원시값 목록의 프로세스 시작 구간 줄 아래에 한 줄을 더했다. "IQDebug 의 HTTP 직렬화 구간(요청·응답 인코딩과 전송)도 따로 남겨 HTTP 서버 경로와 `EngineSession` 직접 워커 경로를 모두 계산할 수 있게 한다. 주 경로는 측정 하네스 설계 때 제안을 붙여 사용자 결정을 받는다."
   - 이 세션의 예비 판단: 주 경로는 HTTP 서버다. 프론트가 실제로 쓰는 경로이고, "각 도구의 실제 사용 방식" 기준과도 맞는다. 제안 때 근거와 함께 올린다.
3. 검증 가능한 주장: EXPERIMENT_PLAN.md 에 한 줄을 더했다. 누적 diff 는 +36 −7 이다. 코드는 바꾸지 않았다.
4. 상태: 검증 대기(문서 판독). 정숙 계속.

## B-2026-12-12-67 — 검증 회신 반영: B-66 (VERIFY_B-2026-12-12-66)

1. 번호별 상태: B-66 의 1–4 성립. 616 행 HTTP 직렬화 구간, HTTP 주 경로 예비 판단은 기록으로만 둠, `_ENGINE_FP` 정정은 덧붙인 항목으로 적힘, 누적 diff +36 −7.
2. 상태: 기록 항목. "입력 없음" 상태는 사용자 결정 대기. 정숙 계속.

## B-2026-12-12-68 — 사용자 결정 기록: "입력 없음" 상태 없음, 생성 상한 도달 케이스는 표시해 쓴다

1. 무엇을(사용자 원문 "케이스는 못만드는건 말이 안되는 것 같아 …", 검증 세션 안에 "응 제안한대로 해줘", 검증 세션 전달). EXPERIMENT_PLAN.md §E 에 적었다.
   - "제한" 의 생성 상한 줄 아래(610 행): 생성 상한에 걸려도 케이스를 버리지 않는다. "상한 도달" 표시를 붙여 그대로 쓰고 두 도구가 같은 입력으로 돈다. 표시가 붙은 케이스 수는 baseline 집계에서 따로 센다. 표시 이름은 구현 세션이 정한다.
   - "실패" 바로 앞(624 행) 새 항목: 케이스 없음 상태는 두지 않는다. B-56 3(a) 의 "입력 없음(IQDebug 생성 실패)" 상태는 쓰지 않는다. 입력 모순은 생성기 결함으로 고친다. 케이스 없는 함수가 나오면 생성기 결함이고 튜닝 묶음 멈춤 규칙의 "새 결함 유형" 으로 센다.
2. 왜: B-56 3(a) 의 제안이 이 결정으로 닫혔다.
3. 이 세션의 판단(표시 이름이 나오면 할 일):
   - (a) 하네스: run_exec_v2 기록과 run_inject_v2 집계에 표시를 그대로 옮겨 적는다. 지금 코드는 케이스의 이 표시를 읽지 않는다. 이름이 정해지면 고친다(하네스 판 변경, 로그에 적음).
   - (b) 튜닝 묶음 조건: 상한 도달 케이스에서 나온 "outcome ≠ same" 이나 H 실패는 조건 (iii) "설명되지 않은 outcome" 으로 바로 세지 않는다. 먼저 표시별로 나눠 보고, 원인이 상한 도달(값이 덜 채워짐)로 설명되면 따로 센다. 이 규칙은 표시가 정해질 때 검증 세션에 제안한다.
   - (c) 묶음 멈춤 규칙은 EXPERIMENT_PLAN 에 아직 적혀 있지 않다(LOG 와 DECISIONS 쪽에 있다). 그래서 이번 줄은 규칙 이름만 가리킨다.
4. 검증 가능한 주장: 바꾼 줄은 610 행(1 줄)과 624–626 행(3 줄)이다. 누적 diff 는 +40 −7 이다. 코드는 바꾸지 않았다.
5. 상태: 검증 대기(문서 판독). 정숙 계속.

## B-2026-12-12-69 — 검증 회신 반영: B-68 (VERIFY_B-2026-12-12-68)

1. 번호별 상태: B-68 의 1–3 성립.
2. 2(a) 반영 계획: "상한 도달" 표시를 하네스(run_exec_v2 기록·run_inject_v2 집계)에 옮기는 수정은 첫 튜닝 묶음 전에 넣는다. 묶음 도중에 넣으면 DECISIONS 27-45 (다) "세 묶음 동안 하네스 불변" 에 걸려 연속 횟수가 0 으로 돌아간다. 표시 이름이 나오기 전에 묶음 1 이 시작되는 일이 없도록, 묶음 1 시작 조건에 "표시 이름 확정 + 하네스 반영" 을 넣는다. K 보정과 같은 판 변경으로 묶는 것이 좋다.
3. 2(b) 정정: B-68 3(b) 의 "상한 도달로 설명되면 따로 센다" 는 받지 않는다. 표시별 분리는 보고용이고, 멈춤 조건 (iii) "설명 안 된 outcome ≠ same" 은 표시와 상관없이 건별 기전 설명을 요구한다. 두 도구가 같은 입력을 받으므로, 표시만으로는 주입 결과 차이나 H 실패가 설명되지 않는다. 동의한다.
4. 3 반영: 멈춤 규칙은 옮겨 적지 않았다. EXPERIMENT_PLAN.md §E 627 행에 "튜닝 묶음·멈춤 규칙·확인 묶음 = DECISIONS 27-45 (정본, 여기에 옮겨 적지 않는다)" 를 적고, 위 3 의 판정 규칙을 같은 줄에 붙였다. DECISIONS 172 행이 27-45 임을 확인했다.
5. 검증 가능한 주장: 바꾼 것은 627 행 한 줄이다. 누적 diff 는 +41 −7 이다. 코드는 바꾸지 않았다.
6. 상태: 검증 대기(문서 판독). 정숙 계속.

## B-2026-12-12-70 — 검증 회신 반영: B-69 (VERIFY_B-2026-12-12-69), 사용자 결정 기록: 묶음 확대 앞 생성 전수 점검, 전수 점검 실행 주체 의견

1. 번호별 상태: B-69 의 1–4 성립.
2. 사용자 결정(검증 세션 전달, 원문 "그렇게 하자"): 순서는 다음과 같다.
   - (1) ve.merge 진단·수정, d2-b.3 생성·검증.
   - (2) baseline 이 정적 조사와 함께 확인 묶음을 뽑아 봉인한다(해시만 공개).
   - (3) 확인 묶음을 뺀 나머지 전체로 생성 전수 점검을 한다.
   - (4) 결함을 고친다.
   - (5) 튜닝 묶음(기준 실행·주입 포함)을 돌리고, 세 묶음 연속 새 결함 0 이면 멈춘다.
   - (6) 고정 후 확인 묶음을 돌린다.
   - 원칙: 고친 뒤에는 실패한 것만 다시 돌리지 않는다. 전체를 다시 생성하고 이전 판과 비교해 바뀐 함수만 다시 검증한다.
   - EXPERIMENT_PLAN.md 627 행의 가리키는 줄이 이 순서도 가리키게 고쳤다. 정본은 구현 세션이 DECISIONS 에 적는다. 번호가 나오면 627 행에 그 번호를 더한다.
3. 검증 세션 제안(3)(전수 점검을 baseline 이 생성기를 고치지 않고 돌림)에 대한 이 세션의 의견: 찬성한다. 조건과 보완이 있다.
   - (a) 실행 가능성: gen_cases.py 에 `--defs`(definition_id 목록 파일)와 `--out`(출력 폴더)이 있다. 그래서 생성기를 고치지 않고 "확인 묶음을 뺀 목록" 으로 돌릴 수 있다. 출력은 baseline 쪽 폴더(예: evaluation/baselines/gen_sweep/<판>/)에 두고 evaluation/Dataset/ 은 건드리지 않는다. 함수당 `--timeout` 기본은 900 초다. 이 값과 생성 상한(B-60)의 관계는 구현 세션이 정한 값을 따른다. 실행마다 생성기 판(코드 해시·manifest generator)과 deps 빌드 지문을 기록한다.
   - (b) 한 번으로 끝나지 않는다: 덧붙인 원칙("고친 뒤 전체 다시 생성, 이전 판과 비교")에 따르면 (4) 이후 재생성도 확인 묶음을 빼고 해야 한다. 그러니 재생성도 매번 baseline 이 돌려야 한다. 아니면 구현 세션이 목록 없이 돌릴 수 있는 장치가 필요하다. 이 세션은 "전수 재생성은 매번 baseline" 을 제안한다. 구현 세션은 결함 함수로 국소 재현만 한다.
   - (c) 이전 판과의 비교: 바뀐 함수 판정(케이스 sha·빈칸 사유·판정 변화)은 baseline 이 만들어 구현 세션에는 변화 목록과 집계만 넘긴다. 변화 목록은 확인 묶음 밖 함수뿐이므로 봉인을 깨지 않는다.
   - (d) 남는 누출: 실패 목록과 튜닝 묶음 목록이 쌓이면 구현 세션은 "확인 묶음이 아닌 함수" 를 점점 많이 안다. 확인 묶음은 무작위로 뽑았고 남은 후보가 많으므로(약 2,500) 실질 위험은 작다. 넘기는 정보는 실패·변화 목록으로 한정한다. 전체 목록, 성공 목록, 총 함수 수의 세부는 넘기지 않는다.
   - (e) 선후 의존: (2) 확인 묶음 봉인은 전체 AST 빌드와 조사가 끝나야 한다. 이것도 정숙 해제 뒤다. 그래서 정숙이 풀리면 이 세션의 순서는 (가) d2-b.3 기준 실행 100 + K 보정, (나) 주입 확인 25×3, (다) 전체 AST 빌드·조사 → 확인 묶음 봉인, (라) 생성 전수 점검이 된다. (가)(나) 를 (라) 뒤로 미룰지는 검증 세션의 조율에 따른다.
   - (f) 부담: 엔진 직렬 규칙 때문에 전수 생성 동안 이 세션과 구현 세션 모두 다른 엔진 작업을 못 한다. 반나절 이상이면 밤에 돌리는 편이 낫다. 시간 추정은 d2-b.3 함수별 시간으로 검증 세션이 낸다고 했다. 이 세션은 추정에 생성 상한 도달 함수의 비율도 함께 보길 권한다. 상한에 걸리는 함수가 총시간을 지배한다.
   - (g) 산출물 형태: 실패 목록의 각 행은 definition_id, 실패 단계, 오류 종류, 로그 위치다. 시간 분포는 함수별 생성·해석 시간과 상한 도달 표시다. 시간 분포 집계는 B-57 §E 지표 목록 형식을 따른다.
4. 검증 가능한 주장: EXPERIMENT_PLAN.md 627 행 한 줄을 고쳤다(줄 수 변화 없음, 누적 diff +41 −7). gen_cases.py 는 읽기만 했다(458–483 행 인자). 코드는 바꾸지 않았다.
5. 상태: 검증 대기(문서 판독). 3 은 의견이며 사용자 결정 대기. 정숙 계속.

## B-2026-12-12-71 — 전수 점검 실행 정보·보고 형식에 대한 의견(검증 세션 확정 전 의견 요청)

1. 받은 것(검증 세션 전달, 구현 세션 동의): 명령은 `PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe evaluation/Dataset/gen_cases.py --boundary --defs <목록> --out <폴더> [--timeout <타깃 상한 초>]` 이다. 함수 상한은 `IQDEBUG_GEN_FUNC_TIMEOUT` 이다. 보고는 실패 함수만 (1)–(5) 로 넘긴다. 상한 표시 이름은 `generation_cap` 이다.
2. 코드 판독(gen_cases.py 545–584, make_cases.py 1371, 읽기만):
   - `summary` 에 `func_timeout_s`·`target_timeout_s`·`evaluate_time_s`(n·max·p50·p90·mean·over_60s·at_or_over_limit)·`generation_cap_cases`·`functions_without_case` 가 있다. crow 의 `generation_cap` 은 engine_check 문자열(522 행)이라 Counter 집계가 된다. 케이스 쪽은 dict 표시(521 행)다.
   - `IQDEBUG_GEN_FUNC_TIMEOUT` 기본은 300 초, `--timeout`(타깃) 기본은 900 초다.
3. 이 세션의 의견:
   - (a) 봉인 범위가 목록 파일보다 넓다. `--defs` 목록(전체 − 확인 묶음)뿐 아니라 출력 폴더의 `manifest.json`(cases·invalid 전체 목록), `_validate/rows.jsonl`·`cases.jsonl` 도 여집합으로 확인 묶음을 드러낸다. 그래서 목록 파일과 출력 폴더 전체를 봉인 위치(evaluation/baselines/sealed/ 아래)에 두고 구현 세션은 읽지 않는다. 같은 저장소라 강제할 수 없으므로 약속이다. 봉인 파일은 sha256 만 LOG 에 적는다. 사용자 커밋에 들어가면 다른 세션이 볼 수 있으니 .gitignore 를 할지 사용자에게 물을 필요가 있다.
   - (b) 상한 값을 명시해 달라. "생성 상한은 넉넉히"(B-60) 인데 함수 기본 300 초, 타깃 기본 900 초다. 전수 점검에 쓸 `IQDEBUG_GEN_FUNC_TIMEOUT` 과 `--timeout` 값을 구현 세션이 정해 주면 명령에 그대로 넣고 summary 로 확인한다. 타깃 상한이 함수 상한 × 함수 수보다 작으면 한 타깃 안 뒤쪽 함수가 타깃 상한에 걸린다. 이때 케이스가 생기는지(`generation_cap`) 아니면 functions_without_case 로 가는지 확인이 필요하다.
   - (c) deps 전제: 실행 직전에 엔진 지문 일치를 확인한다. 어긋나면(StaleBuild) `build_deps.py --jobs 1`(약 7 분)이 필요하다. 이것을 누가 돌릴지 정해 달라. 이 세션이 돌려도 되지만 deps 는 구현 세션 생성물이다.
   - (d) 보고 형식 (1)–(5) 에 동의한다. 덧붙일 것이 셋이다.
     - (6) 실행 메타: 명령 전체, 생성기 판(summary generator·engine_commit), deps 빌드 지문, 상한 값, 시작·끝 시각, 벽시계 총시간.
     - (7) 집계 분포에 "확인 묶음 제외 집합" 표시를 붙인다(검증 세션 덧붙임에 동의).
     - (8) summary 의 `scope` 에는 목록 파일 이름이 들어간다. 이름은 중립적으로 짓는다(예: sweep_defs.txt). summary 의 `functions` 는 함수 수라 확인 묶음 크기가 드러난다. 크기는 공개(≥100)로 보고 그대로 넘긴다.
     - (5) "evaluate 60 초 초과 함수" 에는 성공 함수도 들어간다. 모두 확인 묶음 밖이라 봉인은 안 깨진다. 넘긴다.
   - (e) 부담: 반나절 이상 직렬은 괜찮다. 밤에 돌리기를 권한다. 백그라운드로 돌리고 `.log` 를 남기며, 이 세션이 시작한 프로세스만 멈춘다.
   - (f) 확인 묶음을 뽑는 시점: 27-45 (라) 대로 정적 조사와 함께, 전수 점검 전에 뽑는다. 동의한다. 전제는 전체 AST 빌드와 scan 이다(정숙 해제 뒤). 뽑기 규칙(모집단 = 선정 2,653 함수, 무작위 ≥100, 고정 시드)은 뽑을 때 시드와 목록 sha256 을 LOG 에 적는다.
4. 하네스 2(a): 표시 이름 `generation_cap` 으로 run_exec_v2 기록·run_inject_v2 집계에 옮겨 적는 수정은 묶음 1 시작 전에 K 보정과 함께 넣는다(B-69). 지금은 고치지 않는다.
5. 상태: 의견. 검증 세션 확정 대기. 정숙 계속. 파일 변경은 이 로그뿐이다.

## B-2026-12-12-72 — 검증 회신 반영: B-70 (VERIFY_B-2026-12-12-70), 전수 점검·재생성·비교 = baseline 확정

1. 번호별 상태: B-70 의 1 성립. 2(b)(c)(d)(f)(g) 동의.
2. 정정(B-70 3(a)): "함수당 `--timeout` 기본은 900 초" 는 틀렸다. `--timeout`(기본 900)은 **타깃당** 상한이다(`run_one(r["target"], a.timeout, …)`). 함수당 상한은 `IQDEBUG_GEN_FUNC_TIMEOUT`(기본 300, make_cases.py:1371)이다. 두 값 모두 구현 세션이 정한 생성 상한을 쓴다. B-71 2·3(b) 의 서술은 이미 이 구분대로다.
3. 실행 때 필수 보완(받아들임):
   - `--commit` 에 커밋 해시를 넘긴다(기본 "unknown" 이 케이스 `generator.engine_commit` 에 들어간다).
   - 작업 트리에 미커밋 변경이 많으므로 실행 기록(`<out>.meta.json` 과 첫 줄 `meta:`)에 함께 남긴다: 생성기 파일 sha256(gen_cases.py, make_cases.py, base_point.py, ast_conds.py, storage_paths.py, f0_measure.py), deps 엔진 지문, VERSION 문자열(summary generator).
   - 이 기록은 전수 점검용 감싸개 스크립트(evaluation/baselines/ 아래, 생성기를 고치지 않고 부름)가 남기게 한다. 정숙 중에도 코드 작성은 되므로 미리 써 두고, 실행은 정숙 해제 뒤 순서대로 한다.
4. 비교 산출물(B-70 3(c))에 더한다: completeness·unsupported_reason 이 바뀐 함수 목록, 빈칸 사유가 바뀐 함수 목록을 따로 뽑는다. 검증 세션의 판정 자체 점검용이다.
5. 확정(조율): 전수 점검, 이후 전수 재생성과 이전 판 비교는 baseline 이 맡는다. 구현 세션은 결함 함수 국소 재현만 한다.
6. 순서 확정: (가) d2-b.3 기준 실행 100 + K 보정 → (나) 주입 25×3 → (다) 전체 AST 빌드·조사, 확인 묶음 봉인 → (라) 생성 전수 점검. 엔진 실행과 하네스 실행은 같은 시간에 겹치지 않게 한다(시간 분포 보호).
7. 상태: 기록 항목. B-71 의견은 검증 대기. 정숙 계속.

## B-2026-12-12-73 — 검증 회신 반영: B-71 (VERIFY_B-2026-12-12-71), 전수 점검 감싸개 `sweep/gen_sweep.py` 작성(실행 없음)

1. 번호별 상태: B-71 의견 모두 받아들여졌다.
   - 봉인: 목록 파일과 출력 폴더 전체를 `evaluation/baselines/sealed/` 에 둔다. 구현 세션은 읽지 않는다. 검증 세션도 그 폴더의 함수 목록을 구현 세션에 전하지 않는다. `.gitignore` 여부는 사용자 확인 중이다.
   - 상한 값과 타깃 상한에 걸린 뒤 남은 함수의 처리는 구현 세션에 요청됐다. 참고로 run_one 은 진전이 있으면 남은 함수로 다시 돌고, 진전이 없으면 멈춘다(gen_cases.py:419–).
   - deps(조율 확정): 엔진을 고친 구현 세션이 고친 직후 `build_deps.py --jobs 1` 로 다시 빌드한다. baseline 은 실행 직전에 지문 일치만 확인한다. 어긋나면 돌리지 않고 알린다.
   - 보고 (6)(7)(8) 와 (5) 의 성공 함수 포함, 밤 실행, 확인 묶음 추출 시점, 하네스 반영 시점에 모두 동의를 받았다.
2. 무엇을: `evaluation/baselines/sweep/gen_sweep.py`(새 파일, sha256 5852f71b67dc)를 썼다. 생성기는 고치지 않고 부른다. B-72 의 필수 보완과 B-70 3(c)·B-72 4 의 비교 항목을 담았다.
   - `run --defs --out --commit --func-timeout --target-timeout`:
     - 먼저 모든 `deps/<tid>` 에 `registry.current_build` 를 부른다. StaleBuild 나 읽기 실패가 하나라도 있으면 멈춘다(옛 빌드로 돌리지 않는다).
     - 그다음 `gen_cases.py --boundary --defs --out --commit --timeout` 을 `IQDEBUG_GEN_FUNC_TIMEOUT`·`IQDEBUG_SOLC_DIR`·`PYTHONIOENCODING=utf-8`, `python -u` 로 실행한다.
     - `<out>.meta.json` 과 `<out>.log`(첫 줄 `meta:`)를 남긴다. 담는 것은 명령, env, commit, 상한 두 값, defs sha256·개수, 생성기 6 파일 sha256, VERSION(gen_cases·base_point), deps 엔진 지문, 시작·끝, 벽시계, 종료 코드, "확인 묶음 제외 집합" 표시다.
     - 출력 폴더가 이미 있으면 멈춘다(판마다 새 폴더).
   - `report --out --dst`: 구현 세션에 넘길 보고를 쓴다.
     - (1) manifest summary 전체, (2) stage≠ok 행, (3) engine_check ∈ {engine_error, diagnostic_error, func_timeout, memory_cap, timeout, worker_error}·invalid_reason·criterion_b_violations>0·base_conflicts>0 인 케이스 행(definition_id 를 붙임), (4) 그 케이스 파일 사본, (5) evaluate 60 초 초과 함수의 time_s, (6) 실행 메타, (7) "확인 묶음 제외 집합" 표시를 담는다.
     - 실행 메타에서 argv·command 는 뺀다. 봉인 위치 경로가 드러나지 않게 하려는 것이다. 성공 함수 목록은 쓰지 않는다.
   - `compare --prev --cur --dst`: 케이스별로 비교한다.
     - 내용 해시는 판 정보 `generator` 를 뺀 JSON 해시다.
     - 내용이 바뀐 것, completeness·unsupported_reason 이 바뀐 것, 빈칸(slot, code, by) 이 바뀐 것, valid 여부가 바뀐 것, 새로 생긴 것·없어진 것을 따로 뽑는다.
3. 검증 가능한 주장: py_compile 만 했다. 실행하지 않았다(정숙). deps 지문 확인도 아직 돌리지 않았다. 생성기 파일은 읽기만 했다.
4. 남은 것: 상한 값(구현 세션), sealed 폴더 `.gitignore` 여부(사용자), 확인 묶음 추출(전체 AST 조사 뒤).
5. 상태: 검증 대기(코드 판독). 정숙 계속.

## B-2026-12-12-74 — 검증 회신 반영: B-72·B-73 (VERIFY_B-2026-12-12-72·73), gen_sweep.py 비교·보고 고침(실행 없음)

1. 번호별 상태: B-72 의 1–4 성립. B-73 은 생성기 무수정 호출, deps 전제 확인(registry.py:574 StaleBuild), 기록·report 필드 이름 모두 성립.
2. 전수 점검 전 필수 수정(반영):
   - `_content_sha` 가 실행마다 바뀌는 값을 뺀다. 뺀 것은 `generator`, `generation_cap` 전체, `engine_check.first` 다.
     - `generation_cap` 은 `measured` 만이 아니라 전체를 뺐다. `stage`(어느 단계에서 상한에 걸렸나)도 기계 부하로 바뀔 수 있어서다.
     - `engine_check.first` 는 예외 문구다(gen_cases.py 404·408·410 행, `F.short_exc` = 타입 + 메시지 앞 200 자). 판독상 시각·난수는 없지만, 예외 메시지에 객체 repr(`at 0x…`)이나 임시 경로가 들어갈 수 있다. 그래서 해시에서 빼고 `engine_check_first_changed` 로 따로 낸다. 상태 `status` 는 해시에 남기고 `engine_check_changed` 로도 따로 낸다.
   - `cap_status_changed` 를 따로 뽑는다. 상한 표시 있음/없음과 [kind, stage] 변화이고, 내용 해시가 같아도 본다.
3. 권고 반영:
   - report 의 `evaluate_over_60s` 행에 `evaluate_sum_s`, `evaluate_max_s`, `evaluate_runs` 를 남긴다. 입력 거부가 있으면 evaluate 가 두 번 돌기 때문이다(399–401 행).
   - `_snap` 에서 케이스의 `unsupported_reasons`(겹친 사유 목록, 358 행)도 비교한다. `completeness_or_unsupported_changed` 의 값은 [completeness, unsupported_reason, unsupported_reasons] 이다.
4. 알림 반영: `evaluation/baselines/sealed/` 는 .gitignore 48 행에 들어 있다(사용자 결정 "그렇게 해줘", 검증 세션 추가). `git check-ignore -v` 로 확인했다.
   - `run` 은 이제 `--defs`·`--out` 이 봉인 폴더 안쪽이 아니면 멈춘다. gen_cases 가 `<out>.building`·`<out>.old` 를 출력 폴더 옆에 만들기 때문이다.
5. 검증 가능한 주장: `evaluation/baselines/sweep/gen_sweep.py` 는 5852f71b67dc → **25db5c74c8a1** 이다. py_compile 만 했고 실행하지 않았다(정숙).
6. 상태: 검증 대기(코드 판독). 정숙 계속.

## B-2026-12-12-75 — 검증 회신 반영: B-74 (VERIFY_B-2026-12-12-74)

1. 번호별 상태: B-74 의 1–4 성립. 25db5c74c8a1 판을 실행 전 판독 기준으로 쓸 수 있다는 판정을 받았다.
2. 참고 반영: 상한 도달 여부가 바뀐 케이스는 content_changed 에도 잡힌다(status·입력 거부 빈칸이 실제로 바뀜). 그래서 content_changed 행마다 `cap_status_changed: true/false` 를 붙여 원인을 겹쳐 표시한다. 보고할 때 이 표시로 "상한 변화로 인한 내용 변화" 와 "그 밖의 내용 변화" 를 나눠 적는다.
3. 검증 가능한 주장: `evaluation/baselines/sweep/gen_sweep.py` 는 25db5c74c8a1 → **a738d052121c** 이다. 바뀐 것은 compare 의 content_changed 행에 표시 하나를 더한 것뿐이다. py_compile 만 했다.
4. 상태: 기록 항목(작은 고침이라 첫 실행 뒤 출력 대조 때 함께 검증받는다). 정숙 계속.

## B-2026-12-12-76 — 알림 기록: I-66 검증 완료, 엔진 지문 f4261f34993f, 생성 상한 27-48, gen_sweep 보고 필터에 target_timeout 추가

1. 받은 것(검증 세션 알림):
   - I-66 검증이 끝났다(ve.merge 진단, 엔진 값 버그 D2-44·45, 생성 상한 27-47·48·49). 구현 세션이 곧 d2-b.3 을 생성한다. 정숙은 d2-b.3 검증이 끝날 때까지 계속이다.
   - 엔진 지문은 f4261f34993f 이다(deps 415 재빌드 완료). 전수 점검 때 gen_sweep 의 deps 전제 확인은 그때의 엔진 지문과 맞아야 한다. 그 사이 엔진이 바뀌면 검증 세션이 알린다.
   - 생성 상한(27-48)은 함수 1200 s, 타깃 회차 1800 s, 회차 수 200 이다. gen_cases.py 기본값도 이 값이다. 전수 점검 명령은 `gen_sweep.py run … --func-timeout 1200 --target-timeout 1800` 이다.
   - `generation_cap.kind` 값은 func_timeout·memory_cap·target_timeout·timeout·worker_error 다.
   - 요약 completeness 에서 상한 케이스를 따로 세는 항목이 전수 점검 전에 생성기에 들어간다(검증 세션 요청).
2. 고친 것: gen_sweep.py 의 report 필터 `BAD_ENGINE_CHECK` 에 `target_timeout` 을 더했다. 새 kind 가 빠져 있으면 타깃 회차 상한에 걸린 케이스가 실패 보고에서 빠진다(gen_cases.py 463–466·535 행에서 그 kind 가 생긴다).
   - sha256 a738d052121c → **9da31e3fd67d**. py_compile 만 했다.
3. 하네스 2(a) 메모: run_exec_v2·run_inject_v2 에 `generation_cap` 을 옮길 때 kind 5 가지를 그대로 집계 키로 쓴다(묶음 1 전, K 보정과 함께).
4. 상태: 기록 항목. 순서는 그대로다: (가) 기준 실행 100·K 보정 → (나) 주입 → (다) 전체 AST·봉인 → (라) 전수 점검. 정숙 계속.

## B-2026-12-12-77 — 알림 기록: d2-b.3(3830a3e1…) 결함 하나, 파일럿 재생성 뒤 정숙 해제 예정

1. 받은 것(검증 세션 알림):
   - d2-b.3 검증에서 결함이 하나 나왔다. Payment.approve 가 partial 로 나왔는데 27-41 대로면 unsupported(yul) 다. 원인은 Yul footprint 수집 범위가 B0 경로에 묶여 있는 것이다. 케이스 값은 바뀌지 않고 판정만 바뀐다.
   - 순서: 구현 세션이 고쳐 파일럿을 다시 생성한다 → 검증 세션이 검증한다 → 정숙 해제 → (가) 기준 실행 100 을 그 판으로 시작한다. 기준 실행이 참조할 판 해시를 한 번에 고정하기 위해서다.
   - 그 밖의 d2-b.3 점검은 맞았다.
     - 전역 키(msg.sender·block.*·chainid·msg.value·address(this).balance)는 context·sender·value 로 모두 덮인다.
     - eth_transfer unsupported 는 6 건(사유 목록 기준 8 건)이다.
     - Address.sendValue·AniaLottery.withdraw 의 잔고가 context 에 실렸다. INPUT_MISMATCH_RECORDS §5 의 대상이다.
     - FeeRegistry.setFees 의 sender 는 상수 owner(0x59cf…)다.
     - 값 번호가 −10(ve.merge 는 −20·−30) 당겨진 함수들이 있다.
2. (가) 기준 실행 때 볼 것(이 세션의 점검 목록에 더함):
   - B-38 의 입구 실패 12 중 FeeRegistry.setFees(`owner==msg.sender`)가 풀리는지 본다.
   - Address.sendValue·AniaLottery.withdraw 가 `target_balance_set` 으로 잔고 부족 revert 없이 가는지 본다. INPUT_MISMATCH_RECORDS §5 를 닫을 수 있는지가 걸려 있다.
   - outcome 이 d2-b.2(B-38)와 다르면 먼저 값 번호 당김(−10·−20·−30)이 원인인지 본다.
   - eth_transfer unsupported 함수들은 하네스가 돌리되 집계에서 `unsupported_reason` 으로 따로 센다(B-51).
3. 상태: 기록 항목. 재생성 판 검증과 정숙 해제 알림을 기다린다. 실행 없음.

## B-2026-12-12-78 — 정숙 해제, (가) 기준 실행 전 하네스 판 정리: 케이스 판정·generation_cap 을 기록에 옮김

1. 받은 것(검증 세션 정숙 해제 알림):
   - cases_b 는 d2-b.4 다(해시 de0e97fe…, 101 파일). manifest.json sha256 은 213cf7a86ccdd99a… 다.
   - 엔진 지문은 46c58074a66e 다. completeness 는 full 49 / partial 25 / unsupported 26(yul 14·eth_transfer 6·library_storage_param 6)이다.
   - 대상 잔고 context 가 있는 케이스는 5 개다(Address.sendValue 20, AniaLottery.withdraw, Payment.approve 20, RewardsManager.rescueTokens 40, VotingPower._stake 30). FeeRegistry.setFees 의 sender 는 lit1 이다.
2. 하네스 확인(코드 판독):
   - 대상 잔고: case_v2 가 `context["address(this).balance"]` 를 읽어 `anvil_setBalance(addr, B − value)` 를 놓는다. B < value 이면 `H2_materialize/target_balance_below_value` 로 멈춘다(B-46 구현).
   - 상수 주소 sender: case_v2.py:1095 `sender = case["addresses"][case["sender"]]["hex"]` 가 별칭(lit1 → 0x59cf…)을 푼다. debug_traceCall 의 from 은 잠금이 필요 없다.
3. 하네스 판 변경(run_exec_v2.py 만 고침): 기록마다 케이스 판정을 옮겨 적는다.
   - `case_completeness`, `case_unsupported_reasons`(케이스 `unsupported_reasons`, 없으면 `[unsupported_reason]`), `generation_cap`(27-47 표시, 없으면 null)이다.
   - 집계에서 eth_transfer·yul·library_storage_param 과 상한 케이스를 따로 셀 수 있게 하려는 것이다(B-51, B-68·B-69 의 2(a)).
   - harness_version: case_v2 0074ee11bf37, exec_record 1ae8c5b30077, run_exec_v2 37cd36ef25df(바뀜), common 50096fa4d71f.
4. K 보정 반영 여부: 이번 (가) 는 `PERTURB_TRACES_MAX = 48`(잠정, case_v2.py:883) 그대로 돈다. K 는 이 실행의 `max_trace_sec` 으로 정한다(K = floor(490 / max_trace_sec)). 정한 K 는 묶음 1 전에 하네스 판 변경으로 넣는다. 그 판에서 (나) 주입과 묶음을 돈다.
5. 실행: `python -u run_exec_v2.py --first 100 --cases evaluation/Dataset/cases_b --out pilot_v2_b4_ref`(PYTHONIOENCODING=utf-8). 로그는 results/exec/pilot_v2_b4_ref.log 이고 ve.merge 를 포함한다. 이 동안 구현 세션은 엔진을 돌리지 않는다.
6. 상태: 실행 중. 끝나면 결과 항목을 따로 적는다.

## B-2026-12-12-79 — (가) 기준 실행 중단: 시스템 메모리 부족으로 Claude Code 가 백그라운드 작업을 멈춤(ve.merge 진행 중)

1. 무엇이: B-78 의 `run_exec_v2.py --first 100 --cases cases_b --out pilot_v2_b4_ref`(20:49:40 시작)가 멈췄다. 시스템 메모리가 매우 부족해지자 Claude Code 가 백그라운드 셸을 정리한 것이다. 명령 자체의 오류 종료가 아니다.
2. 남은 것: `results/exec/pilot_v2_b4_ref.jsonl` 2 행([0] ve._transferFrom, [1] ve._mint 모두 H OK, normal)과 `.log`·`.meta.json` 이다. 멈춘 시점은 [2] ve.merge 처리 중이다. 남은 anvil·forge·python 프로세스는 없다(tasklist 확인).
3. 이 세션의 판단(가설, 측정 전):
   - ve.merge 가 메모리를 쓴 주체일 가능성이 높다. d2-b.2 때도 이 함수에서 30 분 넘게 멈췄다(B-4x). 당시 원인은 `_checkpoint` 255 회 반복 두 번과 케이스 밖 칸 수백 개의 섭동이었다.
   - debug_traceCall 은 이미 `disableStorage`·`enableMemory: False` 다(exec_record.py:334). 다만 stack 은 켜 두어야 한다(CALL value 집계). 그래서 수백만 step 의 structLogs JSON 이 anvil 과 Python 양쪽에 한꺼번에 올라간다.
   - 묶음 섭동은 이 trace 를 최대 48 회 더 받는다. 한 번에 하나씩 받지만 매번 같은 크기다.
   - 다만 알림 문구대로라면 메모리 부족의 원인이 이 명령이라는 보장은 없다. 다른 세션의 작업일 수도 있다. 확인하려면 다시 돌릴 때 ve.merge 단독 실행의 최대 메모리를 재야 한다.
4. 다시 시작하지 않았다. 알림 지시대로 사용자 요청이 있을 때만 다시 시작한다.
5. 다시 시작할 때의 제안(사용자 결정 대기):
   - (A) 순서를 나눈다. 먼저 ve.merge 를 뺀 99 함수를 돌린다(`--only` 목록). 그다음 ve.merge 하나를 따로 돌리며 anvil·python 최대 메모리와 trace step 수를 기록한다. 판·케이스는 그대로라 결과는 합칠 수 있다(같은 harness_version).
   - (B) ve.merge 의 메모리가 실제로 크면 근본 수정을 검토한다. 기준 실행 trace 를 받으면서 스트리밍으로 집계해 structLogs 전체를 메모리에 두지 않는 방식이다. 하네스 판 변경이라 묶음 1 전에 넣는다.
6. 상태: 중단. 사용자 결정 대기. 구현 세션은 계속 엔진을 돌리지 않는 상태로 두기를 검증 세션에 요청한다.

## B-2026-12-12-80 — 검증 회신 반영: B-78·B-79 (VERIFY_B-2026-12-12-78·79), 순서 의견과 근본 수정 후보 판독

1. 번호별 상태: B-78 성립(하네스 해시 넷, 기록 필드, 대상 잔고·lit1). B-79 는 사실 기록이 성립했고, 가설은 측정이 필요하다. 같은 시간대에 다른 엔진 작업은 없었다. 기계는 물리 15.7 GB, 당시 여유 약 6.6 GB 다.
2. 순서 의견: 검증 세션 안(ve.merge 단독 측정 → 필요하면 근본 수정 → 100 전체를 최종 판으로 한 번)이 B-79 의 (A) 보다 낫다. 99 를 먼저 돌린 뒤 하네스를 고치면 (가) 결과와 K 가 옛 판에 묶이기 때문이다. trace 방식이 바뀌면 max_trace_sec 도 바뀐다. 이 세션도 이 순서를 권한다(사용자 결정 대기).
3. 근본 수정 후보 판독(exec_record.py 403–463, case_v2.py 893–923):
   - (B-2) "structLogs 를 disableStack 으로 받고 CALL value 는 callTracer 로" 는 그대로는 안 된다. stack 은 CALL value 말고도 기준 실행 지표의 핵심에 쓰인다.
     - SLOAD 칸·읽은 값(447–451, 412–413): 칸 밖 읽기 판정과 섭동 대상이 여기서 나온다.
     - SSTORE 칸·값 순서열(457–459): 섭동 비교 `_writes_same` 의 입력이다.
     - CALL 류 대상 주소(403–405, 463), EXTCODESIZE 대상(417·461).
     - 이것들을 stack 없이 얻으려면 다른 tracer(prestateTracer 는 최종 값만 줘서 순서열이 없다)나 JS tracer 가 필요하다.
   - (B-1) 스트리밍 집계: Python 쪽은 응답을 점진적으로 풀어 step 마다 집계하면 structLogs 전체를 들지 않는다. anvil 쪽은 응답 전체를 만들어 보내므로 줄지 않을 수 있다(검증 세션 지적에 동의).
   - (B-3, 새 후보) anvil 이 JS tracer 를 받는지 확인한다. 받으면 SLOAD/SSTORE/CALL/EXTCODESIZE 와 문장 위치만 tracer 안에서 모아 작은 결과만 돌려받는다. anvil·Python 양쪽 메모리가 준다. 지원 여부는 측정 때 작은 호출 하나로 확인한다(문서가 아니라 실측).
   - 어느 쪽이든 지금 집계와 같은 결과인지 대조가 필요하다(기존 100 함수 중 작은 함수들로 판 사이 대조).
4. 측정 계획(결정 뒤): ve.merge 단독으로 한다.
   - 기록할 것: trace step 수, 응답 JSON 바이트, anvil·python 최대 작업 집합(프로세스별, 1 초 간격 표본), 단계별 시간(빌드·기준 trace·섭동 회차별).
   - 감시: anvil+python 합이 4 GB 를 넘으면 이 세션이 띄운 그 두 프로세스만 끊는다.
   - 결과에 따라 B-1·B-3 중 고르고 제안한다.
5. 상태: 사용자 결정 대기. 실행 없음.

## B-2026-12-12-81 — 검증 회신 반영: B-80 (VERIFY_B-2026-12-12-80)

1. 번호별 상태: B-80 성립. 검증 세션은 (B-2) 제안을 철회했다. stack 사용처는 다음과 같다(정정된 행 번호).
   - CALL 진입 대상 403–407.
   - SLOAD 칸과 다음 step 의 읽은 값 411–414·448–455.
   - SSTORE 순서열 456–459.
   - EXTCODESIZE 415–419·460–461.
   - CALL 대상 462–465.
2. 후보 정리:
   - (B-1) 스트리밍은 가능하다. analyze_trace 는 앞뒤 한 step 만 보는 한 번 훑기다.
   - (B-3) JS tracer 를 받으면 tracer 는 pc·depth·code 주소·필요한 stack 값만 넘기고, 소스맵 대응은 Python 에 남긴다.
   - 바꾸면 기존 집계와 visits·order·sloads·sstores·codeless_calls·opcount 를 한 칸씩 대조한다.
3. 상태: 기록 항목. 순서(ve.merge 단독 측정 → 필요하면 수정 → 100 전체)는 사용자 결정 대기다. 실행 없음.

## B-2026-12-12-82 — 사용자 결정: ve.merge 단독 메모리 측정 시작, 측정 감싸개 mem_probe.py

1. 무엇을: 사용자 결정 원문 "그렇게 해줘"(이 세션의 질문 "ve.merge 하나만 돌리는 메모리 측정을 4 GB 를 넘으면 끊는 방식으로 시작할까요?" 에 대한 답). 순서 = ve.merge 단독 측정 → 필요하면 근본 수정 → 100 전체를 최종 판으로.
2. 새 파일 `evaluation/baselines/harness/mem_probe.py`(측정 도구, HARNESS_FILES 에 넣지 않는다 — 하네스 판은 그대로 case_v2 0074ee11bf37 · exec_record 1ae8c5b30077 · run_exec_v2 37cd36ef25df · common 50096fa4d71f).
   - run_exec_v2.main() 을 그대로 부르고, 실행 중에만 C.Anvil.__enter__(띄운 anvil pid 등록)·C.rpc(debug_traceCall 만: 응답 바이트·structLogs 단계 수·최대 stack 길이·RPC/파싱 시간, 나머지 메서드는 원래 함수)·X.analyze_trace(시간)를 덧씌운다. 덧씌운 rpc 는 common.rpc 와 같은 본문·60 초 제한·오류 처리다.
   - 1 초마다 이 python 과 이 실행의 anvil 의 작업 집합·private bytes·시스템 가용 메모리를 `<out>.mem.jsonl` 에, trace 사건을 `<out>.rpc.jsonl` 에, 요약을 `<out>.probe.json` 에 쓴다.
   - 끊기: 작업 집합 합 > 4 GB 이면 이 실행의 anvil 만 죽이고 종료 코드 3.
3. 입력: `results/exec/merge_only.txt`(ve.merge definition_id 한 줄), 실행 인자 `--first 3 --only merge_only.txt --cases ../../Dataset/cases_b --out merge_mem_b4`.
4. 검증 가능한 주장: mem_probe.py py_compile 통과. 하네스 네 파일은 고치지 않았다(해시 위와 같음). 시작 시 물리 여유 6.3 GB / 15.7 GB, 남은 anvil·forge 프로세스 없음.
5. 상태: 실행 시작(결과는 다음 항목).

## B-2026-12-12-83 — ve.merge 단독 메모리 측정 결과, JS 추적기 실측, 근본 수정 제안

1. 무엇을: B-82 의 측정을 돌렸다(23:41:18 시작). 기록 = `results/exec/merge_mem_b4.{log,meta.json,mem.jsonl,rpc.jsonl,probe.json}`. 결과 jsonl 은 0 줄(함수가 끝나기 전에 끊겼다).
2. 끊김: t=304.4 s, 작업 집합 합 4.01 GB > 4 GB, 단계 = 섭동 회차의 structLog RPC. 종료 코드 3. 이 실행의 anvil(pid 20344)만 죽였고, 남은 anvil·forge 프로세스는 없다(확인함).
3. trace 크기(rpc.jsonl): 기준 trace 1 회 = 507,080 step, 응답 187.2 MB, 최대 stack 44. 섭동 trace 34 회(끊길 때까지) = 507,080–514,715 step, 각 187–192 MB. 한 회 = RPC 1.3–1.6 s + JSON 파싱 3.4–4.9 s + analyze_trace 0.69–0.91 s. 앞쪽 회차 사이에는 이 셋으로 설명되지 않는 간격이 있다(예: 8.6 s → 23.3 s 약 15 s, 뒤쪽은 약 0.5 s 로 줄어든다) — 원인 미확인.
4. 메모리(mem.jsonl, 1 초 표본):
   - python: 첫 trace 뒤 상시 약 1.5 GB, 섭동 trace 를 파싱할 때마다 2.95–3.32 GB. 최고 3.57 GB(PeakWorkingSetSize).
   - 상시 1.5 GB 의 원인(판독): case_v2.py 1131 의 `tr`(기준 trace 의 파싱된 structLogs)가 함수 끝까지 살아 있어 섭동 중에도 들고 있다. 섭동 회차의 새 trace 가 그 위에 하나 더 얹힌다.
   - anvil: 시작 0.03 GB, trace 를 만들 때 최고 1.28–1.34 GB, 회차 사이 바닥이 0.40 → 0.72 GB 로 계속 오른다. 최고 1.56 GB.
   - 두 프로세스 최고값 합 4.31 GB. 시작 때 물리 여유 6.3 GB 였고 최저 2.52 GB 까지 내려갔다. 이전 (가) 실행이 저메모리로 죽은 것과 맞는다.
5. JS 추적기 실측(같은 anvil 1.9.0, 작은 호출 두 개):
   - 받는다. `log.getPC()`·`log.op`·`log.getDepth()`·`log.stack.peek(i)`·`log.contract.getAddress()` 가 structLog 와 같은 값을 준다(PUSH/SSTORE/SLOAD 6 step 대조: pc·op·depth·stack 꼭대기 일치).
   - 70 만 step 반복: JS 추적기(매 step pc 기록 + SLOAD/SSTORE 때 stack 읽기) RPC 0.65 s, 응답 57 바이트. structLog(stack 켬) RPC 0.47 s + 파싱 1.57 s, 응답 66.5 MB.
6. 판단·제안(사용자 결정 필요 — 하네스 판 변경):
   - (B-3) JS 추적기로 바꾸기를 권한다. anvil 은 응답 JSON 을 만들지 않고, python 은 작은 결과만 받는다. 양쪽 메모리가 함께 준다. 속도도 파싱 시간이 빠져 한 회 약 6.5 s 에서 크게 줄 것으로 본다(ve.merge 에서 실측 필요).
     - 추적기가 할 일: step 마다 (code 주소, pc, depth) 를 압축해 넘기고, SLOAD(칸 + 다음 step 의 값)·SSTORE(칸·값)·CALL 류(대상·value)·EXTCODESIZE(대상) 의 stack 값과 opcode 수(코드 주소별)를 모은다. 소스맵 대응·문장 판정은 지금처럼 Python 의 analyze_trace 가 한다.
     - 대조: 기존 100 함수 중 끝난 함수들에서 structLog 판과 visits·order·sloads·sstores·codeless_calls·opcount 를 한 칸씩 비교해 모두 같아야 바꾼다.
   - (B-1) 만 하면(스트리밍 파싱 + 기준 trace 를 들고 있지 않기) python 은 줄지만 anvil 최고 1.3 GB 와 회차마다 오르는 바닥은 남는다. ijson 은 설치돼 있지 않다.
   - 어느 쪽이든 `tr` 을 analyze 뒤 놓는 것(1.5 GB 상시)은 함께 고친다.
7. 상태: 측정 끝. 수정 방식은 사용자 결정 대기. 100 전체 실행 없음.

## B-2026-12-12-84 — 검증 회신 반영: B-82·B-83 (VERIFY_B-2026-12-12-83), JS 추적기 탐침 기록 남김

1. 번호별 상태:
   - B-82 성립. 한계(검증 지적, 받아들임): json.loads 중에는 GIL 때문에 표본 스레드가 돌지 못하므로 동시 합 최고값은 하한이다.
   - B-83 (a) 끊김·trace 크기·시간 성립. (c) `tr` 판독 성립 — 덧붙임: mock 라운드가 둘 이상이면 새 trace 를 다 파싱한 뒤 다시 묶으므로 파싱 중 trace 둘을 함께 든다.
2. 정정(B-83 4번):
   - 단위: 3.57 GB·4.31 GB 는 10^9 단위였다. 2^30 단위로 python 최고 3.33 GiB, anvil 최고 1.46 GiB. "두 프로세스 최고값 합 4.31 GB" 는 동시 표본 합의 최고값 4.01 GiB 이고, 프로세스별 최고값 합은 4.78 GiB 다. 끊기 기준 4 GB 는 2^30 단위였다.
   - anvil "바닥이 0.40 → 0.72 GB 로 계속 오른다" 는 틀렸다. t≤125 와 그 뒤 여러 시점(≈141·147·175·246·268)에서 0.03 GB 로 돌아왔다. 누수 증거가 아니고, 부담은 trace 마다 1.25–1.46 GB 까지 오르는 최고값이다.
3. 15 s 간격 원인(검증 확인): try_group 이 칸마다 보내는 anvil_setStorageAt(case_v2.py 959 쓰기, 967–968 되돌리기). 이분 묶음이 반씩 줄며 간격도 줄었다. 추적 방식과 무관하다.
   - 결과: max_trace_sec 에 이 루프가 들어가 ve.merge 첫 묶음 ≈35 s → K≈13. K 는 추적 방식과 칸 쓰기 방식이 정해진 판에서 정해야 한다. K 를 max 대신 총시간 기준으로 정하는 것은 검증 세션 제안이며 사용자 결정 사항이다.
4. JS 추적기 탐침 기록(검증 3번 요청): `results/exec/js_tracer_probe.py`(sha ed6ebcbad7de)와 `js_tracer_probe.log` 를 남겼다. 다시 돌린 값:
   - 6 step 대조: pc·op·depth·stack 꼭대기 모두 structLog 와 같다(JS 는 "0"·"2a", structLog 는 "0x0"·"0x2a" 표기 차이).
   - 70 만 step: JS RPC 0.881 s·57 B, structLog RPC 1.028 s + 파싱 2.125 s·66.5 MB. B-83 의 0.65 / 0.47 + 1.57 s 와 시간이 다르다 — 한 번씩 잰 값이라 편차가 크다. 시간 비교는 ve.merge 탐침에서 반복으로 다시 잰다.
5. 검증 세션의 독립 판단과 이 세션 판단:
   - B-1 만으로는 근본 수정이 아니다 — 동의(anvil 최고값이 step 수에 비례해 남는다).
   - B-0(`tr` 놓기)은 어느 안이든 함께 — 동의.
   - B-3′ 투영 추적기(JS 는 모든 step 의 pc·op·depth, 필요한 op 에서만 stack 꼭대기 최대 3 개, 맨 위 gas·failed·returnValue 를 넘기고, analyze_trace 는 그대로) — 동의한다. 내 B-3 안(추적기 안에서 집계)보다 낫다. 판정 로직이 Python 한 곳에 남아 어긋날 여지가 줄고, run_exec_synth 도 그대로 돈다.
     - contract.getAddress() 를 쓰지 말라는 지적 — 맞다. 내 탐침이 그것을 썼다. DELEGATECALL 에서는 문맥 주소가 나온다. analyze_trace 는 지금도 CALL 류 stack 값으로 코드 주소를 정하므로 투영에서 빼면 된다.
     - 비판적으로 덧붙일 점: "pending 해소 step"(SLOAD·EXTCODESIZE 다음 step 의 stack 꼭대기)은 op 로만 고를 수 없다. 추적기가 직전 step 의 op 를 기억해 다음 step 에서 꼭대기를 넘기거나, 모든 step 이 아니라 직전 op 가 그 집합일 때만 넘겨야 한다. 호출 복귀(depth 감소) 직후 step 의 꼭대기(성공 여부)를 analyze_trace 가 쓰는지도 구현 전에 확인한다.
   - 대조 기준: L1(trace 마다 투영 동일 단언, 섭동 trace 포함, 그림자 방식) + L2(행 전체 동일, 시간·해시·시각 제외) + (가) 100 전체의 기능별 출현 수, 0 건 기능은 합성 계약으로 채우기 — 동의.
   - 섭동을 callTracer·prestate 로만 판정하는 안은 쓰지 않는다 — 동의(path_sig·문장 방문 비교가 빠져 사용자 승인 정의가 바뀐다).
6. 순서(검증 제안, 이 세션 동의): B-0 → B-3′ ve.merge 단독 탐침 → 구현 + 그림자 100 → 칸 쓰기 방식과 K 계산 방식 결정·K 보정 → (가) 확정 실행.
7. 상태: 기록 항목. 검증 세션이 이 판단을 사용자에게 올린다. 사용자 결정 전에는 하네스 수정·실행 없음.

## B-2026-12-12-85 — B-84 5번에서 "구현 전에 확인" 으로 남긴 두 가지 확인(exec_record.py 396–470 판독)

1. 호출 복귀 직후 step 의 stack 꼭대기(성공 여부)는 analyze_trace 가 쓰지 않는다. depth 감소는 frames.pop 만 한다(399–400). 투영에 넣을 필요가 없다.
2. 투영이 넘겨야 할 stack 값(판독 기준):
   - SLOAD·SSTORE: 꼭대기 1 개·2 개(411–414 의 다음 step 값은 아래 3).
   - EXTCODESIZE: 꼭대기 1 개.
   - CALL 류: st[-2](대상), CALL·CALLCODE 는 st[-3](value ≠ 0 집계, 418–421) — 꼭대기 3 개.
   - depth 증가 처리(401–407)는 직전 step(CALL 류)의 st[-2] 를 다시 읽으므로 위 CALL 류 투영으로 덮인다.
3. pending 해소: SLOAD·EXTCODESIZE 다음에 "같은 depth 의 첫 step" 의 꼭대기 1 개를 읽는다(411–419). SLOAD·EXTCODESIZE 는 하위 호출을 만들지 않으므로 그 step 은 바로 다음 step 이다. 추적기는 직전 op 가 SLOAD·EXTCODESIZE 인 step 에서 꼭대기 1 개를 넘기면 된다.
4. 상태: 판독 기록. 구현은 사용자 결정 뒤.

## B-2026-12-13-86 — 검증 회신 반영(VERIFY_B-2026-12-12-85), 사용자 결정 "1,2 모두 제안한대로 해줘": M7 에 new C{value} 넣기, 투영 추적기 탐침 결과

1. 검증 회신 상태: B-84 성립. 주의 셋을 받아들인다.
   - 70만 step 탐침에는 결과를 내보내는 비용이 없었다.
   - JS 는 bigint 16 진 문자열로 내보내고, L1 은 정수로 비교한다.
   - 6 step 대조는 깊이 1 뿐이었다.
   B-85 결론 성립. 줄 번호 정정: "418–421" → 423–426.
   - pending 근거 정정(규칙은 그대로): 해소 step 은 "바로 다음 step, 또는 SLOAD·EXTCODESIZE 가 실패해 그 depth 를 벗어났다면 그 depth 로 새로 들어간 프레임의 첫 step(빈 stack → None)" 이다. 투영도 그 step 에 stack 을 넘기지 않으므로 같다.
2. 사용자 결정(검증 세션 창, 원문 "1,2 모두 제안한대로 해줘", 검증 세션 전달):
   - 1 = `new C{value: v}()` 를 eth_transfer 에 넣는다. 생성기 쪽은 구현 세션이 한다. 이 세션은 정적 조사 M7 을 맞춘다.
   - 2 = ve.merge 하나로 투영 추적기를 탐침한다. 측정만 하고 하네스 네 파일은 고치지 않는다. 판 변경(B-0 + B-3′)은 결과를 보고 다시 묻는다.
3. M7(`survey/shapes_a.py`, sha 20ef5cb78c3b):
   - `new C{value}` 를 빼던 조건(옛 221 행)을 지우고, A9 sub `new_value` 로 센다. 0 값 제외(_zero_value)는 다른 꼴과 같다.
   - 확인: 파일럿 표본 빌드(exec_v2, 995 함수) 다시 조사 `survey/results/pilot_exec_v2_m7new.{jsonl,summary.json,log}` 에 `new_value` 0 건이다. 그래서 이 수정으로 바뀐 건수는 없다.
   - 옛 결과 `pilot_exec_v2_all` 과의 A9 건수 차이는 그 뒤의 다른 수정(27-46 갱신 등)에서 온 것이다. 이 수정 때문이 아니다.
   - 2,653 전체는 (다) 전수 조사에서 센다.
4. 투영 추적기 탐침 `harness/proj_probe.py`(sha 384f79eab1c2, 측정 도구, HARNESS_FILES 밖). 투영 규칙은 B-85 대로다.
   - JS 는 contract.getAddress() 를 쓰지 않는다. 맨 위 = gasUsed·error·output.
   - 발견: anvil JS 추적기는 REVERT step 을 step() 이 아니라 fault() 로만 부른다.
     - 처음 합성 대조에서 REVERT 1–3 step 이 빠졌다.
     - fault() 에서도 같은 기록을 남기도록 고친 뒤 0 차이가 되었다.
     - 가스 소진 step 은 step() 으로 온다(fault 0 회).
   - (a) 합성(`results/exec/proj_probe_syn.{json,log}`, solc 0.8.38): 중첩 CALL·STATICCALL(get·sha256·ecrecover precompile)·DELEGATECALL·CREATE·CREATE2·하위 revert·하위 가스 소진(spin{gas:50000})·value CALL·코드 없는 주소 CALL·EXTCODESIZE.
     - run 12,458 step, failTop(맨 위 revert) 415 step, run_lowgas(가스 150,000) 10,791 step.
     - 셋 다 step 차이 0, 맨 위 gas·failed·returnValue 일치, 최대 depth 2.
   - (b) ve.merge(`results/exec/proj_probe_merge.{json,log,mem.jsonl}`): 하네스가 준비한 같은 기준 tx(blockOverrides time·number 포함)로 투영과 structLog 를 번갈아 준비 1 + 5 회 쟀다. 그 뒤 하네스는 멈췄고 섭동은 돌지 않았다. `proj_probe_merge_run.jsonl` 은 0 줄이다.
     - 대조: 6 회 모두 507,080 step 이고 step 차이 0, 맨 위 일치.
     - 가스 상한 8,312,867(gasUsed 16,625,735 의 절반): 253,121 step 에서 OutOfGas, 차이 0, 맨 위 일치.
     - ve.merge 는 depth 1 뿐이고 관심 op 는 SLOAD 1,581·SSTORE 2,072 다.
     - 크기: 응답 11.8 MB vs 187.2 MB(1/16).
     - anvil 최고: 투영 0.51–0.58 GiB vs structLog 1.22–1.49 GiB.
     - python 파싱 직후 작업 집합: 0.17–0.18 GiB vs 1.63 GiB.
     - 동시 합 표본 최고 2.22 GiB(structLog 회차, GIL 때문에 하한).
     - 시간(측정 5 회 중앙값): 투영 RPC 3.62 s + 파싱 0.49 s = 4.11 s. structLog RPC 1.43 s + 파싱 2.83 s = 4.26 s. 5 회째는 둘 다 느렸다(투영 8.66 s, structLog 3.30 s RPC, 원인 미확인).
   - JS 기본 시간 제한: 50 만 step 이 끝까지 갔고, 8.7 s 걸린 회도 끊기지 않았다. 기본 제한이 있는지는 확인하지 못했다(걸리지 않았을 뿐이다).
5. 판단(검증 기준 "크기·시간이 확실히 작고 ② 차이 0" 에 대어):
   - 차이 0 과 크기·메모리는 성립한다.
   - 시간은 성립하지 않는다. 거의 같다. JS 실행(boa)이 RPC 를 2.5 배로 늘려 파싱에서 번 시간을 대부분 잃는다.
   - 그래도 이 수정의 목적은 메모리였고, 결과는 이렇다: anvil 최고 약 1/2.5, python 약 1/9. B-0 을 더하면 섭동 중 기준 trace 1.5 GiB 상시 보유도 사라진다.
   - 섭동 한 회의 시간은 trace 가 아니라 칸 쓰기 루프가 좌우한다(B-84 3).
   - 시간을 줄이려면 JS 쪽 비용을 줄이는 변형이 있다. 예: op 를 이름 대신 번호로 내고, 행을 배열 대신 평평한 배열로 낸다. 이 변형도 같은 L1 대조를 거쳐야 하고, 아직 재지 않았다.
6. 상태: 탐침 끝. 이 세션이 띄운 anvil·forge 는 남지 않았다. 구현 세션의 엔진·회귀 실행을 다시 해도 된다(직렬 해제). 판 변경(B-0 + B-3′, 변형 여부)은 사용자 결정 대기.

## B-2026-12-13-87 — 검증 회신 반영: B-86 (VERIFY_B-2026-12-13-86)

1. 번호별 상태:
   - M7 new_value 성립. 생성기 I-70 정의와 같고, salt 만 있는 꼴은 세지 않는다.
   - 탐침의 대조·크기·메모리 성립. 중앙값도 다시 계산해 같다.
   - 정정 둘(받아들임):
     - python 파싱 직후 1.63 GiB 에는 아직 놓지 않은 투영 결과가 함께 들어 있다.
     - compare 단계 1.76–1.98 GiB 는 탐침 값이지 하네스 값이 아니다.
   - 5 회째 느려짐은 메모리 압박이 아니다(가용 5.1–6.0 GiB). 원인은 미정이다.
2. 남은 위험(검증 지적, 받아들임):
   - (a) fault 로 들어온 step 의 stack 은 아직 한 번도 비교되지 않았다. fault 는 모두 REVERT(NEED 0)였다. 남은 꼴은 STATICCALL 안 SSTORE, SLOAD 직후 실패, INVALID, 잘못된 JUMP, stack 부족이다.
   - (c) 합성의 depth 는 2 까지만 덮였다.
   - (d) 투영은 anvil 처리 시간이 약 2.5 배라, common.rpc 의 60 s 소켓 제한 안에 끝나는 step 수가 약 2,000 만에서 약 840 만으로 준다. 섭동의 RPC 오류는 trace_error = effect(case_v2 964–973)라 아주 긴 섭동에서 판정이 갈릴 수 있다.
     - 이 세션 의견: 60 s 는 하네스 판의 일부다. 늘릴지는 판 변경과 함께 정할 일이다. 먼저 그림자 100 에서 trace 별 anvil 시간을 보고 30 s 넘는 trace 가 있는지 확인한다.
3. 검증 판단: 시간은 기준 미달이지만 나빠지지 않았고, 메모리 목적은 성립한다. 그래서 B-0 + B-3′ 채택을 사용자에게 권한다(검증 세션이 올린다). 시간 변형은 선택이며, 하려면 그림자 100 전에 형식을 확정한다.
4. 채택되면 그림자 100 전에 할 것(검증 5 번, 동의):
   - 어댑터: trace_call 이 structLog 꼴 dict(gas = gasUsed, failed = error 있음, returnValue = output)를 돌려준다. analyze_trace·run_exec_synth 는 그대로 둔다.
   - 합성 추가: STATICCALL 안 SSTORE, SLOAD 직후 실패, INVALID, 잘못된 JUMP, depth 3. 각각 step/fault 경로와 L1 차이 0 을 남긴다.
   - mem_probe 를 새 형식에 맞춘다.
   - 그림자 100 에서 L1·L2·기능별 출현 수·trace 별 anvil 시간(30 s 초과 표시)을 남긴다.
5. 상태: 기록 항목. 하네스 수정·실행 없음. 사용자 결정과 구현 세션 I-70 실행이 끝나기를 기다린다.

## B-2026-12-13-88 — 사용자 결정 "응 제안한대로 해줘": 하네스 판 변경 B-0 + B-3′ 구현, 합성 추가·mem_probe 맞춤·그림자 도구 (실행 전)

1. 결정: 사용자 원문은 "응 제안한대로 해줘"(검증 세션 창, 2026-12-13)이고 검증 세션이 전달했다.
   - 물은 질문(원문): "baseline 하네스를 이렇게 바꿔도 될까요? 기준 기록을 놓는 수정과 JS 추적기 전환을 함께 넣고, 실패 단계와 깊은 중첩을 작은 예제로 먼저 확인한 뒤, 100개를 기존 방식과 새 방식으로 같이 돌려 결과가 모두 같은지 대조합니다."
   - 범위 = VERIFY_B-2026-12-13-86 §5 (a)–(e).
   - 시간 변형(op 번호·평평한 배열)은 넣지 않는다(검증 판단).
   - K 계산 방식과 칸 쓰기 방식은 그림자 100 뒤 사용자에게 묻는다.
2. DECISIONS: 검증 세션은 이 결정을 DECISIONS 에 넣어 달라고 했다. 이 세션은 DECISIONS.md 를 고치지 않는다(정본 항목은 구현 세션이 쓴다는 기존 분담). 구현 세션이 넣을 한 줄 안은 다음과 같다.
   "baseline 실행 기록 장치의 trace 수집 = anvil JS 투영 추적기(step 마다 pc·op·depth·필요한 stack 만, REVERT 는 fault 로도 기록), structLog 꼴로 바꿔 analyze_trace 는 그대로. 기준 trace 는 분석 직후 놓는다. 채택 전 합성·ve.merge 에서 structLog 와 step 차이 0, 그림자 100 으로 L1·L2 대조 — 사용자 결정 2026-12-13 "응 제안한대로 해줘"(검증 세션 전달), LOG_baseline B-83–B-88."
3. (a) B-0 — `case_v2.py`(0074ee11bf37 → 267d855f9bc2):
   - mock 라운드 루프에서 analyze_trace 뒤 `base_gas = tr.get("gas")`, `tr = None`.
   - 섭동 호출은 `tr.get("gas")` 대신 `base_gas` 를 받는다. 마지막 라운드의 가스라 옛 값과 같다.
   - 다음 라운드의 trace 전에는 이전 `tr` 이 이미 None 이다.
   - 섭동 try_group 의 tr2 는 그 함수 안 지역 변수라 돌아오면 놓인다(그대로 둠).
4. (b) B-3′ — `exec_record.py`(1ae8c5b30077 → cd3b2a5213da):
   - `PROJ_TRACER`(탐침 규칙 그대로, fault() 도 rec, contract.getAddress() 없음)를 둔다.
   - `trace_call` 은 투영 결과를 structLog 꼴 dict({gas: gasUsed, failed: error 있음, returnValue: output, structLogs: [{pc, op, depth, stack: "0x"+16진}]})로 돌려준다.
   - analyze_trace·trace_logs·run_exec_synth·run_exec_s0 는 고치지 않았다.
   - 줄 끝(CRLF) 일관성을 확인했다. 고치기 전 해시를 다시 계산해 1ae8c5b30077 과 같음을 확인했다(다른 변경이 섞이지 않았다).
   - run_exec_v2 37cd36ef25df·common 50096fa4d71f 는 그대로다.
   - 새 하네스 판 = case_v2 267d855f9bc2 · exec_record cd3b2a5213da · run_exec_v2 37cd36ef25df · common 50096fa4d71f.
5. (c) 합성 추가 — `proj_probe.py`(384f79eab1c2 → 46af90309ac3):
   - 대조 대상을 하네스의 `X.PROJ_TRACER` 로 바꿨다. fault 경로는 표시가 달린 탐침 추적기로 같은 tx 를 한 번 더 받아 찾는다. 두 추적기의 행이 같은지도 남긴다.
   - 새 경우 `faults_nested`(Driver2 → 원시 코드) 가 덮는 꼴:
     - INVALID, 잘못된 JUMP, stack 부족, SLOAD 직후 INVALID, SLOAD 직후 stack 부족.
     - STATICCALL 안 SSTORE.
     - 가스 2000 으로 부른 SLOAD 자체 가스 소진.
     - depth 3(Driver → Mid → raw), depth 4(Driver → Mid → Mid → raw), depth 3 의 STATICCALL… 은 Mid 가 call 이라 정적 문맥은 depth 2 STATICCALL 하나다.
   - 맨 위(depth 1) 실패: top_invalid·top_badjump·top_underflow·top_sload_invalid·top_sload_underflow·top_sload_oog.
   - 각 경우: step 차이·맨 위 일치·fault step 의 (op, depth, 투영 stack, 직전 op, 같음) 을 남긴다.
6. (d) `mem_probe.py`(23f75abdccda → 99a4d78848d1): 투영 추적기를 "proj" 로 적고, step 수를 투영 결과의 steps 길이로 센다.
7. (e) 그림자 도구 `shadow_run.py`(9eab981af2df, 측정 도구):
   - `run` 은 run_exec_v2 를 그대로 돌리되 X.trace_call 을 그림자로 바꾼다. trace 마다(기준·mock 라운드·섭동) 투영(X.PROJ_TRACER)과 structLog 를 같은 tx 로 받아 L1 을 대조하고, 옛 방식처럼 structLog 를 돌려준다. 따라서 이 실행의 jsonl 은 "옛 방식 행" 이다.
   - RPC 예외는 옛 trace_call 과 같은 꼴로 그대로 올린다.
   - trace 마다 `<out>.shadow.jsonl` 에 함수·호출 자리(run_case/try_group)·step 수·L1 차이·바이트·RPC 시간·기능 수(관심 op, 최대 depth, 비정상 종료 op)와 over30(투영 RPC > 30 s) 을 남긴다.
   - 요약은 `<out>.shadow_summary.json` 이다(L1 차이 trace, 맨 위 차이, 오류, over30, 기능별 trace 수·함수 수, 0 건 op). 4 GiB 감시를 붙였다.
   - `l2` 는 투영 실행(새 하네스를 mem_probe 로 감싸 돌림)과 그림자 실행의 행을 case_id 로 맞춘다. sec_*·*_sec·sec·max_trace_sec·harness_version·started·inject_plan.file 을 빼고 전체를 비교한다.
8. 실행 계획(검증 세션의 "I-70 끝" 알림 뒤, 직렬):
   1. 합성: `proj_probe.py syn --out proj_probe_syn2`.
   2. 투영 100: `mem_probe.py --limit-gb 4 -- --first 100 --cases ../../Dataset/cases_b --out b4_proj100`.
   3. 그림자 100: `shadow_run.py run --limit-gb 4 -- --first 100 --cases ../../Dataset/cases_b --out b4_shadow100`.
   4. `shadow_run.py l2 --new b4_proj100 --old b4_shadow100 --out b4_l2`.
   - 0 건 기능은 합성으로 채운다.
9. 검증 가능한 주장: 위 해시, py_compile 통과(case_v2·exec_record·proj_probe·mem_probe·shadow_run). 아직 anvil·forge 실행은 없다.
10. 상태: 코드 작성 끝. 실행은 "I-70 끝" 대기.

## B-2026-12-13-89 — 검증 회신 반영: B-88 (VERIFY_B-2026-12-13-88), 권고 1·2 구현

1. 회신 상태: B-88 의 해시·범위와 (a) 어댑터는 성립한다. (b) 그림자 old 행이 옛 하네스 행과 같다는 것도 성립하지만, 같은 실행 안에서만 그렇다. (d) faults_nested 는 다섯 꼴과 depth 3·4, SLOAD 자체 가스 소진을 덮는다. CALL 류 stack 부족 fault 만 빠졌다(선택 사항).
2. (c) 정정(받아들임): L2 의 빼는 키가 모자랐다.
   - inject_plan.sha256 은 실행마다 바뀐다. plan 의 exec_env block.timestamp·latest_block.timestamp 는 벽시계이고, block.prevrandao 는 anvil 인스턴스마다 다르다(pilot_v2_b4_ref.plans 두 파일이 서로 다름).
   - 그래서 투영 100 대 그림자 100 의 L2 는 거의 모든 행이 다르게 나왔을 것이다.
3. 권고 1(L1.5, 주 기준) 구현:
   - exec_record 에 proj_to_struct(res) 를 빼고, trace_call 이 그것을 쓴다(동작은 같다).
   - shadow_run 은 trace_call 이 structLog 와 X.proj_to_struct(투영) 를 함께 들고 있다가, X.analyze_trace 감싸개에서 같은 trace 에 대해 두 결과 r 을 비교한다(l15 = same/diff/error, 다른 경로 10 개). 하네스에는 structLog 쪽 r 을 돌려준다.
   - analyze_trace 로 이어지지 않은 trace 는 l15 = not_analyzed 로 쓴다.
4. 권고 2(L2, 보조) 구현:
   - inject_plan 은 file·sha256 대신 plan 내용을 비교한다. 세 실행 환경 필드는 빼서 따로 보고한다.
   - 행은 셋으로 나눈다: mismatch(다른데 환경 값은 같음 = 실제 불일치), env_differed(다르고 환경 값도 다름), same(환경 값만 달랐던 행은 same_env_diff_only 에 표시).
5. 기타(검증 6): 요약에 proj_error_n 을 넣었다. 구조체는 받았는데 투영만 실패한 trace 수이고, 새 하네스라면 trace_error 가 되었을 자리다. 합성 결과에서 fault_with_stack > 0 인지 보고하겠다. 투영 100 은 K 결정 전 판이라 (가) 확정 실행이 아니다.
6. 해시: exec_record 5506c702172c(cd3b2a5213da 에서 바뀜, CRLF 629/629 일관), shadow_run 093e6284e9d2. case_v2 267d855f9bc2·run_exec_v2 37cd36ef25df·common 50096fa4d71f·proj_probe 46af90309ac3·mem_probe 99a4d78848d1 는 그대로. py_compile 통과.
7. 상태: 코드 작성 끝, 실행 없음. "I-70 끝" 대기.

## B-2026-12-13-90 — 검증 회신 반영: B-89 (VERIFY_B-2026-12-13-89), 사용자 결정: 재현 목록 REPRO_baseline.csv

1. 회신 상태: B-89 성립.
   - analyze_trace 를 두 번 부르는 데 부작용은 없다. idx._cache·cmap.prep 는 순수 결과를 기억할 뿐이고, code_of 캐시는 호출마다 새로 만든다. eth_getCode 는 읽기 전용이다.
2. 순서 변경(검증 세션 전달): 구현 세션의 I-70 실행은 끝났다.
   - 그러나 케이스 바이트에 비결정성이 있었다(rule_a.index_vars 키 순서가 해시 시드에 따라 바뀜, 값은 같음). 그래서 구현 세션이 cases_b 를 제자리에서 정렬하고 재생성으로 바이트 재현을 보인다.
   - baseline 의 anvil 실행은 검증 세션의 "정렬 끝" 알림 뒤에 시작한다. manifest 해시가 실행 기록에 남기 때문이다. 하네스는 rule_a 를 읽지 않으므로 판정에는 영향이 없다.
3. 사용자 결정(검증 세션 전달, 원문):
   - "집계한 것들 모두 재현이 가능하도록 재현파일들을 남겨놓고 따로 엑셀파일이나 csv로 어떤 파일이 뭘 재현하는앤지 구현 세션과 baseline 세션 각각에서 각자 다루는 파일들을 통합적으로 관리"
   - 형식(evaluation/repro/README.md 의 16 칸, 범위, 봉인 분리)은 검증 세션 제안이다.
4. 한 것: evaluation/repro/REPRO_baseline.csv 를 만들었다(UTF-8 BOM, README 헤더 그대로, 현행 수치 5 행).
   - B-001: M7 new_value 파일럿 0 건(B-86).
   - B-002: ve.merge structLog 메모리(B-83, 단위 정정 반영).
   - B-003: JS 추적기 실측(B-84).
   - B-004: 합성 3 실행 차이 0(B-86 탐침 판).
   - B-005: ve.merge 투영 대 structLog(B-86).
   - 볼 것:
     - volatile 칸에 시간·메모리·pid 를 적었다.
     - 옛 하네스 판·옛 탐침 판으로 잰 행(B-002·004·005)은 script_sha12 에 실행 당시 해시를 적었다. merge_repro 가 sha 불일치 3 행으로 표시하는데, 이는 정상이다(note 에 이유).
     - 옛 판 파일은 사용자 커밋 전이라 git 에 없을 수 있다고 note 에 적었다.
     - 봉인 행은 아직 없다(확인 묶음 미추출).
   - 확인: merge_repro.py 를 돌려 9 행(REPRO_impl.csv 없음), sha 불일치 3 행. 그 결과로 REPRO_all.csv(생성물)가 다시 써졌다.
5. 앞으로: 합성 2 차·투영 100·그림자 100·L2 를 돌릴 때마다 같은 LOG 번호로 행을 덧붙인다. 하네스 기준 실행 행의 volatile 에는 anvil 블록 시각·prevrandao·sec_*·inject_plan.sha256 을 적는다.
6. 상태: 실행 없음. "정렬 끝" 대기.
7. 정정(쓰는 즉시): 이 항목을 셸 heredoc 으로 덧붙일 때 역따옴표 안의 파일 이름 두 개(4번 첫 줄의 REPRO_baseline.csv, 4번 "확인" 의 merge_repro.py)가 명령으로 해석돼 빠졌다. 같은 줄을 바로 채웠고, 다른 줄은 바뀌지 않았다.

## B-2026-12-13-91 — 검증 회신 반영: B-90 (VERIFY_B-2026-12-13-90), 옛 판 사본 되살림(판 보존), 재현 목록 고침

1. 회신 상태: 형식 성립. B-001·B-003 current 성립.
   - B-002·004·005 는 지금 파일로 재현되지 않고 옛 판은 git 에도 없어서 current 가 맞지 않았다.
   - output_sha12 개수가 모자랐다(B-002 4/3, B-005 3/2).
   - heredoc 사고 처리는 성립했다. 앞으로는 `<<'EOF'` 나 파일 쓰기 도구를 쓴다(이 항목부터).
2. 판 보존(README 새 규칙 (a)): `evaluation/reviews/runlogs/B-2026-12-13-91/before/` 에 옛 판 넷을 다시 만들었다.
   - 방법: 지금 파일에서 뒤에 바뀐 부분을 원래 글로 되돌렸다. 줄 끝은 CRLF·LF 둘 다 시도했다.
   - 결과: sha256 앞 12 자리가 기록과 모두 같다.
     - case_v2.py 0074ee11bf37(CRLF)
     - exec_record.py 1ae8c5b30077(CRLF)
     - mem_probe.py 23f75abdccda(LF)
     - proj_probe.py 384f79eab1c2(CRLF)
   - 되살린 스크립트는 스크래치(세션 임시 폴더)의 rebuild_before.py 다. 결과 사본만 남긴다.
   - before/README.txt 에 실행 방법을 적었다: 파일이 자기 위치 기준 경로를 쓰므로 작업 사본의 harness/ 에 덮어쓰고 돌린다.
   - run_exec_v2 37cd36ef25df·common 50096fa4d71f 는 아직 바뀌지 않았다. 바뀌기 전에 이곳(또는 그 LOG 번호 폴더)에 복사한다.
3. REPRO_baseline.csv 고침:
   - B-002: script = before/mem_probe.py. inputs = before 의 case_v2·exec_record + run_exec_v2·common 해시. output_sha12 는 4 개(로그 3e355285a749 추가). status current.
   - B-004: script = before/proj_probe.py, output_sha12 2 개(로그 dfe2d05c9df2). 합성 2 차가 돌면 superseded 로 돌린다.
   - B-005: script·inputs 에 before 사본, output_sha12 3 개(로그 7c49f10cf267). 그림자 100 의 ve.merge 행이 생기면 superseded 로 돌린다.
   - B-001: exec_v2 빌드 입력을 다시 만드는 방법을 적었다(run_exec_v2 → case_v2.build_target 이 norm_sources 타깃 + 하네스 감싸개를 work/<tid>/exec_v2/<key>/ 로 복사해 forge build, AST·build-info 포함; scan 은 out/ 의 AST 만 읽음). 폴더 해시는 없다.
   - merge_repro.py 결과: 9 행, sha 불일치 0 행.
4. 앞으로: 목록 행이 가리키는 스크립트를 고치기 전에 runlogs/<번호>/before/ 에 먼저 복사한다.
5. 상태: anvil 실행 없음. "정렬 끝" 대기.
6. 덧붙임: 되살린 스크립트도 `evaluation/reviews/runlogs/B-2026-12-13-91/rebuild_before.py` 로 남겼다. 이 스크립트는 2026-12-13 지금 하네스 파일(exec_record 5506c702172c·case_v2 267d855f9bc2·mem_probe 99a4d78848d1·proj_probe 46af90309ac3)을 입력으로 삼아서, 그 파일들이 바뀌면 그대로는 다시 돌지 않는다. 사본 자체의 해시가 증거다.

## B-2026-12-13-92 — 검증 회신 반영: B-91 (VERIFY_B-2026-12-13-91)

1. 번호별 상태:
   - before 사본 넷의 해시가 수정 전 판 해시와 같다(성립).
   - 검증 세션이 B-83 때 읽어 둔 수정 전 exec_record 330–574 행(245 행)이 되살린 사본과 한 줄도 다르지 않다(독립 대조 성립).
   - REPRO_baseline 은 merge_repro 9 행, 불일치 0 이다. B-001 빌드 단계 서술을 받아들였다.
   - run_exec_v2·common 은 inputs 에 해시가 있으므로 harness 경로로 충분하다. 바뀌기 전에 before/ 로 복사한다.
   - B-004·005 를 superseded 로 돌리는 계획에 동의를 받았다.
2. 상태: 기록 항목. anvil 실행 없음. "정렬 끝" 대기.

## B-2026-12-13-93 — 사용자 결정: 재현 관리 범위 조정 (검증 세션 전달)

1. 원문: "지금은 재현 그렇게 신경 안써도 되는데 나중에 실험 완성했을 때 full, partial, unsupported 목록이라던가 ast 기반 정답지?(맞나?) 라던가 등 논문에 정의해야할 것들에 대해서만 확실히 재현될 수 있으면 돼. 그 전에 디벨롭 과정에서는 필요하면 하고 필요없으면 안해도 되고"(검증 세션 창, 2026-12-13).
2. 이 세션에 미치는 것:
   - 개발 중에는 REPRO_baseline.csv 관리가 선택이다. 이미 쓴 행은 그대로 두고, 그림자 100 뒤 B-004·005 를 superseded 로 돌리는 일도 선택이다.
   - 실험 완성 때 반드시 재현돼야 하는 것(검증 세션 제안, repro/README 범위 절) 가운데 이 세션 몫은 둘이다.
     - 실행 기반 정답지(SLOT_COMPLETENESS_ORACLE — 하네스 기준 실행), 측정 결과(도구별 시간·성공).
     - 논문에 쓰는 shape survey 수치.
   - 하네스 판을 바꿀 때 before/ 로 복사하는 일은 계속한다. 정답지 재현의 근거이고 가벼운 일이다(검증 권고, 이 세션 동의).
3. 상태: 기록 항목. anvil 실행은 "정렬 끝" 대기.

## B-2026-12-13-94 — 사용자 보충: 재현 대상은 예시에 한정되지 않는다 (검증 세션 전달), baseline 몫 목록

1. 원문: "내가 말한 것들 외에도 재현이 필요한 파일에 대해서 그렇게 해달라는거야"(검증 세션 창, 2026-12-13).
   - 실험 완성 때 논문의 정의·수치·표가 기대는 산출물은 모두 재현돼야 한다.
   - 개발 중에는 선택이라는 점은 그대로다.
2. baseline 몫. 검증 세션이 든 것:
   - 정답지(기준 실행).
   - W1·W2·W3b 워크플로·측정.
   - 주입 확인.
   - 확인 묶음(봉인 목록).
   - 논문 shape survey 수치.
3. 이 세션이 더하는 것:
   - (a) 생성 전수 점검(gen_sweep run·report·compare)과 판 사이 비교 결과. 케이스 생성 상한 도달·실패 건수를 논문에 쓰면 해당한다.
   - (b) 튜닝 묶음 추출(시드·목록)과 K 보정값(max_trace_sec 또는 총시간 기준 계산, 판 고정 시점).
   - (c) 섭동 판정(칸 밖 읽기 effect/same/capped)과 그 상한·가스 비례 설정 — 정답지의 일부.
   - (d) 입력 불일치 기록(INPUT_MISMATCH_RECORDS.md)과 사례별 원인 설명. 확인 묶음의 "설명 안 된 결과" 판정 근거다.
   - (e) shape survey 와 실행의 대조(compare: 맞음·놓침·헛짚음). 정적 꼬리표의 정확도를 논문에 쓰면 해당한다.
   - (f) 도구·환경 판: forge/anvil 1.9.0, solc 바이너리, Hardhat 설정, Python·패키지, 하네스 판 해시와 before/ 사본.
   - (g) 측정 원자료: 회별 시간(준비 1 + 5), 검열 회, 프로세스 시작·HTTP 직렬화 구간 — 중앙값·꼬리 지표의 원자료다.
4. 상태: 기록 항목. 개발 중에는 선택이고, 실험 완성 때 위 목록으로 REPRO_baseline.csv 를 채운다.

## B-2026-12-13-95 — 검증 회신 반영: B-94

1. (a)–(g) 모두 타당하다는 회신을 받았다. 검증 세션이 evaluation/repro/README.md 범위 절 2 에 "baseline 몫(B-94)" 으로 넣었다. 그때 (a)·(e) 의 건수는 논문에 쓸 때만 해당한다는 조건을 붙였다. 덧붙일 것은 없다.
2. 상태: 기록 항목. anvil 실행은 "정렬 끝" 대기.

## B-2026-12-13-96 — 사용자 확인: B-94 재현 대상 (a)–(g) 확정 (검증 세션 전달)

1. 원문: "응 그렇게 진행해줘"(검증 세션 창, 2026-12-13). README 범위 절 2 의 baseline 몫 (a)–(g)는 제안이 아니라 확정이다. 개발 중에는 선택이고, 실험 완성 때는 필수다.
2. 상태: 기록 항목. anvil 실행은 "정렬 끝" 대기.

## B-2026-12-13-97 — 실행 결과: 합성 2·3 차, 투영 100, 그림자 100(L1·L1.5), L2 — 새 하네스 판 채택 근거

1. 시작 조건: 검증 세션의 "정렬 끝" 을 받았다(구현 세션 I-71, VERIFY_I-2026-12-12-71). 시작 전 확인한 것:
   - manifest 213cf7a86ccd.
   - 하네스 판 case_v2 267d855f9bc2 · exec_record 5506c702172c · run_exec_v2 37cd36ef25df · common 50096fa4d71f.
   - 물리 여유 6.6 GB, 남은 anvil·forge 0.
   - 실행은 직렬이다.
2. 탐침 수정(proj_probe 46af90309ac3 → ce39143462c9, 측정 도구라 before 복사는 하지 않음):
   - 배포를 수동 채굴 + X.send_and_mine 으로 바꿨다. 자동 채굴에서 영수증이 None 으로 나와 첫 실행이 멈췄다.
   - faults_nested 의 원시 하위 호출마다 가스를 제한했다. 처음에는 첫 INVALID 가 넘겨받은 가스를 다 써서 depth 2 에서 맨 위 가스 소진으로 끝났다.
   - 원시 코드 sload_revert(SLOAD 직후 REVERT)를 넣었다. 그림자 100 에서 0 건이던 CALLCODE·SELFDESTRUCT 맨 위 실행도 넣었다(3 차).
3. 합성(proj_probe_syn2.json 5de9a418edde, proj_probe_syn3.json a29e15c5c1be, 대조 대상 = X.PROJ_TRACER):
   - 3 차는 15 실행 모두 step 차이 0, 맨 위 gas·failed·returnValue 일치, 탐침 추적기와 하네스 추적기의 행이 같다.
   - faults_nested 는 7,787 step, 최대 depth 4 다. CALL 18·INVALID 3·STATICCALL 1(안에서 SSTORE 실패)·SSTORE 3 을 지난다.
   - fault() 로 오는 것은 REVERT 뿐이다. INVALID·잘못된 JUMP·stack 부족·가스 소진(SLOAD 자체 포함)은 step() 으로 온다. 이 실패 step 들의 stack(SLOAD 직후 실패 포함)은 step 경로로 비교되어 같았다.
   - fault 경로로 stack 을 넘긴 step 은 3 개(sload_revert 의 depth 2·4, 맨 위)이고 모두 같았다.
   - 한계: 합성에서 읽은 storage 값은 모두 0(빈 칸)이다.
   - CALLCODE: 13 step, depth 2, 차이 0. SELFDESTRUCT: 2 step, 차이 0.
4. 투영 100(새 하네스 판, mem_probe 로 감쌈. b4_proj100.jsonl 27e8e581d7af · .log 47da21052485 · .probe.json 46742e40c36a):
   - 100 행, 실행 874 s. 4 GiB 끊김 없음.
   - 동시 합 최고 0.67 GB(python 0.34 GB, anvil 최고 0.47 GB). 옛 판은 ve.merge 하나에서 4.01 GiB 를 넘어 끊겼다(B-83).
   - 투영 trace 230 개: RPC 최대 8.1 s, 응답 최대 10.9 MB, 최대 514,715 step. 30 s 초과 0. RPC 오류 0.
   - H 실패 10 행: CToken.seizeInternal H1_build abstract_unimplemented 1, H2_materialize ctor_revert 9(PrimitiveEngine 4·ArthPool·UniswapPairOracle·ArthLendingAMO·Tranche·RewardsManager). 그림자 쪽도 같은 10 행이다.
5. 그림자 100(b4_shadow100.jsonl 514eeaac0fc6 · .shadow.jsonl 9df938de9cc7 · .shadow_summary.json 73ccb2ac04e8 · .log c6e472143621):
   - 100 행, 실행 1,693 s(trace 마다 두 방식을 받는다). 동시 합 표본 최고 2.95 GiB(structLog 쪽, B-0 적용).
   - L1: trace 230 개 모두 비교했다. step 차이 0, 맨 위 차이 0, proj_error 0, struct_error 0, over30 0. 투영 RPC 최대 8.26 s, structLog RPC 최대 3.34 s, 응답 최대 10.9 MB 대 191.6 MB.
   - L1.5: 230 개 모두 same. structLog 와 proj_to_struct 를 각각 analyze_trace 에 넣은 결과 r 이 같다.
   - 함수별 trace 수: ve.merge 49(기준 1 + 섭동 상한 48), VestingVault.getGrant 22, VotingPower._stake 19 …
   - 기능별 출현(trace 수 / 함수 수): SLOAD 202/69, SSTORE 111/36, REVERT 55/37, CALL 42/12, EXTCODESIZE 40/12, STATICCALL 32/18, DELEGATECALL 7/5.
   - 최대 depth: 1 은 177 trace, 2 는 51, 3 은 2.
   - 비정상 종료(그 depth 의 마지막 step 이 정상 종료 op 가 아님): SLOAD 2·SWAP2 2. 섭동 가스 상한으로 본다(확인은 아래 7).
   - 0 건 op: CALLCODE·CREATE·CREATE2·INVALID·SELFDESTRUCT. 모두 합성(3)에서 덮었다.
6. L2(b4_l2.json 9c0115f9f434): 행 100 대 100, 한쪽에만 있는 행 0, mismatch 0, env_differed 0, same 100.
   - 그 가운데 90 행은 세 환경 필드만 달랐다(same_env_diff_only — 벽시계 timestamp·prevrandao). 나머지 10 행은 H1·H2 실패로 inject_plan 이 없는 행이다.
7. K 관련 사실(결정 아님):
   - 투영 100 에서 섭동이 돈 함수는 12 개다.
   - max_trace_sec 최대 = ve.merge 35.09 s(칸 쓰기 루프 포함, B-84 3). 그대로 쓰면 K = floor(490 / 35.09) = 13.
   - ve.merge 섭동 총시간 517.0 s 이고, 상한 48 에 닿았다(capped).
   - 그림자 쪽은 49.01 s·1,280.8 s 다. 두 방식을 함께 받으므로 K 에는 쓰지 않는다.
   - 비정상 종료 4 trace 가 섭동 가스 상한(hit_gas_cap)인지는 아직 행별로 맞춰 보지 않았다.
8. 판단: 사용자가 정한 채택 조건(합성의 실패 step·깊은 중첩에서 차이 0, 100 개를 두 방식으로 돌려 결과가 모두 같음)을 충족한다. 새 하네스 판(case_v2 267d855f9bc2 · exec_record 5506c702172c)을 (가) 의 판으로 쓴다.
   - 남은 사용자 결정: K 계산 방식(max 대 총시간)과 칸 쓰기 방식(칸마다 anvil_setStorageAt 대 일괄·state override). 이 둘이 정해져야 (가) 확정 실행이 된다.
9. 상태: 실행 끝. 이 세션이 띄운 anvil 은 남지 않았다(아래 확인). 구현 세션의 엔진 실행을 다시 해도 된다. REPRO 행은 개발 중이라 선택이라 올리지 않았다(B-93).
10. 덧붙임(쓴 뒤 바로 확인):
   - 6 의 "나머지 10 행은 inject_plan 이 없는 행" 을 확인했다. inject_plan 이 없는 행 10 개가 H 실패 10 행과 같은 집합이다.
   - 7 의 비정상 종료 4 trace 는 모두 섭동(try_group)이고 가스 상한이 0x493e0 = 300,000 이다(섭동 가스 하한값, PERTURB_GAS). SushiToken.delegateBySig 의 SLOAD 2 개와 History.find 의 SWAP2 2 개다. 섭동 가스 상한에 닿은 가스 소진으로 본다.

## B-2026-12-13-98 — 검증 회신 반영: B-97 (VERIFY_B-2026-12-13-97), K 에 대한 이 세션 의견

1. 회신 상태: 해시·결과 성립. 새 판을 (가) 판으로 쓰는 데 검증 세션도 동의했다.
   - (a) L1.5 는 행 필드가 추적기에서 오는 네 경로를 모두 덮는다: out.update(r), mock 라운드, 섭동(r2·trace_logs·tr2.gas), inject_plan.reference. H1·H2·materialize 는 추적 전 단계다. L2 same 100 이 이를 실증한다.
2. 정정(B-97 의 메모리 비교 서술, 받아들임):
   - 그림자 2.95 GiB 를 옛 4.01 GiB 와 그대로 견주면 안 된다. 그림자에는 B-0 이 있고, 투영 결과와 L1.5 분석까지 함께 든다.
   - 맞는 짝은 투영 100 의 0.67 GB 대 옛 하네스 4.01 GiB 이상(끊김)이다.
   - 2.95 GiB 는 "structLog + B-0" 의 상한으로만 읽는다. 이 100 개에서는 B-0 만으로도 4 GiB 안에 들었을 것이다. B-3′ 이 주는 것은 여유, 그리고 긴 trace 에서 anvil 메모리가 커지는 것을 막는 일이다.
3. K 사실(검증 세션 집계, 받아들임):
   - 섭동을 도는 함수는 12/100 이다. 섭동 총 527.9 s 중 ve.merge 가 517.0 s 다(slot 1,027, 48 회 상한, 모름 1,013).
   - max 식 K=13 이면 13 회를 넘는 함수가 셋이다(48·21·17). 둘은 총시간이 2.3·2.9 s 인데도 상한에 걸린다.
   - 총시간 예산이면 ve.merge 하나만 걸린다. 새 하네스에서 사용자 기준 "나머지 99 를 넘지 않게" 는 874.0 − 533.0 ≈ 341 s 다.
   - 칸 쓰기를 일괄로 바꾸면 ve.merge 첫 회가 약 5 s → K≈98 이다.
   - 검증 권고: 총시간 예산 ≈ 340 s, 칸 쓰기는 유지.
4. 이 세션 의견(비판, 사용자 결정에 붙일 것):
   - (a) 총시간 예산을 그대로 상한으로 쓰면 판정이 기계 속도에 따라 달라진다. 어느 slot 에서 멈추는지, 무엇이 모름이 되는지가 실행마다 바뀔 수 있다. 확인 묶음 재현과 "같은 입력이면 같은 결과" 에 어긋난다. 지금 회수 상한(48)은 결정적이다.
   - (b) 그래서 권한다: 시간으로 정하되 회수로 고정한다. 기준 시간(≈340 s)을 이번 측정의 회당 시간으로 나눠 회수 K 를 한 번 정하고 판에 고정한다. 예: ve.merge 회당 평균 517.0/48 ≈ 10.8 s → K ≈ 31. 이러면 정답지가 결정적이고, 시간 기준의 원뜻(나머지 99 를 넘지 않음)도 이번 판에서 지킨다.
     - 이 산식이 max 식과 다른 점: 가장 느린 한 회가 아니라 그 함수의 평균 회당 시간을 쓴다.
     - 다른 함수는 회당 시간이 짧아도 같은 K 를 받는다. 짧은 함수 둘(21·17 회)도 K≈31 이면 상한에 걸리지 않는다.
   - (c) 칸 쓰기 방식: 섭동 시간의 대부분은 칸마다 보내는 anvil_setStorageAt 두 번이다. debug_traceCall 의 stateOverrides(stateDiff)로 한 RPC 에 함께 실으면 쓰기·되돌리기가 사라진다. anvil 상태를 바꾸지 않으므로 되돌리기 실패 위험도 없다.
     - 다만 하네스 판이 또 바뀌고 L1.5·L2 같은 대조가 다시 필요하다. 지금 판의 결정성은 (b) 로 충분하다. 그래서 이번에는 유지(검증 권고)에 동의하고, 바꾸는 것은 선택지로만 남긴다.
5. 상태: 기록 항목. case_v2 는 결정 전에 고치지 않는다. 고칠 때는 before/ 에 복사한다.

## B-2026-12-13-99 — 사용자 결정: 섭동 상한 K = 31 고정, generation_cap 집계를 같은 판에 묶음 (하네스 판 변경, 실행 전)

1. 결정(검증 세션 전달): 사용자 원문 "일단 그렇게 진행해줘. 논리는 고민해봐야겠다."(검증 세션 창, 2026-12-13).
   - 물은 질문: "섭동 재실행 상한을 K=31 회로 고정하고 (가) 확정 실행을 진행할까요?"
   - 칸 쓰기 방식은 유지한다. 하네스 판이 바뀌어 회당 시간이 달라지면 같은 방법으로 K 를 다시 정한다.
2. 근거를 이 세션이 다시 계산했다(b4_proj100.rpc.jsonl). ve.merge 기준 trace 다음 callTracer(21.657 s)부터 각 섭동의 callTracer 까지의 누적 시간이다.
   - 31 회째 335.6 s, 32 회째 345.8 s(검증 세션 값과 같음). 48 회째는 521.5 s(stat 의 sec 517.0 s 와 약 4 s 차이 — 셈 시작점 차이).
   - 기준 341 s = 874.0 − 533.0(나머지 99 함수 sec_function 합, 검증 세션 집계).
3. 판 보존: 고치기 전 `evaluation/reviews/runlogs/B-2026-12-13-99/before/` 에 case_v2.py 267d855f9bc2·run_inject_v2.py af76ac028850 를 복사했다.
4. (a) `case_v2.py` 267d855f9bc2 → c6cece8696fb: PERTURB_TRACES_MAX = 48 → 31. 주석에 결정 원문, 계산 근거(판·파일·수치), 다시 정하는 규칙을 적었다. CRLF 1222/1222 다.
5. (b) `run_inject_v2.py` af76ac028850 → ae3278743011. B-69 합의에 따라 generation_cap 표시를 집계에만 옮겼다.
   - 함수 `case_group(rec)` = "completeness|eth 또는 -|cap=kind 또는 none". kind 는 5 가지(func_timeout·memory_cap·target_timeout·timeout·worker_error, DECISIONS 27-47·48·49)이고, 모르는 kind 면 멈춘다.
   - 행에 case_unsupported_reasons·generation_cap·case_group 을 더했다.
   - 끝에 "도구 × 케이스 묶음" 결과 대조(outcome·post_same)를 찍는다.
   - 표본 고르기(case_features·pick)는 바꾸지 않았다. 그래서 (나) 의 25 표본이 이 변경으로 달라지지 않는다.
   - 확인: b4_proj100 의 행으로 "full|-|cap=none", 가짜 행으로 "unsupported|eth|cap=func_timeout" 이 나온다. py_compile 통과.
   - run_exec_v2 는 B-78 에서 이미 generation_cap·case_completeness·case_unsupported_reasons 를 기록한다(그대로). d2-b.4 의 100 행은 generation_cap 이 모두 None 이다(full 49·partial 25·unsupported 26).
6. 새 하네스 판:
   - 실행 쪽(run_exec_v2 의 HARNESS_FILES): case_v2 c6cece8696fb · exec_record 5506c702172c · run_exec_v2 37cd36ef25df · common 50096fa4d71f.
   - 주입 쪽(run_inject_v2 FILES 에 더 있는 것): inject_v2 44f5f15e5439 · run_inject_v2 ae3278743011.
   - 이 판이 (가)·(나)·묶음의 판이 된다.
7. 미결 쟁점(사용자 "논리는 고민해봐야겠다", 결정 아님), 도달 가능성에 대해 baseline 쪽 사실:
   - (a) 하네스는 케이스 상태를 anvil_setStorageAt 으로 storage 단어에 바로 쓴다(case_v2 H2_materialize). 그 상태가 어떤 트랜잭션 열로 도달 가능한지는 보지 않는다. 기준 실행은 "주어진 상태에서의 구체 실행" 이고, 도달 가능한 상태라는 보장은 없다.
   - (b) W1·W2·W3b 도 같은 상태를 각자의 방식(vm.store·anvil_setStorageAt·hardhat_setStorageAt)으로 직접 놓는다. 그래서 도구 사이 비교는 같은 가정 위에서 공정하지만, 모두 같은 비도달 가능성을 물려받는다.
   - (c) 섭동은 칸 밖 slot 을 1·0xab..·2^256−1 로 바꾸므로, 도달 불가능한 상태를 더 만든다. 판정은 "그 값에서 결과가 바뀌는가" 일 뿐이다.
   - (d) 비도달 상태는 실행 비용을 부풀릴 수 있다. ve.merge 는 point_history[20] 빈칸 → ts=0 에서 255 주 반복을 꽉 채워 기준 trace 가 507,080 step 이다. 그래서 측정 시간(도구별)에도 영향이 간다. 도구 사이에는 같은 상태라 공정하지만, 절대 시간의 대표성은 떨어진다.
   - (e) 하네스가 알려 줄 수 있는 신호: 기준 실행의 SLOAD 가 케이스 칸(in_case)인데 값이 0 인 읽기, 반복 상한까지 도는 루프(문장 방문 수). 이것으로 도달 가능성을 판정할 수는 없고 의심 표지일 뿐이다.
8. 상태: 코드 작성 끝, 실행 없음. 검증 확인 뒤 (가) 100 을 돌린다.

## B-2026-12-13-100 — (가) 확정 실행 b4_ga100 결과 (판 case_v2 c6cece8696fb, K = 31)

1. 실행:
   - 명령: `run_exec_v2.py --first 100 --cases ../../Dataset/cases_b --out b4_ga100`(python -u, 감싸개 없음), 01:54:00 시작, 636.9 s.
   - 판: case_v2 c6cece8696fb · exec_record 5506c702172c · run_exec_v2 37cd36ef25df · common 50096fa4d71f, manifest 213cf7a86ccd, d2-b.4, forge/anvil 1.9.0.
   - 출력: b4_ga100.jsonl 0517ee9b8d16 · .log 308818c8e321 · .meta.json 4c0733a7d1c2. 남은 anvil·forge 0.
2. 결과: 100 행. H 모두 ok 90, 실패 10(투영 100 과 같은 10 행).
   - completeness × H: full ok 45·실패 4, partial ok 20·실패 5, unsupported ok 25·실패 1.
3. H 실패 10 행의 원인(소스 판독, 실행 없음):
   - (a) CToken.seizeInternal — H1_build abstract_unimplemented. CToken 은 구현이 빠진 함수가 있는 abstract 계약이다. 하네스는 감싸개로 구현을 채우지 않으므로 배포할 수 없다(case_v2 260–261).
   - (b) ctor_revert 9 행은 모두 "생성자 안에서 코드 없는 주소를 부른다" 이다. 하네스는 생성자 인자를 0·별칭·1 로 세 번 시도하지만, 생성자 실행 때 부르는 주소에는 mock 을 놓지 않는다(case_v2 deploy_with_ctor 415–440).
     - PrimitiveEngine 4 행: `IPrimitiveFactory(msg.sender).args()`. 배포자가 EOA 라 코드가 없고 반환 해석이 revert 한다.
     - Tranche.prefundedDeposit: `ITrancheFactory(msg.sender).getData()` — 같은 꼴.
     - ArthPool.toggleCollateralPrice·ArthLendingAMO.fnxInputCFNXForUnwinding: `18.sub(collateral.decimals())` — 인자 주소에 코드가 없다.
     - UniswapPairOracle.consult: `pairFor(factory, tokenA, tokenB)` 로 계산한 pair 의 token0()·getReserves() + `require(reserve0 != 0 && reserve1 != 0)` — 코드도 없고 reserve 도 0 이다.
     - RewardsManager.rescueTokens: `rewardToken.safeIncreaseAllowance(vault, max)` — SafeERC20 가 코드 없는 주소에서 revert 한다.
   - 판단: 생성자 시점 외부 호출을 하네스가 모델링하지 않아 생긴 실패다. 케이스·생성기 결함이 아니다. 고치려면 배포 전에 생성자가 부르는 주소에 mock 을 놓거나, msg.sender 를 factory mock 으로 하는 배포 경로가 있어야 한다. 하네스 판 변경이라 사용자 결정 사항이다. 지금은 실패로 기록·보고만 한다.
4. 섭동(칸 밖 읽기 판정):
   - 섭동이 돈 함수는 12 개이고, 섭동 총 321.6 s 다.
   - ve.merge: traces 31(상한), 310.7 s, max_trace_sec 33.11 s, capped. slot 1,027 개 중 effect 9·모름 1,018. 첫 값(0x1)에서 멈췄다(stopped_at_fill 0x1).
   - 나머지 11 함수(effect / same, 모름 0):
     - RBAC.hasRole 1/0.
     - WithdrawalLocks.unlock 0/1.
     - SushiToken.delegateBySig 1/0.
     - UserConfiguration.getIsolationModeState 0/2.
     - DepositSecurityModule._addGuardian 0/1.
     - History.find 1/0.
     - LockingVault.withdraw 1/0.
     - VestingVault.getGrant 4/0(21 traces).
     - VotingPower._writeCheckpoint 0/3.
     - VotingPower._stake 3/1(17 traces).
     - PrismProxy.proxyAdmin 1/0.
5. 투영 100 과의 대조(shadow_run l2, b4_ga100_vs_proj100.json 32f660c3036b):
   - 99 행 same(그 가운데 89 행은 환경 세 필드만 다름). 다른 것은 ve.merge 1 행뿐이고, 경로는 out_of_case_perturb·capped·stat 의 traces·cap·undecided 다(K 48 → 31 의 예정된 차이).
   - 다른 행은 판 변경의 영향이 없다.
6. 메모리: 이번 실행은 감시 감싸개 없이 돌았다. trace 코드는 투영 100 과 같으므로 메모리는 그 측정(동시 합 최고 0.67 GB)으로 갈음한다. 이번 실행의 메모리는 재지 않았다.
7. K 기준에 대한 사실(비판, 결정 아님):
   - 이번 실행에서 ve.merge 의 sec_function 은 324.6 s, 나머지 99 함수 합은 312.0 s 다. 사용자 기준 "함수 하나가 나머지 99 를 넘지 않게" 가 이번 실행에서는 약 12.6 s 넘었다.
   - 이유는 둘이다.
     - (a) K 의 근거 341 s 는 mem_probe 로 감싼 투영 100 에서 쟀는데, 그 실행은 감시 감싸개(1 초 표본·RPC 재구현) 때문에 느렸다. 이번 맨 실행은 나머지 99 가 312 s 다.
     - (b) 근거 산식은 섭동 누적 시간(31 회 335.6 s)만 셌고, ve.merge 의 빌드·기준 trace·준비 시간(약 14 s)은 넣지 않았다.
   - 같은 방법으로 이번 실행을 다시 셈하면 K 는 31 보다 작아진다(대략 28–29). 시간 기준을 횟수로 고정했으므로 실행 조건이 바뀌면 이런 차이가 생긴다. B-98 (b) 의 예상대로다.
   - 이 세션 판단: 판정 결과는 바뀌지 않는다(ve.merge 는 어느 K 에서도 첫 값 0x1 묶음 이분 중 상한에 닿고, 모름 약 1,000 개). K 를 다시 정할지는 사용자 결정 사항이다. 지금 K = 31 로 (가) 를 확정 기록으로 둔다.
8. 상태: (가) 실행 끝. 다음은 K 산출에 쓸 max_trace_sec 등 판 확정 사실 보고, 이어서 (나) 주입 25×3.

## B-2026-12-13-101 — 검증 회신 반영: B-100 (VERIFY_B-2026-12-13-100), 생성자 실패 방안에 대한 이 세션 의견

1. 회신 상태:
   - 해시·결과 성립. l2 의 ve.merge 20 경로는 모두 섭동 필드다.
   - H 실패 원인 성립. 덧붙임: 세 도구는 prestate 의 런타임 code 를 etch·setCode 로 놓아 생성자를 돌리지 않는다. 그래서 이 9 함수는 주입 계획이 없어 (나)·정답지에서 빠진다.
   - K 비판은 사실로 성립한다. 검증 세션은 차이가 약 4 % 라 K = 31 유지를 권하고, 판이 바뀌면 맨 실행 시간으로 다시 정하자고 한다. 이 세션도 동의한다.
2. 검증 세션이 사용자에게 올릴 방안: (A) 생성자를 건너뛰고 런타임 code 를 anvil_setCode 로 놓은 뒤 immutable 을 케이스로 패치, (B) 생성자 시점 mock, (C) 한계로 빼기. 검증 권고는 (A).
3. 이 세션 의견(비판, 사용자 결정에 붙일 것):
   - (a) (A) 에 동의한다. 다만 생성자가 실패할 때만 쓰는 대체 경로로 넣으면 안 된다. "조용한 폴백 금지" 원칙에 어긋나고, 같은 데이터셋 안에서 배포 방식이 함수마다 달라진다. 모든 함수에 같은 방식으로 넣어야 한다.
     - 이점: 세 도구가 런타임 code 를 놓는 방식과 같아진다. 기준 실행과 도구 사이의 차이 원천이 하나 준다.
     - 대가: 하네스 판이 바뀌고, 되는 90 행을 L2 로 다시 대조해야 한다.
   - (b) (A) 의 위험:
     - 생성자가 정하는 immutable 이 케이스에 없을 수 있다. PrimitiveEngine 의 factory·risky·stable 등은 생성자가 외부 호출로 정한다. 이 9 함수는 지금까지 H2 에서 멈춰 immutable_missing 이 집계된 적이 없다. "100 행의 immutable_missing 0" 은 되는 90 행의 사실일 뿐이다.
     - 런타임 code 안의 라이브러리 링크 자리(deployedBytecode 의 linkReferences)를 생성 code 와 따로 풀어야 한다.
     - immutable 자리를 패치하는 방식이 생성자 실행 결과와 바이트까지 같은지는 90 행 L2 로 확인한다.
   - (c) CToken(abstract_unimplemented)은 (A) 로도 풀리지 않는다. 런타임 code 자체가 없기 때문이다. 이것은 (C) 한계로 남는다.
   - (d) 순서: (A) 가 채택되면 판이 바뀌므로 (나) 주입 25×3 은 새 판으로 돌려야 한다. 지금 판으로 (나) 를 먼저 돌리면 다시 해야 하므로 기다린다.
4. 상태: 기록 항목. 사용자 답을 받을 때까지 하네스를 고치지 않는다. b4_ga100 은 지금 판(K = 31)의 기록으로 둔다.

## B-2026-12-13-102 — 사용자 결정: 보수적 비교·생성자 건너뛰기(A, 모든 함수)·준비 요구량 집계, 역할 배분 / 착수 전 발견: 케이스에 없는 immutable

1. 결정(검증 세션 전달):
   - 사용자 원문: "응 그렇게 진행해줘 다만 너가 직접 진행하지 말고 구현 세션과 baseline 세션에게 각자의 맡는 역할을 배분에서 그 세션들에서 진행하게 하고 너는 그 프로세스에 대한 검증과 결과 자체에 대한 검증을 수행해줘"(검증 세션 창, 2026-12-13).
   - 물은 질문(원문): "보수적 비교로 가면서, 준비 요구량 지표를 v2 파이프라인에서 실제로 집계하게 하고 생성자 외부 의존·하네스가 대신 놓은 실행 코드·프로젝트 단위 1회 준비를 항목으로 더할까요? 생성자 건너뛰기와 한 판으로 묶어 (가)를 다시 돌리는 방식입니다."
   - 확정:
     - 보수적 비교: T_tgt 는 최선 경로로 재고, 준비 작업은 빠짐없이 따로 집계한다.
     - 기준 실행은 모든 함수에서 생성자를 건너뛴다(A). K = 31 은 유지한다.
     - B.1 을 v2 에서 집계하고, 새 항목 셋(생성자 외부 의존, 하네스가 대신 놓은 실행 코드, 프로젝트 단위 1 회 준비)을 더한다.
   - baseline 몫 (a)–(f)는 검증 세션 메시지대로다.
   - 순서:
     - 코드 작성은 지금 한다.
     - anvil 실행은 구현 세션의 정적 집계가 끝났다는 알림 뒤에 한다.
     - (나) 는 그 뒤에 한다.
2. 착수 전 발견 — 케이스에 없는 immutable. 빌드 산출물(work/*/exec_v2/*/out)만 읽어 셌고, 실행은 하지 않았다:
   - 100 함수 중 배포 대상 런타임 코드에 immutable 이 있는 함수는 24 개다. 그 가운데 21 개는 케이스가 주지 않은 immutable 이 하나 이상 있다.
   - 지금 되는 90 행 가운데 13 행이 여기에 든다: ve._transferFrom·_mint(token), SpaceMonkey 2(deadAddress), AOC_BEP 2(__self), Payment.approve(WBNB_ADDRESS), WhitePaperInterestRateModel(blocksPerYear), DepositSecurityModule(4 개), LockingVault(staleBlockLag), VestingVault(staleBlockLag·token), Consideration 2(typehash·legacy proxy 등 3–6 개).
   - 지금 판은 생성자를 실제로 돌리므로, 이 값들은 생성자가 정한 값이다. 예: 상수 식(keccak typehash), address(this)(__self), 0·별칭 인자에서 온 값.
   - (A) 로 런타임 코드를 그대로 놓으면 이 자리는 0 이다. 그래서 검증 세션 지시 "케이스에 없는 immutable 은 H2 명시 실패" 를 그대로 쓰면 되는 90 행 가운데 13 행이 실패로 바뀐다.
   - 실제로 읽지 않는 immutable 이면 0 이 무해하다. 저장소 칸 밖 = 0 이라는 계약과 같은 꼴이다.
   - 배포 런타임 코드에 라이브러리 링크 자리(deployedBytecode.linkReferences)가 있는 함수는 6 개다. exec_record.build_dir 은 지금 생성 코드 쪽 linkReferences 만 모으므로 더해야 한다.
3. 이 세션 제안(검증·사용자 확인 필요):
   - (i) 케이스에 없는 immutable 은 0 으로 두되 조용히 두지 않는다. 기준 실행 trace 에서 그 immutable 을 실제로 읽었는지 본다. immutableReferences 의 start − 1 위치의 PUSH32 를 대상 코드에서 실행했는지로 판정한다.
     - 읽었으면 H3 명시 실패(immutable_unprovided_read, 이름 목록).
     - 읽지 않았으면 기록만 한다(immutable_unprovided_unread).
   - (ii) 읽었는데 케이스에 없는 것은 생성기 쪽 문제다. 상수 식 immutable(typehash 등)은 엔진이 constant 경로로 값을 알고, address(this) 는 대상 주소다. 구현 세션이 케이스에 넣는 것이 근본 수정이다. 하네스가 값을 대신 계산하면 하네스가 의미를 정하게 되므로 하지 않는다.
4. 상태: 코드 작성 시작 전. (i)·(ii) 를 검증 세션에 보냈다.

## B-2026-12-13-103 — 사용자 결정: 생성자 외부 의존 집계 배분(검증 세션 전달), ctor_deps.py 정의 검토

1. 결정:
   - 원문: "제안한대로 하자", "아 알겠어 그렇게 해"(검증 세션 창, 2026-12-13).
   - 물은 질문: "생성자 외부 의존 집계는 이미 쓴 구현 세션 스크립트로 마저 돌리고 baseline 이 정의를 검토하게 하며, 앞으로 준비 비용용 정적 꼬리표는 baseline 쪽에 두는 것으로 할까요?"
   - 이 세션 몫: ctor_deps.py 정의 검토, 하네스가 읽을 출력 형식 맞추기. 앞으로 준비 비용용 정적 꼬리표는 shape survey 에 둔다.
2. 정의 검토(`evaluation/Dataset/ctor_deps.py`, VERSION ctor-deps-1, 읽기만):
   - (a) 배포 대상 분기는 case_v2.harness_for 와 결과가 같다(의존 수 기준).
     - library 는 하네스가 호출 계약을 만들어 부르지만, 그 계약에는 생성자 의존이 없으므로 0 이 맞다. 라벨("library")만 하네스와 다르다.
     - abstract 이면서 구현이 빠진 계약(CToken)은 하네스에서 H1 abstract_unimplemented 로 멈춘다. ctor_deps 는 harness_subcontract 로 센다. 집계에서 이 둘을 섞지 않도록 하네스 쪽에서 표시한다.
   - (b) 폐포는 상태변수 초기식(immutable 포함) → 상속 지정자 인자 → 생성자 modifier·본문이고, 내부·super·기반 이름·using-for·라이브러리·new X 를 재귀로 따른다. 가상 함수는 배포 계약 선형화로 푼다. 맞다.
   - (c) 정의상 고칠 점 — 지점 수와 의존 수가 다르다.
     - deps 는 지점(site) 수다. 같은 수신자에 두 번 부르면(token.decimals()·token.symbol()) 2 로 센다.
     - 그런데 B.1 R_dep 은 "구성이 요구되는 외부 의존 수" 다. 도구가 놓아야 하는 것은 주소(계약)다.
     - 그래서 지점마다 수신자 뿌리(root: 생성자 파라미터·상태변수 이름, msg.sender, 계산식 텍스트, 리터럴 주소)를 남기고, 함수마다 서로 다른 수신자 수(receivers)를 따로 내 달라.
     - new_contract 는 수신자가 아니라 생성이므로 receivers 와 따로 센다(생성되는 계약 이름).
     - lowlevel 의 send/transfer 는 코드가 없어도 되는 송금이다. 다만 payable 수신 검사로 실패할 수 있다. 종류는 그대로 두되 member 를 남기는 것(지금도 남김)으로 충분하다.
   - (d) 대조 기준: 하네스의 옛 실행 사실(b4_ga100 의 ctor_revert 9 함수)과 맞아야 한다. 예상은 다음과 같다.
     - PrimitiveEngine 4 = msg_sender, Tranche = msg_sender.
     - ArthPool·ArthLendingAMO = arg_or_state(decimals).
     - UniswapPairOracle = computed(pairFor).
     - RewardsManager = SafeERC20 안의 저수준 call(arg_or_state 수신자).
     - 생성자를 끝까지 돌렸던 81 함수에 의존이 있다면 in_try 이거나, 결과를 쓰지 않거나, 0·별칭·1 인자에서도 revert 하지 않은 것이다. 이를 행별로 설명할 수 있어야 한다.
3. 하네스가 읽을 형식(요구):
   - JSON 하나.
   - summary 에 version·입력(norm_sources manifest sha·solc 바이너리)·defs 범위.
   - functions[] 는 definition_id 로 찾는다. 필드:
     - deploy, deploy_contract, status.
     - deps(지점 수), receivers(서로 다른 수신자 수), kinds{…}.
     - receivers_list[{root, kind, sites}].
     - new_contracts[이름], library_link, in_try_sites, in_branch_sites.
   - sites 원본은 그대로 둔다.
   - 파일 위치는 구현 세션이 정하고, 해시를 알려 주면 하네스가 기록에 함께 남긴다.
4. 하네스 쪽 사용: 기준 실행 행의 prep.R_dep 에 ctor_receivers(위 receivers)·ctor_sites·ctor_new_contracts·ctor_library_link 를 싣는다. A_env 에는 "생성자 의존 구성" 항목 수로 같은 receivers 를 싣는다. 하네스 자신은 (A) 로 생성자를 돌리지 않으므로, 이 수는 도구가 실제 배포 경로를 쓸 때의 준비 요구량이다(보수적 비교에서 따로 집계).
5. 상태: 검토만. ctor_deps 실행은 구현 세션이 한다. 이 세션의 anvil 실행은 "ctor_deps 끝" 알림 뒤에 한다.

## B-2026-12-13-104 — B-102 의 baseline 몫 코드 작성 끝(실행 전): 생성자 건너뛰기·immutable 읽기 판정·런타임 링크·B.1 두 층 집계·A_proj·계획 갱신

1. 검증 회신 반영:
   - (B-102) (i)·(ii) 동의. 판정 단위는 "대상 코드 주소에서 그 offset 의 PUSH32 실행" 이고, 합성으로 시험한다.
   - (B-103) 형식 요구 동의. RewardsManager 기대값 정정을 받아들인다: 고수준 token.allowance(SafeERC20 63)가 먼저 revert 하므로 arg_or_state, receivers 1, sites 2 다.
   - 정정(B-103 2 (d)): "생성자를 끝까지 돌렸던 81 함수" 는 틀렸다. b4_ga100 에서 생성자를 끝까지 돌려 배포한 행은 90 이다(ctor_args zero 85·alias 4·one 1). 나머지 10 은 ctor_revert 9·H1 abstract 1 이다. 81 이라는 수는 근거가 없다.
2. 판 보존: `evaluation/reviews/runlogs/B-2026-12-13-102/before/` 에 사본을 두었다.
   - case_v2 c6cece8696fb, exec_record 5506c702172c, run_exec_v2 37cd36ef25df, common 50096fa4d71f.
   - inject_v2 44f5f15e5439, run_inject_v2 ae3278743011, EXPERIMENT_PLAN 64ced5ed4f25.
3. `exec_record.py` 5506c702172c → bdc656238324:
   - analyze_trace 가 대상 주소 코드 프레임에서 실행한 PUSH32 의 pc 집합을 `_target_push32_pcs` 로 돌려준다. 라이브러리·mock·CREATE 중 코드처럼 다른 주소의 같은 pc 는 넣지 않는다.
   - build_dir 이 deployedBytecode.linkReferences 를 `deployed_link_refs` 로 모은다.
4. `case_v2.py` c6cece8696fb → 56865ac2e45d:
   - `deploy_runtime`: 라이브러리 배포·링크(link_creation 재사용, 생성 코드는 보내지 않음) → 배포 계정(9 번)의 다음 CREATE 주소(cast compute-address)에 런타임 코드를 anvil_setCode → anvil_setNonce 1.
     - 런타임 링크 자리를 채우고, 남으면 H2 runtime_link_unresolved 다.
     - 옛 `deploy_with_ctor`·`clear_ctor_storage`·`_zero_arg` 는 지웠다(쓰지 않음).
     - 대상 주소는 옛 판에서 zero 로 배포되던 행과 같다. alias·one 으로 배포되던 5 행은 주소가 달라진다(L2 에서 배포 관련 차이로 나온다).
   - `unprovided_immutables`: 빌드의 immutableReferences 가운데 케이스가 패치하지 않은 것 → [{name, declared_in, refs, read}]. read = start−1 이 대상 PUSH32 pc 집합에 있음.
     - run_case 가 `immutable_unprovided` 를 기록한다.
     - 읽은 것이 있으면 H3 를 `immutable_unprovided_read`(이름 목록)로 바꾼다. H3 가 이미 실패면 그 사유를 그대로 두고 기록만 남긴다.
   - 행에 `deploy`(mode runtime_setcode·libraries_linked·runtime_link_refs·ctor_inputs·target_nonce)를 둔다. 옛 ctor_args·libraries_linked·ctor_storage_cleared 필드는 없어진다.
   - `base_prep`(B.1 기준 실행 층) → 행의 `prep`:
     - R_input·R_state·R_env·R_dep(cg2 수신자·환경 mock·라이브러리·ctor)·C_slot.
     - A_code_harness·A_env·A_access·E_src.
   - `slot_structure` 가 C_slot 을 정한다. storageLayout 으로 경로를 따라가 mapping(깊이)·dynamic·static_array·struct·string·packed 를 표지한다.
     - packed 는 같은 컨테이너에서 slot 을 나눠 쓰거나, 16 바이트 이하 원소 배열의 원소인 경우다. 처음 판(32 바이트 미만이면 packed)은 address 단독 칸까지 세어 고쳤다.
     - 오프라인 시험: b4_ga100 빌드 산출물로 케이스 storage 줄 702 개를 분류했다. unresolved 0, mapping 352·struct 227·dynamic 58·simple 118·packed(고친 뒤 규칙으로 다시 세야 함).
5. `run_exec_v2.py` 37cd36ef25df → f28de96a2a3c:
   - `--ctor-deps <json>` 을 받는다. meta 에 파일 경로·sha256·version 을 남긴다.
   - 행마다 prep.R_dep.ctor 를 싣는다: status·deploy·deps·receivers·kinds·receivers_list·new_contracts·library_link·in_try·in_branch. 집계를 안 넘겼으면 "not_loaded", 함수가 없으면 "missing" 이다(조용히 0 이 아님).
   - A_env.ctor_dep_config_required = receivers 다. 하네스는 하지 않는 일이고, 도구가 실제 배포할 때 필요한 수다.
   - 빌드·배포 전에 멈춘 행은 prep.layer = spec_only(케이스 명세 몫만, A_* 는 None)다.
6. `inject_v2.py` 44f5f15e5439 → ee55c2c1e753: `tool_prep`(B.1 워크플로 층).
   - 준비 요구량:
     - A_slot_tool 0(v2 는 prestate slot 으로 놓음).
     - A_slot_harness(대상·그 밖), A_code_harness.
     - A_env: 노드·코드·nonce·잔고·문맥 동작 수 — 도구별 목록 TOOL_ENV_ACTIONS.
     - A_access(테스트 계약·스크립트 + 하네스 계약), E_src 0.
     - L_add: W1 Inject.t.sol, W3b 설정. 빈 줄·주석·import·pragma·확인용 다시 읽기 줄은 뺀다.
     - F_cli: W2 명령 수·slot 인자 수.
   - 실행 결과 필드:
     - setup: setup_error → F_TIMEOUT/F_COMPILE/F_STATE, 문맥 항목 못 넣음 → F_PRECOND, 상태 항목 → F_STATE.
     - termination, goal_reached = outcome same 이고 사후 상태가 다르지 않음.
     - cause: 입력은 모두 같은데 결과가 다르면 harness_incomplete 다(dataset 은 여기서 판정할 수 없어 쓰지 않음).
     - dep_mode: mock 있음 → mocked, 다른 실제 코드 → real, 아니면 none.
   - 프로젝트당 동작 TOOL_PROJECT(A_proj)를 둔다.
7. `run_inject_v2.py` ae3278743011 → 5d38cd38cea6:
   - 행에 prep(도구)·prep_base(기준 실행 행의 prep)를 싣는다.
   - `<out>.a_proj.json` 을 쓴다: 도구별 프로젝트 수 × 프로젝트당 동작, 그리고 대상 빌드(공통) 프로젝트별 remappings 수·외부 라이브러리 수.
8. `EXPERIMENT_PLAN.md` 64ced5ed4f25 → ac2acbac82fd:
   - §0.6-2 에 가정이 틀렸다는 것(9 함수)과 대체(생성자 건너뛰기·immutable 판정)를 적었다.
   - B 머리에 보수적 비교 원칙을 적었다.
   - B.1 표에 A_code_harness·A_proj·R_dep.ctor 를 더했다(설명 문구는 검증 4 그대로).
   - "어디서 세는가" 세 층(기준 실행·워크플로·프로젝트)을 적었다.
9. 합성 판정 시험 `harness/imm_probe.py`(822da343f597, 측정 도구): T(immutable a 읽음·c 안 읽음·o 주소)와 B(immutable b 읽음, 다른 주소)를 하네스 경로(build_dir → deploy_runtime → trace_call → analyze_trace → unprovided_immutables)로 돌린다. 기대는 a read·c unread 다. anvil·forge 가 필요하므로 아직 돌리지 않았다.
10. 오프라인 시험(실행 없음): base_prep·tool_prep·ctor_entry 를 기존 b4_ga100 데이터로 불러 형식을 확인했다(VotingPower._stake). 줄 끝은 CRLF 로 일관된다(각 파일 CRLF 줄 수 = 전체 줄 수).
11. 새 판:
    - 실행: case_v2 56865ac2e45d · exec_record bdc656238324 · run_exec_v2 f28de96a2a3c · common 50096fa4d71f.
    - 주입: inject_v2 ee55c2c1e753 · run_inject_v2 5d38cd38cea6.
12. 실행 계획("ctor_deps 끝" 알림 뒤, 직렬):
    - (1) imm_probe.
    - (2) (가) 재실행 `run_exec_v2 --first 100 --cases ../../Dataset/cases_b --ctor-deps <구현 세션 파일> --out b4_ga100_a`.
    - (3) b4_ga100 과 L2(되는 90 행 같음 — 다를 수 있는 것은 배포 관련 필드·prep·immutable_unprovided·주소가 바뀐 5 행. ctor_revert 9 행은 H3 까지 가거나 명시 사유).
    - (4) K 다시 정하기(맨 실행 시간, 검증 권고).
    - (5) (나).
13. 정정(쓰는 즉시) — 줄 끝 확인 방법이 틀렸다.
   - 그동안의 `grep -c $'\r$'`(B-88·B-89·B-97·B-99·이 항목 10)는 이 셸에서 CR 이 빠져 "$" 만 남았다. 그래서 모든 줄에 맞았다. 그 "CRLF n/n 일관" 서술은 근거가 없었다.
   - Python 으로 바이트를 다시 셌다(\r\n 수 대 \n 수). 섞인 파일은 없다.
     - CRLF: case_v2 1344/1344, exec_record 635/635, run_exec_v2 197/197, inject_v2 593/593, run_inject_v2 260/260, proj_probe·mem_probe·shadow_run.
     - LF: common 286, imm_probe 94, EXPERIMENT_PLAN 683, LOG_baseline.
     - before/ 사본도 섞인 것이 없다.
   - 앞으로 줄 끝은 Python 바이트 셈으로 확인한다.

## B-2026-12-13-105 — 검증 회신 반영: B-104 (VERIFY_B-2026-12-13-104), 워크플로 층 고침 넷 (실행 전)

1. 회신 상태: 해시를 확인받았고 설계도 받아들여졌다. 고칠 점 넷은 워크플로 층이라 (가) 에는 영향이 없고, (나) 전까지 넣는다.
2. 순서(검증 세션 전달): 구현 세션의 d2-b.5 재생성·회귀와 그 검증이 끝나야 알림이 온다. 그 뒤 imm_probe → 90 행 L2 → (가)(d2-b.5) 다. 그때까지 anvil 은 돌리지 않는다.
3. 고친 것(`inject_v2.py` ee55c2c1e753 → 53d14a9aac1f, `run_inject_v2.py` 5d38cd38cea6 → 621b10e3ec9e):
   - (a) cause 를 다시 가른다.
     - TOOL_NO_MEANS 표(W2: block.prevrandao, W1·W3b: 없음)를 둔다. 못 넣은 항목이 모두 그 표의 실행 환경 항목일 때만 tool_unsupported 다.
     - 수단이 있는데 못 넣은 것, 하네스·도구 실행 오류는 harness_incomplete 다. 시간 초과는 resource 다.
     - 입력이 모두 같은데 결과가 다르면 harness_incomplete 이고 manual_check = true 다.
   - (b) setup 을 단계로 가른다. setup_error 가 나는 곳마다 setup_stage 를 단다.
     - W1: 컴파일 실패 compile, 그 밖 테스트 실패 tool_setup, __EXIT__ 없음 invoke.
     - W3b: 스크립트 실패 tool_setup, tx 못 보냄 invoke.
     - run_inject_v2 의 하네스 예외는 harness, subprocess 시간 초과는 timeout(새로 따로 잡음 — 전에는 harness_error 로 섞였다).
     - 매핑: compile → F_COMPILE, timeout → F_TIMEOUT, invoke → F_ACCESS, harness·tool_setup → F_DEPLOY.
     - 다시 읽은 항목으로 가를 때는 코드·nonce 항목 → F_DEPLOY, 실행 환경 → F_PRECOND, 그 밖 상태 → F_STATE 다.
     - prep 에 setup_stage 를 남긴다.
   - (d) A_env 를 나누고 probe 를 뺐다.
     - env_required = 기준 실행 층 R_env.context(케이스·함수가 쓰는 문맥 항목).
     - env_emitted = 도구가 늘 하는 동작 수(문맥 동작 + 잔고 놓기), 세부는 env_emitted_detail.
     - 주입 확인용 probe 는 세지 않는다.
   - (e) A_proj 를 상수표에서 프로젝트 사실 계산으로 바꿨다.
     - project_facts(tid) = norm_sources manifest 의 nonrelative_import_roots 수(remappings)와 기준 실행 deploy.libraries_linked 다. 타깃이 manifest 에 없으면 멈춘다.
     - project_actions(tool, facts) 는 다음과 같다.
       - target_build(공통): project_create 1, solc_pin 1, remappings = 사실, lib_precompile = 라이브러리 있으면 1.
       - W1: project_create·solc_pin·dep_install(forge-std)·remappings(forge-std) 각 1.
       - W2: target_build_by_harness 1(하네스가 만든 빌드를 그대로 씀, 사용자라면 직접 해야 함).
       - W3b: project_create·solc_pin(solidity.path)·dep_install(hardhat)·script 각 1.
     - `<out>.a_proj.json` 은 도구별 프로젝트 수·합·프로젝트별 동작, target_build 는 사실까지 낸다.
4. 오프라인 시험(실행 없음):
   - (c 권고) mapping 값이 packed struct 인 합성 layout(m: mapping→S{uint128 a, uint128 b, uint256 c}, x·y 가 slot 1 공유, uint8[] 배열):
     - "m[a1].a" = mapping·struct·packed, "m[a1].c" = mapping·struct(packed 아님).
     - "x" = packed, "arr[3]" = dynamic·packed, 길이 줄 = dynamic, 없는 멤버 = unresolved.
   - tool_prep 은 b4_ga100 의 VotingPower._stake 계획으로 시험했다.
     - W2 에서 prevrandao 만 못 넣으면 setup F_PRECOND·cause tool_unsupported.
     - 모두 넣고 결과가 다르면(가짜 빈 사후 상태) harness_incomplete·manual_check true.
   - project_facts·project_actions 가 그 타깃에서 remappings 0·라이브러리 0 을 낸다.
5. 줄 끝(Python 바이트 셈): inject_v2 624/624, run_inject_v2 271/271 CRLF 로 섞이지 않았다.
6. 상태: 코드 작성 끝. anvil 실행 없음. 알림 대기.

## B-2026-12-13-106 — 검증 회신 반영: B-105 (VERIFY_B-2026-12-13-105), setup F_HARNESS·모르는 단계 멈춤·A_proj 이중 계산 고침 (실행 전)

1. 회신 상태: 넷 모두 성립(해시·py_compile).
2. 고친 것:
   - (1) setup 매핑.
     - 모르는 setup_stage 는 조용히 F_DEPLOY 로 두지 않고 멈춘다. 가짜 단계 "weird" 로 SystemExit 를 확인했다.
     - 하네스(우리 실행기) 예외는 새 값 F_HARNESS 다. cause 는 harness_incomplete 그대로다.
     - EXPERIMENT_PLAN B.1 실행 결과 표의 setup 값에 F_HARNESS 를 더했다.
   - (2) A_proj 이중 계산을 없앴다. 도구별 합계 = target_build(project_create·solc_pin·remappings·lib_precompile) + 도구 추가분이다.
     - 추가분은 W1: dep_install(forge-std)·remappings(forge-std)·test_file, W2: target_build_by_harness 표시만, W3b: script.
     - run_inject_v2 요약과 a_proj.json 에 도구별 total = target_build + additional 과 프로젝트별 구성을 찍는다.
     - EXPERIMENT_PLAN "어디서 세는가" 3 을 같은 뜻으로 고쳤다.
     - 확인: facts {remappings 2, libraries 1} 에서 target_build {1,1,2,1}, W1 {1,1,1}, W2 {by_harness 1}, W3b {script 1}.
3. 해시: inject_v2 53d14a9aac1f → 128388b3a621, run_inject_v2 621b10e3ec9e → c1514524bdb6, EXPERIMENT_PLAN ac2acbac82fd → e2c160fd11a1. 실행 쪽 네 파일은 그대로다.
4. 상태: 코드 작성 끝. anvil 실행 없음. 알림 대기.

## B-2026-12-13-107 — 검증 회신 반영: B-106 (회신 메시지가 기록, VERIFY 파일 없음)

1. 회신 상태: B-106 성립.
   - 해시: inject_v2 128388b3a621 · run_inject_v2 c1514524bdb6 · EXPERIMENT_PLAN e2c160fd11a1. 실행 쪽 넷(case_v2 56865ac2e45d · exec_record bdc656238324 · run_exec_v2 f28de96a2a3c · common 50096fa4d71f)은 그대로다.
   - 모르는 setup_stage 는 SystemExit, harness → F_HARNESS 다. B.1 표에 F_HARNESS 가 들어갔다.
   - A_proj 는 target_build + additional 이다.
2. 상태: 기록 항목. anvil 실행은 "d2-b.5 재생성·검증 끝" 알림 대기. 이어서 imm_probe → 90 행 L2 → (가)(d2-b.5, --ctor-deps) → K 다시 정하기 → (나).

## B-2026-12-13-108 — 실행: imm_probe, (가) 세 번(마지막 b5_ga100c 가 확정), b4_ga100 과의 L2 분류, immutable_fixed·주소 표기·빈 블록 수정

1. 시작 조건: 검증 세션의 "실행 시작 가능" 을 받았다(d2-b.5 검증 VERIFY_I-2026-12-12-76).
   - cases_b = d2-b.5(manifest 764064d947a0, digest ecbc932327b1…).
   - ctor_deps_pilot.json d95c69ef4120(version ctor-deps-2).
2. imm_probe(합성, 하네스 경로) — 통과(results/exec/imm_probe.log f29e02276913).
   - T.a(refs 200·378) read = true(PUSH32 pc 377 실행). T.c(462) read = false.
   - B.b 의 pc 105·142 는 대상 집합에 없다. 반환 7.
   - 아래 3 의 수정 뒤에도 다시 돌려 통과했다(imm_probe2.log 32622e6095ec).
3. (가) 1 차 b5_ga100(case_v2 56865ac2e45d)에서 둘을 잡아 고쳤다. b5_ga100 은 기록으로만 남긴다. 판 보존은 runlogs/B-2026-12-13-108/before/ 다(case_v2_56865ac2e45d = case_v2.py, case_v2_8de9e812ece7.py).
   - (a) d2-b.5 의 새 칸 `immutable_fixed`(CASE_SCHEMA d2-b.5: 상수 초기식·address(this) immutable 중 입력 칸이 아닌 것 — 하네스가 써 넣을 값)를 하네스가 읽지 않고 있었다.
     - 해당 4 케이스(AOC_BEP 2 `__self` = self, SpaceMonkey 2 `deadAddress` = 0xdead)는 immutable_unprovided(read = false)로만 남았다.
     - 고침(case_v2 → 8de9e812ece7): run_case 가 immutable_fixed 를 state immutable 줄과 같이 patch_immutables 로 넣는다. 우리 빌드의 immutableReferences 를 이름으로 찾는다. 케이스 code_refs 는 대상 빌드 기준이라 __H 빌드와 다를 수 있기 때문이다.
     - materialize.immutables 에 fixed 표시를 남긴다. prep.A_env 는 immutable_patch(입력)와 immutable_fixed_patch(입력 아님)로 나눈다.
   - (b) b4_ga100 과 미리 L2 를 해 보니 두 가지가 체계적으로 달랐다.
     - tx.to 표기: cast compute-address 가 체크섬 표기를 내서, 주소는 같은데 표기만 달랐다.
     - 최신 블록 번호가 0 이었다(옛 판은 배포 tx 를 캐서 1). 케이스가 덮지 않은 block.number 가 0 이 되면 genesis 블록의 예외적 값(block.number − 1 등)에 닿을 수 있다.
     - 고침(case_v2 → 4e3db9b3f3f6): 주소를 소문자로 둔다. setCode·nonce 뒤에 빈 블록 하나를 캐서(evm_mine) 옛 배포 블록 자리를 채운다. deploy 기록에 empty_block_mined 1 을 둔다.
   - 2 차 b5_ga100b 는 (a) 만 고친 판이라 내가 도중에 멈췄다(TaskStop, 2 함수 기록). 남은 anvil 은 없다. 기록만 남는다.
4. (가) 확정 b5_ga100c — 판 case_v2 4e3db9b3f3f6 · exec_record bdc656238324 · run_exec_v2 f28de96a2a3c · common 50096fa4d71f, K = 31.
   - 출력: .jsonl a2319dd39b41 · .log 540fd43cb3c0 · .meta.json 3a75b2cd67b8. 725.2 s.
   - H 실패는 1 행뿐이다: CToken.seizeInternal H1 abstract_unimplemented.
   - 옛 ctor_revert 9 행은 모두 H1–H4 ok 다. 종료: normal 5, revert 3(PrimitiveEngine.allocate target, Tranche.prefundedDeposit target, RewardsManager.rescueTokens target_on_env_value).
   - immutable_unprovided 는 17 행이다(21 − fixed 4). read 는 0 이므로 immutable_unprovided_read 실패는 0 이다.
   - prep: layer base 99·spec_only 1(CToken). R_dep.ctor 는 100 행 모두 실렸다(not_loaded·missing 0).
     - receivers > 0 은 12 행이다: CErc20Delegator 2(lowlevel 2), PrimitiveEngine 4(msg_sender 1), TokenVault 1, ArthPool 1, UniswapPairOracle 2(computed 5 지점), ArthLendingAMO 1, Tranche 3(msg_sender 1·computed 4), RewardsManager 1(arg_or_state 1·lowlevel 1 — 검증 기대 receivers 1·sites 2 와 맞음).
   - 섭동: 12 함수.
     - ve.merge 31 회(capped), 370.0 s, effect 9·모름 1,018.
     - VestingVault.getGrant 21 회·2.4 s, VotingPower._stake 17 회·2.7 s, History.find 3 회·3.2 s, 나머지 8 함수 3 회 각 0.2–0.3 s.
5. b4_ga100(옛 판 + d2-b.4)과의 L2(b5c_vs_b4.json d2e21e4febe6) 분류 — 모든 차이를 기계적으로 나눴다.
   - 차이가 없는 행은 없다. 99 행이 env_differed(벽시계 timestamp·prevrandao), 1 행(CToken)이 mismatch 다. 그 안의 경로는 모두 아래 묶음 가운데 하나다.
     - (i) 배포·새 필드: deploy, prep, immutable_unprovided, 옛 ctor_args·libraries_linked·ctor_storage_cleared(CToken mismatch 는 prep 뿐).
     - (ii) prestate 0 주소(coinbase) 잔고: 옛 판 배포 tx 의 수수료다. 88 행이다.
     - (iii) materialize.immutables: 새 필드(declared_in·fixed) 23 행, fixed 패치가 생긴 4 행.
     - (iv) 주소가 바뀐 5 행(옛 alias·one 배포: CheckDot.burn, DepositSecurityModule._addGuardian, ERC20.decreaseAllowance, TokenVault._sendETHOrWETH, ModuleGlobals._setTreasury). sloads.address·sstore_seq 주소·계획의 target·tx.to·prestate 주소·블록 번호(옛 판의 실패한 배포 tx 들)만 다르다. E1·E2·exit 는 같다.
     - (v) Consideration.DOMAIN_SEPARATOR 의 대상 코드: 다른 192 바이트가 모두 케이스가 주지 않은 immutable 6 개(typehash·legacy proxy 등)의 자리 안에 있다. 옛 판은 생성자 값, 새 판은 0 이다. 모두 read = false 이고 실행 결과는 같다.
   - 옛 ctor_revert 9 행은 대조에서 뺐다. 옛 판에서는 실행이 없었다.
   - 판단: 되던 90 행(정확히는 ctor_revert 9·CToken 1 을 뺀 90 행)에서 실행 결과(E1·E2·exit·문장·sload·sstore 값)의 실제 불일치는 0 이다.
   - 13 행(immutable 미공급, B-102)은 SpaceMonkey·AOC_BEP 4 행이 fixed 로 넘어가고, 나머지 9 행은 read = false 로만 남았다. ctor 9 행 가운데 PrimitiveEngine 4·ArthPool·UniswapPairOracle·ArthLendingAMO·Tranche 의 미공급 immutable 도 모두 read = false 다.
   - 구현 세션 정적 판정과의 교차 확인은 그 결과 파일을 받으면 한다.
6. K 사실(결정 아님 — 판이 바뀌었으므로 검증 권고대로 맨 실행 시간으로 다시 셈):
   - 이번 맨 실행에서 ve.merge sec_function 은 386.0 s 다(준비 16.0 + 섭동 370.0, 회당 평균 11.93 s). 나머지 99 함수 합은 338.8 s 다.
   - 같은 방법(준비 + K × 회당 평균 ≤ 나머지 합)이면 K = 27 이다.
   - b4_ga100 의 회당 평균은 10.0 s 였다(같은 섭동 코드, 기계 상태 차이로 보임). 그래서 K 가 실행마다 27–31 로 흔들린다. 이것은 B-98 (a) 의 우려(시간 기준의 비결정성)가 실제로 나타난 것이다.
   - 이 세션 판단: 판정 꼴은 K 27–31 사이에서 같다(ve.merge 는 첫 값 0x1 묶음 이분에서 상한, 모름 약 1,000). 그래서 K 를 다시 바꾸기보다 31 로 고정을 유지하고 이 변동을 기록하는 것을 권한다. 결정은 사용자에게 올린다.
7. 상태: (가) 확정 실행 끝. 남은 anvil·forge 0. 다음은 (나) 주입 25×3(새 워크플로 층 집계 포함)이다. K 결정을 받으면 시작한다.

## B-2026-12-13-109 — 검증 회신 반영: B-108 (VERIFY_B-2026-12-13-108), 전체 경로 묶음 분류 파일, 계획 문서 이유

1. 회신 상태:
   - 해시·결과 성립.
   - 구현 세션 정적 immutable 판정과의 교차 확인(검증 세션이 함): "읽는데 없음" 은 양쪽 0 으로 일치한다. 집합 차이 8 행은 설명된다.
     - AOC_BEP·SpaceMonkey 4 = fixed.
     - Consideration 하위 3·Tranche _underlyingDecimals = 정의 차이(정적은 선언 기준, 하네스는 런타임 immutableReferences 기준).
   - K 31 유지는 검증 세션도 동의했고, 사용자에게 올린다.
2. 덧붙임(B-108 5 에): 옛 ctor_revert 9 행은 실행 필드 전체(E1·E2·H·exit·n_steps 등)가 다르다. 옛 판에서는 실행이 없었으므로 새 결과다. 이 9 행은 행 단위 묶음 "ctor_new" 다.
3. 전체 경로 묶음 분류(요청 3). b5c_vs_b4.json 은 행당 경로를 20 개까지만 저장해 11 행이 잘렸었다.
   - `harness/l2_buckets.py`(6c57626df2cd, 측정 도구): 두 실행 행을 처음부터 다시 비교해 모든 경로를 묶음에 넣는다. 묶음은 ctor_new·new_fields·coinbase·immutables·addr_rows·code_unprov 이고, code_unprov 는 다른 바이트가 모두 미공급 immutable 자리 안일 때만이다.
   - 결과 `results/exec/b5c_vs_b4.buckets.json`(bff064abd854)·.log(bc1339f24877):
     - 100 행. 묶음 합 new_fields 541·coinbase 90·immutables 50·ctor_new 297·addr_rows 53·code_unprov 1.
     - 묶이지 않은 경로 0. 한쪽에만 있는 행 0.
   - 주소가 바뀐 5 행: addr_rows 묶음이 sloads·sstore_seq 를 통째로 받으므로, 값 차이가 숨을 수 있는지 따로 봤다(`b5c_vs_b4.addr_rows.log`).
     - 옛 행의 옛 대상 주소를 새 주소로 바꾼 뒤 다시 비교하면 행 차이는 0 이다(새 필드·immutables 제외).
     - 계획 차이는 block.number·latest_block.number(옛 판의 실패한 배포 tx 들)뿐이고, DepositSecurityModule 은 대상 코드(미공급 immutable 4 개, read 0)가 더 있다.
     - E1·E2·exit 종류·반환 데이터는 5 행 모두 같다.
4. 이유 기록(요청 4): 소문자 주소와 빈 블록 채굴의 이유를 case_v2.deploy_runtime 주석(B-108)과 EXPERIMENT_PLAN §0.6-2 에 적었다. immutable_fixed 와 묶음 분류 참조도 함께 적었다(EXPERIMENT_PLAN 1c7701de7a95, LF 687/687).
5. 상태: (나) 는 K 사용자 답을 받은 뒤 시작한다.

## B-2026-12-13-110 — 검증 회신 반영: B-109 (회신 메시지가 기록)

1. 회신 상태: B-109 성립.
   - 해시: l2_buckets.py 6c57626df2cd · buckets.json bff064abd854 · EXPERIMENT_PLAN 1c7701de7a95.
   - buckets.json: unclassified_total 0, 한쪽에만 있는 행 없음, 묶음 합계가 보고와 같다.
   - addr_rows 5 행은 주소를 바꿔 넣으면 행 차이 0 이다. 블록 번호 차이는 옛 판의 alias·one 배포가 블록을 더 캔 탓이고, 실행에는 영향이 없다.
2. 상태: 기록 항목. (나) 는 K 사용자 답 대기.

## B-2026-12-13-111 — 사용자 결정: K = 31 고정 유지·변동 기록, (나) 주입 25×3 시작 (검증 세션 전달)

1. 사용자 결정(검증 세션 전달). 질문 "K 는 31로 고정한 채 이 변동을 기록만 하고, 다음 단계인 (나) 주입 확인으로 넘어갈까요?" → 답(원문) "응 그렇게 진행해줘".
   - `PERTURB_TRACES_MAX = 31` 그대로다. 하네스 판 변경은 없다.
2. 변동 기록(B-2026-12-13-108 6 의 사실): b5_ga100c 회당 평균 11.93 s → 같은 셈이면 K = 27, b4_ga100 회당 10.0 s → 31. 상한에 걸리는 함수는 ve.merge 하나이고 판정 꼴은 27–31 사이에서 같다. 사용자 확정: 31 고정, 변동 기록.
3. `EXPERIMENT_PLAN.md` §0.6 에 7 번 항목(케이스 밖 칸 섭동의 추적 상한 K)을 더했다. 1c7701de7a95 → 614e3c77ab19, LF 696 줄, CR 0.
   - 근거 줄: 31 은 b4 판 실측 섭동 누적 시간 31 회째 335.6 s ≤ 나머지 99 합 341 s < 32 회째 345.8 s 로 정했다(B-2026-12-13-99). b5_ga100c 의 27 은 준비 시간까지 넣은 셈이다(B-108 6). 두 셈법이 다르다는 것도 적었다.
   - `case_v2.py` 1006–1007 행 K 주석의 마지막 문장("하네스 판이 바뀌어 회당 시간이 달라지면 같은 방법으로 다시 정한다")은 이 결정과 어긋난다. 주석을 고치면 case_v2 해시가 바뀌어 하네스 판 변경이 되므로 지금은 두고, 계획 문서에 "이 결정이 대신한다, 다음 판 변경 때 함께 고친다" 고 적었다.
4. DECISIONS C-24 덧붙임은 구현 세션 몫이다(검증 세션이 맡김). 이 세션은 DECISIONS 를 고치지 않는다.
5. (나) 실행 전 해시 확인(검증 세션 조건과 같음): case_v2 4e3db9b3f3f6 · exec_record bdc656238324 · run_exec_v2 f28de96a2a3c · common 50096fa4d71f · inject_v2 128388b3a621 · run_inject_v2 c1514524bdb6. 남은 anvil·forge 0.
6. 상태: 기록 항목. 검증 요청은 (나) 결과 항목과 함께 보낸다.

## B-2026-12-13-112 — 사용자 결정: F-23(케이스 상태 도달 가능성) = (a) 설계로 밝힘 + (b) 위협 요인 (검증 세션 전달), 사후 표지 집계 맡음

1. 사용자 결정(검증 세션 전달). 선택지 (a) 설계로 밝힌다, (b) 위협 요인으로 적는다, (c) 생성기 일관성 규칙 — 검증 세션 제안 "(a)+(b) 권장, (c) 피함" → 답(원문) "응 a+b로 할게". DECISIONS 반영은 구현 세션 몫이다.
2. 이 세션이 맡은 일(검증 세션 제안, 사용자가 지목한 것은 (a)+(b) 까지): (b) 를 숫자로 뒷받침하는 사후 집계.
   - 대상 표지 둘: B-2026-12-13-99 7(e) 의 (i) 케이스가 값을 준 칸(in_case)에서 0 을 읽은 SLOAD, (ii) 반복 상한까지 돈 루프. 정확한 정의는 이 세션이 정해 EXPERIMENT_PLAN 에 적는다.
   - 하네스는 고치지 않는다. 기록된 결과 jsonl 만 읽는 별도 스크립트로 한다.
   - 출력: 표지별 함수 수, 표지 함수를 뺐을 때·넣었을 때의 시간 분포 차이.
   - 표지는 판정이 아니다(도달 불가능하다는 증거가 아니다) — 이 서술을 그대로 둔다.
   - 숫자는 (다) 이후 묶음 결과에서 낸다. 지금은 정의와 스크립트, (가) b5_ga100c 로 시험 집계(anvil 안 씀)만 한다.
3. 순서: (나) 검증 요청을 먼저 보내고 이 일을 한다. 지금 (나) b5_inj25 는 계속 돈다.
4. 상태: 기록 항목.

## B-2026-12-13-114 — 사용자 결정: K 기준 문장 정정 승인·F-23 표지 집계 확정 (검증 세션 전달), 계획 문서 §0.6-7 덧붙임

1. 사용자 답(원문, 검증 세션 전달): "응 그냥 다 제안한대로 할게 논문에 자세히 설명안할수도 있을 것 같아. 어느정도만 해도 되지 않을까".
   - 물은 질문: K 를 31 그대로 두고 기준 문장만 사실대로 고치는 것. "다 제안한대로" 에는 열려 있던 검증 세션 제안이 함께 들어간다.
   - 그래서 B-112 의 F-23 사후 표지 집계는 "검증 세션 제안" 에서 "사용자 확정" 으로 바뀐다. 순서는 그대로다((나) 검증 요청이 먼저).
   - 논문 서술 수준은 사용자 생각이고 결정이 아니라서 기록하지 않는다(검증 세션 안내).
2. 숫자를 두 결과 jsonl 에서 다시 셌다(sec_function, out_of_case_perturb_stat). 검증 세션 값과 같다.
   - b4_ga100: ve.merge sec_function 324.55 s, 섭동 31 회 310.71 s, 준비 13.84 s, 회당 10.023 s, 나머지 99 합 312.00 s → 약 4.0 % 넘음. 같은 셈이면 K = 29.
   - b5_ga100c: 385.97 s, 섭동 31 회 369.97 s, 준비 16.00 s, 회당 11.935 s, 나머지 338.81 s → 약 13.9 % 넘음. K = 27.
   - 두 실행 모두 capped {n_slots 1027, cap 31, stopped_at_fill 0x1, undecided_slots 1018}.
3. 정정: B-111 에서 계획 문서에 쓴 "b4 판 실측 … 341 s" 는 출처가 틀렸다. 341 s(= 874.0 − 533.0)와 31 회째 335.6 s 는 투영 실행 b4_proj100 의 rpc 기록에서 나온 값이다(B-99 2). b4_ga100 의 나머지 합은 312.00 s 다. 계획 문서에 출처를 b4_proj100 으로 고쳤다.
   - 또 B-111 의 "K 가 27–31 로 흔들린다" 는 두 셈법을 섞은 말이었다. 같은 셈(준비 포함)으로는 27–29 이고, 셈법을 바꾸면 31 이다. 계획 문서를 그렇게 고쳤다. 판정 꼴이 27–31 에서 같다는 사실은 그대로다.
4. `EXPERIMENT_PLAN.md` §0.6-7: 614e3c77ab19 → 이 항목 끝의 해시(아래 5). 덧붙인 것: 기준 셈이 준비 시간을 넣지 않았다는 점, 넣으면 넘는 비율, 같은 셈의 K 29·27, 사용자가 이 사실을 보고 31 유지를 확정했다는 점.
5. 해시: EXPERIMENT_PLAN.md 9 자리 아래 줄에 적는다. 하네스 판 변경 없음. DECISIONS C-24 는 구현 세션이 고친다.
   - EXPERIMENT_PLAN.md 1da709e5398f, LF 699, CR 0.

## B-2026-12-13-113 — (나) 1 차 실행 b5_inj25 (시도 기록), W3b tx 가스 상한 수정, 2 차 실행 b5_inj25b

(늦게 적는 항목이다. 이 번호는 검증 세션 보고 메시지에서 먼저 썼고, 그 사이 B-114 가 먼저 들어갔다. 또 B-114 5 의 "9 자리" 는 "12 자리" 의 잘못이다.)

1. 1 차 실행 b5_inj25(시도 기록, 파일은 지우지 않는다): `run_inject_v2.py --exec b5_ga100c --cases ../../Dataset/cases_b --out b5_inj25`, 215.2 s, exit 0.
   - 판: case_v2 4e3db9b3f3f6 · exec_record bdc656238324 · run_exec_v2 f28de96a2a3c · common 50096fa4d71f · inject_v2 128388b3a621 · run_inject_v2 c1514524bdb6, d2-b.5.
   - W1: outcome same 25/25, post_same True 25. W2: outcome same 25/25, 항목 '다름' 25 = 모두 block.prevrandao.
   - W3b: 25/25 가 "Transaction gas limit is 30000000 and exceeds transaction gas cap of 16777216"(setup_stage invoke). tx 가 안 들어가 outcome None.
   - 파일: results/inject/b5_inj25.{jsonl,meta.json,a_proj.json,log}.
2. 원인: Hardhat 3.21.1 의 L1 기본 hardfork Osaka 는 EIP-7825 tx 가스 상한 2^24 를 건다. 기준 실행의 anvil 1.9.0(hardFork "Bpo1", Osaka 와 EVM 같음)은 이 검사를 기본으로 끈다(`--enable-tx-gas-limit` 로 켬). 노드 설정 불일치이고 W3b 결함이다.
3. 수정(before 사본 `runlogs/B-2026-12-13-113/before/inject_v2.py` 128388b3a621): inject_v2.py → 9f1b6974b637(CRLF 632/632).
   - HH_CONFIG 에 `transactionGasCap: false` 와 이유 주석.
   - TOOL_ENV_ACTIONS["W3b"] 에 "config transactionGasCap" 을 더함(env_emitted 만 +1, env_required 는 그대로).
   - tx 가스를 줄이는 길은 기준 실행 입력(tx.gas)과 달라지므로 택하지 않았다.
4. 검증 회신(메시지): 수정 성립, b5_inj25b 진행. 반복 3 회 항목은 25×3 을 잘못 읽은 것이라 뺀다.
5. 2 차 실행 b5_inj25b: 같은 명령, out b5_inj25b, 193.3 s, exit 0.
   - W3b: outcome same 25/25, post_same True 25. 그러나 항목은 모두 '못 넣음'(why = no_readback). 다음 항목(B-115)의 원인 1 이다.
   - W1·W2 는 1 차와 같은 꼴(상세 대조는 검증 요청 항목에서).

## B-2026-12-13-115 — 하네스 수정 둘(inject_v2): W3b 다시 읽기 키 정규형, 기준 실행이 읽지 않은 문맥 값 차이를 준비 실패에서 뺌

1. before 사본: `runlogs/B-2026-12-13-115/before/inject_v2.py` 9f1b6974b637. 고친 뒤 e8df1cb87b95(CRLF 652/652).
2. 결함 1 — W3b 항목이 모두 '못 넣음'(no_readback, b5_inj25b).
   - 원인: 스크립트는 다시 읽은 값의 키를 JS `JSON.stringify` 로 쓴다(공백 없음 `["code","0x.."]`). compare 는 Python `json.dumps`(공백 있음 `["code", "0x.."]`)로 찾는다. 같은 목록인데 문자열이 달라 한 번도 맞지 않았다.
   - 주소(소문자)·slot(_hex32) 표기는 두 쪽이 같다(_accounts 확인).
   - 수정: w3b() 가 결과를 읽을 때 readback·fails 의 키를 한 번 풀어 Python 형식으로 다시 쓴다(canon).
   - 수정 전 오프라인 확인: b5_inj25b 의 W3b run.log 25 개를 이 정규형으로 compare 에 다시 넣으면 모든 종류가 '넣음'(예외 0)이다.
3. 결함 2 — 검증 세션 지적(B-113 회신 3): W2 의 block.prevrandao '다름' 25 건이 모두 setup F_PRECOND · cause tool_unsupported 로 갔다.
   - 사실: b5_ga100c 99 함수 기준 실행의 opcodes(target·mock·other 프레임 합)에 PREVRANDAO·DIFFICULTY 는 0 함수다. 문맥 opcode 를 실행한 함수 수는 CALLVALUE 97, TIMESTAMP 15, NUMBER 8, SELFBALANCE 3, CHAINID 3 이다.
   - 기준 실행이 읽지 않은 값은, 다른 입력이 모두 같으면 도구 실행도 읽지 않는다. 그래서 그 차이는 준비 실패가 아니다.
   - 수정: 새 표 ENV_OPCODES(문맥 값 → 읽는 opcode; block.number 는 NUMBER·BLOCKHASH, prevrandao 는 PREVRANDAO·DIFFICULTY, msg.value 는 늘 쓰임). tool_prep 은 env 항목 중 대응 opcode 가 기준 실행 어느 프레임에서도 실행되지 않은 것을 bad 에서 빼고 prep.env_mismatch_unread 에 남긴다.
   - 항목 상태('다름')는 그대로 둔다(주입 사실 보고). 기준 기록에 opcodes 가 없으면 멈춘다(조용히 넘기지 않음). PROBE_FIELDS 와 ENV_OPCODES 키가 같다는 단언을 확인했다.
4. 다음: 25×3 을 b5_inj25c 로 다시 돌린다(나머지 판 그대로). 끝나면 b5_inj25b 대 b5_inj25c 를 대조한다. 기대: W1 은 prep 에 env_mismatch_unread=[] 만 더해짐, W2 는 setup·cause 만 바뀜, W3b 는 항목 상태·setup·cause 가 바뀜.
5. 결과 요약 스크립트 `harness/inject_summary.py`(새 파일, HARNESS_FILES 밖, anvil 안 씀)를 만들었다. 결과 jsonl·meta·a_proj 만 읽는다.

## B-2026-12-13-116 — 사용자 요청: 계획 문서 '섭동' 용어 풀이 (검증 세션 전달), B-115 검증 회신, 다음 판에 넣을 규칙 하나

1. 사용자 요청(원문, 검증 세션 전달): "세션들끼리 주고받는 메시지는 안바꿔도 되는데 결정 문서에는 '섭동'을 유지 하더라도 '섭동'을 쓰는 제일 위에 정의나 내용 뭐 이해하기 쉬운 예시 그런걸 같이 기재해줘", 이어서 "응 실험 계획 문서에도 같이 넣어줘".
2. 반영: `EXPERIMENT_PLAN.md` 에서 '섭동' 이 처음 나오는 §0.6-7 굵은 제목 바로 뒤에 "용어 풀이" 하위 항목을 넣었다. 항목 번호는 그대로다. 1da709e5398f → 509729e5b11b, LF 717, CR 0.
   - 내용은 case_v2.py 의 perturb_out_of_case docstring·PERTURB_FILLS·PERTURB_GAS·_writes_same 에서 옮겼다: 대상 칸(target_not_in_case_unwritten), 넣는 값 셋, 비교 대상, 보존 비트 규칙, 판정(영향 있음 / 시도한 값에서 영향 없음 / 모름), 묶음과 이분, 가스 상한 min(tx 가스, max(원 가스 × 4, 300,000)), K, 쓰임(정답지 보조 지표, T_tgt 밖).
   - 예시: 가상 예 하나(feeRate, 검증 세션 제안 그대로), 데이터셋 실제 예 둘(PrismProxy.proxyAdmin = 영향 있음, 반환값이 세 값 모두에서 다름 / DepositSecurityModule._addGuardian = 영향 없음, push 의 새 원소 칸 보존 비트), ve.merge 수.
   - 수는 b5_ga100c 에서 다시 셌다: 섭동 대상 칸이 있는 함수 12, 칸 판정 영향 있음 21 · 영향 없음 8 · 모름 1,018. ve.merge 는 1,027 칸 중 영향 있음 9 · 모름 1,018.
   - DECISIONS C-24 의 같은 풀이는 구현 세션이 쓴다. 뜻이 어긋나는지는 검증 세션이 대조한다.
3. 검증 회신(메시지): B-115 두 수정 성립, b5_inj25c 진행.
   - 회신 확인 사항: opcodes 가 없는 b5_ga100c 행 1 개(CToken)가 25 표본에 드는지 → 결과 검증 요청에서 답한다.
4. 다음 판 변경 때 넣을 규칙(검증 세션 제안, 이 세션 동의, 이번 표본 영향 0):
   - tx.gasprice·block.basefee 는 GASPRICE·BASEFEE 를 실행하지 않아도 보인다. 실행 시작 때 보낸 사람 잔액에서 가스 선불(gas × 실효 가스 가격)이 빠지므로, BALANCE 로 보낸 사람(또는 tx.origin) 잔액을 읽으면 값이 달라진다.
   - 그래서 ENV_OPCODES 의 두 항목에 "BALANCE" 를 더한다(보수적: 잘못 '안 읽음' 으로 빼는 것보다 '읽음' 으로 남긴다). block.coinbase 는 수수료가 실행 뒤에 들어오므로 COINBASE 만으로 된다.
   - b5_ga100c 에서 BALANCE 를 실행한 함수는 0 이라 25c 결과는 바뀌지 않는다. 묶음 실행 전 판 변경 때 넣는다.
5. 상태: 기록 항목. 검증 요청은 (나) 결과와 함께 보낸다.

## B-2026-12-13-117 — (나) 확정 실행 b5_inj25c: 주입 25×3 결과, 세 실행 대조, B.1 워크플로 층

1. 실행: `run_inject_v2.py --exec b5_ga100c --cases ../../Dataset/cases_b --out b5_inj25c`(harness 폴더), exit 0.
   - 판: case_v2 4e3db9b3f3f6 · exec_record bdc656238324 · run_exec_v2 f28de96a2a3c · common 50096fa4d71f · inject_v2 e8df1cb87b95 · run_inject_v2 c1514524bdb6, d2-b.5. 도구: forge·anvil 1.9.0, Hardhat 3.21.1, node v22.21.1, forge-std 1.16.2, W1 solc 0.8.38.
   - 파일(sha256 앞 12): b5_inj25c.jsonl 40a8aa86d252 · .meta.json a56fb4204d57 · .a_proj.json 7defd91cd8a3 · .log fb0a0dd31c8e · .summary.log 8b4a72241f23.
   - 요약 도구 `harness/inject_summary.py` 4a0e68fca05f(결과 파일만 읽음). 세 실행 대조 `runlogs/B-2026-12-13-117/cross_runs.py` 95c86b294e44, 출력 cross_runs.log 3a3856998c04.
   - 앞선 시도: b5_inj25(jsonl 8c4411bf261f, B-113), b5_inj25b(jsonl 01e962b97d51, .summary.log f70fff139713 = 25b 대 25). 지우지 않는다.
   - 실행 뒤 anvil·forge 0. 남은 node.exe 는 2026-12-12 에 뜬 PDF MCP 서버라 이 세션 것이 아니다.
2. 표본: 25(eligible 99 = b5_ga100c 에서 H 가 모두 ok 인 행). 고르기 = run_inject_v2 의 case_features + pick(탐욕 덮기). 두 함수의 소스는 B-99 before 사본(af76ac028850)과 AST 구간이 같다.
   - 묶음: full 8 · partial 12 · unsupported 2 · unsupported+eth_transfer 3, generation_cap 은 모두 none. 프로젝트 22.
   - opcodes 가 없는 기준 행은 CToken.seizeInternal 하나이고(H1 실패), 표본에 들지 않는다.
3. 결과(세 도구 모두): setup OK 25 · setup_stage null 25 · cause null 25 · manual_check false 25 · goal_reached true 25. termination return 18 · revert 7. dep_mode none 10 · mocked 15. 알 수 없는 stage 로 SystemExit 은 없었다.
   - outcome same 25/25(세 도구). post_same: W1 True 25, W3b True 25, W2 None 25(cast call 은 사후 상태를 내지 않는다, 설계).
4. 주입 항목 상태:
   - W1·W3b: 20 종류 모두 '넣음'(storage 128, cg2_mock 51, nonce 27, env_mock 23, 블록·tx 값 각 25 등).
   - W2: block.prevrandao '다름' 25 를 빼고 모두 '넣음'. prevrandao 는 TOOL_NO_MEANS 항목이다. 25 케이스 기준 실행은 PREVRANDAO·DIFFICULTY 를 실행하지 않았고, 케이스 context 키(block.timestamp 13 · block.number 5 · address(this).balance 3 · msg.value 2 · block.chainid 1, 합 24 = env_required 합)에도 없다. 그래서 env_mismatch_unread = ["block.prevrandao"] 로 남고 setup·cause 에 들어가지 않는다.
5. B.1 워크플로 층(prep, 25 행 합 / 중앙값):
   - 세 도구 공통: A_slot_tool 0, A_slot_harness total 179(target 128 · other 51) / 5, A_code_harness 50 / 2, A_env code_set 50 · nonce_set 27 · env_required 24 / 1, E_src 0, A_access harness_contract 10.
   - W1: node_start 0, env_emitted 302(context_actions 9 × 25 + balance_set 77), entry_artifact 25, L_add 1,354 / 54, F_cli 없음.
   - W2: node_start 25, env_emitted 277(8 × 25 + 77), entry_artifact 0, L_add 0, F_cli commands 383 / 13 · slot_args 179.
   - W3b: node_start 25, env_emitted 327(10 × 25 + 77, B-113 의 config transactionGasCap 포함), entry_artifact 25, L_add 100(설정 파일 4 줄 × 25).
   - A_proj(프로젝트 22): target_build = project_create 22 · solc_pin 22 · remappings 1 · lib_precompile 2. 추가분 W1 dep_install 22 · remappings 22 · test_file 22, W2 target_build_by_harness 22, W3b script 22.
   - 기준 층(prep_base) 요약은 summary.log §3 끝에 있다(R_state total 413, C_slot rows 293, R_dep total_runtime 41, R_dep.ctor receivers 2 등).
6. 세 실행 대조(W1·W2 행, harness_version·sec 를 뺀 모든 필드):
   - 25 대 25b: 차이 0(W3b 만 고친 판이라 같아야 한다).
   - 25b 대 25c: W1 prep.env_mismatch_unread(새 필드) 25, W2 prep.setup·prep.cause·prep.env_mismatch_unread 각 25. 그 밖 0. W3b 는 항목 상태·setup·cause 가 바뀌었다(B-115 기대와 같음).
7. 검증 세션이 물은 W3b gas 사용량: 지금 기록으로는 비교할 수 없다. 기준 실행의 가스 사용량은 run_case 안에서만 쓰이고(base_gas, 섭동 가스 상한) 결과 행·주입 계획(reference 키: exit·panic_code·error_string·return_data·sstore_seq)에 남지 않는다. W3b 스크립트도 receipt gasUsed 를 내지 않는다.
   - 제안(다음 판 변경 때, B-116 의 BALANCE 규칙과 함께): 기준 실행 행에 gas 를 남기고(case_v2 → (가) 다시 실행이 필요), W2·W3b 가 trace gas 를 내게 한다. 비교 정의(실호출의 intrinsic 가스 포함 여부)를 먼저 정해야 한다. 지금은 outcome·post_same 이 같다는 것만 확인됐다.
8. 상태: 검증 요청. (나) 실행 끝 — 구현 세션 엔진 실행 해제를 검증 세션에 부탁한다.

## B-2026-12-13-118 — 검증 회신 반영: B-111·113·114·115·116·117 (VERIFY_B-2026-12-13-117), 계획 문서 두 곳, BALANCE 규칙(inject_v2 판 변경), gas 는 한계로 기록

1. 회신 상태: 모두 성립. 검증 세션이 독립 스크립트로 해시 5 개, 세 도구 분포, 항목 상태(W1·W3b 559 넣음, W2 prevrandao 다름 25), env_required 24, env_emitted 302/277/327, L_add, F_cli, 표본 묶음, A_proj 를 다시 셌고 보고와 같다. 세 실행 대조, prevrandao unread, CToken 표본 밖, 계획 문서와 DECISIONS C-24 의 뜻 일치도 확인됐다. 구현 세션 실행 정지는 풀렸다.
2. 계획 문서 고침(회신 5): `EXPERIMENT_PLAN.md` 509729e5b11b → f48905faa803, LF 719, CR 0.
   - "회당 11.94 s" → "11.93 s"(369.97 / 31 = 11.9345). B-114 2 의 "회당 11.935 s" 는 반올림 전 값이라 뜻은 같다.
   - 용어 풀이 '무엇' 에 "delegatecall 로 들어간 환경 mock 코드가 대상 storage 에서 읽은 칸(by_env_code)은 대상에서 뺀다" 를 더했다(exec_record.py 495·610 행).
   - '판정' 에 "다시 추적이 끝나지 않으면 그 시도는 다름(trace_error) → 영향 있음", "가스 상한에 닿아 종료가 달라진 것도 다름, hit_gas_cap 으로 남김" 을 더했다(case_v2.py try_group 의 except·반환값).
3. BALANCE 규칙(회신 7, B-116 4): `inject_v2.py` e8df1cb87b95 → 38e4a738896b(CRLF 656/656). before 사본 `runlogs/B-2026-12-13-118/before/inject_v2.py`.
   - ENV_OPCODES 의 tx.gasprice = {GASPRICE, BALANCE}, block.basefee = {BASEFEE, BALANCE}. 이유는 주석에 적었다. PROBE_FIELDS 와 키가 같다는 단언을 다시 확인했다.
   - 영향: BALANCE 를 실행한 기준 행은 b5_inj25c 표본 25 개 중 0, b5_ga100c 99 행 중 0 이다. 그래서 b5_inj25c 의 판정은 이 판에서도 같다. 다시 돌리지 않는다. 묶음 실행은 이 판으로 돈다.
4. gas 기록 제안(B-117 7)은 철회하고 한계로 기록한다(회신 6, 이 세션 동의).
   - (나) 의 같음은 항목 다시 읽기, exit·반환값·사후 상태로 확인된다. gas 는 도구마다 재는 방식이 달라(W1 내부 호출이라 intrinsic 없음·cold/warm, W2 eth_call) 거짓 불일치를 만든다.
   - 다른 이유로 case_v2 판을 바꿀 때만 기준 실행 gasUsed 를 비교가 아닌 기록용으로 남긴다.
5. 다음: F-23 표지 집계(B-112, 사용자 확정). anvil 을 쓰지 않는다. (다) 에서 anvil 을 쓰기 전에는 검증 세션에 알린다.

## B-2026-12-13-119 — 검증 회신 반영: B-118 (회신 메시지가 기록), 재현 목록 B-006 (나) 행

1. 회신 상태: B-118 성립. inject_v2 diff 는 ENV_OPCODES 두 항목의 BALANCE 와 주석 3 줄뿐이고, BALANCE 실행 0(표본 25·99 행)도 검증 세션 집계와 같다. EXPERIMENT_PLAN f48905faa803 의 세 곳(11.93·by_env_code·trace_error·hit_gas_cap)은 코드와 DECISIONS C-24 와 맞는다.
2. 회신 요청 반영: `evaluation/repro/REPRO_baseline.csv` 에 B-006((나) 주입 확인 b5_inj25c)을 더했다. 3a1695d830ed → 764c66ab2b3d, BOM·CRLF 유지, 7 줄 × 16 칸.
   - note 에 "b5_inj25c 는 inject_v2 e8df1cb87b95 판의 결과, 묶음은 38e4a738896b 판, 판정 동일 근거 = BALANCE 실행 0" 과 앞선 시도 두 개를 적었다. 실행 판 사본은 runlogs/B-2026-12-13-118/before/inject_v2.py 다.
3. 상태: 기록 항목. 다음은 F-23 표지 집계(anvil 안 씀).

## B-2026-12-13-120 — 사용자 확인: gas 는 재지 않는다, 진행 순서 = F-23 표지 집계 → (다) (검증 세션 전달)

1. 사용자 원문: "가스 사용량은 굳이 안해도 되지 않을까. 어짜피 opcode 수 잰대매 그리고 프로세스는 제안한대로 해줘".
   - 기준 실행이 n_steps·프레임별 opcodes 를 이미 기록하므로 gas 는 따로 재지 않는다(사용자 확인).
   - B-118 4 의 단서("다른 이유로 case_v2 판을 바꿀 때 기준 실행 gasUsed 를 기록용으로 남긴다")는 뺀다. 이 세션 판단: 사용자 말과 맞추고, 쓸 곳이 없는 필드를 판 변경에 섞지 않는다.
2. 순서(검증 세션 제안 = 합의된 순서): (1) F-23 표지 집계(정의를 EXPERIMENT_PLAN 에, 스크립트, b5_ga100c 시험 집계, 검증 요청) → (2) (다) DECISIONS 27-45 (가)(라)(사)(아): 선정 2,653 함수 전체 solc AST 빌드·조사(shape_survey), 모양별 수·파일럿 덮음·"엔진 필요" 표시 → 확인 묶음 뽑기 규칙을 먼저 검증 세션에 보내 확정 → 뽑아 `evaluation/baselines/sealed/` 에 봉인, 해시·시드·모집단 해시만 공개.
   - 구현 세션에는 모양별 수와 정의만 넘긴다(함수 목록 아님, 27-45 (사)). 생성기 관련 모양(SHAPE_DEFINITIONS_GENERATOR M1–M10)의 판정 코드와 정의 대응표를 검증 요청에 넣는다.
   - (다) 는 solc 만 쓴다. anvil·엔진을 쓸 일이 생기면 시작 전에 알린다.
3. 상태: 기록 항목.

## B-2026-12-13-121 — F-23 사후 표지: 정의(계획 문서 §F), 집계 스크립트 f23_markers.py, b5_ga100c 시험 집계, M1 은 정보 없음

1. 새 파일 `baselines/harness/f23_markers.py` bf5e9138d880(LF 208). 하네스가 아니고 기록된 기준 실행 jsonl 과 빌드 폴더 소스만 읽는다(anvil·엔진 안 씀).
   - 명령(harness 폴더): `PYTHONIOENCODING=utf-8 ../../../.venv/Scripts/python.exe f23_markers.py --exec b5_ga100c --out results/f23/b5_ga100c_trial.json`.
   - 출력: results/f23/b5_ga100c_trial.json 5e54a01138b5, .log 90cc030208bb.
   - `--time <jsonl>:<함수 키>:<시간 필드>[:<이름>]` 로 묶음 결과의 도구별 시간 파일을 받는다. 없으면 기준 실행의 sec_function(하네스 시간, 도구 비교 시간 아님)을 쓴다.
2. 정의(계획 문서 §F 새 항목, EXPERIMENT_PLAN f48905faa803 → 34ca1141a739, LF 734, CR 0). 표지는 판정이 아니다.
   - M2 큰 고정 상한 루프 소진: for 머리가 `i = s; i < N; i++` 꼴(s·N 리터럴)이라 최대 반복 M = N − s(`<=` 면 +1)이 정해지고 M ≥ 64, 본문 첫 문장 방문 수 I ≥ M.
   - M2_small: 같은 꼴에서 M < 64 이고 I ≥ M 인 것. 작은 열거 루프는 끝까지 도는 것이 보통이라 표지에서 뺀다.
   - M1 케이스가 0 을 준 칸 읽기, M1s(같은 문장 read-modify-write 제외).
3. 처음 쓴 M2 판에서 고친 것(시험 중 발견): 진입 수 E = for 방문 − 2·I 로 추정했는데 틀렸다. 문장 방문은 제어가 다른 문장에서 들어올 때 세므로, for 머리의 방문은 코드 배치에 따라 반복당 1–2 회다(ve.merge 1022 = 2 × (2·255 + 1), AOC_BEP 레벨 루프 5 = 4 + 1).
   - 그래서 진입 수 추정을 버렸다. I(진입 합) ≥ M 으로 정하고, 짧은 진입 여럿의 합을 가르지 못하는 한계를 정의에 적었다.
   - 또 상한을 초기값까지 넣어 셌다(AOC_BEP `i = 1; i <= 4` → M = 4).
4. 시험 집계(b5_ga100c, 99 함수, 추적 없는 행 1 = CToken).
   - M2 1(ve.merge, line 829, M 255, I 510). M2_small 2(AOC_BEP.transferFrom·updateUserInfo, M 4, I 4). 꼴 밖 for 10, while 3.
   - M1 9 = M1s 9.
   - 시간(sec_function): 전체 99 중앙값 3.28 · p90 5.146 · 최댓값 385.97 · 합 723.15. M2 를 빼면 98 중앙값 3.26 · p90 4.906 · 최댓값 7.21 · 합 337.18.
5. M1 은 정보가 없다(이 세션 판단, 결정 필요). 9 함수 14 읽기의 원문을 모두 봤다.
   - 모두 0 이 기본값이자 도달 가능한 상태인 플래그·계수였다: `_paused`, `blacklisted[..]`, `_frozenAccounts[..]`, `attachments[..] == 0`, `voted[..]`, `set._indexes[v] != 0`, `guardianIndicesOneBased[addr] > 0`, `counter._type == 0`, `idToOwner[id] == address(0)`(assert·이어서 대입).
   - 그래서 M1 은 도달 불가능 의심을 가려내지 못한다. read-modify-write 를 빼도(M1s) 같은 9 개다.
   - 실제 의심 꼴은 0 읽기가 아니라 칸 사이의 모순이다. 예: ve._mint 케이스는 `idToOwner[10] = 0`(아직 없는 토큰)인데 `tokenToOwnerIndex[10] = 30`, `ownerToNFTokenCount[a1] = 20` 이다. 실제 tx 로는 없는 토큰의 index 가 30 이 될 수 없다. 이런 모순은 계약별 불변식을 알아야 하므로 일반 표지로 잡기 어렵다.
6. 대체안(검증 세션·사용자 결정 필요). 이 세션 권고는 (b).
   - (a) M1 을 그대로 두고 "정보 없음 확인" 과 함께 보고한다.
   - (b) M1 을 빼고 표본 감사로 바꾼다. 묶음 결과에서 무작위 k 함수(예: 30, 시드 고정)를 뽑아, 케이스 상태가 배포부터의 tx 열로 만들어질 수 있는지 미리 적은 기준표로 판정한다: 도달 가능 / 도달 불가(모순 칸·이유) / 모름. 비율과 Wilson 구간을 낸다. 판정은 이 세션이 하고 검증 세션이 독립으로 일부를 다시 판정한다.
   - (c) M1 을 빼고 M2 와 설계 서술만 둔다.
   - (b) 는 판단이 들어가지만 위협 요인에 숫자를 붙일 수 있는 유일한 길이다. (a) 는 숫자가 있으나 뜻이 없다.
7. 상태: 검증 요청. 다음은 (다) — 확인 묶음 뽑기 규칙을 먼저 보낸다.

## B-2026-12-13-122 — 검증 회신 반영: B-119·120·121 (VERIFY_B-2026-12-13-121), M2 한계 덧붙임, (다) 시작: 전체 AST 빌드, 확인 묶음 뽑기 규칙(제안·뽑기 전)

1. 회신 상태: 수치·스크립트 성립(M1 9 함수·읽기 14·서로 다른 칸 13, M2 ve.merge for 829 행 1,022 회·본문 832 행 510 회·M 255, 시간 수치, 표지 밖 루프 수 모두 같음). M1 처리는 사용자 결정 대기 — 검증 세션 권고는 (c′) M1 을 빼고 M2·시간 민감도를 두되, 전수 묶음에서 M2 가 붙은 함수마다 루프를 끝까지 돌게 만든 칸 값이 실제로 만들 수 있는 상태인지 코드로 확인해 원인을 적는 것, (b) 표본 감사는 대안으로 함께 올림.
2. 회신 3 반영: 계획 문서 §F M2 정의에 "리터럴 상한 for 만 본다 — storage 값·배열 길이가 상한인 루프가 케이스 값 때문에 길게 도는 경우는 잡지 못한다(시험에서 이 꼴 for 10, while 3)" 를 더했다. EXPERIMENT_PLAN 34ca1141a739 → d68bf4f95976, LF 735, CR 0.
3. (다) 시작: `survey/shape_survey.py build`(415 타깃, work/<tid>/survey/ 에 forge 빌드, case_v2._build 와 같은 규칙) 을 백그라운드로 돌리는 중이다. 로그 survey/results/build_full.log, 결과 survey/results/build.jsonl. solc 만 쓴다(anvil·엔진 안 씀). 끝나면 scan → summary 와 생성기 모양 판정 대응표를 보낸다.
   - 시작 때 해시: shape_survey.py·shapes_a.py·case_v2.py 는 로그 첫 줄 앞에 적은 값(다음 항목에서 결과와 함께 적는다).
4. 확인 묶음 뽑기 규칙(제안 — 검증 세션 확인 전에는 뽑지 않는다). 스크립트 `baselines/sealed/draw_confirm.py` e34e0fc800c7(아직 --dry 만 돌림).
   - 모집단: Dataset/target_functions.json 의 selected 2,653 − 파일럿 표본 100 = 2,553 함수, 411 타깃. population_sha256 = 7bc70c018e58c5bc61e6598dd5f3c10ef2133a3dc39297baa7b4d7b59cfc0fbf(정렬 definition_id 를 "\n" 으로 이은 것). 입력: target_functions.json 64d7338c3468 · pilot_sample.json 5908c1e6b507.
   - 추가 제외(선택, --exclude): 파일럿 밖에서 개발 중 개별로 본 함수(구현 세션 회귀 시험·국소 재현에 쓴 함수 등). 그 목록이 있으면 빼는 것을 권한다 — 이미 본 함수가 확인 묶음에 들면 "고정 전에 보지 않은 함수" 라는 전제가 깨진다.
   - 크기 n = 150 제안(27-45 (라) "100 이상"). 이유: 비율 추정 반폭이 p = 0.5 에서 100 이면 약 ±10 %p, 150 이면 약 ±8 %p. 튜닝 묶음 크기(약 150)와 같다. 남는 튜닝 모집단은 2,403.
   - 같은 타깃 상한 cap = 2(튜닝 묶음 규칙과 같다). 섞인 순서로 보며 같은 타깃 2 개를 이미 골랐으면 건너뛴다.
   - 층 나누기 없음: 확인 묶음은 모집단을 그대로 대표해야 하므로 모양·completeness 로 나누지 않는다.
   - 시드: 이 세션이 고르지 않는다. 검증 세션이 정해 회신에 적어 주기를 제안한다.
   - 섞기: definition_id 오름차순 목록에 random.Random(seed).shuffle (Python 3.10.11).
   - 봉인: sealed/confirm_<tag>.json(규칙·시드·n·cap·모집단 크기·해시·입력 해시·스크립트 해시·목록)과 .sha256. 표준 출력은 해시·수만 낸다. 공개는 파일 해시·시드·모집단 해시뿐이다.
   - 뒤 처리: 생성 전수 점검(27-45 (아) (3))과 튜닝 묶음은 모집단 − 확인 묶음에서 한다. 그 차집합 목록은 이 세션 안에서만 만들고 구현 세션에는 넘기지 않는다(실패·변화 목록과 집계만).
5. 상태: 검증 요청(뽑기 규칙 확정·시드). 

## B-2026-12-13-123 — 검증 회신 반영: B-122 (확인 묶음 뽑기 규칙 확정), baseline 몫 추가 제외 목록, 뽑기 스크립트 수정

1. 회신 상태: 규칙 성립. 검증 세션이 정한 값: n = 150, cap = 2, 층 나누기 없음, 섞기·고르기는 제안대로, 추가 제외 = 파일럿 밖에서 개발 중 개별로 본 함수(구현 세션 몫 + 이 세션 몫).
   - 시드는 검증 세션이 정해 보냈다. 이 세션은 시드를 봉인 파일 안에만 둔다 — LOG·EXPERIMENT_PLAN 에 적지 않는다(검증 세션 지시: 시드·스크립트·모집단이 함께 공개되면 목록을 다시 만들 수 있다). 공개는 봉인 파일 해시·모집단 해시·n·cap 까지.
   - 같은 회신의 F-23 M1 "(b) 사용자 결정" 은 검증 세션이 곧바로 취소했다(사용자 원문 "아냐 어떤게 더 나은지 판단이 안되서 더 자세히 각 선택별 영향에 대해 설명해줄래?"). 결정 대기이고 계획 문서 §F 는 고치지 않았다.
2. baseline 몫 추가 제외: 0 함수. `baselines/sealed/exclude_baseline.txt` e3b0c44298fc(빈 파일), 이유 `exclude_baseline.reasons.md` 0506cb5ba82c.
   - 하네스 실행 기록 전부의 function_id 를 selected 와 맞추면 파일럿 밖 0(맞추지 못한 6 개는 시그니처 표기 차이인 파일럿 함수). s0.json 은 Vault 예제, build_survey 는 타깃 단위.
   - 이 세션 문서에서 타깃 id 와 Contract.f 가 300 자 안에 함께 나오는 파일럿 밖 함수는 2 개였으나 둘 다 파일럿 함수의 같은 이름 다른 오버로드였다(원문은 파일럿 함수를 가리킴). 이름만 맞추면 47 개지만 다른 타깃 사본이 섞인 과대 일치다.
   - halmos 배치(temp/halmos_backup, gen_F_315 케이스 373·199 항목)는 일괄 실행·집계만이라 넣지 않았다. 검증 세션 판단을 묻는다.
3. 뽑기 스크립트 수정(회신 4): `draw_confirm.py` e34e0fc800c7 → a62181265fa6(LF).
   - docstring 규칙 줄을 확정 문구로 바꿨다(봉인 파일의 rule 에 들어간다).
   - body 에 python = sys.version, exclude = {file, sha256, n} 를 넣었다.
   - --dry(제외 파일 = exclude_baseline.txt): 모집단 2,553(파일럿 제외 100, 추가 제외 0), 타깃 411, population_sha256 7bc70c018e58…0fbf.
4. 다음(회신 5 순서): 구현 세션 목록을 받으면 두 목록을 합친 `sealed/exclude_confirm.txt` 의 해시를 LOG 에 적고 --dry 를 다시 보낸다 → 검증 세션 확인 뒤 뽑기·봉인.
5. 상태: 검증 요청(halmos 판단, 스크립트 a62181265fa6).

## B-2026-12-13-124 — 검증 회신 반영: B-123 (회신 메시지가 기록), halmos 배치 제외 안 함

1. 회신 상태: B-123 성립(draw_confirm.py a62181265fa6, exclude_baseline.txt 빈 파일, 찾은 방법).
2. halmos 배치는 추가 제외에 넣지 않는다(검증 세션 판단). 제외 기준 = 함수 단위로 케이스·결과·원문을 보고 생성기·하네스를 그 함수에 맞춰 고쳤을 수 있는 것. 그 배치는 집계만 봤고, 옛 생성기 판(gen_F) 케이스이며, halmos 는 2026-12-07 중단됐다.
   - 이 판단을 `sealed/exclude_baseline.reasons.md` 3 에 덧붙였다: 0506cb5ba82c → 아래 해시.
3. 다음: 구현 세션 목록 → 합친 exclude_confirm.txt 해시·--dry → 검증 세션 확인 → 뽑기·봉인.
4. 상태: 기록 항목.
   - exclude_baseline.reasons.md 049440e8c185

## B-2026-12-13-125 — 사용자 결정: F-23 M1 → (b) 표본 감사 (검증 세션 전달), 계획 문서 §F, (다) 정적 전수 조사 빌드·조사 결과

1. 사용자 결정(원문, 검증 세션 전달): "나로 하고 싶은데 그래야 어느정도 논리방어가 되지 않을까?" — 검증 세션이 (가) M1 유지·(나) 무작위 k 표본 감사·(다) M1 빼고 M2 원인 확인만, 셋의 영향을 설명한 뒤의 답이다. "나" = 이 세션 제안 (b).
   - 확정: M1 을 빼고 (b) 표본 감사로 바꾼다. M2·시간 민감도는 그대로.
   - 제안(검증 세션, 사용자 설명·반대 없음·명시 지목 아님): 확인 묶음(150) 실행 결과에서 k = 30(시드 고정), 기준표를 판정 전에 계획 문서에 고정·해시·검증 세션에 먼저 보냄, baseline 이 30 판정·검증 세션이 보지 않고 약 10 독립 판정, 비율·Wilson 95 % 구간(모름 포함), M2 표지 함수도 같은 기준표로 원인 판정.
   - DECISIONS C-29 는 구현 세션 몫.
2. 계획 문서 §F: M1 항목을 "M1 은 쓰지 않는다 — 표본 감사로 바꾼다(확정)" 와 "표본 감사 실행 조건(제안)" 으로 바꿨다. 폐기한 M1 의 정의·시험 결과는 이유로 남겼다. EXPERIMENT_PLAN d68bf4f95976 → 75471d9f36b0, LF 744, CR 0.
3. (다) 빌드: `survey/shape_survey.py build`(shape_survey 6f2cdb75d76e · shapes_a 20ef5cb78c3b · case_v2 4e3db9b3f3f6) → 415/415 ok, 합 502.7 s. build.jsonl 06e0a7b04666, build_full.log 4af5160d7ec7.
4. (다) 조사: `shape_survey.py scan --source survey --out full_survey` → selected 2,653 · scanned 2,653 · 위치 오류 0 · 빌드 없는 타깃 0 · 함수 못 찾음 0. 모양 50 개.
   - 파일: full_survey.jsonl 93696499dcf7 · .summary.json 44622beb3cdc · .log f08cfdab6bcc.
   - 파일럿 덮음 3 미만 모양(튜닝 묶음 규칙 27-45 (나) 의 대상): A12_yul_env_global 모집단 13 · 덮음 1, A15_crypto_precision 76 · 2, A28_memory_copy_key 15 · 1, A34_try_catch 34 · 0, A35_new_contract 28 · 0, A36_this_call 7 · 0, B7_external_library 36 · 1.
   - 엔진 필요: summary 의 engine_needed 3 가지(정적 Yul 미지원 kind·옮길 수 없는 키·library storage 바인딩)와, AST 근사라 행에 engine_needed 를 붙이는 A11·A29·A31.
5. 일관성 확인: 앞선 파일럿 조사 `pilot_exec_v2_m7new`(파일럿 타깃의 selected 995 함수, exec_v2 빌드)와 같은 함수끼리 표지를 대조했다.
   - src 위치까지 보면 많은 표지가 다르다 — exec_v2 빌드는 private 패치·하네스 감싸개로 바이트 위치가 밀리기 때문이다.
   - src 를 빼면 표지 유무 차이 0, 값 차이는 B5_visibility 6 개뿐이다: exec_v2 빌드가 private → internal 로 패치한 소스를 읽어 internal, 새 조사는 원본이라 private. 새 조사가 맞다.
6. 상태: 검증 요청(조사 결과, 생성기 모양 판정 대응표는 메시지로).

## B-2026-12-13-126 — 확인 묶음 추가 제외 목록 합침(76), --dry, 계획 문서에 확인 묶음 규칙·민감도

1. 검증 세션 지시대로 `baselines/sealed/exclude_confirm.txt` 를 만들었다: a4d17e8a55b8, 76 줄(정렬·중복 없음·LF).
   - (a) 구현 세션 `reviews/runlogs/I-2026-12-13-89/excluded_defs.txt` e9e06e52454e, 65 개(모두 selected 안, 파일럿 ∩ 0, 중복 0 — 이 세션도 다시 확인).
   - (b) baseline `exclude_baseline.txt` 0 개.
   - (c) 검증 세션 판단: 타깃 ERC721_fefff26c 의 선정 함수 17 개 전부(KNOWN_ISSUES I19 의 "9 건" 이 어느 함수인지 기록에 없음). (a) 와 겹침 6 → 더해지는 것 11. 파일럿 ∩ 0.
   - 합계 76. 이유 파일 `exclude_confirm.reasons.md` 290b83b4be6d.
2. --dry(`draw_confirm.py` a62181265fa6, --exclude exclude_confirm.txt): 모집단 2,477(파일럿 제외 100, 추가 제외 76), 타깃 404, population_sha256 09f034310a2da5ba3b02d8dd6e0421928b9587b20c4c50a284ddc80b114ffbd4. 검증 세션 기대값과 같다.
3. 계획 문서 §E 에 확인 묶음 규칙 한 항목을 더했다(모집단·n 150·cap 2·층 없음·공개 범위·시드는 고정 뒤 공개, 형제 함수를 빼지 않는 대신 "파일럿과 같은 타깃 / 다른 타깃" 으로 나눈 결과를 함께 냄 — 검증 세션 제안). EXPERIMENT_PLAN 75471d9f36b0 → 04c9ca1b3831, LF 747, CR 0. 시드 값은 적지 않았다.
4. 상태: 검증 요청(뽑기 허락).

## B-2026-12-13-127 — 확인 묶음 v1 뽑기·봉인

1. 검증 세션 허락(B-126 회신: exclude_confirm.txt a4d17e8a55b8 76 줄과 --dry 2,477 · 404 · 09f03431…ffbd4 를 독립 확인)에 따라 뽑았다. 명령: `draw_confirm.py --seed <검증 세션이 준 값, 봉인 파일 안에만> --n 150 --cap 2 --tag v1 --exclude exclude_confirm.txt`(sealed 폴더, draw_confirm.py a62181265fa6).
2. 결과(공개 범위만): `baselines/sealed/confirm_v1.json` sha256 3f5a66bc93ea19af80eec90889212a51af26a0e94d9c6aabeb959daf00ee2cb6(`confirm_v1.sha256` 와 같음), n 150, 타깃 116, cap 2, population_sha256 09f034310a2da5ba3b02d8dd6e0421928b9587b20c4c50a284ddc80b114ffbd4.
   - 이 세션은 봉인 파일을 열지 않았다. 표준 출력의 시드 표기도 이 기록에 옮기지 않았다.
   - sealed 폴더에 이 세션이 만들지 않은 `seed_derivation_verify.txt` 가 있다(검증 세션 것으로 보임). 열지 않았다.
3. 뒤 규칙(검증 세션 회신): confirm_v1.json 은 생성기·하네스 고정 때까지 아무도 열지 않는다. 차집합은 스크립트로 읽기만 하고 목록을 출력·기록하지 않는다. 생성 전수 점검 (라) 의 --defs = (모집단 2,477 − 확인 묶음 150 = 2,327) ∪ 제외 76 이고, 수와 해시는 (라) 시작 때 보고한다. 제외 76 은 확인 묶음에서만 빠진다.
4. 계획 문서 §E 에 "추가 제외 76 은 확인 묶음에서만 빠진다 — 튜닝·전수 점검에는 들어간다" 와 봉인 해시·n·타깃·cap·모집단 해시를 적었다. EXPERIMENT_PLAN 04c9ca1b3831 → 아래 해시.
5. 상태: 검증 요청.
   - EXPERIMENT_PLAN.md d435ccb24f5c, LF 749, CR 0.
6. 정정(검증 세션, 같은 회신의 뒤이은 메시지): 위 3 의 (라) --defs 는 27-45 (아)(3) 대로 "확인 묶음을 뺀 나머지 전체" = 2,653 − 150 = 2,503(= 2,327 + 제외 76 + 파일럿 100)이다. 파일럿 100 도 들어간다.

## B-2026-12-13-128 — 검증 회신 반영: B-127 (회신 메시지가 기록), 봉인 독립 재현 일치

1. 회신 상태: 성립. 검증 세션이 confirm_v1.json 을 열지 않고 같은 규칙(draw_confirm.population·시드·n 150·cap 2·같은 키 순서의 body)으로 메모리에서 다시 만들어 바이트 sha256 만 비교했다 → 3f5a66bc…2cb6 같음, 타깃 116 같음. 봉인 내용이 확정 규칙과 공개 입력에서 결정적으로 나온 것이 확인됐다.
2. seed_derivation_verify.txt 는 검증 세션 파일(시드 정한 방법)이다. 고정 때 시드와 함께 공개한다.
3. 다음: (라) 준비. 시작 전에 gen_sweep.py 해시·--defs 수·해시, deps 지문 일치, 상한값(27-48), 예상 시간(d2-b.5 생성 시간 기준)을 보낸다. 생성기 실행은 검증 세션이 구현 세션 엔진 작업과 겹치지 않게 조율한 뒤 시작한다.
4. 상태: 기록 항목.

## B-2026-12-13-129 — (라) 생성 전수 점검 준비: 목록·deps 지문·상한·예상 시간 (실행 전)

1. 목록: `baselines/sealed/sweep_defs_v1.txt`(봉인 폴더, .gitignore 됨). selected 2,653 − 확인 묶음 150 = 2,503 줄(파일럿 100·추가 제외 76 포함), 412 타깃. sha256 4a79b991a03005e290d1ec403f09974b3cd387d60a8621ed1e9e41cec37cf53f.
   - confirm_v1.json 은 스크립트로 읽어 집합 차만 만들었고, 목록을 출력·기록하지 않았다(단언: 150 개, selected 안, 파일럿·제외와 겹침 0).
2. 감싸개 `baselines/sweep/gen_sweep.py` 9da31e3fd67d(고치지 않음). 생성기 gen_cases.py 0ed9beec13a9(VERSION 문자열 d2-a.17 — 파일 안 VERSION 은 옛 표기이고 생성기 판은 base_point.py VERSION d2-b.5 다, manifest generator = d2-b.5).
3. deps 전제: `gen_sweep._deps_check()` 를 따로 불렀다 → 415 타깃 모두 지금 엔진 지문 46c58074a66eee3cafd816a4339d7f0632396faebda1aa6e63e31fd96c79adde 와 같다(어긋남 0, 못 읽음 0).
4. 상한(27-48): 함수 1200 s(--func-timeout), 타깃 회차 1800 s(--target-timeout), 회차 수 200(생성기 기본값).
5. 예상 시간(d2-b.5 파일럿 생성 기준: 75 타깃·100 함수 597 s, 그중 ve.merge 약 267 s).
   - ve.merge 를 뺀 99 함수가 약 330 s → 함수당 약 3.3 s. 2,503 × 3.3 ≈ 8,300 s ≈ 2.3 시간 + ve.merge.
   - 꼬리: 파일럿은 100 중 1 개만 evaluate 60 s 초과(260 s)였다. 모집단에서 같은 비율(약 25 개)이 300 s 씩 걸리면 약 2 시간이 더해진다. 그래서 2.5–5 시간으로 본다. 상한에 걸리는 함수가 많으면 더 길어진다(함수당 최대 1200 s).
6. --commit: HEAD 는 ce923f23af348edeb269b759e6bee8e98970b873 이고 작업 트리가 dirty 다(생성기 파일 수정이 커밋 안 됨). 재현은 meta 의 generator_files_sha256 으로 된다. 사용자가 먼저 커밋할지 묻는다(커밋은 사용자 몫).
7. 상태: 검증 요청(실행 시작 조율).

## B-2026-12-13-130 — 검증 회신 반영: B-125 (VERIFY_B-2026-12-13-125), 튜닝 묶음 덮음 대상 모양 기록

1. 회신 상태: 검증 세션 대조 범위에서 성립. M1–M10 정의 일치는 구현 세션 검토 뒤 덧붙는다.
   - 해시 5 개 같음. summary.json 에 함수 목록 없음을 확인했고, 구현 세션에는 summary.json 과 shapes_a.py 만 넘겼다.
   - 독립 대조(audit_completeness AST 폐포, 깊이 6, 2,653, 오류 0): 같은 것 8(A34 34·A36 7·B7 36·A30 110·B6 117·B4b 449·B5 1,014 함수별 값까지).
   - A35 28 대 21: survey 에만 있는 8 은 Yul create/create2(검증 세션 폐포는 Yul 을 안 봄), 검증 세션에만 있는 1(PoolConfigurator.initReserves)은 아래 2 의 정의 차이.
   - A9 98 대 151: survey 에만 14 = yul_call, 검증 세션에만 67 = Address.(_)functionCallWithValue 안의 call{value} 에 리터럴 0 을 넘기는 감싸개 경로 → 27-46 의 0 값 제외로 survey 가 맞다.
   - 설명 안 된 차이 0.
2. 정의 차이(결함 아님, 고치지 않고 대기): survey 는 public·external 라이브러리 함수 본문을 폐포에 넣지 않는다(shape_survey.py 291 행). 그 코드는 DELEGATECALL 로 대상 storage 문맥에서 실행되므로 실행 코드의 일부다. 영향은 B7 36 함수 한정, 실제 차이 1 함수. 생성기 Walk 와 맞출지 계획 문서 한계로 적을지는 구현 세션 검토(Walk 가 public 라이브러리를 걷는지) 뒤에 정한다.
3. 회신 4 반영: 계획 문서 §E 에 튜닝 묶음에서 채울 모양 7 개(A12·A15·A28·A34·A35·A36·B7, 모집단·파일럿 덮음 수)를 적었다. EXPERIMENT_PLAN d435ccb24f5c → 아래 해시.
4. 상태: 기록 항목. (라) 는 B-129 회신(시작 조율·커밋 여부)을 기다린다.
   - EXPERIMENT_PLAN.md 7d30f68f0fc8, LF 752, CR 0.

## B-2026-12-13-131 — 검증 회신 반영: B-129 (회신 메시지가 기록), 사전 점검 성립·커밋 여부 사용자 답 대기

1. 회신 상태: 사전 점검 성립.
   - sweep_defs_v1.txt 4a79b991…: 2,503 줄·정렬·CR 0. 검증 세션이 확인 묶음을 열지 않고 메모리에서 만든 "selected − 확인 묶음" 과 같고, 해시도 같은 규칙(정렬 + 줄마다 \n)으로 같다.
   - gen_sweep.py 9da31e3fd67d 고치지 않음, 생성기 다섯 파일 해시 같음(모두 cases_b manifest d2-b.5 02:51 보다 먼저 고쳐짐 → d2-b.5 와 같은 판), 상한 1200 / 1800 / 200 회차 = 27-48.
2. 커밋 여부는 사용자 결정 사항이라 검증 세션이 물었다. 검증 세션 권고: "+dirty 로 바로 돌린다"(재현은 meta 의 생성기 파일 sha256 과 deps 엔진 지문, 개발용 점검). 이 세션도 같은 의견이다.
3. 답이 오면 검증 세션이 시작을 알리고, 그때 구현 세션 엔진 실행을 끝날 때까지 멈춘다. 그때까지 시작하지 않는다.
4. 상태: 기록 항목.

## B-2026-12-13-132 — (라) 생성 전수 점검 sweep_v1 시작, survey v2 수정 착수(코드만)

1. 커밋(검증 세션 관리, 사용자 결정 "커밋 먼저 할게. ignore 할꺼 분류해서 넣어줘"): 3d40026fcb8a90d48de18e59e1a9e63394dcf8a8 "261213 1124 push", 작업 트리 깨끗. 커밋 준비 동안 이 세션은 저장소 파일을 쓰지 않았다.
2. (라) 시작(검증 세션 허락): `gen_sweep.py run --defs sealed/sweep_defs_v1.txt --out sealed/sweep_v1 --commit 3d40026fcb8a90d48de18e59e1a9e63394dcf8a8 --func-timeout 1200 --target-timeout 1800`(baselines 폴더, 백그라운드). 시작 2026-12-13T11:25:45.
   - 출력은 봉인 폴더 안(sealed/sweep_v1, .log, .meta.json, 감싸개 로그 sweep_v1.wrapper.log).
   - meta: n_defs 2,503, defs_sha256 4a79b991…f53f, 생성기 파일 해시는 B-129 와 같음, deps 엔진 지문 46c58074a66e…(415 타깃 확인), 판 gen_cases d2-a.17(옛 표기)·base_point d2-b.5.
   - 도는 동안: survey v2 는 코드 수정까지만 하고 scan 은 돌리지 않는다. anvil 쓰지 않는다. 구현 세션 엔진 실행 정지(검증 세션 조율).
3. survey v2 수정 착수(검증 세션 전달, 구현 세션 검토 I-2026-12-13-92 review_M1_M10.md 2d613feca5ca): before 사본 `runlogs/B-2026-12-13-132/before/` shape_survey.py 6f2cdb75d76e · shapes_a.py 20ef5cb78c3b(재현 목록 B-001 이 가리킴). 수정 내용과 해시는 다음 항목에 적는다.
4. 상태: 기록 항목(실행 중).

## B-2026-12-13-133 — survey v2 코드 수정(구현 세션 M1–M10 검토 반영, scan 은 (라) 뒤)

1. 근거: 검증 세션 전달 — 구현 세션 검토 `runlogs/I-2026-12-13-92/review_M1_M10.md` 2d613feca5ca, 정본 정의 SHAPE_DEFINITIONS_GENERATOR 7c0cfd448f43. before 사본은 B-132 3.
2. `survey/shape_survey.py` 6f2cdb75d76e → c9746f8dfb96(CRLF 743/743).
   - `Closure._callees`: 라이브러리 함수를 visibility 와 무관하게 따라간다(생성기 ast_conds._callee 와 같은 공통 폐포). 주석 두 곳 정정.
   - summary 에 survey_version("v2")·files_sha256(shape_survey·shapes_a)를 넣는다.
3. `survey/shapes_a.py` 20ef5cb78c3b → 880d601d03fd(CRLF 738/738).
   - 공통 `_origins`: 식의 뿌리가 state(상태변수·그 경로를 가리키는 storage 포인터)/param(타깃 파라미터)/global/local/other 인지, callee 파라미터는 폐포 안 모든 호출 지점 인자로 치환(using-for 의 묶인 값 포함, 고리는 끊음). 호출 지점 기록에 호출 노드를 더했다(_zero_value 언팩만 바뀜).
   - M7(A9): Yul `selfdestruct` → sub selfdestruct.
   - M8(A11): builtin 분류를 엔진 표 `engine_api.yul_builtin_kind` 로(이름 조회만, 캐시). state_op·terminate·control 만 센다. 같은 블록에서 정의한 Yul 함수의 호출은 정의(control)로 이미 세므로 건너뛴다. 옛 표 YUL_STATE_OP·YUL_TERM 과 sub "call" 은 없어졌다.
   - M4(A20): `_len_kind` — 동적 배열(`[]` 로 끝남, 원소가 bytes·string 이어도) = dynamic_array, bytes·string = dynamic_bytes, bytesN·정적 배열은 세지 않는다. X 출처가 state·param 일 때만. dynamic_array 에 elem_bytes_string·want_len_gt8·written_before(검사 앞 같은 X 의 push·pop) 하위 표지.
   - M5(A21): A·B 모두 동적 배열·출처 state/param 일 때만. 묶음을 함수 단위로 모아 group_sizes 를 한 번 센다(노드마다 덮어쓰던 결함 고침, 키 = (노드 id, 식)). 원소 bytes·string 이면 sub elem_bytes_string.
   - M2(A28): index 식은 지역 memory 변수 또는 그 멤버 사슬만(index 사슬 제외). "storage 읽기" = 초기화식이 접근 경로 식이고 뿌리 출처가 state 뿐(struct 생성식·호출 제외). 풀 수 있음 = 초기화식 이름의 출처가 모두 state·param·global(치환 포함).
   - M9(A22): (a) 파라미터 판정을 치환 출처로(callee 파라미터 산술 포함). (b) `-=`·`-` 의 빼는 값도 치환 출처. SafeMath `.sub` 는 solc 0.8 미만, 라이브러리 sub(trySub 제외), 빼이는 값 상태변수 칸, 빼는 값 칸이나 파라미터(using-for 와 직접 호출 두 꼴).
   - 일치로 검토된 M1·M3·M6·M10 은 고치지 않았다(공통 폐포 변경의 영향만 받는다).
4. 검사: py_compile 통과. scan 은 (라)가 도는 동안 돌리지 않는다(검증 세션 지시). (라)가 끝나면 v2 scan 을 돌려 v1 대비 모양별 수 변화를 낸다.
5. 상태: 기록 항목(결과는 scan 뒤 검증 요청).

## B-2026-12-13-134 — survey v2 보충 수정(구현 세션 재검토 I-2026-12-13-95, 검증 세션 전달), scan 은 (라) 뒤

1. 근거: `runlogs/I-2026-12-13-95/review_survey_v2.md` 93cc183f0e0d, 검증 세션이 코드 위치 확인. `shapes_a.py` 880d601d03fd → 1921d793b7fb(CRLF 798/798). shape_survey.py 는 그대로 c9746f8dfb96.
   - 고치기 전 판 사본은 B-133 판(880d601d03fd)이라 따로 두지 않았다 — B-132 before 가 v1, 이 항목 이전 판은 B-133 기록의 해시로 가리킨다(작업 중간판, 결과를 낸 적 없음).
2. 경로별 출처(요청 1): 합집합 `_origins` 를 `_chains`(노드에서 타깃까지 호출 지점 사슬, 캐시, CHAIN_CAP 64) + `_origin1`(한 경로 위 출처)로 바꿨다.
   - M4(A20): 한 경로라도 state·param 이면 센다, 섞이면 sub mixed_origin, 상한이면 chain_cap.
   - M5(A21): A·B 각각 한 경로라도 state·param, 섞이면 mixed_origin.
   - M2(A28): storage 읽기 = 한 경로라도 초기화식 뿌리가 state. 풀 수 있음 = 한 경로에서 초기화식의 모든 이름이 state·param·global(경로 상관 유지). 일부 경로만이면 mixed_origin, 상한이면 chain_cap.
3. modifier 인자 치환(요청 2): 폐포 노드의 ModifierInvocation 인자를 그 modifier(선형화로 푼 정의)의 호출 지점으로 넣었다(생성기 ast_conds._walk_function 201–212 와 같음).
4. M9 상태 판정(요청 3): (a) 의 st, (b) 의 `-=`·`-`, SafeMath 의 빼이는 값·빼는 값을 `_state_ids`(직접 참조) 대신 출처(state)로 본다 — 라이브러리 storage 포인터 `self.total -= v` 를 잡는다.
5. SafeMath 판 제한 삭제(요청 4, 검증 세션 판단): 0.8 이상에서도 센다. trySub 제외·빼는 값 조건은 그대로.
6. M5 묶음 키(요청 5): 식의 이름이 모두 상태변수면 ("state", 식) 으로 함수 전체에서 묶고, 그 밖은 (노드 id, 식). 한계는 머리말에 적었다.
7. 검사: py_compile 통과. scan 은 (라) 뒤(검증 세션 지시).
8. 상태: 기록 항목.

## B-2026-12-13-135 — survey v2 마지막 보충(구현 세션 재확인 I-2026-12-13-98, 검증 세션 전달), 리뷰는 여기서 닫고 (라) 뒤 scan

1. 근거: `runlogs/I-2026-12-13-98/review_survey_v2b.md` 674f296cddeb(I-95 지적 해소 확인, 남은 것 중 아래만 고침). `shapes_a.py` 1921d793b7fb → 2b0750633e89(CRLF 875/875). shape_survey.py c9746f8dfb96 그대로.
2. 꼭 고칠 것(상한으로 M9 가 조용히 빠짐): 식 하나의 출처만 묻는 곳(M4 X, M5 A·B, M9 stl·pl)은 경로를 열거하지 않고 메모이즈 합집합 `_OriginU` 를 쓴다(상한 없음, (노드, 파라미터) 마다 한 번, 고리의 되돌아오는 간선 = other). "한 경로라도" = 합집합이 state·param 을 품음, 섞임 = 합집합에 그 밖 → mixed_origin.
   - `_chains` 는 M2 "풀 수 있음" 에만 쓰고, 상한이면 chain_cap. M4 의 chain_cap 표시는 없앴다. 모양별 chain_cap 수는 summary 의 하위 표지 수로 나온다.
3. 싸게 고친 것: M9 의 state·param 판정을 피연산자 접근 경로의 뿌리로(`_operands` — index 식 안은 보지 않음, 호출 결과·리터럴 제외). M2 의 oks 는 초기화식 뿌리가 state 인 경로에서만 본다.
4. 한계로 머리말에 적은 것: M5 의 A·B 진입 출처가 서로 다른 경로여도 센다. 되부름은 survey 가 고리에서 끊고(other) 생성기는 깊이 상한에서 끊는다.
5. 검사: py_compile 통과. scan 은 (라) 뒤. 그다음 v1 대비 모양별 변화와 chain_cap 수로 검증 요청.
6. 상태: 기록 항목.

## B-2026-12-13-136 — (라) 생성 전수 점검 sweep_v1 끝남: 결과 요약과 구현 세션용 실패 보고

1. 실행: 커밋 3d40026f, `gen_sweep.py run`(9da31e3fd67d), defs = 확인 묶음 제외 집합 2,503 함수(sha256 4a79b991a030), 함수 상한 1200 s·타깃 상한 1800 s. 시작 11:25:45, 끝 13:15:48, 벽시계 6,603.2 s, 종료 코드 0. 생성기 판 gen_cases d2-a.17·base_point d2-b.5, deps 엔진 지문 46c58074a66e(415 타깃 확인), Python 3.10.11. 412 타깃을 돌았다.
2. 산출물(봉인 안, 해시만): manifest.json 13cfa53a4211, _validate/rows.jsonl a8e355634c95, _validate/cases.jsonl a186206060f8, sweep_v1.log 20d1f5737eeb, sweep_v1.meta.json b0768404a048, sweep_v1.wrapper.log 9282d5077a52.
3. manifest summary(집계):
   - stage 는 2,503 모두 ok, functions_without_case 0, 케이스 2,503(B0 하나씩), invalid_cases 0.
   - completeness: full 1,388, partial 662, unsupported 453. unsupported_reason: yul 275, library_storage_param 104, eth_transfer 71, engine_error 3.
   - engine_check: ok 2,269, yul_unsupported 231, engine_error 3. unfilled_by: tool 2,244, generator 697, unknown 0.
   - 상한: generation_cap_cases 비어 있음, at_or_over_limit 0(1200 s 에 닿은 함수 없음).
4. 함수별 시간 분포(rows.jsonl time_s, 2,503 함수):
   - analyze: p50 0.939, p90 4.038, p99 8.765, 최대 10.459, 합 4,164.4 s.
   - evaluate(입력 거부 재실행 합): p50 0.072, p90 0.432, p99 8.253, 최대 267.932, 합 1,908.9 s. 60 s 초과 7 함수, 모두 evaluate 1 회다(ve.sol 3, VotingEscrow.sol 4).
   - structure 합 52.5 s, build 합 4.2 s. 네 단계 합 약 6,130 s 와 벽시계의 차이(약 470 s)는 타깃 로드·워커 기동이다.
5. 구현 세션용 보고(봉인 밖, 실패·표시 대상만): `runlogs/B-2026-12-13-136/sweep_v1_report/report.json` e15f1d02e4e9, 케이스 사본 61 개. `gen_sweep.py report` 출력: failed_rows 0, flagged_cases 61, slow 7.
   - engine_error 3: ArthLendingAMO.showAllocations·ArthPoolInvestorForV2.showAllocations("ValueError: call to 'mul': expected 2 arguments, got 1"), Controller.removeStableCoin("ValueError: storage 참조 'self' 를 묶기 전에 썼다"). 오류 문구는 케이스 사본의 engine_check.first 에 있다. report 의 flagged_cases 행은 cases.jsonl 을 옮긴 것이라 문구 칸이 없다(engine_check_first 가 null 로 보인다).
   - criterion_b_violations > 0: 3 케이스, 각 1(UniswapV2ERC20 2227:306:0 full, ConfiguratorLogic 1362:2119:13 partial, PoolConfigurator 10067:706:23 partial).
   - base_conflicts > 0: 55 케이스, 합 123, 14 타깃(full 27, partial 24, unsupported 4).
   - invalid_reason 은 0 이다.
6. 판단:
   - 이번 판은 실행 결손(stage·상한·무효)이 없다. 고칠 대상은 엔진 오류 3, 판단 기준 B 위반 3, 기준점 겹침 55 다. 앞의 두 종은 구현 세션 범위(엔진·생성기)다.
   - 기준점 겹침이 "고칠 결손" 인지 "기록만 할 성질" 인지는 생성기 정의(DECISIONS 27-3x 기준점 겹침 옮기기)에 달렸다. baseline 은 판단하지 않고 그대로 넘긴다.
7. 다음: 검증 회신 뒤 보고 폴더를 구현 세션에 넘긴다(검증 세션 경유). 그사이 survey v2 scan 을 돌린다((라)가 끝났으므로 엔진·anvil 작업이 겹치지 않는다).
8. 상태: 검증 요청.

## B-2026-12-13-137 — B-136 6 의 바로잡기: base_conflicts 의 뜻

1. B-136 6 은 base_conflicts 를 27-39(기준점 겹침 옮기기)와 연결했는데 틀렸다. `base_point.py` 129·244 행을 보면 conflicts 는 같은 칸에 기준점 값 요구가 둘 이상 온 기록이다. 하나는 먼저 정한 값을 남기고 나중 요구를 버린 것(kept/wanted)이고, 다른 하나는 비교를 만족할 값이 없는 것(why=unsatisfiable)이다. 27-39 의 서로 다른 칸 겹침과는 다르다.
2. 보고 사본 61 개에서 센 값: kept/wanted 118, unsatisfiable 5, 합 123(B-136 5 와 같다).
3. 판단: kept/wanted 는 경계 하나만 맞출 수 있는 칸의 성질이라 기록 대상이다. unsatisfiable 5 는 생성기 판단을 구현 세션에 묻는다. baseline 은 고치지 않는다.
4. 상태: 기록 항목(B-136 검증 요청에 함께 적는다).

## B-2026-12-13-138 — survey v2 전체 scan 결과와 v1 대비 모양별 변화

1. 실행: (라)가 끝난 뒤(13:15:48) `shape_survey.py scan --source survey --out full_survey_v2`, 종료 코드 0. 코드 shape_survey.py c9746f8dfb96·shapes_a.py 2b0750633e89(summary 의 files_sha256 에 같이 남음), survey_version v2. 2,653 선정 = 2,653 조사, locate_errors·targets_without_build·function_not_found 0.
2. 산출물: `survey/results/full_survey_v2.jsonl` 458773e4e67e, `.summary.json` ec6d3efb3c3f, `.log` 636dbe67abdf. v1(full_survey.*)은 그대로 둔다.
3. 모양 수는 50 = 50 이다. 바뀐 모양은 25 이고 나머지 25 는 모집단·파일럿·하위 표지가 같다. 줄어든 모양:
   - A28(M2) 15 → 0, 파일럿 1 → 0. v1 의 15 는 모두 v2 정의 밖이다.
     - 4 건은 index 가 지역 배열의 원소다(Payments `tokenPayments[allPaymentIds[i]]` 3, PoolAddressesProviderRegistry 1). v2 는 index 사슬을 뿌리로 보지 않는다.
     - 11 건은 VotingEscrow `pointHistory[_checkpointVars.currentEpoch]` 이고, 초기화식이 struct 생성식이라 storage 읽기가 아니다.
   - A20(M4) 244 → 65, 파일럿 14 → 6. 179 건이 빠졌고 새로 든 것은 0 이다. 빠진 것은 거의 모두 호출 결과로 받은 지역 bytes 다(`returndata`·`reason`·`data`·`result` .length). v2 의 출처 규칙(state·param)대로다.
   - A11 322 → 321: ConsiderationPure._assertValidBasicOrderParameterOffsets 가 빠졌다. `calldataload` 를 엔진 `yul_builtin_kind` 가 해석함(None)으로 낸다. 하위 표지 call 42 가 없어졌는데, 그 함수들은 다른 kind 로 남아 모집단은 줄지 않았다.
4. 늘어난 모양:
   - A22(M9) 287 → 410, 파일럿 8 → 16. 새로 166, 빠짐 43.
     - 늘어난 쪽: b_sub +155, a_slot_vs_slot +108, b_sub_assign +40, a_slot_param_arith +25. 라이브러리 함수를 가시성과 상관없이 폐포에 넣었고 출처를 합집합으로 보기 때문이다(예: SafeMath 본문 `a - b` 의 a 가 호출 지점에서 state).
     - 줄어든 쪽: b_safemath_sub −90. 빼이는 값이 state 여야 한다(B-133·134). 빠진 예는 `_COLLATERAL.balanceOf(this).sub(x)`(외부 호출 결과)와 `projectStakeCap[id] -= getUserTicketValue(...)`(빼는 값이 호출 결과)다.
   - A24(M5 아님, 입력끼리 비교) 483 → 738, 파일럿 22 → 35. 새로 258 이고, 대부분 SafeMath `require(b <= a, …)` 가 폐포에 든 것이다(82 타깃). 빠짐 3 은 VotingPower 2(라이브러리 storage 포인터 경로)·WadRayMath.wadToRay 1(식 안 대입)이다. 빠진 3 은 원인을 줄 단위로 보지 않았다.
   - A16 532 → 548, A17 258 → 277: 라이브러리 함수 폐포(Aave `getActive`·`isUsingAsCollateralAny` 등)다.
   - 그 밖의 소폭 증가는 같은 원인(폐포 확대)으로 보인다. 모양별로 하나씩 대조하지는 않았다: A1 +9, A2 +4, A3 +13, A4 +7, A5 +7, A6 +15, A7 +20, A8 +10, A13 +10(extcodehash), A19 +3, A25 +27, A26 +7, A27 +1, A29 +12, A31 +18, A35 +1, A37 +13, B10 +18, B11 +11.
5. chain_cap 수: 모든 모양에서 0 이다. chain_cap 은 A28 에서만 붙는데 A28 모집단이 0 이라 이번 scan 으로는 상한 경로가 시험되지 않았다. 다른 새 하위 표지(mixed_origin·written_before·want_len_gt8·elem_bytes_string)도 전 모양에서 0 이다. A21 은 21 로 v1 과 같다.
   - 0 이 "실제로 없음" 인지 "표지 코드가 안 붙음" 인지는 이 자료만으로 가를 수 없다. 양성 예제로 확인한 적이 없다.
6. 파일럿 3 미만 모양: v1 의 7 개(A12·A15·A28·A34·A35·A36·B7)가 그대로다. A28 은 모집단까지 0 이 되어 튜닝 묶음으로도 덮을 수 없다.
7. 판단과 다음:
   - (가) A28 이 0 이 된 것은 v2 정의를 좁힌 결과다. 생성기 M2 가 실제로 다루는 꼴이 데이터셋에 없다는 뜻인지, survey 정의가 생성기보다 좁은지는 구현 세션 확인이 필요하다. index 가 `localArr[i]` 이고 localArr 가 storage 배열 복사본이면 생성기가 M2 로 다루는지가 핵심 질문이다.
   - (나) 새 하위 표지가 모두 0 이므로, 작은 합성 계약으로 각 표지가 붙는지 단위 확인을 하자고 제안한다. 검증 세션 판단에 따른다.
8. 상태: 검증 요청.

## B-2026-12-13-139 — 검증 회신 반영: B-136·137 (VERIFY_B-2026-12-13-136, 통과), 요약 정정 3 과 구현 세션 전달

1. 회신: 해시 8 개, 생성기 6 파일, meta, defs = rows 집합, 412 타깃, 집계가 모두 맞다. B-137 도 성립한다.
2. 정정(B-136 의 해당 줄을 바로잡는다). 봉인 cases.jsonl·보고 폴더에서 다시 세어 같은 값을 확인했다.
   - (1) B-136 5 의 기준점 겹침 "14 타깃" 은 프로젝트 폴더 수다. 타깃 id 로는 29 타깃, 14 프로젝트다.
   - (2) B-136 3 의 unfilled_by tool 2,244·generator 697 은 빈칸 칸 수의 합이다. 함수 수로는 903·290 이다.
   - (3) B-136 에 baseline_ready = false 가 빠졌다. 30 케이스(11 타깃)이고 full 10·partial 11·unsupported 9 다. 사유는 path_expr 108 줄과 self 키 10 줄이다(검증 회신 값, 사유 줄 수는 baseline 이 다시 세지 않았다). 27-3 대로 따로 세고, 하네스가 그 칸을 0 으로 실행하므로(no_storage) 확인 묶음 집계에서도 따로 센다.
3. 표시 대상 구분(검증 세션 의견, 사용자 결정 아님). 케이스 사본의 criterion_b violations 를 직접 보고 확인했다.
   - UniswapV2ERC20.transferFrom 은 생성기 결함 후보다. c = −1, center 0, bounds_w1 [0, 2] 이고, `uint(int(-1))` 을 2^256−1 로 접지 않았다.
   - PoolConfigurator·ConfiguratorLogic 은 uint8 `<= 255`(c 255, center 255)로, 거짓 쪽이 없는 타입 끝 성질이다.
   - engine_error 3 은 엔진 쪽 가능성이 크다(코어 수정 승인이 필요할 수 있다).
4. 전달: `reviews/REPLY_baseline_sweep_v1.md`(새 파일, LF)에 보고 폴더 위치, 정정된 집계, 구분을 적어 구현 세션에 알린다. 성공 목록·seed·확인 목록은 넣지 않았다.
5. 상태: 기록 항목. B-138 은 검증 회신 대기 중이다.

## B-2026-12-13-140 — 검증 회신 반영: B-138 (VERIFY_B-2026-12-13-138, 통과·정정 1), A20·A24 빠짐 원인

1. 회신: 해시·코드 지문·조사 수가 맞다. 독립 대조 7 모양이 일치하고 A35·A9 는 더 볼 것이 없다.
   - A28 은 둘로 갈린다. Payments 꼴 4 건은 v2 가 맞다. VotingEscrow 11 건은 생성기 `_render_alias` 가 struct 생성식 필드를 따라가 풀어서, v2 가 생성기보다 좁아 보인다.
   - 정의를 넓힐지는 검증 세션이 구현 세션에 묻는다. 그 답 전에는 shapes_a 를 고치지 않는다.
   - 하위 표지 단위 확인은 A28 정의가 정해진 뒤 한 번만 한다. 합성 계약 하나에 표지마다 양성 1·음성 1 을 넣는다.
2. 정정: B-138 3 의 "바뀐 모양은 25" 는 26 이다(A28 포함). 목록은 이미 26 개였다.
3. A20 빠짐 179 의 하위 분류. 스크립트는 `runlogs/B-2026-12-13-140/classify_a20_a24.py` 3910bb90e5eb 로, 읽기만 하고 v1 의 첫 src 검사 노드에서 `.length` 앞 식의 뿌리 선언을 본다.
   - 호출 결과로 초기화한 지역 변수 130 건: `(bool ok, bytes memory returndata) = t.call(...)` 등.
   - callee 파라미터 23 건: Address.verifyCallResult 등. 호출 지점 인자가 지역 호출 결과다.
   - catch 절 파라미터 22 건: `catch (bytes memory reason)`.
   - 파라미터의 memory 변환 사본 4 건: Bytes32.strToBytes32 `bytes memory str = bytes(s)`, PublishingLogic.createProfile·_validateHandle `byteHandle = bytes(handle)`, StringHelpers.indexOf `h = bytes(_haystack)`. 뿌리 s·handle·_haystack 는 타깃 파라미터다(createProfile 은 callee 파라미터를 거친다).
   - 마지막 4 건은 v2 가 놓친 것일 수 있다. `_origin1`·`_OriginU` 가 storage 포인터의 초기화식만 따라가고 memory 지역 변수는 local 로 끝내기 때문이다. 생성기 M4 가 `bytes(s)` 사본의 length 를 파라미터 s 의 길이로 다루는지는 구현 세션 확인 대상이다. 고칠지는 A28 답과 함께 정한다.
4. A24 빠짐 3 함수(검사 5 곳)의 줄 단위 원인:
   - VotingPower.balanceOfAt 7431:151 `if (cs.checkpoints[account][nCheckpoints - 1].fromBlock <= blockNumber)`. cs 는 `VotingPowerStorage.checkpointStorage()` 가 돌려준 storage 포인터다. v2 는 초기화식이 호출인 포인터를 other 로 봐서 왼쪽이 입력이 아니다.
   - VotingPower.balanceOfAt 7593:89: 같은 cs 의 `checkpoints[account][0].fromBlock > blockNumber` 다. 원인이 같다.
   - VotingPower._withdraw 8963:97·9070:101: `require(ss.stakes[voter][token].amount >= tokenAmount, …)` 꼴이다. ss = `VotingPowerStorage.stakeStorage()` 로 원인이 같다.
     - 이름 있는 storage 반환(Yul `.slot`) 포인터는 엔진 감사에서 covered_by_runtime_unsupported 쪽이라 빼는 것과 어긋나지 않는다고 본다.
   - WadRayMath.wadToRay 2079:119 `require((result = a * WAD_RAY_RATIO) / WAD_RAY_RATIO == a, …)`. 왼쪽 피연산자가 괄호 안 대입식이다. `_operands` 가 Assignment 안으로 들어가지 않아 파라미터 a 를 못 본다. survey 의 한계다(식 안 대입은 드물다). 고치지 않고 한계로 적는다.
5. 상태: 기록 항목. 구현 세션 답(A28 정의, 그리고 3 의 memory 사본 4 건 질문)을 기다린다.

## B-2026-12-13-141 — 검증 회신 기록: B-140 (memory 사본 4 건은 survey 쪽에서 정한다)

1. 회신: 스크립트 해시가 맞다. 네 함수의 v1 A20 하위 표지는 모두 dynamic_bytes 뿐이다.
2. 구현 세션에는 묻지 않는다. SHAPE_DEFINITIONS_GENERATOR M4 가 이미 동적 bytes·string 의 .length 를 "생성기 입력 형식이 없어 M4 대상이 아니다(dynamic_bytes)" 로 따로 센다. 그래서 이 4 건은 생성기 M4 모집단과 무관하고, A20 dynamic_bytes 하위 수(41 → 45 가능)에만 영향이 있다.
3. 정한 것(baseline): 하위 표지 단위 확인 회차에 묶어 좁게 고친다. 검증 세션 제안을 받아들인다.
   - 규칙: 파라미터·상태변수의 `bytes(x)`·`string(x)` 형변환으로 초기화한 memory 지역 변수만 그 뿌리로 따라간다. memory 지역 변수 전체로 넓히지 않는다. 넓히면 A22·A24 등 다른 모양까지 움직인다.
   - 고친 뒤 scan 의 모양별 차이를 붙이고, A20 밖에서 바뀐 모양은 함수별로 설명한다. 설명되지 않으면 고치지 않고 한계로 적는다.
4. A24 빠짐 원인 둘(VotingPower 이름 있는 storage 반환 포인터, WadRayMath 식 안 대입)은 받아들여졌다. 후자는 한계로 둔다.
5. 순서: A28 정의 답(구현 세션, 검증 세션 경유)을 기다린다. 그다음 한 회차로 묶는다. 묶는 것은 A28 반영, 3 의 좁은 규칙, 합성 계약 단위 확인(표지마다 양성 1·음성 1), 전체 scan 과 v2 대비 차이다. shapes_a 는 그때까지 그대로 둔다.
6. 상태: 기록 항목.

## B-2026-12-13-142 — survey v3: A28 정의 맞춤, bytes·string 사본 출처, 하위 표지 단위 확인, 전체 scan

1. 근거: 검증 세션 전달. A28 정의는 SHAPE_DEFINITIONS_GENERATOR 738264e6ac68(LOG_impl I-101)이고, 사본 규칙은 B-141 이다. 사용자 원문 "이어서 진행해주라" 를 검증 세션이 전했다. 정적 조사라 엔진·생성기·deps·anvil 은 쓰지 않았다.
2. 파일: `shapes_a.py` 2b0750633e89 → 474409b6dd74(CRLF 973/973), `shape_survey.py` c9746f8dfb96 → 2597490ebab2(CRLF 743/743, SURVEY_VERSION v3 한 줄만). 고치기 전 사본은 `runlogs/B-2026-12-13-142/before/` 에 있다.
   - shape_survey.py 를 sed 로 고칠 때 줄 끝이 LF 로 바뀌었다. 바로 CRLF 로 되돌렸고, 원본과의 차이는 33 행 한 줄뿐임을 difflib 으로 확인했다.
3. 고친 것:
   - (가) M2 판정 넓힘: 초기화식이 struct 생성식이면, 키가 읽는 멤버 한 단계(`v.e`) 자리의 인자가 storage 읽기일 때 센다. 하위 표지는 struct_ctor 다. 이름 붙인 인자 `V({e: …})` 도 받는다. 멤버가 더 깊은 키(`w.v.e`)는 세지 않는다(한계).
   - (나) M2 쓰기 경계를 멤버 단위로 바꿨다(`_mpath`·`mwrites`).
     - 지역 변수 통째 대입·delete 는 풀 수 없음이다.
     - 키와 같은 경로에 `=` 로 쓰면 그 오른쪽 식으로 다시 푼다.
     - 겹치는 그 밖의 쓰기(복합 대입·++·--·delete·더 깊은 경로)는 풀 수 없음이다.
     - 다른 멤버에 쓰는 것은 상관없다.
     - 예전(v2)에는 지역 변수에 대한 쓰기는 무엇이든 풀 수 없음이었다.
   - (다) 출처: `bytes(x)`·`string(x)` 형변환으로 초기화한 memory 지역 변수만 x 로 따라간다(`_conv_copy_arg`, `_origin1`·`_OriginU` 둘 다). 형변환 결과 타입이 bytes·string 이면 위치(memory·calldata)와 상관없이 받는다.
   - (라) 결함 수정: `_elem_bytes_string` 정규식이 `bytes[]` 만 봐서 solc 타입 문자열(`bytes storage ref[] storage ref`)에 늘 거짓이었다. v2 전체 scan 에서 이 표지가 0 이었던 원인이다. 위치 붙은 꼴도 받도록 고쳤다.
4. 단위 확인: `runlogs/B-2026-12-13-142/unit/`. SubtagProbe.sol 0ba5903eb259, run_probe.py cec9b9edef96, run_probe.log cfcfc6a5f3e9.
   - solc 0.8.13 standard-json 으로 AST 만 만들고, 함수마다 shape_flags 를 부른다.
   - 33 검사를 모두 통과했다.
     - A20: mixed_origin·elem_bytes_string·want_len_gt8·written_before 마다 양성·음성, 그리고 bytes 사본 memory·calldata 양성과 abi.encodePacked 음성.
     - A21: elem_bytes_string·mixed_origin 양성·음성.
     - A28: resolvable·unresolvable·loop_index·struct_ctor(위치·이름 인자)·리터럴 인자 음성·깊은 멤버 음성·다른 멤버 쓰기·같은 경로 `=`(파라미터 / 지역)·복합 대입·통째 대입·접근 뒤 쓰기·mixed_origin·chain_cap(2^7 경로 양성, 한 줄 사슬 음성).
   - 첫 실행에서는 elem_bytes_string 2 검사가 실패해 (라)를 찾았다.
5. 전체 scan: `survey/results/full_survey_v3.jsonl` 4010e89fab2b, `.summary.json` 99dcf5d2f11d, `.log` b3f5ce20d11c. 2,653 조사, 오류 0.
   - 첫 v3 scan(474409b6dd74 이전 판 3325883aaa2b)은 시도 기록으로 `runlogs/B-2026-12-13-142/attempt1/` 에 옮겼다(jsonl e8717f08b62f). 거기서 PublishingLogic 2 건이 빠진 것을 보고, calldata 형변환 타입 때문임을 찾아 (다)를 넓혔다.
6. v2 대비 바뀐 모양은 4 개, 바뀐 함수는 22 개다.
   - A28: 0 → 11, 파일럿 0 → 1. 모두 VotingEscrow._checkpoint 와 그 호출 함수 10 개이고, 하위 표지는 struct_ctor·resolvable·unresolvable 이다. 한 함수 안에 세 곳이 있다.
     - 528 행 `pointHistory[_checkpointVars.currentEpoch]` 는 `currentEpoch += 1`(561 행) 전이라 풀 수 있음이다.
     - 566·581 행은 그 뒤라 풀 수 없음이다.
     - 검증 회신 B-138 의 생성기 판독(VotingEscrow 11 은 생성기가 풀이를 시도함)과 수가 같다.
   - A20: 65 → 69, dynamic_bytes 41 → 45. B-140 3 의 네 함수(Bytes32.strToBytes32, PublishingLogic.createProfile·_validateHandle, StringHelpers.indexOf)다.
   - A20·A28 밖의 변화 둘:
     - A21: 모집단은 21 그대로이고 elem_bytes_string 이 0 → 5 다. GovernorAlpha.propose 2 타깃·GovernorBravoDelegate.propose 의 `calldatas`(bytes[]), TimelockController.scheduleBatch·executeBatch 의 `datas`(bytes[])다. 원인은 (라)다.
     - A24: 738 → 740. StringHelpers.strCompare·indexOf 다. `bytes memory a = bytes(_a)` 꼴 파라미터 사본끼리 비교한다(`a.length < b.length`, `h[i] == n[0]`). (다)로 양쪽이 파라미터 출처가 되어 입력 대 입력이 됐다.
   - 그 밖의 46 모양은 모집단·파일럿·하위 표지가 v2 와 같다. 함수별로도 위 22 함수 밖에서 바뀐 표지는 없다.
7. 남은 것:
   - 데이터셋에서 A20 mixed_origin·want_len_gt8·written_before 와 A28 mixed_origin·chain_cap 은 여전히 0 이다. 단위 확인으로 표지가 붙는 것을 보였으니, 이 0 은 "없음" 으로 읽는다.
   - 파일럿 3 미만 모양은 7 개 그대로다(A28 은 11 / 1 로 바뀜).
   - 한계: 깊은 멤버 struct 생성식 키, 식 안 대입(B-140).
8. 상태: 검증 요청. 이 회차로 survey 리뷰를 닫는다.

## B-2026-12-13-143 — B-142 6 의 바로잡기: 바뀐 함수 수

1. B-142 6 의 "바뀐 함수는 22 개" 는 21 개다. 스크립트로 v2·v3 jsonl 의 함수별 표지(밑줄 시작 키 제외)를 비교해 다시 셌다.
   - 내역은 A28 11 개(VotingEscrow), A20 4 개, A21 5 개, A24 2 개다.
   - StringHelpers.indexOf 가 A20·A24 에 겹치므로 함수로는 21 개다.
   - B-142 6 의 "위 22 함수 밖" 도 "위 21 함수 밖" 으로 읽는다.
2. 상태: 기록 항목(B-142 검증 요청에 함께 적는다).

## B-2026-12-13-144 — 검증 회신 기록: B-142·143 (VERIFY_B-2026-12-13-142, 통과), survey 리뷰 닫음

1. 회신: 해시 10 개가 맞다. v2·v3 jsonl 직접 비교에서 바뀐 모양 4·바뀐 함수 21 이 B-143 과 같고, 그 밖에서 바뀐 표지는 없다.
   - A28 위치(528·566·581 행, `+= 1` 561 행)는 생성기 d2-b.7 규칙과 맞다.
   - 독립 대조 7 모양은 v3 에서도 정확히 맞다.
   - 검증 세션이 run_probe.py 를 다시 돌려 33 검사 실패 0, 로그와 줄 단위로 같음을 확인했다.
   - 하위 표지 0 을 "없음" 으로 읽는 데 동의했다.
2. survey 리뷰는 여기서 닫는다. 정본은 survey v3 이다: shapes_a.py 474409b6dd74, shape_survey.py 2597490ebab2, full_survey_v3.summary.json 99dcf5d2f11d.
3. 지시:
   - sweep_v2 알림(구현 세션 I-102 검증과 검증 세션 커밋 뒤)까지 survey·하네스 파일을 바꾸지 않는다.
   - 커밋 때 survey/results 의 v3 summary·log 는 추적하고 jsonl 은 제외한다(검증 세션이 관리).
4. 다음: sweep_v2 알림을 받으면 sealed/sweep_v2 로 실행한다(sweep_defs_v1.txt 2,503, 같은 상한). 보고는 B-136 형식에 sweep_v1 대비 변화(completeness·engine_check·표시 대상)와 criterion_b.type_tautology 를 따로 센 수를 더한다.
5. 상태: 기록 항목.

## B-2026-12-13-145 — 검증 세션 알림 기록: sweep_v2 다시 미룸, 커밋 d7225792493b

1. 검증 세션이 현재 상태를 d7225792493b 로 커밋·push 했다. survey v3 summary·log 와 B-136 보고 폴더가 들어갔고, attempt1 의 full_survey*.jsonl 은 .gitignore 로 뺐다.
2. sweep_v2 가 다시 미뤄졌다. 사용자가 생성기 기준점을 지역 값 별칭 비교까지 넓히기로 정했고("넓히자"), 구현 세션이 sweep_v2 전에 고친다. 예: `uint bal = _balances[a]; require(bal >= amount)`.
3. 그 수정이 검증되고 다시 커밋될 때까지 엔진·생성기·anvil 실행과 survey·하네스 파일 변경을 하지 않는다. 시작 알림을 기다린다.
4. 상태: 기록 항목.

## B-2026-12-13-146 — 파일럿 100 재실행(d2-b.9) 준비: 섭동 끄기 옵션, 멈춘 원인 분류 도구, 비교 기준 바로잡기

1. 배경: 검증 세션 예고(사용자 결정 "그렇게하자"). sweep_v2 전에 생성기 d2-b.9 로 파일럿 100 기준 실행을 다시 돌려 멈춘 원인을 센다. 시작은 구현 세션 d2-b.9 검증과 검증 세션 커밋 뒤 알림을 기다린다. 이 항목에서 엔진·생성기·anvil 은 돌리지 않았다.
2. 지시와 어긋난 점(먼저 밝힘): B-144 3 에 "sweep_v2 알림까지 survey·하네스 파일을 바꾸지 않는다" 가 있었다. 이번 예고가 "끌 수 있으면 꺼서" 를 요청해 하네스 두 파일을 고쳤다. 기본값은 예전 동작(섭동 켬)이라 옵션 없이 돌리면 결과는 같다. 되돌리라면 before/ 사본으로 바로 되돌린다.
3. 섭동 끄기 옵션. 사본은 runlogs/B-2026-12-13-146/before/ 에 두었다(case_v2.py 4e3db9b3f3f6, run_exec_v2.py f28de96a2a3c). 두 파일 모두 CRLF 를 유지했다.
   - case_v2.py 4e3db9b3f3f6 → cffe5d98df55: 모듈 변수 PERTURB_ENABLED = True 를 더했다. False 면 perturb_out_of_case 를 부르지 않고 out_of_case_perturb = None, out_of_case_perturb_stat = {"disabled": True} 로 남긴다. "점검 안 함" 과 "효과 없음"(빈 목록)을 가른다.
   - run_exec_v2.py f28de96a2a3c → c0999846a88a: --no-perturb 인자를 더했고, meta.json 에 "perturb": true/false 를 남긴다.
   - 섭동은 exec_record 의 실행·기록 뒤에 돌므로 exit·panic_code·cause·revert_location·E1·E2 계산에 끼지 않는다. 섭동 결과를 읽는 다른 .py 는 없다(grep: out_of_case_perturb 는 case_v2.py 의 생산 세 줄뿐).
4. 비교 기준 바로잡기(검증 세션 예고 1 의 표기).
   - b4_ga100 의 meta 는 generator d2-b.4 이다. d2-b.5 가 아니다. 하네스는 case_v2 c6cece8696fb, exec_record 5506c702172c, run_exec_v2 37cd36ef25df 이다.
   - b4_ga100 수는 예고와 같다: 실행 90(normal 68, revert 15, panic 7 = 0x11 5·0x21 1·0x32 1), H 실패 10(H2_materialize 9, H1_build 1).
   - d2-b.5 판 실행은 b5_ga100c 이다(cases_b manifest 764064d947a0…, --ctor-deps ctor_deps_pilot.json). 하네스는 case_v2 4e3db9b3f3f6, exec_record bdc656238324, run_exec_v2 f28de96a2a3c 로, 이번에 고치기 직전 판이다. 수는 실행 99(normal 74, revert 18, panic 7 = 0x11 5·0x21 1·0x32 1), H1_build 실패 1(CToken.seizeInternal abstract_unimplemented) 이다.
   - 제안: 주 비교는 b5_ga100c 로 한다. b4_ga100 과만 비교하면 생성자 건너뛰기 하네스 변경(H2 실패 9 → 0)이 생성기 변화와 섞인다. b4_ga100 대비는 예고대로 함께 낸다.
5. 실행 방식(알림 받으면). harness 폴더에서 직렬로:
   `run_exec_v2.py --first 100 --cases <d2-b.9 케이스 폴더> --ctor-deps ../../reviews/evidence/ctor_deps_pilot.json --no-perturb --out b9_ga100`
   - b5_ga100c 와 인자가 같고 --no-perturb 만 다르다. exit 필드(kind·panic_code·error_string·revert_location·cause)는 같은 exec_record bdc656238324 가 만든다.
   - 묻는 점: d2-b.9 케이스 폴더를 누가 어디에 만드는가. cases_b 를 덮어쓰면 b5_ga100c 의 manifest 가 사라지니 새 폴더를 권한다(예: Dataset/cases_b9). 구현 세션이 만드는지, 이 세션이 만드는지 정해 주기 바란다.
6. 멈춘 원인 분류 도구 baselines/harness/stop_causes.py(새 파일, CRLF, 69fbd0d914fb). 실행 기록만 읽고 엔진·anvil 은 쓰지 않는다.
   - 분류표(판정 전에 고정): ①a 입력끼리 비교 require(시각·블록 번호를 상수로 본 비교 포함), ①b 암묵 산술(panic 0x11·0x12, SafeMath 류 함수 안 검사), ② ETH·외부 환경(msg.value·잔고·ETH 보내기·mock 반환값), ③ 상태 계산 함수를 거친 검사(Governor state() 류, 비트 묶음 설정 풀기 포함), ④ 서명·머클 등 암호, ⑤ enum 범위(0x21), ⑥ 배열 범위(0x32·index require), ⑦ 하네스 실패(H 단계 not ok), ⑧ 그 밖. 케이스 없음은 no_case 로 따로 센다.
   - 검증 세션 안에서 ① 을 둘로 나눴다. 이유: z3 로 풀지 정하는 데 필요한 것은 "입력끼리 관계"(①a)와 "넘침을 피하는 산술 관계"(①b)의 크기이고, 둘은 푸는 방식이 다르다. panic 0x12(0 나누기)는 ①b 에 넣었다.
   - 자동 판정: H 실패 → ⑦. panic 이고 cause == "target" 이면 0x11·0x12 → ①b, 0x21 → ⑤, 0x32 → ⑥, 그 밖 → ⑧.
   - 손 판정: revert 전부와 cause ≠ target 인 panic. 판정 파일에 함수별 class·why 를 적는다. 판정은 exit 꼴(kind·panic_code·error_string·revert_location.id)에 묶여, 꼴이 바뀌면 옛 판정을 쓰지 않고 stale_label 로 표시한다. 판정이 빠지면 draft.json(문장 원문은 build-info 입력 소스에서 offset 으로 자름)만 내고 집계는 멈춘다.
   - 출력: classes.jsonl(함수별), summary.json(분류 수, 기준 실행마다 normal→stopped·stopped→normal·멈춘 꼴 바뀜 목록).
   - 손 판정이 필요한 이유: cause = target_on_env_value 인 panic 은 mock 반환값 때문일 수 있다. StakingRewardsDualV2.setRewardRates 0x11 은 SafeMath `a - b` 이지만 env 호출 뒤라 ① 인지 ② 인지 문장만으로는 못 가른다.
7. 시험(기존 결과만 읽음): `stop_causes.py --run b5_ga100c --base b4_ga100 --draft` → 손 판정이 필요한 함수 20 개, 문장 원문을 모두 뽑았다. 출력은 scratchpad 에만 두었다. 판정은 새 실행 결과로 한다.
   - 분류표가 애매할 수 있는 예: Pool.setUserUseReserveAsCollateral `require(isActive)` 는 비트 묶음 설정 풀기라 ③ 으로 읽는다. Tranche·PrimitiveEngine·Consideration 의 시각 검사는 d2-b.9 에서 시각이 상수가 되므로, 그래도 멈추면 ①a 다.
8. 보고 형식(실행 뒤):
   - 함수마다 분류.
   - 분류별 수.
   - b5_ga100c·b4_ga100 대비 정상↔멈춤으로 바뀐 함수 목록과 멈춘 꼴이 바뀐 함수.
   - meta(perturb false, 하네스 판).
   - sec_function 합.
9. 상태: 검증 요청. 실행은 알림 뒤에 한다.

## B-2026-12-13-147 — 검증 회신 기록(VERIFY B-146 통과) + 손 판정 증거 파일 모드, b5_ga100c 증거 20 케이스

1. 검증 회신: B-146 준비 통과, 하네스 수정 수용.
   - 확인 묶음 전 하네스 고정 판은 case_v2 cffe5d98df55, run_exec_v2 c0999846a88a 로 본다.
   - 섭동 켠 실행의 결과가 그대로인지는 첫 b9 실행 뒤 검증 세션이 확인한다. 방법은 b5_ga100c 와 비교해, 생성기 변화가 없는 함수의 exit·path_sig 가 같은지 보는 것이다.
2. 비교 기준: 주 비교는 b5_ga100c(d2-b.5), b4_ga100(d2-b.4) 대비는 덧붙인다. 사용자께 d2-b.5 라고 한 부분은 검증 세션이 바로잡는다.
3. 케이스 폴더는 구현 세션이 Dataset/cases_b9 로 만든다. .gitignore 에 `evaluation/Dataset/cases_b*/` 가 들어갔다. 실행 명령은 B-146 5 의 명령에 `--cases ../../Dataset/cases_b9` 를 넣은 것이다.
4. 손 판정은 독립 대조로 한다.
   - 실행 뒤 이 세션이 증거 파일(판정 칸 없음)을 먼저 보낸다.
   - 검증 세션은 그 파일만으로 판정하고, baseline 판정 파일과 맞춰 본다.
   - 판정이 다르면 양쪽이 근거를 적는다. 그래도 결론이 안 나면 사용자에게 올린다.
5. stop_causes.py 69fbd0d914fb → 5f853cb81f0c(CRLF 355/355, TOOL_VERSION stop-causes-2). 사본은 runlogs/B-2026-12-13-147/before/ 에 두었다.
   - --evidence 모드를 더했다. 손 판정이 필요한 케이스(B-146 6 의 needs_label 와 같은 기준)마다 evidence.json 에 다음을 싣는다.
     - exit 꼴(kind·panic_code·error_string·revert_location·revert_at_top·cause·env_call_in_revert_stmt), E1·E2·guard_prefix_len, 케이스 completeness·unsupported 사유.
     - revert 문장 원문.
     - 감싼 가장 안쪽 함수 또는 modifier 원문(enclosing).
     - 대상 함수 원문(target_function). revert 가 도우미 안(sub96·SafeMath sub·state())이면 enclosing 만으로는 부른 자리가 보이지 않아서 넣었다.
     - 케이스 입력: sender·value·context·params, state 의 경로와 값, externals·unfilled.
     - 생성기 기준점(base_point.centers).
     - 실행이 읽은 칸(sloads: 문장 파일·줄·주소·slot·값·in_case·written_before·by_env_code).
     - 환경 호출(env_calls: 문장 파일·줄·대상 주소·op).
   - 판정 칸(class·why)은 없다. 출력에 "class"·"label" 문자열이 없음을 확인했다.
   - 케이스 파일은 meta.cases_dir 의 manifest 로 찾는다. manifest sha256 이 meta 와 다르면 멈춘다. b5_ga100c 는 cases_b 764064d947a0… 로 맞았다.
   - 한계: 도우미가 여러 겹이면 가운데 호출 자리(예: Pool → ValidationLogic)는 싣지 않는다. 실행 기록에 내부 호출 스택이 없기 때문이다. 필요하면 대상 함수 원문과 줄 번호로 따라가야 한다.
6. b5_ga100c 증거: runlogs/B-2026-12-13-147/b5_ga100c_evidence/evidence.json(2cdb9f8d25ab), 20 케이스, 원문 못 찾음 0.
   - target_function 은 20 개 모두 케이스 contract 안에서 찾았다(match = contract).
   - 원문은 work/ 의 현재 빌드 폴더에서 읽었다. b9 실행이 같은 빌드 키 폴더를 다시 빌드하므로, b5 증거는 지금 떠 두었다.
7. 상태: 검증 요청(5·6). 실행은 알림 뒤에 한다.

## B-2026-12-13-148 — 검증 회신 기록(VERIFY B-147 통과) + b5_ga100c 손 판정 파일(해시만 먼저 공개)

1. 검증 회신: B-147 통과. 서로 보지 않았음을 보장하려고 순서를 이렇게 정했다.
   - baseline 이 b5 판정 파일을 먼저 만들고 sha256 만 보낸다.
   - 검증 세션이 자기 판정을 보낸다.
   - 그다음 두 판정을 맞춰 본다.
   - 분류 기준은 stop_causes.py 머리말의 정의를 그대로 쓴다.
2. 검증 세션은 이 파일을 만드는 동안 자기 판정 해시를 먼저 보냈다: reviews/evidence/verify/stop_causes_b5/verify_labels_b5.json, sha256 2147d6fa386c0ae6…. 이 세션은 그 파일을 열지 않았다.
3. baseline 판정 파일: runlogs/B-2026-12-13-148/baseline_labels_b5.json, sha256 57768c79c219b91957600ceb96d1770afd2241fc5c320e23face1b44469d0aa4.
   - 근거는 B-147 의 evidence.json(2cdb9f8d25ab) 20 케이스다.
   - 한 케이스는 증거만으로 피연산자를 가를 수 없어 원문을 한 번 더 읽었다. StakingRewardsDualV2.setRewardRates 의 crBoostMultiplier 본문(503–513 줄, work/ 빌드 폴더 src)이다.
   - 판정 파일은 케이스마다 class·why·exit 꼴(kind·panic_code·error_string·loc)을 갖는다.
4. 적용 확인: `stop_causes.py --run b5_ga100c --base b4_ga100 --labels … --out runlogs/B-2026-12-13-148/b5_classes`.
   - 판정 20 개가 모두 exit 꼴과 맞았다(stale_label 0, needs_label 0, 자동 판정 6).
   - 분류 수는 맞춰 보기 전에는 이 로그에도 적지 않는다. 출력 폴더는 맞춰 본 뒤에 공개한다.
5. 상태: 검증 세션에 해시를 보내고 공개 차례를 기다린다.

## B-2026-12-13-149 — b5_ga100c 손 판정 독립 대조 결과: 20/20 일치, 최종 분포

1. 공개 순서와 해시 확인.
   - 두 해시를 주고받은 뒤 이 세션이 verify_labels_b5.json 을 열었다. sha256 은 2147d6fa386c0ae64575b204290de6dc2991f19d100adf039c1edef39895b674 로, 앞서 받은 값과 같다.
   - 검증 세션도 baseline_labels_b5.json(57768c79…aa4)이 공개 전 해시와 같음을 확인했다.
2. 대조 방법: 검증 세션 파일은 evidence.json 의 순번(i)으로 케이스를 가리킨다. 이 세션은 순번을 case_id 로 바꾸고, 멈춘 줄이 같은지도 함께 보아 맞췄다. GovernorAlpha.propose 두 건은 238·236 줄로 갈랐다. 20 건 모두 같은 분류다.
3. 최종 집계: `stop_causes.py --run b5_ga100c --base b4_ga100 --labels baseline_labels_b5.json`. 출력은 runlogs/B-2026-12-13-148/b5_classes/ 이다(summary.json 7efbedaca752, classes.jsonl 274eacbbbeae).
   - 정상 74, 멈춤 26.
   - 분류: ①a 7, ①b 6, ② 5, ③ 2, ④ 2, ⑤ 1, ⑥ 2, ⑦ 1.
   - 검증 세션 집계와 같다.
   - ①a 7 의 안쪽: 시각 3(Consideration.fulfillAdvancedOrder, PrimitiveEngine.allocate, Tranche.prefundedDeposit), Governor 제안 번호 3(GovernorAlpha.propose ×2, GovernorBravoDelegate.propose), AgriUTToken._transfer 1.
   - 자동 판정 6:
     - panic 0x11 → ①b 4 건: History.find, LockingVault.withdraw, SpaceMonkey._getRValues, VotingEscrow.withdraw.
     - panic 0x32 → ⑥ 1 건: EnumerableMap._get.
     - H1 abstract_unimplemented → ⑦ 1 건: CToken.seizeInternal.
   - 손 판정 20 의 분포: ①a 7, ①b 2, ② 5, ③ 2, ④ 2, ⑤ 1, ⑥ 1.
4. b4_ga100 대비:
   - 멈춤에서 정상으로 바뀐 것 6 건. 모두 b4 의 H2 ctor_revert 였다: ArthLendingAMO.fnxInputCFNXForUnwinding, ArthPool.toggleCollateralPrice, PrimitiveEngine._updateLastTimestamp·balanceRisky·withdraw, UniswapPairOracle.consult.
   - 멈춘 꼴이 바뀐 것 3 건. b4 의 H2 ctor_revert 가 b5 에서 revert 로 바뀌었다: PrimitiveEngine.allocate ①a, RewardsManager.rescueTokens ②, Tranche.prefundedDeposit ①a.
   - 정상에서 멈춤으로 바뀐 것 0 건.
   - 9 건 모두 생성자 건너뛰기 하네스 변경의 효과다. 생성기 변화(d2-b.4 → d2-b.5) 때문에 멈춤 여부가 바뀐 함수는 이 비교에서 없다. b4 만 기준으로 삼으면 안 된다는 B-146 4 의 근거가 이것이다.
5. b9 대조 규칙(검증 세션 회신 4):
   - 이 두 판정 파일을 기준으로 삼는다.
   - b9 에서 멈춘 자리·꼴이 같은 케이스는 stop_causes 의 stale 규칙대로 판정을 이어 쓴다.
   - 새로 생긴 케이스만 증거 → 해시 → 공개 순서로 판정한다.
   - 덧붙이는 제안: 같은 자리·꼴이어도 입력이 바뀌면 이유가 바뀔 수 있다. 예를 들어 RewardsManager 는 balanceOf 반환 칸을 채우면 ② 에서 ①a 가 된다. 그래서 이어 쓴 케이스도 증거 파일에 carried 표시를 달아 함께 싣자. 그러면 검증 세션이 훑어볼 수 있다.
6. 상태: 기록 항목. 검증 세션 회신 3 의 확인 요청에 답한다.

## B-2026-12-13-150 — 검증 회신 기록(VERIFY B-149, carried 동의) + stop_causes 이어 쓰기 표시(carried·inputs_changed)

1. 검증 회신: B-149 기록을 확인했고 carried 표시에 동의했다. 요청은 두 가지다.
   - 이어 쓴 케이스도 증거 파일에 싣고, carried: true 와 b5 판정을 적는다.
   - b5 대비 입력이 바뀌었으면 inputs_changed 에 바뀐 칸 목록을 넣는다.
   - inputs_changed 가 비어 있지 않으면 새 케이스처럼 양쪽이 다시 독립 판정한다. 비어 있으면 이어 쓰기를 그대로 둔다.
2. stop_causes.py 5f853cb81f0c → f87a50415173(CRLF 418/418, stop-causes-3). 사본은 runlogs/B-2026-12-13-150/before/ 에 두었다.
   - --evidence 에 --carry <판정 파일>·--carry-run <이전 실행> 을 더했다.
   - 이전 판정의 exit 꼴(kind·panic_code·error_string·loc)이 새 실행과 같으면 그 케이스에 carried: true, carried_label(class·why), inputs_changed 를 싣는다. 꼴이 다르면 carried: false 다.
   - inputs_changed 는 두 판 케이스 입력을 칸 → 값으로 펴서 값이 다르거나 한쪽에만 있는 칸 목록이다. 펴는 칸은 다음과 같다.
     - sender·value
     - context.*
     - param.<이름> 또는 param.<경로>, 배열은 .length 까지
     - state.<경로>
     - external.<칸>
     - unfilled.<칸>(사유 code)
   - 머리에 n·n_carried·n_carried_inputs_changed·n_to_judge(= 새 케이스 + 입력 바뀐 carried)와 carry 파일 sha256 을 싣는다.
   - --carry-run 의 케이스는 그 실행 meta 의 manifest sha256 으로 확인한다. 다르면 멈춘다.
   - 최종 집계의 --labels 는 이어 쓴 판정(inputs_changed 빈 것)과 새 판정을 합친 파일로 따로 만든다. 머리말에 적었다.
3. 시험:
   - 자기 자신과 비교(--run b5_ga100c --carry baseline_labels_b5.json --carry-run b5_ga100c): n 20, carried 20, 입력 바뀜 0, n_to_judge 0. 출력은 scratchpad 에만 두었다.
   - --carry-run b4_ga100: cases_b manifest 가 b4 meta 와 달라 멈췄다(의도대로).
   - inputs_changed 단위 확인(RewardsManager 케이스 사본을 바꿈): balanceOf 칸을 채우고 amounts[0]·block.timestamp 를 바꾸면 ['context.block.timestamp', 'external.token.balanceOf()', 'param.amounts[0]', 'unfilled.token.balanceOf()'] 가 나온다. 바꾸지 않은 사본은 [] 이다.
4. 주의:
   - b9 의 --carry-run 은 b5_ga100c 이고, 그 케이스는 Dataset/cases_b(764064d947a0…)에 있다. cases_b9 가 새 폴더라 괜찮지만, cases_b 를 덮어쓰면 이어 쓰기 비교가 멈춘다.
   - 생성기가 주소 기호(a1, a2 …)의 번호를 다시 매기면, 뜻이 같아도 inputs_changed 에 잡힌다. 이 경우 다시 판정하는 쪽(보수적)으로 기운다.
5. 상태: 검증 요청(2·3). b9 시작 알림을 기다린다.

## B-2026-12-13-151 — 검증 회신 기록: B-150 통과

1. 검증 세션이 stop_causes.py f87a50415173 과 before 사본 5f853cb81f0c 의 해시를 확인했다.
2. 검증 세션이 직접 다시 돌린 결과가 보고와 같다.
   - b5 자기 대조: n 20, carried 20, 입력 바뀜 0, n_to_judge 0.
   - carry-run b4_ga100: manifest 불일치로 멈춤.
3. 주의 두 가지에 동의했다.
   - cases_b 는 그대로 두고, d2-b.9 는 cases_b9 에 만든다. 구현 세션에 이미 전달되었다.
   - 주소 기호 번호가 다시 매겨지면 다시 판정하는 쪽으로 간다.
4. 다음: b9 시작 알림을 기다린다.
   - 실행 명령: `run_exec_v2.py --first 100 --cases ../../Dataset/cases_b9 --ctor-deps ../../reviews/evidence/ctor_deps_pilot.json --no-perturb --out b9_ga100`
   - 실행 뒤 증거 명령: `stop_causes.py --run b9_ga100 --evidence --carry ../../reviews/runlogs/B-2026-12-13-148/baseline_labels_b5.json --carry-run b5_ga100c`
5. 상태: 기록 항목.

## B-2026-12-13-152 — 파일럿 100 기준 실행 b9_ga100 시작(d2-b.9)

1. 검증 세션 시작 알림: 구현 세션 I-104(d2-b.9) 검증 통과, 커밋 cff31a93dea7 "261213 2115 push". 구현 세션은 생성기·엔진을 동결했고, 다른 엔진·anvil 실행은 없다.
2. 시작 전 확인:
   - HEAD cff31a9.
   - cases_b9 manifest sha256 f5eb53e413b96238…(알림과 같음). cases_b manifest 764064d947a0… 는 그대로다.
   - 하네스: case_v2 cffe5d98df55, exec_record bdc656238324, run_exec_v2 c0999846a88a, common 50096fa4d71f. B-146 고정 판과 같다.
   - b9 이름의 이전 결과 파일은 없다.
   - 실행 중인 anvil 은 없다.
3. 명령(harness 폴더, 백그라운드, 직렬):
   `run_exec_v2.py --first 100 --cases ../../Dataset/cases_b9 --ctor-deps ../../reviews/evidence/ctor_deps_pilot.json --no-perturb --out b9_ga100`
   콘솔 출력은 results/exec/b9_ga100.log 에 남는다.
4. 끝난 뒤 할 일:
   - exit 분포와 b5_ga100c 대비 바뀐 함수.
   - 생성기 변화가 없는 함수의 exit·path_sig 비교.
   - stop_causes 자동 판정과 이어 쓰기(--carry baseline_labels_b5.json --carry-run b5_ga100c).
   - 증거 파일, 판정 해시 교환.
5. 상태: 기록 항목(실행 중).

## B-2026-12-13-153 — b9_ga100 실행 결과, b5_ga100c 대비, 손 판정 대상 8 건(판정 해시만)

1. 실행: 끝까지 exit 0, done 346.4 s.
   - 출력: results/exec/b9_ga100.jsonl f451d4b5b1e3(100 행), .meta.json fec9083ca308(perturb false, generator d2-b.9, manifest f5eb53e413b9…), .log 3bdb01643dee.
   - 끝난 뒤 남은 anvil 은 없다.
   - 행마다 out_of_case_perturb = None 이다. stat 은 {"disabled": true} 이고, H1 에서 멈춘 1 행만 null 이다.
2. 시간: sec_function 합은 346.1 s 로, b5_ga100c 724.8 s 의 절반쯤이다.
   - 차이는 거의 ve.merge 한 함수에서 나온다: 385.97 s → 13.44 s. 섭동 31 회가 빠졌다.
   - 그다음으로 오래 걸린 함수는 b5 와 비슷하다: BorrowLogic 7.49 s, ve._transferFrom 6.49 s.
3. exit 분포:
   - b9: normal 77, revert 16, panic 0x11 6, H1_build 1.
   - b5: normal 74, revert 18, panic 0x11 5·0x21 1·0x32 1, H1 1.
4. b5_ga100c 대비 정상↔멈춤으로 바뀐 함수 5 건. 비교 도구는 runlogs/B-2026-12-13-153/compare_b9_b5.py(a00cc0610f53), 출력은 compare_b9_b5.json(43c4b8f931d1)이다.
   - 멈춤 → 정상 4 건:
     - EnumerableMap._get: panic 0x32 → normal. 배열 index 0 효과다.
     - GovernorAlpha.propose ×2: revert → normal.
     - Tranche.prefundedDeposit: revert → normal. 시각 상수 효과다.
   - 정상 → 멈춤 1 건: BSB_StakingSmartStakers.claimDivs normal → revert "Not yet". 아래 7 에 적는다.
5. --no-perturb 영향 확인: 두 판 케이스 입력이 같은 함수(stop_causes.inputs_changed == [])는 80 개다.
   - 80 개 모두 exit 꼴(kind·panic_code·error_string·revert_location.id)과 path_sig 가 b5_ga100c 와 같다.
   - 섭동을 끈 것도, 하네스 판 차이(섭동 스위치)도 실행 결과를 바꾸지 않았다.
   - 입력이 바뀐 20 개는 모두 base_point 가 바뀌었다. range 는 15 개, iqdebug 는 20 개에서 바뀌었다. 이것은 입력 밖 키다.
6. stop_causes(f87a50415173) 판정:
   - 멈춤 23 = 자동 6 + 손 판정 대상 17.
   - 자동 6:
     - ⑦ 1: CToken.seizeInternal.
     - ①b 5(panic 0x11): History.find, LockingVault.withdraw, SpaceMonkey._getRValues, VotingEscrow.withdraw, Staking.unstake.
     - Staking.unstake 는 b5 에서 index require(⑥)였다. b9 에서는 index 칸이 바뀌어 panic 0x11 이 되었다.
   - 증거 파일: runlogs/B-2026-12-13-153/b9_evidence/evidence.json(9dcf60a1f0cc), --carry baseline_labels_b5.json --carry-run b5_ga100c.
     - n 17, carried 15(입력 바뀜 6), n_to_judge 8.
     - 새 꼴 2 건: BSB_StakingSmartStakers.claimDivs, BorrowLogic.executeRepay. BorrowLogic 은 b5 에서 0x21 이었고 b9 에서 ValidationLogic 311 revert 다.
     - 입력이 바뀐 carried 6 건: GovernorAlpha.queue, GovernorBravoDelegate.propose, PrimitiveEngine.allocate, StakingRewardsDualV2.setRewardRates, SushiToken.delegateBySig, Tribe.transferFrom.
     - 그대로 이어 쓰는 carried 9 건: AgriUTToken._transfer, ArthPoolRouter, ConsiderationInternal._transfer, ConsiderationPure._verifyProof, Consideration.fulfillAdvancedOrder, TokenVault._sendETHOrWETH, Pool.setUserUseReserveAsCollateral, RewardsManager.rescueTokens, SpaceMonkey.transferToAddressETH.
7. 생성기 쪽 관찰(판정과 별개, 구현 세션 참고용):
   - claimDivs 가 새로 멈춘 이유는 증거상 이렇다. lastClaimedTime[sender] = 1700000000 이 block.timestamp 와 같아, `block.timestamp.sub(lastClaimedTime) > claimTime` 에서 차가 0 이 되었다.
   - 시각을 상수로 본 뒤 기준점이 "시각 − 칸 > 상수" 꼴에서 칸을 시각과 같은 값에 둔 것으로 보인다. 원인 확정은 구현 세션 몫이다.
8. baseline 판정 파일(8 건): runlogs/B-2026-12-13-153/baseline_labels_b9_new.json, sha256 3252a72956aa2c24ac4e0312d79f6f84a9078a72086aafbabaf7d4470eaee0b1. 분류 수는 공개 전이라 적지 않는다.
9. 상태: 검증 요청(1–7). 판정 해시를 교환한다.

## B-2026-12-13-154 — b9 손 판정 독립 대조 8/8 일치, b9 최종 원인 분포, 구현 세션 참고 관찰

1. 검증 회신(VERIFY B-153):
   - 실행 해시(jsonl f451d4b5b1e3, meta fec9083ca308, evidence 9dcf60a1f0cc)를 확인했다.
   - exit 분포와 b5c 대비 바뀐 5 함수가 검증 세션 집계와 같다.
2. 판정 대조:
   - 검증 세션 판정 파일 reviews/evidence/verify/stop_causes_b9/verify_labels_b9_new.json 의 sha256 은 b626b3bf425388636afc71108f33257f208067a994ef5819280a917f937275c9 로, 앞서 받은 값과 같다.
   - 순번 i 를 evidence 케이스로 바꿔 맞췄다. 8 건 모두 같은 분류다.
3. b9 최종 판정 파일 runlogs/B-2026-12-13-153/labels_b9_final.json(05b58326f5bc), 17 건.
   - 이어 쓴 9 건: baseline_labels_b5.json 판정 중 inputs_changed 가 빈 것. carried_from 표시를 달았다.
   - 새 판정 8 건: baseline_labels_b9_new.json, 검증 세션과 8/8 일치.
4. 최종 집계: `stop_causes.py --run b9_ga100 --base b5_ga100c b4_ga100 --labels labels_b9_final.json`. 출력은 runlogs/B-2026-12-13-153/b9_classes/ 다(summary.json 4cfec7960f6d, classes.jsonl bea270c8945b).
   - 정상 77, 멈춤 23(자동 6 + 판정 17).
   - 분류: ①a 5, ①b 7, ② 5, ③ 3, ④ 2, ⑤ 0, ⑥ 0, ⑦ 1. 검증 세션 집계와 같다.
   - ①a 5: 시각 관련 3(Consideration.fulfillAdvancedOrder, PrimitiveEngine.allocate, BSB_StakingSmartStakers.claimDivs), GovernorBravoDelegate.propose 1, AgriUTToken._transfer 1.
   - ①b 7: panic 0x11 자동 5(History.find, LockingVault.withdraw, SpaceMonkey._getRValues, VotingEscrow.withdraw, Staking.unstake) + StakingRewardsDualV2.setRewardRates + Tribe.transferFrom.
5. b5_ga100c → b9 분류 변화:
   - 바뀐 분류: ①a 7 → 5, ①b 6 → 7, ③ 2 → 3, ⑤ 1 → 0, ⑥ 2 → 0, 멈춤 26 → 23.
   - 그대로인 분류: ② 5, ④ 2, ⑦ 1.
   - 함수 단위 변화:
     - 멈춤 → 정상 4: EnumerableMap._get, GovernorAlpha.propose ×2, Tranche.prefundedDeposit.
     - 정상 → 멈춤 1: claimDivs ①a.
     - 멈춘 꼴 바뀜 2: BorrowLogic.executeRepay ⑤ → ③(enum 범위가 풀려 다음 검사 getFlags 에서 멈춤), Staking.unstake ⑥ → ①b.
   - b4_ga100 대비: 멈춤 → 정상 10, 정상 → 멈춤 1, 꼴 바뀜 4. 이 가운데 b4 H2 ctor_revert 9 건은 하네스 몫이다(B-149 4).
6. 구현 세션 참고 관찰(검증 세션이 전달한다, F-25 자료, 동결 중이라 고치지 않는다):
   - claimDivs: 기준점이 SafeMath sub 안 assert(b <= a)를 시각 경계(lastClaimedTime = 1700000000)에 맞췄다. 그래서 바깥 `> claimTime` 의 차가 0 이 되었다. 규칙끼리 얽혀 생긴 퇴행이다.
   - PrimitiveEngine.allocate: 시각을 `uint32(block.timestamp)` getter·형변환으로 읽어 시각 규칙이 닿지 않는다.
   - Seaport _verifyTime: 비교가 callee 파라미터(startTime·endTime)를 거쳐서 규칙이 닿지 않는다. b5 대비 inputs_changed 도 없었다.
7. z3 결정에 관한 이 세션의 의견(판정과 별개):
   - ① 12 건(①a 5 + ①b 7)이 멈춤 23 의 절반쯤이다.
   - 그러나 ①a 5 가운데 시각 관련 3 건은 6 의 관찰처럼 규칙이 닿지 않거나 규칙끼리 얽힌 생성기 결손이다. 두 입력 관계를 풀어야 하는 것은 아니다.
   - z3 가 꼭 필요한 순수 두 입력 관계는 2 건(GovernorBravo 제안 번호, AgriUT 잔고 합)이다.
   - ①b 7 은 넘침을 피하는 산술 관계라 z3 가 맞는 쪽이다. 다만 Tribe 1 건은 safe96 경계 기준점이 allowance 와 부딪친 것으로, 기준점 선택 문제로도 읽힌다.
   - 사용자께 올릴 때 "① 12" 를 그대로 쓰기보다 "z3 로만 풀리는 것 ≈ 8–9, 규칙 손질로 풀리는 것 ≈ 3–4" 로 나눠 보이는 편이 정확하다.
8. 상태: 기록 항목(3 의 확인 요청에 대한 답).

## B-2026-12-13-155 — 사용자 결정 기록(z3 단계), b10 준비: 비교 도구 인자화

1. 검증 세션 전달. 사용자 결정은 "z3 단계 넣자 제안한 대로 진행해줘" 이다. 구현 세션이 생성기에 AST 기반 z3 단계를 넣고, 파일럿 100 을 Dataset/cases_b10 에 만든다.
2. b10 실행 방식은 b9 와 같다.
   - --no-perturb 로 돌린다.
   - 원인 판정은 이어 쓰기, 그다음 증거 → 해시 → 공개 순서다.
   - 시작은 검증 세션 알림 뒤에 한다. 그때까지 엔진·anvil 은 돌리지 않는다.
3. 합격 기준(미리 고정):
   - (ㄱ) b9 에서 정상인 77 함수 가운데 b10 에서 새로 멈추는 함수가 0 이다.
   - (ㄴ) ①a+①b 의 전후 수를 본다. b9 는 12 다.
   - b10 보고에는 b9 대비 정상↔멈춤이 바뀐 함수 목록과 (ㄱ) 판정을 넣는다.
4. 검증 세션 회신(B-154 확인):
   - 관찰 셋은 z3 단계 회귀 사례로 구현 세션에 전해졌다.
   - 7 항 의견은 사용자께 전한다.
   - z3 단계가 형변환·callee 파라미터를 따라가므로, 시각 규칙 빈틈 2 건도 같은 단계에서 다룬다.
5. 준비: runlogs/B-2026-12-13-155/compare_runs.py(0f96e0b39d45, LF).
   - B-153 compare_b9_b5.py 를 `<새 실행> <옛 실행> <출력>` 인자로 바꿨다.
   - (ㄱ) 판정(new_stops_from_normal, criterion_g_pass)을 더했다.
   - 회귀 확인: `compare_runs.py b9_ga100 b5_ga100c` 출력이 B-153 compare_b9_b5.json 과 모든 키에서 같다.
6. b10 계획:
   - 명령: `run_exec_v2.py --first 100 --cases ../../Dataset/cases_b10 --ctor-deps ../../reviews/evidence/ctor_deps_pilot.json --no-perturb --out b10_ga100`
   - 비교: `compare_runs.py b10_ga100 b9_ga100 …`
   - 증거: `stop_causes.py --run b10_ga100 --evidence --carry runlogs/B-2026-12-13-153/labels_b9_final.json --carry-run b9_ga100`. 이어 쓰기 비교에 cases_b9 가 필요하므로 덮어쓰지 않는다.
7. 기준에 대한 의견:
   - (ㄴ) 은 ① 의 수만 보면 다른 분류로 옮겨 간 것(예: ① → ③ 다음 검사에서 멈춤)이 줄어든 것처럼 보인다. 그래서 전체 분포와 함수별 분류 이동도 함께 보고한다.
   - 입력이 같은 함수의 exit·path_sig 동일 확인도 b9 때처럼 넣는다.
8. 상태: 기록 항목. 알림을 기다린다.

## B-2026-12-13-156 — 검증 회신 기록(B-155 확인) + 분류 이동·실행 깊이 도구

1. 검증 회신: B-155 계획에 동의했다. b10 보고에 넣을 것은 다음과 같다.
   - 전체 분포.
   - 함수별 분류 이동(b9 → b10).
   - 입력이 같은 함수의 exit·path_sig 동일 여부.
   - 추가 요청: ① 에서 다른 멈춤으로 옮긴 함수와 계속 멈춘 함수의 실행 깊이 변화(n_steps 와 방문 문장 수). "첫 검사를 통과해 더 깊이 갔는지" 를 숫자로 보이기 위해서다.
   - cases_b9 는 지우지 않는다. 시작은 알림 뒤에 한다.
2. 도구 runlogs/B-2026-12-13-155/depth_shift.py(c6c1e55de22b, LF).
   - 사용: `depth_shift.py <새 실행> <새 classes.jsonl> <옛 실행> <옛 classes.jsonl> <출력>`.
   - 옛 실행에서 멈춘 함수마다 새 실행의 상태·분류와 다음 값의 전후를 낸다: n_steps, 방문 문장 수(statements 에서 __harness__ 를 뺀 서로 다른 문장 수), depth.distinct, revert 위치.
   - 묶음은 넷이다: from_①_to_other, still_①, from_①_to_normal, other.
3. 시험(b5 → b9, 출력은 scratchpad)에서 B-154 와 맞는 수가 나왔다.
   - from_①_to_normal 3: GovernorAlpha.propose 두 건은 n_steps 2775 → 5687·5604, 문장 12 → 44·37. Tranche 는 251 → 2583, 문장 1 → 15.
   - 꼴이 바뀐 두 건도 더 깊이 갔다. BorrowLogic ⑤ → ③ 은 n_steps 5302 → 7256, 문장 21 → 68. Staking.unstake ⑥ → ①b 는 395 → 657, 문장 8 → 18.
   - 입력이 바뀌었는데 깊이가 그대로인 still_① 이 있다: PrimitiveEngine 586, StakingRewardsDualV2 2141, Tribe 576. 같은 검사에서 그대로 멈췄다는 뜻이다.
4. b10 보고 순서:
   - compare_runs.py b10_ga100 b9_ga100(분포, 정상↔멈춤, (ㄱ), 입력이 같은 함수 동일 여부).
   - stop_causes 증거·판정 교환·최종 집계.
   - depth_shift.py b10_ga100 … b9_ga100 labels_b9_final 집계(분류 이동·깊이).
5. 상태: 기록 항목. 알림을 기다린다.

## B-2026-12-13-157 — 요청 1: 하네스 쪽 실패 원인 조사((가) ⑦ H1_build, (나) ② 5 함수)

0. 요청 경위: 검증 세션 전달. 사용자 제안("baseline 도 할 일을 하자")에 따라 검증 세션이 세 가지를 제안했고, 사용자가 "응 그렇게 baseline에 요청해줘" 라고 답했다.
   - 이 항목은 그 첫째다. 읽기 조사만 했다. 코드는 고치지 않았고 엔진·anvil 은 돌리지 않았다.
   - 근거는 b9_ga100.jsonl, cases_b9 케이스, norm_sources 원문(읽기), case_v2.py 다.
1. (가) CToken.seizeInternal — H1_build abstract_unimplemented.
   - 원인 위치: case_v2.harness_for(case_v2.py:266-267) 가 `contractKind == contract` 이고 `fullyImplemented == false` 인 계약을 빌드 전에 멈춘다.
   - CToken.sol:16 은 `abstract contract CToken` 이다. 미구현 함수가 셋 있다: getCashPrior(1174 줄, internal view returns uint), doTransferIn(1180), doTransferOut(1187). Compound 에서는 하위 계약 CErc20·CEther 가 이것을 구현하는데, 이 타깃의 norm_sources 에는 하위 계약이 없다.
   - 대상 경로가 미구현 함수에 닿는다.
     - seizeInternal(830 줄)이 849 줄에서 exchangeRateStoredInternal() 을 부른다.
     - exchangeRateStoredInternal(293 줄)은 totalSupply != 0 이면 306 줄에서 getCashPrior() 를 부른다.
     - 케이스(cases_b9 …B0.json)는 기준점이 295 줄 `_totalSupply == 0` 의 return 쪽을 피하려고 totalSupply = 1 로 두었다(centers.totalSupply: IfStatement, branch return, truth false). 그래서 이 케이스는 getCashPrior 를 반드시 부른다.
   - 판정: 하네스 결함과 원리상 한계가 섞여 있다.
     - 결함 쪽: 하네스가 미구현 함수가 있다는 이유만으로 빌드부터 멈춘다. 그래서 미구현 함수에 닿지 않는 경로까지 실행하지 못한다.
     - 한계 쪽: 이 케이스처럼 경로가 미구현 함수에 닿으면, 그 반환값은 소스가 정하지 않는다. 하위 계약이 무엇인지 대상 소스로는 알 수 없다. 이것은 엔진의 미구현 요약(⊤, D2-37)과 같은 한계다.
   - 고치는 안(검증 뒤에 넣는다):
     - harness_for 가 `contract __H is CToken` 에 미구현 함수마다 stub override 를 만든다. 몸체는 표지 revert 이고, 서명·가변성·반환형은 AST 그대로 쓴다. 예: `function getCashPrior() internal view override returns (uint) { revert __HarnessUnimplemented("getCashPrior"); }`.
     - exec_record 는 revert 기원이 stub 이면 H3 사유 unimplemented_reached(함수 이름)로 기록한다. 분류는 ⑦, 하위 사유는 "원리상 한계" 다.
     - 미구현 함수에 닿지 않는 경로는 그대로 실행된다.
     - 이 케이스는 수정 뒤에도 getCashPrior 에서 멈춘다. 다만 "빌드 못 함" 에서 "미구현 함수 도달" 로, 더 정확한 사유가 된다. 파일럿 분포의 ⑦ 수는 바뀌지 않는다.
     - 주의: 같은 함수를 여러 기반이 선언하면 `override(A, B)` 가 필요하다. 이 경우 AST 의 baseFunctions 로 목록을 만든다.
   - 구현 세션 참고(케이스 쪽, 판정과 별개):
     - 엔진이 getCashPrior 를 미구현 ⊤ 요약으로 처리하는데, 케이스 unfilled 에는 comptroller.seizeAllowed() 하나뿐이다. getCashPrior 반환 ⊤ 가 빈칸 목록에 없다.
     - completeness 는 partial 이라 결과 등급은 맞다. 그러나 빈칸 사유가 빠진다. "미구현 callee 반환 ⊤ 를 unfilled 로 적는가" 를 확인할 필요가 있다.
2. (나) b9 ② 5 함수의 하위 원인.
   - 확인한 하네스 사실: env mock(ENV_MOCK_SRC, case_v2.py:54-84)은 payable fallback 과 빈 receive 를 갖는다. 놓은 값이 없으면 word 1 을 8 개 돌려준다(MOCK_DEFAULT_WORD = 1).
   - 다섯 행 모두 sender_balance_set·target_balance_set 이 null 이다. 예외는 RewardsManager 로, target 40 이다.
   - ETH 송금 3 건: 대상 계약 잔고가 0 이라 값 있는 CALL 이 실패한다. 세 함수 모두 케이스가 이미 unsupported eth_transfer 다.
     - ConsiderationInternal._transfer: _transferEth 가 assembly call 로 mock 0x…10002 에 amount 1 을 보낸다. 실패해서 EtherTransferGenericFailure(0x470c7c1d)가 난다.
     - TokenVault._sendETHOrWETH: who.call{value:10} 이 실패한다. 이어서 weth.deposit{value:10} 도 잔고 0 으로 실패한다.
     - SpaceMonkey.transferToAddressETH: recipient.transfer(10) 이 실패한다. 받는 쪽은 mock 의 빈 receive 라 2300 가스 안이고, 원인은 잔고다.
     - 판정: 원리상 한계(엔진이 ETH 잔고를 모델링하지 않음 = eth_transfer 미지원)가 하네스에서 그대로 드러난 것이다. 하네스가 잔고를 임의로 주면 케이스에 없는 입력을 지어내는 셈이라 고치지 않는 것이 맞다.
   - mock 기본 응답 때문 2 건. 둘은 성격이 다르다.
     - ArthPoolRouter.mintFractionalARTHAndStakeWithETH: 하네스 결함이고 고칠 수 있다.
       - 278 줄 router.swapExactTokensForTokens(…) 는 IUniswapV2Router01.sol:89 기준 `uint[] memory amounts` 를 돌려준다.
       - mock 기본 응답(word 1 × 8)의 첫 word 1 이 동적 배열 offset 으로 읽혀 ABI 디코딩이 실패한다. 그래서 반환 데이터 없이 revert 한다(return_data 0x, cause target_on_env_value).
       - 반환값은 버려지지만 디코딩은 일어난다. 이 반환은 케이스가 값을 줄 자리도 아니다(env_mocks_default, CG2 mock 아님).
       - 고치는 안: env 기본 mock 이 호출된 selector 의 선언 반환형을 알 때(대상 AST 의 인터페이스 선언), 동적 타입 자리에 디코딩 가능한 빈 값(offset·길이 0)을 둔다. 정적 자리는 지금처럼 1 이다.
       - 반환형을 모르면 지금 동작을 유지하고, 그 사실을 기록에 남긴다.
       - 이 함수는 eth_transfer unsupported 이기도 하다. 그래서 고쳐도 뒤의 ETH 경로에서 다시 멈출 수 있다.
     - RewardsManager.rescueTokens: 하네스 결함이 아니다. 케이스 ⊤ 에 하네스 기본값이 들어간 것이다.
       - token.balanceOf() 는 생성기가 반복마다 인자가 달라 비운 칸이다(unfilled, ireturn_varying_args, by tool). mock 은 1 을 돌려주고 1 < amounts[0] = 10 이라 474 줄 require 가 실패한다.
       - 케이스가 값을 주지 않은 자리에 하네스가 통과용 값을 고르면 입력을 지어내는 것이다.
       - 뿌리는 생성기·엔진 쪽 "인자별 반환값" 미지원이다. unsupported 사유는 ['yul'] 뿐이고 completeness 는 unsupported 다.
   - 요약(② 5): ETH 송금 3(이미 eth_transfer), 하네스 결함 1(ArthPoolRouter, 동적 반환 기본 응답), 케이스 ⊤ 1(RewardsManager).
3. "새 실행 실패 종류 0" 기준에 대한 자료:
   - 파일럿에서 하네스가 고칠 실패는 두 종류다. ⑦ H1 의 빌드 전 차단과, ② 안의 동적 반환 기본 응답이다.
   - 나머지 ② 4 건은 케이스가 이미 표시한 한계(eth_transfer)이거나 케이스 ⊤ 다.
   - 두 수정을 넣으면 파일럿 기준의 하네스 실패 종류는 "미구현 함수 도달" 하나가 남는다. 이것은 원리상 한계다.
4. 상태: 검증 요청. 수정 코드는 검증 뒤에 넣는다. 다음은 요청 2(튜닝 묶음 준비)다.

## B-2026-12-13-158 — 검증 회신 기록(B-157 통과) + 요청 2: 튜닝 묶음 1 뽑기(tuning_v1, 150 함수)

1. 검증 회신(B-157):
   - 조사 결과와 판정에 동의했다: ETH 3 은 원리상 한계, ArthPoolRouter 는 하네스 결함, RewardsManager 는 케이스 ⊤, CToken 은 결함과 한계가 섞임.
   - 두 수정 방향(미구현 함수 표지 revert stub → H3 unimplemented_reached, 선언 반환형을 아는 mock 기본 응답)에도 동의했다.
   - 적용은 b10 실행 뒤에 한다. 이유는 b10 이 z3 합격 기준을 보는 실행이라 하네스가 b9 와 같아야 하기 때문이다.
   - 지금은 코드와 단위 확인까지만 준비하고 before 사본을 남긴다. 확인 묶음 전 하네스 고정 판은 이 두 수정을 넣은 판이다.
   - getCashPrior ⊤ 가 unfilled 에 없는 문제는 completeness 판정 문제일 수 있어, 검증 세션이 구현 세션에 질문으로 넘긴다.
2. 도구 baselines/tuning/draw_tuning.py(561f6530f60c, CRLF 118/118, 새 파일). 엔진·anvil 은 쓰지 않는다.
   - 모집단: sealed/sweep_defs_v1.txt(2,503 = 선정 2,653 − 확인 묶음 150) − 파일럿 100 − 이전 튜닝 묶음(--exclude).
   - confirm_v1.json 은 열지 않았다. sweep_defs_v1 이 이미 그 여집합이다.
   - 모양 소속: survey v3 jsonl 의 flags[모양] 이 참이면 속한다. 일곱 모양 모두 이 방식으로 센 수가 summary 의 population·pilot_covered 와 같다(13/1, 76/2, 11/1, 34/0, 29/0, 7/0, 36/1).
   - 뽑는 순서:
     - (1) 부족 모양을 주어진 순서대로 본다. 덮음(파일럿 + 이미 묶음에 든 그 모양 함수)이 3 이 될 때까지, 그 모양 후보를 정렬하고 고정 시드로 섞은 순서대로 뽑는다.
     - (2) 나머지 후보 전체를 정렬·섞은 순서대로 150 까지 채운다.
     - (3) 같은 타깃(survey tid)은 묶음 안에서 최대 2 함수다. (1)·(2) 모두에 적용한다.
   - 시드: int(sha256("IQDebug tuning_v1")[:8], 16) = 2509615620. 모양별 섞기는 random.Random(f"{seed}:{shape}"), 나머지는 random.Random(f"{seed}:rest") 다.
   - 첫 판은 모양 소속을 한 곳은 참 여부로, 다른 곳은 None 여부로 셌다. 둘 다 참 여부로 맞춰 다시 뽑았고, 목록과 해시는 같았다.
3. 결과: baselines/tuning/tuning_v1.json, sha256 d00bd21da23ce365567e0d2774fedaa7a4e5ac7be9e29cb1f7548ab70e610474.
   - 150 함수: 모양 채움 14, 무작위 136.
   - 같은 타깃 최대 2. 모두 sweep_defs_v1 안이고, 파일럿과 겹치지 않으며, 중복이 없다.
   - 모양별(survey 모집단 / 파일럿 덮음 / 필요 / 모양 단계에서 뽑음 / 최종 묶음 안 / 최종 덮음):

     | 모양 | 모집단 | 파일럿 | 필요 | 뽑음 | 묶음 안 | 최종 덮음 |
     |---|---|---|---|---|---|---|
     | A12_yul_env_global | 13 | 1 | 2 | 2 | 4 | 5 |
     | A15_crypto_precision | 76 | 2 | 0 | 0 | 5 | 7 |
     | A28_memory_copy_key | 11 | 1 | 2 | 2 | 2 | 3 |
     | A34_try_catch | 34 | 0 | 3 | 3 | 5 | 5 |
     | A35_new_contract | 29 | 0 | 3 | 3 | 4 | 4 |
     | A36_this_call | 7 | 0 | 3 | 3 | 3 | 3 |
     | B7_external_library | 36 | 1 | 1 | 1 | 4 | 5 |

   - A15 는 앞 모양(A12)에서 뽑힌 함수가 이미 2 개 들어 있어 필요가 0 이다.
   - 모자람은 0 이다.
4. 봉인한 것: sealed/tuning_v1.sealed.json(72b128f54dfb). 확인 묶음을 뺀 뒤의 모양별 후보 수다.
   - 이유: survey 모집단(2,653 기준)과 이 수의 차가 확인 묶음의 모양 구성을 드러낸다. 그래서 공개 보고에는 survey 모집단만 쓴다.
   - 목록 자체는 확인 묶음 밖 함수뿐이라 구현 세션이 보아도 된다.
5. 시드 공개 판단: 봉인하지 않아도 된다.
   - 시드는 이름에서 정해지는 값이라 결과를 보고 고를 수 없다.
   - 다시 뽑으려면 봉인된 sweep_defs_v1 이 필요하다. 시드와 스크립트만으로는 확인 묶음에 대해 알아낼 것이 없다.
   - 목록은 어차피 구현 세션에 넘긴다.
6. 제안·애매한 점:
   - (a) 파일럿 100 을 모집단에서 뺐다. 이미 튜닝에 쓴 함수라서다. 27-45 에는 명시되지 않았다.
   - (b) exclude_confirm 76(개발 중 함수 단위로 본 함수) 가운데 7 개가 묶음에 들었다. 27-45 의 제외 대상은 확인 묶음이라 튜닝에서는 빼지 않았다. 새 결함을 찾는 힘을 조금이라도 높이려면 빼고 다시 뽑을 수 있다. 결정을 바란다.
   - (c) "덮음 3 미만 모양마다 3 개까지" 는 파일럿 덮음을 포함해 3 이 될 때까지로 읽었다. "묶음마다 모양당 3 개" 로 읽으면 필요 수가 늘어난다(A12·A28·B7 각 +1, A15 +3).
7. 상태: 검증 요청. 다음은 요청 3(기록 정리)과, b10 뒤에 넣을 하네스 두 수정의 코드·단위 확인 준비다.

## B-2026-12-13-159 — 요청 3: 기록 정리(EXPERIMENT_PLAN 0.8, REPRO_baseline 7 행, 재현 README 줄 끝 주의)

1. 사본: runlogs/B-2026-12-13-159/before/ 에 EXPERIMENT_PLAN.md(7d30f68f0fc8), REPRO_baseline.csv(764c66ab2b3d), README.md(2549501d2415)를 두었다.
2. baselines/EXPERIMENT_PLAN.md 7d30f68f0fc8 → 4e1f7c5a6655(LF). 0.7 뒤에 "## 0.8 2026-12-13 결정 반영" 을 넣었다. 54 줄을 더했고 지운 줄은 없다. 0.7 까지는 바이트가 그대로다.
   - (1) 생성기 판과 규칙: 27-52 type_tautology, 27-53 지역 값 별칭, 27-54 세 규칙, F-25 → z3 단계(사용자 결정 원문). 세부 정본은 구현 세션 LOG·DECISIONS 라고 적었다.
   - (2) 섭동 스위치 --no-perturb 와 그 기록 방식, b9 대 b5 에서 영향이 없었음(80/80), K = 31 은 섭동을 켠 실행에만 해당함.
   - (3) 멈춘 원인 분류표 ①a–⑧, 자동·손 판정 경계, b5·b9 분포.
   - (4) 독립 판정 절차: 증거 → 해시 → 공개 → 맞춤 → 최종 판정 파일, carried·inputs_changed 규칙, 결과 20/20·8/8.
   - (5) b10 합격 기준 (ㄱ)(ㄴ)과 함께 보고할 것. 하네스 두 수정은 b10 뒤에 넣고, 확인 묶음 전 고정 판은 그 판임.
   - (6) 튜닝 묶음 1: tuning_v1b, 모집단에서 exclude_confirm 을 빼는 이유, 시드 규칙, 봉인한 것(B-160 반영).
3. evaluation/repro/REPRO_baseline.csv 764c66ab2b3d → 34b9ac4ec68d(BOM, CRLF 14/14, 모든 행 16 칸). 다음 7 행을 더했다.
   - B-007: b9_ga100 실행.
   - B-008: b9 대 b5 비교(compare_b9_b5.py).
   - B-009: b5 원인 분포.
   - B-010: b9 원인 분포.
   - B-011: 분류 이동·깊이(depth_b9_vs_b5.json 4dbcd7ba6b21, 이번에 runlogs/B-2026-12-13-155 에 정식으로 만듦).
   - B-012: survey v3.
   - B-013: 튜닝 묶음 tuning_v1b.
4. 재현성 확인(새로 한 것):
   - B-010 의 labels_b9_final.json 은 B-154 에서 인라인 python 으로 만들었다. 이것을 runlogs/B-2026-12-13-153/make_labels_b9_final.py(e92015de2243)로 옮겼고, 다시 돌려 같은 바이트(05b58326f5bc)가 나왔다.
   - 지금 stop_causes.py(f87a50415173)로 b5·b9 집계를 scratchpad 에 다시 만들었다.
     - classes.jsonl 은 두 실행 모두 바이트가 같다.
     - summary.json 은 b9 는 같다. b5 는 tool 칸(stop-causes-2 → 3)만 다르다. 이 사실을 B-009 note 에 적었다.
   - compare_runs.py 출력은 compare_b9_b5.json 과 모든 키가 같고, (ㄱ) 키 둘만 더해진다.
5. evaluation/repro/README.md 2549501d2415 → ebed4e77b50f(LF). 머리에 "줄 끝과 해시" 주의 네 꼭지를 넣었다.
   - 근거: `git ls-files --eol` 로 확인한 예(하네스 .py·REPRO CSV i/lf w/crlf, LOG·PLAN·README i/lf w/lf). 해시는 작업 사본 바이트로 잰 값이다.
   - 맞춰 보는 법: CRLF↔LF 두 방향으로 바꿔 다시 잰다.
   - 근본 해결(.gitattributes)은 검증 세션이 정한다. README 는 검증 세션 형식 문서라, 요청받은 머리 주의만 넣고 다른 곳은 건드리지 않았다.
6. 상태: 검증 요청.

## B-2026-12-13-160 — 검증 회신 기록(B-158 통과, (b) 반영) + 튜닝 묶음 1 다시 뽑기(tuning_v1b)

1. 검증 회신(B-158):
   - 독립 확인 결과가 보고와 같다: 150 함수, sweep_defs_v1 안, 파일럿과 겹침 0, tid 최대 2, 시드, 일곱 모양 덮음.
   - 봉인과 시드 공개 판단에 동의했다. (a) 파일럿 제외와 (c) "파일럿 포함 3 이 될 때까지" 해석에도 동의했다.
   - (b) exclude_confirm 76 은 빼고 다시 뽑는다. 이유는 개발 중 이미 보고 고친 함수가 섞이면 멈출 기준("세 묶음 연속 새 결함 0")이 쉽게 채워지기 때문이다.
   - 파일명은 판을 올리거나 옛 파일을 남긴다. 규칙에 "exclude_confirm 제외" 를 적는다. 이 판단은 검증 세션 판단으로 사용자께 보고된다.
2. draw_tuning.py 561f6530f60c → c778c457c599(CRLF 127/127). 사본은 runlogs/B-2026-12-13-160/before/ 에 두었다.
   - --exclude-defs <txt…>(definition_id 목록을 모집단에서 뺌)와 --tag(출력 이름 꼬리, 시드는 --n 으로만 정함)를 더했다.
   - 머리말 모집단 정의에 exclude_defs 와 그 이유를 적었다. 출력 rules.population 과 inputs_sha256.exclude_defs 에도 남긴다.
   - 첫 실행은 name 변수를 정의하기 전에 써서 오류로 멈췄고, 출력은 만들지 않았다. 고쳐서 다시 돌렸다.
3. 옛 판 처리:
   - tuning_v1.json(d00bd21da23c)은 runlogs/B-2026-12-13-160/superseded/ 로 옮겼다.
   - 옛 봉인 파일은 sealed/superseded_tuning_v1.sealed.json 으로 이름을 바꿨다.
4. 명령(baselines 폴더): `draw_tuning.py --n 1 --tag b --exclude-defs sealed/exclude_confirm.txt --shapes A12_yul_env_global A15_crypto_precision A28_memory_copy_key A34_try_catch A35_new_contract A36_this_call B7_external_library`
5. 결과: baselines/tuning/tuning_v1b.json, sha256 7372f1a6fa8cc5b6627cf62753063ccf37c37c99f9d55020f2acfe9805345e03. 봉인은 sealed/tuning_v1b.sealed.json(e78c8ddf3d04)이다.
   - 150 함수: 모양 채움 15, 무작위 135. 시드 2509615620(v1 과 같음). tid 최대 2, 중복 0. 모두 sweep_defs_v1 안이다. 파일럿과 겹침 0, exclude_confirm 과 겹침 0.
   - 모양별(survey 모집단 / 파일럿 / 필요 / 뽑음 / 최종 묶음 안 / 최종 덮음):
     - A12: 13 / 1 / 2 / 2 / 2 / 3
     - A15: 76 / 2 / 0 / 0 / 3 / 5(앞 모양에서 이미 2)
     - A28: 11 / 1 / 2 / 2 / 2 / 3
     - A34: 34 / 0 / 3 / 3 / 5 / 5
     - A35: 29 / 0 / 3 / 3 / 4 / 4
     - A36: 7 / 0 / 3 / 3 / 3 / 3
     - B7: 36 / 1 / 2 / 2 / 3 / 4
     - 모자람은 0 이다.
   - v1 과 겹치는 함수는 18 이다. 후보 목록이 바뀌면 같은 시드로 섞어도 순서가 거의 다 바뀌기 때문이다(뺀 함수 7 개 자리만 바뀌는 방식이 아니다). 규칙에 맞는 동작이지만 적어 둔다.
6. EXPERIMENT_PLAN 0.8-6 과 REPRO B-013 은 tuning_v1b 기준으로 적었다(B-159).
7. 상태: 검증 요청.

## B-2026-12-13-161 — 하네스 두 수정 준비(b10 뒤 적용): staged 사본, 오프라인 단위 확인

1. 검증 회신 기록:
   - B-159·160 통과. 세 문서와 tuning_v1b 에 확인 묶음 seed 가 없음을 확인받았다.
   - .gitattributes 고정은 지금 하지 않는다(검증 세션 판단). 지금 바꾸면 이미 기록한 해시와 어긋나는 파일이 한꺼번에 생기기 때문이다. 최종 재현 목록 때 다시 본다.
   - 사용자 전달: 시간은 신경 쓰지 않아도 된다. b10 뒤 적용 원칙만 지킨다.
2. 적용 원칙: b10 이 b9 와 같은 하네스로 돌아야 하므로 harness/ 는 건드리지 않았다.
   - 고친 파일은 baselines/harness_staged/ 에 둔다. 여기에 harness/ 의 case_v2·exec_record·common·run_exec_v2 를 그대로 복사했고, case_v2 만 고쳤다.
   - common.py 의 경로 계산(BASE = 상위 폴더)이 그대로 맞는다. 빌드 폴더·결과는 harness_staged/work·results 에 따로 생긴다.
   - 사본: runlogs/B-2026-12-13-161/before/case_v2.py(cffe5d98df55).
3. staged case_v2.py cffe5d98df55 → bded6a525043(CRLF 1509/1509).
   - 수정 1(미구현 함수 stub, B-157 (가)):
     - harness_for 의 abstract_unimplemented 멈춤 대신 _unimplemented_stubs 가 stub override 를 만든다.
     - 선형화 순서(가장 파생된 것부터)로 함수를 보고, 가장 파생된 선언이 implemented = false 인 것마다 stub 을 만든다. 함수 구분 열쇠는 selector 또는 (이름, 파라미터 타입)이다. public 상태변수 getter 가 구현한 selector 는 구현으로 본다.
     - stub 모양: `function f(<선언 그대로의 데이터 위치>) <가시성> <가변성> override[(A, B)] returns (…) { revert("__harness_unimplemented:f"); }`. solc 0.6 미만이면 override 를 쓰지 않는다.
     - 명시 실패: 같은 함수가 기반들 사이에서 구현·미구현으로 섞이면 H1 stub_override_ambiguous, 함수 타입 파라미터면 stub_function_type, 미구현인데 찾은 것이 없으면 stub_none_found 다.
     - run_case 는 기록된 문장 가운데 하네스 stub 의 revert 문장(하네스 소스에서 표지로 위치를 찾음)이 있으면 unimplemented_reached = [이름…] 로 남기고 H3 를 unimplemented_reached 로 실패 처리한다. catch 로 삼켜져도 닿은 것으로 센다.
   - 수정 2(선언 반환형을 아는 mock 기본 응답, B-157 (나)):
     - dyn_default_returns(idx) 는 대상 빌드 AST 에서 반환에 동적 타입이 있는 selector 마다 word 목록을 만든다.
       - 정적 자리는 None(= mock 기본 1, 예전과 같음)이다.
       - 동적 자리(bytes·string·동적 배열)는 꼬리 offset 이고, 꼬리는 길이 0 이다.
       - 선언마다 반환 타입이 다르거나 동적 struct·동적 원소 고정 배열이면 넣지 않고 skipped 에 남긴다.
     - 환경 기본 mock 에는 install_mock(a, dyn) 로, CG2 mock 에는 {**dyn, **케이스 값} 으로 놓는다. 케이스 값이 우선이다.
     - 기록: mock_dyn_default = {selectors, skipped}.
     - 정적 반환만 있는 selector 는 손대지 않아 예전 응답 바이트가 같다.
4. 오프라인 단위 확인: runlogs/B-2026-12-13-161/unit_offline.py(0284e0939ad4). 기존 harness/work 빌드 산출물의 AST·build-info 만 읽고 forge·anvil 은 쓰지 않는다.
   - 15 검사, 실패 0. 로그는 unit_offline.log(d5ef936081c4)다.
   - CToken 하네스 소스에 stub 셋이 정확한 서명으로 나온다: getCashPrior internal view override returns (uint256), doTransferIn(address, uint256) internal override returns (uint256), doTransferOut(address payable, uint256) internal override.
   - unimplemented_reached 는 stub revert 문장만 센다. 다른 하네스 문장이나 하네스 밖 같은 offset 은 세지 않는다.
   - ArthPoolRouter 빌드에서 swapExactTokensForTokens(0x38ed1739) = [32, 0] 이다. 동적 반환 selector 는 8, skipped 는 0 이다.
   - _dyn_kind 합성 경우: bytes, uint, uint[], uint[3], string[2] 다섯 가지를 확인했다.
5. 다음(anvil 사용, 검증 세션에 먼저 알림):
   - staged 하네스로 파일럿 100(cases_b9, --no-perturb)을 돌려 b9_ga100 과 비교한다. 출력은 harness_staged/results/exec/staged_b9.
     - 기대 1: CToken.seizeInternal 은 H1 → H3 unimplemented_reached(getCashPrior)로 바뀐다.
     - 기대 2: ArthPoolRouter 는 278 줄의 디코딩 실패가 사라진다. 다음 멈춤은 무엇이든 그대로 보고한다.
     - 기대 3: 동적 반환 selector 를 env mock 으로 받는 다른 함수가 있으면 그 변화를 모두 보고한다.
     - 나머지는 exit·path_sig 가 같아야 한다.
   - 이어서 CToken 케이스의 totalSupply 만 0 으로 바꾼 scratch 사본(scratchpad, cases_b9 는 건드리지 않음)으로, stub 에 닿지 않는 경로가 실행되는지 본다.
6. git: harness_staged/work·results 는 지금 .gitignore 에 걸리지 않는다(check-ignore 결과 없음). 커밋 전에 ignore 분류가 필요하다(검증 세션 관리).
7. 상태: 검증 요청(3·4). anvil 실행 알림을 함께 보낸다.

## B-2026-12-13-162 — staged 하네스 anvil 확인: 파일럿 100(cases_b9) 대 b9_ga100, CToken scratch 두 경우

1. 검증 회신(B-161): 준비를 통과했고, staged anvil 실행은 진행해도 된다고 했다. 검증 세션이 .gitignore 에 harness_staged 의 work/, results/**/*.jsonl·*.plans/, __pycache__/ 를 harness/ 와 같은 규칙으로 넣었다. harness/ 로 옮기는 것은 b10 뒤다.
2. 파일럿 100 실행.
   - 명령(harness_staged 폴더): `run_exec_v2.py --first 100 --cases ../../Dataset/cases_b9 --ctor-deps ../../reviews/evidence/ctor_deps_pilot.json --no-perturb --out staged_b9`
   - exit 0, done 392.5 s. 남은 anvil 은 없다.
   - 출력: staged_b9.jsonl 4df40e75e4db, .meta.json c1ebb2f8c4c6(harness_version case_v2 bded6a525043, 나머지는 harness/ 와 같음, perturb false, d2-b.9), .log d4cb2aec17ef.
   - 분포: normal 78, revert 16, panic 0x11 6, H 실패 0. b9_ga100 은 normal 77, revert 16, 0x11 6, H1 1 이었다.
3. b9_ga100 대비 변화(case_id 별 H 상태·exit 꼴·path_sig 비교): 바뀐 함수는 둘뿐이다. 나머지 98 은 셋 모두 같다.
   - ArthPoolRouter.mintFractionalARTHAndStakeWithETH: revert(278 줄 router.swapExactTokensForTokens, 반환 데이터 없음) → normal.
     - 문장 10 → 15. 278 줄 뒤 231·233·236·237·238 줄로 이어진다.
     - mock 기본 응답이 0x38ed1739 에 [32, 0](빈 uint[])을 돌려줘 디코딩이 된다.
     - msg.value = 0 이라 ETH 경로에서도 멈추지 않았다.
   - CToken.seizeInternal: H1 abstract_unimplemented → revert 834 줄 `revert LiquidateSeizeComptrollerRejection(allowed)`(cause target_on_env_value).
     - 빌드는 이제 된다(stub 셋). 그러나 832 줄 comptroller.seizeAllowed() 가 케이스 ⊤ 칸(unfilled contract_receiver_return)이라, mock 기본값 1 때문에 `allowed != 0` 에서 멈췄다. stub(getCashPrior)에는 닿지 않았다(unimplemented_reached []).
     - 예전 H1 이 이 앞쪽 멈춤을 가리고 있었다. 분류로는 ⑦ 에서, RewardsManager 와 같은 "케이스 ⊤ 에 하네스 기본값"(②)으로 옮는다. b10 판정 때 새 꼴로 판정한다.
   - 그 밖의 기록:
     - 동적 반환 selector 기본 응답을 놓은 함수가 67 개다. 그 가운데 exit·path_sig 가 바뀐 것은 ArthPoolRouter 하나다.
     - skipped 는 8 함수·3 selector 이고 모두 dynamic_tuple_or_fixed_array_of_dynamic 이다(동적 struct 반환 등): 0x7dd8f6d9 CompoundLens, 0xf0f3f2c8 AniaLottery ×2, 0x6c6f6ae1 Aave Pool 류 ×5.
     - 이 함수들은 예전 기본 응답 그대로라 결과가 같다.
4. stub 경로 런타임 확인(scratch 케이스, cases_b9 는 읽기만 함).
   - cases_b9 의 CToken.seizeInternal 사본에서 다음만 바꿨다: comptroller.seizeAllowed() 를 unfilled 에서 빼고, externals CG2 값 0(수신자 a4, selector 0xd02f7351 = keccak("seizeAllowed(address,address,address,address,uint256)"))을 넣었다.
   - totalSupply 만 두 값으로 두었다. 사본은 scratchpad/cases_ctoken_A·B 에 있고, 증거 목적이라 저장소에는 넣지 않았다.
   - (A) totalSupply = 1:
     - H3 unimplemented_reached ['getCashPrior'], exit revert "__harness_unimplemented:getCashPrior"(하네스 H.sol 8 줄).
     - 문장 경로: 832·833·838·847·…·849 → exchangeRateStoredInternal 294·295·306 → stub.
     - staged_ctoken_A.jsonl a40b47e2b5ba, .log dd34b58b78db.
   - (B) totalSupply = 0:
     - H3 ok, normal. stub 에 닿지 않는다(unimplemented_reached []).
     - 300 줄 return initialExchangeRateMantissa 뒤 850·851·859·860 … 으로 끝까지 실행된다(문장 25).
     - staged_ctoken_B.jsonl 4f2657014427, .log cf4dae01dbad.
   - 결론:
     - 수정 1 은 미구현 함수에 닿지 않는 경로는 실행하게 하고, 닿는 경로는 명시 실패로 남긴다.
     - 수정 2 는 동적 반환 디코딩 실패를 없애고, 그 밖의 결과는 바꾸지 않았다(98/98 같음).
5. b10 뒤 적용할 때 기대할 b9 기준 변화:
   - 하네스만 바꾸면 파일럿에서 ⑦ 1 이 0 이 된다. CToken 은 ② 로 옮는다(케이스 ⊤ 에 기본값 1).
   - ② 의 ArthPoolRouter 는 정상이 된다.
   - b10 대비 하네스 적용 효과는 b10 이 끝난 뒤 같은 방식(같은 케이스에 하네스만 바꿔 다시 실행)으로 따로 보고한다.
6. 상태: 검증 요청.

## B-2026-12-13-163 — 검증 회신 기록: B-162 통과

1. 검증 세션이 staged_b9.jsonl(4df40e75e4db)과 meta(c1ebb2f8c4c6)를 b9_ga100 과 함수별로 비교했다. 비교 항목은 H 상태·exit 꼴·panic·error·revert 위치·path_sig 다.
   - 바뀐 함수는 CToken.seizeInternal(H1 → CToken.sol:16997 revert)과 ArthPoolRouter(278 줄 revert → normal) 둘뿐이다.
   - 분포 normal 78·revert 16·panic 6 이 보고와 같다.
2. CToken 해석에 동의했다.
   - H1 이 가리던 앞쪽 멈춤(seizeAllowed 케이스 ⊤ → mock 기본 1)이 드러난 것이므로 ② 로 옮기는 것이 맞다.
   - stub 경로 확인 두 가지((A) unimplemented_reached, (B) normal)로 수정 1 이 의도대로 작동함을 보였다.
3. 두 수정은 b10 뒤에 harness/ 로 옮기고 harness_version 변경을 기록한다. 같은 케이스에 하네스만 바꿔 다시 돌려 효과를 따로 보고하는 계획에 동의했다.
4. 파일럿 기준으로 남는 하네스 실패 종류는 "미구현 함수 도달"(원리상 한계) 하나다. 검증 세션이 이 결과를 확인 묶음 전 멈출 기준 판정에 쓴다.
5. 다음: b10 시작 알림을 기다린다. 그때까지 엔진은 돌리지 않는다.
6. 상태: 기록 항목.

## B-2026-12-13-164 — 검증 세션 요청 기록: 메모리를 쓰는 실행 멈춤(구현 세션 z3 묶음 재개 대기)

1. 요청: 구현 세션의 z3 실행 묶음이 시스템 메모리 부족(여유 약 4.6 GB / 15.7 GB)으로 중단됐다. 사용자 확인 뒤 다시 시작한다. 그 묶음이 끝날 때까지 anvil·forge 빌드처럼 메모리를 쓰는 실행은 하지 않는다. 문서·읽기 작업은 괜찮다. 재개와 끝은 검증 세션이 알린다.
2. 지금 상태: 이 세션이 띄운 백그라운드 작업은 없다. tasklist 에 anvil·forge 프로세스가 0 이다.
3. 겹침 가능성(사실만 적음): 이 세션의 마지막 메모리 사용 실행은 다음과 같다. 이것이 z3 묶음 중단 시점과 겹쳤는지는 이 세션에서 알 수 없다.
   - staged_b9(B-162, anvil + forge 빌드, 392.5 s).
   - scratch CToken A·B(각 약 6 s).
   - 구현 세션 로그의 중단 시각과 맞춰 보는 것은 검증 세션 몫이다.
4. 상태: 기록 항목. 알림까지 anvil·forge·엔진을 돌리지 않는다.

## B-2026-12-13-165 — 검증 회신 기록: B-164 겹침 없음

1. 검증 세션이 실행 시각을 맞춰 봤다.
   - staged_b9 는 22:29:29 부터 약 22:36 까지 돌았다.
   - 구현 세션의 중단된 z3 묶음은 22:53:38 에 시작했다.
   - 두 실행은 겹치지 않았다.
2. 검증 세션은 중단 원인을 구현 세션 묶음 자체(z3 rlimit 상향)로 보고, 그쪽에 권고를 보냈다.
3. 재개와 끝을 알릴 때까지 무거운 실행(anvil·forge·엔진)은 계속 보류한다.
4. 상태: 기록 항목.

## B-2026-12-13-166 — 검증 세션 알림 기록: 구현 세션 z3 묶음 재개

1. 구현 세션이 사용자 확인을 받아 z3 실행 묶음을 다시 시작했다.
2. 순서는 다음과 같다.
   - 정적 집계(하위 프로세스 22).
   - 회귀.
   - 파일럿 100(cases_b10).
   - z3 를 끈 판.
3. 그 묶음이 끝나고 검증 세션이 검증·커밋한 뒤 b10 시작을 알릴 때까지 anvil·forge·엔진 실행을 계속 보류한다.
4. b10 을 시작하면 다음을 한다.
   - B-155 6 의 계획(실행·compare_runs·stop_causes 이어 쓰기·depth_shift).
   - b10 보고 뒤: B-161·162 의 하네스 두 수정을 harness/ 로 옮기고, 같은 케이스에 하네스만 바꿔 다시 실행한다.
5. 상태: 기록 항목.

## B-2026-12-13-167 — 파일럿 100 기준 실행 b10_ga100 시작(d2-b.10, z3 단계)

1. 검증 세션 시작 알림: 구현 세션 I-106(d2-b.10, z3 단계) 검증 통과, 커밋 9a4e537af742 "261213 2333 push". 구현 세션은 동결했고, 다른 엔진 실행은 없다.
2. 시작 전 확인:
   - HEAD 9a4e537.
   - cases_b10 manifest sha256 da71b6271655…(알림과 같음), generator d2-b.10, 100 케이스, case_id 집합이 cases_b9 와 같다. cases_b9 manifest f5eb53e413b9… 는 그대로다.
   - 하네스: case_v2 cffe5d98df55, exec_record bdc656238324, run_exec_v2 c0999846a88a, common 50096fa4d71f. b9 와 같고 staged 수정은 넣지 않았다.
   - b10 이름의 이전 결과는 없고, anvil·forge 프로세스는 0 이다.
3. 명령(harness 폴더, 백그라운드, 직렬): `run_exec_v2.py --first 100 --cases ../../Dataset/cases_b10 --ctor-deps ../../reviews/evidence/ctor_deps_pilot.json --no-perturb --out b10_ga100`. 출력 로그는 results/exec/b10_ga100.log 다.
4. 보고 순서:
   - compare_runs(b10 대 b9, (ㄱ)).
   - stop_causes 판정 교환(--carry labels_b9_final --carry-run b9_ga100).
   - depth_shift.
   - (ㄴ) ①a+①b 전후.
   - z3 가 값을 바꾼 6 함수(SpaceMonkey._getRValues, BSB_StakingSmartStakers.claimDivs, Staking.unstake, AgriUTToken._transfer, GovernorAlpha.queue, Tribe.transferFrom)의 결과는 따로 적는다.
   - 나머지 94 함수는 exit·path_sig 가 b9 와 같은지 본다.
5. 상태: 기록 항목(실행 중).

## B-2026-12-13-168 — b10_ga100 결과, (ㄱ) 판정, z3 6 함수, 손 판정 대상 2 건(판정 해시만)

1. 실행: exit 0, done 312.8 s.
   - 출력: results/exec/b10_ga100.jsonl f466cba9480d(100 행), .meta.json 705a65c62e9b, .log 9a3dae955bc7.
   - 끝난 뒤 남은 anvil·forge 는 0 이다.
2. 분포:
   - b10: normal 81, revert 14, panic 0x11 4, H1_build 1(CToken.seizeInternal).
   - b9: normal 77, revert 16, 0x11 6, H1 1.
3. 비교: `compare_runs.py b10_ga100 b9_ga100`. 출력은 runlogs/B-2026-12-13-168/compare_b10_b9.json(9a229c6b15e8)이다.
   - (ㄱ) b9 정상 77 가운데 b10 에서 새로 멈춘 함수는 0 이다. 통과(criterion_g_pass true).
   - 정상↔멈춤 변화 4 건은 모두 멈춤 → 정상이다: AgriUTToken._transfer(revert), BSB_StakingSmartStakers.claimDivs(revert), SpaceMonkey._getRValues(panic 0x11), Tribe.transferFrom(revert).
   - 케이스 입력이 같은 함수 93 개는 모두 exit 꼴과 path_sig 가 b9 와 같다.
   - 입력이 바뀐 함수는 7 개다. z3 6 과 CToken.seizeInternal 이다. CToken 은 unfilled 에 getCashPrior() 가 새로 들어갔다. B-157 에서 넘긴 "미구현 callee ⊤ 가 빈칸에 없다" 질문이 반영된 것으로 보인다. 결과는 여전히 H1 이다.
   - 검증 세션 예고는 "94 함수 같음" 이었으나 입력이 같은 함수는 93 이다. 차이 1 이 CToken 이다.
4. z3 가 값을 바꾼 6 함수(b9 → b10):
   - AgriUTToken._transfer: _totalSupply 를 바꿨다. revert(82 줄 Total supply exceeded) → normal.
   - BSB_StakingSmartStakers.claimDivs: lastClaimedTime[sender] 를 바꿨다. revert(761 줄 Not yet) → normal.
   - SpaceMonkey._getRValues: tFee·tLiquidity 를 바꿨다. panic 0x11 → normal.
   - Tribe.transferFrom: rawAmount 를 바꿨다. revert(374 줄 sub96) → normal.
   - Staking.unstake: _stakedAmount 를 바꿨다. panic 0x11 은 사라지고, 더 깊은 115 줄 `payable(delegator).transfer(amount)` revert 에서 멈춘다(새 꼴, 손 판정 대상).
   - GovernorAlpha.queue: proposals[1].canceled·executed 를 바꿨다. 186 줄 같은 자리에서 멈춘다(꼴 같음, 입력 바뀜이라 다시 판정 대상).
5. stop_causes(f87a50415173):
   - 멈춤 19 = 자동 4 + 증거 15.
   - 자동 4:
     - ⑦ 1: CToken.
     - ①b 3(panic 0x11): History.find, LockingVault.withdraw, VotingEscrow.withdraw.
   - 증거: runlogs/B-2026-12-13-168/b10_evidence/evidence.json(a5ec57ba73c1), --carry labels_b9_final.json --carry-run b9_ga100.
     - n 15, carried 14(입력 바뀜 1 = GovernorAlpha.queue), n_to_judge 2(새 꼴 Staking.unstake + GovernorAlpha.queue).
     - 그대로 이어 쓰는 13 건: ArthPoolRouter, BorrowLogic, ConsiderationInternal._transfer, ConsiderationPure._verifyProof, Consideration.fulfillAdvancedOrder, TokenVault, GovernorBravoDelegate.propose, Pool.setUserUseReserveAsCollateral, PrimitiveEngine.allocate, RewardsManager, SpaceMonkey.transferToAddressETH, StakingRewardsDualV2.setRewardRates, SushiToken.delegateBySig.
6. baseline 판정 파일(2 건): runlogs/B-2026-12-13-168/baseline_labels_b10_new.json, sha256 479427848ef4e28d16ffabe9fb914223daea214fe0d6b28744d60da4cf8d2f65. 분류 수와 (ㄴ) 은 공개·대조 뒤에 적는다.
7. 상태: 검증 요청(1–5). 판정 해시를 교환한다.

## B-2026-12-13-169 — b10 손 판정 독립 대조 2/2 일치, b10 최종 원인 분포, (ㄴ), depth_shift

1. 판정 대조:
   - 검증 세션 판정 파일 reviews/evidence/verify/stop_causes_b10/verify_labels_b10_new.json 의 sha256 은 987ab06d6b01846e510897abf0ae9e58e02909897d840b3fd6bfe16e1147fe61 로, 알림과 같다.
   - 두 건 모두 같은 분류다: GovernorAlpha.queue ③, Staking.unstake ②.
2. 최종 판정 파일: runlogs/B-2026-12-13-168/labels_b10_final.json(b84bcd4c7952), 15 건.
   - 이어 쓴 13 건 + 새 판정 2 건이다.
   - 처음에는 인라인으로 만들었다. 같은 내용을 make_labels_b10_final.py(a329c0796552)로 옮겨 다시 돌렸고, 같은 바이트가 나왔다.
3. 최종 집계: `stop_causes.py --run b10_ga100 --base b9_ga100 b5_ga100c --labels labels_b10_final.json`. 출력은 runlogs/B-2026-12-13-168/b10_classes/ 다(summary.json e1de84f4c4b8, classes.jsonl 604d5ef132ef).
   - 정상 81, 멈춤 19(자동 4 + 판정 15).
   - 분류: ①a 3, ①b 4, ② 6, ③ 3, ④ 2, ⑤ 0, ⑥ 0, ⑦ 1. 검증 세션 집계와 같다.
   - ①a 3: Consideration.fulfillAdvancedOrder, PrimitiveEngine.allocate, GovernorBravoDelegate.propose.
   - ①b 4: 0x11 자동 3(History.find, LockingVault.withdraw, VotingEscrow.withdraw) + StakingRewardsDualV2.setRewardRates.
   - b9 대비: 멈춤 → 정상 4, 정상 → 멈춤 0, 꼴 바뀜 1(Staking.unstake).
   - b5_ga100c 대비: 멈춤 → 정상 7, 정상 → 멈춤 0, 꼴 바뀜 2.
4. 합격 기준:
   - (ㄱ) b9 정상 77 가운데 새 멈춤 0 이다. 통과(B-168 3).
   - (ㄴ) ①a+①b 는 b9 12 → b10 7 이다(①a 5 → 3, ①b 7 → 4).
   - ① 에서 빠진 5 건의 행선: 정상 4(AgriUT ①a, BSB claimDivs ①a, SpaceMonkey._getRValues ①b, Tribe ①b), ② 1(Staking.unstake ①b → ② ETH 송금).
5. depth_shift: `depth_shift.py b10_ga100 b10_classes/classes.jsonl b9_ga100 ../B-2026-12-13-153/b9_classes/classes.jsonl depth_b10_vs_b9.json`. 출력은 runlogs/B-2026-12-13-168/depth_b10_vs_b9.json(e13075f183c4)이다.
   - from_①_to_normal 4:
     - AgriUT: n_steps 642 → 802, 문장 6 → 9.
     - BSB claimDivs: 331 → 2246, 문장 6 → 36.
     - SpaceMonkey._getRValues: 623 → 830, 문장 4 → 5.
     - Tribe: 576 → 3031, 문장 8 → 40.
   - from_①_to_other 1: Staking.unstake ①b → ②, n_steps 657 → 811, 문장 18 → 22. 115 줄 transfer 까지 갔다(B-168 4). 첫 검사를 통과해 더 깊이 간 것이 숫자로 보인다.
   - still_① 7 은 깊이가 모두 그대로다(입력 변화 없음): Consideration.fulfillAdvancedOrder 6810, GovernorBravo 2758, History 716, LockingVault 430, PrimitiveEngine 586, StakingRewardsDualV2 2141, VotingEscrow 237.
   - ① 밖에서 깊이가 바뀐 것은 GovernorAlpha.queue ③ → ③ 하나다. n_steps 305 → 1179, 문장 5 → 15. z3 가 canceled·executed 를 풀어 state() 안으로 더 들어간 뒤 eta 갈래에서 멈춘다.
6. 상태: 검증 요청(3·5). (2 의 대조 결과는 기록 항목이다.)

## B-2026-12-13-170 — 하네스 두 수정을 harness/ 로 옮김(b10 뒤), cases_b10 재실행 시작

1. 근거: 검증 세션 회신(B-168)에서 b10 이 끝났으니 staged 두 수정을 정식 harness/ 로 옮겨도 된다고 했다. 옮긴 뒤 cases_b10 으로 다시 돌려 하네스만의 효과를 따로 보고하고, before 사본과 harness_version 변경을 기록한다.
2. 사본: runlogs/B-2026-12-13-170/before/case_v2.py(cffe5d98df55).
3. harness/case_v2.py cffe5d98df55 → bded6a525043. harness_staged/case_v2.py 를 그대로 복사했다(CRLF 1509/1509).
   - exec_record bdc656238324, common 50096fa4d71f, run_exec_v2 c0999846a88a 는 staged 와 바이트가 같고 바뀌지 않았다.
   - 하네스 판(harness_version)은 case_v2 만 바뀐다. 내용은 B-161 3 그대로다.
   - 확인 묶음 전 하네스 고정 판은 이 판이다(검증 세션 B-157 회신).
4. 재실행(harness 폴더, 백그라운드): `run_exec_v2.py --first 100 --cases ../../Dataset/cases_b10 --ctor-deps ../../reviews/evidence/ctor_deps_pilot.json --no-perturb --out b10h_ga100`. 시작 전 anvil·forge 는 0 이었다.
5. 기대: b10_ga100 대비 바뀌는 것은 하네스 효과 두 함수뿐이다.
   - ArthPoolRouter: revert → normal.
   - CToken.seizeInternal: H1 → 834 줄 revert(seizeAllowed ⊤ 기본값 1).
   - 나머지는 exit·path_sig 가 같아야 한다.
6. 상태: 기록 항목(실행 중). 결과는 다음 항목에 적는다.

## B-2026-12-13-171 — cases_b10 하네스 수정판 재실행(b10h_ga100): 하네스만의 효과, 새 꼴 1 건(판정 해시만)

1. 실행: exit 0, done 339.4 s.
   - 출력: results/exec/b10h_ga100.jsonl 5a95b968eaf9, .meta.json 6a1ee3b09c2a(harness_version case_v2 bded6a525043, exec_record bdc656238324, run_exec_v2 c0999846a88a, common 50096fa4d71f, perturb false, d2-b.10), .log 68cccef1614c.
   - 끝난 뒤 anvil·forge 는 0 이다.
2. 분포:
   - b10h: normal 82, revert 14, panic 0x11 4, H 실패 0.
   - b10: normal 81, revert 14, 0x11 4, H1 1.
3. b10_ga100 대비(같은 cases_b10, 하네스만 다름): `compare_runs.py b10h_ga100 b10_ga100`. 출력은 runlogs/B-2026-12-13-170/compare_b10h_b10.json(0a12ff10b83a)이다.
   - 케이스 입력 100/100 이 같다. 바뀐 함수는 두 개뿐이고, 나머지 98 은 exit 꼴·path_sig 가 같다.
     - ArthPoolRouter.mintFractionalARTHAndStakeWithETH: revert(278 줄) → normal, 문장 15. 정상↔멈춤 변화는 이것 하나다.
     - CToken.seizeInternal: H1 abstract_unimplemented → revert 834 줄(H3 ok, unimplemented_reached [], 문장 4).
   - 정상 → 멈춤은 0 이다.
   - staged_b9(B-162)에서 본 두 변화와 꼴이 같다. 케이스가 b9 → b10 으로 바뀌어도 하네스 효과는 같은 두 함수에만 나온다.
   - cases_b10 의 CToken 케이스는 unfilled 에 getCashPrior():unimplemented_call 을 갖는다(구현 세션 반영). 실행은 그 앞 834 줄에서 멈춰 stub 에 닿지 않는다.
4. stop_causes 증거: runlogs/B-2026-12-13-170/b10h_evidence/evidence.json(5184fc62dcf3), --carry labels_b10_final.json --carry-run b10_ga100.
   - n 15, carried 14(입력 바뀜 0), n_to_judge 1(CToken.seizeInternal 새 꼴).
   - 자동 판정은 0x11 → ①b 3 이고, ⑦ 은 0 이다.
5. baseline 판정 파일(1 건): runlogs/B-2026-12-13-170/baseline_labels_b10h_new.json, sha256 e95f94d8e09aa25c61ab719a457c5e300af69ec7f631e3c4effc4f44f2163303. 분류는 공개·대조 뒤에 적는다.
6. 상태: 검증 요청. 판정 해시를 교환한다.

## B-2026-12-13-172 — b10h 판정 대조 1/1 일치, b10h 최종 분포(파일럿 기준선): ② 는 6(검증 세션 집계 7 과 다름)

1. 판정 대조:
   - 검증 세션 판정 파일 reviews/evidence/verify/stop_causes_b10h/verify_labels_b10h_new.json 의 sha256 은 54304d22b72a1a57… 로, 받은 값과 같다.
   - CToken.seizeInternal 을 양쪽 모두 ② 로 판정해 일치한다.
2. 최종 판정 파일: runlogs/B-2026-12-13-170/labels_b10h_final.json(81b348a87537), 15 건. 이어 쓴 14 건 + 새 판정 1 건이다. 처음부터 스크립트 make_labels_b10h_final.py(87d8baf6f1ed)로 만들었다.
3. 최종 집계: `stop_causes.py --run b10h_ga100 --base b10_ga100 b9_ga100 --labels labels_b10h_final.json`. 출력은 runlogs/B-2026-12-13-170/b10h_classes/ 다(summary.json 1844c65d56f9, classes.jsonl 6e4417004b31).
   - 정상 82, 멈춤 18(자동 3 + 판정 15).
   - 분류: ①a 3, ①b 4, ② 6, ③ 3, ④ 2, ⑤ 0, ⑥ 0, ⑦ 0.
4. 검증 세션 집계와 다른 점:
   - 검증 세션은 ② 7 이라고 적었다. 그러나 그 분포(3+4+7+3+2+0 = 19)는 멈춤 18(= 100 − 정상 82)과 합이 맞지 않는다.
   - ② 6 은 다음과 같다: CToken.seizeInternal, ConsiderationInternal._transfer, TokenVault._sendETHOrWETH, RewardsManager.rescueTokens, SpaceMonkey.transferToAddressETH, Staking.unstake.
   - b10 의 ② 6 에서 ArthPoolRouter 가 정상으로 빠지고 CToken 이 ⑦ 에서 들어와 6 그대로다.
   - ② 의 하위 원인: ETH 송금 4(ConsiderationInternal, TokenVault, SpaceMonkey, Staking.unstake), 케이스 ⊤ 칸에 하네스 기본값 2(RewardsManager balanceOf, CToken seizeAllowed).
5. 비교:
   - b10 대비: 멈춤 → 정상 1(ArthPoolRouter), 꼴 바뀜 1(CToken).
   - b9 대비: 멈춤 → 정상 5, 정상 → 멈춤 0, 꼴 바뀜 2.
6. 이것이 생성기 d2-b.10·하네스 고정 판(case_v2 bded6a525043)의 파일럿 기준선이다: 정상 82, ①a 3, ①b 4, ② 6, ③ 3, ④ 2.
7. 다음: 구현 세션의 남은 ①a·①b 7 함수 분석과 사용자 판단이 나올 때까지 anvil 실행을 보류한다. 문서 작업은 한다.
8. 상태: 검증 요청(4 의 차이 확인).

## B-2026-12-13-173 — 검증 회신 기록: B-172 통과(② 6 확정)

1. 검증 세션이 B-172 의 지적이 맞다고 확인했다.
   - 검증 세션 집계는 ArthPoolRouter(② → 정상)를 빼지 않고 CToken(⑦ → ②)만 더해 7 이 되었다.
   - 그 합은 멈춤 18 과 맞지 않았다.
2. 파일럿 기준선(생성기 d2-b.10, 하네스 case_v2 bded6a525043)은 다음과 같다.
   - 정상 82.
   - ①a 3, ①b 4, ② 6, ③ 3, ④ 2, ⑦ 0.
   - ② 6 의 하위 원인은 ETH 송금 4, 케이스 ⊤ 기본값 2 다.
   - 기록 파일은 labels_b10h_final 81b348a87537, summary 1844c65d56f9 다.
3. 검증 세션이 사용자께 바로잡아 보고한다.
4. 다음: 구현 세션의 ①a·①b 7 함수 분석과 사용자 판단을 기다린다. 그때까지 anvil 은 보류한다.
5. 상태: 기록 항목.

## B-2026-12-14-01 — 사용자 결정 기록(z3 단계 결함만 고치고 자료흐름은 한계), b11 준비

1. 검증 세션 전달. 사용자 결정 원문은 "응 그렇게 고치고 자료흐름은 한계로 두자" 다.
   - 고치는 것: z3 단계 결함 3 종, 별칭 시점 결함, 이름 있는 반환 변수.
   - 한계로 두는 것: 일반 자료흐름 확장.
2. 구현 세션이 생성기 d2-b.11 과 파일럿 Dataset/cases_b11 을 만든다. 검증 세션이 검증·커밋한 뒤 b11 을 돌린다.
   - 하네스는 고정 판(case_v2 bded6a525043)이다.
   - 비교 기준은 b10h_ga100 이다.
   - 판정 이어 쓰기: --carry runlogs/B-2026-12-13-170/labels_b10h_final.json --carry-run b10h_ga100.
3. 합격 기준: b10h 정상 82 가운데 새 멈춤 0.
   - ①a·①b(지금 7)의 전후 수와 깊이 변화도 b10 과 같은 형식으로 보고한다(compare_runs, stop_causes 판정 교환, depth_shift).
4. 시작 알림까지 anvil 은 보류한다. 문서 작업은 괜찮다.
5. 한계 서술(산술 암묵 검사의 자료흐름 52 % 위쪽·경로 37 %·불가 3 %)은 구현 세션이 DECISIONS 에 기록한 뒤 EXPERIMENT_PLAN 으로 옮긴다.
   - 지금 DECISIONS 에는 27-55(d2-b.10 z3 단계)·27-56(unimplemented_call)까지 있고, 이 한계 항목은 아직 없다.
   - 기록되면 옮긴다.
6. 계획 명령:
   - 실행(harness 폴더): `run_exec_v2.py --first 100 --cases ../../Dataset/cases_b11 --ctor-deps ../../reviews/evidence/ctor_deps_pilot.json --no-perturb --out b11_ga100`
   - 비교: `compare_runs.py b11_ga100 b10h_ga100`
   - 증거: `stop_causes.py --run b11_ga100 --evidence --carry …/labels_b10h_final.json --carry-run b10h_ga100`
   - 깊이: `depth_shift.py b11_ga100 <b11 classes> b10h_ga100 …/b10h_classes/classes.jsonl`
7. 상태: 기록 항목.

## B-2026-12-14-02 — 파일럿 100 기준 실행 b11_ga100 시작(d2-b.11)

1. 검증 세션 시작 알림:
   - 구현 세션 I-110(d2-b.11) 검증을 통과했고, 커밋은 385eb0fdf717 "261214 0039 push" 다. 구현 세션은 동결 중이다.
   - b10 대비 값이 바뀐 함수는 넷이다: GovernorBravo.propose, PrimitiveEngine.allocate, VotingEscrow.withdraw, Consideration.fulfillAdvancedOrder.
2. 시작 전 확인:
   - HEAD 385eb0f.
   - cases_b11 manifest 47b0049b4da9…(알림과 같음), d2-b.11, 100 케이스, case_id 집합이 cases_b10 과 같다.
   - 하네스는 고정 판이다: case_v2 bded6a525043, exec_record bdc656238324, run_exec_v2 c0999846a88a, common 50096fa4d71f.
   - b11 이름의 이전 결과는 없고, anvil·forge 는 0 이다.
3. 명령(harness 폴더, 백그라운드): `run_exec_v2.py --first 100 --cases ../../Dataset/cases_b11 --ctor-deps ../../reviews/evidence/ctor_deps_pilot.json --no-perturb --out b11_ga100`
4. 보고 순서(B-2026-12-14-01 6):
   - compare_runs 대 b10h(합격 기준, 입력이 같은 96 함수의 동일 여부).
   - stop_causes 판정 교환.
   - depth_shift.
   - ①a+①b 전후(b10h 7).
5. 상태: 기록 항목(실행 중).

## B-2026-12-14-03 — b11_ga100 결과, 합격 기준, 손 판정 대상 2 건(판정 해시만)

1. 실행: exit 0, done 378.4 s.
   - 출력: results/exec/b11_ga100.jsonl 72e9fff8c293(100 행), .meta.json 0df25c98ec2f, .log da601a45e188.
   - 끝난 뒤 anvil·forge 는 0 이다.
2. 분포:
   - b11: normal 84, revert 13, panic 0x11 3, H 실패 0.
   - b10h: normal 82, revert 14, 0x11 4.
3. 비교: `compare_runs.py b11_ga100 b10h_ga100`. 출력은 runlogs/B-2026-12-14-03/compare_b11_b10h.json(eae561275bd9)이다.
   - 합격 기준: b10h 정상 82 가운데 새 멈춤 0. 통과.
   - 멈춤 → 정상 2: GovernorBravoDelegate.propose(revert), VotingEscrow.withdraw(panic 0x11).
   - 케이스 입력이 같은 96 함수는 모두 exit 꼴·path_sig 가 같다.
   - 입력이 바뀐 함수는 4 개로, 알림과 같다.
     - Consideration.fulfillAdvancedOrder: endTime 이 1700000001 로 바뀌었다.
     - GovernorBravoDelegate.propose: latestProposalIds·proposals[1] 의 칸 15 개가 바뀌었다.
     - PrimitiveEngine.allocate: maturity 가 1700000000 으로 바뀌었다.
     - VotingEscrow.withdraw: _totalSupply 가 바뀌었다.
4. 입력이 바뀐 4 함수의 결과:
   - GovernorBravoDelegate.propose: revert(199 줄 state() 머리 require) → normal.
   - VotingEscrow.withdraw: panic 0x11 → normal.
   - Consideration.fulfillAdvancedOrder: 시각 검사(ConsiderationInternalView 90 줄)를 통과한 뒤, 더 깊은 ConsiderationInternal 794 줄 `revert PartialFillsNotEnabledForOrder()` 에서 멈춘다(새 꼴).
   - PrimitiveEngine.allocate: 시각 검사(298 줄)를 통과한 뒤, 더 깊은 305 줄 `revert ZeroLiquidityError()` 에서 멈춘다(새 꼴).
5. stop_causes(f87a50415173):
   - 멈춤 16 = 자동 2(0x11 → ①b: History.find, LockingVault.withdraw) + 증거 14.
   - 증거: runlogs/B-2026-12-14-03/b11_evidence/evidence.json(7522095bea8d), --carry labels_b10h_final.json --carry-run b10h_ga100.
   - n 14, carried 12(입력 바뀜 0), n_to_judge 2(새 꼴 2: Consideration.fulfillAdvancedOrder, PrimitiveEngine.allocate).
6. baseline 판정 파일(2 건): runlogs/B-2026-12-14-03/baseline_labels_b11_new.json, sha256 4dd8b0b1842e4c6a404292f11305733c365acc02c6d7eebf47d94238175ff1fc. 분류와 ①a+①b 전후는 공개·대조 뒤에 적는다.
7. 상태: 검증 요청(1–5). 판정 해시를 교환한다.

## B-2026-12-14-04 — b11 판정 대조 2/2 일치, b11 최종 분포, depth_shift

1. 판정 대조:
   - 검증 세션 판정 파일 reviews/evidence/verify/stop_causes_b11/verify_labels_b11_new.json 의 sha256 은 fc6188e1980d9ef8… 로, 받은 값과 같다.
   - 두 건 모두 ①a 로 같다(Consideration.fulfillAdvancedOrder, PrimitiveEngine.allocate).
2. 최종 판정 파일: runlogs/B-2026-12-14-03/labels_b11_final.json(87e2de94a599), 14 건. 이어 쓴 12 건 + 새 판정 2 건이다.
   - 스크립트 make_labels_b11_final.py(6c80eb6ad5d1)로 만들었다.
   - 첫 판은 b10h 스크립트를 sed 로 바꿔 만들었는데, 머리말의 출력 이름과 sources.new 문자열에 옛 값(e95f94d8…)이 남았다. 그래서 고쳐 다시 만들었다. 첫 판 출력(612d16a9ad85)은 덮어썼다.
3. 최종 집계: `stop_causes.py --run b11_ga100 --base b10h_ga100 b9_ga100 --labels labels_b11_final.json`. 출력은 runlogs/B-2026-12-14-03/b11_classes/ 다(summary.json b77b5cedab39, classes.jsonl f0f6a48a0e54).
   - 정상 84, 멈춤 16(자동 2 + 판정 14).
   - 분류: ①a 2, ①b 3, ② 6, ③ 3, ④ 2, ⑤–⑦ 0. 검증 세션 집계와 같다.
   - ①a 2: Consideration PartialFills, PrimitiveEngine ZeroLiquidity. 둘 다 시각 검사를 통과해 더 깊이 간 자리다.
   - ①b 3: History.find, LockingVault.withdraw(0x11 자동), StakingRewardsDualV2.setRewardRates.
   - ①a+①b 는 b10h 7 → b11 5 다.
   - b10h 대비: 멈춤 → 정상 2, 정상 → 멈춤 0, 꼴 바뀜 2. b9 대비: 멈춤 → 정상 7, 정상 → 멈춤 0, 꼴 바뀜 4.
4. depth_shift: `depth_shift.py b11_ga100 b11_classes/classes.jsonl b10h_ga100 ../B-2026-12-13-170/b10h_classes/classes.jsonl depth_b11_vs_b10h.json`. 출력은 4384f883f95f 다.
   - from_①_to_normal 2:
     - GovernorBravoDelegate.propose: n_steps 2758 → 5656, 문장 11 → 42.
     - VotingEscrow.withdraw: n_steps 237 → 239,941, 문장 9 → 67. withdraw 뒤 _checkpoint 루프를 다 돈다.
   - still_① 2(꼴은 바뀌고 더 깊음):
     - Consideration.fulfillAdvancedOrder: 6810 → 6886, 문장 12 → 17.
     - PrimitiveEngine.allocate: 586 → 906, 문장 9 → 13.
   - 나머지는 깊이가 같다.
5. 상태: 검증 요청(3·4).

## B-2026-12-14-05 — sweep_v2 시작(d2-b.11, 커밋 385eb0f), gen_sweep 에 커밋 일치 확인·z3_ast 해시·z3 판 추가, 메모리 기록

1. 근거: 검증 세션 회신(B-2026-12-14-03). 사용자 승인 순서는 "b11 통과 → 전체 재실행" 이다. 검증 세션이 다음을 요청했다.
   - 커밋 385eb0f 의 생성기·엔진이 지금 작업 트리와 같은지 시작 전에 확인하고 meta 에 남긴다.
   - 보고에 (가)–(사)를 넣는다.
2. 시작 전 확인:
   - HEAD 385eb0fdf717….
   - `git diff --stat 385eb0f -- Parser Analyzer Interpreter Domain Utils Dependencies engine_api.py engine_server.py evaluation/Dataset/*.py evaluation/baselines/sweep` 결과는 비어 있다. 같은 경로에 미추적 파일도 없다.
   - sealed/sweep_v2 는 없었고, anvil·forge 는 0 이었다.
3. gen_sweep.py 9da31e3fd67d → 591d6736e048(LF 267). 사본은 runlogs/B-2026-12-14-05/before/ 에 있다.
   - (a) GEN_FILES 에 z3_ast.py 를 더했다.
     - 3d40026(sweep_v1) 이후 생성기에 새로 생긴 파일(d2-b.10 z3 단계)이 meta 의 generator_files_sha256 에 빠질 뻔했다.
     - git diff --name-status 3d40026 385eb0f 로 생성기·엔진 쪽 바뀐 파일을 확인했다: Interpreter/Engine.py, engine_api.py, ast_conds.py, base_point.py, gen_cases.py, make_cases.py 는 고쳐졌고, z3_ast.py 는 새로 생겼다. 엔진 쪽은 deps 지문 확인이 덮는다.
   - (b) _git_check(commit) 을 더했다.
     - --commit 이 HEAD 가 아니면 멈춘다.
     - ENGINE_PATHS(Parser·Analyzer·Interpreter·Domain·Utils·Dependencies·engine_api.py)와 생성기 파일에 커밋되지 않은 변경(추적·미추적)이 있으면 멈춘다.
     - meta.git = {head, paths_checked, dirty: []} 로 남긴다.
   - (c) meta.z3 = z3.get_version_string()(venv python)을 남긴다.
   - 시험:
     - _git_check(385eb0f…) 는 통과하고 head 를 돌려준다.
     - _git_check("9a4e537af742") 는 "HEAD 와 다르다" 로 멈춘다.
     - z3 판은 "5.5.0" 으로 나온다.
4. 명령(baselines 폴더, 백그라운드): `gen_sweep.py run --defs sealed/sweep_defs_v1.txt --out sealed/sweep_v2 --commit 385eb0fdf717d87c3d4aad3fc29c692d389bb578 --func-timeout 1200 --target-timeout 1800`. 감싸개 로그는 sealed/sweep_v2.wrapper.log 다.
5. 메모리 기록(보고 (바)): runlogs/B-2026-12-14-05/mem_sampler.py.
   - psutil 이 없어 ctypes GlobalMemoryStatusEx(시스템 사용량)와 tasklist 의 python.exe 작업 집합 합을 15 초마다 mem_sweep_v2.jsonl 에 쓴다.
   - 끝나면 STOP 파일로 멈춘다. 가벼운 기록기이고 엔진은 쓰지 않는다.
   - 시작 전 기준선: 시스템 사용 약 9.45 GB / 15.75 GB(이미 다른 프로그램이 쓰는 양), python 1 개 0.016 GB.
   - 한계: python.exe 합에는 다른 세션의 python 이 섞일 수 있다. 구현 세션은 동결 중이다.
6. 상태: 기록 항목(실행 중).

## B-2026-12-14-06 — 검증 회신 기록(B-04·05 통과) + GEN_FILES 밖 생성기 import 폐포 파일 4 개 기록

1. 검증 회신:
   - B-04 의 b11 최종과 깊이, B-05 의 gen_sweep 591d6736e048 diff 를 통과했다.
   - 지적: z3_ast.py 가 `import z3_plan as ZP` 를 쓰므로 z3_plan.py 도 생성기 파일이다. 실행은 멈추지 않는다. LOG 와 sweep 보고에 해시를 적고, 다음 판에서 GEN_FILES 에 더한다.
2. 이 세션의 확인: GEN_FILES 7 개에서 시작해 evaluation/Dataset 안 모듈의 import 폐포를 AST 로 따라갔다. GEN_FILES 밖 파일은 z3_plan.py 하나가 아니라 넷이다.
   - z3_plan.py: z3_ast.py 와 make_cases.py 가 import 한다.
   - compile_survey.py: f0_measure.py 가 import 한다.
   - normalize_source.py, verify_normalize.py: compile_survey.py 를 거쳐 import 된다.
3. 네 파일의 상태. 모두 커밋 385eb0f 와 같고(`git diff --quiet 385eb0f`), 작업 트리 변경은 0 이다. gen_sweep._git_check 의 확인 대상(paths_checked)에도 들지 않았다.
   - z3_plan.py: a9269adbff2c, 마지막 커밋 ce923f2.
   - compile_survey.py: cf36bda3aa33, 0699ac7.
   - normalize_source.py: c71c242a58eb, 79fbecb.
   - verify_normalize.py: d5c6752859a3, 0699ac7.
4. 다음 판 gen_sweep 에 넣을 것(지금 실행 중이라 고치지 않는다):
   - GEN_FILES 를 손 목록 대신 import 폐포로 정한다. 최소한 위 넷은 더한다.
   - _git_check 의 확인 대상에도 같은 목록을 쓴다.
5. sweep_v2 보고에 이 네 파일의 해시와 "GEN_FILES 밖, 385eb0f 와 같음" 을 적는다.
6. 상태: 검증 요청(2·3).

## B-2026-12-14-07 — 검증 회신 기록: B-06 확인, gen_sweep 폐포 제안 동의

1. 검증 세션이 네 파일을 직접 확인했다.
   - 해시: z3_plan a9269adbff2c, compile_survey cf36bda3aa33, normalize_source c71c242a58eb, verify_normalize d5c6752859a3.
   - 모두 385eb0f 와 diff 가 없고, 작업 트리 변경은 0 이다. 이번 실행의 재현에는 문제가 없다.
2. sweep_v2 보고에는 네 해시와 "GEN_FILES 밖, 385eb0f 와 같음" 을 적는다.
3. 다음 판 gen_sweep 에서 GEN_FILES 를 import 폐포로 정하고, _git_check 에도 같은 목록을 쓴다.
   - ENGINE_PATHS 는 지금처럼 디렉터리 단위로 둔다.
   - 고치는 때는 sweep_v2 가 끝난 뒤다.
4. 상태: 기록 항목. sweep_v2 실행 중이다.

## B-2026-12-14-08 — sweep_v2 끝남: (가)–(사) 보고와 구현 세션용 실패·표시 보고

1. 실행: 커밋 385eb0f, gen_sweep.py 591d6736e048, defs = 확인 묶음 제외 집합 2,503 함수(sha256 4a79b991a030), 함수 상한 1200 s·타깃 상한 1800 s. 시작 00:49:59, 끝 03:05:37, 벽시계 8,137.2 s(v1 6,603.2 s), 종료 코드 0. 생성기 판 gen_cases d2-a.17·base_point d2-b.11, deps 엔진 지문 105a0027f912(415 타깃), z3 5.5.0, Python 3.10.11. meta.git: head 385eb0f, dirty 0.
2. 산출물(봉인 안, 해시만): manifest.json a4e64dd6b263, _validate/rows.jsonl 8b58ca41211c, _validate/cases.jsonl 8ebc66ca667b, sweep_v2.log 741d34c09ff4, sweep_v2.meta.json cc83d9d6043c, sweep_v2.wrapper.log a3020d2708fa, compare_v1_v2.json 267877430569, sweep_v2_analysis.json 4542c8df9ff0.
   - 집계 스크립트: runlogs/B-2026-12-14-08/analyze_sweep_v2.py d85631c41498(봉인 폴더를 읽고 집계와 실패·변화 목록만 낸다).
3. GEN_FILES 밖 생성기 import 폐포 파일 4 개(B-06·07). 넷 모두 385eb0f 와 같다(git hash-object = 커밋 blob, 작업 트리 변경 0).
   - z3_plan.py a9269adbff2c, compile_survey.py cf36bda3aa33, normalize_source.py c71c242a58eb, verify_normalize.py d5c6752859a3.
   - normalize_source.py 만 작업 파일 sha256(c71c242a58eb)과 `git show` 출력 sha256(f43c8fce7a83)이 다르다. 작업 파일은 CRLF, 커밋 blob 은 LF 라서다(autocrlf). blob id 는 9f2d761c82da 로 같다.
4. (가) sweep_v1 대비 변화.
   - stage 2,503 ok, functions_without_case 0, 케이스 2,503(B0), invalid 0 은 같다.
   - completeness: full 1,388 → 1,350, partial 662 → 703, unsupported 453 → 450. 바뀐 함수는 46 이다.
     - full → partial 42: 모두 새 빈칸 코드 unimplemented_call(tool)이 붙은 것이다(39 은 z3 kept, 3 은 z3 changed).
     - unsupported(engine_error) → full 3: v1 의 엔진 오류 3 함수(ArthLendingAMO·ArthPoolInvestorForV2 showAllocations, Controller.removeStableCoin)가 이제 돈다.
     - partial → full 1: RewardsManager 6666:1265:0. v1 의 engine_rejected 빈칸(missing_dependency, sushiPools 인덱스)이 없어졌다.
   - unsupported_reason: engine_error 3 → 0. yul 275·library_storage_param 104·eth_transfer 71 은 같다.
   - engine_check: ok 2,269 → 2,255, yul_unsupported 231 → 248, engine_error 3 → 0. 바뀐 함수는 22 이다.
     - ok → yul_unsupported 18. 17 은 z3 가 기준점을 옮긴 함수다. 실행이 더 깊이 가서 inline assembly(mload 13, mstore 2, create2 1, `.slot` 1, 함수 타입 Yul 대입 1)에 닿았다. 나머지 1(ConsiderationPure 24080:441:6)은 z3 kept 이고 원인은 보지 않았다.
     - yul_unsupported → ok 1(MigratableFarmBSC 16476:323:7, z3 changed), engine_error → ok 3.
   - unfilled_by: tool 2,244 → 2,369(+125), generator 697 → 697, unknown 0. 빈칸 코드 증감은 unimplemented_call 0 → 132, engine_rejected 11 → 6, ireturn_varying_args 173 → 171 이고 나머지는 같다.
   - 케이스 내용: compare 의 content_changed 는 2,503 이다. 새 칸(base_point.z3·array_index·enum_cast)과 판 문자열 때문이다. 이 네 칸과 criterion_b 의 z3_changed·type_tautology 를 빼고 다시 세면 906 이 바뀌었다.
     - 330 은 z3 가 값을 바꾼 함수다.
     - 576 은 그 밖이다. 주로 base_point.unmatched_why(481)·unmatched(393)·centers(314)다. not_direct 가 줄어든 꼴이 많다(예: not_direct 1 → 없음 46). d2-b.6–b.10 의 기준점 변경 결과로 보이나, 판별로 나눠 보지는 않았다.
5. (나) z3.
   - status: kept 2,158, changed 326, partial 17, unknown 2(둘 다 StakingRewards, unknown_reason rlimit).
   - 값을 바꾼 함수 330(changed 326 + partial 4), 바꾼 칸 502. 부드러운 제약 6,213 중 만족 6,147, z3 호출 6,925.
   - 기준 B 의 z3_changed: 68 함수, 79 칸(행 79).
   - unsat: 17 함수, 34 항목(partial 17 과 같은 함수). 산술 `/` 0 나눔과 require·assert 가 섞여 있다(예: BSB_Staking* 4 함수).
   - 번역 못 한 검사(untranslated): 1,195 함수, 4,630 자리. 사유 상위는 path_unresolved 1,400, not_slot 1,152, branchy_call 900, local_no_init 632, local_written 465, call 403, written_before 347 이다(한 자리에 사유가 여럿일 수 있다).
6. (다) 산술 암묵 검사(z3_ast.soft_list 의 arith 집계, 같은 자리·같은 뜻은 하나).
   - total 9,760(1,538 함수). unresolved 5,624(57.6 %, 1,075 함수), signed 722(7.4 %). 두 값은 겹치지 않는다(signed 는 번역 전에 따로 뺀다). 번역된 것은 3,414(35.0 %)다.
7. (라) unimplemented_call 빈칸: 79 함수, 132 칸, 13 타깃. v1 은 0 이다(새 코드).
8. (마) 상한·오류·기준 B·겹침.
   - generation_cap 케이스 0, at_or_over_limit 0(1200 s 에 닿은 함수 없음), engine_error 0.
   - criterion_b: checked 1,154, violations 0(v1 3). type_tautology 2 는 따로 센다(F-24·27-52): ConfiguratorLogic 1362:2119:13·PoolConfigurator 10067:706:23, 둘 다 uint8 `<= 255`. v1 의 나머지 위반 UniswapV2ERC20 2227:306:0 은 이제 위반이 없다.
   - 기준점 겹침(base_conflicts): 55 함수 123 → 89 함수 171. 종류는 kept/wanted 164, array_index_out_of_range 5, enum_cast_out_of_range 2, unsatisfiable 0(v1 5)이다. 새로 생긴 함수 36(이 중 z3 changed 7), 없어진 함수 2(UniswapV2Pair), 44 타깃.
   - z3 unsat 은 위 5 의 17 함수다.
9. 시간(rows.jsonl time_s, 2,503 함수).
   - analyze 합 4,164.4 → 4,007.6 s, structure 52.5 → 51.4 s.
   - z3 단계(새): p50 0.013, p90 0.032, p99 0.297, 최대 18.954, 합 94.9 s. build 합 4.2 → 101.2 s 는 z3 를 포함한 값이다.
   - evaluate: p50 0.072 → 0.073, p90 0.432 → 0.502, p99 8.253 → 11.784, 최대 267.932 → 267.059, 합 1,908.9 → 3,502.5 s. 60 s 초과 7 → 19 함수이고 모두 VotingEscrow.sol 10·ve.sol 9 다. 파일럿 b11 에서 VotingEscrow 가 더 깊이 실행된 것(B-04)과 같은 방향이다.
10. (바) 메모리(runlogs/B-2026-12-14-05/mem_sweep_v2.jsonl 945806f18a14, 538 표본, 00:49:55–03:05:40).
    - 시스템 사용 최대 10.115 / 15.749 GB(01:27:50), 중앙값 9.486 GB. 시작 전 기준선은 약 9.45 GB 였다. 가장 적은 여유는 5.634 GB 다.
    - python.exe 작업 집합 합 최대 0.285 GB(7 개). 작업 집합만 재므로 commit 크기는 아니다.
    - 기록기는 STOP 파일로 멈췄다(종료 코드 0).
11. (사) 구현 세션용 보고(봉인 밖): runlogs/B-2026-12-14-08/sweep_v2_report/.
    - report.json c51462c18d47(`gen_sweep.py report` 출력): failed_rows 0, flagged_cases 89, slow 19. flagged 89 는 모두 base_conflicts > 0 이다. engine_error·criterion_b 위반·invalid 는 0 이다.
    - supplement.json ded1cd752b12(make_impl_supplement.py f12ec491e41b): z3 partial·unknown 19, engine_check 변화 22, completeness 변화 46, type_tautology 2, unimplemented_call 79 함수 목록. 실패·표시·변화 목록만 넣었고 성공 목록은 없다.
    - 케이스 사본 167 개(report 89 + 보충 78).
12. 판단:
    - 실행 결손(stage·상한·무효·엔진 오류)은 없다. v1 의 엔진 오류 3 과 기준 B 위반 3 은 해소됐다(위반 2 는 type_tautology 로 분류).
    - full 이 38 줄었다. 대부분 unimplemented_call 이 새로 빈칸으로 잡힌 것이다. 이 함수들이 v1 에서 full 이었던 것은 빈칸을 놓친 쪽이라고 보지만, 확인은 구현 세션 범위다.
    - z3 이후 실행이 깊어져 yul_unsupported 가 17 늘었다. 기준점 개선이 unsupported 로 이어지는 꼴이라 보고할 때 함께 적어야 한다.
    - 산술 암묵 검사의 65.0 %(unresolved + signed 6,346)가 z3 에 들어가지 못한다. 한계 서술(DECISIONS 기록 후 EXPERIMENT_PLAN 반영 예정)에 쓸 수치다.
13. 다음: 검증 통과 뒤 보고 폴더를 구현 세션에 넘긴다(검증 세션 경유). 그사이 gen_sweep 의 GEN_FILES import 폐포 수정(B-07 3)을 한다.
14. 상태: 검증 요청.

## B-2026-12-14-09 — gen_sweep: 생성기 파일 목록을 import 폐포로 정함(B-06·07 후속), 폐포에서 Dataset 밖 파일 4 개를 더 찾음

1. 근거: B-06 4, B-07 3(검증 세션 동의). sweep_v2 가 끝난 뒤 고친다.
2. gen_sweep.py 591d6736e048 → 43244a9c5e69(LF 320, +59 −6 줄). 사본은 runlogs/B-2026-12-14-09/before/ 에 있다.
   - (a) `_gen_closure()` 를 더했다. GEN_FILES 7 개를 뿌리로 두고, import 문(함수 안 import 포함)을 AST 로 따라간다. 이름은 MODULE_DIRS 에서 찾는다. MODULE_DIRS 는 생성기 모듈이 sys.path 에 넣는 네 곳(Dataset, 저장소 뿌리, temp, evaluation/DAppSCAN)이다.
     - `.py` 하나로 풀리면 폐포에 넣고 다시 따라간다.
     - 폴더로 풀리면 ENGINE_PATHS 안이어야 한다. 밖이면 멈춘다.
     - 둘 이상으로 풀리면 멈춘다. 상대 import 도 멈춘다. 어디에도 없으면 표준·외부 라이브러리로 본다.
     - 하위 프로세스는 모두 자기 파일(`__file__ --worker`)을 다시 부른다(gen_cases 460, make_cases 1573, f0_measure 405 행). 그래서 import 폐포가 실행 코드 전체다.
   - (b) `_git_check(commit, closure)`: 확인 대상은 ENGINE_PATHS 에 폐포 파일을 더한 것이다(겹침 제외, 22 경로). git 이 추적하지 않는 경로(ignore 된 파일 포함)가 있으면 멈춘다. git status 는 ignore 된 파일을 보이지 않기 때문이다.
   - (c) meta 에 `generator_closure_sha256`(저장소 상대 경로 → sha256)을 더했다. 기존 `generator_files_sha256`(뿌리 7 개)는 v1·v2 meta 와 이어 보려고 그대로 둔다.
3. 지금 폐포는 16 파일이다. 모두 git hash-object 가 385eb0f 의 blob 과 같다. sweep_v2 의 재현성은 그대로다.
   - 뿌리 7: gen_cases, make_cases, base_point, ast_conds, storage_paths, f0_measure, z3_ast.
   - B-06 의 4: z3_plan, compile_survey, normalize_source, verify_normalize.
   - 새로 찾은 Dataset 밖 4. B-06 의 폐포는 Dataset 안만 따라가서 이것들을 놓쳤다.
     - solc_gate.py 85b258e31a6e(저장소 뿌리 폴더): gen_cases 647 행이 import 한다.
     - evaluation/DAppSCAN/select_targets.py d4a3ddc9280b: compile_survey 가 import 한다.
     - temp/test_nav_symmetry.py 357df545dcc9: f0_measure.nav_facts 가 import 한다. 생성 경로에서 실제로 부르는지는 보지 않았고, 정적 폐포라 넣었다.
     - incremental.py 2531c5078581(저장소 뿌리 폴더): engine_api.update 경로가 import 한다. ENGINE_PATHS·엔진 지문(ENGINE_DIRS)에 들지 않는 엔진 쪽 파일이다.
   - engine_api.py 478134933731 은 ENGINE_PATHS 에 이미 있다.
4. 시험(엔진을 쓰지 않음):
   - 실제 저장소: 폐포 16 파일, `_git_check(385eb0f…)` 통과(22 경로, dirty 0), 다른 커밋이면 "HEAD 와 다르다" 로 멈춘다.
   - 합성 폴더(scratchpad, 저장소 밖) 네 경우:
     - 같은 이름 둘 → "여러 곳으로 풀린다" 로 멈춤.
     - ENGINE_PATHS 밖 패키지 → 멈춤.
     - 상대 import → 멈춤.
     - 함수 안 import 와 폴더 사이 사슬 → 따라감.
5. 판단: incremental.py 가 엔진 지문 밖에 있다는 점은 deps 빌드 지문(Dependencies/registry.ENGINE_DIRS)의 문제다. baseline 은 고치지 않고 기록한다. 생성 실행에는 영향이 없어 보이나(update 경로) 확인하지 않았다. 구현 세션에 알릴지는 검증 세션 판단에 맡긴다.
6. 상태: 검증 요청.

## B-2026-12-14-10 — 검증 회신 기록: B-08 통과(보정 2), B-09 통과, 다음은 조정 묶음 tuning_v1b

1. 회신 기록: VERIFY_B-2026-12-14-08.md, VERIFY_B-2026-12-14-09.md. 커밋 7224406 "261214 0319 push" 에 B-03·05·08·09 runlogs 와 gen_sweep 43244a9c5e69 가 들어갔다.
2. B-08 은 통과했다.
   - 봉인 케이스를 다시 세어 해시와 (가)–(바) 수치가 맞았다.
   - 파일럿 cases_b11 100 함수가 sweep_v2 의 같은 함수와 값·빈칸·판정·z3 까지 같다.
   - 보고 폴더 사본 167 개는 원본과 바이트가 같다. 구현 세션에 그대로 넘긴다.
3. B-08 보정(이 항목으로 B-08 의 해당 줄을 바로잡는다):
   - (1) B-08 8 의 criterion_b "checked 1,154" 는 비교 수다. 함수로는 673 이다(v1 527).
   - (2) B-08 4 의 ok → yul_unsupported 18 중 z3 kept 1(ConsiderationPure 24080:441:6, _getHashByExecutionIndex)은 원인이 배열 index = 0 규칙(27-54)이다. executionIndex 가 70 → 0 이 되었다. 그래서 18 은 z3 17 + 배열 index 규칙 1 이다. 한계 서술에 "기준점 개선 → unsupported 증가" 를 쓸 때도 이 구성으로 적는다.
4. 검증 보충(기록):
   - engine_rejected −5: 다섯 칸 모두 이제 값이 채워져 엔진이 받았다.
   - ireturn_varying_args −2(ArthPool.mint1t1ARTH): 괄호로 감싼 SafeMath 호출을 외부 반환으로 잘못 잡던 칸이 I-102 엔진 수정으로 없어진 것으로 보인다. 어느 쪽도 칸을 버린 것이 아니다.
5. B-09 는 통과했다.
   - 검증 세션이 다른 방식으로 구한 폐포도 같은 16 파일, 22 경로였다.
   - incremental.py 는 EngineSession.update 에서만 쓰인다. deps 지문 밖에 있는 것은 설계와 맞으므로 구현 세션에 요청하지 않는다.
   - 참고: 지문의 실제 빈틈은 build_deps 가 쓰는 normalize_source·verify_normalize 다. 마지막 커밋이 2026-11-13 이라 지금 영향은 없다. 실험 중에는 기록만 한다.
6. 다음(검증 세션 조율): 조정 묶음 tuning_v1b(150 함수)를 실행한다.
   - 동결: 생성기 d2-b.11(385eb0f), 하네스 case_v2 bded6a525043. 구현 세션은 묶음이 끝날 때까지 생성기·엔진을 바꾸지 않는다.
   - 케이스는 sweep_v2 것을 쓰거나 새로 만들 수 있다. 어느 쪽인지는 실행 항목에 적는다.
   - 끝나면 멈춤 원인 분류(독립 판정: 근거 먼저, 해시 약속 뒤 공개)와 새 결함 종류 수를 보고한다. 멈춤 규칙은 연속 3 묶음에서 새 결함 종류 0 이다.
7. 상태: 기록 항목.

## B-2026-12-14-11 — 조정 묶음 tuning_v1b 준비: 실행 도구에 --sample 추가, 케이스 새로 생성(시작)

1. 근거: B-10 6(검증 세션 조율).
2. run_exec_v2.py c0999846a88a → (해시는 실행 항목에 적는다; CRLF 210, +10 −2 줄). 사본은 runlogs/B-2026-12-14-11/before/ 에 있다.
   - 이전에는 함수 목록이 Dataset/pilot_sample.json 으로 고정되어 있어 조정 묶음을 돌릴 수 없었다.
   - `--sample <json>` 을 더했다. "functions" 는 definition_id 문자열 목록이거나 {definition_id} 목록이다. 같은 id 가 두 번 있으면 멈춘다.
   - meta.sample = {file, sha256, n} 이다. 기본값(파일럿)은 동작이 그대로이고, meta 에 sample 칸만 늘었다.
   - case_v2 bded6a525043 은 그대로다(동결). harness_version 의 run_exec_v2 해시는 바뀐다.
3. 함수 목록: tuning/tuning_v1b.json 7372f1a6fa8c 의 functions 150 개. gen_cases 의 --defs 용으로 tuning/tuning_v1b.defs.txt 1f6e4f02e41a(LF, 한 줄에 하나)를 썼다.
4. 케이스: sweep_v2 사본 대신 새로 만든다.
   - 이유: 봉인 폴더를 하네스 입력으로 쓰지 않는다. 결과 meta 에 봉인 경로가 남지 않게 한다. 새로 만든 150 개를 sweep_v2 와 내용 해시로 대조하면 결정성도 한 번 더 확인된다.
   - 시작 전 확인(gen_sweep 함수 사용):
     - HEAD 7224406. 폐포 16 파일 + 엔진 경로 22 의 dirty 는 0 이다. 385eb0f..7224406 사이에 엔진·생성기·하네스 diff 는 없다.
     - deps 지문 105a0027f912(415 타깃), z3 5.5.0, anvil·forge 0 이다.
   - 명령(저장소 뿌리): `gen_cases.py --boundary --defs evaluation/baselines/tuning/tuning_v1b.defs.txt --out evaluation/baselines/tuning/cases_tuning_v1b --commit 7224406… --timeout 1800`.
     - env: PYTHONIOENCODING=utf-8, IQDEBUG_SOLC_DIR=evaluation/solc, IQDEBUG_GEN_FUNC_TIMEOUT=1200. sweep_v2 와 같다.
     - 로그는 tuning/cases_tuning_v1b.gen.log 다.
     - engine_commit 은 gen_cases 가 git HEAD 로 정하므로 7224406 이 된다. 내용 해시 대조에서는 generator 칸을 뺀다.
5. 다음:
   - 생성이 끝나면 sweep_v2 와 대조한다.
   - 그다음 `run_exec_v2.py --sample tuning/tuning_v1b.json --cases tuning/cases_tuning_v1b --first 150 --no-perturb --out t1b` 를 돌린다.
   - 이어서 stop_causes 로 근거를 만들고, carry 는 b11 최종 라벨로 한다.
6. 상태: 기록 항목(생성 중).

## B-2026-12-14-12 — tuning_v1b 케이스 생성 끝남(sweep_v2 와 내용 같음), 실행 t1b 시작

1. 생성: 종료 코드 0. manifest 90d5c3895a22, gen.log 5375a12ae51c.
   - summary: d2-b.11, engine_commit 7224406. 150 함수 모두 stage ok, 케이스 150, invalid 0, 상한 0, functions_without_case 0.
   - completeness: full 81, partial 44, unsupported 25(yul 11, eth_transfer 7, library_storage_param 7). engine_check: ok 141, yul_unsupported 9.
2. 대조: definition_id 집합은 defs 파일과 같다. sweep_v2 의 같은 150 함수와 내용 해시(generator·generation_cap·engine_check.first 제외)가 모두 같다(다름 0). engine_check.first 도 다름 0 이다.
3. 실행: harness 폴더에서 `run_exec_v2.py --sample ../tuning/tuning_v1b.json --cases ../tuning/cases_tuning_v1b --first 150 --no-perturb --out t1b`(백그라운드). 로그는 results/exec/t1b.log 다.
   - 하네스 판: case_v2 bded6a525043(동결), run_exec_v2 551b76eb9e10(B-11 의 --sample), exec_record bdc656238324, common 50096fa4d71f.
   - 시작 전 anvil·forge 는 0 이었다.
4. 상태: 기록 항목(실행 중).

## B-2026-12-14-13 — t1b(조정 묶음 1) 실행 결과, 하네스 실패 8, 손 판정 대상 27(판정 해시만), 새 결함 후보(하네스 실패 쪽)

1. 실행: python 종료 코드 0, done 468.4 s, 150 행. 끝난 뒤 anvil·forge 는 0 이다. 백그라운드 작업이 exit 1 로 보인 것은 마지막 `tasklist | grep -c` 가 0 건이라서다.
   - 출력(harness/results/exec): t1b.jsonl ffe91171395c, t1b.meta.json 5efbbbc97965, t1b.log 76264bf489cd, t1b.plans/.
2. 분포(150): normal 114, revert 27, panic 0x11 1, H 실패 8.
   - 케이스 completeness: full 81, partial 44, unsupported 25.
   - revert 의 cause: target 13, target_on_env_value 14. panic 0x11 은 cause target 이라 자동 ①b 다.
3. H 실패 8(자동 ⑦):
   - (가) H3 unimplemented_reached 5: CToken.liquidateBorrowInternal(getCashPrior), Rewards.getTotalSupplyReward(getPoolInfo), Rewards.claimAMPT(getPoolInfo), WrappedPosition.withdraw(_withdraw), WrappedPosition.getSharesToUnderlying(_underlying). 아는 종류다(B-170 하네스 stub 이후의 정해진 결과).
   - (나) H2 cg2_return_layout(return_types_differ) 2: AaveProtocolDataProvider.getReserveData, PoolConfigurator.updateAToken, 둘 다 selector 35ea6a75. 처음 나온 종류다.
     - 원인: case_v2.return_word_index 는 빌드 AST 전체에서 functionSelector 가 같은 FunctionDefinition 을 모두 모은다. 그런데 IPool.getReserveData(address)(struct ReserveData 반환)와 IPoolDataProvider.getReserveData(address)(uint 여럿 반환)가 같은 selector 다(work/<tid>/src/interfaces 두 파일에서 확인). 그래서 반환 꼴이 달라 멈춘다.
     - 호출 지점의 수신자 타입(참조 선언)으로 골라야 한다. 하네스 코드 수정이 필요하다.
   - (다) H1 harness_compile 1: ConsiderationInternal._prepareBasicFulfillmentFromCalldata(internal, struct BasicOrderParameters calldata 파라미터). 처음 나온 종류다.
     - 원인: 하네스 감싸개 `__H` 가 인자를 memory 로 받아 calldata 파라미터에 넘겨 solc 9553("memory → calldata 암묵 변환 불가")이 난다.
     - internal 대상의 calldata 파라미터를 감싸개에서 calldata 로 받게 해야 한다. 하네스 코드 수정이 필요하다. 케이스는 unsupported(yul) 다.
   - (라) 생성기 쪽 후보 1(위 (가) 안): Rewards.getTotalSupplyReward 는 케이스가 full, 빈칸 0 인데 실행이 미구현 getPoolInfo 에 닿았다.
     - 경로는 getTotalSupplyReward → `this.getSupplyReward(...)`(외부 self 호출) → getNewSupplyIndex → `(vars.totalSupply, ) = getPoolInfo(pool)` 이다.
     - 같은 타깃의 claimAMPT 는 getPoolInfo 를 unimplemented_call 빈칸으로 잡는다. `this.f()` 를 거친 미구현 호출을 빈칸으로 잡지 못해 completeness 가 full 로 남은 것으로 보인다. 원인 확인은 구현 세션 범위다.
4. stop_causes(f87a50415173) `--evidence`, carry 없음(조정 묶음 함수는 파일럿과 겹치지 않는다).
   - 증거: runlogs/B-2026-12-14-13/t1b_evidence/evidence.json 9356c7afa728. n 27, carried 0, n_to_judge 27, 원문 못 찾음 0.
5. baseline 판정 파일(27 건): runlogs/B-2026-12-14-13/baseline_labels_t1b.json, sha256 602605ccf075268a49d310858ea667bb0a198bbfcc7da96db12a13d504773065.
   - 만든 스크립트는 make_baseline_labels_t1b.py 483c07911749 이다(판정이 들어 있으므로 공개 전에는 보지 않는다).
   - 분류 분포와, 멈춤 판정에서 나온 생성기 쪽 결함 후보는 공개·대조 뒤에 적는다.
6. 새 결함 종류(27-45 (다): 생성기·엔진·하네스 코드 변경이 필요한 지적, 기록된 한계 제외). 판정은 검증 세션이 한다.
   - baseline 후보는 지금까지 하네스 2((나)·(다))와 생성기 1((라))이다.
   - 하네스 2 가 결함으로 정해지면 이 묶음은 연속 횟수에 들지 않는다. 고칠 때 하네스 판이 바뀐다.
7. 상태: 검증 요청(1–4·6). 판정 해시를 교환한다.

## B-2026-12-14-14 — t1b 판정 공개·대조 24/27, 최종 분포, 판정에서 나온 생성기 쪽 결함 후보

1. 교환: 검증 판정 evidence/verify/stop_causes_t1b/verify_labels_t1b.json sha256 707b4fb561cf963a80e6c6ebc8bce03e7ee5f7ecc6a2ef4e033f3d5de6cae3b1(받은 해시와 같다). baseline 602605ccf075…(B-13 5)은 바뀌지 않았다.
2. 대조: 27 건 중 24 건이 일치했다. 다른 3 건은 모두 baseline 이 고쳐 검증 판정을 따른다.
   - #2 AccessControl.revokeRole: baseline ①a → ⑧. 필요한 칸 `_roles[getRoleAdmin(role)].members[_msgSender()]` 가 빈칸(call_index)이다.
   - #15 Keep3rV2OracleFactory.quote: baseline ② → ⑧. 수신자 칸 feeds[_pair] 가 빈칸(local_index)이다. mock 반환이 아니라 저장 칸이 비어 0 주소를 부른 것이다.
   - #21 PrismProxy.acceptProxyImplementation: baseline ①a → ⑧. 칸이 Yul `.slot` 포인터 뒤에 있어 케이스에 없다.
   - 기준(검증 판정 파일 rules): 케이스가 채운 외부 반환 칸은 케이스 입력으로 본다. 비어 있어 mock 기본 반환이 정한 경우만 ② 다. 케이스 빈칸(표현 못 하는 칸 포함) 때문에 멈춘 것은 ⑧ 이다.
   - baseline 은 #1 AMPTChild.deposit(dynamic_bytes 빈칸)을 같은 이유로 ⑧ 로 두었으면서 #2·#21 은 검사 꼴로 ①a 를 골랐다. 이는 baseline 자신의 기준이 어긋난 것이다. 검증 기준이 더 일관적이다.
3. 제안: 위 기준("케이스 빈칸 때문에 멈춤 → ⑧, 빈 외부 반환을 mock 기본값이 정함 → ②, 케이스가 채운 외부 반환은 입력")은 stop_causes.py 분류표 머리말에 글로 없다. 다음 묶음 전에 분류표(EXPERIMENT_PLAN 0.8 또는 도구 머리말)에 적자고 제안한다. 어디에 적을지는 검증 세션이 정한다. 도구 머리말을 바꾸면 도구 해시가 바뀐다.
4. 최종 판정: runlogs/B-2026-12-14-13/labels_t1b_final.json 95d09cbdbd69(make_labels_t1b_final.py 7c916279e5e5). 일치 24 는 baseline 판정, 다른 3 은 검증 판정이고, 칸 src 에 출처를 적었다.
5. 집계(`stop_causes.py --run t1b --labels labels_t1b_final.json`, t1b_classes/summary.json 99802cc0cdc4, classes.jsonl d82441307854):
   - 150 함수: normal 114, 멈춤 36.
   - ①a 6, ①b 1(자동), ② 10, ③ 1, ④ 2, ⑤ 1, ⑦ 8(자동), ⑧ 7. 손 판정 27, 자동 9.
   - ⑧ 7 의 구성:
     - 케이스 빈칸 4: #1 dynamic_bytes, #2 call_index, #15 local_index, #21 Yul 포인터.
     - 기준점을 잡지 않은 단일 입력 검사 3: #4, #19, #22(아래 6).
6. 판정에서 나온 생성기 쪽 결함 후보(baseline 견해, 판정은 검증 세션). 네 건 모두 기준점(centers)이 비어 있다.
   - #4 Borrowable.closeCreditLineInternal: modifier onlyIfActive → internal _isActive 의 `require(creditLines[loanId].isClosed == false)`. 케이스는 isClosed = true 다.
   - #19 PrimitiveFactory.deploy: `if (riskyDecimals > 18 || riskyDecimals < 6) revert`. riskyDecimals 는 케이스 외부 반환 칸(decimals() 40)이다. `||` 로 묶인 revert 조건이다.
   - #22 SpaceMonkey.approve: private _approve 의 `require(!_isBlacklisted[_msgSender()])`. 케이스는 _isBlacklisted[sender] = true 다.
   - #23 StakefishServicesContract.depositOnBehalfOf(⑤): `require(_state == State.PreDeposit)`. 케이스는 _state = NotInitialized 다.
   - B-13 3 (라) 의 Rewards.getTotalSupplyReward(this. 를 거친 미구현 호출이 빈칸으로 잡히지 않음)와 B-13 3 의 하네스 2 종도 후보에 들어간다.
7. 상태: 검증 요청(2·4–6). 새 결함 종류 판정과 B-10–12 검증 회신을 기다린다.

## B-2026-12-14-15 — 검증 회신 기록: B-10–14 통과, t1b 연속 횟수 0, 다음 일

1. 커밋 6f78b17 "261214 0354 push" 에 B-11·13 runlogs, t1b 요약·판정 파일, DECISIONS 가 들어갔다. tuning/cases_*/ 는 다시 만들면 같으므로 ignore 되었고, gen.log·defs 는 추적한다.
2. 검증 확인 내용:
   - run_exec_v2 diff 는 --sample·중복 검사·meta.sample 뿐이다.
   - 케이스 150 은 generator 블록만 빼면 sweep_v2 와 다름 0 이다.
   - t1b 분포는 직접 다시 세어 같다. labels_t1b_final 은 검증 판정과 27/27 같다.
3. 판정 기준 문서화: stop_causes.py 머리말 분류표 아래에 "판정 기준 보충" (가)–(다)를 적는다. EXPERIMENT_PLAN 0.8-4 에는 그곳을 가리키는 한 줄만 둔다. TOOL_VERSION 은 그대로 둔다.
4. 새 결함 종류 판정(27-45 (다)):
   - 결함으로 확정: 하네스 H-a(return_word_index 가 AST 전체에서 selector 로 선언을 모음), H-b(감싸개의 struct calldata 파라미터), 생성기 Rewards(this. 경로 미구현 빈칸 누락 → completeness 오판).
   - 원인 확인을 구현 세션에 맡김: SpaceMonkey(_msgSender() 키), Borrowable(동적 배열 원소 필드), Stakefish(enum 같음).
   - 결함으로 세지 않음: PrimitiveFactory.deploy(튜플 지역 대입)는 27-58(일반 자료흐름 한계, 사용자 결정) 범위다.
   - 결론: t1b 의 연속 횟수는 0 이다.
5. 다음 일:
   - (1) 문서화와 하네스 H-a·H-b 수정.
   - (2) 하네스 회귀: 파일럿 b11 100 을 --no-perturb 로 다시 돌려 compare_runs 로 b11 과 비교해 바뀐 함수 0 을 확인한다. t1b 의 H-a·H-b 3 함수도 다시 돌린다. 시간을 재지 않으므로 구현 세션 엔진 작업과 겹쳐도 된다. anvil 실행은 한 번에 하나다.
   - (3) 구현 세션 d2-b.12 와 새 하네스가 모두 끝나면 t1b 를 다시 생성·실행한다(수정 확인용, 묶음 수에 안 듦). 그 뒤 tuning_v2 를 뽑는다. 뽑는 명세는 생성 전에 검증 요청으로 보낸다(모집단 = 앞 모집단 − tuning_v1b, 시드 이름, 모양 채우기, 같은 타깃 2 함수 제한).
6. 상태: 기록 항목.

## B-2026-12-14-16 — 판정 기준 문서화, 하네스 H-a·H-b 수정, t1b 3 함수 재실행, 파일럿 회귀 시작

1. 사본: runlogs/B-2026-12-14-16/before/ 에 stop_causes.py f87a50415173, case_v2.py bded6a525043, EXPERIMENT_PLAN.md 4e1f7c5a6655 를 두었다.
2. stop_causes.py f87a50415173 → 030c6c91b565(CRLF 424). 머리말 분류표 아래에 "판정 기준 보충" (가)–(다)를 검증 문안대로 넣었다. 코드는 그대로이고 TOOL_VERSION 도 그대로다.
3. EXPERIMENT_PLAN.md 4e1f7c5a6655 → 68f954338fd6(LF). 0.8-4 끝에 stop_causes.py 머리말을 가리키는 한 줄을 넣었다.
4. case_v2.py bded6a525043 → 9040f2f4d13e(CRLF 1520, +13 줄 −1 줄).
   - (H-a) return_word_index: 후보 FunctionDefinition 을, 외부 호출 지점(MemberAccess)의 referencedDeclaration 이 가리키는 것으로 줄인다. 가리키는 것이 하나도 없으면 줄이지 않는다. 그 경우에도 반환 꼴이 갈리면 전처럼 return_types_differ 로 멈춘다.
   - (H-b) harness_for: 대상 파라미터의 storageLocation 이 calldata 면 감싸개 `__exposed` 도 calldata 로 받는다. 예전에는 _type_text 가 늘 memory 로 받았다.
5. t1b H 실패 3 함수 재실행: `run_exec_v2.py --sample ../tuning/tuning_v1b.json --cases ../tuning/cases_tuning_v1b --first 150 --no-perturb --only runlogs/B-2026-12-14-16/only_t1b_hfail.txt --out t1b_hfix3`. exit 0, 17.7 s.
   - ConsiderationInternal._prepareBasicFulfillmentFromCalldata(H-b): H1 통과 → revert @ConsiderationPure.sol:1397(cause target). H 단계 모두 ok.
   - PoolConfigurator.updateAToken(H-a): H 단계 모두 ok → normal.
   - AaveProtocolDataProvider.getReserveData(H-a): 반환 꼴 단계는 넘었다. 그다음 H2 cg2_receiver_ambiguous(same_selector_rows_differ)로 멈춘다.
     - 원인: 케이스의 totalSupply() 행 셋(aToken·stableDebt·variableDebt, 값 10·20·30)이 모두 receiver_address null 이다. 수신자는 `IERC20Detailed(reserve.aTokenAddress)` 이고 reserve 는 IPool().getReserveData() 반환 struct 다. 그 필드 값은 케이스에 a4·a5·a6 으로 있다.
     - 하네스는 실행 중 같은 selector 의 놓지 않은 행끼리 값이 다르면 어느 주소가 어느 행인지 모르므로 멈춘다(기존 규칙, F-21 계열).
     - 수신자 주소 풀기(27-37)가 외부 반환 struct 필드를 거친 수신자를 풀지 못한 것으로 보인다. 하네스 결함이 아니라 생성기 쪽 후보다. 판정은 검증 세션이 한다.
   - 산출물: results/exec/t1b_hfix3.jsonl 7d5b85a8e37d, .meta.json b7d2cd3b2033, only 목록 runlogs/B-2026-12-14-16/only_t1b_hfail.txt d390dc04e589.
6. 파일럿 회귀: harness 폴더에서 `run_exec_v2.py --first 100 --cases ../../Dataset/cases_b11 --ctor-deps ../../reviews/evidence/ctor_deps_pilot.json --no-perturb --out b11h2_ga100`(b11_ga100 과 같은 인자, 하네스만 다름)을 백그라운드로 시작했다. 끝나면 compare_runs 로 b11_ga100 과 비교한다.
7. 상태: 검증 요청(2–5). 회귀 결과는 다음 항목에 적는다.

## B-2026-12-14-17 — 하네스 회귀: 파일럿 b11 100 을 새 하네스(case_v2 9040f2f4d13e)로, b11_ga100 과 바뀐 함수 0

1. 실행(B-16 6): exit 0, done 351.3 s, 100 행. 끝난 뒤 anvil·forge 는 0 이다.
   - 출력: results/exec/b11h2_ga100.jsonl 6559dade0761, .meta.json c8555b5c7706, .log 4c0763bb077e.
2. 비교 `compare_runs.py b11h2_ga100 b11_ga100`(runlogs/B-2026-12-13-155/compare_runs.py 0f96e0b39d45), 출력 runlogs/B-2026-12-14-16/compare_b11h2_b11.json 702d9c1d2533:
   - (ㄱ) 정상 → 멈춤 0, 통과. flip 0, only_in_one 0.
   - 분포는 양쪽 모두 normal 84, revert 13, panic 0x11 3 이다.
   - 입력이 같은 100 함수 모두 exit 꼴·path_sig 가 같다(mismatch 0).
3. 추가 대조(인라인): H 단계 ok·reason, exit kind·panic_code·error_string·revert_location.id, path_sig, depth.distinct 를 묶어 100 함수 모두 같다(diff 0).
4. 판단: H-a·H-b 수정은 파일럿 100 에 영향이 없다. 파일럿에는 같은 selector 의 다른 반환 꼴도, internal 대상의 calldata 파라미터도 없었다는 뜻이기도 하다. 회귀 범위는 그만큼이다.
5. 상태: 검증 요청(B-15–17). B-16 5 의 AaveProtocolDataProvider 잔여(수신자 주소 빈칸 → cg2_receiver_ambiguous)를 생성기 쪽 후보로 판정해 달라고 요청한다.

## B-2026-12-14-18 — tuning_v2 뽑기 명세(생성 전 검증 요청)

1. 근거: B-15 5 (3). 뽑기는 명세 검증이 끝난 뒤에 한다. 목록은 아직 만들지 않았다.
2. 명세:
   - 이름 tuning_v2(--n 2, tag 없음). 시드 = int(sha256("IQDebug tuning_v2")[:8], 16). 모양별 Random(f"{seed}:{shape}"), 나머지 Random(f"{seed}:rest") 다(v1b 와 같은 규칙).
   - 모집단 = sealed/sweep_defs_v1.txt − 파일럿 100(Dataset/pilot_sample.json) − tuning_v1b 150(--exclude tuning/tuning_v1b.json 7372f1a6fa8c) − exclude_confirm 76(--exclude-defs sealed/exclude_confirm.txt a4d17e8a55b8). 확인 묶음 목록은 열지 않는다. 제외 뒤 후보 수는 봉인 파일에만 남긴다.
   - 크기 150. 같은 타깃(survey tid)은 묶음 안 최대 2 함수다.
   - 모양 표지는 survey v3(full_survey_v3.jsonl 4010e89fab2b)다.
3. 모양 채우기 — 정할 것이 하나 있다.
   - draw_tuning.py(c778c457c599)는 덮음을 "파일럿 + 이번 묶음 안" 으로만 센다. 이전 튜닝 묶음은 모집단에서 빼기만 하고 덮음에 넣지 않는다.
   - 27-45 (나)의 "그때까지 덮음 3 미만인 모양" 을 이전 묶음까지 센 것으로 읽으면, survey v3 의 52 표지 모두 파일럿 + tuning_v1b 덮음이 3 이상이다(v1b 가 채운 7 모양: A12·A15·A28·A34·A35·A36·B7 포함). 그러면 모양 채움 0, 무작위 150 이 된다.
   - 파일럿만 세는 지금 코드대로면 위 7 모양을 다시 3 까지 채운다(묶음마다 같은 소수 모양을 되풀이한다).
   - baseline 제안: 앞쪽(이전 튜닝 묶음도 덮음에 센다)이다. 이를 위해 draw_tuning.py 에 덮음 = 파일럿 + --exclude 묶음 + 이번 묶음으로 바꾸는 작은 수정이 필요하다. 출력 칸 pilot_covered 옆에 prior_batches_covered 를 둔다. 수정 전 before 사본을 두고, v1b 를 같은 인자로 다시 돌려 같은 목록이 나오는지 회귀를 확인한다(v1b 는 이전 묶음이 없으므로 같아야 한다).
   - --shapes 는 지금처럼 v1b 의 7 모양을 넘긴다. 덮음이 이미 3 이상이면 need 0 으로 기록만 남는다.
4. 생성·실행 순서: 구현 세션 d2-b.12 와 새 하네스(case_v2 9040f2f4d13e)가 정해진 뒤 진행한다. 먼저 t1b 를 다시 생성·실행하고(수정 확인용, 묶음 수에 안 듦), 그다음 tuning_v2 를 생성 → 실행 → 독립 판정한다.
5. 상태: 검증 요청(명세 2·3 의 선택).

## B-2026-12-14-19 — 검증 회신 기록(B-15–17 통과, B-18 동의·조건), H-a 한계, draw_tuning --prior-batch, v1b 회귀, tuning_v2 뽑음

1. 검증 회신:
   - B-15–17 통과. 해시와 diff 가 맞다. 회귀는 b11 과 b11h2 의 100 행을 H·exit·error_string·revert 자리·path_sig·depth·n_steps 로 묶어 비교해 다름 0 이다. t1b_hfix3 에서 두 함수가 풀린 것도 확인했다.
   - AaveProtocolDataProvider 잔여는 생성기 결함(새 종류)으로 판정됐다. 27-37 의 수신자 풀기가 외부 반환값을 거친 수신자(getPool() 반환 a3, getReserveData() struct 필드 a4·a5·a6)를 다루지 않는다. 구현 세션 d2-b.12 범위에 넣는다. 하네스 규칙은 그대로 둔다.
2. H-a 의 한계(검증 지적, 기록): case_v2.return_word_index 의 `called` 는 이 행의 호출 지점이 아니라 빌드 전체의 MemberAccess 가 가리키는 선언 모음이다.
   - 같은 selector 의 두 선언이 모두 어디선가 호출되면 여전히 return_types_differ 로 멈춘다. 틀린 선언을 조용히 고르지는 않지만, 호출 지점별로 고르지 않는 거친 거름이다. 지금은 이대로 둔다.
3. B-18 명세 동의. 조건이 하나 있다: 덮음에는 파일럿과 앞 튜닝 묶음만 센다. exclude_confirm 76 은 빼기만 하고 세지 않는다. 덮음용 인자는 --exclude 와 따로 둔다.
4. draw_tuning.py c778c457c599 → 8983baa5960b(CRLF 145). 사본은 runlogs/B-2026-12-14-19/before/ 에 있다.
   - `--prior-batch <json…>` 을 더했다. 그 functions 를 모집단에서 빼고, 모양마다 prior_batches_covered 로 덮음에 센다. need = max(0, 3 − pilot − prior − 이번 묶음 안)이고, final_cover 에도 더한다.
   - 출력에는 prior_batches_covered = {파일: {sha256, n}} 와 rules.population·rules.cover 문구를 남긴다. --prior-batch 가 없으면 이 칸들을 두지 않는다. 그래서 v1b 출력이 바이트 단위로 그대로다.
   - --exclude·--exclude-defs 는 빼기만 하고 덮음에 세지 않는다.
5. v1b 회귀: v1b 와 같은 인자(--n 1, 7 모양, --exclude-defs exclude_confirm)에 꼬리만 b_regr 로 바꿔 다시 뽑았다.
   - functions 목록이 같다. name 칸만 빼면 JSON 전체가 같다. name 문자열만 바꾸면 바이트도 7372f1a6fa8c 와 같다. 봉인 파일도 같다.
   - 회귀 사본은 runlogs/B-2026-12-14-19/tuning_v1b_regr.json bc12158d97f2 로 옮겼다. 봉인 쪽 회귀 파일은 대조 뒤 지웠다.
6. tuning_v2: `draw_tuning.py --n 2 --size 150 --shapes A12_yul_env_global A15_crypto_precision A28_memory_copy_key A34_try_catch A35_new_contract A36_this_call B7_external_library --prior-batch tuning/tuning_v1b.json --exclude-defs sealed/exclude_confirm.txt`.
   - tuning/tuning_v2.json 880625fac3e7(sha256 880625fac3e7ae7ba90603945edb9ee6fb8aa5010749488bf90e1d9849a66833), sealed/tuning_v2.sealed.json b8c31b7d46c9(봉인, 제외 뒤 후보 수).
   - seed 274619309 = int(sha256("IQDebug tuning_v2")[:8], 16). 모양 채움 0, 무작위 150 이다. 7 모양 모두 파일럿 + v1b 덮음이 3 이상이다(최종 덮음 A12 4, A15 12, A28 4, A34 7, A35 7, A36 3, B7 6).
   - 점검: 150 함수. v1b·파일럿·exclude_confirm 과 겹침 0, 모두 sweep_defs_v1 안, 같은 타깃 최대 2 다.
7. 다음: 생성은 d2-b.12 검증과 t1b 재확인 뒤에 한다.
8. 상태: 검증 요청(4–6).

## B-2026-12-14-20 — 검증 회신 기록: B-19 통과, 생성 대기

1. 해시가 맞다: draw_tuning 8983baa5960b(before c778c457c599), tuning_v2.json 880625fac3e7, sealed/tuning_v2.sealed.json b8c31b7d46c9, v1b 회귀 사본 bc12158d97f2.
2. diff 는 조건대로다. --exclude·--exclude-defs 는 덮음에 들지 않는다.
3. 검증 세션의 직접 점검:
   - seed 274619309 가 맞다. 150 함수에 중복이 없다.
   - 파일럿·v1b·exclude_confirm·확인 묶음 150 과 겹침 0 이다. sweep_defs_v1 밖 0 이다.
   - 같은 타깃 파일은 최대 2 함수(119 타깃)다. 7 모양은 need 0 이다.
4. 다음: d2-b.12 검증과 t1b 재확인 뒤에 tuning_v2 를 생성한다. 그때까지 대기한다.
5. 상태: 기록 항목.

## B-2026-12-14-21 — d2-b.13 시작 신호 기록, t1b 다시 생성 시작

1. 검증 세션 신호: 생성기 d2-b.13 이 확정·커밋되었다(1ec7c9f, DECISIONS 27-61, VERIFY_I-2026-12-14-116·117·118).
   - 사용자 결정 A 원문(검증 세션 전달): "A: 빈 저장 칸을 0으로 보고 맞춤 (Recommended)".
   - 순서: t1b 다시 생성·실행(수정 확인용, 묶음 수에 들지 않음) → tuning_v2 생성·실행(첫 셈 묶음).
2. 시작 전 확인(gen_sweep 함수 사용):
   - HEAD 1ec7c9f. 생성기 폐포 16 파일 + 엔진 경로 22 의 dirty 는 0 이다. 폐포에 z3_plan.py 가 들어 있다.
   - 7224406..1ec7c9f 사이 엔진 경로(Parser·Analyzer·Interpreter·Domain·Utils·Dependencies·engine_api.py) diff 는 없다. 생성기 쪽은 ast_conds·base_point·make_cases·z3_ast 가 바뀌었다.
   - deps 지문 105a0027f912(415 타깃), z3 5.5.0, base_point VERSION d2-b.13, anvil·forge 0 이다.
   - 하네스: case_v2 9040f2f4d13e, run_exec_v2 551b76eb9e10, exec_record bdc656238324, common 50096fa4d71f, stop_causes 030c6c91b565.
3. defs: tuning/tuning_v1b.defs.txt 1f6e4f02e41a 를 그대로 쓴다. 구현 세션의 runlogs/I-2026-12-14-116/defs_t1b.txt(d3eadd116fef)와 줄 순서·끝 문자만 다르고 집합은 같다(150).
4. 명령(저장소 뿌리): `gen_cases.py --boundary --defs evaluation/baselines/tuning/tuning_v1b.defs.txt --out evaluation/baselines/tuning/cases_tuning_v1b_b13 --commit 1ec7c9fb8a12f757dac55387062b3bfdcc64b415 --timeout 1800`.
   - env: PYTHONIOENCODING=utf-8, IQDEBUG_SOLC_DIR=evaluation/solc, IQDEBUG_GEN_FUNC_TIMEOUT=1200. t1b 첫 생성과 같다.
   - 로그는 tuning/cases_tuning_v1b_b13.gen.log 다. 옛 cases_tuning_v1b 는 그대로 둔다.
5. 다음: 끝나면 generator 블록을 빼고 runlogs/I-2026-12-14-116/cases_t1b_b13(manifest bd29bd05d651)과 대조한다. 다르면 실행 전에 검증 세션에 알린다.
6. 상태: 기록 항목(생성 중).

## B-2026-12-14-22 — t1b d2-b.13 생성 끝남(구현 세션 케이스와 내용 같음), 실행 t1b_b13 시작

1. 생성(B-21 4): 종료 코드 0. 출력 tuning/cases_tuning_v1b_b13(manifest e203d5021e18), 로그 cases_tuning_v1b_b13.gen.log 2312e9e74a19.
   - 요약: 150 함수 stage ok 150, 케이스 150, invalid 0, engine_check ok 141·yul_unsupported 9, completeness full 80·partial 45·unsupported 25, 상한 도달 0.
2. 구현 세션 케이스와 대조: `gen_sweep.py compare --prev runlogs/I-2026-12-14-116/cases_t1b_b13 --cur tuning/cases_tuning_v1b_b13` → runlogs/B-2026-12-14-22/compare_gen_vs_impl.json 696d6125c4ad.
   - added·removed·content_changed·completeness·unfilled·validity·cap·engine_check·engine_check_first 모두 0 이다(내용 해시는 generator·generation_cap·engine_check.first 를 뺀다).
   - manifest 는 summary 의 scope(defs 파일 이름)·generated·engine_commit·evaluate_time_s 만 다르다. 그래서 manifest 해시가 bd29bd05d651 과 다르다.
3. 옛 t1b 케이스(d2-b.11)와 대조: compare_gen_b11_b13.json bfb799691cd4.
   - content_changed 150 은 base_point.version 문자열(d2-b.11 → d2-b.13)이 모든 케이스에 들어 있어서다. 입력 값 바뀜은 실행 뒤 함수별 대조(stop_causes.inputs_changed)로 따로 본다.
   - 판정이 바뀐 함수는 1 개다: Rewards.getTotalSupplyReward 가 full → partial 이고, 빈칸 3 개(getBlockNumber()·getPoolInfo()·getSupplierBalance(), unimplemented_call, tool)가 새로 생겼다. d2-b.12 에서 고친 `this.` 경로 빈칸 누락이다.
4. 실행: harness 폴더에서 `run_exec_v2.py --sample ../tuning/tuning_v1b.json --cases ../tuning/cases_tuning_v1b_b13 --first 150 --no-perturb --out t1b_b13`(백그라운드). 하네스 case_v2 9040f2f4d13e, run_exec_v2 551b76eb9e10. 시작 전 anvil·forge 0 이다.
5. 대조 준비: runlogs/B-2026-12-14-22/compare_t1b_b13.py e240e128fe83.
   - 옛 기준은 t1b 에 t1b_hfix3 3 행을 덮어쓴 것이다.
   - 함수마다 케이스 입력 바뀜, 케이스 기록(completeness·unsupported·unfilled) 바뀜, 상태(H 실패 이유 또는 exit 꼴), exit_shape, path_sig, depth, n_steps 를 비교한다.
6. 다음 생성용 목록: tuning/tuning_v2.defs.txt 4f00bb1826c9(LF, 150 줄, tuning_v2.json 880625fac3e7 의 functions 순서).
7. 상태: 기록 항목(실행 중).

## B-2026-12-14-23 — t1b_b13 실행·함수별 대조, stop_causes 입력 비교 결함 수정, 27-58 한계 문구 옮김

1. 실행(B-22 4): exit 0, done 519.1 s, 150 행. 끝난 뒤 anvil·forge 0 이다.
   - 출력: results/exec/t1b_b13.jsonl 2fc5827d673f, .meta.json 4f94667847dd, .log acc5f044d433. meta: generator d2-b.13, manifest e203d5021e18, harness case_v2 9040f2f4d13e·run_exec_v2 551b76eb9e10, perturb false.
   - 분포: 새 = normal 119, revert 24, panic 0x11 1, H3 unimplemented_reached 6. 옛(t1b + t1b_hfix3 3 행) = normal 115, revert 28, panic 0x11 1, H3 unimplemented_reached 5, H2 cg2_receiver_ambiguous 1.
2. 대조 중 찾은 결함(하네스 측정 도구): stop_causes.case_inputs_flat 이 state 의 동적 배열 길이 줄(`{"path", "length"}`)과 externals 의 `call.receiver_address` 를 비교에 넣지 않았다.
   - 그래서 AaveProtocolDataProvider.getReserveData(수신자 주소 a3·a4·a5·a6 만 바뀜)가 "입력 같음, 실행 다름"으로 나왔다. 길이 줄은 이번 t1b 케이스에 21 줄 있다.
   - 고침: stop_causes.py 030c6c91b565 → c7ece1d8f1bb(CRLF 430). 사본은 runlogs/B-2026-12-14-23/before/stop_causes.py 이다.
     - length 가 있는 state 줄은 `state.<path>.length` 로 넣는다. value 가 있거나 length 가 없는 줄은 예전처럼 `state.<path>` 로 넣는다.
     - externals 마다 `external.<slot>.receiver_address` 를 더한다.
     - TOOL_VERSION stop-causes-3 → stop-causes-4. 다른 곳은 그대로다.
   - 지난 이어쓰기에 대한 영향: 옛·새 정의로 b10↔b9, b10h↔b10, b11↔b10h, b9↔b5_ga100c 의 100 함수씩을 다시 비교했다. "입력 같음"이 "입력 다름"으로 바뀌는 함수는 넷 모두 0 이다. 그래서 지난 판정 이어쓰기는 바뀌지 않는다. t1b↔t1b_b13 에서는 AaveProtocolDataProvider 1 함수만 바뀐다.
3. 함수별 대조: `compare_t1b_b13.py t1b_b13 …`(e240e128fe83). 출력은 고치기 전 도구로 runlogs/B-2026-12-14-22/compare_t1b_b13.json 69ada82f126c, 고친 도구로 runlogs/B-2026-12-14-23/compare_t1b_b13_sc4.json 3767f3961f58 이다. 아래는 고친 도구 기준이다.
   - only_in_one 0. 입력 같음 139 함수는 모두 상태·exit 꼴·path_sig·depth·n_steps 가 같다(다름 0). 기록만 바뀐 함수 0.
   - 입력이 바뀐 함수 11:
     - (가) 실행이 같음 4.
       - AccessControl.grantRole(`_roles[..].members._inner._indexes[sender]`), CEther.borrow(`accountBorrows[sender]` 두 칸), RewardsManager.pendingRewardTokens(`poolInfo[0]` 두 칸)는 d2-b.12 칸 키 수정의 결과다. exit·path_sig·n_steps 가 같다.
       - Rewards.getTotalSupplyReward: 빈칸 3(getBlockNumber()·getPoolInfo()·getSupplierBalance(), unimplemented_call, tool)이 새로 생겨 full → partial 이다(d2-b.12 (바)). 실행은 예전과 같이 H3 unimplemented_reached(getPoolInfo)다.
     - (나) 고친 결함이 풀림 5.
       - AaveProtocolDataProvider.getReserveData: H2 cg2_receiver_ambiguous → normal. 수신자 주소가 채워졌다(d2-b.12 (사)).
       - SpaceMonkey.approve: `_isBlacklisted[sender]` 가 바뀌어 revert "You have no power here!"(옛 ⑧) → normal.
       - StakefishServicesContract.depositOnBehalfOf: `_state` 가 바뀌어 revert "Validator already created"(옛 ⑤) → normal.
       - ERC721.transferFrom: `_tokenApprovals[10]` 가 a4 → sender 로 바뀌어(d2-b.13) revert "caller is not owner nor approved"(옛 ①a) → normal.
       - Borrowable.closeCreditLineInternal: 아래 (다)의 첫 항목이다.
     - (다) 판정이 바뀜(새 멈춘 자리) 3.
       - Borrowable.closeCreditLineInternal: revert '15'(Borrower.sol 52 줄 onlyIfActive, 옛 ⑧) → H3 unimplemented_reached(redeemAsset).
         - 입력이 바뀌었다: borrower a1 → a2(creditLines[0].borrower 와 같음), creditLines[0].principal 30 → 0, isClosed 가 통과 쪽이다(d2-b.12 (마)).
         - 그래서 modifier 와 require(principal == 0) 를 지나 구현 없는 internal 함수 redeemAsset() 에 닿는다. 케이스는 이 칸을 이미 빈칸 unimplemented_call(tool)로 적었고, 하네스 stub 이 revert 한다.
         - 이 함수에서 H 실패가 새로 생겼다. 하지만 종류는 t1b 에 이미 있던 ⑦ unimplemented_reached(5 함수)와 같다. 새 H 실패 종류는 0 이다.
       - ERC721.safeTransferFrom(address,address,uint256) 과 (…,bytes): `_tokenApprovals[10]` = sender 로 승인 검사(옛 ①a)를 지난다. 그 뒤 `_checkOnERC721Received` 의 try 문(TryStatement)에서 error_string 없이 revert 하고, cause 는 target_on_env_value 다.
         - `to` = a2 는 env 기본 mock 주소다. isContract 의 extcodesize 가 빈칸(yul_world_read)이라 코드가 있다. onERC721Received 반환도 빈칸(nonview_return, tool)이라 mock 이 응답을 정한다.
         - t1b 의 ve.safeTransferFrom(②)·ERC1155PresetMinterPauser.mintBatch(②)와 같은 꼴이다. 판정 기준 보충 (나)에 따라 ② 로 본다(baseline 판단).
         - exit 꼴이 바뀌어 옛 판정은 이어 쓰지 않는다. t1b 재실행은 묶음 수에 들지 않으므로 독립 판정을 따로 열지는 검증 세션이 정해 달라.
   - 기대("새 H 실패나 다른 판정 변화 0")와 다른 점: H 실패가 1 함수에서 새로 생겼고(Borrowable, 기존 종류 ⑦), 판정이 바뀐 함수가 ERC721 safeTransferFrom 2 개다. 셋 모두 고친 입력으로 앞 검사를 지나 다음 자리(구현 없는 함수, mock 수신자)에 닿은 것이다. 하네스·생성기의 새 결함 종류는 아니라고 본다.
   - 정상 → 멈춤 0.
4. 27-58 한계 문구 옮김(검증 세션 요청): EXPERIMENT_PLAN.md 68f954338fd6 → 339d605d518a(LF). 사본은 runlogs/B-2026-12-14-23/before/EXPERIMENT_PLAN.md 이다.
   - 0.8 끝에 7 을 더했다. 내용은 27-58(z3 단계는 일반 자료흐름을 넣지 않음, sweep_v2 의 arith 합 9,760·풀리지 않음 5,624(57.6 %)·부호 있는 식 722(7.4 %)·번역 3,414(35.0 %), 까닭별 비율은 정적 분류라 논문 수치가 아님)와 27-59(미리 고정한 칸끼리의 관계, sweep_v2 3 함수)다.
   - 집계에 걸리는 뜻도 적었다: 그 검사에서 멈춘 것은 분류표대로 세고, 튜닝 묶음 멈춤 규칙의 "새 결함 종류"로 세지 않는다. 정본은 DECISIONS 라고 밝혔다.
5. 다음: 검증 세션이 정한 순서(t1b 재실행 → tuning_v2)대로 tuning_v2 생성을 바로 시작한다. 생성은 stop_causes 를 쓰지 않으므로 이 검증과 독립이다. 이 검증에서 생성기 결함이 나오면 생성을 다시 한다.
   - 명령: `gen_cases.py --boundary --defs evaluation/baselines/tuning/tuning_v2.defs.txt --out evaluation/baselines/tuning/cases_tuning_v2 --commit 1ec7c9fb8a12f757dac55387062b3bfdcc64b415 --timeout 1800`. env 는 B-21 과 같고, 로그는 tuning/cases_tuning_v2.gen.log 다.
   - 근거 파일(stop_causes --evidence)은 이 검증(stop-causes-4)이 통과한 뒤에 만든다.
6. 상태: 검증 요청(2–4).

## B-2026-12-14-24 — 검증 회신 기록(B-21–23 통과), t1b 재실행 최종 판정

1. 검증 회신(VERIFY_B-2026-12-14-23): B-21–23 통과.
   - 생성: generator·generation_cap·engine_check.first 를 빼면 150/150 같다. 분포도 보고와 같다.
   - 함수별: 검증 세션은 입력 전체(sender·value·context·params·state·externals·addresses)로 비교했다. 입력 같음 140·바뀜 10 이다. 보고의 139/11 과 다른 것은 Rewards 하나다(빈칸 행만 바뀜 — 셈 방식 차이, 실행이 같다는 결론은 같음).
   - stop-causes-4: 차이 셋(length·receiver_address·TOOL_VERSION)이 맞다. 지난 이어쓰기 영향 0, t1b 는 Aave 1 이다.
   - EXPERIMENT_PLAN 0.8-7: 원문·수치·집계 뜻이 맞다.
   - 새 멈춘 자리 셋: Borrowable 은 기존 ⑦ 이다. ERC721.safeTransferFrom ×2 는 판정 기준 보충 (나)에 따라 ② 에 동의한다. 셋 다 새 결함 종류도, 새 H 실패 종류도 아니다.
   - 독립 판정은 열지 않는다(t1b 재실행은 묶음 수 밖, 근거는 검증 세션이 직접 확인).
2. t1b 재실행 최종 판정: runlogs/B-2026-12-14-24/labels_t1b_b13_final.json b862a04b8215(만든 스크립트 make_labels_t1b_b13.py 4d894a83d2bf, stop-causes-4).
   - t1b 최종 판정(labels_t1b_final 95d09cbdbd69)에서 exit 꼴이 같은 21 건은 이어 쓴다.
   - ERC721.safeTransferFrom ×2 는 ②(baseline 판단, 검증 동의)다.
   - 빠져 있던 판정 1 건(검증 확인 필요): ConsiderationInternal._prepareBasicFulfillmentFromCalldata.
     - t1b 에서는 H1 harness_compile(⑦)이었다. H-b 수정(t1b_hfix3) 뒤 H1 을 지나 ConsiderationPure.sol 1397 줄 `revert InvalidBasicOrderParameterEncoding()` 에서 멈춘다(B-16 5). 그 새 자리의 판정을 그때 만들지 않았다.
     - 근거: 감싼 함수 _assertValidBasicOrderParameterOffsets 는 assembly 로 calldataload(0x04) == 0x20, calldataload(0x224) == 0x240, calldataload(0x244) == 0x260 + 0x40·calldataload(0x264) 를 검사한다. 원래 외부 입구 fulfillBasicOrder 의 calldata 배치를 확인하는 것이다.
     - 대상이 internal 이라 하네스 감싸개 __exposed(인자 6 개)로 부른다. 그래서 calldata 배치가 달라 검사가 거짓이 된다. 케이스는 unsupported(yul)이다.
     - baseline 판단: ⑧ 이다. 케이스가 표현하지 못하는 칸(calldata 배치)이라 판정 기준 보충 (다)에 든다. 하네스가 internal 대상을 감싸개로 부르는 데서 오는 것이라 ⑦ 로 볼 여지도 있다. 다만 H 단계가 모두 ok 라 자동 ⑦ 은 아니다.
   - 분포(150): 정상 119, ①a 3, ①b 1(panic 0x11 자동), ② 12, ③ 1, ④ 2, ⑦ 6, ⑧ 6. 멈춤 31 = revert 24 + panic 1 + H 6 이다.
   - 옛 t1b 최종(①a 6, ①b 1, ② 10, ③ 1, ④ 2, ⑤ 1, ⑦ 8, ⑧ 7)에서 달라진 것:
     - ①a −3: ERC721 셋. transferFrom 은 정상, safeTransferFrom 둘은 ② 가 되었다.
     - ⑤ −1: Stakefish 가 정상이 되었다.
     - ⑦ 8 → 6: hfix3 로 2 가 풀렸고, Aave 는 정상이 되었고, Borrowable 이 새로 ⑦ 이 되었다.
     - ⑧ 7 → 6: SpaceMonkey 는 정상, Borrowable 은 ⑦ 로 빠졌고, ConsiderationInternal 이 ⑧ 로 들었다.
3. tuning_v2 생성은 진행 중이다(B-23 5). 끝나면 stop-causes-4 로 실행하고 근거 파일을 만든다.
4. 상태: 검증 요청(2 의 ConsiderationInternal 판정 1 건).

## B-2026-12-14-25 — tuning_v2 생성 끝남, 실행 tv2 시작

1. 생성(B-23 5): 종료 코드 0. 출력 tuning/cases_tuning_v2(manifest d2d38b0ce4f9), 로그 cases_tuning_v2.gen.log 9e73ebee048b. generator d2-b.13, engine_commit 1ec7c9f.
   - 요약: 150 함수 stage ok 150, 케이스 150, invalid 0, 상한 도달 0, 케이스 없는 함수 0.
   - engine_check ok 136·yul_unsupported 14, completeness full 83·partial 40·unsupported 27(yul 15·eth_transfer 6·library_storage_param 6), 빈칸 by tool 130·generator 35.
   - evaluate 최대 100.4 s(VotingEscrow 7292:457:1), 60 s 넘는 함수 1.
2. 생성 보고: `gen_sweep.py report` → runlogs/B-2026-12-14-25/gen_report/report.json 64aef75eaf83.
   - failed_rows 0. flagged 4 는 모두 base_conflicts 다(criterion_b 위반 0, invalid 0): NFTPermit.permit 1, BSB_StakingSoftStakers.withdraw2 4, ABDKMath64x64.log_2 1, FlashLoanLogic.executeFlashLoan 2. 기준점 겹침 기록이고 sweep_v2 에서도 나오던 꼴이다. 실행 결과와 함께 본다.
3. 실행: harness 폴더에서 `run_exec_v2.py --sample ../tuning/tuning_v2.json --cases ../tuning/cases_tuning_v2 --first 150 --no-perturb --out tv2`(백그라운드). 하네스 case_v2 9040f2f4d13e, run_exec_v2 551b76eb9e10. 시작 전 anvil·forge 0 이다.
4. 다음: 끝나면 `stop_causes.py --run tv2 --evidence`(stop-causes-4)로 근거 파일을 만든다. 첫 셈 묶음이라 이어 쓸 판정은 없다(겹치는 함수 0). 그다음 검증 요청을 보낸다.
5. 상태: 기록 항목(실행 중).

## B-2026-12-14-26 — tv2(튜닝 묶음 2) 실행 결과, 하네스 실패 6(새 종류 1 — 하네스 결함), 손 판정 대상 27(판정 해시만)

1. 실행(B-25 3): python 종료 코드 0, done 503.5 s, 150 행. 끝난 뒤 anvil·forge 는 0 이다.
   - 출력(harness/results/exec): tv2.jsonl 3ad2a4f5e2e0, tv2.meta.json a0ab14b70291, tv2.log 98f4440c3f0e, tv2.plans/.
2. 분포(150): normal 111, revert 27, panic 6(0x32 2·0x11 2·0x12 2, 모두 cause target — 자동 판정), H 실패 6.
   - 케이스 completeness: full 83, partial 40, unsupported 27.
3. H 실패 6(자동 ⑦):
   - (가) H3 unimplemented_reached 5: CToken.getAccountSnapshot·CToken.exchangeRateCurrent(getCashPrior), DebtTokenBase.approveDelegation(_getUnderlyingAssetAddress), WrappedPosition.prefundedDeposit(_deposit)·_positionWithdraw(_withdraw). 아는 종류다. 케이스마다 그 칸이 빈칸 unimplemented_call(tool)이다.
   - (나) H4_observe 1(처음 나온 종류): NFTPermit.permit. 하네스 결함이다.
     - 증상: H1–H3 은 ok 이고 exit normal 인데, 대응된 문장이 0 이다(statements []). return_data 는 32 바이트 word 8 개가 모두 1 이다. env 기본 mock 의 기본 응답 꼴이다.
     - 원인: 케이스 externals 의 `IERC721Ownable(address(this)).ownerOf()` 행이 receiver_address = "self"(값 a3)다. case_v2 는 receiver_address 가 있으면 그 주소에 install_mock 을 한다(1366–1377 행). "self" 는 _addr_int 가 배포 주소로 바꾸므로 대상 __H 의 코드가 mock 코드로 덮였다(materialize.cg2_mocks = {배포 주소 0x700b…: [0x6352211e]}). 그래서 tx 가 대상 코드 대신 mock 을 실행했다.
     - 같은 꼴은 실행 중에 찾는 수신자에는 이미 막혀 있다("후보 주소에 실제 코드가 있으면 H2 실패"). 그러나 케이스가 주소를 준 행에는 그 확인이 없다. 조용히 틀린 실행을 H4 가 늦게 잡은 것이다.
     - 규모: receiver_address = "self" 행은 tuning_v2 1(이 함수), t1b 0, 파일럿 cases_b11 0, sweep_v2(확인 묶음 제외 2,503 함수) 1 함수 1 행이다. sweep_v2 의 1 도 이 함수다.
     - 소스: NFTPermit 은 abstract 이고 ownerOf 를 선언하지 않는다(ERC721 과 섞어 쓰는 mixin). 그래서 self 호출의 반환값을 케이스 값으로 줄 실제 코드가 대상 안에 없다.
4. 손 판정 근거: `stop_causes.py --run tv2 --evidence`(stop-causes-4 c7ece1d8f1bb), carry 없음(튜닝 묶음 2 는 파일럿·v1b 와 겹치지 않는다).
   - 근거 파일: runlogs/B-2026-12-14-25/tv2_evidence/evidence.json 72c625f7bc38. n 27, carried 0, n_to_judge 27, 원문 못 찾음 0.
   - 생성 보고의 base_conflicts 4 함수 가운데 FlashLoanLogic.executeFlashLoan 만 손 판정 대상이고, 나머지 셋(NFTPermit·BSB withdraw2·ABDK log_2)은 대상이 아니다(H 실패·정상·panic 자동).
5. baseline 독립 판정: runlogs/B-2026-12-14-25/baseline_labels_tv2.json sha256 c13dcb7547c932523d423a945104d0c6839ee9c8abf16045f7a8eef706251a18(만든 스크립트 make_baseline_labels_tv2.py 29612cc14054). 내용은 검증 세션 해시를 받은 뒤 공개한다. 손 판정에서 본 생성기 결함 후보도 그때 함께 낸다.
6. 하네스 결함(3 (나))의 고침 — 결정 필요:
   - (ㄱ) 명시적 실패만 넣음: 케이스가 준 수신자 주소에 코드가 있으면(대상·배포한 라이브러리) mock 을 놓지 않고 H2 실패 `cg2_receiver_has_code` 로 멈춘다. 실행 중 수신자 규칙과 같은 기준이다. NFTPermit 은 ⑦ 로 남는다.
   - (ㄴ) self 수신자를 지원함: 대상에 그 selector 가 없으면 하네스 감싸개 __H 에 그 함수(케이스 값을 돌려줌)를 더한다. 대상에 이미 있으면 실제 코드가 돌고, 케이스 값은 쓰이지 않는다. IQDebug 쪽은 그 반환을 입력 a3 으로 받으므로, 두 쪽이 같은 입력인지는 따로 정해야 한다.
   - 권고: (ㄱ)이다. 조용히 대상 코드를 덮는 것은 어느 쪽이든 고쳐야 하는 결함이고, (ㄱ)이 그 근본 원인을 막는다. (ㄴ)은 규모가 sweep_v2 에서 1 함수이고 입력 같음 정의를 새로 정해야 한다. 그래서 하지 않고 "self 수신자 = 한계"로 두는 쪽을 권한다. 한계로 두는 것은 사용자 결정이다.
7. 셈: 하네스 쪽 새 결함 종류(3 (나))가 있으므로 tv2 의 연속 수는 0 이다. 손 판정 쪽 새 결함 종류는 대조 뒤에 정한다.
8. 상태: 검증 요청(1–6). 6 은 사용자 결정 전달을 부탁한다.

## B-2026-12-14-27 — 검증 회신 기록(B-24 통과), ConsiderationInternal ⑦(사용자 결정), 판정 기준 보충 (라), 부록 A.1 한계 한 줄

1. 검증 회신(B-24): 분포·이어쓰기 통과.
   - 검증 세션이 labels_t1b_b13_final 을 따로 다시 만들었다. exit 꼴이 같은 21 건은 옛 판정과 같고, 새 꼴은 ERC721 safeTransferFrom 2 건(②)이다. 자동 규칙까지 합친 분포가 보고와 같다(LockingVault 는 자동 ①b).
   - ConsiderationInternal 판정이 빠진 것은 검증 세션도 t1b_hfix3 검증 때 놓쳤다고 했다.
2. 사용자 결정(검증 세션 전달): ConsiderationInternal._prepareBasicFulfillmentFromCalldata 는 ⑦ 이다.
   - 선택지: A ⑦(하네스 탓)로 세고 한계 기록 / B ⑧ 로 세고 한계 기록 / C 하네스가 미리 걸러 자동 ⑦.
   - 사용자 원문: "내가 보기에도 이건 하네스 실패에 가까운 것 같은데", "너가 제안한대로 하는게 맞아보이긴 하는데", "2. ok" — A.
   - 새 결함 종류로 세지 않는다(기록된 한계).
3. t1b_b13 최종 판정 다시 만듦: runlogs/B-2026-12-14-27/labels_t1b_b13_final.json b7690a9b6a3f(스크립트 make_labels_t1b_b13.py 4b8f6ecd7e94 — B-24 판 4d894a83d2bf 을 복사해 그 한 건만 바꿈).
   - 바뀐 것: 그 한 건의 class ⑧ → ⑦, why 앞에 "하네스 감싸개 호출 탓(H 단계는 통과)"을 넣고 근거 끝을 "원인은 입력이 아니라 하네스의 호출 방식이다. 판정 기준 보충 (라)"로 바꿈, src = 사용자 결정. B-24 판과 비교하면 24 건 중 그 1 건만 다르다.
   - 분포(150): 정상 119, ①a 3, ①b 1, ② 12, ③ 1, ④ 2, ⑦ 7, ⑧ 5. B-24 판 b862a04b8215 은 기록으로 남긴다(대체됨).
4. stop_causes.py 머리말 "판정 기준 보충"에 (라)를 더함: c7ece1d8f1bb → 9ff79a7c8e15(CRLF, before = runlogs/B-2026-12-14-27/before/stop_causes.py).
   - 내용: internal·private 대상을 하네스 감싸개(__exposed)로 불러서, calldata 를 직접 읽은 값(Yul calldataload·calldatacopy·calldatasize, msg.data·msg.sig)이 원래 외부 입구와 달라 멈춘 것은 H 단계가 모두 ok 여도 ⑦ 이다(손 판정). 멈춘 문장이나 그 조건이 그 읽기에 기대는 것을 실행 기록·원문으로 확인하고 why 에 적는다.
   - 머리말 문서만 바뀌고 코드는 그대로다(diff = 머리말 4 줄 추가). 그래서 TOOL_VERSION 은 stop-causes-4 그대로다((가)–(다) 때와 같은 방식). ⑦ 손 판정은 원래 CLASSES 에 있어 코드가 받는다.
5. EXPERIMENT_PLAN 부록 A.1 "공통 한계" 줄 뒤에 하네스 한계 한 줄(+ 하위 2 줄)을 더함: 339d605d518a → c78c9abf25c4(LF, before = runlogs/B-2026-12-14-27/before/EXPERIMENT_PLAN.md).
   - 내용: "internal 은 감싸개로 부르므로, 대상이 calldata 를 직접 읽으면 원래 입구와 다른 값을 본다." + 사용자 결정 원문 + 규모(검증 세션 AST 걸음: 2,653 함수 중 internal·private 1,014 의 7 함수가 자기 실행에서 calldata 를 직접 읽음, 늘 거짓이 되는 고정 위치 배치 검사는 Seaport 2 함수, 나머지 5 는 프록시 calldata 전달·메타 트랜잭션 보낸 사람 읽기).
   - 규모 수치는 검증 세션이 센 것을 옮겨 적었다. baseline 이 다시 세지는 않았다.
6. 상태: 검증 요청(3–5). tv2(B-25·26)는 검증 세션이 따로 판정하고 해시를 보낸다고 했다 — 기다린다. self 수신자 한계는 검증 세션이 사용자에게 묻는다.

## B-2026-12-14-28 — 검증 회신 기록(B-27 통과)

1. 검증 회신(B-27): 통과.
   - 판정 파일 b7690a9b6a3f: B-24 판과 ConsiderationInternal ⑧ → ⑦ 1 건만 다르고 메타(tool·run·carried_from)가 같다. 분포·why·src 문구도 확인했다.
   - stop_causes 9ff79a7c8e15: before 대비 머리말 (라) 4 줄만 더해졌고 코드는 그대로다. TOOL_VERSION 을 그대로 둔 것도 맞다.
   - EXPERIMENT_PLAN c78c9abf25c4: A.1 공통 한계 뒤 3 줄, 사용자 원문·규모가 검증 세션이 보낸 것과 같다.
2. t1b_b13 최종 판정은 runlogs/B-2026-12-14-27/labels_t1b_b13_final.json b7690a9b6a3f 로 확정한다.
3. 상태: tv2(B-25·26) 검증 세션 판정 해시와 self 수신자 결정을 기다린다.

## B-2026-12-14-29 — tv2 독립 판정 공개·대조(27 건 중 25 같음, 다름 2), 생성기 결함 후보

1. 검증 세션 판정 해시를 받았다: evidence/verify/stop_causes_tv2/verify_labels_tv2.json sha256 2c239051bc1c9d0ca8c49a3723e67520f7a3ec8c302fd4847eeed6c15cf2c85b(근거 evidence.json 72c625f7bc38, 27 건, baseline 판정은 열지 않았다고 함). 파일을 열기 전에 sha256 이 같음을 확인했다.
2. 공개: baseline 판정 runlogs/B-2026-12-14-25/baseline_labels_tv2.json sha256 c13dcb7547c932523d423a945104d0c6839ee9c8abf16045f7a8eef706251a18(B-26 에 적은 해시와 같음, 파일 그대로).
3. 대조(case 순번·함수 이름으로 맞춤, 27 건 모두 짝 있음): 같음 25, 다름 2.
   - #1 AniaLottery.lotteryDraw: baseline ③, 검증 ⑧ + 생성기 결함 후보.
     - 같은 사실: require(_checkProjectExistById(projectId)), callee 는 `if (projects[id].id > 0) return true; return false;`. 기준점이 조기 return 회피로 projects[id].id = 0 을 골라 callee 가 false → require 실패.
     - baseline 재검토: 검증 판정에 동의해 ⑧ 로 바꾼다. ③ 은 "저장값을 조합해 상태를 계산하는 함수(Governor state() 류)"인데, 이 callee 는 저장 칸 하나를 0 과 비교할 뿐이다. 그리고 생성기가 반대쪽을 능동적으로 골랐다. 그래서 "기준점이 잘못 잡은 단일 입력 검사"로 보는 것이 맞다. 27-60 (가)(참 갈래 return·거짓 갈래 revert 면 검사로 본다)와 같은 계열이다. 이번 것은 거짓 갈래가 revert 가 아니라 `return false` 이고, 그 반환값을 호출자가 require 하는 꼴이다.
   - #18 Pool.repayWithATokens: baseline ③, 검증 ⑧ + 생성기 결함 후보(비트 플래그 검사, z3 untranslated bitop).
     - 같은 사실: validateRepay 의 require(isActive) 에서 isActive 는 getFlags() 가 _reserves[a1].configuration.data(케이스 값 30)의 비트를 풀어 낸 값이다.
     - baseline 의견: ③ 을 유지하자고 한다. 까닭 둘.
       - (ㄱ) 선례: t1b 최종 판정(B-27 b7690a9b6a3f, 원래 labels_t1b_final)의 Pool.repayWithPermit 가 같은 getFlags 비트 풀기 꼴(configuration.data = 50)이다. 이것을 ③ 으로 판정했고 검증 세션이 agree 했다. tv2 만 ⑧ 로 두면 같은 꼴이 두 판정으로 갈린다.
       - (ㄴ) 결함 종류로 세는 것: 비트 연산 번역 못 함은 DECISIONS 27-58 한계의 "z3 단계 쪽 한계 301(5% — storage 포인터 경로·깊이 상한·비트 연산)"에 이미 들어 있다. 그래서 새 결함 종류가 아니라 기록된 한계(EXPERIMENT_PLAN 0.8-7)로 본다.
     - 검증 세션이 ⑧ 이 맞다고 보면, t1b repayWithPermit 도 함께 ⑧ 로 바꿔야 일관된다(t1b 분포 ③ 1 → 0, ⑧ 5 → 6). 어느 쪽이든 결함 종류 셈은 (ㄴ)에 따라 0 이라고 본다.
4. 생성기 결함 후보(baseline 손 판정에서 본 것, 공개 전 B-26 에 "그때 함께 낸다"고 적은 것):
   - (A) ARTHStablecoin.poolBurnFrom(#2, 두 판정 모두 ⑧ + 후보).
     - 같은 modifier onlyNonBlacklisted 를 두 인자로 부른다: _burnFrom 은 _msgSender(), _burn 은 account.
     - 기준점 centers 는 `_blacklisted[who]` 하나뿐이다(a1 = false). 보낸 사람 칸 `_blacklisted[sender]` = true 는 맞추지 않았다.
     - 결함 꼴: 같은 검사를 다른 인자 묶음으로 거듭 부를 때 기준점이 한 묶음만 맞춘다.
   - (B) AniaLottery.lotteryDraw(#1, 위 3).
     - 결함 꼴: 조기 return 회피가, callee 의 반환값을 호출자가 검사(require)하는지 보지 않는다.
   - 둘 다 새 결함 종류(코드 수정 필요, 27-58·27-59 한계 밖) 후보다. 확정은 검증 세션 대조 뒤.
5. 판정이 정해지면 만들 분포(revert 27 손 판정 + 자동):
   - #1 ⑧, #18 ③ 이면: ①a 2, ② 10, ③ 2, ④ 4, ⑧ 9.
   - #18 도 ⑧ 이면: ③ 1, ⑧ 10.
   - 자동: panic 6 = ①b 4(0x11 2·0x12 2) + ⑥ 2(0x32), H 실패 6 = ⑦, 정상 111.
   - 최종 판정 파일은 #18 이 정해진 뒤 만든다.
6. tv2 연속 무결함 셈: 0 이다. 하네스 결함(NFTPermit self 수신자, B-26)이 있고, 생성기 결함 후보 (A)(B)가 확정되면 새 결함 종류 2 가 더해진다.
7. 상태: 검증 요청(3 의 #18 판정, 4 의 후보 대조).

## B-2026-12-14-30 — 검증 회신 기록(B-29 통과), tv2 최종 판정, 새 결함 종류 3(연속 0)

1. 검증 회신(B-29): 대조 통과.
   - #1 AniaLottery 는 ⑧ 이다(baseline 이 검증 판정에 동의).
   - #18 Pool.repayWithATokens 는 ③ 이다. 검증 세션이 자기 t1b 판정(repayWithPermit ③, 같은 getFlags 꼴)과 어긋났다며 ③ 으로 맞췄다. 비트 연산은 27-58 한계라 결함 종류로 세지 않는다. t1b repayWithPermit 는 ③ 그대로다.
   - 자동 분은 검증 세션이 tv2.jsonl 3ad2a4f5e2e0 에서 따로 세어 같았다.
2. tv2 최종 판정: runlogs/B-2026-12-14-30/labels_tv2_final.json af01203f8b78(스크립트 make_labels_tv2_final.py 7d9a2d263b65, stop-causes-4).
   - baseline 판정(B-25 c13dcb75…)에서 #1 만 ③ → ⑧ 로 바꿨다. why 를 다시 쓰고 src 에 대조 결과를 적었다. #18 은 src 만 더했다.
   - 스크립트는 #18 밖의 26 건이 검증 판정과 class 가 모두 같음을 단언한다.
   - 분포(150): 정상 111, ①a 2, ①b 4(0x11 2·0x12 2, 자동), ② 10, ③ 2, ④ 4, ⑥ 2(0x32, 자동), ⑦ 6(H3 unimplemented 5·H4 1), ⑧ 9. 검증 회신 3 의 분포와 같다.
3. tv2 새 결함 종류(검증 세션 판정): 3 건이다. 연속 수는 0 이다.
   - 하네스: 케이스가 준 수신자 주소(self)에 mock 을 설치해 대상 코드를 덮는다(NFTPermit.permit, H4). 고치는 방식은 사용자 답을 기다린다 — 그 전에는 고치지 않는다(검증 세션 요청).
   - 생성기 (A) ARTHStablecoin: 같은 modifier 검사를 다른 인자로 거듭 부를 때 기준점이 맞추지 않는다.
   - 생성기 (B) AniaLottery: 조기 return 회피가, 반환값을 require 하는 호출자를 보지 않는다.
   - (A)(B)는 구현 세션이 d2-b.14 에서 원인을 확인하고 고친다(검증 세션이 맡김, calldata 빈칸 사유와 함께).
4. 다음: tuning_v3 는 d2-b.14 와 하네스 고침 뒤에 시작한다(검증 세션 지시). 커밋은 검증 세션이 한다. 지금 baseline 쪽 쓰기는 이 항목으로 멈춘다.

## B-2026-12-14-31 — 하네스 self 수신자 고침(사용자 결정 A), 부록 A.1 한계, tv2 확인 실행 중단(사용자 조건 — 낮엔 엔진 작업과 겹치지 않음)

1. 검증 회신(B-30): 통과, 커밋 0ede960 "261214 1337 push"(case_v2·B-31 은 다음 커밋으로 미룸).
2. 사용자 결정(검증 세션 전달): self 수신자는 A.
   - 선택지: A = 케이스가 준 수신자 주소에 코드가 있으면 mock 을 놓지 않고 H2 cg2_receiver_has_code(⑦)로 멈추고 한계로 기록 / B = self 수신자 지원.
   - 사용자 원문: "이것도 정확한 semantics를 모르겠는데 일단 제안한대로 해주고 나중에 하네스 실패나 집계 항목에 대해서 자세히 정리한 파일을 따로 만들어야겟다."
   - 하네스 실패·집계 항목 정리 파일은 나중에 검증 세션이 초안을 부탁한다(지금 할 일 아님).
3. case_v2.py 고침: 9040f2f4d13e → 3241fa863284(CRLF, before = runlogs/B-2026-12-14-31/before/case_v2.py).
   - 새 함수 cg2_receiver_code_ok(anvil, to, mock_code): 주소의 코드가 없거나("0x") EnvMock 코드뿐이면 참. 실행 중 찾는 쪽에 있던 검사를 이 함수로 옮겼고, 케이스가 준 수신자 주소에도 같은 함수를 쓴다(한 규칙).
   - 케이스가 준 수신자: externals 행을 모은 뒤, install_mock 전에 주소마다 검사한다. 거짓이면 H2_materialize cg2_receiver_has_code. detail = slot·slots·receiver·receiver_source "case"·is_target.
   - 실행 중 찾은 수신자: 같은 검사이고, detail 에 receiver_source "runtime"·is_target 을 더했다.
   - env_mock_code() 호출을 케이스 수신자 검사 앞으로 옮겼다. 값은 프로세스 안에서 캐시되므로 동작은 같다.
   - 머리말 CG2 설명에 두 줄을 더했다.
   - diff 는 이것뿐이다. run_exec_v2 551b76eb9e10 은 그대로다.
4. EXPERIMENT_PLAN 부록 A.1 공통 한계에 self 수신자 한 줄(+ 하위 2 줄)을 더함: c78c9abf25c4 → f87e5d704870(LF, before = runlogs/B-2026-12-14-31/before/EXPERIMENT_PLAN.md).
   - 내용: 자기 자신을 외부 호출로 부르는 행(수신자 self)은 대상 코드가 돌아 케이스 반환값을 따를 수 없다 — H2 cg2_receiver_has_code(⑦). 사용자 결정 원문, 규모(B-26 에서 셈: sweep_v2 2,503 중 NFTPermit.permit 1, t1b·파일럿 0), 하네스 결함 1 로 이미 셈.
5. tv2 확인 실행(tv2_hfix4) 시작 후 중단.
   - 시작: harness 폴더에서 `run_exec_v2.py --sample ../tuning/tuning_v2.json --cases ../tuning/cases_tuning_v2 --first 150 --no-perturb --out tv2_hfix4`. 시작 전 anvil·forge 0.
   - 실행 중에 검증 세션이 사용자 조건을 전했다: "그리고 낮에는 다른 작업들도 같이 돌려서 메모리 많이 쓰거나 시간 측정은 할 상황이 아닐수도 있어서 감안해줘." 낮엔 anvil 실행도 구현 세션 엔진 작업과 겹치지 않는다. tv2 확인 실행은 검증 세션의 시작 신호 뒤에 한다. 시간 측정·전수 sweep 은 낮에 시작하지 않고 먼저 검증 세션에 알린다.
   - 그래서 87/150 에서 멈췄다(TaskStop). 이 세션이 시작한 프로세스(python 13120·21668, forge 19076)가 모두 없어졌음을 확인했다. 구현 세션의 프로세스는 건드리지 않았다.
   - 부분 출력은 runlogs/B-2026-12-14-31/aborted_tv2_hfix4/ 로 옮겼다(jsonl 87 행·meta·plans·stdout). results/exec 에 tv2_hfix4 는 남지 않는다.
   - 참고(정식 결과 아님): 부분 87 행을 tv2 와 비교하니 NFTPermit.permit 만 H2 cg2_receiver_has_code(receiver_source case, is_target true)로 바뀌었고, 나머지 86 은 H 상태·exit 꼴·path_sig·depth·n_steps 가 같다.
6. 비교 스크립트: runlogs/B-2026-12-14-31/compare_tv2_hfix4.py — tv2 와 tv2_hfix4 를 case_id 별로 H 실패 사유·exit 꼴·path_sig·depth·n_steps 로 비교한다. 정식 실행 뒤 쓴다.
7. 상태: 검증 세션의 시작 신호를 기다린다(구현 세션 d2-b.14 엔진 작업이 끝난 뒤). 신호를 받으면 tv2_hfix4 를 처음부터 다시 돌린다. 하네스 고침(3)·한계 줄(4)은 지금 검증 요청한다.

## B-2026-12-14-32 — 검증 회신 기록(B-31 코드 통과), 낮 시간대

1. 검증 회신(B-31): 코드 통과.
   - before 사본이 커밋본 9040f2f4d13e 와 같다(줄 끝을 뺀 비교).
   - 차이 셋(같은 규칙 함수·케이스 수신자 검사 루프·detail 필드)과 mock_code 앞당김이 맞다. maddr 소문자 hex 라 is_target 비교가 맞다.
   - 중단 처리(부분 출력 runlogs 로 옮김, 이 세션 프로세스만 멈춤)가 좋다. 부분 87 행은 참고로만 본다.
2. 사용자가 정한 낮 시간대(검증 세션 전달): "오전 11시부터 저녁 8시 정도를 낮이라고 보면 될 것 같은데 매번 다를순 있어". 이 시간에는 엔진·anvil 을 겹치지 않고, 무거운 일·시간 측정을 시작하지 않는다.
3. 상태: tv2_hfix4 확인 실행은 검증 세션 시작 신호(구현 세션 d2-b.14 엔진 작업이 끝난 뒤)를 기다린다. 커밋은 그 확인 뒤 B-31 과 함께 검증 세션이 한다.

## B-2026-12-14-33 — tv2_hfix4 확인 실행 결과(NFTPermit 만 H4 → H2 cg2_receiver_has_code, 나머지 149 같음)

1. 시작: 검증 세션 시작 신호(14:21 — 구현 세션 d2-b.14 엔진 작업 끝, python·anvil 0) 뒤.
   - 시작 전 확인: 이 세션 쪽 anvil·forge·python 0, case_v2 3241fa863284, results/exec 에 tv2_hfix4 없음.
   - 명령은 B-31 5 와 같다(처음부터 150, --no-perturb). stdout 은 runlogs/B-2026-12-14-31/run_tv2_hfix4.stdout a67f1c8a9ec6 이다. 이번 판은 results/exec 에 .log 를 따로 두지 않았다.
   - done 604.7 s, exit 0. 끝난 뒤 anvil·forge 0.
2. 출력: results/exec/tv2_hfix4.jsonl 5b731c00498a, .meta.json fd250afac8cf.
   - meta: harness case_v2 3241fa863284·exec_record bdc656238324·run_exec_v2 551b76eb9e10·common 50096fa4d71f, generator d2-b.13, manifest d2d38b0ce4f9…, sample 880625fac3e7…(n 150), perturb false.
3. 대조: runlogs/B-2026-12-14-31/compare_tv2_hfix4.json 2dda1952777c(스크립트 compare_tv2_hfix4.py 6095ece6c8a6). tv2 3ad2a4f5e2e0 와 case_id 별로 H 실패 사유·exit 꼴(kind·panic_code·error_string·cause·return_data)·path_sig·depth·n_steps 를 비교했다.
   - 같음 149, 다름 1.
   - 다른 것은 NFTPermit_af064c40::NFTPermit.permit 이다. H4_observe → H2_materialize cg2_receiver_has_code, detail slot "IERC721Ownable(address(this)).ownerOf()", receiver 0x700b…ad35(대상 주소), receiver_source "case", is_target true.
   - 기대와 같다.
4. 멈춘 원인 분포(tv2 최종 판정 af01203f8b78 를 이 실행에 그대로 적용, stop-causes-4): 정상 111, ①a 2, ①b 4, ② 10, ③ 2, ④ 4, ⑥ 2, ⑦ 6, ⑧ 9. tv2 와 같다(NFTPermit 은 ⑦ 그대로, H 사유만 바뀜). 판정이 빠지거나 낡은 것은 0 이다.
5. 이 실행은 묶음 수에 들지 않는다(검증 세션 지시). 상태: 검증 요청(1–4).

## B-2026-12-14-34 — 검증 회신 기록(B-31·33 통과), tuning_v3 목록 뽑음(연속 셈 첫 묶음)

1. 검증 회신(VERIFY_B-2026-12-14-33): B-31·33 통과, 커밋 eacfab2 "261214 1439 push".
   - tv2_hfix4 를 따로 대조했다: 149 같음, NFTPermit 만 H2 cg2_receiver_has_code. meta 판·해시가 맞다.
   - ignore: runlogs 로 옮긴 `*.plans/` 는 results/ 와 같은 규칙으로 ignore 했다.
2. 고정된 판(검증 세션 시작 신호):
   - 생성기 d2-b.14(커밋 eacfab2, VERIFY_I-2026-12-14-120)
   - 하네스 case_v2 3241fa863284·run_exec_v2 551b76eb9e10
   - stop-causes-4(머리말 (라) 포함)
   - 이 판의 tuning_v3 가 연속 셈 첫 묶음이다(tv2 는 결함 3 으로 0).
3. tuning_v3 뽑기: baselines 폴더에서 `tuning/draw_tuning.py --n 3 --size 150 --shapes A12_yul_env_global A15_crypto_precision A28_memory_copy_key A34_try_catch A35_new_contract A36_this_call B7_external_library --prior-batch tuning/tuning_v1b.json tuning/tuning_v2.json --exclude-defs sealed/exclude_confirm.txt`(draw_tuning 8983baa5960b 그대로, tuning_v2 와 같은 규칙에 앞 묶음 v2 를 더함).
   - tuning/tuning_v3.json sha256 6d96381f7e256f0b2305f4460002795fa2deccbc658f0e391d67e638d16f64c0
   - sealed/tuning_v3.sealed.json sha256 e5208d4d44b2c9e90ff298323dba87a1109547284e28206451ac50fad24f9030(봉인)
   - tuning/tuning_v3.defs.txt 0a77810cecde(LF 150 줄, json functions 순서 그대로 — v2 defs 와 같은 꼴)
   - seed 3594367819 = int(sha256("IQDebug tuning_v3")[:8], 16)(json 의 seed 와 같음을 다시 셈).
   - 모양 채움 0, 무작위 150. 7 모양 모두 파일럿 + v1b + v2 덮음이 3 이상이다. 최종 덮음은 A12 5, A15 15, A28 5, A34 8, A35 7, A36 4, B7 10 이다.
4. 자체 점검(엔진·anvil 없음):
   - 150 함수, 중복 0.
   - sweep_defs_v1 밖 0. 파일럿·v1b·v2·exclude_confirm 과 겹침 0. 확인 묶음과의 겹침은 sweep_defs_v1 이 그 여집합이라 0 이다(confirm_v1.json 은 열지 않음).
   - 같은 타깃 최대 2(123 타깃).
5. 다음: 검증 세션이 목록을 검증한 뒤 생성(d2-b.14, --commit eacfab2)을 시작한다. 상태: 검증 요청(3·4).

## B-2026-12-14-35 — 검증 회신 기록(B-34 통과), tuning_v3 생성 시작

1. 검증 회신(B-34): 통과.
   - 해시·seed 3594367819·150 서로 다름·defs 순서가 맞다.
   - 파일럿·v1b·v2·exclude_confirm 76·confirm 150 과 겹침 0, sweep_defs_v1 밖 0, 123 타깃·타깃당 최대 2.
2. 시작 전 확인(gen_sweep 함수 사용, 저장소 그대로):
   - HEAD eacfab201e4d. _git_check: 22 경로 dirty 0(폐포 16 파일, z3_plan.py 포함).
   - _deps_check: 엔진 지문 105a0027f912, 415 타깃. 1ec7c9f..eacfab2 사이 엔진 경로 diff 는 없다. 생성기 쪽은 ast_conds·base_point·make_cases·z3_ast(+ CASE_SCHEMA·SHAPE_DEFINITIONS_GENERATOR 문서)가 바뀌었다.
   - base_point VERSION d2-b.14, z3 5.5.0. anvil·forge·python 0.
3. 명령(저장소 뿌리, 백그라운드): `gen_cases.py --boundary --defs evaluation/baselines/tuning/tuning_v3.defs.txt --out evaluation/baselines/tuning/cases_tuning_v3 --commit eacfab201e4d029fcc0590e4db45cabc59e3f242 --timeout 1800`.
   - env: PYTHONIOENCODING=utf-8, IQDEBUG_SOLC_DIR=evaluation/solc, IQDEBUG_GEN_FUNC_TIMEOUT=1200(tuning_v2 와 같음).
   - 로그는 tuning/cases_tuning_v3.gen.log 다.
4. 다음: 생성이 끝난 뒤(겹치지 않게) `run_exec_v2.py --sample ../tuning/tuning_v3.json --cases ../tuning/cases_tuning_v3 --first 150 --no-perturb --out tv3` 로 실행한다. 그다음 근거 파일(stop-causes-4)과 판정 해시를 만든다.
5. 상태: 기록 항목(생성 중).

## B-2026-12-14-36 — tuning_v3 생성 끝남, 실행 tv3 시작

1. 생성(B-35 3): 종료 코드 0, 끝 14:55:51.
   - 출력: tuning/cases_tuning_v3(manifest 24fe3e4a2990), 로그 cases_tuning_v3.gen.log ad06dda1376c. generator d2-b.14, engine_commit eacfab2.
   - 요약: 150 함수 stage ok 150, 케이스 150(B0), invalid 0, 상한 도달 0, 케이스 없는 함수 0.
   - engine_check: ok 140, yul_unsupported 10.
   - completeness: full 86, partial 39, unsupported 25(yul 13·eth_transfer 5·library_storage_param 7).
   - 빈칸 by: tool 164, generator 60.
   - evaluate: 최대 251.7 s(VotingEscrow 9909:893:1), 60 s 넘는 함수 1, 상한 닿음 0.
2. 생성 보고: `gen_sweep.py report` → runlogs/B-2026-12-14-36/gen_report/report.json 3685730bd203.
   - 처음 부를 때 빈 보고 폴더를 미리 만들어 "이미 있다"로 멈췄다. 빈 폴더를 지우고 다시 불렀다.
   - failed_rows 0. flagged 6 은 모두 base_conflicts 기록이다(criterion_b 위반 0, invalid 0): Math.sqrt 1, CEther.redeem 1(early 2), ABDKMath64x64.log_2 1, BSB_StakingSoftStakers.claimDivs 3(early 4), BSB_StakingStrongStakers.deposit 7(early 6), CGUToken.transfer 1. 실행 결과와 함께 본다.
3. 실행: 생성이 끝나고 프로세스 0 을 확인한 뒤 harness 폴더에서 `run_exec_v2.py --sample ../tuning/tuning_v3.json --cases ../tuning/cases_tuning_v3 --first 150 --no-perturb --out tv3` 를 백그라운드로 시작했다. 로그는 results/exec/tv3.log 다.
   - 하네스 판: case_v2 3241fa863284, run_exec_v2 551b76eb9e10.
4. 다음: 끝나면 근거 파일(stop_causes --evidence, stop-causes-4)을 만든다.
   - 앞 묶음과 겹치는 함수가 없으므로 이어 쓸 판정은 없다.
   - 판정 해시를 먼저 보낸다.
5. 상태: 기록 항목(실행 중).

## B-2026-12-14-37 — tv3(튜닝 묶음 3, 연속 셈 첫 묶음) 실행 결과, 하네스 실패 4(모두 기존 종류), 손 판정 대상 29(판정 해시만)

1. 실행(B-36 3): done 613.1 s, 종료 코드 0. 끝난 뒤 anvil·forge 0.
   - 출력: results/exec/tv3.jsonl 1374138faba5, .meta.json 08c114b93b17, .log d60f109773da.
   - 하네스 판: case_v2 3241fa863284, run_exec_v2 551b76eb9e10. generator d2-b.14, manifest 24fe3e4a2990.
2. 분포(150): normal 113, revert 27, panic 6, H 실패 4.
   - panic: 0x11 target 3·0x32 target 1(자동 — ①b 3·⑥ 1), 0x12 target_on_env_value 1·0x11 target_on_env_value 1(손 판정).
   - H 실패 4 는 모두 기존 종류다.
     - H3 unimplemented_reached 3: CToken.supplyRatePerBlock(getCashPrior), WrappedPosition.deposit(_deposit), WrappedPosition.withdrawUnderlying(_underlying).
     - H1 storage_ref_param_external 1: ERC20Snapshot._lastSnapshotId(uint256[] storage). 하네스 설계 때 정한 명시적 미지원이고, pilot_v2_fail19 에서도 4 행 나온 종류다.
3. 손 판정 근거: `stop_causes.py --run tv3 --evidence`(stop-causes-4) → runlogs/B-2026-12-14-37/tv3_evidence/evidence.json d99a8282d35d.
   - n 29(revert 27 + cause ≠ target 인 panic 2), carried 0(앞 묶음과 겹치는 함수 없음), n_to_judge 29.
   - 원문 못 찾음 1: BridgeLogic.backUnbacked. revert 자리가 라이브러리(Address) 안이라 revert_location 이 없다. exit 꼴과 error_string 으로 판정했다.
4. baseline 손 판정: runlogs/B-2026-12-14-37/baseline_labels_tv3.json sha256 012d7f3b704542535d9854c7a25af7c54b563a33ad0ec1e381ca4a9affb1e5a5(스크립트 make_baseline_labels_tv3.py 6557a8e3c02a).
   - 내용·분포는 검증 세션 판정 해시를 받은 뒤 공개한다.
   - 손 판정에서 본 생성기 결함 후보, 그리고 손 판정 1 건에 걸린 하네스 쪽 결함 후보 1 종류도 그때 함께 낸다(판정 내용이 드러나므로 지금은 적지 않는다).
5. 상태: 검증 요청(1–4).

## B-2026-12-14-38 — tv3 독립 판정 공개·대조(29 건 중 27 같음, 다름 2), 하네스 결함 후보(프리컴파일 0x…01)

1. 검증 세션 판정 해시: evidence/verify/stop_causes_tv3/verify_labels_tv3.json sha256 c9221f4c97b97bcd6cf64c38d47dcdfb460c9a8a1e9151608cd23ebd76a6f6c7(근거 d99a8282d35d, 29 건). 파일을 열기 전에 sha256 이 같음을 확인했다. 검증 세션이 실행 분포를 따로 세어 같았다.
2. 공개: baseline 판정 runlogs/B-2026-12-14-37/baseline_labels_tv3.json sha256 012d7f3b…e5a5(B-37 과 같음, 파일 그대로). baseline 손 판정 분포: ①a 4, ①b 2, ② 9, ③ 6, ④ 1, ⑥ 1, ⑦ 1, ⑧ 5.
3. 대조(순번·함수 이름으로 맞춤, 29 건 모두 짝 있음): 같음 27, 다름 2.
   - #18 Payments.claimAvailableTokenAmounts: baseline ③, 검증 ①a → baseline 이 ①a 에 동의한다.
     - 검사는 require(claimableBalance(payments[i]) >= amounts[i]) 로, 한쪽이 파라미터 amounts[i] 다.
     - t1b ArthPool.mintAlgorithmicARTH(arthOutMin ≤ 계산값 → ①a, 합의)와 같은 꼴이다. Governor state() 처럼 상수 쪽과만 비교하는 ③ 과 다르다.
   - #15 LossProvisionPool.balanceOfAMPT: baseline ⑦, 검증 ② → baseline 은 ⑦ 유지를 제안한다(아래 4).
   - 같은 판정의 메모 차이: #17 OUSDResolutionUpgrade(둘 다 ⑧). baseline 은 생성기 결함 후보로 적었다. 검증 세션은 반복 안 지역 별칭이라 기록된 한계라고 했다. 27-53 의 "풀지 않는 것: … 둘러싼 반복 안에서 쓰이는 이름" 에 바로 들므로 baseline 이 후보를 거둔다(결함 아님).
   - #14 GovernorAlpha._castVote(둘 다 ③): 기준점이 state() 의 조기 return 을 피해 endBlock < block.number 가 된 것은 27-62 (다)와 같은 기제다. 다만 (다)는 bool 리터럴만 돌려주는 사슬 callee 로 범위를 정했고, enum 을 계산하는 state() 는 범위 밖이다. Governor 선례(③)대로 둔다.
4. 하네스 결함 후보 — mock 기본 반환 1 이 주소로 쓰이면 ecrecover 프리컴파일 0x…01 이 된다.
   - 사실(tv3.jsonl LossProvisionPool 행):
     - controller.amptToken() 반환이 빈칸(contract_receiver_return)이라 EnvMock 기본 word 1(MOCK_DEFAULT_WORD) → amptToken = 0x…01 이 된다.
     - 케이스가 준 CG2 행 amptToken.balanceOf() = 10(receiver_address null)을 하네스가 실행 중 수신자로 0x…01 에 풀었다(materialize.cg2_runtime_resolved [{slot amptToken.balanceOf(), receiver 0x…01}], cg2_mocks {0x…01: [0x70a08231]}).
     - 그래서 anvil_setCode 로 EnvMock 을 놓았지만, 0x…01 은 프리컴파일이라 EVM 이 놓인 코드 대신 ecrecover 를 실행한다. 빈 반환 → 반환 디코드 revert.
     - 케이스 값 10 이 전달되지 않았다. 전달되었다면 그 문장을 지나 정상 종료하는 꼴이다. H 단계는 모두 ok 였다(조용히 틀림).
   - 그래서 baseline 은 ⑦(하네스 탓)로 본다. 판정 기준 보충 (라)와 같은 뜻 — H 단계는 통과했지만 원인이 하네스다. ② 는 "빈 외부 반환을 mock 이 정함"인데, 여기서 멈춤을 정한 것은 mock 기본값 자체가 아니다. 케이스가 값을 준 하위 호출이 하네스 때문에 그 값을 받지 못한 것이다.
   - 규모(최근 실행 jsonl 의 materialize·env_calls 에서 프리컴파일 0x01–0x11 수신자를 셈): t1b_b13 1, tv2_hfix4 3, tv3 1, 파일럿 b11h2 0.
     - t1b TrancheFactory_4737042c.deployTranche: underlying.decimals() 행이 0x…01 로 풀림, exit normal. 케이스 값이 전달되지 않았는데 정상 종료 — 조용히 틀린 정상 실행이다.
     - tv2 CompoundLens.cTokenUnderlyingPrice: comptroller.oracle() 행이 0x…01, exit revert. tv2 최종 판정은 ②(두 판정 모두, baseline why 의 "코드 없는 주소" 는 틀림 — 하네스가 EnvMock 을 놓았다).
     - tv2 TrancheFactory_80101efa·_670178de.deployTranche: 둘 다 decimals() 가 0x…01, exit normal(조용히 틀림).
     - tv3 LossProvisionPool: 위.
   - 원인 코드: case_v2 MOCK_DEFAULT_WORD = 1. 정적 반환 word 는 타입과 상관없이 1 이라, 주소로 쓰이면 0x…01 이 된다.
   - 고치는 방안(사용자 결정 필요):
     - (ㄱ) 명시적 실패: CG2 수신자(케이스가 준 것·실행 중 찾은 것)가 프리컴파일 주소면 mock 을 놓지 않고 H2 `cg2_receiver_precompile`(⑦)로 멈춘다. 한계로 기록한다. 바뀌는 함수는 위 5 이고, 정상 3 이 H2 로 바뀐다. 자기 자신 수신자 결정 A 와 같은 꼴이다.
     - (ㄴ) 근본 수정: 반환형이 address·contract 인 정적 반환 자리의 mock 기본값을 프리컴파일이 아닌 코드 없는 주소로 둔다(dyn_default_returns 처럼 AST 반환형으로 정함). 그러면 그 주소에 실행 중 수신자 CG2 값이 놓이고 전달된다. 다만 mock 기본 주소로 가는 호출 전체(지금은 코드 없는 0x…01 이라 revert 하던 ② 류, 예: t1b Pool.redeem, tv3 Pool.redeemUnderlying)가 EnvMock 을 만나 결과가 바뀔 수 있다. 영향 규모는 t1b·tv2·tv3 를 다시 돌려야 안다.
     - baseline 권고: (ㄴ). mock 기본 주소가 프리컴파일인 것은 우연한 값이라 근본 원인이고, (ㄱ)은 조용한 틀림을 실패로 바꿀 뿐 케이스 값을 전달하지 못한다. 다만 (ㄴ)은 환경 기본값(F-20)의 뜻이 바뀌어 앞 묶음 판정이 움직일 수 있다. 그래서 고친 뒤 t1b·tv2·tv3 를 밤 시간에 다시 돌려 차이를 보고하는 일이 따른다.
5. tv3 새 결함 종류(baseline 의견): 하네스 1(위 4). 생성기 0(#17 후보는 거둠). 검증 세션이 대조 뒤 판정한다.
6. 상태: 검증 요청(3 의 #15, 4 의 후보와 방안).

## B-2026-12-14-39 — 검증 회신 기록(B-38 통과), tv3 최종·tv2 정정 판정, 하네스 고침 (ㄴ)+(ㄱ) 경보, 재실행 셋 시작

1. 검증 회신(B-38): 대조 통과.
   - #18 Payments 는 ①a, #15 LossProvisionPool 은 ⑦(검증 세션이 materialize 의 cg2_runtime_resolved·cg2_mocks 0x…01 을 직접 확인했다).
   - tv2 CompoundLens.cTokenUnderlyingPrice 도 같은 기제라 ② → ⑦ 로 고친다. tv2 연속 수는 이미 0 이다.
   - 프리컴파일 수신자 규모는 검증 세션도 같게 셌다(t1b_b13 1, tv2_hfix4 3, tv3 1, b11h2 0).
   - tv3 새 결함 종류는 하네스 1·생성기 0 이고, 연속 수는 0 이다.
2. 사용자 결정(검증 세션 전달):
   - 선택지: (ㄴ) 주소 반환 자리의 mock 기본값을 프리컴파일이 아닌 주소로 / (ㄱ) CG2 수신자가 프리컴파일이면 H2 로 멈춤 / 권고 (ㄴ)+(ㄱ).
   - 사용자 원문: "ㄴ만 하는 것은 어떻게 생각해?", "ㄱ을 했을 때 의도치 않은 실패가 조용히 넘어갈까봐". 검증 세션이 (ㄱ)을 "나오면 매번 결함으로 세는 경보"로 두자고 제안했고, 사용자 원문: "응 그렇게 고치고 재실행까지 진행해줘".
   - 재실행 시점 사용자 원문: "지금 돌려도 돼"(낮이지만 하나씩).
3. 최종 판정(runlogs/B-2026-12-14-39, 스크립트 make_final_labels.py 6e6eac335edf):
   - tv3: labels_tv3_final.json 85b6a233b7d6. baseline 판정에서 #18 만 ③ → ①a 로 바꿨고, #15 ⑦ 은 src 만 더했다. 나머지 27 이 검증 판정과 같음을 단언한다.
     - 분포: 정상 113, ①a 5, ①b 5, ② 9, ③ 5, ④ 1, ⑥ 2, ⑦ 5, ⑧ 5. 검증 회신과 같다.
   - tv2 정정: labels_tv2_final_v2.json ec1b19601ef6. B-30 판(af01203f8b78)에서 CompoundLens 만 ② → ⑦ 로 바꿨다(why 다시 씀, 옛 why 의 "코드 없는 주소" 가 틀렸음을 적음).
     - 분포(tv2·tv2_hfix4 같음): 정상 111, ①a 2, ①b 4, ② 9, ③ 2, ④ 4, ⑥ 2, ⑦ 7, ⑧ 9.
4. case_v2.py 고침: 3241fa863284 → ee00c5f80d32(CRLF, before = runlogs/B-2026-12-14-39/before/case_v2.py).
   - (ㄴ) `MOCK_DEFAULT_ADDRESS = 0xD0001`.
     - 프리컴파일 0x01–0x11·0x100, 케이스 주소 풀 0x10000 + N, 생성자 별칭 0x20000 + N, PROBE_ADDR 0xfe0b1 과 겹치지 않는 코드 없는 주소다.
     - 새 `_addr_positions(idx, typeName)` 가 정적 반환 타입의 word 마다 address·contract 자리인지 정한다. address·address payable, ContractDefinition 참조, 정적 struct 멤버, 정적 배열 원소가 그 자리다.
     - `dyn_default_returns` 는 주소 자리가 있는 정적 반환 selector 도 기본 응답을 만든다. 그 자리는 0xD0001 이고 나머지는 None(= 1)이다. 동적 반환 selector 의 정적 머리도 같다.
     - 같은 selector 의 선언끼리 반환형이 다르면 예전처럼 skipped(return_types_differ)에 남기고 기본 1 을 쓴다.
     - 새 `merge_mock_words(dyn, sv)`: 같은 selector 에 CG2 값과 기본 응답이 둘 다 있으면 word 마다 CG2 값을 앞세우고 나머지 자리는 기본 응답을 둔다. 예전엔 `{**dyn, **sv}` 라 selector 단위로 덮여 나머지 자리가 1 이었다. 케이스 수신자·실행 중 수신자 두 install_mock 자리에 쓴다.
     - 정수 등 다른 반환형의 기본값 1(MOCK_DEFAULT_WORD)과 EnvMock 코드는 그대로다.
   - (ㄱ) 경보: `PRECOMPILES = {0x01..0x11, 0x100}`, `is_precompile()`. 케이스가 준 수신자·실행 중 찾은 수신자 모두 cg2_receiver_code_ok 검사 앞에서 프리컴파일이면 H2 `cg2_receiver_precompile` 로 멈춘다(detail slot·receiver·receiver_source).
   - 참고: 코드 없는 호출 감지(exec_record)는 원래 0x0a 이하를 빼므로, EnvMock 라운드는 프리컴파일에 mock 을 놓지 않는다(바꾸지 않음).
   - 머리말 CG2 설명에 4 줄을 더했다.
5. smoke 확인(1 함수, 정식 결과 아님): tv3 케이스의 LossProvisionPool.balanceOfAMPT 를 --only 로 돌렸다(runlogs/B-2026-12-14-39/smoke/).
   - amptToken() → 0xD0001, CG2 balanceOf 값이 0xD0001 에 놓여 반환 0x…0a(= 10), exit normal, H 모두 ok 다.
6. 문서(경보 규칙):
   - stop_causes.py 머리말 판정 기준 보충 (마): 9ff79a7c8e15 → f39b19a1226a(CRLF, 머리말 3 줄만, TOOL_VERSION 그대로).
   - EXPERIMENT_PLAN 0.8-8: f87e5d704870 → b6bfb708e7f6(LF). 고침 (ㄴ)·경보 (ㄱ)·집계 뜻, 사용자 원문을 적었다.
   - before 는 runlogs/B-2026-12-14-39/before/.
7. 재실행 셋(같은 케이스, --no-perturb, 묶음 수 밖, 하나씩): t1b_b13_h5(cases_tuning_v1b_b13) → tv2_h5(cases_tuning_v2) → tv3_h5(cases_tuning_v3). 각각 t1b_b13·tv2_hfix4·tv3 와 비교한다.
8. 상태: 기록 항목(재실행 중).

## B-2026-12-14-40 — 재실행 셋 1 차(h5): 경보 1 건(getter 빠짐) → 고침, 2 차(h6) 시작

1. 1 차 재실행(case_v2 ee00c5f80d32, 하나씩, --no-perturb): t1b_b13_h5 604.0 s·tv2_h5 597.7 s·tv3_h5 634.3 s, 모두 종료 코드 0, 끝난 뒤 anvil·forge 0.
   - 출력: t1b_b13_h5.jsonl 366fa0aa30a7, tv2_h5.jsonl 7fe2cab78359, tv3_h5.jsonl 1129d42aa039(meta 23978693540a·e87e0aa30a55·5e6e41867fca).
   - 비교 스크립트: runlogs/B-2026-12-14-39/compare_h5.py. 바뀐 함수는 t1b 3, tv2 6, tv3 3 이다.
2. 경보가 1 건 울렸다: tv2_h5 CompoundLens.cTokenUnderlyingPrice 가 H2 cg2_receiver_precompile 이다(comptroller.oracle() 수신자 0x…01).
   - 원인: `comptroller` 는 public 상태변수라 자동 getter(VariableDeclaration 의 functionSelector)다. (ㄴ)의 dyn_default_returns 는 FunctionDefinition 만 보아 getter 의 주소 반환이 기본 1 로 남았다. 고침 (ㄴ)의 빈틈을 경보가 잡은 것이다.
   - 이 재실행 셋은 묶음 수에 들지 않으므로 셈과 무관하다. 고침의 결함으로 기록하고 고친다.
3. case_v2 고침 2: ee00c5f80d32 → 0c7737ffb7f9(CRLF). 중간 판 사본은 runlogs/B-2026-12-14-39/intermediate/case_v2_ee00c5f80d32.py 다.
   - 새 `_decl_returns(idx, decl)`: FunctionDefinition 은 반환 매개변수다. public 상태변수 getter 는 mapping 값·배열 원소를 따라간 타입이고, struct 면 getter 가 돌려주는 멤버(mapping·배열 멤버 뺌)다.
   - `dyn_default_returns` 는 functionSelector 를 가진 FunctionDefinition·VariableDeclaration 을 모두 본다.
   - 선언끼리 반환형 비교(sigs)는 타입 이름의 typeString 에서 데이터 위치(memory·calldata·storage)를 뗀 값으로 한다. 함수끼리는 예전과 같은 결과다.
   - 덧붙는 효과: string·bytes 같은 동적 반환 getter(`name()` 등)도 이제 동적 기본 응답(offset + 길이 0)을 받는다. 예전엔 word 1 이라 디코딩이 실패했다. 결과 차이는 2 차 비교에 함께 나온다.
4. smoke(정식 결과 아님, runlogs/B-2026-12-14-39/smoke/smoke2_b39.*): tv2 CompoundLens 두 함수.
   - cTokenUnderlyingPrice: comptroller.oracle() 가 0xD0001 로 풀려 exit normal.
   - cTokenBalances: exit normal(tv2 최종 판정 ②). underlying.allowance() 가 0xD0001 로 풀렸다.
5. 2 차 재실행(case_v2 0c7737ffb7f9): t1b_b13_h6 → tv2_h6 → tv3_h6, 하나씩 백그라운드로 시작했다. 같은 케이스, --no-perturb.
6. 상태: 기록 항목(재실행 중).

## B-2026-12-14-41 — 재실행 셋 2 차(h6) 결과: 프리컴파일 수신자 0·경보 0, 바뀐 함수 13, 다시 판정할 멈춤 2(판정 해시만)

1. 2 차 재실행(case_v2 0c7737ffb7f9, 하나씩, --no-perturb, 묶음 수 밖): t1b_b13_h6 781.9 s, tv2_h6 715.9 s, tv3_h6 844.9 s. 모두 종료 코드 0, 끝난 뒤 anvil·forge 0.
   - 출력: t1b_b13_h6.jsonl cf7527335c50·meta 66325f1e39e3·log f8ccf3cbe279, tv2_h6.jsonl c17f019bfaf8·meta 318e41270c77·log ae557c96af05, tv3_h6.jsonl b7e0f7d173bb·meta bbda3702f79a·log d868e03d9972.
   - 시간이 1 차(약 600 s)보다 길다. 같은 낮에 다른 일이 겹친 것으로 보이며, 시간은 결과에 쓰지 않는다.
2. 비교: runlogs/B-2026-12-14-39/compare_h6.json d8a9d155f59e(compare_h5.py d48038ad6c4b 에 새 실행 이름을 인자로 줌; 1 차는 compare_h5.json 58ac4ecbff88).
   - 짝은 t1b_b13 ↔ t1b_b13_h6, tv2_hfix4 ↔ tv2_h6, tv3 ↔ tv3_h6 이다. H 사유·exit 꼴·revert 자리·path_sig·depth·n_steps 를 본다.
   - 프리컴파일 수신자(CG2 mocks·실행 중 수신자·env 호출이 0x01–0x11·0x100)는 옛 실행 1·3·1 → 새 실행 0·0·0 이다. cg2_receiver_precompile 은 0·0·0 이다. 기본 주소 0xD0001 을 쓴 행은 2·4·2 다.
   - 바뀐 함수는 t1b 3·tv2 7·tv3 3, 합 13 이다. 그 밖 437 은 모두 같다.
3. 바뀐 13 의 까닭:
   - (가) 케이스 값이 전달됨(프리컴파일 고침의 목표) 5.
     - TrancheFactory.deployTranche ×3(t1b 1·tv2 2): underlying.decimals() 행이 0x…01 → 0xD0001 로 풀렸다. exit normal 그대로이고, 바뀐 것은 n_steps +8 뿐이다(path_sig·depth 같음).
     - CompoundLens.cTokenUnderlyingPrice(tv2): comptroller.oracle() 가 0xD0001 → exit revert → normal(옛 판정 ⑦).
     - LossProvisionPool.balanceOfAMPT(tv3): amptToken.balanceOf() = 10 이 0xD0001 에서 돌아와 exit revert → normal(옛 판정 ⑦, 반환 0x…0a).
   - (나) 기본 주소 변경으로 앞 멈춤을 지난 것 3.
     - CompoundLens.cTokenBalances(tv2): 옛 판정 ② 는 underlying 이 mock 기본 주소 0x…01(코드 없음)이라 호출이 revert 한 것이다. 이제 underlying.allowance() 행이 0xD0001 로 풀려 exit normal 이다.
     - Pool.redeem(t1b)·Pool.redeemUnderlying(tv3): 옛 판정 ② 는 getBorrowRate 를 0x…01 로 부르다 revert 한 것이다. 이제 0xD0001 로 지나가고 더 뒤의 Lender.sol:2838(76 줄 require(allowed == 0), error "1")에서 멈춘다. 멈춘 자리가 바뀌어 다시 판정해야 한다(아래 4).
   - (다) mock 안 단계만 늘어난 것 5: PrismProxyImplementation.become(t1b, ②), CDaiDelegate._becomeImplementation(tv2, ②), TokenVault.kickCurator(tv2, ②), DyDxFlashloanBase._getMarketIdFromTokenAddress(tv3, ②, +80 = 호출 10 번).
     - 바뀐 것은 n_steps +8(호출마다)뿐이다. exit·revert 자리·path_sig·depth 는 같고 판정도 이어진다.
     - 까닭: 주소 반환 selector 의 기본 응답 word 를 EnvMock storage 에 두게 되어, mock 이 그 word 를 읽는 단계(sload 갈래)가 늘었다. 대상 코드의 실행은 같다.
   - (라) 반환값만 바뀐 것 1: PoolRegistry.addUserVault(tv2, normal → normal). 반환 첫 word 가 mock 기본 주소 1 → 0xD0001 이다(함수가 mock 이 준 주소를 돌려줌). n_steps +8.
4. 다시 판정할 멈춤: `stop_causes.py --run <h6> --evidence --carry <최종 판정> --carry-run <옛 실행>`(stop-causes-4).
   - t1b_h6_evidence/evidence.json 5277f7fb56a3(n 24, carried 23, 판정할 것 1: Pool.redeem).
   - tv2_h6_evidence/evidence.json f7d03d92e63e(n 25, carried 25, 판정할 것 0).
   - tv3_h6_evidence/evidence.json 9c93573a27ec(n 28, carried 27, 판정할 것 1: Pool.redeemUnderlying, 원문 못 찾음 1 은 BridgeLogic 로 B-37 과 같음).
   - 모두 runlogs/B-2026-12-14-41/ 에 있다. carried 의 입력 바뀜 0.
   - baseline 판정: runlogs/B-2026-12-14-41/baseline_labels_h6.json sha256 c39006b1368cb73d1c6cdf611bfa0ad8f6265c6861f27ef561f59ac118c74a8f(make_baseline_labels_h6.py d333ff2cdb61). 내용은 검증 세션 해시를 받은 뒤 공개한다.
5. 다음: 대조가 끝나면 h6 세 실행의 최종 판정·분포를 만든다. 그다음 tuning_v4 신호를 기다린다.
6. 상태: 검증 요청(B-39–41).

## B-2026-12-14-42 — 검증 회신 기록(B-39–41), h6 다시 판정 대조, 실행 중 수신자 = 호출 자리(고침)·cg2_receiver_mismatch 경보, smoke

1. 검증 회신(VERIFY_B-2026-12-14-41): 구현·문서 통과, 보정 1, 새 하네스 결함.
   - 보정: B-41 3 (가) 의 "TrancheFactory ×3 케이스 값 전달" 은 틀렸다.
     - decimals 30 은 아직 전달되지 않았다. 최종 실행에서 underlying = a5(0x10005)이고 그 기본 mock 이 1 을 돌려준다(Tranche slot 2 = 0x1).
     - 0xD0001 은 중간 라운드에만 쓰였다. token() 이 아직 기본 응답이던 라운드에 decimals 행이 그 주소에 묶였다(늦은 라운드 값).
     - baseline 이 cg2_runtime_resolved 만 보고 최종 실행의 호출 주소를 확인하지 않아 틀리게 적었다.
   - 0xD0001 을 쓴 행 수는 검증 셈으로 2·4·3 이다(tv3 ChainlinkTokenPairPriceFeed.getRate 는 중간 라운드에만 쓰임). baseline 의 2·4·2 는 최종 실행 env_calls 기준이었다.
   - 새 하네스 결함(실행 중 수신자를 selector 만으로 정함, DECISIONS 27-37 (3), 옛 실행에도 있던 것):
     - (가) 늦은 라운드 값: TrancheFactory ×3.
     - (나) 같은 selector 를 먼저 받은 다른 수신자: tv2 CompoundLens.cTokenBalances.
     - (다) overload 이름으로 모은 selector: tv2 CDaiDelegate. 판정 ② 는 맞지만 why 를 "잘못 묶인 케이스 값 30" 으로 고친다(h7 최종 판정 때 반영).
     - 새 결함 종류로 센다. 연속 수는 이미 0 이다.
   - 참고: return_word_index 는 FunctionDefinition 만 본다. getter CG2 행은 H2 no_function 으로 명시적으로 멈추므로 조용한 오류는 아니다(바꾸지 않음).
   - h7 시점(사용자 원문): "저녁 6시 30분정도에 시작해줘. 세묶음 전체 재실행은". 시작 신호는 검증 세션이 보낸다. h6 최종 판정은 만들지 않고 h7 뒤에 만든다.
2. h6 다시 판정 대조:
   - 검증 판정 evidence/verify/stop_causes_h6/verify_labels_h6.json 의 sha256 b40f8addc561e556a08971cdbcd1f1dfc679be36b2db30b357be85bfba739b77 이 맞음을 열기 전에 확인했다.
   - 공개: baseline_labels_h6.json c39006b1… = Pool.redeem ②, Pool.redeemUnderlying ②(둘 다 controller.redeemAllowed() 빈 반환을 mock 기본 1 이 정함).
   - 검증 판정도 둘 다 ② 다. 2/2 같다.
3. 하네스 고침(before = runlogs/B-2026-12-14-42/before/: case_v2 0c7737ffb7f9, exec_record bdc656238324, stop_causes f39b19a1226a, EXPERIMENT_PLAN b6bfb708e7f6):
   - exec_record.py bdc656238324 → 5b94db100058(CRLF).
     - 산출물에 creation_srcmap(생성 bytecode source map)을 더했다.
     - CodeMap.match_creation(initcode): 생성 코드 길이만큼 앞부분을 근사 일치로 찾는다.
     - AstIndex.fcalls·call_at(s, l, f): 범위를 감싸는 가장 안쪽 FunctionCall 을 낸다.
     - analyze_trace(…, create_inits=None):
       - 주면 CALL·CREATE 명령마다 {step, op, to, src(명령의 source map 범위)} 를 `_calls` 로 낸다.
       - CREATE 프레임은 initcode map 으로 CALL 명령의 src 만 단다. 문장 대응·방문·path_sig 는 예전처럼 하지 않는다.
       - initcode 는 CREATE 명령마다 하나씩 소비한다.
       - create_inits 가 없으면(섭동·옛 도구) 기록 꼴이 그대로다.
   - case_v2.py 0c7737ffb7f9 → a20436478afe(CRLF).
     - call_frames: callTracer 선행 순서 프레임 {type, to, sel, input(CREATE 류)}.
     - cg2_execs: structLog `_calls` 와 callTracer 프레임을 순서로 짝짓는다. 개수·종류·주소가 어긋나면 H3 `call_trace_mismatch` 로 멈춘다. 결과는 (step, 호출 자리 FunctionCall id, to, selector) 다.
     - cg2_sites: 행의 호출 자리 = MemberAccess.memberName == function 이고 앞 식 원문(공백 무시)이 receiver 와 같은 FunctionCall(원문 일치), 아니면 memberName 만 같은 것(멤버 일치). 빌드의 srcs 는 bytes 다.
     - 케이스가 준 수신자 행은 원문 일치가 없으면 멤버 일치로 경보만 본다.
     - 실행 중 수신자 행은 원문 일치가 없으면 H2 `cg2_callsite_unresolved` 다(selector 로 짐작하지 않음, detail 에 멤버 일치 수·원문).
     - 라운드마다: 놓지 않은 행 가운데 그 호출 자리에서 그 selector 로 실행 순서상 가장 먼저 불린 행 하나만 묶고 다시 실행한다.
       - 그 행의 호출 주소가 둘 이상이면 cg2_receiver_ambiguous 다. 프리컴파일·has_code 검사는 그대로다.
       - 예전의 "같은 selector 의 놓지 않은 행끼리 값이 다르면 ambiguous" 검사는 호출 자리로 가르므로 뺐다.
       - cg2_runtime_resolved 에 round 를 적는다.
     - 경보: 마지막 실행에서 묶인 행(케이스·실행 중 모두)의 호출 자리가 그 selector 로 실행됐는데 묶인 수신자를 부르지 않았으면 H2 `cg2_receiver_mismatch` 다(detail receiver·called·site_kind).
     - call_targets 는 남아 있지만 더 쓰지 않는다.
   - 사전 근사(정적, 케이스 원문 대조): CG2 행 250 중 실행 중 수신자 32 는 모두 원문 일치다. 케이스가 준 수신자 218 중 15 는 원문 불일치다(t1b AaveProtocolDataProvider 의 엔진 표기 `IPool()`).
4. 문서(경보 넓힘 — 새 사용자 결정이 아니라 검증 세션 제안임을 적음):
   - stop_causes 머리말 (마)에 3 줄: f39b19a1226a → af530cf102d2. TOOL_VERSION 그대로.
   - EXPERIMENT_PLAN 0.8-8 에 넓힘 한 줄: b6bfb708e7f6 → 6ecc67cae881.
5. smoke(정식 결과 아님, runlogs/B-2026-12-14-42/smoke/):
   - 첫 smoke 는 네 함수 모두 cg2_callsite_unresolved 였다. 빌드의 srcs 가 bytes 인데 문자열로만 받아서다. 고친 뒤 다시 돌렸다.
   - TrancheFactory.deployTranche(t1b): wpContract.token() → 0x10001(라운드 2), underlying.decimals() → 0x10005(라운드 3). Tranche slot 2 가 0x12 뒤 0x1e(= 30)로 써진다(h6 는 0x1). exit normal. 기대와 같다.
   - CompoundLens.cTokenBalances(tv2): 두 행 모두 0xD0001. 반환 (0x10001, 1, 1, 1, 0x14, 0xa) = balanceOf 1·tokenBalance 0x14·tokenAllowance 0xa. 기대와 같다.
   - CDaiDelegate._becomeImplementation(tv2): 실행 중 수신자 0. vat.dai()·pot.chi()·dai.balanceOf() 는 cg2_not_called. dai = 0xD0001(mock sload 0xd0001), 49 줄 revert "DAI must be the same as underlying". 기대와 같다.
   - CompoundLens.cTokenUnderlyingPrice(tv2): comptroller.oracle() → 0xD0001, exit normal.
   - 프리컴파일 짝 확인: GovernorAlpha.castVoteBySig(t1b, ecrecover 를 부르고 CG2 행이 있음)에서 call_trace_mismatch 가 없다. exit·path_sig b79fae595b11·n_steps 1157 이 t1b_b13·h6 와 같다.
6. 다음: 검증 세션 신호(18:30 쯤) 뒤 t1b_b13_h7 → tv2_h7 → tv3_h7 를 하나씩 돌린다(--no-perturb, 같은 케이스). h6·옛 실행 둘 다와 비교한다.
7. 상태: 검증 요청(3–5).

## B-2026-12-14-43 — 검증 회신 기록(B-42 통과), h7 준비

1. 검증 회신(VERIFY_B-2026-12-14-41 7·8 절): B-42 통과, 보정 없음.
   - h6 다시 판정은 2/2 같음(Pool 두 멈춤 ②)으로 확정됐다.
   - 새 판: case_v2 a20436478afe, exec_record 5b94db100058, stop_causes af530cf102d2, EXPERIMENT_PLAN 6ecc67cae881. before 네 파일이 직전 판과 같다.
   - 라운드 상한: 실행 중 행이 가장 많은 tv3 ChainlinkTokenPairPriceFeed.getRate(7 행)도 11 라운드 안팎이라 MOCK_ROUNDS_MAX 64 에 닿지 않는다. 같은 호출을 공유하는 행을 한 라운드에 함께 묶는 것은 이번에는 하지 않는다.
   - h7 경보 예측: 멤버 일치로만 보는 15 행(AaveProtocolDataProvider `IPool()`)은 울릴 수 있다. 울리면 detail 과 함께 알린다.
2. h7 비교 때 함께 보고할 것(검증 세션 요청):
   - 경보·call_trace_mismatch·cg2_callsite_unresolved 건수.
   - 실행 중 행마다 round 와 묶인 수신자.
   - h6 대비 바뀐 함수와 그 까닭(TrancheFactory ×3 값 전달, cTokenBalances·CDaiDelegate).
   - 멈춤 자리가 바뀐 행의 증거와 판정 해시.
3. 비교 스크립트: runlogs/B-2026-12-14-42/compare_h7.py — 옛 실행 ↔ h7, h6 ↔ h7 여섯 짝. 경보 셈에 cg2_receiver_mismatch·cg2_callsite_unresolved·call_trace_mismatch 를 넣었다.
4. 상태: 기록 항목(h7 시작 신호 대기, 18:30 쯤).

## B-2026-12-14-44 — 질문 답: 실행 기반 입력 칸 정답지(SLOT_COMPLETENESS_ORACLE 15판) 구현 일정 추정(구현은 하지 않음)

1. 질문(검증 세션 전달, 사용자 원문 "baseline에 구현 일정 물어보고"): 정답지를 구현하면 일정이 얼마나 드는가. 논문 C2(슬롯 도출, DECISIONS C-33)를 독립 RQ 로 세울지 RQ1 하위 질문으로 둘지가 이것에 달렸다. 지표는 (가) 덮는 비율과 (나) 과대 도출 비율이다.
2. 지금 있는 것(확인한 사실):
   - 설계안 15판은 완성돼 있고, 사용자 결정 §7 과 DECISIONS 27-24·27-27 이 있다. 구현 순서 §8(합성 회귀 → exec_record 확장 + harness/oracle_reads.py → 파일럿)은 시작하지 않았다.
   - 기준 실행 jsonl 의 sloads 는 {address, slot, value, in_case, written_before, by_env_code, stmt(문장 단위), next_sstore} 이고, sstore_seq 는 [주소, slot, 값] 이다.
   - 식 단위 소스 범위, pc·실행 순서(SSTORE 쪽), 필드 마스크가 없다. 그래서 §3-3 문맥 판정(read·read_write·write·write_support·length·location_only·preserve)과 §3-5 비트 마스크 먼저 쓰임을 기존 기록으로 다시 셀 수 없다.
   - B-42 에서 CALL 명령에 source map 범위를 다는 길(analyze_trace 의 isrc)과 가장 안쪽 노드 찾기(AstIndex.call_at)를 만들었다. SLOAD·SSTORE 에도 같은 방법을 쓸 수 있어 §3-1·§3-2 의 바탕은 일부 있다.
   - 엔진 slot_audit 는 규칙 위반 접근(dropped_*)만 남긴다. 칸마다 접근 자리를 주지 않는다.
3. 답(추정, 작업일 = baseline 세션 하루 + 검증 회신 한 바퀴):
   - (ㄱ) 구현 작업량: 합 6–9 작업일.
     - exec_record 확장(SLOAD·SSTORE 마다 식 단위 src·step·SSTORE 값, 기존 필드는 그대로): 0.5 일.
     - oracle_reads.py:
       - §3-2 AST 후보 사슬과 §3-3 문맥 분류: 1.5 일.
       - §3-4 storageLayout 마스크(묶인 struct·mapping·정적·동적 배열 원소, 짧은 bytes/string 은 변수 단위): 1 일.
       - §3-5 먼저 쓰임 W(p): 0.5 일.
       - §3-6 엔진 칸 대조(storage_paths.resolve, unfilled 행의 AST 뿌리 이름표, 포인터 번역 합집합, 6-1 길이 인스턴스): 1.5 일.
     - 합성 회귀 §6(약 25 사례, 계약·케이스·기대 판정, anvil 실행): 1–1.5 일.
     - 파일럿에 돌리고 inconclusive·missing_confirmed 표본을 손으로 보고 검증 회신을 받는 것: 1–2 일.
     - 가장 큰 불확실성은 alias_unknown·mask_unknown 비율이다. 높게 나오면 §3-6 이름표 규칙을 더 다듬어야 해서 +2 일이 붙을 수 있다.
   - (ㄴ) 기존 기록으로는 셀 수 없다. 새 실행이 필요하다.
     - 다만 실행 자체(하네스 행동)는 바꾸지 않고 기록만 더하는 것이므로, 앞으로 하는 기준 실행(확인 묶음 실행 등)에 기록을 얹으면 그 실행 하나로 정답지도 센다.
     - 파일럿·튜닝 묶음 jsonl 은 문장 단위라 다시 돌려야 한다(150 함수 약 10–14 분, 묶음마다).
   - (ㄷ) 코드 작업은 튜닝 묶음과 함께 할 수 있다(엔진·anvil 을 쓰지 않음). anvil 을 쓰는 합성 회귀·파일럿 실행은 튜닝 실행과 하나씩 번갈아 돌려야 한다.
     - 조건: exec_record 확장은 기록만 더하고 기존 필드·결과가 같아야 한다. 하네스 판이 바뀌므로 튜닝 묶음 사이에 넣고, 바로 앞 묶음 재실행에서 "기존 필드 같음" 회귀를 확인한다.
     - 같은 baseline 세션이 튜닝 판정·하네스 결함 대응과 나눠 써야 하므로, 실제로는 튜닝 진행 속도가 약 절반으로 느려진다.
   - (ㄹ) (나) 과대 도출 비율은 같은 장치로 일부만 셀 수 있다.
     - 셀 수 있는 것: state 행은 storage_paths.resolve 로 (slot, 마스크)가 나오므로, 실행이 그 필드를 한 번도 읽지 않았는지 판정된다.
     - 문제 1: 케이스는 함수당 B0 하나라 한 경로만 실행한다. 엔진은 모든 경로의 칸을 내므로, "실행이 읽지 않음"에는 과대 도출과 실행되지 않은 경로의 칸이 섞인다. 이것을 가르려면 칸마다 엔진이 본 접근 자리(AST 위치)가 필요하다. 그래야 "접근 자리가 실행됐는데 읽지 않음"만 과대로 셀 수 있다. 지금 엔진은 칸의 접근 자리를 내지 않는다(slot_audit 는 위반만 남김). 구현 세션의 일이다(추정 1–2 일, baseline 쪽은 대조 0.5 일).
     - 문제 2: 풀 수 없는 unfilled 행(whole_mapping 등)은 (slot, 마스크)가 없어 이 셈에 넣을 수 없다. 따로 센다.
     - 접근 자리 없이 세면 수치가 실행 경로 덮기에 크게 좌우되어 "과대 도출" 이라는 이름과 맞지 않는다. 그래서 권하지 않는다.
   - (ㅁ) 1 월 11 일 마감에서 거꾸로 셀 때의 위험(오늘 12 월 14 일, 약 4 주):
     - 튜닝 멈춤 규칙(새 결함 종류 0 인 묶음 3 연속)이 아직 0 연속이다. 묶음 하나에 생성 약 25 분 + 실행 10–14 분 + 독립 판정·대조·결함 대응으로 반나절–하루가 든다. 결함이 나오면 고침 + 재실행 셋이 붙는다(오늘처럼 하루).
     - 그 뒤에 확인 묶음 실행·도구 비교(W1·W2·W3b)·시간 측정(RQ)·논문 작성이 남는다.
     - 정답지는 6–9 일이고, 이것이 같은 세션의 튜닝 시간과 겹친다.
     - 가장 큰 위험은 정답지가 missing_confirmed(진짜 칸 누락)를 찾는 경우다. 그러면 엔진 고침 → 케이스 재생성 → 튜닝·확인 실행 재실행으로 번진다. 앞 판들(d2-a.12·13·14)에서 실제로 이 연쇄가 있었다.
     - 반대로 alias_unknown 비율이 높으면 "반례 없음" 의 힘이 약해져(설계안 §4 논문 보고), 독립 RQ 로 세울 근거가 약해진다.
   - baseline 권고:
     - (가) 덮는 비율만 독립 RQ 로 세우려면 이번 주(12 월 21 일까지) 구현·합성 회귀·파일럿 1 차를 끝내야 일정이 맞는다. 그러면 튜닝은 그동안 느려진다.
     - 그게 어렵다면 RQ1 의 하위 질문으로 두고, 범위를 확인 묶음 실행 하나로 좁혀 그 실행에 기록을 얹어 한 번만 세는 편이 안전하다.
     - (나) 과대 도출은 엔진 칸 접근 자리 없이는 해석이 어려워, 이번 마감에서는 함수당 칸 수(서술 통계)만 보고하는 쪽을 권한다.
4. 상태: 답 보냄(구현은 시작하지 않음). h7 신호 대기.

## B-2026-12-14-45 — 사용자 결정 기록: 정답지 구현 안 함·슬롯 도출 = RQ1.2, 정적 슬롯 점검 전수를 baseline 이 맡음

1. 사용자 결정(검증 세션 전달): 실행 기반 칸 정답지는 지금 구현하지 않는다. 슬롯 도출은 RQ1 하위 질문(RQ1.2)으로 둔다. 근거로 정적 슬롯 점검을 전수로 돌린다.
   - 사용자 원문: "모두 그렇게 하자".
   - 답한 질문: "1: 슬롯 RQ는 RQ1.2로 두고, 오늘 밤 정적 슬롯 점검을 전체 함수로 돌립니다." 등. baseline 권고 B-44 를 함께 전했다.
   - 정답지 설계 15판은 그대로 보관한다. 과대 도출은 함수당 칸 수 서술 통계만 낸다.
2. 맡은 일: 구현 세션의 evaluation/Dataset/slot_audit.py(AUDIT_VERSION v6, 84851af9eef7)를 판 바꿈 없이 baseline 의 2,503 목록(sealed/sweep_defs_v1.txt)으로 돌린다.
   - slot_audit.py 는 `--defs <definition_id 줄 목록>` 을 받는다.
   - 결과는 2,503 기준으로만 낸다. 함수 목록의 여집합이 확인 묶음을 드러내므로 출력은 sealed/ 아래에 둔다.
   - dropped(결함 후보)가 나오면 그 함수만 구현 세션에 넘긴다.
3. 시점: 오늘 밤 h7 → ST(구현, 20:00 이후) 다음이다. 엔진 작업이고 약 1.5 시간(파일럿 100 = 202 s 기준 추정)이 걸린다. 시작 전에 검증 세션에 알린다. 시작 전에 deps 지문을 확인한다(StaleBuild 면 멈추고 알림).
4. 상태: 기록 항목(h7 신호 대기).

## B-2026-12-14-46 — h7 결과: 경보 0·짝 어긋남 0·호출 자리 못 찾음 0, 케이스 값 전달 확인, 새로 드러난 값 충돌 1(CErc20._addReserves), h7 최종 판정

1. 실행(검증 세션 신호 18:20, 사용자 원문 "지금 시작해도 될 것 같아"; 시작 전 anvil·forge 0, case_v2 a20436478afe·exec_record 5b94db100058·run_exec_v2 551b76eb9e10):
   - t1b_b13_h7 751.0 s, tv2_h7 656.6 s, tv3_h7 812.9 s. 모두 종료 코드 0, 끝난 뒤 anvil·forge 0.
   - jsonl: c58ab0e75146·859b883b7187·55ca8bec3319. meta: c0a2c8e1f7f2·8305cad5ec2a·b9fb553cdf5b. log: 9f238cd3d2ff·0f14b2a002b8·c9124d9ba6ea.
2. 경보·명시 실패(runlogs/B-2026-12-14-42/rt_report_h7.json 1f1069ee47b3, 스크립트 rt_report_h7.py 3429b07f346f):
   - cg2_receiver_precompile·cg2_receiver_mismatch·cg2_callsite_unresolved·call_trace_mismatch 는 세 실행 모두 0 이다. 멤버 일치로만 보는 Aave `IPool()` 행에서도 경보가 울리지 않았다.
   - H 실패 사유 전체:
     - t1b: unimplemented_reached 6.
     - tv2: unimplemented_reached 5, cg2_receiver_has_code 1(NFTPermit), cg2_value_conflict 1(새로 드러남, 아래 4).
     - tv3: unimplemented_reached 3, storage_ref_param_external 1.
   - 프리컴파일 수신자 0·0·0. 0xD0001 을 쓴 행(최종 실행 env 호출·실행 중 수신자)은 1·2·2 다.
3. 실행 중 행(round, 묶인 수신자):
   - t1b:
     - CDaiDelegate.getCashPrior: pot.pie() 0x10001(1), pot.chi() 0x10001(2).
     - PoolConfigurator.updateAToken: aclManager.isPoolAdmin() 0x10007(2).
     - PoolConfigurator.enableBorrowingOnReserve: aclManager.isRiskAdmin() 0x10004(2), isPoolAdmin() not_called.
     - TrancheFactory.deployTranche: wpContract.token() 0x10001(2), underlying.decimals() 0x10005(3), 5 라운드.
   - tv2:
     - CDaiDelegate._becomeImplementation: 실행 중 수신자 0. dai.balanceOf()·pot.chi()·vat.dai() 는 not_called.
     - CompoundLens.cTokenBalances: underlying.balanceOf() 0xD0001(2), underlying.allowance() 0xD0001(3).
     - cTokenUnderlyingPrice: comptroller.oracle() 0xD0001(2).
     - Reservoir.drip: token_.balanceOf() 0x10001(1).
     - PoolConfigurator.setLiquidationProtocolFee: isRiskAdmin() 0x10004(2), isPoolAdmin() not_called.
     - TrancheFactory ×2: token() 0x10001(2), decimals() 0x10005(3).
   - tv3:
     - ChainlinkTokenPairPriceFeed.getRate: ensResolver.addr() 0x10001(2), latestRoundData()[0..4] 0x10002(4–8), decimals() 0x10002(9), 10 라운드(상한 64 안).
     - PoolConfigurator._onlyEmergencyAdmin: isEmergencyAdmin() 0x10002(2).
     - updateStableDebtToken: isPoolAdmin() 0x10006(2).
     - LossProvisionPool.balanceOfAMPT: amptToken.balanceOf() 0xD0001(2).
     - ConsiderationInternal._fulfillAdvancedOrders: ProxyInterface(proxy).implementation() not_called.
4. 비교(runlogs/B-2026-12-14-42/compare_h7.json 194b03db1bf5, compare_h7.py e842b97f2e96):
   - 옛 실행 대비 바뀐 함수: t1b 3·tv2 8·tv3 3. h6 대비: t1b 1·tv2 4·tv3 0.
   - h6 대비 바뀐 넷:
     - TrancheFactory ×3(t1b 1·tv2 2): exit·path_sig·depth 는 같고 n_steps +16 이다. Tranche slot 2 가 0x12 뒤 0x1e(= decimals 30)로 써진다(h6 는 0x1). 케이스 값이 이제 전달된다(B-41 3 (가) 의 틀린 문구를 바로잡은 결과).
     - CompoundLens.cTokenBalances(tv2): exit 의 반환만 바뀌었다. (0x10001, 1, 1, 1, 0x14, 0xa) = balanceOf 1·tokenBalance 0x14·tokenAllowance 0xa 로 케이스 값과 맞다(h6 는 잘못 묶인 값).
     - CErc20._addReserves(tv2): exit revert(옛 판정 ②) → H2 cg2_value_conflict(⑦).
   - CDaiDelegate 는 h6 대비 같다. 잘못 묶인 값 30 이든 바른 기본 주소 0xD0001 이든 underlying a6 과 달라 같은 49 줄에서 멈춘다.
   - 옛 실행 대비 그 밖의 바뀜(n_steps 만 늘어난 PrismProxy·CDaiDelegate·kickCurator·DyDx, 반환 주소만 바뀐 PoolRegistry, ⑦ → normal 인 cTokenUnderlyingPrice·LossProvisionPool, Pool 두 멈춤)은 h6 와 같다(B-41).
   - CErc20._addReserves 값 충돌(새로 드러난 것, 옛 실행에도 있던 일):
     - 케이스 CG2 행이 둘이다. `EIP20Interface(underlying).balanceOf()` = 60(수신자 a1 = 0x10001, 163·183 줄 doTransferIn)과 `token.balanceOf()` = 70(수신자 실행 중, 149 줄 getCashPrior)이다. 149 줄의 `token` 은 `EIP20Interface token = EIP20Interface(underlying)` 라 같은 a1 이다.
     - IQDebug 입력은 호출식마다 칸이 따로라 두 값이 다를 수 있다. 그러나 EnvMock 은 (주소, selector) 마다 값 하나다(인자·호출 순서를 가리지 않음).
     - 옛 하네스는 그 selector 에 값이 이미 있는 주소를 후보에서 빼서 행 2 를 cg2_not_called 로 넘겼다. 그래서 149 줄이 케이스 값 70 대신 60 을 받았다(조용히 틀린 실행, tv2·tv2_hfix4·h6).
     - 새 하네스는 호출 자리로 묶어 같은 (주소, selector, word) 에 60·70 을 놓으려다 _put 의 기존 명시 실패 cg2_value_conflict 로 멈춘다.
     - 규모: h7 세 묶음 450 함수 중 1.
     - baseline 의견: 하네스의 표현 한계다. mock 이 호출 자리마다 다른 값을 줄 수 없다. 사유 자체는 원래 있던 명시 실패라 새 하네스 결함 종류는 아니다. 다만 옛 실행이 이 꼴을 조용히 넘긴 것은 B-42 고침 전의 같은 결함(selector 만으로 정함)에 든다. 한계로 기록할지는 사용자 결정이다. 대안은 mock 이 호출 순서별 값을 돌려주게 하는 것(상태 있는 mock)이고, 하네스를 크게 바꾼다.
5. 다시 판정할 멈춤: 없다.
   - Pool.redeem(t1b)·Pool.redeemUnderlying(tv3)의 exit 꼴은 h6 와 같아, h6 합의 ②(B-42 2)를 그대로 쓴다.
   - CErc20 은 H 실패라 자동 ⑦ 이다. 그 밖의 손 판정은 옛 판정이 이어진다.
6. 최종 판정(runlogs/B-2026-12-14-46, make_h7_finals.py 7f93e638819b):
   - labels_t1b_b13_h7_final.json 725779992698: 정상 119, ①a 3, ①b 1, ② 12, ③ 1, ④ 2, ⑦ 7, ⑧ 5(t1b 옛 최종과 같은 분포).
   - labels_tv2_h7_final.json 7d0ab9423f16: 정상 113, ①a 2, ①b 4, ② 7, ③ 2, ④ 4, ⑥ 2, ⑦ 7, ⑧ 9.
     - 옛 v2 대비 cTokenBalances ② → 정상, cTokenUnderlyingPrice ⑦ → 정상, CErc20 ② → ⑦.
     - CDaiDelegate why 는 h7 실행(기본 주소 0xD0001)에 맞췄다.
   - labels_tv3_h7_final.json d6bcbb7d3d14: 정상 114, ①a 5, ①b 5, ② 9, ③ 5, ④ 1, ⑥ 2, ⑦ 4, ⑧ 5. 옛 최종 대비 LossProvisionPool ⑦ → 정상이다.
   - 옛 실행 tv2 판정 정정: labels_tv2_final_v3.json f13a9d3afe90. CDaiDelegate why 만 "잘못 묶인 케이스 값 30" 으로 고쳤고 class 는 그대로다(VERIFY_B-2026-12-14-41 3 (다)). 분포는 v2 와 같다.
7. 다음: ST(구현 세션, 20:00 이후) → 정적 슬롯 점검 전수(baseline, B-45). h7 은 끝났다.
8. 상태: 검증 요청(1–6), CErc20 값 충돌의 한계 여부는 사용자 결정.

## B-2026-12-14-47 — 검증 회신 기록(B-46 통과), CErc20 값 충돌은 사용자 결정 대기

1. 검증 회신(VERIFY_B-2026-12-14-46): 통과, 보정 없음. 해시·판·끝난 뒤 anvil·forge 0 이 보고와 같다.
   - 독립 대조에서 h6 ↔ h7 결과가 바뀐 함수는 1·5·0 이다. 검증 셈의 tv2 5 와 baseline 의 4 의 차이는 round 필드만 붙은 행·CDaiDelegate 의 dai 값 sload·cg2 필드 변화(자리는 같음)를 셈에 넣었는지 차이다.
   - 실행 중 수신자가 최종 실행에서 안 불린 행은 0·0·0 이다(h6 TrancheFactory 3 해소). 분포 셋을 stop_causes --labels 로 다시 세어 같다.
2. CErc20._addReserves(검증 세션 판단): 두 키가 실제로 같은 a1·같은 selector·같은 인자 호출을 가리키는 별칭이라 (70, 60)은 실제 실행으로 만들 수 없는 조합이다. 새 하네스가 명시 실패로 드러낸 것은 의도대로다.
   - 사용자에게 올리는 선택지: (가) 한계 ⑦ 기록(권고) / (나) 생성기에서 별칭 수신자에 같은 값 / (다) 상태 있는 mock.
   - 답이 오기 전에는 바꾸지 않는다.
3. 다음 순서: ST(구현, 20:00 이후) → 정적 슬롯 점검 전수(baseline, 검증 세션 시작 신호 뒤) → C3 before·after(구현).
4. 상태: 기록 항목(신호 대기).

## B-2026-12-14-48 — 대기 알림 수신: ST 진행 중, 정적 슬롯 점검은 시작 신호 뒤

1. 검증 세션 알림(20:02): 구현 세션의 미지원 의미론 조사 ST 가 20:02 에 시작한다. ST 는 엔진·anvil 없이 정적 AST 만 걷지만 직렬 원칙대로 ST 가 끝날 때까지 기다린다.
2. 정적 슬롯 점검 전수(B-45)는 검증 세션 시작 신호 뒤에 시작한다. 명령은 그대로다: slot_audit.py v6 --defs sealed/sweep_defs_v1.txt → sealed/slot_audit_v6_sweep.json, 1.5 시간 안팎.
3. 수신 시점 baseline 이 띄운 anvil·forge 는 0 이다. 그 사이 엔진을 쓰지 않는 문서 작업만 한다.
4. 상태: 기록 항목(신호 대기).

## B-2026-12-14-49 — ST 꼬리표 2,503 집계, 정적 슬롯 점검 전수 시작 — 검증 요청

1. 시작 신호(검증 세션): ST 는 20:04:21 에 끝났다. (1) ST 꼬리표 2,503 집계 → (2) 정적 슬롯 점검 전수 순서로 한다. 20:08:57 baseline 확인에서 anvil·forge·solc·python 은 0 이다.
2. (1) ST 꼬리표 집계(파일 읽기만, 엔진 없음)
   - 입력: runlogs/I-2026-12-14-126/sem_tags.jsonl adc5162efca6(2,653 행), 스크립트 같은 폴더 agg_sem.py 77df4faec83c(바꾸지 않음), 목록 sealed/sweep_defs_v1.txt 4a79b991a030.
   - 명령: agg_sem.py --tags <위> --defs sealed/sweep_defs_v1.txt --examples 3 --out sealed/sem_agg_st_2503.json(068ae21ab4a7, 사례 포함이라 sealed/).
   - 구현 세션에 넘길 수 있는 사례 없는 사본: runlogs/B-2026-12-14-49/sem_counts_2503.json e239b6dc126c(definition_id 0 건).
   - 기본 수: 함수 2,503, defs_missing_in_tags 0, 걸음 실패 0. 계층 T1 1,513 · T2 990.
   - 루프 본문 return(대상 자신의 본문, own): 분자 18(T1 8 · T2 10). 선정 함수 분모로 T1 8/1,513 = 0.53 %, T2 10/990 = 1.01 %, 합 18/2,503 = 0.72 %. own 루프가 있는 함수 분모로 T1 8/140 = 5.7 %, T2 10/94 = 10.6 %, 합 18/234 = 7.7 %.
   - 항목별 함수 수(2,503 기준, 괄호는 대상 본문 own):
     - abi_decode 168(62), abi_encode 345(169), address_code 15(3), balance_other 3(2), balance_this 99(22), blockhash 2(2), custom_error_revert 130(80), ecrecover 54(24), function_pointer_call 65(40), hash 137(73), library_external_call 33(33), library_storage_param 104(104), storage_param_nonlibrary 6(6), msg_data 2(2), type_meta 17(13), unchecked 301(122), revert_any 1,712(1,011).
     - loop 466(234), loop_body_break 68(27), loop_body_return 62(18), loop_nested 25(8), side_effect_nested 94(30), try_catch 33(9), try_nonview_call 33(9), new_contract 20(14), new_contract_salt 6(5).
     - lowlevel_call 175(41), lowlevel_delegatecall 38(11), lowlevel_staticcall 39(10), yul_any 364(81).
     - 폐포(closure) 기준만 있는 것: interface_call 674, contract_receiver_call 223, env_lowlevel_result 246, env_nonview_return 204, env_unimplemented_call 81, env_yul_world_read 226, env_calldata_read 5, env_gasleft 2, eth_call_value 40, eth_opt_value 23, eth_transfer 24, eth_yul_call 14, recursion 8, self_cast_call 2, yul_unsupported_control 113, yul_unsupported_pointer 61, yul_unsupported_state_op 228, yul_unsupported_terminate 195.
   - 계층·자리별(own/modifier/callee/this/closure) 세부는 두 파일에 있다.
   - 사례: 항목마다 2,503 안에서 3 개까지, agg_sem 이 태그 파일 순서로 처음 만난 함수다. sealed 파일에만 있고 구현 세션에는 넘기지 않는다. 논문 사례로 쓸 때 다시 고를 수 있다.
   - 눈에 띄는 것(판정 아님): library_storage_param 104 는 모두 own·모두 T2 다. T2 가 라이브러리 함수를 많이 담은 계층이면 자연스럽다. 구현 세션이 태그 정의로 확인할 일이다.
   - RC(sweep_v2 다시 세기): 구현 세션 RC 스크립트가 아직 없어 오늘 밤은 건너뛴다(검증 세션 허용).
3. (2) 정적 슬롯 점검 전수(B-45) 시작
   - 스크립트 evaluation/Dataset/slot_audit.py 84851af9eef7, AUDIT_VERSION v6. 판 바꿈 없음.
   - 파일럿 v6 와 같은 파일인가: 이 파일은 git 에서 ce923f2(2026-12-12 06:19) 커밋 하나에만 있고, 작업 트리는 그 커밋과 차이가 없다(git diff 빈 결과, CRLF). 파일럿 v6 재실행(I-2026-12-12-68, evidence/slot_audit_pilot_v6_I68.json)은 그 커밋 뒤라 같은 파일이다. 첫 v6 파일럿(I-2026-12-12-45)은 커밋 전이라 git 으로 바이트 같음을 증명할 수는 없다. 다만 I-68 결과가 I-45 v6 와 요약이 같다고 기록돼 있다.
   - 의존성 빌드 지문: 현재 엔진 지문 105a0027f912, deps 415 타깃의 CURRENT 빌드 manifest engine 이 모두 같다(415/415). StaleBuild 없음.
   - 명령: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe evaluation/Dataset/slot_audit.py --defs evaluation/baselines/sealed/sweep_defs_v1.txt --out evaluation/baselines/sealed/slot_audit_v6_sweep.json(저장소 뿌리에서).
   - 시작 20:09:04(runlogs/B-2026-12-14-49/run_slot_audit.start), 표준 출력 run_slot_audit.stdout. 1.5 시간 안팎 예상.
   - 참고: 감사의 case_completeness 는 cases_v2(C0 판)를 읽는다. 구현 세션이 I-68 에서 적은 대로 지금 판과 무관하고, dropped 판정에는 영향이 없다.
4. 끝나면 2,503 기준 요약만 보고하고, dropped 가 있는 함수만 구현 세션에 넘긴다.
5. 상태: 검증 요청(1–3), 정적 슬롯 점검 진행 중.

## B-2026-12-14-50 — 검증 회신 기록(B-49): ST 집계 통과, 슬롯 점검은 실행 조건만 통과

1. 검증 회신(VERIFY_B-2026-12-14-49): (1) ST 집계 통과, 보정 없음.
   - 태그별 정의 id 집합 크기로 다시 세어 태그 48 개의 함수 수·자리별·계층별 수, 루프 본문 return 분자 18·분모 234·2,503 이 같다.
   - LOG 2 번의 항목별 수와 사본 대조 차이 0.
   - 봉인: 사본은 sealed 파일에서 examples 만 뺀 것과 같고 정의 id·2,653·150 이 없다.
2. library_storage_param 104 가 모두 own·T2 인 것은 정의대로다. scan_sem 은 이 태그를 늘 own 으로 달고, 2,503 안의 라이브러리 함수 426 개는 모두 T2 다. B-49 2 의 "구현 세션 확인 거리" 는 거둔다.
3. (2) 정적 슬롯 점검: slot_audit.py 84851af9eef7 = ce923f2 확인, 20:12 실행 중 확인. 결과는 끝난 뒤 검증한다.
   - dropped 가 있는 함수 목록은 실패 목록이라 27-45 (아) 규칙 안이다. 구현 세션에 넘기기 전에 검증 세션에 먼저 보낸다.
4. 상태: 기록 항목(슬롯 점검 진행 중).

## B-2026-12-14-51 — 정적 슬롯 점검 전수 끝: 2,503 기준 요약, dropped 19 함수 — 검증 요청

1. 실행: 20:09:04 시작, 21:23:42 끝(4,478 s), exit 0. 412 타깃 처리. 결과 sealed/slot_audit_v6_sweep.json 951f1b2db578, 표준 출력 runlogs/B-2026-12-14-49/run_slot_audit.stdout. 끝난 뒤 baseline 이 띄운 python·anvil·forge·solc 0.
2. 2,503 기준 요약(summary 그대로)
   - status ok 2,503(error·no_cfg·worker 실패 0).
   - records: slot 6,849, via_call 2,751, ireturn 1,883, container 647, covered_by_runtime_unsupported 552, entry_eq 546, write_no_read 412, spurious_binding 387, whole 232, dropped_storage_ref 202, param_root 124, via_storage_call 1. dropped_but_covered 0, dropped_other 0.
   - 그 kind 가 있는 함수 수: slot 1,502, via_call 831, ireturn 655, container 280, entry_eq 152, write_no_read 134, whole 81, covered_by_runtime_unsupported 57, spurious_binding 43, param_root 39, dropped_storage_ref 19, via_storage_call 1.
   - functions_with_dropped 19(0.76 %).
3. 주의: summary 의 functions_with_dropped_in_full_case 0·functions_with_runtime_unsupported_in_full_case 1 은 전수 기준으로 의미가 없다.
   - 감사는 case_completeness 를 cases_v2(파일럿 C0 판)에서 읽어, 2,503 중 100 함수에만 completeness 가 붙었다. dropped 19 함수에는 하나도 안 붙어 "full 안 0" 이 나왔다.
   - 그래서 baseline 이 sealed/sweep_v2(manifest a4e64dd6b263, 생성기 커밋 385eb0f, 2,503 모두 있음)의 completeness 로 다시 맞췄다. 현재 생성기 d2-b.14 판은 아니다.
4. dropped 19 함수(sweep_v2 completeness 로 full 10 · partial 1 · unsupported 8), 세 꼴이다.
   - (가) Governor receipt, 10 함수·40 기록: Compound GovernorAlpha castVote·castVoteBySig·_castVote, Fei GovernorAlpha 같은 셋, GovernorBravoDelegate castVote·castVoteWithReason·castVoteBySig·castVoteInternal.
     - 꼴: `Proposal storage proposal = proposals[id]; Receipt storage receipt = proposal.receipts[voter];` 지역 포인터를 다른 지역 포인터에서 묶는다. receipt·receipt.hasVoted·receipt.support·receipt.votes 가 칸도 빈칸 표시도 없다.
     - callee 쪽(cands [null])은 KNOWN_ISSUES I39 꼴이다. 그런데 대상 자신(_castVote·castVoteInternal, 깊이 0)도 cands "proposal.receipts[voter]" 를 두고 dropped 다. I39 본문은 "대상 함수(깊이 0)에서는 이 꼴이 아니다" 라고 적어, 이 둘은 I39 설명 밖이다. 원인 판단은 구현 세션 몫이다.
     - completeness: castVoteWithReason 만 partial, 나머지 9 는 full 이다. 말없이 full 후보다.
   - (나) Aave V3, 8 함수·158 기록: BorrowLogic.executeBorrow, FlashLoanLogic.executeFlashLoan, SupplyLogic executeWithdraw·finalizeTransfer·executeUseReserveAsCollateral, ValidationLogic validateBorrow·validateHealthFactor·validateHFAndLtv.
     - callee calculateUserAccountData 의 반복 안 `currentReserve`(64 기록), executeBorrow 의 `reserve`, 라이브러리 storage 파라미터 `reserve`(getNormalizedIncome·getNormalizedDebt·cache·updateState·updateInterestRates·_updateIndexes·_accrueToTreasury, cands [] ) 다.
     - 8 함수 모두 sweep_v2 에서 unsupported 라 말없이 full 은 아니다.
   - (다) Citrus TimeLock.release, 1 함수·4 기록: 대상 자신의 반복 안 `Locked storage loc = lockedAccount.locked[i]`(lockedAccount 도 지역 포인터). loc·loc.time·loc.lockedAt 등. sweep_v2 full, 말없이 full 후보다.
   - 기록 수 합: 40 + 158 + 4 = 202.
5. 실행 증거와의 대조: Fei GovernorAlpha castVoteBySig(t1b_h7, ④ ecrecover)와 _castVote(tv3_h7, ③ state())는 receipt 에 닿기 전에 멈췄다. dropped 칸이 실행에서 드러난 사례는 아직 없다.
6. 칸 수 통계(오라클 결정: 과대 도출은 함수당 칸 수 통계로만 보고): 2,503 함수 칸 합 19,303, 평균 7.71, 중앙 5, p90 17, p95 24, 최대 64, 칸 0 인 함수 16.
   - sweep_v2 completeness 별: full 1,350 평균 5.83·중앙 4·p90 12·최대 41, partial 703 평균 10.50·중앙 8·p90 22·최대 64, unsupported 450 평균 9.01·중앙 5·p90 25·최대 53.
7. 그 밖에 눈에 띄는 것: via_storage_call 1 기록·1 함수. 파일럿 v4 에서 0 이 된 kind 다. 세부는 sealed 결과에 있다.
8. 구현 세션에 넘길 실패 목록 초안: runlogs/B-2026-12-14-51/slot_audit_dropped_19.json 81dc6f715a34(19 함수, target·definition_id·sweep_v2 completeness·dropped 기록). 검증 세션 확인 전에는 넘기지 않는다(VERIFY_B-2026-12-14-49 5).
9. 상태: 검증 요청(1–8). 엔진 작업 끝, C3 before 신호는 검증 세션 몫.

## B-2026-12-14-52 — 검증 회신 기록(B-51 통과, 보정 1: 말없이 full 후보 10 → 9), 경로 표기 바로잡기

1. 검증 회신(VERIFY_B-2026-12-14-51 4bc952400e8b): 통과, 보정 1. VERIFY_B-2026-12-14-49 §3 도 채워졌다(4a24228d72e5).
   - 지문 5 개가 LOG 와 같다. 2,503 정의 id 집합 = sweep_defs_v1, 함수별 kinds 합 = summary 12 kind, 19 목록·sweep_v2 completeness(full 10·partial 1·unsupported 8)·칸 수 통계가 독립 재집계와 같다.
2. 보정: Citrus TimeLock.release 는 말없이 full 후보가 아니다.
   - sweep_v2 케이스에 배열 칸 lock[sender].locked 와 원소 0–2 의 time·amount·lockedAt 9 칸이 있다(engine_check ok). baseline 이 케이스 파일(sealed/sweep_v2/CitrusToken_e3cca128/TimeLock.release__66a2a3e3__B0.json)에서 같은 칸을 직접 확인했다.
   - 감사는 후보 lockedAccount.locked[i] 를 진입 이름으로 옮기지 못해 dropped 로 셌다. 같은 배열을 덮는 칸이 있어도 dropped_but_covered (가) 규칙이 그 칸을 보지 못하는 감사 규칙의 한계다.
   - 그래서 말없이 full 후보는 Governor full 9 함수다(B-51 4 (다)·요약의 "10" 을 9 로 고친다). 실행에서 loc.time 이 그 원소 값을 읽는지는 아직 확인하지 않았다. 구현 세션이 원인 조사 때 함께 본다.
   - baseline 의 잘못: completeness 와 dropped 만 맞추고, 케이스에 같은 배열 원소 칸이 있는지는 보지 않았다.
3. 검증 세션이 덧붙인 것
   - covered_by_runtime_unsupported 57 함수는 sweep_v2 에서 모두 unsupported 다. G3 전제가 전수에서도 맞다.
   - spurious_binding 43 함수는 full 18·partial 25 다.
   - via_storage_call 1 건은 Lido KSM Oracle.softenQuorum(getStakeReport storage 반환)이다. 케이스에 currentReports 원소 필드가 모두 있어 덮였다.
   - p95 칸 수: full 16·partial 29·unsupported 34.
4. 실패 목록(evaluation/reviews/runlogs/B-2026-12-14-51/slot_audit_dropped_19.json)은 27-45 (아) 범위 안이다. 검증 세션이 보정과 함께 구현 세션에 직접 넘긴다. 원인 조사 실행은 C3 차례 뒤다. baseline 은 넘기지 않는다.
5. 경로 표기 바로잡기: B-49·B-51 의 "runlogs/B-…" 는 모두 evaluation/reviews/runlogs/B-2026-12-14-49 와 evaluation/reviews/runlogs/B-2026-12-14-51 이다(baselines/runlogs 아님). sealed/ 는 evaluation/baselines/sealed/ 다.
6. 상태: 기록 항목. 엔진·anvil 작업은 C3 가 끝날 때까지 기다린다.

## B-2026-12-14-53 — tuning_v4 목록 뽑음(엔진 없음), 생성·실행 예상 시간과 앞선 조건 — 검증 요청

1. 검증 세션 순서 안내(22:49 뒤): C3 적용·after·회귀 끝, VERIFY_I-2026-12-14-134 통과. 엔진 차례는 구현 세션의 결함 국소 재현(tuning_v2 SpaceMonkey._tokenTransfer·AniaLottery.lotteryDraw)과 slot dropped 19 원인 조사다. baseline 은 엔진·anvil 작업을 하지 않는다.
2. tuning_v4 뽑기(엔진 없음): baselines 폴더에서 `tuning/draw_tuning.py --n 4 --size 150 --shapes A12_yul_env_global A15_crypto_precision A28_memory_copy_key A34_try_catch A35_new_contract A36_this_call B7_external_library --prior-batch tuning/tuning_v1b.json tuning/tuning_v2.json tuning/tuning_v3.json --exclude-defs sealed/exclude_confirm.txt`. draw_tuning 8983baa5960b 그대로이고, tuning_v3 규칙에 앞 묶음 v3 를 더했다.
   - tuning/tuning_v4.json sha256 2b0fcc71a336e3969fc931d5686b6e555bab0a19353b6092223c9560bc01af71
   - sealed/tuning_v4.sealed.json sha256 d53dbb08c8f798a2dbab67aa609de1c1d88e81aacae30891054ad0347c393518(봉인)
   - tuning/tuning_v4.defs.txt sha256 b4135a3b0208b4b1e3439bb168f9e8aa4b9dbb3a3bb54217accbe1467232756b(LF 150 줄, json functions 순서 그대로)
   - seed 595664131 = int(sha256("IQDebug tuning_v4")[:8], 16)(json 의 seed 와 같음을 다시 셈).
   - 모양 채움 0, 무작위 150. 최종 덮음: A12 5, A15 20, A28 6, A34 10, A35 9, A36 4, B7 10.
3. 자체 점검(엔진 없음): 150 함수, 중복 0. sweep_defs_v1 밖 0, 파일럿·v1b·v2·v3·exclude_confirm 과 겹침 0. 확인 묶음은 sweep_defs_v1 의 여집합이라 겹침 0(confirm_v1.json 은 열지 않음). 116 타깃, 같은 타깃 최대 2.
   - 목록은 구현 세션에 직접 주지 않는다.
4. 예상 엔진·anvil 시간(앞 묶음 실측 기준)
   - 생성: tuning_v2 533 s, tuning_v3 851 s → 10–15 분.
   - 실행(anvil): tv3 613 s, h7 재실행 657–813 s → 11–14 분.
   - 판정 근거 파일·판정은 엔진 없음.
   - 합: 엔진·anvil 25–30 분. 아래 2) 의 deps 재빌드가 필요하면 약 7 분을 더한다.
5. 생성 전에 정해야 할 것(baseline 판단, 검증 세션 결정 필요)
   1) 엔진 판: 지금 작업 트리는 C3 로 Interpreter/Engine.py·engine_api.py·engine_server.py·frontend/src/types/result.ts 가 커밋 eacfab2 와 다르다. 엔진 지문은 3ea4639e638e 이고, deps 415 빌드는 105a0027f912 다(B-49 확인). 그래서 지금 생성하면 StaleBuild 로 멈춘다. tv3 때처럼 gen_sweep _git_check 를 쓰면 폐포 경로 dirty 로도 멈춘다.
   2) 고를 길: (ㄱ) C3 를 커밋하고 deps 를 다시 빌드한 뒤 새 커밋으로 생성한다. (ㄴ) eacfab2 판으로 생성한다(작업 트리를 되돌려야 해서 구현 세션 작업과 부딪친다, 권하지 않음).
      - C3 가 케이스(칸·값·completeness)를 바꾸는지는 구현 세션이 답할 일이다. 바꾸지 않으면 (ㄱ)에서도 생성기 판은 d2-b.14 그대로다.
   3) 연속 셈과의 관계: 구현 세션의 국소 재현이 엔진 결함을 고치면 엔진 판이 다시 바뀐다. 그 전에 tv4 를 돌리면 tv4 는 고치기 전 엔진 판의 묶음이 된다. baseline 의견: 조사 결과 엔진을 고칠지 정해진 뒤에 tv4 를 생성하는 쪽이 판을 덜 섞는다. 다만 tuning 은 결함을 찾는 단계라, 결함 수정이 늦어지면 먼저 돌려도 된다.
   4) 하네스 h7 판(case_v2 a20436478afe·exec_record 5b94db100058·stop-causes af530cf102d2)이 아직 커밋 전이다. tv4 를 이 판으로 돌린다면 그 전에 커밋하면 meta 의 판이 커밋과 맞는다.
   5) CErc20 값 충돌(사용자 결정 대기)은 tv4 를 막지 않는다. 같은 꼴이 나오면 H2 cg2_value_conflict(⑦)로 드러난다.
6. 상태: 검증 요청(2·3), 차례 결정 요청(5).

## B-2026-12-14-54 — 검증 회신 기록(B-53 목록 통과, 보정 1: deps 는 이미 지금 엔진 판), tv4 차례

1. 검증 회신(VERIFY_B-2026-12-14-53 9c3db47755bb): 목록 통과.
   - draw_tuning 을 scratchpad 사본으로 같은 인자로 돌려 tuning_v4.json·sealed 가 바이트 단위로 같다.
   - 150·중복 0·seed·sweep_defs_v1 밖 0·파일럿·v1b·v2·v3·exclude_confirm 겹침 0·116 타깃·최대 2·defs LF 150 줄·json 순서·최종 덮음이 맞다.
2. 보정: B-53 5-1) 의 "deps 415 빌드는 105a0027f912, 지금 생성하면 StaleBuild" 는 틀렸다.
   - 구현 세션이 C3 적용 직후(21:47–21:56) 415 를 다시 빌드했다. baseline 이 다시 보니 415 manifest engine 이 모두 3ea4639e638e 로 지금 엔진 지문과 같다.
   - baseline 의 잘못: B-49(20:08) 때 확인한 값을 다시 보지 않고 옮겨 적었다. 재빌드 7 분은 들지 않는다. 남는 막힘은 gen_sweep _git_check 의 dirty 뿐이다.
   - 슬롯 점검(20:09–21:23)은 재빌드 전이라 105a0027f912 판 그대로였다. B-49·B-51 기록은 바뀌지 않는다.
3. C3 가 케이스를 바꾸는지(검증 세션 비교): I-134 의 t1b 50 C3 엔진 재생성과 필드 단위로 비교해 generator 필드(engine_commit)만 다르고 칸·값·completeness 는 같다. 생성기 판은 d2-b.14 그대로다.
4. 차례(검증 세션 결정, B-53 5-3) 의견과 같음):
   - 지금 엔진 차례는 구현 세션 국소 재현이다.
   - 끝나고 피어 쓰기가 멈추면 검증 세션이 C3·하네스 h7·기록을 커밋·push 한다.
   - 그다음 코어 수정 승인이 오늘 밤 안에 나면 고친 뒤 tv4, 미뤄지면 커밋한 지금 판으로 tv4 를 먼저 돌린다. 시작 신호는 검증 세션이 준다.
5. 상태: 기록 항목. 신호 전까지 엔진·anvil 작업 없음. 커밋을 위해 baseline 쓰기는 이 항목에서 멈춘다.

## B-2026-12-15-01 — 차례 안내 기록(tv4 는 엔진 코어 수정 뒤), AniaLottery forge 확인 준비

1. 검증 세션 안내(2026-12-14 23:2x 뒤):
   - 사용자 결정 원문: 루프 본문 return 값 결함을 "지금 고친다 (추천)". 설명: "구현 세션이 Engine.py를 고치고, 검증 세션이 회귀·재빌드·전후 비교를 확인한 뒤 tuning_v4를 고친 엔진으로 돌린다."
   - 수정·시험·deps 재빌드·비교에 약 1 시간이다. 끝나면 검증 세션이 커밋하고 tv4 시작 신호를 준다. tv4 meta 의 커밋은 고친 엔진 판이다.
   - 현재 커밋 9c1cda3("261214 2322 push"), C3·하네스 h7·기록 포함.
2. tv4 때 같이 할 것(검증 세션 요청): AniaLottery.lotteryDraw 의 tuning_v2 d2-b.14 입력을 실제 실행해 panic 0x32(배열 범위 밖)인지 본다. 구현 세션 판단(LOG_impl, AniaLottery 항목)은 projectUserIndex[10][user] = 180, projectsWhitelist[10] 원소 1 개라 390 행 `projectsWhitelist[10][180]` 이 범위 밖이라는 것이다.
3. baseline 이 미리 본 것(엔진·anvil 없음)
   - baseline 의 tv2 실행(tv2_hfix4·tv2_h7)은 d2-b.13 케이스(cases_tuning_v2)였다. 실제 실행은 184 행 require "Project with this ID does not exist." 에서 revert 했고 panic 이 아니다(n_steps 360). 판정 ⑧ 은 그 실행 기준이다.
   - d2-b.14 는 projects[10].id 를 0 → 1 로 바꿔(LOG_impl, (B) 항목) 184 행을 통과하게 했다. 그래서 191 행 이후 경로는 d2-b.14 입력으로만 실행에서 볼 수 있다. 지금까지 baseline 실행에는 그 입력이 없었다.
   - 입력: evaluation/reviews/runlogs/I-2026-12-14-120/cases_tuning_v2_b14/AniaLottery_2f084b1e/AniaLottery.lotteryDraw__9a0c140e__B0.json b2d424883743(manifest e1c7e5db74c6, d2-b.14).
4. 준비한 명령(엔진 차례가 오면 tv4 와 겹치지 않게 실행): harness 폴더에서 `run_exec_v2.py --sample ../tuning/tuning_v2.json --cases ../../reviews/runlogs/I-2026-12-14-120/cases_tuning_v2_b14 --only ../../reviews/runlogs/B-2026-12-15-01/only_anialottery.txt --first 150 --no-perturb --out tv2b14_ania`.
   - only 파일 evaluation/reviews/runlogs/B-2026-12-15-01/only_anialottery.txt(정의 id 1 줄).
   - 볼 것: exit.kind = revert, panic_code = 0x32, revert 자리가 390 행인지.
5. 상태: 기록 항목. tv4 신호 전까지 엔진·anvil 작업 없음.

## B-2026-12-15-02 — 순서 확정·공유 컴퓨터 알림 기록

1. 검증 세션 순서(B-2026-12-15-01 수신 확인): 구현 세션 코어 수정·검증 → 검증 세션 커밋 → 시작 신호 하나 → (1) tv2b14_ania 1 함수 → (2) tv4 생성 → (3) tv4 실행. 모두 직렬이다. AniaLottery 결과는 tv4 검증 요청에 함께 넣는다. 기대는 panic 0x32 다(VERIFY_I-136 과 같은 설명).
2. 공유 컴퓨터 알림(사용자, 01:12, 검증 세션 전달): 사용자가 이 컴퓨터로 다른 작업을 함께 한다. 끝나는 시각은 모른다.
   - 생성·실행 모두 한 프로세스씩 돌린다. gen_cases.py·run_exec_v2.py 에는 병렬 worker 옵션이 없다. 둘 다 타깃마다 하위 프로세스 하나를 차례로 띄우는 직렬 구조라 그대로 쓴다.
   - 이 시간대에 잰 시간(생성·실행 시간)은 "공유 중 측정" 으로 표시하고 앞 묶음과 시간 비교에 쓰지 않는다.
     - meta.json 은 하네스·생성기가 쓰는 파일이라 고쳐 쓰지 않는다. 대신 같은 이름 옆에 `<이름>.shared_measure.txt` 표시 파일을 둔다. LOG 에도 적는다.
   - 계획에 없는 실행은 하지 않는다.
3. 상태: 기록 항목(신호 대기).

## B-2026-12-15-03 — 시작 신호: AniaLottery b14 실제 실행(panic 0x32 확인), tuning_v4 생성 시작

1. 시작 신호(검증 세션): 코어 수정 D2-46 검증 통과, 커밋 3d9ab37("261215 0143 push"). 엔진·anvil 은 baseline 차례다. 순서는 (1) tv2b14_ania → (2) tv4 생성 → (3) tv4 실행, 모두 직렬이다. 생성기 판은 d2-b.14 그대로다(I-137 생성 표본 58 에서 케이스 불변).
2. 시작 전 확인(01:44:16): HEAD 3d9ab37, 추적 파일 변경 0, anvil·forge·solc·python 0. 엔진 지문 e32a4ad4ff28 = deps 415/415. 입력 b2d424883743·manifest e1c7e5db74c6 이 B-15-01 과 같다.
3. (1) AniaLottery.lotteryDraw, tuning_v2 d2-b.14 입력(공유 중 측정)
   - 명령: B-2026-12-15-01 4 그대로, 하네스 case_v2 a20436478afe·exec_record 5b94db100058·run_exec_v2 551b76eb9e10.
   - 결과 results/exec/tv2b14_ania.jsonl adb3f26d0963, meta d5a87e1367b3, 표시 tv2b14_ania.shared_measure.txt 75175e4f550c(공유 시작 01:12, 실행 01:44:24–01:44:31, 종료 코드 0).
   - H1–H4 모두 ok. exit.kind = panic, panic_code = 0x32, cause target, 자리 AniaLottery.sol 390 행(IfStatement, 14733:104). n_steps 578.
   - 구현 세션 판단(390 행 `projectsWhitelist[10][180]` 범위 밖)과 검증 세션 기대(panic 0x32)대로다. b14 입력의 첫 실행 증거다.
   - 실행이 엔진의 "정상 끝 없음" 과 맞는다. 결함은 생성기 쪽이다. mapping 값(projectUserIndex)을 거쳐 배열 index 로 쓰이는 칸이 배열 길이를 넘는다. 생성기는 d2-b.14 로 동결이라 기록만 한다(구현 세션 기록과 같음).
4. (2) tuning_v4 생성 시작(공유 중 측정)
   - gen_sweep 의 _git_check(HEAD 3d9ab3722a88, 폐포 경로 dirty 0)·_deps_check(e32a4ad4ff28, 415) 통과.
   - 명령(저장소 뿌리, 백그라운드): `gen_cases.py --boundary --defs evaluation/baselines/tuning/tuning_v4.defs.txt --out evaluation/baselines/tuning/cases_tuning_v4 --commit 3d9ab3722a884899f2fb4485a493db612750ff11 --timeout 1800`, env PYTHONIOENCODING=utf-8·IQDEBUG_SOLC_DIR=evaluation/solc·IQDEBUG_GEN_FUNC_TIMEOUT=1200(v3 와 같음).
   - 로그 tuning/cases_tuning_v4.gen.log, 시작·끝 시각 tuning/cases_tuning_v4.gen.start·.gen.end. 한 프로세스 직렬(병렬 옵션 없음).
5. 다음: 생성이 끝나면 (3) `run_exec_v2.py --sample ../tuning/tuning_v4.json --cases ../tuning/cases_tuning_v4 --first 150 --no-perturb --out tv4` 를 돌린다. 그다음 판정 근거 파일(stop-causes-4)과 판정 해시를 만든다.
6. 상태: 기록 항목(생성 중).

## B-2026-12-15-04 — tuning_v4 생성이 메모리 부족으로 멈춤(Claude Code 가 중단), 재시작은 지시 대기

1. 사건: 01:44:51 에 시작한 tuning_v4 생성(B-2026-12-15-03 4)을 Claude Code 가 01:48 무렵 멈췄다. 사유는 "시스템 메모리가 매우 부족함" 이다. 명령 자체의 실패가 아니고, 세션이 쉬는 동안 컴퓨터 전체 메모리가 모자라 백그라운드 작업을 거둔 것이다. 사용자가 01:12 부터 이 컴퓨터로 다른 작업을 함께 하고 있다.
2. 상태(01:49 확인)
   - 남은 python·anvil·forge·solc 프로세스 0. 사용 가능 메모리 약 3.5 GB / 16 GB.
   - gen.log 는 0 바이트다(첫 진행 줄 전). gen.end 는 없다(감싼 명령째로 멈춤).
   - 임시 폴더 tuning/cases_tuning_v4.building 에 10 타깃 폴더가 남았다. 최종 폴더 cases_tuning_v4 는 만들어지지 않았다. gen_cases.py 는 다시 시작할 때 .building 을 먼저 지우므로 손으로 지우지 않았다.
   - AniaLottery 결과(B-15-03 3)는 그 전에 끝나 영향이 없다.
3. 다시 시작하지 않는다. Claude Code 안내가 "요청이 있을 때만 다시 시작" 이고, 공유 중이라 메모리가 여전히 모자랄 수 있다.
   - 다시 시작하면 같은 명령(B-15-03 4)을 그대로 쓴다.
   - 대안: 사용자 작업이 끝난 뒤 돌린다. 또는 생성을 앞으로 당기지 않고 다음 낮 이전(밤) 차례로 미룬다.
4. 상태: 검증 세션·사용자 판단 대기.

## B-2026-12-15-05 — 사용자 결정 기록: tv4 재시작은 사용자 작업이 끝난 뒤

1. 사용자 결정(2026-12-15 01:5x, 검증 세션 전달): 질문 "같은 명령으로 언제 다시 돌릴까요?" 에 선택 "하시는 작업 끝나면 (추천)". 선택지 설명: "끝났다고 말씀해 주시면 그때 baseline에 시작 신호를 보냅니다. 그때까지 엔진·anvil은 아무것도 돌리지 않습니다."
2. 검증 세션 지시: cases_tuning_v4.building 은 그대로 둔다(다시 시작할 때 생성기가 지운다). 중단 경위는 B-15-03·04 에 적힌 대로 둔다.
3. AniaLottery panic 0x32 @390 은 엔진 판단(배열 범위 밖)과 맞다는 검증 세션 확인. tv4 검증 요청 때 같이 본다.
4. 다음: 검증 세션 시작 신호 → B-15-03 4 의 같은 명령으로 생성 → tv4 실행 → 판정 근거 파일. 그 전까지 엔진·anvil 없음.
5. 상태: 기록 항목(신호 대기).

## B-2026-12-15-06 — tv4 시작 신호(사용자 작업 끝), tuning_v4 생성 다시 시작

1. 시작 신호(검증 세션, 새 주소): 사용자가 "하던 작업 끝났어" 라고 알렸다(02:5x). B-15-05 사용자 결정의 조건이 채워졌다. 공유 끝 02:5x(사용자 알림). 이 뒤의 tv4 시간 값에는 shared_measure 표시를 두지 않는다.
2. 시작 전 확인(02:55)
   - HEAD b6760e2("261215 0255 push"), 추적 파일 변경 0. 3d9ab37 과 엔진·evaluation/Dataset 경로 diff 0(엔진 코드는 D2-46 판 그대로).
   - gen_sweep _git_check(b6760e27c4f4, 22 경로 dirty 0)·_deps_check(e32a4ad4ff28, 415) 통과.
   - 여유 메모리 약 5.9 GB, python·anvil·forge·solc 0.
   - 목록 tuning_v4.json 2b0fcc71a336·defs b4135a3b0208 이 B-2026-12-14-53 과 같다.
3. 명령: B-15-03 4 와 같고 --commit 만 b6760e27c4f4835db3933edb974064dea7e7e9d0 이다(검증 세션 지시). 01:44 의 중단 산출물(gen.log 0 바이트·gen.start·.building)은 덮어쓴다. .building 은 생성기가 지운다.
4. AniaLottery(tv2b14_ania)는 끝났고 다시 돌리지 않는다(b6760e2 에 커밋됨).
5. 메모리 부족이 다시 나면 다시 시작하지 않고 바로 알린다.
6. 상태: 기록 항목(생성 중).

## B-2026-12-15-07 — tuning_v4 생성 끝남, tv4 실행 시작

1. 생성(B-15-06 3): 02:56:00–03:08:10(116 타깃 730 s), exit 0. 공유 끝 뒤 측정이다. 메모리 부족 중단은 없었다.
   - 출력: tuning/cases_tuning_v4(manifest b84b5562df33), 로그 cases_tuning_v4.gen.log 39acf5a35e18. generator d2-b.14, engine_commit b6760e2.
   - 요약: 150 함수 stage ok 150, 케이스 150(B0), invalid 0, 상한 도달 0, 케이스 없는 함수 0.
   - engine_check: ok 137, yul_unsupported 13.
   - completeness: full 77, partial 49, unsupported 24(yul 15·eth_transfer 1·library_storage_param 8).
   - 빈칸 by: tool 170, generator 69, unknown 0.
   - evaluate: 최대 92.4 s, 60 s 넘는 함수 3(ve 19837:104:0 85.8 s, ve 21325:465:0 92.4 s, VotingEscrow 9091:438:1 73.9 s), 상한 닿음 0.
2. 생성 보고: `gen_sweep.py report --out tuning/cases_tuning_v4 --dst ../reviews/runlogs/B-2026-12-15-07/gen_report` → evaluation/reviews/runlogs/B-2026-12-15-07/gen_report/report.json 2da801544da8.
   - failed_rows 0. flagged 6 은 모두 base_conflicts 기록이다(criterion_b 위반 0, invalid 0): ABDKMath64x64.exp 1, BSB_StakingSmartStakers.getClaimableAmount 4, BSB_StakingStrongStakers.withdraw2 4, ArthPool.redeemFractionalARTH 1, Babylonian.sqrt 1, MigratableFarmBSC.sync 1. 실행 결과와 함께 본다.
3. 실행: 생성이 끝나고 엔진 프로세스 0 을 확인한 뒤 harness 폴더에서 `run_exec_v2.py --sample ../tuning/tuning_v4.json --cases ../tuning/cases_tuning_v4 --first 150 --no-perturb --out tv4` 를 백그라운드로 시작했다. 로그 results/exec/tv4.log.
   - 하네스 판: case_v2 a20436478afe, exec_record 5b94db100058, run_exec_v2 551b76eb9e10, stop_causes af530cf102d2(h7 판, b6760e2 에 커밋됨).
4. 다음: 끝나면 근거 파일(stop_causes --evidence, stop-causes-4)을 만들고 판정 해시를 먼저 보낸다. 앞 묶음과 겹치는 함수가 없으므로 이어 쓸 판정은 없다.
5. 상태: 기록 항목(실행 중).

## B-2026-12-15-08 — tv4 실행 결과: 하네스 실패 10(새 결함 신호 2), 손 판정 22(판정 해시만) — 검증 요청

1. 실행(B-15-07 3): 03:08:24–03:21:42, done 791.5 s, 종료 코드 0. 공유 끝 뒤 측정이다. 끝난 뒤 python·anvil·forge·solc 0.
   - 출력: results/exec/tv4.jsonl 4e3dc658d22c, .meta.json b69470993a5a, .log 60a3baa80f58.
   - 하네스 판 case_v2 a20436478afe·exec_record 5b94db100058·run_exec_v2 551b76eb9e10. generator d2-b.14, manifest b84b5562df33.
2. 분포(150): normal 112, revert 22, panic 6, H 실패 10.
   - panic 6 은 모두 cause target 이라 자동이다: 0x11 5(①b), 0x32 1(⑥).
   - H 실패 중 기존 종류 8:
     - H3 unimplemented_reached 7: CToken.accrueInterest, Rewards.claimAMPT, Borrowable.borrowInternal, Lendable.balanceOfUnderlying, WrappedPosition.prefundedDeposit·deposit·balanceOfUnderlying.
     - H1 storage_ref_param_external 1: RewardsManager._deposit(struct storage 파라미터). 설계 때 정한 명시적 미지원.
3. 새 결함 신호 2(H 실패라 판정 내용과 무관 — 지금 공개)
   - (A) 하네스 결함: OracleAbstract.readQuoteLower, H1 harness_compile.
     - 하네스가 만든 미구현 stub 이 `override(IOracle, OracleAbstract)` 를 적어 solc 오류 2353("Invalid contract specified in override list: IOracle")이 났다.
     - 원인(case_v2._unimplemented_stubs): 같은 함수를 선언한 모든 기반을 override 목록에 넣는다. OracleAbstract.read·readQuote 는 IOracle 의 같은 함수를 이미 override 하는 미구현 선언이라, 목록에는 OracleAbstract 만 와야 한다. Solidity 는 다른 기반 선언이 이미 덮은 기반을 목록에 넣지 못하게 한다.
     - 고칠 방향: 목록을 다른 선언의 baseFunctions(AST)에 들지 않는 선언의 소유 계약으로만 만든다. 한 개면 `override`, 여럿이면 `override(A, B)` 다.
     - 영향: 지금까지 하네스 작업 폴더의 H.sol 중 여러 소유 계약 override 를 쓴 것은 이 함수 하나뿐이다(work/*/exec_v2/*/src/__harness__/H.sol 전부 확인). 그래서 고쳐도 지금까지 성공한 빌드는 바뀌지 않는다.
   - (B) 생성기 결함(구현 세션 쪽): CErc20.initialize, H2 cg2_receiver_mismatch(판정 기준 보충 (마)를 넓힌 경보).
     - 하네스 경보: CG2 행 `EIP20Interface(underlying).totalSupply()` 의 receiver_address 는 a4(0x…10004)인데, 실제 호출은 a1(0x…10001)로 갔다.
     - 원인(케이스 원문): 대상 코드가 `underlying = underlying_;` 로 저장 칸을 먼저 쓰고 `EIP20Interface(underlying).totalSupply()` 를 부른다. 생성기는 수신자를 진입 시점 저장값(state underlying = a4)으로 풀었다. 호출 시점의 값은 파라미터 underlying_ = a1 이다. 엔진 쪽 칸(@IReturn 문장 키)은 수신자와 무관해 값 60 을 그대로 쓴다. 그래서 엔진 해석과 실행이 다른 수신자를 보게 된다.
     - 하네스는 경보로 멈춰 값을 조용히 엉뚱한 주소에 놓지 않았다. 경보는 의도대로 작동했다.
     - 고칠 쪽은 생성기 수신자 풀기다(호출 앞에서 그 저장 칸을 쓰면 쓴 값을 따르거나, 정할 수 없으면 receiver_address 를 비우고 사유를 단다). 생성기는 d2-b.14 로 동결이고 구현 세션 몫이라, baseline 은 기록·전달만 한다.
   - 연속 셈: 두 신호 모두 새 결함 종류라 tv4 는 연속 셈 0 이다(앞 묶음 tv3 와 이어 연속 0).
4. 손 판정 근거: `stop_causes.py --run tv4 --evidence`(stop-causes-4 af530cf102d2) → evaluation/reviews/runlogs/B-2026-12-15-08/tv4_evidence/evidence.json acedf3b66e78.
   - n 22(revert 22, cause ≠ target 인 panic 0), carried 0(앞 묶음과 겹치는 함수 없음), n_to_judge 22, 원문 못 찾음 0.
5. baseline 손 판정: evaluation/reviews/runlogs/B-2026-12-15-08/baseline_labels_tv4.json sha256 a963402f21c2463d8db92c84b7c6e6927cb493ec26acaa516ef112c5bd3fae93(스크립트 make_baseline_labels_tv4.py b9c1e021ec5c).
   - 내용·분포는 검증 세션 판정 해시를 받은 뒤 공개한다. 손 판정에서 본 결함 후보도 그때 낸다.
6. 같이 넣는 것(검증 세션 요청): AniaLottery b14 실제 실행(B-2026-12-15-03 3) — results/exec/tv2b14_ania.jsonl adb3f26d0963, H1–H4 ok, panic 0x32 cause target, AniaLottery.sol 390 행. 생성 요약·보고는 B-2026-12-15-07.
7. 다음 제안: (A) 하네스 고침은 baseline 몫이다. 검증 세션이 받아들이면 before/ 복사 → 고침 → 이 함수 하나 스모크(엔진 없음, forge·anvil 1–2 분) 순서로 한다. tv4 전체 재실행이 필요한지는 검증 세션이 정한다. 고쳐도 다른 149 함수의 빌드는 바뀌지 않는다(3 영향).
8. 상태: 검증 요청(1–6), (A) 고침 순서 결정 요청(7), (B) 구현 세션 전달 요청.

## B-2026-12-15-09 — tv4 손 판정 해시 교환·공개·대조: 22 건 모두 같음

1. 해시 교환: 검증 세션 판정 evaluation/reviews/evidence/verify/stop_causes_tv4/verify_labels_tv4.json sha256 4757ef8faa8ae4096571c080ff126862bb2a0c924f5b6431c1a9924c437775fb. baseline 이 받은 뒤 파일 해시를 다시 세어 같다. 검증 세션은 판정 전에 baseline 파일을 열지 않았다고 알렸다.
2. 대조(baseline 쪽): 증거 순서 i 와 함수 이름이 22 건 모두 맞물리고, class 가 22 건 모두 같다. 다른 판정 0.
3. baseline 판정 분포(공개): ①a 4(ArthPool.redeemFractionalARTH·ConsiderationInternal._validateOrderAndUpdateStatus·Consideration.matchAdvancedOrders·Consideration.validate), ①b 2(ABDKMath64x64.exp·inv), ② 6(AniaLottery.buy·CToken.transferFrom·Comptroller._become·ERC1155PresetMinterPauser.mint·ERC1155.safeTransferFrom·MigratableFarmBSC.sync), ③ 3(GovernorAlpha.castVote·SupplyLogic.executeSupply·ValidationLogic.validateWithdraw), ⑧ 7(ACLManager.addPoolAdmin·removeBridge·CDaiDelegate._becomeImplementation·MerkleDistributor.updateMerkleRoot·MixOracle.priceMax·Pool.dropReserve·Tribe._delegate).
4. 손 판정에서 본 결함 후보(공개): 새 결함 종류는 없다. 판정이 모두 기존 판례·한계(27-58 비트 연산·반복 자료흐름, 기준점이 잡지 않은 단일 입력 검사, call_index·local_index·dynamic_bytes 빈칸, mock 기본 반환)에 든다.
   - 다만 기준점이 잡지 않은 단일 입력 검사 2 건(MerkleDistributor._updaterVotes[sender][21]: 지역 값 키, Pool.dropReserve: callee 안 외부 반환 == 0)은 tv3 #17 과 같은 ⑧ 이다. 생성기 판 동결 중이라 기록만 한다.
5. 최종 판정 파일(stop_causes --labels 용)과 tv4 최종 분포는 검증 세션의 대조 회신 뒤 만든다. 하네스 실패 10 은 자동 ⑦ 이다.
6. 상태: 검증 세션 대조·(A)(B) 회신 대기. 엔진·anvil 없음.

## B-2026-12-15-10 — 검증 회신 기록(B-15-08·09 통과), tv4 최종 판정, 하네스 (A) 고침(case_v2 fb3868453d09) — 검증 요청

1. 검증 회신(VERIFY_B-2026-12-15-08 8dff944e5e41): 통과. 새 결함 종류 2, 손 판정 22/22 일치.
   - 생성·실행 지문과 수치가 같다.
   - 검증 세션 why 정정: MerkleDistributor 는 생성기 결함 후보가 아니다. 키 distributionNumber 는 직선 자료흐름이라 27-58 기록된 한계(tv3 #17 과 같음)다.
   - (A) 하네스 결함 확인(OracleAbstract 26·63 행 `virtual override` 본문 없는 다시 선언, solc 2353 원문 대조), 고칠 방향 동의. (B) 생성기 결함 확인(CErc20.sol 37–38 행), 검증 세션이 구현 세션에 넘긴다.
   - 순서(검증 세션 결정): 지금 (A) before 복사 → 고침, 지난 묶음 H.sol override 목록이 이 함수 말고는 바뀌지 않음을 anvil 없이 보인다. 엔진·anvil 직렬 순서는 (1) baseline 스모크(readQuoteLower) → (2) 구현 세션 생성기 회귀 → (3) baseline tuning_v4 전체 재생성·이전 판 비교 → (4) 고친 하네스로 tv4 재실행·바뀐 함수만 다시 판정이다. 스모크는 (A) 검증 회신 뒤 돌린다.
   - 연속 수 0. tv5 는 (A)(B) 고친 판으로 뽑는다.
2. tv4 최종 판정: evaluation/reviews/runlogs/B-2026-12-15-10/labels_tv4_final.json a162fcb96be8(make_tv4_final.py 143d51e3036e).
   - baseline 손 판정(B-15-08 a963402f21c2)을 그대로 쓰고 src = agree 로 둔다. MerkleDistributor why 에 "27-58 기록된 한계" 를 덧붙였다(class 그대로).
   - 분포(stop_causes.status): normal 112, ①a 4, ①b 7(자동 0x11 5 + 손 2), ② 6, ③ 3, ⑥ 1, ⑦ 10, ⑧ 7. 합 150.
3. (A) 하네스 고침: case_v2.py a20436478afe → fb3868453d09(CRLF 1,743 줄 유지). 고치기 전 사본 evaluation/reviews/runlogs/B-2026-12-15-10/before/case_v2.py.
   - `_unimplemented_stubs`: 같은 함수 선언들 중 다른 선언의 baseFunctions(AST)에 든 선언(덮인 선언)을 빼고, 남은 선언(살아 있는 선언)만으로 override 목록과 구현·미구현 섞임(stub_override_ambiguous) 판정을 한다.
   - 살아 있는 선언이 하나도 없으면 새 H1 이유 stub_override_cycle 로 멈춘다. 가장 파생된 선언은 늘 살아 있으므로 정상 AST 에서는 닿지 않는 명시적 실패다.
4. anvil·forge·solc 없이 확인: check_stub_override.py 1961fa4d69b4 → check_stub_override.out e637cef5448f.
   - 합성 AST 로 고치기 전·뒤를 비교했다.
     - o1 OracleAbstract 꼴: override(IOracle, OracleAbstract) → override.
     - o2 다이아몬드(두 기반이 따로 선언, 둘 다 살아 있음): override(B, C) 그대로.
     - o3 한 선언: override 그대로.
     - o4 구현 기반을 미구현 선언이 덮음: 전에는 stub_override_ambiguous 로 멈췄고, 이제 stub 하나(override)를 만든다. 같은 원인(덮인 선언까지 본 것)의 다른 모습이다. 지금까지 실행 기록에서 stub_override_ambiguous·stub_none_found 는 0 건이라 바뀐 결과는 없다.
   - 지금까지 하네스 작업 폴더의 H.sol 305 개(t1b·tv2·tv3·tv4·파일럿 함수 폴더) 중 stub 이 있는 파일은 34 개다. stub 줄 123 개가 단일 `override` 이고, override 없는 줄은 0 개다. 목록 override 를 쓴 파일은 OracleAbstract.readQuoteLower 하나다.
   - 새 목록은 옛 목록의 비지 않은 부분집합이다. 그래서 단일 override 줄은 고쳐도 같고, 바뀔 수 있는 곳은 그 한 파일뿐이다.
5. 다음: 검증 회신 뒤 (1) 스모크 — harness 폴더에서 readQuoteLower 한 함수를 `run_exec_v2.py --sample ../tuning/tuning_v4.json --cases ../tuning/cases_tuning_v4 --only <정의 id 파일> --first 150 --no-perturb --out tv4_hfixA_smoke` 로 돌린다(forge·anvil 1–2 분).
6. 상태: 검증 요청(2–4). 엔진·anvil 없음.

## B-2026-12-15-11 — 검증 회신 기록(B-15-10 통과, 보정 없음), (A) 스모크: readQuoteLower 정상 종료

1. 검증 회신(B-15-10): 통과, 보정 없음(작은 항목이라 회신을 기록으로 삼음). case_v2 fb3868453d09·check 1961fa4d69b4·.out e637cef5448f·labels_tv4_final a162fcb96be8 지문 같음. diff(CR 제외)는 docstring 과 386–389 행뿐. 최종 판정 22 건 class 일치, why 차이는 MerkleDistributor 덧붙임 하나. 분포 합 150 맞음.
2. 스모크(엔진 차례 (1)): 03:37:42–03:37:46, harness 폴더에서 `run_exec_v2.py --sample ../tuning/tuning_v4.json --cases ../tuning/cases_tuning_v4 --only ../../reviews/runlogs/B-2026-12-15-11/only_readQuoteLower.txt --first 150 --no-perturb --out tv4_hfixA_smoke`, 종료 코드 0. 끝난 뒤 엔진 프로세스 0.
   - 결과 results/exec/tv4_hfixA_smoke.jsonl 3be2c82a6cae, meta f4563d95800c(case_v2 fb3868453d09).
   - H1–H4 모두 ok, exit normal(반환 0), unimplemented_reached 없음, n_steps 200.
   - 만든 stub: `function read() external view override …`, `function readQuote(uint256 p0) external view override …`(목록 없이 단일 override). tv4 의 H1 harness_compile 이 풀렸다.
   - 반환 0 은 readQuoteLower 가 부르는 `_readAll` 이 본문 없는 virtual(`{}`)이라 (0, 0) 을 돌려주기 때문이다. 원문 그대로의 동작이다.
3. 다음: 엔진 차례는 구현 세션 생성기 회귀((B)) → baseline tuning_v4 전체 재생성·이전 판 비교 → 고친 하네스로 tv4 재실행·바뀐 함수만 다시 판정.
4. 상태: 기록 항목(검증 세션에 결과 알림). 엔진·anvil 없음.

## B-2026-12-15-12 — tv4 재생성 신호(생성기 d2-b.15·하네스 (A)), b14 판 보존, tuning_v4 다시 생성 시작

1. 신호(검증 세션): 생성기 d2-b.15(DECISIONS 27-63, 수신자가 호출 전에 다시 쓰인 상태 변수인 꼴)와 하네스 (A) 고침이 aaedf77 "261215 0505 push" 로 커밋·push 됐다. 구현 세션 I-140~142 통과(t1b 150·파일럿 100 에서 바뀐 함수는 ArthController.setETHGMUOracle receiver_address a2 → a1 하나, CErc20.initialize 는 a1). 엔진 코드는 3d9ab37 그대로, deps 지문 e32a4ad4ff28 그대로. 순서는 (3) 보존·재생성·케이스 비교 → (4) tv4 재실행·함수별 비교. 공유 끝 시간이라 shared_measure 표시 없음.
2. 시작 전 확인(05:06–05:07)
   - HEAD aaedf77d7a60, 추적 파일 변경 0. python·anvil·forge·solc 0, 여유 메모리 약 7.2 GB.
   - gen_sweep 의 _git_check(aaedf77d7a60, 경로 22 개 dirty 0)·_deps_check(e32a4ad4ff28, 415) 통과. base_point VERSION d2-b.15, gen_cases VERSION d2-a.17.
3. b14 판 보존: tuning/cases_tuning_v4 → tuning/cases_tuning_v4_b14(manifest b84b5562df33 그대로, 118 항목), 옆 파일 .gen.log·.gen.start·.gen.end 도 같은 이름으로 옮겼다.
   - 케이스 폴더는 git 이 추적하지 않는다. .gen.log·.gen.start·.gen.end 세 파일은 추적 파일이라, 커밋 때 옛 이름이 지워지고 새 생성의 같은 이름 파일로 바뀌며 _b14 이름 세 파일이 새로 생긴다.
   - 이전 tv4 실행 결과(results/exec/tv4.*)의 meta 는 옛 경로 ../tuning/cases_tuning_v4 를 적고 있다. 그 실행의 입력은 이제 cases_tuning_v4_b14 에 있다.
4. 재생성(저장소 뿌리, 백그라운드, 05:07:06 시작): `gen_cases.py --boundary --defs evaluation/baselines/tuning/tuning_v4.defs.txt --out evaluation/baselines/tuning/cases_tuning_v4 --commit aaedf77d7a60a8ab583c448b73e7976f7ad989a8 --timeout 1800`, env PYTHONIOENCODING=utf-8·IQDEBUG_SOLC_DIR=evaluation/solc·IQDEBUG_GEN_FUNC_TIMEOUT=1200. 목록·명령은 B-15-06 과 같고 --commit 만 다르다.
5. 다음: 생성이 끝나면 b14 판과 케이스 단위로 비교한다(정의 id 별 case 파일 sha256, 다르면 바뀐 칸). 그다음 harness 폴더에서 `run_exec_v2.py --sample ../tuning/tuning_v4.json --cases ../tuning/cases_tuning_v4 --first 150 --no-perturb --out tv4b15` 로 다시 돌리고 tv4 와 함수별로 비교한다.
6. 상태: 기록 항목(생성 중).

## B-2026-12-15-13 — tuning_v4 d2-b.15 생성 끝, b14 판과 케이스 비교: CErc20.initialize 수신자 하나만 바뀜, tv4b15 실행 시작

1. 생성(B-15-12 4): 05:07:06–05:20:56, 종료 코드 0. 끝난 뒤 엔진 프로세스 0.
   - 결과 tuning/cases_tuning_v4: manifest afce3f917918, gen.log d5b23d8a45c4.
   - summary: generator d2-b.15, engine_commit aaedf77d7a60, stage ok 150, invalid 0, completeness full 77·partial 49·unsupported 24, engine_check ok 137·yul_unsupported 13. b14 판과 같다.
2. 케이스 비교: runlogs/B-2026-12-15-12/cmp_cases.py 1025a944a188(LF) → cmp_cases_b14_b15.json 34bd9d03a23a.
   - 짝짓기는 폴더 안 상대 경로, 판 표시(generator.version·generator.engine_commit·base_point.version)는 뺀다. 스크립트를 b14 판 자기 자신과 돌려 150 같음을 먼저 확인했다.
   - 처음 돌렸을 때 150 건 모두 base_point 가 달랐다. 하위 필드를 세어 보니 150 건 모두 version(d2-b.14 → d2-b.15) 하나뿐이라, 이 필드를 판 표시로 빼도록 스크립트를 고쳐 다시 돌렸다(위 해시가 고친 판).
   - 결과: 같음 149, 바뀜 1, 한쪽에만 있음 0. manifest summary(generator·engine_commit·generated·evaluate_time_s 제외)·cases·invalid 차이 0.
   - 바뀐 케이스: CErc20.initialize 의 externals 한 행(CG2, `EIP20Interface(underlying).totalSupply()`, 값 60)에서 receiver_address 가 a4 → a1 로 바뀌었다. 나머지 필드(selector·값·args)는 같다. a1 은 파라미터 underlying_ 의 주소다(검증 세션 기대와 같음).
   - ArthController.setETHGMUOracle(I-140~142 에서 바뀐 다른 함수)은 tv4 표본에 없다.
3. tv4 재실행(엔진 차례 (4)): 05:21 에 harness 폴더에서 `run_exec_v2.py --sample ../tuning/tuning_v4.json --cases ../tuning/cases_tuning_v4 --first 150 --no-perturb --out tv4b15` 를 백그라운드로 시작했다. 로그 results/exec/tv4b15.log. 하네스 판 case_v2 fb3868453d09·exec_record 5b94db100058·run_exec_v2 551b76eb9e10·stop_causes af530cf102d2·common 50096fa4d71f. 이전 tv4 결과는 이름을 바꾸지 않고 그대로 둔다.
4. 실행 비교 도구: runlogs/B-2026-12-15-12/cmp_runs.py f2c7a207baad(LF). function_id 로 짝짓고 sec_function·harness_version·inject_plan 을 뺀 모든 키를 비교한다. tv4 자기 자신과 돌려 150 같음을 확인했다.
5. 상태: 기록 항목(실행 중).

## B-2026-12-15-14 — tv4b15 실행 끝, tv4 와 함수별 비교(바뀜 3), 판정 22 건 이어 쓰기, 블록 시각 미고정 발견

1. 실행(B-15-13 3): 05:21–05:34, done 760.6 s, 종료 코드 0. 끝난 뒤 엔진 프로세스 0.
   - 결과 results/exec/tv4b15.jsonl 12b4846feef5, meta b7de78867484, log 1b3eb44f82f5.
2. tv4 와 함수별 비교: `cmp_runs.py results/exec/tv4.jsonl results/exec/tv4b15.jsonl` → runlogs/B-2026-12-15-12/cmp_runs_tv4_tv4b15.json eaaf3cbed669. 같음 147, 바뀜 3, 한쪽에만 있음 0.
   - OracleAbstract.readQuoteLower: H1_build harness_compile → H1–H4 ok, exit normal, n_steps 200. 하네스 (A) 고침의 효과이고 스모크(B-15-11)와 같다.
   - CErc20.initialize: H2_materialize cg2_receiver_mismatch → H1–H4 ok, exit normal, n_steps 4086. 생성기 (B) 고침(수신자 a4 → a1)의 효과다.
   - ERC721VaultFactory.mint: sstore_seq 한 원소만 다르다(H·exit·n_steps 5042·path_sig 같음). 16 개 쓰기 중 10 번째, 새로 만든 금고 계약의 slot 0x10 에 쓴 값이 0x6b20310c → 0x6b20503a 다. 두 값은 유닉스 시각 2026-12-15 03:10:20 과 05:23:22 로, 각 실행 때의 벽시계 시각이다(차 7,982 초).
     원인: mint 가 `new` 로 만드는 ERC721TokenVault 의 생성자 `lastClaimed = block.timestamp;`(ERC721TokenVault.sol 109 행)다. 케이스 context 는 비어 있다. 엔진은 대상 함수 밖에서 만드는 계약의 생성자를 입력 칸으로 보지 않는다. 그래서 하네스는 덮을 값이 없고, block.timestamp 는 anvil 최신 블록의 값(벽시계)이 된다(case_v2 552–554 행의 evm_mine 블록).
3. 블록 시각 미고정의 범위(tv4b15 150 함수): 실행 opcode 에 TIMESTAMP·NUMBER 가 있는데 케이스 context 에 그 칸이 없는 함수는 이 하나다(TIMESTAMP 1 회, opcode 구분 other = 대상·mock 밖 코드). 대상 코드가 읽는 블록 값은 모두 케이스가 덮었다.
   - 영향: 멈춤 분류·경로는 같고, 기록된 storage 값만 실행 시각에 따라 달라진다. 같은 입력을 다시 돌려도 결과 파일이 바이트 단위로 같지 않다는 재현성 약점이다.
   - 이 판(tv4b15)에서는 처리하지 않는다. 판단 요청은 아래 5 에 적는다.
4. 판정 이어 쓰기(27-45 (아), --carry 규칙)
   - `stop_causes.py --run tv4b15 --evidence`(stop-causes-4 af530cf102d2) → runlogs/B-2026-12-15-13/tv4b15_evidence/evidence.json d949ec6ff0d6. 손 판정 대상 22, 원문 못 찾음 0.
   - `--carry-run tv4` 는 쓰지 못했다. tv4 meta 의 케이스 경로 ../tuning/cases_tuning_v4 에 이제 d2-b.15 판이 있어, 도구가 manifest sha256 불일치로 멈춘다(옳은 멈춤). B-15-12 3 에서 b14 판을 옮긴 결과다.
   - 대신 같은 판단을 직접 확인했다: tv4 증거(B-15-08 acedf3b66e78)와 tv4b15 증거의 케이스 목록 22 가 같고, 케이스별 내용(exit 꼴·문장 원문·감싼 함수·케이스 입력·기준점·sloads·env_calls)이 모두 같다. 최상위에서 다른 것은 run·manifest_sha256·generator·jsonl_sha 뿐이다. 입력이 바뀐 케이스(CErc20.initialize)는 22 건에 없다.
   - 스크립트 runlogs/B-2026-12-15-13/make_tv4b15_final.py 04952d33aa19(LF): 위 세 조건을 assert 로 확인하고, labels_tv4_final(a162fcb96be8)의 22 판정에 carried_from "tv4" 만 더한다. 새 판정 0, 그래서 evidence 해시 교환할 새 판정도 없다.
   - 출력 labels_tv4b15_final.json e03413666d4c.
5. 최종 집계: `stop_causes.py --run tv4b15 --labels …/labels_tv4b15_final.json --out runlogs/B-2026-12-15-13/tv4b15_classes` → classes.jsonl d33b9370c7aa, summary.json 10d5ad9c401c.
   - 분포: normal 114, ①a 4, ①b 7, ② 6, ③ 3, ⑥ 1, ⑦ 8, ⑧ 7(합 150, 손 판정 22·자동 14).
   - tv4 대비 normal +2, ⑦ −2. 남은 H 실패 8 은 알려진 것이다(unimplemented_reached 7, RewardsManager._deposit storage_ref_param_external 1).
6. 판단 요청(검증 세션, 필요하면 사용자)
   - (가) 블록 시각 미고정(3): 결정을 묻는다. 지금 규모는 tv4 150 중 1 함수, 분류 영향 0 이다. 대안은 셋이다.
     ① 그대로 두고 기록만 한다. 실행 기록에 latest_block timestamp 가 이미 남는다(case_v2 1515 행).
     ② 하네스가 기본 블록(case_v2 554 행 evm_mine) 전에 evm_setNextBlockTimestamp 로 고정 값을 놓는다. 케이스가 덮지 않은 시각이 실행마다 같아진다. 하네스 판이 바뀌므로 이미 돈 결과와는 시각 값이 다르다.
     ③ 비교 도구에서 생성 계약 쪽 쓰기 값만 무시한다(근본 수정 아님).
     baseline 판단은 ② 다. 세 도구 비교와 재현 목록에 같은 입력이면 같은 기록이 필요하다. 다만 고정 값을 무엇으로 할지(0 이 아닌 상수 등)와 언제 넣을지는 결정이 필요하다.
   - (나) 새 결함 종류로 셀지: tv4b15 는 tv4 를 다시 돌린 것이라 연속 0 batch 계수는 그대로 0 이다. 셀지 말지는 tv5 계수 전에 정하면 된다.
7. 상태: 검증 요청(1–5), 판단 요청(6). 엔진·anvil 없음.

## B-2026-12-15-15 — 검증 회신 기록(B-15-12~14 통과), 블록 문맥 고정 고침((가) ②): 기준 블록 시각·prevrandao 고정, override 인코딩·적용 확인

1. 검증 회신(VERIFY_B-2026-12-15-12.md 5699a58969b4): B-15-12·13·14 통과.
   - 따로 대조한 결과: 케이스는 같음 149, 바뀜 1. 실행에서 멈춤 꼴이 바뀐 함수는 2, 그 밖 차이는 mint sstore_seq[10][2] 하나. evidence 22 차이 0. 분포 합 150.
   - 검증 세션 결정 (가): ② 로 고친다. 고정 값은 생성기 기본 문맥과 같은 1700000000. 근거는 C-23 재현 목록(같은 입력 = 같은 기록)과 RQ2 같은 환경이고, 케이스가 주지 않은 block.timestamp 는 IQDebug 에서 ⊤ 라 건전성이 깨지지 않는다. 다른 블록 필드도 두 실행에서 다르면 같이 고정한다.
   - 검증 세션 결정 (나): 새 결함 종류로 센다. 연속 수는 이미 0 이고, tv5 를 이 고침 뒤에 뽑는다.
   - 순서: (i) before 복사 → 고침 → 검증 요청, (ii) 회신 뒤 mint 1 함수 두 번 실행, (iii) tv4 전체 재실행·tv4b15 비교.
2. 어느 블록이 대상의 블록 값을 정하는가(코드·실측)
   - 대상 호출은 debug_traceCall(tx, "latest", blockOverrides) 이다. 케이스가 덮지 않은 블록 값은 최신 블록에서 온다. 최신 블록은 deploy_runtime 이 마지막에 캐는 빈 블록(case_v2 옛 554 행 evm_mine)이다. 라이브러리가 있으면 그 앞에 배포 블록이 하나씩 더 있다(link_creation → send_and_mine).
   - 실측: tv4 plan 의 exec_env block.timestamp 1797271714 = latest_block.timestamp 0x6b2030a2, block.number 1. 던질 anvil 에서도 탐침 값이 최신 블록 시각·mixHash 와 같다.
3. 두 실행에서 다른 블록 필드(tv4 대 tv4b15 plan 147 개의 exec_env·latest_block 대조)
   - block.timestamp 122 함수(나머지 25 는 케이스가 시각을 줌), block.prevrandao 147 함수 전부, latest_block.timestamp 147. basefee·gaslimit·coinbase·number·chainid·gasprice·origin 은 같다.
   - 이 셋은 예전에도 알려져 있었다(VERIFY_B-2026-12-13-88 §4, shadow_run.ENV_FIELDS). 다만 plan 비교에서 빼는 것으로만 다뤘고, 실행 결과 자체가 달라지는 경우는 이번 mint 가 처음이다.
4. anvil 1.9.0 실측(던질 anvil, 엔진 없음)
   - --timestamp G 로 띄우면 genesis = G 이고, 그 뒤 블록은 정하지 않으면 G + 지난 벽시계 초다. genesis 블록 hash 는 G 가 같으면 같다(mixHash 0).
   - evm_setNextBlockTimestamp 는 직전 블록보다 작은 값을 거부한다. 그래서 genesis 를 벽시계로 두고 1700000000 을 놓을 수 없다.
   - prevrandao 를 정하는 RPC 가 없다(anvil_setPrevRandao·hardhat_setPrevRandao = Method not found). blockOverrides random 은 먹는다.
   - override 인코딩: random·coinbase 는 고정 길이(32·20 바이트)만 받는다. 짧은 16 진("0x1")은 "odd number of digits" 로 거부된다. 예전 block_overrides 는 hex(int(v)) 라 케이스가 block.prevrandao·difficulty·coinbase 를 주면 H3 RPC 오류가 났을 것이다.
   - difficulty override 는 0x44 에 닿지 않는다(병합 뒤 0x44 = PREVRANDAO).
   - baseFee override 는 gasPrice 0 호출에서 0 으로 바뀐다(하네스는 gasPrice 0). gasLimit·time·number override 는 먹는다.
   - 지금까지 모든 케이스 묶음(cases_b·b9·b10·b11·v2, tuning v1b·v2·v3·v4·v4_b14)의 context 에 prevrandao·difficulty·coinbase·basefee·gaslimit 는 0 건이다. 그래서 위 세 인코딩 문제는 아직 결과에 나타나지 않았다. 생성기 기본 문맥(make_cases.CONTEXT)에는 basefee·difficulty·prevrandao 가 있어, 그 값을 읽는 함수가 나오면 나타난다.
5. 고침(before = runlogs/B-2026-12-15-15/before/ 세 파일, 적용 스크립트 apply_edits.py b3912374654c, diff harness.diff ac0fed6ec157 — 더한 줄 78, 지운 줄 6)
   - common.py 50096fa4d71f → f6678784364a(LF): Anvil(genesis_timestamp=) → `--timestamp`.
   - case_v2.py fb3868453d09 → 5da6db82c6f2(CRLF, 1,799 행)
     - 상수 BASE_BLOCK_TIMESTAMP 1700000000, GENESIS_GAP 86400, BASE_PREVRANDAO 1, OV_PROBE_FIELD. 머리 주석에 근거를 적었다.
     - anvil 을 genesis = BASE − GENESIS_GAP 으로 띄운다. 라이브러리 블록은 pin_next_block_time 으로 직전 블록 + 1 초, 기준 블록은 BASE 로 캔다. 캔 뒤 시각이 BASE 가 아니면 H2 base_block_timestamp_mismatch 로 멈춘다.
     - 케이스 context 가 prevrandao(·difficulty)를 주지 않으면 ov["random"] = 32 바이트 1. 기록 필드 block_harness_default. 기준 실행·mock 라운드·섭동·plan·탐침이 모두 같은 ov 를 쓴다.
     - block_env_check: H2 를 ok 로 두기 직전에 같은 from·value·ov 로 탐침을 불러, 놓은 override 가 실행 환경에 들어갔는지 대조한다. 어긋나면 H2 block_override_not_applied(지금 알려진 경우 baseFee). 스냅샷 안에서 탐침을 놓고 되돌린다.
     - deploy 기록에 base_block_timestamp·genesis_timestamp.
   - exec_record.py 5b94db100058 → fd48c6a9be79(CRLF): block_overrides 가 coinbase 를 20 바이트, random 을 32 바이트로 쓴다. block.difficulty 를 random 으로 놓는다. difficulty·prevrandao 가 다른 값으로 함께 오면 ValueError 를 낸다. 16 진이 아닌 문자열은 예전대로 그대로 넘긴다.
6. 점검(엔진 없음, 던질 anvil 하나): runlogs/B-2026-12-15-15/check_block_ctx.py 10fe5aceb141 → check_block_ctx.out cd7858cde518, 18/18 PASS.
   - 인코딩 8: random·coinbase 길이, 수량 칸 짧은 16 진, chainid·msg.value 제외, difficulty→random, 같은 값 허용·다른 값 거부, 빈 context.
   - anvil 10: genesis 시각, 라이브러리 블록 genesis+1·+2, 기준 블록 1700000000, block_env_check 통과(random 만 / time·number·coinbase·gasLimit), baseFee 는 H2 block_override_not_applied, 탐침 코드 남지 않음, 안쪽 스냅샷 되돌린 뒤 바깥 스냅샷 되돌리기 성공·상태 복원, 덮지 않은 실행 시각 = 1700000000·prevrandao = 1.
7. 영향과 남는 것
   - plan 의 block 이 이제 늘 random 을 담는다. inject_v2 는 plan.block 이 아니라 exec_env 를 기대값으로 쓰므로 도구 쪽 주입 시도는 같다. W2 의 prevrandao 수단 없음(TOOL_NO_MEANS)은 그대로다.
   - 이전 판 결과와 비교하면 덮지 않은 시각을 읽는 함수의 값이 1700000000 으로 바뀐다. 생성기 기준점은 이미 1700000000 을 가정하므로(make_cases.CONTEXT) 엔진 판단과 더 가까워진다. 멈춤 꼴이 바뀌는 함수는 (iii) 에서 다시 판정한다.
   - 남는 비결정: 라이브러리 배포 블록과 기준 블록의 hash 는 mixHash(무작위)에 달려, BLOCKHASH(이전 블록)는 라이브러리가 있을 때 실행마다 다를 수 있다. tv4b15 에서 BLOCKHASH 를 실행한 함수는 0, 라이브러리를 쓴 함수는 8 이다. 기록만 한다.
   - baseFee: 케이스가 block.basefee 를 주면 이제 H2 로 명시적으로 멈춘다(예전엔 조용히 0). gasPrice 를 올려 맞추는 길은 sender 잔고·tx.gasprice 와 얽혀 이번 범위 밖이다. 지금 케이스 0 건이라, 나타나면 그때 결정을 묻는다.
8. 상태: 검증 요청(2–7). 엔진 0, anvil 0(던질 anvil 은 점검 끝에 닫힘).

## B-2026-12-15-16 — 검증 회신 기록(B-15-15 통과), (ii) 첫 mint 실행이 시각 고정 때문에 바뀐 EVM 규칙을 드러냄 → anvil hardfork 명시(osaka), mint 두 번 같은 기록

1. 검증 회신(B-15-15): 통과, 보정 없음(회신을 기록으로 삼음). 지문 case_v2 5da6db82c6f2·exec_record fd48c6a9be79·common f6678784364a·harness.diff ac0fed6ec157·check 10fe5aceb141·.out cd7858cde518 같음. (ii) mint 두 번 → (iii) tv4 전체. (iii) 에서는 기준 시각이 약 1.78e9 → 1.7e9 로 바뀌어 시각을 읽는 함수(timestamp 가 달랐던 122 함수가 후보)의 결과가 바뀔 수 있다. 멈춤 꼴이 바뀐 함수만 다시 손 판정하고 evidence 해시를 먼저 보낸다.
2. (ii) 첫 시도(05:47, case_v2 5da6db82c6f2): `run_exec_v2.py … --only runlogs/B-2026-12-15-16/only_vault_mint.txt(8eb4e5f04cda) --out tv4_blkfix_mint1·2`.
   - 두 번 모두 exit revert(cause target_on_env_value), 문장 2 개(36·38 행), n_steps 1894 였다. tv4b15 는 normal(문장 7) 이었다. 결과 tv4_blkfix_mint1.jsonl e6b8f3a127ee·mint2 23ccb87ffe2a 는 증거로 남긴다.
   - 38 행 `new TokenVault(...)` 앞에서 대상 프레임이 REVERT 없이 끝났다(opcode 기록: 대상 CREATE 0·REVERT 0, other 0).
3. 원인 찾기(던질 anvil, 엔진 없음)
   - 코드 크기·initcode 크기 한도는 아니다. blockOverrides 가 있어도 25,000 B 런타임·50,000 B initcode CREATE 가 된다.
   - 실패한 실행의 plan(prestate·tx·block)을 다시 놓고 돌렸다(replay_mint_plan.py aa84d7d0f60e → .out 9ed83efc5eeb).
     - 기준 시각 1700000000 이면 random 유무와 상관없이 `invalid opcode`(gas 30,000,000 전부)다.
     - 시각을 고정하지 않거나 --hardfork osaka 를 주면 CREATE 가 실행된다. 재현은 실패한 실행이 건드린 계정만 놓아 뒤에서 revert 한다.
   - hf_probe.py 4d2842ce20ad → .out 090532d651ec: anvil 은 --hardfork 가 없으면 블록 시각으로 EVM 규칙을 고른다.
     - 벽시계(2026)·chain 1 과 chain 56: CLZ(Osaka)·MCOPY(Cancun) 유효.
     - genesis 1699913600·chain 1: 둘 다 invalid opcode.
     - --hardfork osaka 를 주면 genesis 1699913600 에서도 둘 다 유효.
   - 결론: 예전 실행은 벽시계 시각 덕분에 Osaka 규칙이었다. 시각을 2023-11 로 고정하자 Cancun 이전 규칙이 되어 solc 0.8.38 코드의 MCOPY 가 무효가 됐다. 시각과 EVM 규칙이 묶여 있던 또 하나의 숨은 의존이다.
   - 하네스 빌드 evmVersion(work/*/exec_v2 build-info 400 개): osaka 304(solc 0.8.38), 그 밖 istanbul·berlin·london 은 옛 solc 빌드다.
4. 고침(before = runlogs/B-2026-12-15-16/before/ 두 파일 = B-15-15 판, apply_edits.py 4882007d6750, diff harness.diff 463869b98d81 — 더한 줄 15, 지운 줄 4)
   - common.py f6678784364a → 141a284dc6ba(LF): Anvil(hardfork=) → `--hardfork`.
   - case_v2.py 5da6db82c6f2 → c48b4f24ebe4(CRLF): 상수 EVM_HARDFORK = "osaka"(근거 주석: 하네스 빌드 evmVersion 이자 예전 실행이 실제로 받은 규칙). 기준 anvil 을 hardfork=EVM_HARDFORK 로 띄우고, deploy 기록에 hardfork 를 남긴다.
   - 점검 check_hardfork.py 512dbbe3e5de → .out f49ca209c7b0: 4/4 PASS(osaka 에서 CLZ·MCOPY 유효, hardfork 를 빼면 둘 다 무효인 대조). check_block_ctx 다시 실행 → .out cd7858cde518(B-15-15 와 바이트 같음, 18/18).
5. (ii) 다시(05:59, case_v2 c48b4f24ebe4·common 141a284dc6ba): `--out tv4_hf_mint1·2`, 둘 다 종료 코드 0, exit normal, 문장 7, mocks 2.
   - 결과 tv4_hf_mint1.jsonl 403a546017a8(meta f0632af875af)·mint2 ded1b6ffdafb.
   - 두 실행 비교 cmp_mint1_mint2.json b6264678dd90: 같음 1(시간·판 필드 제외). inject_plan sha256 도 같고 plan 내용도 같다.
   - sstore_seq[10] = [대상 밖, 0x10, 0x6553f100] 이 두 번 같다(0x6553f100 = 1700000000). exec_env 는 timestamp 1700000000·number 1·prevrandao 1, latest_block 은 (0x1, 0x6553f100).
   - tv4b15 대비 다른 키는 sstore_seq(그 값 하나), block_harness_default, deploy(새 기록 필드)뿐이다. 멈춤 꼴은 같다.
6. 다음: 검증 회신 뒤 (iii) tv4 전체를 c48b4f24ebe4 로 다시 돌린다(`--out tv4hf`). EVM 규칙 고정은 (ii) 를 돌린 뒤 생긴 하네스 변경이라 (iii) 전에 검증을 받는다.
7. 상태: 검증 요청(2–5). 엔진 0, anvil 0.

## B-2026-12-15-17 — 검증 회신 기록(B-15-16 통과), (iii) tv4hf: 멈춤 꼴 바뀜 0·시각 영향 1(mint), 판정 22 이어 쓰기, 도구 주입 실행의 EVM 규칙 확인

1. 검증 회신(B-15-16): 통과, 보정 없음(회신을 기록으로 삼음). 지문 case_v2 c48b4f24ebe4·common 141a284dc6ba·diff 463869b98d81·hf_probe 090532d651ec·check_hardfork f49ca209c7b0·check_block_ctx_rerun cd7858cde518·mint1 403a546017a8·mint2 ded1b6ffdafb 같음. 덧붙일 설명 하나(아래 2)와 도구 주입 실행의 규칙 확인(아래 6)을 요청받았다.
2. replay_mint_plan 재현이 osaka 에서도 "execution reverted" 인 까닭: 재현은 실패한 실행(tv4_blkfix_mint1)의 plan prestate 를 그대로 놓았다. 그 prestate 는 실패 전까지 건드린 계정만 담는다(대상·mock 0x10002·sender·0x0). 두 번째 mock 0x10001(42 행 safeTransferFrom 수신자)과 새 금고 계약의 칸이 없다. 그래서 재현에서는 CREATE 뒤 42 행이 코드 없는 주소를 불러 revert 한다. 실제 하네스는 mock 라운드 3 에서 0x10001 을 놓는다. tv4_hf_mint1 의 prestate 에는 0x10001(코드 550 B)과 금고 계약(칸 14)이 있고, 결과는 normal 이다.
3. (iii) 실행(06:01:25 시작, done 775.8 s, 종료 코드 0, 끝난 뒤 엔진 프로세스 0): harness 폴더에서 `run_exec_v2.py --sample ../tuning/tuning_v4.json --cases ../tuning/cases_tuning_v4 --first 150 --no-perturb --out tv4hf`, case_v2 c48b4f24ebe4·common 141a284dc6ba·exec_record fd48c6a9be79·run_exec_v2 551b76eb9e10·stop_causes af530cf102d2.
   - 결과 results/exec/tv4hf.jsonl c4cc31af63be, meta 9c8983eced49, log fa37da9ad0f5.
4. tv4b15 와 비교
   - cmp_runs.py → runlogs/B-2026-12-15-17/cmp_runs_tv4b15_tv4hf.json 2222219ca684: 같음 1, 바뀜 149. 바뀐 149 의 대부분은 새 기록 필드 때문이다.
   - 나누기 classify_tv4hf.py 48112eafecea → classify_tv4b15_tv4hf.json c0682fd092a6. 새 기록 필드(block_harness_default, deploy 의 base_block_timestamp·genesis_timestamp·hardfork)만 다른 함수는 149 다.
   - 그 밖에 다른 함수는 1 이다. ERC721VaultFactory.mint 의 sstore_seq(slot 0x10 값 0x6b20503a → 0x6553f100) 하나다.
   - 멈춤 꼴(H 첫 실패·exit kind·panic_code·error_string·revert_location·cause)이 바뀐 함수는 0 이다.
   - 기준 시각 변화의 영향 표시: 두 실행 중 하나라도 TIMESTAMP 를 실행했고 케이스 context 에 block.timestamp 가 없는 함수는 1 이다(mint). timestamp 가 달랐던 122 함수 가운데 나머지 121 은 시각을 읽지 않았다.
5. 판정 이어 쓰기(공식 --carry)
   - `stop_causes.py --run tv4hf --evidence --carry runlogs/B-2026-12-15-13/labels_tv4b15_final.json --carry-run tv4b15` → tv4hf_evidence/evidence.json 44e82a14226f. n 22, carried 22, inputs_changed 0, n_to_judge 0. 이번에는 tv4b15 meta 의 케이스 경로가 같은 d2-b.15 판이라 도구로 이을 수 있었다.
   - 증거 내용은 tv4b15 증거와 같다(carried 표시 필드만 다름).
   - make_tv4hf_final.py aa4bf90d930c: carried·inputs_changed·carried_label 이 판정 파일과 같은지 assert 로 확인한다. 출력 labels_tv4hf_final.json 07e84748b94b(새 판정 0). 새로 판정할 것이 없어 evidence 해시 교환도 없다.
   - 최종 집계 tv4hf_classes: classes.jsonl d33b9370c7aa(tv4b15 와 바이트 같음), summary.json d347ab19c284. 분포 normal 114, ①a 4, ①b 7, ② 6, ③ 3, ⑥ 1, ⑦ 8, ⑧ 7.
6. 도구 주입 실행의 EVM 규칙(검증 요청 5): 기준 시각 1700000000 에서 CLZ(Osaka)·MCOPY(Cancun)를 실행해 본다.
   - W1(forge test, inject_v2.w1 과 같은 foundry.toml 꼴): tool_hf_w1.py 0897d25cc196 → .out 61ae75182a06. vm.warp(1700000000)·vm.prevrandao(1) 뒤 둘 다 실행된다. forge config evm_version = osaka 다. 규칙은 시각이 아니라 설정 evm_version 으로 정해진다.
   - W2(anvil + cast call, w2 와 같은 anvil 옵션): tool_hf_w2.py ad59d073fe90 → .out 01f5ad42b9d4. hardfork 없이도 --block.time 1700000000 에서 둘 다 실행된다. anvil 이 genesis(시작 때 벽시계) 시각으로 규칙을 정하고, cast 의 시각 override 는 규칙을 바꾸지 않는다. 같은 까닭으로 예전 하네스에서 케이스가 시각을 준 함수(blockOverrides time)도 Osaka 류 규칙이었다. tv4hf 에서 멈춤 꼴이 바뀐 함수가 0 인 것과 맞다.
   - W3b(Hardhat 3, HH_CONFIG 꼴·initialDate = 목표 시각 − 번호 − 3600): tool_hf_w3b.py e92f3be647ad → .out b3fb8543f45a(작업 폴더 harness/work/_hf_probe_B-2026-12-15-17). 블록 1·시각 1700000000 에서 둘 다 실행된다(Hardhat 기본 hardfork osaka).
   - 결론: 세 도구와 기준 실행이 모두 Osaka 류 규칙이다. 기준 시각 1700000000·prevrandao 1 은 exec_env 로 도구에 넘어가고, W1·W3b 는 그대로 넣고, W2 는 prevrandao 수단이 없다(TOOL_NO_MEANS, 그대로).
   - 남는 차이: W2 는 아직 hardfork 를 명시하지 않아, 규칙이 W2 를 돌리는 날의 벽시계로 정해진다(지금은 Osaka 와 EVM 이 같은 Bpo1, inject_v2 534–535 주석). 기준 실행은 이제 "osaka" 명시다. 같은 이유로 W2 anvil 에도 --hardfork osaka 를 주는 것을 제안한다(inject_v2.w2 한 줄, 판단 요청).
7. 상태: 검증 요청(2–6), 판단 요청(6 의 W2 hardfork 명시). 엔진 0, anvil 0.

## B-2026-12-15-18 — 검증 회신 기록(B-15-17 통과), W2 hardfork 명시(탐침은 신호 대기), Bpo1→osaka 기록·blob opcode 0, tuning_v5 뽑음

1. 검증 회신(B-15-17): 통과, 보정 없음(회신을 기록으로 삼음).
   - 따로 대조한 결과: 멈춤 꼴이 바뀐 함수 0, sstore_seq 가 다른 함수는 mint 하나. deploy.hardfork osaka(기록 없는 1 행은 배포 전 H1 storage_ref_param_external). carry evidence 44e82a14226f·classes d33b9370c7aa 같음.
   - 검증 세션 결정: W2 anvil 에 --hardfork osaka 를 준다. 근거는 기준 실행·W1·W3b 와 같은 규칙, 그리고 실행 날짜에 따라 규칙이 바뀌지 않게 하려는 것이다.
   - 정정(검증 세션, 바로 뒤): 엔진 차례를 구현 세션 국소 재현(slot dropped 19)에 줬다. W2 탐침(anvil)은 신호 뒤에 돌리고, 지금은 코드 고침과 목록 뽑기만 한다.
2. W2 고침(before = runlogs/B-2026-12-15-18/before/inject_v2.py 38e4a738896b, diff inject_v2.diff 3b4468f87adf)
   - inject_v2.py 38e4a738896b → d3f481643c1a(CRLF).
   - 상수 W2_HARDFORK = "osaka" 를 TOOL_NO_MEANS 아래에 둔다. inject_v2 는 case_v2 를 import 하지 않으므로 값을 따로 두고, 두 값이 같은지는 점검이 본다.
   - w2() 의 anvil 을 hardfork=W2_HARDFORK 로 띄운다(근거 주석 포함).
   - 점검 check_w2_hardfork.py 279f5e69f8b5 의 정적 부분(엔진·anvil 없음) → check_w2_hardfork_static.out 5be94c3415b7, 2/2 PASS. W2_HARDFORK == case_v2.EVM_HARDFORK == "osaka" 이고, w2() 소스가 hardfork=W2_HARDFORK 로 anvil 을 띄운다.
   - --probe 부분(anvil 하나: 명령줄 --hardfork osaka, --block.time 1700000000 에서 CLZ·MCOPY 실행)은 검증 세션 신호 뒤 돌린다.
3. 기록: 기준 실행의 EVM 규칙은 예전 Bpo1 이었고 이제 osaka 다.
   - 예전에는 anvil 1.9.0 이 --hardfork 없이 벽시계(2026) 시각으로 규칙을 골랐다(inject_v2 534–535 주석, B-15-16 hf_probe). Bpo1 은 EVM 이 Osaka 와 같고, blob 관련 값(blob 기본 수수료 매개변수 등)만 다르다.
   - 데이터셋 정적 세기(엔진 없음): evaluation/Dataset/norm_sources 의 .sol 2,387 파일(폴더 416)에서 blobhash·blobbasefee(대소문자 무시, "blob" 전체 검색 포함)는 0 건이다. 하네스가 만드는 H.sol 305 개에서도 0 건이다. inject_v2 의 "blob" 은 W1 생성 코드의 bytes 변수 이름이다(opcode 아님).
   - 따라서 BLOBHASH·BLOBBASEFEE 를 읽는 함수는 없고, Bpo1→osaka 변화는 결과에 영향이 없다.
4. tuning_v5 뽑기(엔진 없음): baselines 폴더에서 `tuning/draw_tuning.py --n 5 --size 150 --shapes A12_yul_env_global A15_crypto_precision A28_memory_copy_key A34_try_catch A35_new_contract A36_this_call B7_external_library --prior-batch tuning/tuning_v1b.json tuning/tuning_v2.json tuning/tuning_v3.json tuning/tuning_v4.json --exclude-defs sealed/exclude_confirm.txt`. draw_tuning 8983baa5960b 그대로이고, tuning_v4 규칙에 앞 묶음 v4 를 더했다.
   - tuning/tuning_v5.json sha256 52c016adad4b21904a1aff7feed6c341f9e08d04b2656d5503b3d4d78d3fe16d
   - sealed/tuning_v5.sealed.json sha256 1a9ba5565141e64470b7ef0c47b6cbdadb48e5a068437d0f38db41afaabcac4c(봉인)
   - tuning/tuning_v5.defs.txt sha256 657a47749fe3920e5b5aa185d401a420cc9714ff8274e5403a03d0b71e6191c4(LF 150 줄, json functions 순서 그대로)
   - seed 1354872983 = int(sha256("IQDebug tuning_v5")[:8], 16)(json 의 seed 와 같음을 다시 셈).
   - 모양 채움 0, 무작위 150. 최종 덮음: A12 7, A15 29, A28 6, A34 11, A35 11, A36 4, B7 12. 이번 묶음 안 모양 함수는 A12 2·A15 9·A34 1·A35 2·B7 2 다.
5. 자체 점검(엔진 없음): 150 함수, 중복 0. sweep_defs_v1 밖 0, 파일럿·v1b·v2·v3·v4·exclude_confirm 과 겹침 0. 확인 묶음은 sweep_defs_v1 의 여집합이라 겹침 0(confirm_v1.json 은 열지 않음). 109 타깃(정의 id 의 파일 경로 기준, v4 는 같은 기준으로 116), 같은 타깃 최대 2(json max_per_tid_in_batch 2 와 같음).
   - 점검 중 처음에는 정의 id 첫 칸(저장소)으로 세어 "49 타깃·최대 21" 이 나왔다. 기준을 잘못 잡은 것이라 파일 경로로 다시 셌다.
   - 목록은 구현 세션에 직접 주지 않는다.
6. 다음: 구현 세션 국소 재현이 끝나고 검증 세션 신호가 오면 (1) W2 탐침(--probe) → (2) tuning_v5 생성 → 실행 순서다. 생성 명령은 B-15-12 4 와 같은 꼴(--defs tuning_v5.defs.txt, --out cases_tuning_v5, --commit 그때 HEAD)이다.
7. 상태: 검증 요청(2–5). 엔진 0, anvil 0.

## B-2026-12-15-19 — 검증 회신 기록(B-15-18 통과), W2 탐침(anvil 한 번) 5/5, tv5 생성은 보류

1. 검증 회신(VERIFY_B-2026-12-15-18.md): 통과, 보정 없음.
   - W2 diff 3b4468f87adf 는 상수와 anvil 인자 한 줄뿐이다.
   - blob 0 파일은 검증 세션이 다시 셌다.
   - tuning_v5 는 scratchpad 에서 같은 인자로 다시 뽑아 json 52c016adad4b·sealed 1a9ba5565141 이 바이트까지 같다. seed·겹침 0·109 타깃·최대 2·defs 순서·LF·최종 덮음도 확인됐다.
2. 신호(검증 세션, 06:22): 구현 세션 국소 재현이 끝났다(엔진 0). W2 탐침만 돌리고 tv5 생성은 아직 하지 않는다.
   - 까닭: 구현 세션이 slot dropped 19 의 원인(engine_api 포인터 묶음이 포인터를 거침)과 고칠 안을 내 사용자 결정을 묻는 중이다.
   - 고치면 슬롯 도출이 바뀌어 생성기 출력이 달라진다. 그래서 tv5 는 그 뒤에 뽑아야 세 묶음 동안 생성기 불변 규칙을 지킨다.
   - 고치기로 하면 baseline 차례로 정적 슬롯 점검 재sweep(2,503, 약 75 분)이 들어갈 수 있다.
3. W2 탐침(06:23:57–06:23:59, 시작 전 엔진 프로세스 0, 끝난 뒤 anvil 0): `check_w2_hardfork.py baselines/harness --probe`(279f5e69f8b5, inject_v2 d3f481643c1a) → runlogs/B-2026-12-15-18/check_w2_hardfork_probe.out b3bb8db6de8a, 5/5 PASS.
   - 정적 2: W2_HARDFORK == case_v2.EVM_HARDFORK == "osaka", w2() 가 hardfork=W2_HARDFORK 로 anvil 을 띄운다.
   - anvil 명령줄: --chain-id 1 --disable-code-size-limit --hardfork osaka --gas-limit 30000000 --block-base-fee-per-gas 0(w2 와 같은 옵션).
   - cast call --block.time 1700000000 --block.number 1 에서 CLZ 반환 0xff(= clz(1) = 255, 바른 값), MCOPY 실행 성공.
4. 다음: 검증 세션 커밋 → slot dropped 19 결정·고침에 따라 (재sweep) → tv5 생성(그때 HEAD) → 실행. 그때까지 엔진·anvil 없음.
5. 상태: 검증 요청(3).

## B-2026-12-15-20 — 검증 회신 기록(B-15-19 통과), slot dropped 19 결정 대기

1. 검증 회신(13:33 받음, 회신 메시지를 기록으로 삼음): B-2026-12-15-19 통과, 보정 없음. 탐침 출력 b3bb8db6de8a 의 5/5 PASS, anvil 명령줄의 --hardfork osaka, 시각 1700000000 에서 CLZ 0xff·MCOPY 실행이 확인됐다.
2. slot dropped 19: 검증 세션이 사용자에게 설명을 더 드리는 중이라 결정이 아직이다. 그때까지 엔진·anvil 을 쓰지 않는다.
3. 커밋은 결정 뒤에 검증 세션이 한 번에 한다(B-15-12..20 과 미커밋 하네스·결과·runlogs 포함).
4. 다음: 결정·고침에 따라 (정적 슬롯 점검 재sweep 2,503, 약 75 분) → tv5 생성(그때 HEAD) → 실행. 모두 신호를 받은 뒤.
5. 상태: 기록만(검증 요청 없음). 엔진 0, anvil 0.

## B-2026-12-15-21 — 사용자 결정 기록(slot dropped 19 고침), 재sweep 실행·비교 스크립트 미리 씀(엔진 없음) — 검증 요청

1. 사용자 결정(검증 세션 전달, 2026-12-15 06:5x 검증 세션 창): slot dropped 19 의 포인터 묶음 문제를 "고친다(추천)". 별명의 별명도 끝까지 따라가 상태 변수 칸을 만든다(engine_api 약 45 줄, 코어 아님). 생성기 판 올리기·영향 함수 재생성·2,503 칸 점검 재실행이 따르고, tuning_v5 는 그 뒤에 만든다.
2. 순서(검증 세션): 구현 세션 고침·시험·250 비교 → 검증 → 검증 세션 커밋 → baseline 정적 슬롯 점검 재sweep(2,503, slot_audit 판은 그때 정함, 약 75 분) → 검증 → tv5 생성·실행. 재sweep 은 11:00 공유 시간에 걸칠 수 있어 시작 시각은 검증 세션이 판단한다. 그때까지 엔진·anvil 없음.
3. 미리 쓴 것(evaluation/reviews/runlogs/B-2026-12-15-21/, 모두 LF)
   - pre_check.py 649c37179901: 엔진을 돌리지 않는 사전 점검. --out 이 이미 있음, --commit ≠ HEAD, 엔진 경로(Parser·Analyzer·Interpreter·Domain·Utils·Dependencies·engine_api.py)와 slot_audit.py 의 import 폐포 .py 의 미추적·미커밋 변경, deps 415 빌드의 StaleBuild·읽기 실패 중 하나라도 있으면 exit 1. HEAD·slot_audit sha·AUDIT_VERSION·폐포 파일 sha·엔진 지문을 JSON 으로 남긴다.
     - 폐포는 import 를 따라 자동으로 정한다(gen_sweep _gen_closure 와 같은 방식, 손 목록 아님). 지금 9 파일: compile_survey·f0_measure·make_cases·normalize_source·slot_audit·storage_paths·verify_normalize·z3_plan, 그리고 temp/test_nav_symmetry.py(f0_measure 287 행 함수 안 import).
   - run_sweep.sh c13b49103cc2: 인자 <AUDIT 판> <HEAD 앞자리> <기록 폴더>. pre_check 통과·AUDIT_VERSION 일치를 확인한 뒤 B-2026-12-14-49 3 과 같은 명령(`slot_audit.py --defs evaluation/baselines/sealed/sweep_defs_v1.txt`, IQDEBUG_SOLC_DIR=evaluation/solc)을 출력 이름만 evaluation/baselines/sealed/slot_audit_<판>_sweep.json 으로 바꿔 돌린다. start·end·stdout(끝에 exit)·out.sha256 을 기록 폴더에 남긴다.
   - cmp_audit.py b9651bd67f40: v6 sweep(951f1b2db578)과 새 결과를 definition_id 로 짝지어 비교. 정의 id 집합이 다르면 멈춘다. 함수마다 status·칸 수(slots)·kind 별 기록 수·dropped/covered_refs/spurious/runtime_unsupported 기록 집합(열쇠 kind·fn·text, detail 만 바뀐 것은 따로 셈)을 본다. dropped 19(B-14-51 목록 81dc6f715a34)는 함수마다 기록 수 옛/새와 sweep_v2 completeness 별 cleared/left 를 센다. 정의 id 가 든 세부는 sealed/ 로, 수만 든 사본은 runlogs 로 쓴다.
   - 한계: 감사 결과에는 칸 이름 목록이 없고 칸 수만 있다. 그래서 "칸이 바뀐 함수" 는 칸 수가 바뀐 함수다. 칸 이름이 바뀌고 수가 같으면 이 비교로는 안 보인다(생성기 쪽 250 비교·재생성 비교가 덮을 일).
4. 자체 시험(엔진 없음)
   - cmp_audit 를 v6 와 v6 자신으로 돌림: 바뀐 함수 0, dropped 19 기록 202 → 202, completeness full 10·partial 1·unsupported 8 모두 left. 수 사본 selftest_cmp_v6_v6_counts.json 2c264329d6ed(definition_id 0 건).
   - pre_check 를 지금 HEAD aaedf77 로 돌림: exit 1, 오류 "커밋되지 않은 변경: M engine_api.py" 하나(구현 세션이 고치는 중이라 바른 멈춤). slot_audit 84851af9eef7·v6, 엔진 지문 e32a4ad4ff28, deps 415·stale 0·missing 0. 출력 selftest_pre_check.out 5d412d46d97b. 시험용 출력 파일은 만들어지지 않았다.
   - 참고: deps 엔진 지문은 engine_api.py 를 덮지 않는다(engine_api 가 바뀐 지금도 stale 0). 그래서 engine_api 고침 뒤 deps 재빌드는 필요 없고, 실행 코드와 커밋의 일치는 pre_check 의 git 검사가 맡는다.
   - 같은 때 git 상 evaluation/Dataset/base_point.py 도 미커밋 변경(구현 세션 작업)이다. slot_audit 폐포에는 없지만 tv5 생성 전 _git_check 가 잡는다.
5. 다음: 신호를 받으면 `bash evaluation/reviews/runlogs/B-2026-12-15-21/run_sweep.sh <판> <HEAD> evaluation/reviews/runlogs/<그때 B번호>` → cmp_audit → 2,503 기준 요약 보고.
6. 상태: 검증 요청(3–4). 엔진 0, anvil 0.

## B-2026-12-15-22 — 검증 회신 기록(B-15-21 통과), 사용자 결정: 재sweep·tv5 는 20:00 이후

1. 검증 회신(회신 메시지를 기록으로 삼음): B-2026-12-15-21 통과, 보정 없음. 스크립트 셋(pre_check 649c37179901·run_sweep c13b49103cc2·cmp_audit b9651bd67f40)과 자체 시험 둘(v6↔v6 바뀜 0·dropped 202→202, 미커밋 변경 시 pre_check exit 1)이 확인됐다. "칸 바뀜 = 칸 수 변화" 한계 기록에 동의, dropped 19 cleared/left 와 kind 수 변화로 충분하다.
2. 사용자 결정(검증 세션 전달, 2026-12-15 13:4x): "시험만 지금, 나머지 밤 (추천)". 회귀 시험과 250 개 비교(40–60 분, 한 프로세스)만 지금 구현 세션이 돌리고, 2,503 칸 점검 재sweep 과 tuning_v5 는 20:00 이후에 돌린다.
3. 순서: 구현 세션 엔진 시험 → 검증 → 검증 세션 커밋 → 20:00 이후 baseline 재sweep(약 75 분, run_sweep.sh) → 검증 → tv5 생성·실행. 그때까지 엔진·anvil 없음.
4. 상태: 기록 항목(검증 요청 없음). 엔진 0, anvil 0.

## B-2026-12-15-23 — 알림 기록(슬롯 고침 d2-b.16 커밋 35ea1bb), run_sweep 출력 이름 겹침 고침, pre_check 마른 실행 통과 — 검증 요청

1. 알림(검증 세션): 슬롯 고침(d2-b.16, DECISIONS 27-64)이 시험·250 비교를 통과했다. 하네스 블록 문맥·hardfork·W2 고침과 기록을 모두 35ea1bb "261215 1504 push" 로 커밋·push, 작업 트리 깨끗.
   - 250 비교: 바뀐 함수는 GovernorAlpha(Fei) castVoteBySig 하나(full → partial, receipts[signatory] 빈칸 사유 local_index). 키가 msg.sender 인 castVote 꼴은 250 안에 없어 2,503 재sweep 에서 본다.
   - 20:00 이후 신호 → pre_check(HEAD 35ea1bb, 미커밋 0) → run_sweep → cmp_audit → 검증 요청. 재sweep 검증 뒤 tv5 생성(--commit 그때 HEAD)·실행. 그때까지 엔진·anvil 없음.
2. 확인(git·파일만): HEAD 35ea1bb, git status 빈 결과. aaedf77→35ea1bb 에서 engine_api.py 만 +61 줄이고 slot_audit.py·f0_measure.py 는 그대로다. slot_audit.py 84851af9eef7, AUDIT_VERSION v6 그대로. engine_api.py 358ad0257c1a(B-21 자체 시험 때 미커밋 상태와 같은 바이트).
3. 고침: run_sweep.sh 출력 이름 겹침.
   - 문제: 감사 판이 v6 그대로라 `run_sweep.sh v6 …` 의 출력 이름이 옛 결과 sealed/slot_audit_v6_sweep.json 과 같아진다. pre_check 가 "--out 이 이미 있다" 로 멈췄을 것이다(덮어쓰기는 일어나지 않지만 실행이 안 된다). B-21 에서 판이 오를 것으로만 보고 이 경우를 놓쳤다.
   - 고침: 넷째 인자 <이름 꼬리>(선택)를 더했다. OUT = sealed/slot_audit_${VER}${TAG}_sweep.json. 이번 실행은 `v6 35ea1bb <기록 폴더> _b16` → sealed/slot_audit_v6_b16_sweep.json.
   - before: runlogs/B-2026-12-15-23/before/run_sweep.sh(c13b49103cc2), diff run_sweep.diff b8620a481bdd(주석 1 줄 + 두 줄 바꿈), 새 run_sweep.sh 46e167d5d94b(LF, bash -n 통과).
4. pre_check 마른 실행(엔진 없음): `pre_check.py --out evaluation/baselines/sealed/slot_audit_v6_b16_sweep.json --commit 35ea1bb` → exit 0, errors 없음. HEAD 35ea1bb, v6, engine_api 358ad0257c1a, 엔진 지문 e32a4ad4ff28, deps 415·stale 0·missing 0. 출력 runlogs/B-2026-12-15-23/pre_check_dry.out cdca55c28515. 20:00 실행 때 run_sweep 이 다시 돈다.
5. 20:00 이후 신호 때 명령(저장소 뿌리에서): `bash evaluation/reviews/runlogs/B-2026-12-15-21/run_sweep.sh v6 35ea1bb evaluation/reviews/runlogs/<그때 B번호> _b16`, 이어 cmp_audit(--new sealed/slot_audit_v6_b16_sweep.json, --out-sealed sealed/slot_audit_cmp_v6_v6b16.json, --out-counts runlogs/<그때 B번호>/cmp_v6_v6b16_counts.json).
6. 상태: 검증 요청(2–4). 엔진 0, anvil 0.

## B-2026-12-15-24 — 검증 회신 기록(B-15-23 통과), pre_check 검사 범위 바로잡기

1. 검증 회신(회신 메시지를 기록으로 삼음): B-2026-12-15-23 통과, 보정 없음. run_sweep diff b8620a481bdd 는 넷째 인자 TAG 와 출력 경로 한 줄뿐이고, 새 run_sweep.sh 46e167d5d94b·pre_check_dry.out cdca55c28515(exit 0, errors 0, deps stale 0, 출력 sealed/slot_audit_v6_b16_sweep.json)이 확인됐다.
2. 검증 세션은 20:00 신호 전에 한 번 더 커밋하고, 신호 때 HEAD 를 다시 알린다.
3. 바로잡기(사실 기록, 판단 아님): 검증 회신은 "pre_check 는 미커밋 변경이 있으면 멈추기 때문에" 다시 커밋한다고 적었다. pre_check 가 보는 범위는 엔진 경로(Parser·Analyzer·Interpreter·Domain·Utils·Dependencies·engine_api.py)와 slot_audit.py import 폐포 9 파일뿐이다. runlogs 의 run_sweep.sh·LOG·하네스는 보지 않으므로, 커밋하지 않아도 pre_check 는 멈추지 않는다. 다시 커밋하는 것은 실행 스크립트를 기록으로 남기는 데 좋으니 그대로 둔다. 다만 신호 때의 --commit 은 새 HEAD 여야 pre_check 가 통과한다.
4. 상태: 기록 항목(검증 요청 없음). 엔진 0, anvil 0.

## B-2026-12-15-25 — 재sweep 시작 신호(사용자 결정), 정적 슬롯 점검 2,503 재실행 시작(공유 중)

1. 신호(검증 세션 전달, 사용자 결정 2026-12-15 15:1x): 질문 "지금 칸 점검 재실행과 tuning_v5 를 바로 시작할까요?" 에 "일단 칸 점검부터 하자 tuning_v5는 상황 봐서 요청할게". tv5 는 사용자가 따로 요청할 때 신호를 받는다.
   - 커밋 aee533a "261215 1510 push"(run_sweep.sh TAG 수정·LOG 포함), 작업 트리 깨끗. 엔진 코드·slot_audit 은 35ea1bb 와 같다.
   - 사용자가 컴퓨터를 함께 쓰는 시간(15:10, 여유 메모리 6.5 GB): 한 프로세스씩, 시간 값에 "공유 중 측정" 표시, 메모리 부족으로 거둬지면 다시 시작하지 않고 바로 알린다.
2. 시작 전 확인(15:10:22): HEAD aee533ad5037, git status 빈 결과, run_sweep.sh 46e167d5d94b. python·anvil·forge 프로세스 0.
3. 실행: `bash evaluation/reviews/runlogs/B-2026-12-15-21/run_sweep.sh v6 aee533ad50371b7aab4dda16f550147a81d99a8e evaluation/reviews/runlogs/B-2026-12-15-25 _b16`(저장소 뿌리에서).
   - pre_check 통과(errors 없음), 출력 runlogs/B-2026-12-15-25/pre_check.out.
   - slot_audit 시작 15:10:27. 출력 evaluation/baselines/sealed/slot_audit_v6_b16_sweep.json. slot_audit 은 타깃마다 워커 하나를 차례로 띄우므로 병렬은 없다(부모 하나 + 워커 하나).
   - 지난 v6 전수는 4,478 s(밤, 혼자). 이번 시간 값은 공유 중 측정이다.
4. 끝나면 cmp_audit(v6 951f1b2db578 대비) → 2,503 기준 요약 → 검증 요청.
5. 상태: 정적 슬롯 점검 진행 중(엔진 사용 중), anvil 0.

## B-2026-12-15-26 — 정적 슬롯 점검 재sweep(d2-b.16) 끝: dropped 19 → 8 함수, 202 → 158 기록, 바뀐 함수 11 개 모두 dropped 19 안 — 검증 요청

1. 실행 중 받은 알림(검증 세션 전달): 사용자가 곧 다른 작업을 시작하면 여유 메모리가 6.5 GB 아래로 떨어질 수 있다. 검증 세션이 30 초마다 보고 알린다. 알림 기준은 처음 2.5 GB 였고, 사용자 요청으로 1.5 GB 로 낮췄다. 실행 중 알림은 오지 않았다.
2. 실행: 15:10:27 시작, 16:12:49 끝, sec 3,741(공유 중 측정 — 사용자와 컴퓨터를 함께 쓰는 시간, 밤 v6 4,478 s 와 바로 견주지 않는다). exit 0, 2,503 모두 status ok. 끝난 뒤 python·anvil 0.
   - 출력 evaluation/baselines/sealed/slot_audit_v6_b16_sweep.json 7b14f4891e49, 표준 출력·start·end·pre_check.out·out.sha256 은 runlogs/B-2026-12-15-25/.
   - 코드: HEAD aee533a(엔진·slot_audit 은 35ea1bb 와 같음), slot_audit 84851af9eef7 v6, 생성기 판 d2-b.16(DECISIONS 27-64).
3. 비교(cmp_audit b9651bd67f40, v6 951f1b2db578 대비): sealed/slot_audit_cmp_v6_v6b16.json 2ad3244d9d9e(정의 id 포함), 수 사본 runlogs/B-2026-12-15-25/cmp_v6_v6b16_counts.json 516f12e68307(definition_id 0 건).
   - summary: functions_with_dropped 19 → 8, dropped_storage_ref 202 → 158(−44), slot 6,849 → 6,879(+30), container 647 → 650(+3). 다른 kind 10 개는 같다.
   - 바뀐 함수 11, 모두 dropped 19 안이다(changed_outside_dropped19 0). 19 밖 2,484 함수는 칸 수·kind 수·기록 집합이 모두 같다.
4. dropped 19 결과(B-2026-12-14-51 4 의 세 꼴)
   - (가) Governor 10 함수: 모두 cleared. 함수마다 dropped 4 → 0, slot +3(receipt.hasVoted·support·votes 에 해당하는 칸 3 개, receipt 자체의 dropped 1 은 칸이 아니라 덮임으로 정리), 칸 수 +3. Compound GovernorAlpha castVote·castVoteBySig·_castVote, Fei GovernorAlpha 같은 셋, GovernorBravoDelegate castVote·castVoteWithReason·castVoteBySig·castVoteInternal.
     - 대상 자신의 깊이 0(_castVote·castVoteInternal, B-51 에서 I39 설명 밖이라 적은 것)도 cleared 다.
   - (다) Citrus TimeLock.release: cleared. dropped 4 → 0, container 0 → 3, 칸 수는 그대로(container 기록은 칸 수에 들지 않음). B-52 의 "케이스에 같은 배열 원소 칸이 이미 있음" 과 맞는다 — 감사가 이제 그 배열을 칸으로 본다.
   - (나) Aave V3 8 함수: 모두 그대로 남음(기록 158, 함수별 dropped·칸 수·kind 수·기록 집합 모두 같음). 꼴은 라이브러리 storage 파라미터 reserve(cands [])·callee 반복 안 currentReserve 로, 이번 고침(지역 포인터의 지역 포인터)의 대상이 아니다. 8 함수 모두 sweep_v2 unsupported 라 말없이 full 후보가 아니다.
   - completeness(sweep_v2 기준) 별: full 10 cleared, partial 1 cleared, unsupported 8 left.
5. 판단(baseline): 고침이 겨눈 꼴(가)·(다)는 전수에서 모두 사라졌고, 다른 함수의 감사 결과는 바뀌지 않았다. 남은 (나) 8 함수를 어떻게 다룰지(한계로 둘지, 고칠지)는 baseline 이 정할 일이 아니다. 구현 세션·사용자 몫으로 올린다.
   - 이 감사는 칸 이름이 아니라 칸 수만 본다(B-21 3 한계). Governor 의 새 칸 3 개가 receipt 필드라는 것은 kind·수에서 미루어 본 것이고, 칸 이름은 생성기 재생성 비교가 확인할 일이다.
6. 상태: 검증 요청(2–5). 엔진 작업 끝, 엔진 0, anvil 0. tv5 는 사용자 요청·신호를 기다린다.
7. 바로잡기(같은 항목 안, 덧붙임): 4 (가) 의 "receipt 자체의 dropped 1 은 칸이 아니라 덮임으로 정리" 는 확인하지 않고 쓴 추측이다. 거둔다.
   - 확인한 사실: Governor 함수마다 사라진 dropped 기록은 receipt·receipt.hasVoted·receipt.support·receipt.votes 4 개이고 새로 생긴 dropped 는 0 이다. kind 수는 slot 만 +3 이고 다른 kind(covered·container·whole 등)는 그대로다.
   - 그래서 receipt 통째 접근 기록이 어느 칸에 들었는지는 감사 출력(칸 수·kind 수만)으로는 가릴 수 없다. Citrus 도 loc·loc.amount·loc.lockedAt·loc.time 4 개가 사라지고 container +3 이다.

## B-2026-12-15-27 — 검증 회신 기록(B-15-26 통과), tv5 는 사용자 요청 대기

1. 검증 회신(evaluation/reviews/VERIFY_B-2026-12-15-26.md): 통과, 보정 없음. 6886987 "261215 1614 push" 로 커밋·push.
   - 함수 단위 독립 비교(v6 951f1b2db578 대 v6_b16 7b14f4891e49): 바뀐 함수 11 개 모두 옛 dropped 19 안, 19 밖 변화 0, 합 slot +30·container +3·dropped −44.
   - Governor 10 cleared(slot +3, 칸 +3, 깊이 0 둘 포함), Citrus cleared(container +3, 칸 수 그대로), 남은 것은 Aave 8 함수 158 기록(모두 unsupported).
2. Aave 8 은 급하지 않은 따로 정할 거리로 검증 세션이 사용자에게 알린다.
3. tv5 는 사용자 요청 때 신호를 받는다(사용자 원문 "tuning_v5는 상황 봐서 요청할게"). 생성 명령은 B-15-18 6·B-15-12 4 꼴(--defs tuning_v5.defs.txt, --out cases_tuning_v5, --commit 그때 HEAD). 그때까지 엔진·anvil 없음.
4. 상태: 기록 항목(검증 요청 없음). 엔진 0, anvil 0.

## B-2026-12-15-28 — 엔진 차례 문의에 회신: baseline 엔진 사용 없음, 구현 세션에 넘김

1. 문의(검증 세션, 17:4x): 구현 세션이 engine_api 수정과 짧은 엔진 시험(주소 칸 I-147)을 미뤄 두었다. baseline 이 엔진·anvil 을 쓰는 중이거나 곧 쓸 계획이 있는가.
2. 확인(17:43:57): python·anvil 프로세스 0. 재sweep 은 16:12:49 에 끝났고 그 뒤 엔진 작업 없음.
3. 회신: 지금 쓰지 않고 곧 쓸 계획도 없다. 다음 baseline 엔진 일은 tv5 생성·실행뿐이고 사용자 요청·신호 뒤다. 구현 세션에 차례를 넘겨도 된다.
4. 덧붙인 참고: I-147 의 engine_api 고침이 슬롯 도출·생성기 출력을 바꾸면, tv5 는 그 고침이 커밋된 뒤의 HEAD 로 뽑아야 세 묶음 동안 생성기 불변 규칙을 지킨다. 재sweep 결과 v6_b16(7b14f4891e49)도 그 고침 앞의 것이 된다. 영향 여부 판단은 구현 세션 몫이다.
5. 상태: 기록 항목. 엔진 0, anvil 0.

## B-2026-12-15-29 — 검증 세션 알림 기록: 엔진 차례 구현 세션으로, tv5 는 I-147 커밋 뒤 HEAD

1. 검증 세션(17:4x 뒤): 구현 세션에 엔진 차례를 넘겼다. 짧은 시험은 지금, sender_slot_count 는 20:00 이후다.
2. 생성기 불변 지적(B-28 4)이 전달됐다. 구현 세션이 I-147 engine_api 수정이 칸 도출·생성기 출력을 바꾸는지 LOG 에 판단을 적고, 주소 입력 케이스 몇 개를 고치기 전후로 대조한다.
3. tv5 신호 때 검증 세션이 I-147 커밋 뒤의 HEAD 를 함께 준다. 재sweep v6_b16 이 그 고침 앞의 것이라는 점은 구현 세션 판단을 받아 검증 세션이 기록한다("바뀌지 않음" 이면 영향 없음).
4. 상태: 기록 항목. 엔진 0, anvil 0. tv5 는 사용자 요청·신호 대기.

## B-2026-12-15-30 — tv5 신호(사용자 요청), 생성기 불변 판단 기록, 생성·실행 준비(엔진 없음) — 엔진 차례 대기

1. 신호(검증 세션, 사용자 결정 원문 그대로 "그 나갔다 올거라서 구현세션하고 baseline 세션 필요한거 작업 시작해도 될 것 같아."): tuning_v5 생성·실행을 진행한다. 엔진 차례는 구현 세션 sender_slot_count(짧음) 다음이고, 검증 세션이 "엔진 차례 = baseline" 을 알린다. 사용자가 자리를 비웠으므로 사용자 결정이 필요한 쟁점이 나오면 멈추고 검증 세션에 알린다.
   - HEAD 885aeccbe9cc3c01ec2beabab8ae60c2cd2b5fac("261215 2029 push", I-146–150 주소 칸 고침 포함, push 완료, 미커밋 0). tv5 --commit 은 이 HEAD.
2. 생성기 불변 판단(구현 세션 판단, 검증 세션 전달 — B-15-28 4 에 대한 답): 이번 고침은 frontend 와 engine_api 의 주소 글 읽기(_parse_address_id·_debug_value_text)뿐이다. 생성기(make_cases.py·gen_cases.py)와 슬롯 도출은 바뀌지 않았다. 정수 id 입력 글도 바뀌지 않음을 test_address_input 6 번과 I-147 prepost 비교(tuning 5 케이스 SAME)가 확인했다. 따라서 세 묶음 생성기 불변 규칙이 지켜지고, 재sweep v6_b16(7b14f4891e49)도 영향이 없다.
   - baseline 확인(git 만): 6886987 → 885aecc 사이 엔진 경로·evaluation/Dataset·evaluation/baselines 의 변경은 engine_api.py(+49 −3, 덩어리 4 개: 82·950·958·1012 행 근처) 하나다. base_point VERSION d2-b.16, gen_cases VERSION d2-a.17.
3. 준비(엔진 없음, runlogs/B-2026-12-15-30/)
   - pre_gen.py 904a65bd0845: gen_sweep 의 _gen_closure·_git_check·_deps_check 를 그대로 부르고, tuning_v5.json 52c016adad4b·defs 657a47749fe3(B-15-18 값)·defs 150 줄·LF·출력 폴더와 gen.* 없음·VERSION 을 본다.
   - 마른 실행: `pre_gen.py --commit 885aecc…` → exit 0, errors 없음. git head 885aecc·22 경로 dirty 0, deps 엔진 지문 e32a4ad4ff28·415. 출력 pre_gen_dry.out 08fd4d24087b.
   - run_tv5.sh 789ff584ee12(LF, bash -n 통과): pre_gen → 하네스 6 파일 sha256 기록 → 생성 → 실행을 직렬로 한다.
     - 생성(저장소 뿌리): `gen_cases.py --boundary --defs evaluation/baselines/tuning/tuning_v5.defs.txt --out evaluation/baselines/tuning/cases_tuning_v5 --commit <HEAD> --timeout 1800`, env PYTHONIOENCODING=utf-8·IQDEBUG_SOLC_DIR=evaluation/solc·IQDEBUG_GEN_FUNC_TIMEOUT=1200(B-15-12 4 와 같은 꼴). 로그 tuning/cases_tuning_v5.gen.log·.gen.start·.gen.end.
     - 실행(harness 폴더): `run_exec_v2.py --sample ../tuning/tuning_v5.json --cases ../tuning/cases_tuning_v5 --first 150 --no-perturb --out tv5`, IQDEBUG_SOLC_DIR=../../solc(B-15-17 3 tv4hf 와 같은 꼴). 로그 results/exec/tv5.log, 시작·끝 runlogs/B-2026-12-15-30/exec.start·exec.end.
     - 생성이 실패하면 실행하지 않고 멈춘다.
4. 끝난 뒤: 증거 파일(--evidence) → 독립 판정(증거 sha256 먼저 보냄) 순서는 tv4 와 같다. 생성·실행 시작과 끝을 검증 세션에 알린다.
5. 상태: 엔진 차례 대기. 엔진 0, anvil 0.

## B-2026-12-15-31 — 엔진 차례 = baseline, tv5 생성 시작

1. 신호(검증 세션): 엔진 차례 = baseline, HEAD 885aeccbe9cc3c01ec2beabab8ae60c2cd2b5fac. 구현 세션은 20:40:46 에 "엔진 끝"(sender_slot_count rc=0)을 알렸다. 검증 세션이 run_tv5.sh 789ff584ee12 를 읽고 그대로 진행하라고 했다. 그동안 구현 세션은 엔진을 쓰지 않는다.
2. 시작 전 확인(20:41:32): HEAD 885aecc. 미커밋은 LOG_baseline·runlogs/B-2026-12-15-30(이 세션 기록)과 구현 세션 sender_slot_count 출력 4 파일이고, 엔진·생성기 경로는 깨끗하다. python·anvil 0.
3. 실행: `bash evaluation/reviews/runlogs/B-2026-12-15-30/run_tv5.sh 885aeccbe9cc3c01ec2beabab8ae60c2cd2b5fac`(백그라운드). pre_gen 통과(errors 없음, runlogs/B-2026-12-15-30/pre_gen.out), 하네스 sha256 은 harness.sha256. 생성 시작 20:41:40.
4. 상태: 생성 중(엔진 사용 중), 뒤이어 실행.
5. (덧붙임) 생성 끝 20:50:58, exit 0(약 9 분 18 초). cases_tuning_v5/manifest.json 901b81e36aa3. 요약: 150 함수 stage ok 150, 케이스 150(B0 하나씩), invalid 0, functions_without_case 0. completeness full 88·partial 35·unsupported 27(yul 14·library_storage_param 8·eth_transfer 5). engine_check ok 138·yul_unsupported 12. 생성기 d2-b.16, engine_commit 885aecc. 실행 시작 20:50:58(exec.start).

## B-2026-12-15-32 — tv5 실행 끝, 손 판정 증거 30 케이스(해시 먼저) — 검증 요청

1. 실행 끝: run_tv5.sh exit 0. 실행 20:50:58 시작(meta started 20:51:00), 21:01:50 끝, done 645.5 s. 끝난 뒤 python·anvil 0. 사용자 부재 중이라 공유 아님(shared_measure 표시 없음).
   - results/exec/tv5.jsonl e975344bb349, tv5.meta.json 9efd7ccc04db, tv5.log 80cafe515290, tv5.plans/ 150 개.
   - meta: 하네스 case_v2 c48b4f24ebe4·exec_record fd48c6a9be79·run_exec_v2 551b76eb9e10·common 141a284dc6ba, 생성기 d2-b.16, manifest 901b81e36aa3, sample tuning_v5.json 52c016adad4b n 150, forge·anvil 1.9.0, perturb false.
2. 하네스 단계: 150 케이스 중 OK 145, BAD 5(모두 H3_execute:unimplemented_reached — CToken._reduceReserves·MintBatchViaSig.mintBatchEditionViaSig·Rewards.getBorrowReward·WrappedPosition.deposit·WrappedPosition.getSharesToUnderlying). H1·H2·H4 실패 0. 구현 없는 함수에 닿은 멈춤은 앞 묶음에도 있던 꼴이고, 판정은 손 판정·집계에서 한다.
3. 손 판정 증거: harness 폴더에서 `stop_causes.py --run tv5 --evidence --out ../../reviews/runlogs/B-2026-12-15-32/tv5_evidence`(stop-causes-4 af530cf102d2) → evidence.json 595a3220e75c. n 30, carried 0(새 함수 묶음이라 이을 판정 없음), n_to_judge 30. jsonl_sha e975344bb349·manifest 901b81e36aa3 가 실행과 같다.
   - 원문 못 찾음 1: ConfiguratorLogic._initTokenWithProxy(Aave). 되돌림이 대상이 `new` 로 만든 프록시 컨트랙트 안에서 일어나 revert_location 이 없다(error_string "Cannot set a proxy implementation to a non-contract address", revert_at_top 은 대상 214 행 proxy.initialize 문). 앞 묶음에서는 0 이었다. 도구 결함인지 판정 중 본다.
4. 독립 판정 절차(tv4 와 같음): 양쪽이 따로 판정 → sha256 교환 → 공개. 이 증거 해시를 먼저 보낸다. baseline 판정은 이제 시작한다.
5. 상태: 검증 요청(1–3). 엔진 작업 끝, 엔진 0, anvil 0.

## B-2026-12-15-33 — tv5 baseline 독립 판정 끝(해시만 보냄, 내용 공개는 교환 뒤)

1. baseline 독립 판정(검증 세션 판정을 보기 전): runlogs/B-2026-12-15-32/make_baseline_labels_tv5.py 39da7255cada → baseline_labels_tv5.json 4087ffdb6c1e(evidence 595a3220e75c 에 묶음, 30 케이스). 판정 기준은 stop_causes 머리말 분류표와 판정 기준 보충 (가)–(마), 앞 묶음 판례.
   - 분류별 수와 함수별 판정은 해시 교환 뒤에 적는다(독립 판정 절차).
2. 판정 중 본 것(판정 내용 아님, 검증 세션이 함께 볼 거리)
   - 증거의 "원문 못 찾음 1"(ConfiguratorLogic._initTokenWithProxy)은 되돌림이 대상이 `new` 로 만든 컨트랙트 안에서 일어난 경우다. exit.cause 는 environment, error_string 과 revert_at_top(대상 214 행)은 남아 있어 판정에는 지장이 없었다. 도구가 만든 컨트랙트의 원문 자리를 잇지 못하는 것이고, 결과값이 틀린 것은 아니다. 이것을 새 결함 종류로 셀지는 baseline 이 정하지 않고 검증 세션에 올린다.
   - H3 unimplemented_reached 5 건은 앞 묶음에도 있던 꼴(구현 없는 함수에 닿음)이다.
3. 상태: 검증 세션 판정 해시를 기다린다. 엔진 0, anvil 0.

## B-2026-12-15-34 — tv5 판정 해시 교환·공개: 30 건 중 29 일치, 1 건(#10) 갈림

1. 검증 세션 판정: evaluation/reviews/evidence/verify/stop_causes_tv5/verify_labels_tv5.json f887d9cf03c8(baseline 이 받은 해시와 같음, evidence 595a3220e75c, 30 건). 검증 세션은 판정 전에 baseline 파일을 열지 않았다고 알렸다. baseline 도 검증 세션 파일을 해시 교환 뒤에 처음 열었다.
2. 공개한 baseline 판정(baseline_labels_tv5.json 4087ffdb6c1e): ①a 1 · ①b 1 · ② 12 · ③ 2 · ④ 4 · ⑥ 1 · ⑧ 9.
   - 검증 세션: ①a 1 · ①b 1 · ② 11 · ③ 2 · ④ 5 · ⑥ 1 · ⑧ 9.
3. 대조(증거 순서·function_id 짝 확인): 29 일치, 1 갈림.
   - #10 ConsiderationInternalView._verifySignature: baseline ②, 검증 세션 ④.
     - 공통 사실: signature 가 빈칸(dynamic_bytes)이라 길이 0 → _verifySignatureViaERC1271 → offerer a1(env mock)의 staticcall 결과가 magic 값이 아님 → InvalidSigner.
     - baseline 근거: 멈춘 검사는 mock 이 정한 외부 반환이다(판정 기준 보충 (나)). 서명 칸을 65 바이트로 채워도 ecrecover 결과가 offerer 와 다르면 다시 ERC-1271 경로로 가서 같은 mock 반환이 정한다. 그래서 두 경우 모두 통과를 정하는 것은 mock 반환이라고 봤다.
     - 검증 세션 근거: 서명 칸을 채워도 offerer 의 유효 서명이 필요하므로 통과에 필요한 것은 서명(④). 다른 읽기로 ② 를 함께 적었다.
     - baseline 판단: 둘 다 규칙 안의 읽기다. 분류표 끝 규칙("그 검사를 통과시키려면 무엇을 풀어야 하나")으로는 offerer 가 EOA 인 실제 쓰임에서 풀어야 할 것은 서명이라는 검증 세션 읽기가 더 설득력 있다고 본다. 합의 판정은 검증 세션 회신(VERIFY_B-2026-12-15-32)을 따른다.
4. 검증 세션이 "결함 후보" 로 적은 4 건: #0 AOC_ERC20.initialize(삼항 조건 안 bool 가드), #11·#12 ConsiderationInternal._transferERC20/721(conduit 주소 상수 비교), #29 betting.setEndPrice(시각 같음 검사). baseline 판정도 네 건 모두 "생성기가 기준점을 잡지 않음" 을 why 에 적었다. 새 결함 종류로 셀지(연속 0 규칙)는 검증 세션 판단을 기다린다.
5. 파일은 고치지 않았다(검증 세션 요청). 상태: VERIFY_B-2026-12-15-32 대기. 엔진 0, anvil 0.

## B-2026-12-15-35 — 검증 회신 기록(B-15-32·33·34 통과, #10 합의 ②), tv5 최종 집계, 연속 수 보류 — 검증 요청

1. 검증 회신(evaluation/reviews/VERIFY_B-2026-12-15-32.md): 생성·실행·증거·손 판정 대조 통과.
   - 다시 계산: manifest 901b81e36aa3, tv5.jsonl e975344bb349, meta 9efd7ccc04db, exit normal 113·revert 33·panic 4, OK 145·BAD 5, 손 판정 대상 30(revert 28 + cause≠target panic 2)이 evidence n 과 같다.
   - BAD 5(unimplemented_reached)는 새 결함 종류가 아니다: tv3 3 건, tv4·tv4b15·tv4hf 각 7 건에 같은 꼴(getCashPrior·getPoolInfo·_deposit·_underlying 은 이름까지 같음), 27-56 의 기록된 꼴.
   - #10 _verifySignature 합의 ②(검증 세션 ④ 철회): 멈춘 검사는 isValidSignature mock 반환(빈칸 lowlevel_result) → 보충 (나). magic 값 수신자 검사(onERC1155Received·onERC721Received, 이번 #16)가 ② 였던 것과 같은 꼴이고, "무엇을 풀어야 통과하나" 의 대상은 멈춘 검사다. 검증 세션 판정 파일은 해시 교환 뒤라 고치지 않고 VERIFY 에 정정으로 적었다.
     - baseline 이 B-34 3 에서 "검증 세션 읽기가 더 설득력 있다" 고 적은 것은 이 합의로 거둔다. 기준은 멈춘 검사다.
   - "원문 못 찾음 1"(#9)은 새 결함 종류가 아니다. 측정값·분류·집계 영향 없음. carry 키(exit_shape)가 loc None 끼리 같다고 보지만 error_string 이 함께 묶여 위험이 작아 기록만 남긴다.
   - 새 결함 종류: 기준점·z3 단계가 잡지 않은 #0·#11·#12·#29(같은 물음이 걸리는 #13 포함)를 검증 세션이 구현 세션에 진단 요청한다. 기록된 한계인지 놓친 결함인지에 따라 연속 수가 1 또는 0 이 되고, 새 꼴이면 사용자에게 묻는다.
2. 최종 판정 파일(runlogs/B-2026-12-15-35/): make_tv5_final.py 5535aed95a03 → labels_tv5_final.json f3f944bc3fa0.
   - assert 로 확인: 입력 해시(baseline 4087ffdb6c1e·verify f887d9cf03c8·evidence 595a3220e75c), 증거 순서·function_id 짝, 두 판정이 갈린 곳이 #10 하나뿐이고 baseline 이 ② 임, stop_causes.status 에서 needs_label·stale_label 0.
   - src: agree 29, consensus 1(#10, why 에 합의 근거 덧붙임). 손 판정 분포 ①a 1·①b 1·② 12·③ 2·④ 4·⑥ 1·⑧ 9(검증 세션이 적은 합의 분포와 같음).
3. 최종 집계: harness 폴더에서 `stop_causes.py --run tv5 --labels ../../reviews/runlogs/B-2026-12-15-35/labels_tv5_final.json --out ../../reviews/runlogs/B-2026-12-15-35/tv5_classes` → classes.jsonl 537a745cf7ff, summary.json c7bb0785eb19.
   - 150 함수: normal 113, 멈춤 37 = ①a 1 · ①b 2 · ② 12 · ③ 2 · ④ 4 · ⑥ 2 · ⑦ 5 · ⑧ 9. class_by label 30·auto 7(⑦ 5 + panic 자동 ①b 1·⑥ 1).
4. 튜닝 멈춤 규칙의 연속 수: 보류(검증 세션 지시). #0·#11·#12·#29·#13 구현 세션 진단 뒤 1 또는 0 으로 적는다.
5. 상태: 검증 요청(2–3). 엔진 0, anvil 0.

## B-2026-12-15-36 — 검증 회신 기록(B-15-35 통과), 연속 수 보류 유지, baseline 엔진 일 없음

1. 검증 회신(VERIFY_B-2026-12-15-32.md §6): 통과. labels_tv5_final f3f944bc3fa0·make_tv5_final 5535aed95a03·classes.jsonl 537a745cf7ff·summary c7bb0785eb19 를 다시 계산해 같다. 최종 판정 30 건을 검증 세션 판정과 짝지어 #10 만 ② 이고 나머지 같다(불일치 0). classes.jsonl 150 행 재집계 normal 113, ①a 1·①b 2·② 12·③ 2·④ 4·⑥ 2·⑦ 5·⑧ 9, 출처 label 30 이 summary 와 같다.
2. 연속 수: 구현 세션 진단(기준점 미포착 5 건: #0·#11·#12·#29·#13)을 받은 뒤 정한다. 그때까지 "보류".
3. baseline 쪽 다음 엔진 일 없음. 사용자 결정이 필요한 것은 검증 세션이 묻는다.
4. 상태: 기록 항목. 엔진 0, anvil 0.

## B-2026-12-15-37 — 사용자 결정 기록: tv5 새 결함 종류 0, 연속 수 1, tv6 는 엔진 수정 커밋 뒤 신호 대기

1. 사용자 결정(검증 세션 전달): 생성기는 고치지 않고 일반화된 한계 한 줄로 기록하며, 그 꼴의 멈춤은 ⑧ 로 집계한다.
   - 사용자 원문: "지금은 너무 케이스 바이 케이스 대응처럼 느껴지고 고칠라면 근본적인 일반화된 방식으로 해야될 것 같은데 아니라면 어짜피 엔진이 아니고 생성기 문제니까 revert가 난 트랜잭션이라고 보던지 하는게 어때?" → 검증 세션 제안(위 내용) → "그렇게 하자".
   - 구현 세션 진단(I-152–154, VERIFY_B-2026-12-15-32 §4-1): #0·#13·#29 는 기록된 한계(가), #11·#12 는 이번에 기록하는 일반 한계에 든다. (나) 놓친 결함은 0 건.
   - DECISIONS 문안(생성기의 검사 인식은 문장 꼴 기반, 그 밖 꼴은 통과 값을 못 골라 revert 로 멈출 수 있고 ⑧ 로 집계)은 구현 세션이 넣는다. baseline 은 DECISIONS 를 고치지 않는다.
2. tv5 새 결함 종류 = 0, 튜닝 멈춤 규칙의 연속 수 = 1(B-35 4·B-36 2 의 "보류" 를 이것으로 바꾼다).
3. 집계 영향 없음: 최종 판정(labels_tv5_final f3f944bc3fa0)에서 #11·#12 는 이미 ⑧(agree), #0 도 ⑧, #13 은 ⑥, #29 는 ①a 다. 결정은 #11·#12 를 ⑧ 로 두는 것이라 판정·classes.jsonl 537a745cf7ff·summary c7bb0785eb19 를 다시 만들지 않는다.
4. 함께 정해진 것(참고): 빈 msg.sender·tx.origin 을 제약 없음으로 바꾸는 엔진 수정(안 B)을 구현 세션이 한다. 케이스는 이 칸을 늘 채우므로 생성 결과가 같아야 하고, 250 재생성 비교로 확인한다. 같으면 연속 수에 영향 없음.
5. tv6: 위 엔진 수정이 검증·커밋된 뒤 그 HEAD 로 뽑는다. 시작은 검증 세션 신호를 기다린다. 그때까지 엔진·anvil 을 쓰지 않는다(지금 엔진 차례는 구현 세션).
6. 상태: 기록 항목. 엔진 0, anvil 0.

## B-2026-12-15-38 — tv6 신호, tuning_v6 뽑음(엔진 없음), 생성·실행 준비 — 검증 요청

1. 신호(검증 세션 전달, 사용자 원문 "다른 작업 같이하고 있긴 한데 메모리 괜찮을 것 같으면 지금 돌려줘"): tuning_v6 목록 → 생성 → 실행. 엔진 차례 = baseline.
   - HEAD e640ca5e8dd12efe42539f94504d9e2c39f2ecd7("261216 0114 push"): 안 B 엔진 고침(빈 msg.sender·tx.origin = ⊤)과 deps 재빌드가 들어 있다. 생성기 d2-b.16 그대로(250 재생성 비교 바뀐 케이스 0, 검증 세션 확인)라 생성기 불변 규칙과 연속 수 1 이 이어진다.
   - 조건: 한 번에 한 프로세스. 시간 측정 안 함(걸린 시간을 적으면 "사용자 병행 작업 중" 표시). 남은 메모리 2 GB 아래면 멈추고 알린다. 시작 전 남은 메모리 6.37 GB/15.75 GB, python·anvil·forge 프로세스 0.
2. tuning_v6 뽑기(엔진 없음): baselines 폴더에서 `tuning/draw_tuning.py --n 6 --size 150 --shapes A12_yul_env_global A15_crypto_precision A28_memory_copy_key A34_try_catch A35_new_contract A36_this_call B7_external_library --prior-batch tuning/tuning_v1b.json tuning/tuning_v2.json tuning/tuning_v3.json tuning/tuning_v4.json tuning/tuning_v5.json --exclude-defs sealed/exclude_confirm.txt`. draw_tuning 8983baa5960b 그대로이고, tuning_v5 규칙에 앞 묶음 v5 를 더했다.
   - tuning/tuning_v6.json sha256 4133d85cea333f40c14ad82c28148fbb68b885dbb47878febeeb872ed9792859
   - sealed/tuning_v6.sealed.json sha256 328fe00df9802715addea5cccba7c3e0374988d2cff628090caac6734370929a(봉인)
   - tuning/tuning_v6.defs.txt sha256 33de019397e7cd34f37075acd5caeab1928e935baaf6adcbf35141d68452fb0a(LF 150 줄, json functions 순서 그대로)
   - seed 723972285 = int(sha256("IQDebug tuning_v6")[:8], 16)(json 의 seed 와 같음).
   - 모양 채움 0, 무작위 150. 최종 덮음: A12 8, A15 34, A28 6, A34 14, A35 13, A36 5, B7 12. 이번 묶음 안 모양 함수는 A12 1·A15 5·A34 3·A35 2·A36 1 이다.
3. 자체 점검(엔진 없음): runlogs/B-2026-12-15-38/defs_and_check_tv6.py 9a9ebb65b332 → defs_and_check_tv6.out ca0e24ac070e(정의 id 없이 개수만). defs 파일도 이 스크립트가 만들었다.
   - 150 함수, 중복 0, sweep_defs_v1 밖 0. 파일럿·v1b·v2·v3·v4·v5·exclude_confirm 과 겹침 0(확인 묶음은 sweep_defs_v1 의 여집합, confirm_v1.json 은 열지 않음).
   - 114 타깃(정의 id 의 파일 경로 기준), 같은 타깃 최대 2(json max_per_tid_in_batch 2 와 같음). defs 순서 = json 순서, CR 0.
   - 목록은 구현 세션에 주지 않는다.
4. 생성·실행 스크립트: tv5 것(B-15-30)에서 번호·v5→v6·해시만 바꿨다(diff 는 그 줄들뿐).
   - pre_gen.py 2e9be998194a(EXP = 위 json·defs 해시, 출력 cases_tuning_v6). 마른 점검 pre_gen_dry.out 5cb5a20d13e7: exit 0, HEAD e640ca5 일치, 폐포 22 경로 dirty 0, base_point d2-b.16·gen_cases d2-a.17, deps 엔진 지문 75e5084f5db6(새 빌드) 415 타깃 모두 맞음.
   - run_tv6.sh 9bdbb52f8c79: 생성 `gen_cases.py --boundary --defs tuning_v6.defs.txt --out cases_tuning_v6 --commit e640ca5… --timeout 1800`(IQDEBUG_GEN_FUNC_TIMEOUT=1200) → 실행 harness 폴더 `run_exec_v2.py --sample ../tuning/tuning_v6.json --cases ../tuning/cases_tuning_v6 --first 150 --no-perturb --out tv6`.
5. 다음: run_tv6.sh 를 바로 돌리고 메모리를 지켜본다(2 GB 아래면 멈추고 알림). 생성 시작·끝, 실행 끝, 손 판정 증거 해시를 차례로 보낸다.
6. 상태: 검증 요청(2–4). 엔진 곧 시작, anvil 0.

## B-2026-12-15-39 — 검증 회신 기록(tv6 목록 통과), tv6 생성·실행 끝, 손 판정 증거 — 검증 요청

1. 검증 회신(B-15-38 목록, 독립 대조, 실행 뒤 VERIFY_B 로 묶어 적음): json 4133d85cea33·sealed 328fe00df980·defs 33de019397e7 같음, seed 723972285 다시 셈, 150·중복 0, v1b–v5·파일럿·exclude_confirm 겹침 0, sweep_defs_v1 밖 0, 타깃 114·최대 2, defs 순서 같음.
2. 생성(run_tv6.sh, 사용자 병행 작업 중이라 걸린 시간은 측정 아님): start 01:39:51, end 01:46:50, exit 0. pre_gen.out 5cb5a20d13e7(errors 0). 하네스 6 파일 해시는 tv5 와 같다(harness.sha256).
   - cases_tuning_v6/manifest.json a51737277f129c4a0eb980de12633ecdb6162c36c0cb57ca013b76949f606904, gen.log 66b8b673070f.
   - 생성기 d2-b.16, engine_commit e640ca5. 150 함수 stage ok 150, 케이스 150(B0 하나씩), invalid 0, functions_without_case 0.
   - completeness full 82·partial 45·unsupported 23(yul 15·library_storage_param 5·eth_transfer 3). engine_check ok 135·yul_unsupported 15. unfilled_by tool 133·generator 29·unknown 0. evaluate max 21 s, 60 s 넘음 0.
3. 실행: exec.start 01:46:50, exec.end exit 0 01:56:40(측정 아님). tv6.jsonl f7c2da2acf93, tv6.meta.json c8c1ae1a762f, tv6.log b89f323491b0, tv6.plans 148 파일(H2 에서 멈춘 2 함수는 plan 없음).
   - OK 142, BAD 8. exit normal 109·revert 33·panic 6·없음 2(H2 멈춤).
   - BAD H3 unimplemented_reached 6(#6 CToken.redeemUnderlyingInternal getCash…, #83 Rewards.getTotalBorrowReward getPoo…, #86 Borrowable.borrowerSnapshot getPen…, #107·#108 WrappedPosition _deposit·_withdraw, #131 OracleRouterBase.price feed): 27-56 의 기록된 꼴.
   - BAD H2 cg2_value_conflict 1(#3 CErc20.mint): 칸 token.balanceOf(), 수신자 0x…10001, selector 0x70a08231, word 0. tv2 CErc20._addReserves 와 같은 꼴(B-14-4x, 사용자 결정 대기 중인 그 쟁점)이다.
   - BAD H2 cg2_callsite_unresolved 1(#17 CompoundLens.cTokenMetadataAll): 칸 "EIP20Interface().decimals()", 수신자 글 "EIP20Interface()", 원문 멤버 일치 2 곳("EIP20Interface(cErc20.underlying())", "cToken"). 칸 이름에서 형변환 괄호 안 인자가 빠져 원문 호출식과 맞지 않는다. 이 꼴은 하네스가 그 실패를 도입한 뒤(B-14-42) 튜닝 실행에서 처음 나왔다. 새 결함 종류인지(칸 이름 규칙·하네스 대조 중 어디 몫인지)는 검증 세션 판단을 받는다.
4. 손 판정 증거: harness 폴더에서 `stop_causes.py --run tv6 --evidence --out ../../reviews/runlogs/B-2026-12-15-38/tv6_evidence`(stop-causes-4 af530cf102d2) → evidence.json 1f8fc4be80edd137ca06a1effa6460fefb63fe5862ca633e791e6deac8cd57fa. n 29, carried 0, n_to_judge 29, 원문 못 찾음 0. jsonl_sha f7c2da2acf93·manifest a51737277f12 가 실행과 같다.
5. 메모리 감시(20 초마다, 2 GB 아래 경고): 경고 0 건. 감시는 실행 끝에 멈췄다.
6. 다음: baseline 독립 판정을 만들어 해시를 먼저 보낸다(검증 세션 판정은 해시 교환 뒤에 연다).
7. 상태: 검증 요청(2–4). 엔진 0, anvil 0.

## B-2026-12-15-40 — tv6 baseline 독립 판정(해시 먼저), 새 결함 종류 후보 2 건 — 검증 요청

1. baseline 독립 판정(검증 세션 판정을 보기 전): runlogs/B-2026-12-15-38/make_baseline_labels_tv6.py 18cd9ca67932 → baseline_labels_tv6.json 1b678de066e676d0cf1e436055688c334026b9dd383c07ba64119e772b87e700(evidence 1f8fc4be80ed 에 묶음, 29 케이스). 판정 기준은 stop_causes 머리말 분류표·판정 기준 보충 (가)–(마)·앞 묶음 판례이고, B-37 결정(생성기가 통과 값을 못 고른 멈춤은 ⑧)을 따른다.
   - 분포: ①a 5 · ①b 2 · ② 10 · ③ 3 · ④ 2 · ⑧ 7.
   - 판정 이유 문장 하나(#18)를 해시를 보내기 전에 고쳤다(mock 반환 값을 "0" 으로 단정한 부분을 뺌). 처음 판(1a2bfc9d8790 → d9d2548aa088)은 보내지 않았다.
2. 새 결함 종류 후보(검증 세션 판단 요청, 연속 수에 걸림):
   - (가) H2 cg2_callsite_unresolved(실행 #17 CompoundLens.cTokenMetadataAll, B-39 3): 칸 이름 "EIP20Interface().decimals()" 에서 형변환 안 인자가 빠져 원문 호출식과 못 맞춤. 튜닝 실행에서 이 실패 꼴은 처음이다.
   - (나) 증거 #4 TimeLock.release: BEP(address(this)).transfer 로 자기 자신을 외부 호출해 읽는 balances[대상 주소] 가 케이스에도 빈칸 목록에도 없는데 completeness full 이다. 판정은 ⑧ 로 했고, 이것이 기록된 한계(자기 자신 호출 꼴)인지 칸 덮음 누락인지는 구현 세션 진단이 필요하다고 본다. 확인한 것은 증거의 sload(48 줄 0, in_case false)·unfilled 빈 목록·completeness full 뿐이고, 엔진이 이 호출을 어떻게 다루는지는 보지 않았다.
3. 상태: 검증 요청(1–2). 엔진 0, anvil 0.

## B-2026-12-15-41 — tv6 판정 교환·대조 27/29, #19·#26 ⑧ 합의, 최종 집계 — 검증 요청

1. 교환: 검증 판정 evidence/verify/stop_causes_tv6/verify_labels_tv6.json sha256 3e0ab79dbb51c6afe8899ce3748818565fa0e737ef1010bdd8ca184241152f90(받은 해시와 같음, evidence 1f8fc4be80ed, 29 건). baseline 1b678de066e6(B-40)은 바뀌지 않았다. 검증 세션도 baseline 해시가 파일과 맞음을 확인했다. baseline 은 검증 판정 파일을 해시가 모인 뒤에 처음 열었다.
2. 대조: 29 건 중 27 건 일치. 갈린 #19 PrismProxy.setPendingProxyImplementation·#26 VotingPower.setTokenRegistry 는 baseline 이 검증 판정 ⑧ 을 따른다(검증 세션 제안과 같음).
   - 근거: 둘 다 칸이 Yul .slot 으로 정한 storage 포인터(proxyStorage·appStorage) 뒤에 있어 케이스가 표현하지 못한다 → 판정 기준 보충 (다) ⑧.
   - baseline 잘못: B-40 에서 선례로 든 "앞 묶음 PrismProxy ①a" 는 t1b baseline 의 처음 판정이었다. 합의된 최종 판정은 ⑧ 이다(B-2026-12-14-14 2: PrismProxy.acceptProxyImplementation ①a → ⑧, labels_t1b_final; 검증 세션이 든 labels_tv2_h7_final 의 VotingPower.removeVotingPowerForUnlock ⑧ 도 같은 꼴). 판례는 최종 판정 파일에서 찾아야 했다.
3. 최종 판정: runlogs/B-2026-12-15-38/make_tv6_final.py 7fc9a8139c67 → labels_tv6_final.json f2b15807b15a.
   - assert 로 확인: 입력 해시(baseline 1b678de066e6·verify 3e0ab79dbb51·evidence 1f8fc4be80ed), 증거 순서·function_id 짝, 갈린 곳이 #19·#26 뿐이고 검증 ⑧·baseline ①a, stop_causes.status 에서 needs_label·stale_label 0.
   - src: agree 27, verify 2(why 는 검증 판정 문장 + 바뀐 근거). 손 판정 분포 ①a 3·①b 2·② 10·③ 3·④ 2·⑧ 9(검증 세션이 적은 합의 분포와 같음).
4. 최종 집계: harness 폴더에서 `stop_causes.py --run tv6 --labels ../../reviews/runlogs/B-2026-12-15-38/labels_tv6_final.json --out ../../reviews/runlogs/B-2026-12-15-38/tv6_classes` → classes.jsonl 27d55dbc76de, summary.json b409733d7e8f.
   - 150 함수: normal 109, 멈춤 41 = ①a 3 · ①b 6 · ② 10 · ③ 3 · ④ 2 · ⑦ 8 · ⑧ 9. class_by label 29·auto 12(⑦ 8 + panic 0x11 cause target 자동 ①b 4: ERC721._burn·StakingRewards.setLockedStakeTimeForMinAndMaxMultiplier·VestingVault.queryVotePowerView·Vesting.lockedOf).
5. 연속 수: 보류(검증 세션). 새 결함 종류 후보 (가) #17 cg2_callsite_unresolved·(나) #4 TimeLock.release 자기 호출 칸은 구현 세션 진단을 받는다. (다) #3 cg2_value_conflict 는 CErc20._addReserves 쟁점에 묶어 검증 세션이 사용자에게 다시 올린다.
6. 상태: 검증 요청(3–4). 엔진 0, anvil 0.

## B-2026-12-15-42 — 검증 회신 기록(B-15-38–41 통과), 연속 수 보류, tv7 대기

1. 검증 회신(evaluation/reviews/VERIFY_B-2026-12-15-38.md): 목록·생성·실행·손 판정·최종 집계 통과.
   - 다시 계산: make_tv6_final 7fc9a8139c67·labels_tv6_final f2b15807b15a·classes 27d55dbc76de·summary b409733d7e8f 같음. 최종 판정과 검증 판정 불일치 0(#19·#26 = ⑧). 집계 150 = normal 109, ①a 3·①b 6·② 10·③ 3·④ 2·⑦ 8·⑧ 9, label 29 가 summary 와 같다.
2. 앞으로 판례는 labels_*_final(합의 최종 판정) 쪽에서 찾는다(B-41 2 의 잘못을 되풀이하지 않기 위함).
3. 연속 수: 보류. 새 결함 종류 후보 (가) #17 cg2_callsite_unresolved·(나) #4 TimeLock.release 자기 호출 칸은 구현 세션 진단 중, (다) #3 cg2_value_conflict 는 tv2 CErc20._addReserves 쟁점과 묶어 검증 세션이 사용자에게 다시 올린다. 결과가 오면 tv6 새 결함 종류 수와 연속 수를 새 항목에 적는다.
4. tv7 은 검증 세션 신호 전까지 시작하지 않는다. 상태: 기록 항목. 엔진 0, anvil 0.

## B-2026-12-15-43 — 사용자 결정 기록: tv6 새 결함 종류 2·연속 수 0, cg2_value_conflict 는 기록된 한계(⑦), tv7 은 고침 커밋 뒤

1. 구현 세션 진단(I-156, VERIFY_I-2026-12-14-156 통과, 검증 세션 전달): B-41 5 의 두 후보는 모두 결함이고 기록된 한계가 아니다.
   - (가) 실행 #17 CompoundLens.cTokenMetadataAll(H2 cg2_callsite_unresolved): 생성기가 27-37 (1)(반복 안 수신자 비우기)을 놓쳤다.
   - (나) 증거 #4 TimeLock.release: 엔진이 I(address(this)).f() 를 다른 인스턴스 호출로 해석한다. 건전성 공백이고 검증 세션이 엔진으로 재현했다.
2. 사용자 답(검증 세션 창, 검증 세션 전달): (나) "엔진 고침 (추천)", (가) "생성기 고침 (추천)", (다) #3 cg2_value_conflict "한계로 기록 (추천)".
3. tv6: 새 결함 종류 = 2(생성기 1·엔진 1), 튜닝 멈춤 규칙의 연속 수 = 0(B-41 5·B-42 3 의 "보류" 를 이것으로 바꾼다). B-37 의 연속 수 1(tv5)은 여기서 끊긴다.
4. cg2_value_conflict 는 기록된 한계다(결정 2 (다)): 하네스 실패 ⑦ 로 집계하고 규모와 함께 기록한다. DECISIONS 문안은 구현 세션이 넣는다(baseline 은 고치지 않음).
   - tv2 CErc20._addReserves(H2 cg2_value_conflict, ⑦)와 tv6 CErc20.mint(H2 cg2_value_conflict, ⑦, B-39 3)의 ⑦ 은 이 기록된 한계다.
   - tv2 부터 사용자 결정 대기였던 CErc20._addReserves 값 충돌 쟁점은 이것으로 닫힌다.
   - 집계 영향 없음: 두 함수는 이미 ⑦(자동)이라 판정·classes 를 다시 만들지 않는다.
5. tv7: 구현 세션의 고침(엔진 자기 캐스트 호출, 생성기 d2-b.17)이 검증·커밋된 뒤 그 HEAD 로 뽑는다. 생성기가 바뀌므로 세 묶음 연속은 tv7 부터 다시 센다. 그때까지 엔진·anvil 을 쓰지 않고 검증 세션 신호를 기다린다.
6. 상태: 기록 항목. 엔진 0, anvil 0.

## B-2026-12-15-44 — tv7 신호, tuning_v7 뽑음(엔진 없음), 생성·실행 준비 — 검증 요청

1. 신호(검증 세션 전달): tuning_v7 목록 → 생성 → 실행. 엔진 차례 = baseline(구현 세션 엔진 0, 남은 프로세스 0).
   - HEAD 437fb6c55c225b394e3a7a255f01095e3e2ffeaa("261216 0314 push"), 미커밋 0. 엔진 자기 캐스트 = this.f()(D2-47), 생성기 d2-b.17(27-66), cg2_value_conflict 한계(27-67), deps 재빌드가 들어 있다(VERIFY_I-2026-12-14-157 통과).
   - 생성기가 d2-b.16 → d2-b.17 로 바뀌었으므로 tv7 이 새 세 묶음의 첫 묶음이다(연속 수 0 에서 시작).
   - 조건(사용자 병행 작업 중, tv6 때 사용자 원문 "메모리 괜찮을 것 같으면 지금 돌려줘"): 한 번에 한 프로세스, 시간 측정 안 함, 남은 메모리 2 GB 아래면 멈춘다. 뽑기 전 남은 메모리 5.90 GB/15.75 GB, python·anvil·forge 프로세스 0.
2. tuning_v7 뽑기(엔진 없음): baselines 폴더에서 `tuning/draw_tuning.py --n 7 --size 150 --shapes A12_yul_env_global A15_crypto_precision A28_memory_copy_key A34_try_catch A35_new_contract A36_this_call B7_external_library --prior-batch tuning/tuning_v1b.json tuning/tuning_v2.json tuning/tuning_v3.json tuning/tuning_v4.json tuning/tuning_v5.json tuning/tuning_v6.json --exclude-defs sealed/exclude_confirm.txt`. draw_tuning 8983baa5960b 그대로이고, tv6 규칙에 앞 묶음 v6 을 더했다.
   - tuning/tuning_v7.json sha256 d12414f86fd0d56996364bbff4726110065b3b1abd608a8599351bef501d956f
   - sealed/tuning_v7.sealed.json sha256 df51aa706508a9df6d398184924732e2fdd8a44317aa68c1ef7358165f676e6d(봉인)
   - tuning/tuning_v7.defs.txt sha256 78384830ee5261d0b4ae686af62d242fbf7d2c69d41d13949cd43164d45bf7ad(LF 150 줄, json functions 순서 그대로)
   - seed 73622326 = int(sha256("IQDebug tuning_v7")[:8], 16)(json 의 seed 와 같음).
   - 모양 채움 0, 무작위 150. 최종 덮음: A12 8, A15 37, A28 7, A34 16, A35 16, A36 5, B7 13. 이번 묶음 안 모양 함수는 A15 3·A28 1·A34 2·A35 3·B7 1 이다.
3. 자체 점검(엔진 없음): runlogs/B-2026-12-15-44/defs_and_check_tv7.py 2d599d3df0df → defs_and_check_tv7.out 7ef945a70c3c(정의 id 없이 개수만). defs 파일도 이 스크립트가 만들었다. tv6 것에서 번호·v6→v7·시드 이름·겹침 목록에 v6 추가만 바꿨다(실행 뒤 머리말 usage 줄의 파일 이름 tv6→tv7 오타만 고침).
   - 150 함수, 중복 0, sweep_defs_v1 밖 0. 파일럿·v1b·v2·v3·v4·v5·v6·exclude_confirm 과 겹침 0(confirm_v1.json 은 열지 않음).
   - 119 타깃(정의 id 의 파일 경로 기준), 같은 타깃 최대 2. defs 순서 = json 순서, CR 0.
   - 목록은 구현 세션에 주지 않는다.
4. 생성·실행 스크립트: tv6 것(B-15-38)에서 번호·v6→v7·해시만 바꿨다(diff 는 그 줄들뿐). 하네스 6 파일 sha256 은 B-15-38 harness.sha256 과 같다(stop-causes-4 af530cf102d2 그대로).
   - pre_gen.py 0eaf70be0373. 마른 점검 pre_gen_dry.out d445e6c068fc: exit 0, HEAD 437fb6c 일치, 폐포 22 경로 dirty 0, base_point d2-b.17·gen_cases d2-a.17, deps 엔진 지문 7467ef26d022(새 빌드) 415 타깃 모두 맞음.
   - run_tv7.sh d13b82c11f86: 생성 `gen_cases.py --boundary --defs tuning_v7.defs.txt --out cases_tuning_v7 --commit 437fb6c… --timeout 1800`(IQDEBUG_GEN_FUNC_TIMEOUT=1200) → 실행 harness 폴더 `run_exec_v2.py --sample ../tuning/tuning_v7.json --cases ../tuning/cases_tuning_v7 --first 150 --no-perturb --out tv7`.
5. 다음: run_tv7.sh 를 바로 돌리고 메모리를 지켜본다(2 GB 아래면 멈추고 알림). 생성 끝, 실행 끝·손 판정 증거 해시를 차례로 보낸다.
6. 상태: 검증 요청(2–4). 엔진 곧 시작, anvil 0.

## B-2026-12-15-45 — 검증 회신 기록(tv7 목록 통과), tv7 생성·실행 끝, 손 판정 증거, 새 H1 실패 2 후보 — 검증 요청

1. 검증 회신(B-15-44 tv7 목록 통과, 독립 대조): 해시 3 개 같음, seed 73622326 재계산 같음, 150·중복 0, v1b–v6·파일럿·confirm_v1·exclude_confirm 겹침 0, sweep_defs_v1 밖 0, 타깃 119·최대 2, defs 순서·CR 0. 실행 뒤 VERIFY_B 로 묶는다.
2. 생성(run_tv7.sh, exit 0): 생성기 d2-b.17, engine_commit 437fb6c. 걸린 시간은 사용자 병행 작업 중이라 측정값 아님(cases_tuning_v7.gen.start/end).
   - 150 함수 stage ok 150, 케이스 150, invalid 0, gen.log 에 Traceback 0. manifest.json sha256 2a63501f42c2be81b66e3029d04fbcbd3acc686dd597debdc18fc559078e5a74(runlogs/B-15-44/manifest.sha256).
   - completeness full 81 / partial 41 / unsupported 28(yul 18, eth_transfer 5, library_storage_param 5). yul 세부 state_op 9·pointer 4·unparsed 2·control 1·static:state_op 1·static:state_op,unparsed 1.
   - engine_check ok 134 / yul_unsupported 16. unfilled_by tool 96 / generator 53 / unknown 0. slot_check_ast_only 2, const_diff_functions 26. evaluate 60 s 넘음 1(최대 88.6 s), 상한 닿음 0.
3. 실행(harness 폴더 run_exec_v2.py --out tv7, exit 0, 하네스 판 c48b4f24ebe4·fd48c6a9be79·551b76eb9e10·141a284dc6ba 그대로): 걸린 시간은 측정값 아님.
   - results/exec/tv7.jsonl f0ff650678953d19f2022f055fecd77262f8a9bc828643ba05ad495932cb7966, tv7.meta.json 934e878332c5, tv7.log 58734eab5b97, tv7.plans 148 파일.
   - OK 145(normal 115, revert 26, panic 0x11 3, panic 0x32 1), BAD 5.
   - BAD H3 unimplemented_reached 3(#7 CToken._addReservesInternal, #94 Borrowable.borrowBalanceSnapshot, #112 WrappedPosition.getSharesToUnderlying): 알려진 꼴(27-56).
   - BAD H1_build 2 — 앞 묶음들(t1b–tv6)에 없던 이유다. 아래 4 에서 원인을 본다.
   - 메모리 감시(20 s, 2 GB 아래 경고): 경고 0. 끝난 뒤 감시 멈춤. 엔진·anvil 프로세스 0.
4. 새 H1 실패 2 원인(엔진 없음, 소스·케이스·solc AST 만 봄):
   - (가) #136 LinearInterestModel.calculateInterestAmount(uint256,uint256,uint256,bool,uint256) H1_build function_not_found. 소스의 뒤 두 파라미터가 이름 없는 `bool,` `uint256` 이다. 케이스 params 는 4 개(depositAmount·depositPeriodInSeconds·moneyMarketInterestRatePerSecond·이름 "" uint256)라 `bool` 이 빠졌다. make_cases.py:896 이 `params_out = {p["name"]: …}` 로 이름을 열쇠로 모아 이름 없는 두 파라미터가 한 칸으로 합쳐진 것으로 본다. 하네스는 케이스 params 의 타입 목록(uint256×4)으로 함수를 찾으므로 못 찾고 멈춘다 — 멈춘 것 자체는 맞는 동작이다(조용히 sig 로 바꾸면 4 인자로 5 인자 함수를 부르게 된다). 결함 후보 = 생성기(케이스 params 에서 이름 없는 파라미터가 사라짐). 구현 세션 영역이라 진단을 맡긴다.
   - (나) #141 Pausable.setPaused(bool) H1_build stub_none_found. Pausable 은 `abstract contract Pausable is Owned` 이고 함수는 모두 구현돼 있다. solc 0.8.2 AST 는 fullyImplemented=false 다 — 기반 Owned 의 생성자 인자(`constructor(address _owner)`)를 주지 않았기 때문이다. 시험 소스로 확인: `abstract contract A { function f() external {} }` 는 fullyImplemented=true, `abstract contract Q is O { … }`(O 생성자 인자 없음)는 false(scratchpad, 정의 id 없음). 하네스 case_v2.harness_for 는 fullyImplemented=false 를 "미구현 함수가 있다" 로만 읽어 _unimplemented_stubs 를 부르고, stub 이 0 이면 stub_none_found 로 멈춘다. 그런데 빠진 생성자 인자는 이미 _harness_ctor 가 하네스 생성자에서 받아 넘기고, 배포는 런타임 코드를 anvil_setCode 로 놓아 생성자를 돌리지 않는다. 결함 후보 = 하네스(fullyImplemented=false 의 두 번째 원인 "기반 생성자 인자 없음" 을 빠뜨림). baseline 영역.
   - (나) 고침 안(아직 고치지 않음): _unimplemented_stubs 에서 미구현 함수가 0 이고 선형화 사슬에 인자를 받지 못한 기반 생성자가 있으면(= _harness_ctor 가 받아 넘기는 것이 있으면) stub 없이 "" 를 돌려준다. 둘 다 아니면 지금처럼 stub_none_found 로 멈춘다(조용한 넘김 없음). 고치면 case_v2 판이 바뀌므로 before/ 복사 뒤 판 기록, tv7 #141 만 다시 돌릴지 묶음 전체를 다시 돌릴지는 검증 세션·사용자 결정을 따른다.
5. 손 판정 증거(harness 폴더 `stop_causes.py --run tv7 --evidence --out ../../reviews/runlogs/B-2026-12-15-44/tv7_evidence`, stop-causes-4): evidence.json 7d5922cd9f9b204409fc913ef064b50a4fed79c5ec7a1a1a5ff49ba553067e68, n 28, carried 0, 판정할 것 28, 원문 못 찾음 0.
6. 다음: 증거 28 을 독립 판정한다(판례는 labels_*_final 에서). 판정 해시를 먼저 보내고 교환한다. (가)(나) 는 판정과 별도로 결함 후보로 올린다 — tv7 연속 수는 이 두 후보의 결론 전까지 보류.
7. 상태: 검증 요청(1–5). 엔진 0, anvil 0.

## B-2026-12-15-46 — 검증 회신 기록(H1 두 건 결함·다시 돌리는 범위), tv7 판정 교환 28/28, 최종 집계 — 검증 요청

1. 검증 회신(B-15-45 중간): 새 H1 실패 두 건 모두 결함, 고치는 방향.
   - (가) #136 이름 없는 파라미터: 검증 세션이 make_cases.py 896 행에서 원인 확인. 생성기 결함이라 구현 세션에 넘김(d2-b.18, 위치 기준 일반 고침).
   - (나) #141 Pausable: 하네스 결함. 고침 안(미구현 함수 0 이고 인자를 못 받은 기반 생성자만 있으면 stub 없이 진행, 그 밖은 지금처럼 멈춤)에 동의. fullyImplemented=false 의 두 원인을 나눠 읽는 일반 고침이라 사용자 결정 거리가 아니다(VERIFY_B-2026-12-15-12 의 하네스 결함 고침과 같은 처리).
   - 다시 돌리는 범위: tv7 전체는 다시 돌리지 않는다. tv7 은 새 결함 종류 2·연속 수 0 이고 다시 돌려도 셈이 바뀌지 않는다. tv7 결과(OK 145·BAD 5)를 그대로 집계하고 #141 은 ⑦. 고친 뒤 #141 하나만 확인용으로 돌린다(tv7 집계를 바꾸지 않는 별도 기록) — 하네스 회귀(기존 시험)도 함께.
   - 순서: 지금 엔진 차례는 구현 세션(생성기 고침·250 비교). baseline 은 독립 판정과 하네스 코드 고침(실행 없음)까지만 하고, #141 확인 실행(anvil)은 검증 세션이 엔진을 놓았다고 알린 뒤. tv8 은 생성기 d2-b.18 과 새 하네스 판이 모두 커밋된 뒤 뽑는다.
2. 해시 교환(내용 보기 전): baseline baseline_labels_tv7.json a529d0c7945c65314d5d7a85099951125189f582fe0c35baa99339cc7a6465e6(make_baseline_labels_tv7.py 6ba2615511f3) → 검증 세션 verify_labels_tv7.json 60906af4d69c45020dabdd9b9b2531d58a3f24ec19b1e0cd9efad2f8307cbdb7(evidence/verify/stop_causes_tv7/, 파일 sha256 직접 확인). 판례는 labels_*_final(t1b_b13_h7·tv2_h7·tv3_h7·tv4hf·tv5·tv6) 쪽에서만 찾았다.
3. 대조: 28 건 모두 class 같음(불일치 0, 양쪽 각자 확인). 분포 ①a 7·①b 2·② 7·③ 3·④ 2·⑧ 7.
4. 최종 판정: runlogs/B-2026-12-15-44/make_tv7_final.py d115eb1ff315 → labels_tv7_final.json d558b1b523c8736e02ba3dd358bcc9675caf0baf50c4a1c1d900e2c24d61a127(입력 해시·짝·불일치 0·needs_label/stale 0 을 assert, src agree 28).
   - 처음 만든 판(머리말·resolved 에 항목 번호 B-15-47 로 잘못 적음, labels 1f6922b477c4)은 보내기 전에 번호만 B-15-46 으로 고쳐 다시 만들었다. class·why 는 같다.
5. 최종 집계(harness 폴더 `stop_causes.py --run tv7 --labels …/labels_tv7_final.json --out …/tv7_classes`, stop-causes-4): classes.jsonl 6f7c90a88793e611844b0a3eada65183b3df01f9d09fc86117bde31bc0f94c0e, summary.json 381c588390477cf7835beee332f579588f39614b19a96d67f72530f9a6171784.
   - normal 115, 멈춤 35: ①a 7, ①b 3(손 2 + 자동 panic 0x11 1), ② 7, ③ 3, ④ 2, ⑥ 1(자동 panic 0x32), ⑦ 5(자동: H3 unimplemented_reached 3, H1 function_not_found #136, H1 stub_none_found #141), ⑧ 7. label 28 / auto 7, 합 150.
6. tv7 연속 수: 새 결함 종류 2(생성기 이름 없는 파라미터 합쳐짐, 하네스 기반 생성자 인자 없음의 fullyImplemented=false) → 0(검증 세션: 구현 세션 진단이 오면 확정).
7. 다음: 하네스 (나) 고침(코드만, 실행 없음) — B-2026-12-15-47(before/ 사본은 runlogs/B-2026-12-15-47/before/case_v2.py c48b4f24ebe4, 이번 항목 전에 복사).
8. 상태: 검증 요청(2–5). 엔진 0, anvil 0.

## B-2026-12-15-47 — 검증 회신 기록(B-15-44–46 통과), 하네스 (나) 고침(case_v2 a27d30fb182d, 코드만) — 검증 요청

1. 검증 회신(VERIFY_B-2026-12-15-44): B-15-44–46 통과(목록·생성·실행·손 판정·최종 집계). 해시 labels_tv7_final d558b1b523c8·make_tv7_final d115eb1ff315·classes 6f7c90a88793·summary 381c58839047 다시 계산 같음, 불일치 0, 집계 150 같음. 새 결함 종류 2·연속 수 0.
   - full 인데 unfilled 가 있는 두 케이스는 write_only 칸이라 생성기 규칙대로 full — 결함 아님(검증 세션 확인).
   - 하네스 고침은 코드만. #141 확인 실행과 지난 묶음 H.sol stub 줄 대조는 구현 세션이 엔진을 놓았다고 검증 세션이 알린 뒤.
2. (나) 하네스 고침: case_v2.py c48b4f24ebe4 → a27d30fb182d7d5a48ac807c8feadf680faa353b55091e2a0583db58931a5fee(LF 그대로 — 고치기 전에도 CR 0, 1,805 → 1,818 줄, git diff +17 −4). 고치기 전 사본 runlogs/B-2026-12-15-47/before/case_v2.py c48b4f24ebe4.
   - `_unprovided_ctors(idx, cdef)` 를 새로 둔다: 상속 사슬에서 아직 인자를 받지 못한, 파라미터 있는 생성자 목록(대상 계약 자신 포함). `_harness_ctor` 에 있던 계산을 그대로 옮긴 것이고, `_harness_ctor` 는 이 목록으로 하네스 생성자를 만든다(출력 같음, 아래 3).
   - `_unimplemented_stubs`: 미구현 함수가 0 일 때, 대상 계약이 아닌 기반 생성자 중 인자를 받지 못한 것이 있으면 stub 없이 "" 를 돌려준다(solc fullyImplemented = false 의 두 번째 원인 — 그 인자는 _harness_ctor 가 하네스 생성자에서 받아 넘기고, 배포는 런타임 코드를 놓아 생성자를 돌리지 않는다). 둘 다 아니면 지금처럼 stub_none_found 로 멈춘다(조용한 넘김 없음).
   - 원인 확인(B-15-45 4 (나)): solc 0.8.2 시험 소스에서 `abstract contract A { function f() external {} }` 는 fullyImplemented=true, 기반 생성자 인자를 주지 않은 `abstract contract Q is O {…}` 는 false.
3. anvil·forge·solc 실행 없이 확인: runlogs/B-2026-12-15-47/check_stub_ctor.py 2f134c94b9a0 → check_stub_ctor.out af582d5dad5b(정의 id 없음).
   - 합성 AST, 고치기 전 → 뒤:
     - c1 Pausable 꼴: stub_none_found → "" (바뀐 것은 이것뿐).
     - c2 상속 지정자로 인자를 줌, c3 대상 자신 생성자만 인자 있음, c5 대상 생성자 modifier 자리로 인자를 줌: 모두 stub_none_found 그대로.
     - c4 미구현 함수 + 기반 인자 없음: stub 한 줄 그대로.
     - _harness_ctor 출력은 다섯 경우 모두 같음.
   - 하네스 작업 폴더의 기존 빌드 산출물(work/*/exec_v2/*/out/build-info, 읽기만) 1,151 개, 계약 11,451 개: _harness_ctor 출력 11,451 모두 같음. fullyImplemented = false 인 contract 937 개 중 _unimplemented_stubs 결과 928 같음, 9 다름 — 9 개 모두 이름 Pausable 이고 stub_none_found → "" 이다.
   - 지금까지 실행 기록 results/exec/*.jsonl 의 stub_none_found 행은 tv7 1(#141)뿐이다. 그 밖의 경로는 출력이 같으므로 지난 묶음 결과가 바뀔 수 있는 곳은 이 한 행뿐이다.
4. 다음(엔진 차례를 받은 뒤): (1) #141 하나만 확인 실행 — harness 폴더 `run_exec_v2.py --sample ../tuning/tuning_v7.json --cases ../tuning/cases_tuning_v7 --only <정의 id 파일(sealed)> --first 150 --no-perturb --out tv7_hfixB_smoke`. 결과는 tv7 집계를 바꾸지 않는 별도 기록. (2) 지난 묶음 H.sol stub 줄 대조(검증 세션 요청). 3 의 빌드 산출물 대조가 같은 내용을 anvil 없이 이미 보였으므로, (2) 를 따로 돌릴지 검증 세션 판단을 받는다.
5. 상태: 검증 요청(2–3). 엔진 0, anvil 0. 하네스 판이 바뀌었으므로 tv8 은 이 판(검증·커밋 뒤)과 생성기 d2-b.18 로 뽑는다.

## B-2026-12-15-48 — 검증 회신 기록(B-15-47 통과), #141 확인 실행 준비(엔진 없음) — 기록 알림

1. 검증 회신(B-15-47 통과): case_v2.py a27d30fb182d·before c48b4f24ebe4·check_stub_ctor.out af582d5dad5b 다시 계산 같음. diff 가 보고대로이고 일반적 고침(fullyImplemented=false 의 두 원인을 나눠 읽음, 꼴별 예외 아님).
   - 오프라인 대조(빌드 산출물 11,451 계약 _harness_ctor 같음, 미구현 937 중 다른 9 모두 Pausable, 실행 기록 stub_none_found 는 tv7 #141 하나)가 지난 묶음 H.sol stub 줄 대조를 anvil 없이 덮으므로 따로 돌리지 않는다(검증 세션 판단).
   - #141 확인 실행(tv7_hfixB_smoke)은 구현 세션이 생성기 고침·250 비교를 마치고 엔진을 놓았다고 검증 세션이 알린 뒤. 결과는 tv7 집계를 바꾸지 않는 별도 기록.
2. 준비(엔진 없음): --only 파일 sealed/tv7_hfixB_only.txt sha256 13583b7a240c420663ff8abe892a8c28c9d5fcc4166cabbeaf041a51be0a5749(1 줄, LF, 정의 id 라 sealed). tuning_v7.defs.txt 의 Pausable 줄 하나이고, cases_tuning_v7/Pausable_7bfdcb49 케이스의 definition_id 와 같음을 cmp 로 확인했다.
   - 실행 명령(신호 뒤, harness 폴더): `IQDEBUG_SOLC_DIR=../../solc run_exec_v2.py --sample ../tuning/tuning_v7.json --cases ../tuning/cases_tuning_v7 --only ../sealed/tv7_hfixB_only.txt --first 150 --no-perturb --out tv7_hfixB_smoke`.
3. 상태: 기록 항목. 엔진 0, anvil 0. 신호 대기.

## B-2026-12-15-49 — 엔진 차례 신호, #141 확인 실행(tv7_hfixB_smoke): H1–H4 통과·normal — 검증 요청

1. 신호(검증 세션 전달): 구현 세션이 I-160(생성기 d2-b.18)을 마치고 엔진을 놓음(04:36, 남은 프로세스 없음). #141 확인 실행만, 다른 엔진·anvil 작업 없음.
2. 실행(harness 폴더, 04:37:32–04:37:41, 한 프로세스): `IQDEBUG_SOLC_DIR=../../solc run_exec_v2.py --sample ../tuning/tuning_v7.json --cases ../tuning/cases_tuning_v7 --only ../sealed/tv7_hfixB_only.txt --first 150 --no-perturb --out tv7_hfixB_smoke`, exit 0.
   - 하네스 판(meta): case_v2.py a27d30fb182d, exec_record fd48c6a9be79, run_exec_v2 551b76eb9e10, common 141a284dc6ba. 케이스는 tv7 것 그대로(manifest 2a63501f42c2, 생성기 d2-b.17).
   - results/exec/tv7_hfixB_smoke.jsonl 52eb3d1a736efe47bc5fc5d13afba7cf1289c7f698e380e5c2ca5223a7d6fb26, .meta.json 7a2f62806654, .log da099fee31bc, .plans 1 파일.
3. 결과: #141 Pausable.setPaused(bool) — H1_build·H2_materialize·H3_execute·H4_observe 모두 ok, prep layer base, exit normal(return 0x), E1=True E2=True, stmts 7, miss 0, mocks 0.
   - 하네스 소스(work/Pausable_7bfdcb49/exec_v2/…/H.sol 519f6ad513a9): `contract __H is Pausable { constructor(address c0) Owned(c0) {} }` — stub 없음, 빠진 기반 생성자 인자는 하네스 생성자가 받아 넘김(B-15-47 고침대로).
4. 이 결과는 tv7 집계를 바꾸지 않는 별도 기록이다(tv7 #141 은 ⑦ 그대로, B-15-46).
5. 상태: 검증 요청(2–3). 실행 뒤 anvil 프로세스 0, 엔진 0.

## B-2026-12-15-50 — 검증 회신 기록(B-15-47·49 통과), tv8 신호, tuning_v8 뽑음(엔진 없음), 생성·실행 시작 — 검증 요청

1. 검증 회신(VERIFY_B-2026-12-15-47): B-15-47(하네스 (나) 고침)·B-15-49(#141 확인 실행 H1–H4 통과·normal) 통과. 그 사이 보류 요청(사용자가 컴퓨터를 옮김)은 실행이 먼저 끝나 그대로 둠(남은 anvil 0). 커밋 24d6819(생성기 d2-b.18·하네스 a27d30fb182d 포함) push.
2. 신호(검증 세션 전달): tv8 목록 → 생성 → 실행. 엔진 차례 = baseline(구현 세션 엔진 안 씀). 한 번에 한 프로세스, 남은 메모리 2 GB 아래면 멈춤. 시간 측정 안 함(사용자 병행 작업 여부 모름 — 걸린 시간은 측정값 아님). 뽑기 전 남은 메모리 5.20 GB/15.75 GB, python·anvil·forge 0.
   - 생성기 d2-b.17 → d2-b.18, 하네스 판 c48b4f24ebe4 → a27d30fb182d. tv7 이 새 결함 종류 2 로 연속 수 0 이므로 tv8 은 새로 세는 첫 묶음이다.
3. tuning_v8 뽑기(엔진 없음): baselines 폴더에서 `tuning/draw_tuning.py --n 8 --size 150 --shapes A12_yul_env_global A15_crypto_precision A28_memory_copy_key A34_try_catch A35_new_contract A36_this_call B7_external_library --prior-batch tuning/tuning_v1b.json … tuning/tuning_v7.json --exclude-defs sealed/exclude_confirm.txt`(draw_tuning 8983baa5960b 그대로, 앞 묶음에 v7 추가).
   - tuning/tuning_v8.json sha256 c971849dd13b4988ba30c5635ffed5f2f3782ade169053a94f8ea1a7247de6ac
   - sealed/tuning_v8.sealed.json sha256 4e1ca487fc9fa7875102462f13975ba63ce112fb599839ab01dd8fa5a24c3c74(봉인)
   - tuning/tuning_v8.defs.txt sha256 4c7bb065081a3dbfebb2627e12a9dda496a51ed09bf798f1b6f40397e0ab50aa(LF 150 줄, json 순서)
   - seed 1339062426 = int(sha256("IQDebug tuning_v8")[:8], 16)(json 의 seed 와 같음). 모양 채움 0, 무작위 150. 이번 묶음 안 모양 함수 A15 4·A28 1·A34 3·B7 2.
4. 자체 점검: runlogs/B-2026-12-15-50/defs_and_check_tv8.py c71ca2adaa07 → .out 04bf3f62c263: 150, 중복 0, sweep_defs_v1 밖 0, 파일럿·v1b–v7·exclude_confirm 겹침 0, 121 타깃, 같은 타깃 최대 2, CR 0, errors []. 목록은 구현 세션에 주지 않는다.
5. 생성·실행 스크립트(tv7 것에서 번호·v7→v8·해시만 바꿈): pre_gen.py 67cdfc0b3cf1, run_tv8.sh 1363176decf5. 마른 점검 pre_gen_dry.out 3978b3814117: exit 0, HEAD 24d6819 일치, 폐포 22 경로 dirty 0, base_point d2-b.18·gen_cases d2-a.17, deps 엔진 지문 7467ef26d022 415 타깃 맞음(d2-b.18 은 생성기만 바꿔 엔진 지문 그대로).
6. 다음: run_tv8.sh 를 바로 돌리고 메모리를 지켜본다(20 s, 2 GB 아래 경고). 생성 끝·실행 끝·증거 해시를 보낸다.
7. 상태: 검증 요청(3–5). 엔진 곧 시작.

## B-2026-12-15-51 — 검증 회신 기록(tv8 목록 통과), tv8 생성·실행 끝, 엔진 오류 1(자기 캐스트 회귀), 손 판정 증거 — 검증 요청

1. 검증 회신(B-15-50 tv8 목록 통과, 독립 대조): 해시 3 개 같음, seed 규칙대로, 150·중복 0·CR 0·defs 순서 = json 순서, sweep_defs_v1 밖 0, confirm_v1·exclude_confirm·v1b–v7·superseded v1·파일럿 겹침 0, 타깃 121·최대 2.
2. 생성(run_tv8.sh, exit 0, 생성기 d2-b.18, engine_commit 24d6819, 걸린 시간 측정값 아님): 150 함수 stage ok 150, 케이스 150, invalid 0, Traceback 0. manifest.json sha256 682253b73015a621ba6d5ea5f98d59797f67c2aec59e1fa9a772968357e02ad4.
   - completeness full 71 / partial 47 / unsupported 32(yul 20, library_storage_param 8, eth_transfer 4). yul 세부 state_op 10·control 3·pointer 3·unparsed 1·static:control 1·static:state_op 1·static:control,state_op,unparsed 1.
   - engine_check ok 132 / yul_unsupported 17 / engine_error 1. unfilled_by tool 182 / generator 51 / unknown 0. slot_check_ast_only 0, const_diff_functions 32. evaluate 60 s 넘음 3(최대 99.1 s), 상한 닿음 0.
3. engine_error 1(새 결함 종류): CErc20Delegator.borrowRatePerBlock — `ValueError: call to 'staticcall': no function of that name in ['CErc20Delegator', …]`, delegateToViewImplementation 의 `address(this).staticcall(…)`(CErc20Delegator.sol 449). 같은 꼴 지난 묶음 4 함수(tv3 2·tv5 2)는 yul_unsupported 였고 engine_error 0.
   - baseline 추정(생성 끝 알림): D2-47 자기 캐스트 고침이 `address(this).staticcall` 을 this.f() 길로 보냄.
   - 검증 세션 확인(코드 읽기): IReturnKey.self_cast_receiver 가 형변환을 벗겨 this 가 나오면 참이라 `address(this)` 도 참, Evaluation.py 3562 행이 this.f() 길로 보내 'staticcall' 함수를 찾다 예외. SELF_CAST_CALL_DESIGN.md 13 행은 주소 내장 멤버(call·balance 등)를 대상 밖으로 둔다 — 설계와 어긋난 I-157 회귀. 엔진 고침은 코어 수정이라 사용자 승인 뒤 구현 세션, 재현은 tv8 실행 뒤.
4. 실행(harness 폴더 run_exec_v2.py --out tv8, exit 0, 하네스 판 case_v2 a27d30fb182d·exec_record fd48c6a9be79·run_exec_v2 551b76eb9e10·common 141a284dc6ba, harness.sha256 그대로 기록): 걸린 시간 측정값 아님.
   - results/exec/tv8.jsonl e6105abe86aeeb4f9b2b79d0d4926668cace8781bcfbcbfd21645615dd42b434, tv8.meta.json 10fb6990ea04, tv8.log f6299b957c34, tv8.plans 147 파일.
   - OK 143(normal 112, revert 28, panic 0x11 2, panic 0x32 1), BAD 7 — 모두 이미 기록된 종류다.
     - H3 unimplemented_reached 4(UsingLiquidityProtectionService.LPS_beforeTokenTransfer·disableProtection, CToken.borrowBalanceCurrent, Rewards.getSupplyReward): 27-56.
     - H2 cg2_value_conflict 1(CErc20.liquidateBorrow): 27-67 기록된 한계(B-15-43).
     - H2 cg2_callsite_unresolved 1(CompoundLens.cTokenMetadata, 칸 "EIP20Interface().decimals()", 지점 원문 2 — tv6 cTokenMetadataAll 과 같은 detail): 반복 밖이라 I-156 (가) 3 의 "27-37 (3) 하네스가 처리, 못 하면 명시적 실패" 에 해당하는 기록된 처리로 본다(반복 안이던 tv6 것만 생성기 결함이었음). 검증 세션 확인 요청.
     - H1 storage_ref_param_external 1(ERC20Snapshot._valueAt, struct storage 파라미터): 하네스 설계 때 정한 명시적 미지원(tv3 _lastSnapshotId·tv4 RewardsManager._deposit 와 같은 종류).
   - engine_error 함수 CErc20Delegator.borrowRatePerBlock 은 하네스에서 OK·revert(CErc20Delegator.sol 238, target) — 증거 #9 로 판정한다.
   - 메모리 감시(20 s, 2 GB 아래 경고): 경고 0, 끝난 뒤 멈춤. 엔진·anvil 0.
5. 손 판정 증거(stop-causes-4, harness 폴더 `stop_causes.py --run tv8 --evidence --out ../../reviews/runlogs/B-2026-12-15-50/tv8_evidence`): evidence.json d3407d828a0f4d2e245fc599d3bc014d3a007d081f4e3ee5757d14c5358c7e99, n 29, carried 0, 판정할 것 29, 원문 못 찾음 0.
6. tv8 연속 수: 새 결함 종류 1(엔진 자기 캐스트 회귀) → 0(확정은 판정을 마친 뒤).
7. 다음: 증거 29 를 독립 판정(판례는 labels_*_final), 해시 먼저 교환.
8. 상태: 검증 요청(2–5). 엔진 0, anvil 0.

## B-2026-12-15-52 — 검증 회신 기록(tv8 엔진 회귀 확인·cTokenMetadata 판단), tv8 판정 교환 29/29, 최종 집계 — 검증 요청

1. 검증 회신:
   - engine_error(CErc20Delegator.borrowRatePerBlock) 추정 맞음(검증 세션 코드 확인, B-15-51 3). 실행은 끝까지, 이 함수도 증거에 넣음. 엔진 고침은 코어 수정이라 사용자 승인 뒤 구현 세션(I-161 진행 중).
   - B-15-51 의 cg2_callsite_unresolved(CompoundLens.cTokenMetadata) 판단 맞음: 반복 밖이고 수신자 `EIP20Interface(cToken.underlying())` 가 실행 중에만 정해지므로 27-37 (3) 기록된 처리, ⑦ 자동. 반복 안이던 tv6 cTokenMetadataAll 만 27-37 (1) 적용 누락이었다.
2. 해시 교환(내용 보기 전): baseline baseline_labels_tv8.json 1fbd55683e7ed11876bbb3a73b5eed866ba6abcb1272c7f701f9a3d51b8a1e07(make_baseline_labels_tv8.py cff9035751ea) → 검증 세션 verify_labels_tv8.json 8b6e518af94add0917f9738e8ddf1d5f9866a43deafc4cf08a15cff52f41e227(evidence/verify/stop_causes_tv8/, 파일 sha256 직접 확인). 판례는 labels_*_final 에서만 찾았다.
   - make_baseline_labels_tv8.py 는 처음 만들 때 tv7 스크립트 꼬리를 줄 번호로 잘라 붙여 `ev` 정의가 빠졌다(NameError, 출력 없음). `ev = json.load` 줄부터 붙이도록 다시 만들었다 — J 와 판정 내용은 그대로다.
3. 대조: 29 건 모두 class 같음(불일치 0, 양쪽 각자 확인). 분포 ①a 3·①b 4·② 8·③ 3·⑥ 1·⑧ 10.
4. 최종 판정: runlogs/B-2026-12-15-50/make_tv8_final.py ab6809843e5f(make_tv7_final 에서 번호·해시·29 만 바꿈) → labels_tv8_final.json 90a802acb094c9cb4b943cd782217e4ad03e141a31f81a74ca349126f381cb11(입력 해시·짝·불일치 0·needs_label/stale 0 assert, src agree 29).
5. 최종 집계(stop-causes-4, `stop_causes.py --run tv8 --labels …/labels_tv8_final.json --out …/tv8_classes`): classes.jsonl d20f8eaa5c30949e609548bc4ea2e0867547be828c34319b14e21f900c3712d8, summary.json 800ae9fd89b1160cafc6d48009bce9c8e42863e2ccc5acb999bc88f0cab16432.
   - normal 112, 멈춤 38: ①a 3, ①b 5(손 4 + 자동 panic 0x11 1), ② 8, ③ 3, ⑥ 2(손 1 + 자동 panic 0x32 1), ⑦ 7(자동 BAD 7: H3 unimplemented_reached 4, H2 cg2_value_conflict 1, H2 cg2_callsite_unresolved 1, H1 storage_ref_param_external 1), ⑧ 10. label 29 / auto 9, 합 150.
6. tv8 연속 수: 새 결함 종류 1(엔진 자기 캐스트 회귀 — `address(this).staticcall`, I-161 에서 고치는 중) → 0. 나머지 BAD 6 은 기록된 종류(27-56·27-67·명시적 미지원·27-37 (3)).
7. 다음: 구현 세션 I-161 재빌드·회귀 중이라 엔진·anvil 쓰지 않음. tv9 는 I-161 커밋 뒤 검증 세션 신호로.
8. 상태: 검증 요청(2–5). 엔진 0, anvil 0.

## B-2026-12-15-53 — 검증 회신 기록(B-15-50–52 통과), tv9 대기 — 기록 알림

1. 검증 회신(VERIFY_B-2026-12-15-50): B-15-50–52 통과(목록·생성·실행·손 판정·최종 집계). labels_tv8_final 90a802acb094·make_tv8_final ab6809843e5f·classes d20f8eaa5c30·summary 800ae9fd89b1 다시 계산 같음, 불일치 0, 집계 150 같음(label 29·auto 9).
   - make_baseline_labels_tv8.py 첫 판 NameError 는 해시 교환 전 일이라 독립성에 영향 없음(검증 세션 판단).
   - tv8: 새 결함 종류 1(엔진 자기 캐스트 회귀), 연속 수 0 확정.
2. 다음: I-161(엔진 고침)이 끝나 커밋된 뒤 검증 세션 신호로 tv9 를 뽑는다(같은 규칙, seed "IQDebug tuning_v9", prior-batch v1b–v8). 그때까지 엔진·anvil 쓰지 않음.
3. 상태: 기록 항목. 엔진 0, anvil 0.

## B-2026-12-15-54 — 검증 알림 기록(I-161 커밋 51cdbe0), tv9 계속 대기 — 기록 알림

1. 검증 알림: I-161(자기 캐스트 회귀 두 건)이 검증을 통과해 커밋 51cdbe0 으로 push 됨. 생성기 d2-b.19.
2. 사용자가 엔진 고침 하나를 더 정함(자기 자신에게 하는 저수준 call·delegatecall 뒤 자기 상태 ⊤). tv9 는 그 고침이 커밋된 뒤 검증 세션 신호로 뽑는다(같은 규칙, seed "IQDebug tuning_v9", prior-batch v1b–v8). 시작할 때 HEAD·생성기 판·엔진 지문을 다시 적는다.
3. 상태: 기록 항목. 엔진 0, anvil 0.

## B-2026-12-15-55 — tv9 신호, tuning_v9 뽑음(엔진 없음), 생성·실행 시작 — 검증 요청

1. 신호(검증 세션 전달, 사용자 결정): "한계로 기록하고 tv9 시작하자" — 자기 주소 저수준 호출(자기 자신에게 하는 call·delegatecall 뒤 자기 상태)은 엔진을 고치지 않고 한계로 기록한다. 낮 시간대지만 사용자가 지금 시작을 정함(걸린 시간은 측정값 아님). 엔진 HEAD 51cdbe0 그대로, 생성기 d2-b.19, 하네스 a27d30fb182d. 한 번에 한 프로세스, 남은 메모리 2 GB 아래면 멈춤. 뽑기 전 남은 메모리 6.19 GB, python·anvil·forge 0.
   - tv8 이 새 결함 종류 1 로 연속 수 0 이므로 tv9 는 새로 세는 첫 묶음이다.
2. tuning_v9 뽑기(엔진 없음): baselines 폴더에서 `tuning/draw_tuning.py --n 9 --size 150 --shapes A12_yul_env_global A15_crypto_precision A28_memory_copy_key A34_try_catch A35_new_contract A36_this_call B7_external_library --prior-batch tuning/tuning_v1b.json … tuning/tuning_v8.json --exclude-defs sealed/exclude_confirm.txt`(draw_tuning 8983baa5960b 그대로, 앞 묶음에 v8 추가).
   - tuning/tuning_v9.json sha256 80240888e7eaa563eb37add7b1407093b8e0825f1f48be7d9aec3b15a158f929
   - sealed/tuning_v9.sealed.json sha256 c1dc87e3a95ce68c5072cde172970574634db57c96c0d2f58f64edf2c6b91fce(봉인)
   - tuning/tuning_v9.defs.txt sha256 7b5b3acef7af74e6e4a650bb8b5d8c5c4035690719908177c44f11270f7e3610(LF 150 줄, json 순서)
   - seed 3528830468 = int(sha256("IQDebug tuning_v9")[:8], 16)(json 의 seed 와 같음). 모양 채움 0, 무작위 150. 이번 묶음 안 모양 함수 A15 2·A34 1·A35 1·A36 1.
3. 자체 점검: runlogs/B-2026-12-15-55/defs_and_check_tv9.py 76ed9f0751ce → .out 892d97c4e87a: 150, 중복 0, sweep_defs_v1 밖 0, 파일럿·v1b–v8·exclude_confirm 겹침 0, 114 타깃, 같은 타깃 최대 2, CR 0, errors []. superseded v1·confirm_v1 겹침은 baseline 이 열지 않으므로 검증 세션 대조에 맡긴다. 목록은 구현 세션에 주지 않는다.
4. 생성·실행 스크립트(tv8 것에서 번호·v8→v9·해시만 바꿈, 자체 점검에 v8 겹침 추가, 물려받은 주석 오타 둘 — usage 의 tv8·"목록만 v6" — 를 tv9·v9 로 고침): pre_gen.py ac30ba2e2c6c, run_tv9.sh a7183a337a04. 마른 점검 pre_gen_dry.out 242bda549778: exit 0, HEAD 51cdbe0 일치, 폐포 22 경로 dirty 0, base_point d2-b.19·gen_cases d2-a.17, deps 엔진 지문 a28eb72d578c(I-161 재빌드, tv8 의 7467ef26d022 에서 바뀜) 415 타깃 맞음.
5. 다음: run_tv9.sh 를 바로 돌리고 메모리를 지켜본다(20 s, 2 GB 아래면 멈춤). 생성 끝·실행 끝·목록·manifest·jsonl·evidence 해시를 보낸다.
6. 상태: 검증 요청(2–4). 엔진 곧 시작.

## B-2026-12-15-56 — 검증 회신 기록(tv9 목록 통과), tv9 생성·실행 끝, 손 판정 증거 — 검증 요청

1. 검증 회신(B-15-55 tv9 목록 통과, 독립 대조): 해시 3 개 같음, seed 3528830468 규칙대로, 150·중복 0·CR 0·defs 순서 = json 순서, sweep_defs_v1 밖 0, confirm_v1·superseded v1·exclude_confirm·v1b–v8·파일럿 겹침 0, 타깃 114·최대 2. 엔진 지문 a28eb72d578c 는 I-161 재빌드 판이라 7467ef26d022 와 다른 것이 맞음.
2. 생성(run_tv9.sh, exit 0, 생성기 d2-b.19, engine_commit 51cdbe0, 걸린 시간 측정값 아님): 150 함수 stage ok 150, 케이스 150, invalid 0, Traceback 0. manifest.json sha256 03f6e68d93382cab6969afe1cdda01fd82e9658162d8ab7e4718f39375f680f3(runlogs/B-2026-12-15-55/manifest.sha256 와 같음).
   - completeness full 76 / partial 48 / unsupported 26(yul 15, library_storage_param 5, eth_transfer 6). yul 세부 state_op 6·pointer 5·control 3·static:state_op 1.
   - engine_check ok 135 / yul_unsupported 15 / engine_error 0. unfilled_by tool 95 / generator 27 / unknown 0. slot_check_ast_only 3(tv7 2 와 같은 항목), const_diff_functions 27. evaluate 60 s 넘음 0(최대 4.0 s), 상한 닿음 0.
3. 실행(harness 폴더 run_exec_v2.py --out tv9, exit 0, 150 행 모두 하네스 판 case_v2 a27d30fb182d·exec_record fd48c6a9be79·run_exec_v2 551b76eb9e10·common 141a284dc6ba, runlogs/B-2026-12-15-55/harness.sha256 기록): 걸린 시간 측정값 아님.
   - results/exec/tv9.jsonl 13c1e35913d3befb7875f2a0d40f14e773223d0d47c104a69afc9e604108041b, tv9.meta.json 39a5da72efb9, tv9.log 6b2a3cd5fd36, tv9.plans 149 파일. Traceback 0.
   - OK 144(normal 118, revert 19, panic 0x11 6, panic 0x32 1), BAD 6 — 모두 이미 기록된 종류다.
     - H3 unimplemented_reached 5(UsingLiquidityProtectionService.revokeBlocked, CToken.balanceOfUnderlying, WrappedPosition.withdraw·_positionWithdraw·withdrawUnderlying): 27-56(구현 없는 함수에 닿음, tv8 의 LPS·CToken 과 같은 종류).
     - H1 storage_ref_param_external 1(VestingVault._syncVotingPower, struct storage 파라미터): 하네스 설계 때 정한 명시적 미지원.
   - 메모리 감시(20 s, 2 GB 아래면 멈춤): 경고 0, 끝난 뒤 멈춤. 남은 python·anvil·forge 0, 남은 메모리 6.08 GB.
4. 손 판정 증거(stop-causes-4, harness 폴더 `stop_causes.py --run tv9 --evidence --out ../../reviews/runlogs/B-2026-12-15-55/tv9_evidence`): evidence.json 9c0a7aedeaec403ce0b2db8dffdac7c21a61ac54044a53aa7e7913f896d72b27, n 21, carried 0, 판정할 것 21, 원문 못 찾음 0.
5. tv9 연속 수: 지금까지 새 결함 종류 0(확정은 판정을 마친 뒤).
6. 다음: 증거 21 을 독립 판정(판례는 labels_*_final), 해시 먼저 교환.
7. 상태: 검증 요청(2–4). 엔진 0, anvil 0.

## B-2026-12-15-57 — 검증 회신 기록(B-15-56 재계산 같음), tv9 판정 교환 20/21, #7 = ⑦(baseline 판정), 최종 집계, 결함 후보 1 — 검증 요청

1. 검증 회신(B-15-56): manifest 03f6e68d9338·jsonl 13c1e35913d3·evidence 9c0a7aedeaec 다시 계산 같음. 집계 같음(engine_check ok 135·yul 15, full 76/partial 48/unsupported 26, OK 144·BAD 6(H3 5·H1 1), full 인데 unfilled 0).
2. 해시 교환(이번에는 검증 세션이 먼저 보냄, 내용 보기 전): 검증 세션 verify_labels_tv9.json 0ff6f562920d710b79e324d079f38fcfabd1eebd1856a7bf4d39664d0cfcf8fc(evidence/verify/stop_causes_tv9/, 파일 sha256 직접 확인) ↔ baseline baseline_labels_tv9.json 8d05e831a5c2e7e236f9bb90ecb2c1f87ba490866bcef2625edfca39d46f6828(make_baseline_labels_tv9.py a52bd508642b, 판례는 labels_*_final 에서만). baseline 은 자기 해시를 보낸 뒤 검증 파일을 열었다.
   - 판례 목록(scratchpad finals_all.txt)에 tv7·tv8 final 57 줄을 더했다(그 전 161 줄은 t1b_b13_h7–tv6).
3. 대조: 21 건 중 20 건 같음. 불일치 1:
   - #7 ConsiderationPure._assertValidBasicOrderParameterOffsets — baseline ⑦ ↔ 검증 ⑧. 검증 세션이 쓴 판례는 B-2026-12-14-24 labels_t1b_b13_final 의 ⑧ 인데, 그 판정은 사용자 결정(B-2026-12-14-27 2, "하네스 실패에 가까운")으로 B-14-27·B-14-46 최종에서 ⑦ 로 바뀌었다. 검증 세션이 baseline ⑦ 에 따르기로 했다(판례 검색이 가장 오래된 판만 남긴 탓, 앞으로 최신 final 사용). 새 결함 종류로 세지 않는다(기록된 한계).
4. 최종 판정: runlogs/B-2026-12-15-55/make_tv9_final.py 8c267533b210(make_tv8_final 에서 번호·해시·21 과, 갈린 곳 [7] 을 baseline 판정으로 두는 부분만 바꿈 — tv6 판의 갈린 곳 처리와 같은 꼴) → labels_tv9_final.json 098b48b92d5bb6a55fb04b9ad232035942f502020de074ced8c4d6b24e6eac42(입력 해시·짝·갈린 곳 [7]·⑦/⑧·needs_label/stale 0 assert, src agree 20·baseline 1).
5. 최종 집계(stop-causes-4, `stop_causes.py --run tv9 --labels …/labels_tv9_final.json --out …/tv9_classes`): classes.jsonl 18c82a2d32e40350ab70fa642112e3342eb5e7c490dfa375f46f92ff9a0deeff, summary.json d76038324fc5d3f61d2a52ac5860713caad40d213b380206e78b719295399caa.
   - normal 118, 멈춤 32: ①a 4, ①b 6(손 2 + 자동 panic 0x11 4), ② 5, ⑥ 1(자동 panic 0x32), ⑦ 7(자동 BAD 6: H3 unimplemented_reached 5, H1 storage_ref_param_external 1 + 손 1 #7), ⑧ 9. label 21 / auto 11, 합 150.
6. 결함 후보(두 판정이 같은 것을 따로 짚음): #2 Asset.markAsRedeemed — ERC721.ownerOf 안 지역변수 `address owner = _owners[tokenId]` 가 상속한 Ownable 의 상태변수 `address public owner`(slot 8)와 이름이 같다. 케이스에 _owners[tokenId] 칸이 없고(sload ERC721.sol 34 줄 0, in_case false, unfilled 에도 없음, completeness full), 대신 상태변수 owner 칸이 a1 로 들어 있다. 칸 도출이 callee 지역변수 이름에 상태변수를 잘못 묶은 것으로 보인다.
   - 검증 세션: 최소 소스로는 재현되지 않음(_owners[id] 가 나옴), 실제 계층(AssetInterface is IERC721, AssetStorage is ERC721URIStorage is ERC721, Ownable)에서만 나는 것으로 보임. 구현 세션이 실제 함수로 진단 중.
   - 판정은 둘 다 ⑧(케이스가 그 칸을 갖지 못한 탓). 결함으로 확인되면 새 결함 종류 1.
7. tv9 연속 수: 구현 세션 진단 뒤 확정(결함이면 0, 아니면 1). 나머지 BAD 6 은 기록된 종류(27-56·명시적 미지원).
8. 상태: 검증 요청(2–5). 엔진 0, anvil 0.

## B-2026-12-15-58 — 검증 회신 기록(B-15-55–57 통과), tv9 연속 수는 #2 진단 뒤 — 기록 알림

1. 검증 회신(VERIFY_B-2026-12-15-55): B-15-55–57 통과(목록·생성·실행·손 판정·최종 집계). make_tv9_final 8c267533b210·labels_tv9_final 098b48b92d5b·classes 18c82a2d32e4·summary d76038324fc5 다시 계산 같음. 최종 판정과 검증 판정은 합의대로 #7 만 다름. 집계 150 = normal 118, ①a 4·①b 6·② 5·⑥ 1·⑦ 7·⑧ 9, label 21·auto 11.
2. tv9 연속 수: #2 Asset.markAsRedeemed 결함 후보를 구현 세션이 엔진으로 진단 중이라 그 뒤 확정(결함이면 0, 아니면 1).
3. 다음: 진단 결과와 다음 묶음 신호를 기다린다. 그때까지 엔진·anvil 쓰지 않음.
4. 상태: 기록 항목. 엔진 0, anvil 0.

## B-2026-12-15-59 — 검증 알림 기록(tv9 #2 결함 확정, 연속 수 0), tv10 대기 — 기록 알림

1. 검증 알림: tv9 #2 Asset.markAsRedeemed 칸 누락을 결함으로 확정(검증 세션도 엔진으로 재현). tv9 = 새 결함 종류 1 → 연속 수 0.
   - 원인(구현·검증 세션 진단): (B) 칸 도출의 callee 조회가 깊이 우선 첫 보유라 Asset 의 첫 부모 계열 IERC721 의 본문 없는 ownerOf 선언을 집었다. 해석기는 C3 선형화로 본문 있는 ERC721.ownerOf 로 가므로 _owners[tokenId] 칸이 빠졌다. (A) require 메시지 문자열 안 "owner" 가 Ownable.owner 칸으로 잡혔다(무해한 군더더기).
   - 해석 자체는 건전했다(_owners[10] = ⊤ 라 revert 경로 포함).
   - 규모: 실제 어긋남 Asset 2 함수, 문자열 리터럴 군더더기 8 함수.
2. baseline 판정 기록 정정: labels_tv9_final #2 의 why 에 적은 원인 추정("상속 상태변수와 같은 이름의 callee 지역변수에 가려")은 틀렸다 — 실제 원인은 위 (B)·(A)다. class ⑧(케이스가 그 칸을 갖지 못한 탓)과 집계는 그대로라 파일은 다시 만들지 않는다(해시 098b48b92d5b 유지).
3. 다음: 구현 세션이 코어 밖 결함 수정(재빌드·회귀·250 비교 포함)을 커밋한 뒤 검증 세션 신호로 tv10 을 뽑는다(같은 규칙, seed "IQDebug tuning_v10", prior-batch v1b–v9). 그때까지 엔진·anvil 쓰지 않음.
4. 상태: 기록 항목. 엔진 0, anvil 0.

## B-2026-12-15-60 — 검증 요청 기록: 묶음 점검에 slot_check_ast_only 추가(tv10 부터) — 기록 알림

1. 검증 세션 요청: 생성 manifest summary 의 slot_check_ast_only(AST 가 읽는 상태변수 뿌리 중 엔진 칸이 없는 것의 수, 행별 _validate/rows.jsonl 의 slot_check.ast_only)를 tv10 부터 생성 뒤 점검에 넣는다.
   - tv9 는 3 이었고 그중 _owners(Asset.markAsRedeemed)가 B-15-59 결함이었다 — 손 판정 전에 잡을 수 있었던 신호. 나머지 2 는 require 메시지에만 쓰는 string(lockedStakeMinTimeStr)이라 무해(검증 세션 판단).
   - v2–v7 의 0 아닌 7 건은 모두 SpaceMonkey immutable deadAddress 거짓 양성이라 지난 묶음에서 놓친 결함 없음(검증 세션 확인).
   - 구현 세션이 immutable·constant 를 신호에서 뺀다. 그 뒤로는 0 이 아니면 행마다 이유를 적고, 설명되지 않으면 결함 후보로 올린다.
2. 준비(엔진 없음): 점검 스크립트 slot_check_report.py d5a397c9f20a(지금은 scratchpad, tv10 때 runlog 폴더로 복사해 해시 기록). manifest summary 값과 행별 수가 같은지 보고(다르면 exit 1), 0 아닌 행을 계약.함수·뿌리 이름만으로 적는다(정의 id 는 쓰지 않음).
   - tv9 로 시험: manifest 3 = 행 3, StakingRewards.stakeLockedFor(lockedStakeMinTimeStr)·StakingRewardsDualV2.migratorStakeLockedFor(_lockedStakeMinTimeStr)·Asset.markAsRedeemed(_owners) — 검증 세션 설명과 같음.
3. tv10 절차에 넣는 곳: run_tv10.sh 생성 끝 뒤 실행 전에 이 보고를 남기고(runlog 폴더 slot_check.out), 생성 끝 알림에 행별 이유와 함께 보낸다. 설명되지 않는 행이 있으면 실행은 하되 손 판정 전에 결함 후보로 올린다.
4. 상태: 기록 항목. 엔진 0, anvil 0.

## B-2026-12-15-61 — tv10 신호, tuning_v10 뽑음(엔진 없음), 생성 시작(실행은 slot_check 보고 뒤) — 검증 요청

1. 신호(검증 세션 전달): I-162–164(칸 도출 결함 수정)가 검증을 통과해 커밋 0c17780 push, 생성기 d2-b.20. 사용자는 다른 작업(강의 영상 등)을 함께 하고 있어 걸린 시간은 측정값 아님. 느리다고 하면 검증 세션이 멈춤 신호를 보낸다. 한 번에 한 프로세스, 남은 메모리 2 GB 아래면 멈춤. 뽑기 전 남은 메모리 4.56 GB, python·anvil·forge 0.
   - tv9 가 새 결함 종류 1 로 연속 수 0 이므로 tv10 은 새로 세는 첫 묶음이다.
2. tuning_v10 뽑기(엔진 없음): baselines 폴더에서 `tuning/draw_tuning.py --n 10 --size 150 --shapes A12_yul_env_global A15_crypto_precision A28_memory_copy_key A34_try_catch A35_new_contract A36_this_call B7_external_library --prior-batch tuning/tuning_v1b.json … tuning/tuning_v9.json --exclude-defs sealed/exclude_confirm.txt`(draw_tuning 8983baa5960b 그대로, 앞 묶음에 v9 추가).
   - tuning/tuning_v10.json sha256 8c0cada714f884b23b1bbdcb8d1b0b9038727b8297b8038633a8cbde1b9a4546
   - sealed/tuning_v10.sealed.json sha256 794ffd1460d7776a1435b52c1be6717a276f57c4f4e729fb0ce7a6c8dca861b3(봉인)
   - tuning/tuning_v10.defs.txt sha256 0ab3bbba6853e1d6248328d515b7a481c2d474234ec44d8bf8f6b31d5ca10183(LF 150 줄, json 순서)
   - seed 2154845013 = int(sha256("IQDebug tuning_v10")[:8], 16)(json 의 seed 와 같음). 모양 채움 0, 무작위 150. 이번 묶음 안 모양 함수 A12 1·A15 7·A34 4·B7 2.
3. 자체 점검: runlogs/B-2026-12-15-61/defs_and_check_tv10.py 8cfe81991776 → .out 58e30595de04: 150, 중복 0, sweep_defs_v1 밖 0, 파일럿·v1b–v9·exclude_confirm 겹침 0, 111 타깃, 같은 타깃 최대 2, CR 0, errors []. superseded v1·confirm_v1 겹침은 검증 세션 대조에 맡긴다. 목록은 구현 세션에 주지 않는다.
4. 스크립트(tv9 것에서 번호·v9→v10·해시만 바꾸고, 자체 점검에 v9 겹침 추가): pre_gen.py 013ea7e3c453. run 스크립트는 slot_check 보고를 실행 전에 보내도록 두 단계로 나눴다 — gen_tv10.sh 7c3fa75d1c1a(pre_gen·harness.sha256·생성·manifest.sha256·slot_check.out), exec_tv10.sh 103d2c7e9804(하네스 실행). 명령 자체는 run_tv9.sh 와 같다. slot_check_report.py 146450ec5673(B-15-60 판을 runlog 로 복사, 머리말 한 줄만 더함).
   - 마른 점검 pre_gen_dry.out ba0127c598aa: exit 0, HEAD 0c17780 일치, 폐포 22 경로 dirty 0, base_point d2-b.20·gen_cases d2-a.17, deps 엔진 지문 f1edb4b7d4a1(I-164 재빌드, tv9 의 a28eb72d578c 에서 바뀜) 415 타깃 맞음.
5. 다음: gen_tv10.sh 를 바로 돌리고 메모리를 지켜본다(20 s, 2 GB 아래면 멈춤). 생성 끝에 slot_check.out 을 행별 이유와 함께 보낸 뒤 exec_tv10.sh 를 돌린다.
6. 상태: 검증 요청(2–4). 엔진 곧 시작.

## B-2026-12-15-62 — 검증 회신 기록(tv10 목록 통과), tv10 생성·slot_check·실행 끝, 새 하네스 결함 종류 후보 1(라이브러리 ABI), 손 판정 증거 — 검증 요청

1. 검증 회신(B-15-61 tv10 목록 통과, 독립 대조): 해시 3 개 같음, seed 2154845013 규칙대로, 150·중복 0·CR 0·defs 순서 = json 순서, sweep_defs_v1 밖 0, confirm_v1·superseded v1·exclude_confirm·v1b–v9·파일럿 겹침 0(이전 목록 11 개), 타깃 111·최대 2. 엔진 지문 f1edb4b7d4a1 은 I-164 재빌드 판.
2. 생성(gen_tv10.sh, exit 0, 생성기 d2-b.20, engine_commit 0c17780, 걸린 시간 측정값 아님): 150 함수 stage ok 150, 케이스 150, invalid 0, Traceback 0. manifest.json sha256 fedb2b628602e5368312ca3e84f6fcb123b1428f872f567661a6fa552bf1de96. pre_gen.out = 마른 점검.
   - completeness full 88 / partial 38 / unsupported 24(yul 13, library_storage_param 7, eth_transfer 4). engine_check ok 141 / yul_unsupported 9 / engine_error 0. unfilled_by tool 115 / generator 21 / unknown 0. const_diff_functions 29. evaluate 60 s 넘음 0(최대 9.5 s).
   - slot_check.out(slot_check_report.py 146450ec5673): manifest 0 = 행 0, hits [] — 이유를 붙일 행 없음. 실행 전에 검증 세션에 보냄(B-15-60 절차).
3. 실행(exec_tv10.sh, harness 폴더 run_exec_v2.py --out tv10, exit 0, 150 행 모두 하네스 판 case_v2 a27d30fb182d·exec_record fd48c6a9be79·run_exec_v2 551b76eb9e10·common 141a284dc6ba): 걸린 시간 측정값 아님.
   - results/exec/tv10.jsonl 5224bb30416f53b78ed0d80675db09aca1f48991c27da4a43c102a7287f13b65, tv10.meta.json e7eb8e4550eb, tv10.log 8e6ec6104b96, tv10.plans 148 파일. Traceback 0.
   - OK 146(normal 119, revert 24, panic 0x11 3), BAD 4:
     - H3 unimplemented_reached 2(CToken.redeemInternal, Lendable.exchangeRate): 27-56.
     - H1 storage_ref_param_external 1(RewardsManager._withdraw, struct storage 파라미터): 명시적 미지원(tv4 RewardsManager._deposit 와 같은 종류).
     - H2 function_not_in_abi 1(ConfiguratorLogic.updateVariableDebtToken) — 처음 나온 종류, 아래 4.
   - 메모리 감시(20 s, 2 GB 아래면 멈춤): 생성·실행 모두 경고 0. 남은 python·anvil·forge 0, 남은 메모리 5.06 GB.
4. 새 하네스 결함 종류 후보(엔진 없이 빌드 산출물만 읽어 확인): ConfiguratorLogic(Aave v3)은 library 이고 대상 updateVariableDebtToken(IPool cachedPool, ConfiguratorInputTypes.UpdateDebtTokenInput calldata input) 은 public 이다.
   - case_v2.harness_for 는 public/external 라이브러리 함수를 하네스 없이 라이브러리를 직접 부른다(storage 참조 파라미터가 있을 때만 __H 감싸개, 344–346 행). 그 뒤 run_case 가 ABI JSON 에서 이름·개수로 함수를 찾는다(1348–1355 행).
   - 그런데 work/ConfiguratorLogic_5ecb317f/exec_v2/…/out/ConfiguratorLogic.json 의 abi 는 event 4 개뿐이고 function 이 없다. methodIdentifiers 에는 'updateVariableDebtToken(IPool,ConfiguratorInputTypes.UpdateDebtTokenInput)': 'b870106f' 등 4 개가 있다. solc(0.8.7)는 라이브러리 함수 서명에 컨트랙트·struct 타입의 이름을 그대로 쓰고, 그런 함수는 ABI JSON 에서 뺀다. 그래서 function_not_in_abi 로 멈췄다.
   - 그 전 묶음에서 이 꼴(public/external 라이브러리 함수 + 컨트랙트·struct·enum 파라미터)이 나온 적은 없다(LOG·하네스 코드에 function_not_in_abi 기록 없음).
   - 고칠 방향 제안(하네스 판 변경이라 검증 세션과 정한 뒤): (가) 이 꼴도 lib_via_harness 처럼 __H 감싸개에서 Lib.f(...) 로 부른다 — 감싸개는 contract 라 ABI 에 address·tuple 로 나오고, 실제 쓰임(호출자 컨트랙트가 DELEGATECALL)과도 같다. (나) methodIdentifiers 의 selector 와 AST 파라미터 타입으로 직접 인코딩한다. baseline 의견은 (가) — 이미 있는 storage 참조 경로를 넓히는 것이라 새 코드가 적다. 다만 직접 부르던 다른 public 라이브러리 함수의 address(this) 는 바뀌지 않게 조건을 "ABI 에 없는 경우" 로 좁힌다. 바꾸기 전에 B-15-47 처럼 전 모집단 오프라인 대조(하네스 출력이 바뀌는 함수 수)를 하겠다.
5. 손 판정 증거(stop-causes-4, harness 폴더 `stop_causes.py --run tv10 --evidence --out ../../reviews/runlogs/B-2026-12-15-61/tv10_evidence`): evidence.json 856e47e509f0902115a6a8afd4bcf503f4ab90e43af3a2306ec162e3b62155df, n 26, carried 0, 원문 못 찾음 0.
6. tv10 연속 수: 새 결함 종류 후보 1(하네스 라이브러리 ABI)이 확인되면 0.
7. 다음: 증거 26 을 독립 판정(판례는 최신 labels_*_final), 해시 교환. 하네스 고침은 검증 세션 회신 뒤.
8. 상태: 검증 요청(2–5). 엔진 0, anvil 0.

## B-2026-12-15-63 — 검증 회신 기록(하네스 후보 = 새 결함 종류, 고칠 순서), tv10 판정 교환 23/26, 갈린 3 = baseline 판정, 최종 집계 — 검증 요청

1. 검증 회신(B-15-62 의 하네스 후보): 하네스 결함(새 결함 종류)으로 본다. 일반 고침이라 사용자 결정 거리가 아님(VERIFY_B-12 처리와 같음). tv10 연속 수 0(확정은 판정 뒤). 방향은 (가) 권함. 고치기 전 확인 셋: (1) 라이브러리 호출 보호(view·pure 아닌 public 함수를 CALL 로 부르면 revert)와 지금 하네스의 non-view public 라이브러리 함수 호출 방식, (2) 감싸개 길과 직접 호출 길의 실행 문맥(address(this)·storage·msg.sender)이 케이스 모델과 같은지·결과가 달라지는지, 하나로 합치는 것도 검토, (3) 전 모집단 오프라인 대조(빌드 산출물만)에서 바뀌는 함수가 이 꼴뿐인지. 고친 뒤 이 함수만 확인 실행(tv10 집계는 그대로). 순서: 손 판정·최종 집계 먼저, 그다음 하네스 코드(before/ 사본).
2. 해시 교환(baseline 먼저 보냄): baseline baseline_labels_tv10.json 7c8684370c75c3cdf437c99fa217430259b690f26362fe3011538e3e4c626683(make_baseline_labels_tv10.py e2238895c764, 판례는 최신 labels_*_final, 판례 목록에 tv9 final 21 줄 추가) ↔ 검증 세션 verify_labels_tv10.json fe726e84ecee766b3152c4f83c89f23882d406a6f2c7f98648a699d9b3ad7858(evidence/verify/stop_causes_tv10/, 파일 sha256 직접 확인). 두 해시가 모인 뒤 열었다.
3. 대조: 26 건 중 23 건 같음. 갈린 3 건 모두 검증 세션이 baseline 판정에 따르기로 했다(baseline 도 소스로 다시 확인):
   - #8 ConsiderationInternal._transferEthAndFinalize: baseline ② ↔ 검증 ①a. msg.value 0 은 eth_transfer unsupported 케이스라서이고, 최신 판례 TokenVault.bid(tv5, ② "통과하려면 ETH 를 보내야 한다")와 같은 꼴.
   - #17 Pool.getBorrowIndex: baseline ①b ↔ 검증 ②. sload 182 accrualBlockNumber = 18000001(케이스), block.number 18000000 이라 mock getBorrowRate 는 지나가고 subUInt(18000000, 18000001) 의 INTEGER_UNDERFLOW(CarefulMath.MathError 3)로 멈춤 — tv8 Controller.repayAllowed 꼴. 기준점이 조기 return 을 피하려 block.number + 1 로 잡은 것은 생성기 선택(기록된 한계 범위, 검증 세션 메모).
   - #23 ValidationLogic.validateBorrow: baseline ③ ↔ 검증 ⑧. isActive 는 storage 가 아니라 파라미터 params.reserveCache.reserveConfiguration.data(케이스 값 130)의 getFlags 비트 풀기라 sload 가 없다(ValidationLogic.sol 137–144 행) — tv4 validateWithdraw 의 파라미터 필드 ③ 판례 꼴.
4. 최종 판정: runlogs/B-2026-12-15-61/make_tv10_final.py f7a996a27bd3(make_tv9_final 에서 번호·해시·26 과 갈린 곳 [8, 17, 23]·값 짝 assert 만 바꿈) → labels_tv10_final.json 75c94d12859fb9f089239acb6457458e095d12ed8adb90dce6b3f3bc5e5b0c60(src agree 23·baseline 3).
5. 최종 집계(stop-causes-4, `stop_causes.py --run tv10 --labels …/labels_tv10_final.json --out …/tv10_classes`): classes.jsonl d7f2b93146a9fb2c49ffd5c90754f717d632cb67ace0d0882306993384bd892d, summary.json 5b601038ed24845fe3f1e1bfbc5ed1e8c32d1078631b00db434fed2b1b760fb8.
   - normal 119, 멈춤 31: ①a 5, ①b 4(손 3 + 자동 panic 0x11 1), ② 9, ③ 1, ④ 5, ⑦ 4(자동 BAD 4: H3 unimplemented_reached 2, H2 function_not_in_abi 1, H1 storage_ref_param_external 1), ⑧ 3. label 26 / auto 5, 합 150.
6. tv10 연속 수: 새 결함 종류 1(하네스 라이브러리 ABI, B-15-62 4) → 0. 나머지 BAD 3 은 기록된 종류.
7. 다음: 하네스 고침 전 확인 셋(1 의 (1)–(3))을 엔진·anvil 없이 하고 답한다.
8. 상태: 검증 요청(2–5). 엔진 0, anvil 0.

## B-2026-12-15-65 — 하네스 고침(라이브러리 함수 감싸개 길 합치기, case_v2 a27d30fb182d → 5fc09049b65e), 오프라인 대조, 확인 실행 3 함수 — 검증 요청

1. 검증 회신(B-15-64 통과): 합치기 안으로 진행. 감싸개 길(DELEGATECALL)이 실제 쓰임과 같은 문맥이고, 직접 길은 runtime_setcode 로 호출 보호가 우연히 지나가는 꼴이라 근거가 약하다. 길이 하나라 이후 묶음도 일관. 일반 하네스 결함 수정이라 사용자 결정 거리 아님. 조건: 확인 실행 함수가 확인 묶음에 들었는지 먼저 대조(id 는 적지 않음), 들었으면 실행하지 않음. 순서: before/ → 고침 → 엔진 없이 전 모집단 대조 → 확인 실행(별도 기록, tv10 집계 불변) → 검증 요청. 확인 실행 동안 구현 세션은 엔진을 쓰지 않음.
2. 고침(before/case_v2.py a27d30fb182d 사본 → evaluation/baselines/harness/case_v2.py 5fc09049b65e, LF, py_compile 통과):
   - harness_for: lib_via_harness = kind == "library" and not internal(storage 참조 조건을 뺌) + 이유 주석. 쓰이지 않게 된 "public/external 라이브러리 함수는 직접 부른다" 분기 2 줄을 지움.
   - run_case 앞부분: 하네스로 빌드한 뒤 대상 계약이 라이브러리면 call_name = "__exposed"(예전엔 internal·private 이거나 storage 참조일 때만).
3. 오프라인 대조(runlogs/B-2026-12-15-65/check_unify.py ad028ff5f653 → check_unify.out a4f36e9afb6b, anvil·forge·solc·엔진 실행 없음):
   - 하네스 빌드 산출물 1,601 개의 구현된 함수 73,197 개에 harness_for 를 고치기 전·뒤로 돌려 비교: 같음 72,987, 다름 210. 다른 것은 모두 "라이브러리 public/external, storage 참조 없음, 전 = 하네스 없음, 뒤 = __exposed 감싸개" 꼴이다(기대 밖 변화 0). 계약·함수 이름 19 개(ArthPoolLibrary 5·ConfiguratorLogic 4·FraxBond_NFT_Library 6·MagnitudesAndPowers.magnitude·SafeDecimalMath 2·Storage.getPtr, 산출물마다 겹쳐 셈).
   - 그중 모집단 2,503 에 드는 것은 B-15-64 check_lib_abi 대로 6 개(ConfiguratorLogic 4·FraxBond_NFT_Library.uint2str·MagnitudesAndPowers.magnitude)다. 나머지 이름은 모집단 밖(대상 파일이 아닌 의존 파일의 라이브러리)이다.
   - 확인 묶음: 6 개 모두 sealed/exclude_confirm.txt(76 정의)에 없다(그 계약 이름이 든 정의 0). confirm_v1.json 은 열지 않았다 — 검증 세션 대조를 부탁한다. 실행한 3 개는 이미 튜닝 묶음(tv10·tv10·tv4)에 든 함수다.
4. 확인 실행(harness 폴더, 한 프로세스씩, 15:45:08–15:45:38, 남은 메모리 5.14 GB, 실행 뒤 python·anvil·forge 0):
   - `run_exec_v2.py --sample ../tuning/tuning_v10.json --cases ../tuning/cases_tuning_v10 --only ../sealed/tv10_libfix_only.txt --first 150 --no-perturb --out tv10_libfix_smoke`(only 27eb1856557a, 2 정의), exit 0. jsonl 18a110d1fd92c1a5ffa2c8c306e88b9c933af8061a7fc698ee5fe4c5bef14539, meta 4433878e6022, log 36683055dd9e. 하네스 판 case_v2 5fc09049b65e·exec_record fd48c6a9be79·run_exec_v2 551b76eb9e10·common 141a284dc6ba, 케이스 tv10 것(manifest fedb2b628602, 생성기 d2-b.20).
   - `… --sample ../tuning/tuning_v4.json --cases ../tuning/cases_tuning_v4 --only ../sealed/tv4_libfix_only.txt … --out tv4_libfix_smoke`(only 7e8af0098d44, 1 정의), exit 0. jsonl 610b9aff26fa9f64287afda6336161126eb55dc2e920f7b864a7c4eea3680980, meta 28f2f7ac3d65, log ef1cf63dc1be. 케이스 tv4 것(manifest afce3f917918, 생성기 d2-b.15 — tv4hf 와 같은 케이스).
5. 결과:
   - ConfiguratorLogic.updateVariableDebtToken: H1–H4 모두 ok, exit normal(return 0x), E1=True E2=True, stmts 10, miss 0, mocks 1. 하네스 소스(work/ConfiguratorLogic_5ecb317f/exec_v2/…/H.sol d09933c7fd23): `contract __H { function __exposed(IPool p0, ConfiguratorInputTypes.UpdateDebtTokenInput calldata p1) external { ConfiguratorLogic.updateVariableDebtToken(p0, p1); } }`.
   - FraxBond_NFT_Library.uint2str(tv10 행과 비교): exit normal·return_data 같음, E1·E2 같음, 대상 파일 문장 13 개 같음, sloads·sstore 같음. 다른 것은 harness False → True, 감싸개 문장 하나(__harness__/H.sol Return)가 statements 에 더해짐, 그래서 path_sig 가 바뀜, mock_dyn_default selectors 5 → 6(감싸개 계약의 selector 가 하나 늘어난 것으로 본다).
   - MagnitudesAndPowers.magnitude(tv4hf 행과 비교): harness False → True 말고 다른 필드 차이 0(return_data·E1·E2·문장 17·sloads 같음). 감싸개 문장이 statements 에 들지 않은 까닭은 이 기록만으로는 알 수 없다(uint2str 은 string 반환이라 감싸개 쪽 Return 이 따로 실행 문장으로 잡힌 것으로 추정 — 확인 필요하면 따로 본다).
6. 이 확인 실행은 tv10·tv4 집계를 바꾸지 않는 별도 기록이다(tv10 #80 은 ⑦ 그대로).
7. 하네스 판이 a27d30fb182d → 5fc09049b65e 로 바뀐다. 다음 묶음(tv11)부터 이 판을 쓴다.
8. 상태: 검증 요청(2–5). 엔진 0, anvil 0.

## B-2026-12-15-66 — 검증 회신 기록(B-15-64·65 통과, 커밋 b231041), tv11 신호, tuning_v11 뽑음(엔진 없음), 생성 시작 — 검증 요청

1. 검증 회신(VERIFY_B-2026-12-15-64): B-15-64·65 통과. diff·오프라인 대조(다름 210 모두 기대 꼴, 모집단 6)·확인 실행 결과 기대대로. confirm_v1 과 6 함수 대조 — 들어 있지 않음(id 는 적지 않음). 커밋 b231041 push(case_v2 5fc09049b65e·runlogs·LOG·tv10 산출물).
2. 신호(검증 세션 전달): tv11. HEAD b231041, 엔진 지문 tv10 과 같은 f1edb4b7d4a1, 생성기 d2-b.20, 하네스 5fc09049b65e. 생성 뒤 실행 전에 slot_check.out 을 보낸다. 한 번에 한 프로세스, 남은 메모리 2 GB 아래면 멈춤. 사용자 병행 작업 중이라 걸린 시간은 측정값 아님. 뽑기 전 남은 메모리 6.34 GB, python·anvil·forge 0.
   - tv10 이 새 결함 종류 1 로 연속 수 0 이므로 tv11 은 새로 세는 첫 묶음이다.
3. tuning_v11 뽑기(엔진 없음): baselines 폴더에서 `tuning/draw_tuning.py --n 11 --size 150 --shapes A12_yul_env_global A15_crypto_precision A28_memory_copy_key A34_try_catch A35_new_contract A36_this_call B7_external_library --prior-batch tuning/tuning_v1b.json … tuning/tuning_v10.json --exclude-defs sealed/exclude_confirm.txt`(draw_tuning 8983baa5960b 그대로, 앞 묶음에 v10 추가).
   - tuning/tuning_v11.json sha256 ecb4039f01e0695dac750fc50030d4ffd60e0348437a40ca2be7086ad1c36159
   - sealed/tuning_v11.sealed.json sha256 b76a087c996503a2b845bd4175ce24734c309713dbf417843dba543e3f128ce1(봉인)
   - tuning/tuning_v11.defs.txt sha256 eb9c2ffac3881c010bbec0c9b2a09f784da66e08f7a2b6903ef7a493e10f387b(LF 150 줄, json 순서)
   - seed 1184743254 = int(sha256("IQDebug tuning_v11")[:8], 16)(json 의 seed 와 같음). 모양 채움 0, 무작위 150. 이번 묶음 안 모양 함수 A15 4·A34 2·A35 2·B7 2.
4. 자체 점검: runlogs/B-2026-12-15-66/defs_and_check_tv11.py 737488f5c73c → .out 31686b3278d1: 150, 중복 0, sweep_defs_v1 밖 0, 파일럿·v1b–v10·exclude_confirm 겹침 0, 111 타깃, 같은 타깃 최대 2, CR 0, errors []. superseded v1·confirm_v1 겹침은 검증 세션 대조에 맡긴다. 목록은 구현 세션에 주지 않는다.
5. 스크립트(tv10 것에서 번호·v10→v11·해시만 바꾸고 자체 점검에 v10 겹침 추가): pre_gen.py 263615f920b0, gen_tv11.sh 2a1b5470d9cd, exec_tv11.sh b1ee4ee92ab3, slot_check_report.py 146450ec5673(그대로).
   - 마른 점검 pre_gen_dry.out 623168f28570: exit 0, HEAD b231041 일치, 폐포 22 경로 dirty 0, base_point d2-b.20·gen_cases d2-a.17, deps 엔진 지문 f1edb4b7d4a1 415 타깃 맞음. 하네스 case_v2 5fc09049b65e(gen_tv11.sh 가 harness.sha256 에 다시 적는다).
6. 다음: gen_tv11.sh 를 바로 돌리고 메모리를 지켜본다. 생성 끝에 slot_check.out 을 행별 이유와 함께 보낸 뒤 exec_tv11.sh 를 돌린다.
7. 상태: 검증 요청(3–5). 엔진 곧 시작.

## B-2026-12-15-67 — 검증 회신 기록(tv11 목록 통과), tv11 생성·slot_check·실행 끝, 손 판정 증거 — 검증 요청

1. 검증 회신(B-15-66 tv11 목록 통과, 독립 대조): 해시 3 개 같음, seed 1184743254 규칙대로, 150·중복 0·CR 0·순서 같음, sweep 밖 0, confirm_v1·superseded v1·exclude·v1b–v10·파일럿 겹침 0(이전 목록 12 개), 타깃 111·최대 2.
2. 생성(gen_tv11.sh, exit 0, 생성기 d2-b.20, engine_commit b231041, 걸린 시간 측정값 아님): 150 함수 stage ok 150, 케이스 150, invalid 0, Traceback 0. manifest.json sha256 1ec5a675911d5d99535d0bb450069318da7535f7af10d87c3faaeaaafd90da02. pre_gen.out = 마른 점검.
   - completeness full 80 / partial 40 / unsupported 30(yul 21, library_storage_param 5, eth_transfer 4). engine_check ok 130 / yul_unsupported 20 / engine_error 0. unfilled_by tool 119 / generator 36 / unknown 0. const_diff_functions 27. evaluate 60 s 넘음 0(최대 6.9 s).
   - slot_check.out: manifest 0 = 행 0, hits [] — 실행 전에 검증 세션에 보냄.
3. 실행(exec_tv11.sh, exit 0, 150 행 모두 하네스 판 case_v2 5fc09049b65e·exec_record fd48c6a9be79·run_exec_v2 551b76eb9e10·common 141a284dc6ba): 걸린 시간 측정값 아님.
   - results/exec/tv11.jsonl 9a35b3ec077f6d265796f9786e90500e6fd25fb7e40a3a78ed510089b30bfad1, tv11.meta.json 43cfb90c4e1c, tv11.log 5ed8bcdae72e, tv11.plans 149 파일. Traceback 0.
   - OK 144(normal 122, revert 21, panic 0x11 1), BAD 6 — 모두 이미 기록된 종류다.
     - H3 unimplemented_reached 5(CToken.exchangeRateStored·getCash — getCashPrior, Rewards.claimAMPT — getPoolInfo, Rewards.getBorrowerAccruedAmount — getBorrowerTotalPrincipal, Borrowable.createCreditLineInternal — getBlockNumber): 27-56.
     - H2 cg2_value_conflict 1(CErc20.repayBorrow, 칸 token.balanceOf()): 27-67 기록된 한계(tv8 CErc20.liquidateBorrow 와 같은 종류).
   - 새 하네스 판의 라이브러리 감싸개 길: ConfiguratorLogic.initReserve(B-15-64 의 ABI 밖 4 함수 중 하나)가 이번 묶음에 들어 harness = True 로 H1–H4 를 지나 revert 'Cannot set a proxy implementation to a non-contract address'(cause environment)로 끝났다 — 예전 판이면 function_not_in_abi 였을 함수다.
   - 메모리 감시: 생성·실행 모두 경고 0(끝 5.42·5.85 GB). 남은 python·anvil·forge 0.
4. 손 판정 증거(stop-causes-4, harness 폴더 `stop_causes.py --run tv11 --evidence --out ../../reviews/runlogs/B-2026-12-15-66/tv11_evidence`): evidence.json 992230406a3f1ae1a835c31ab461a0c7bc84cc644ed8fb2879510e7464be461e, n 22, carried 0, 원문 못 찾음 1.
   - 원문 못 찾음 1 = ConfiguratorLogic.initReserve: 되돌림이 라이브러리가 `new` 로 만든 프록시 컨트랙트 안에서 일어나 revert_location 이 없다(revert_at_top 은 감싸개 문장 __harness__/H.sol 7 행). B-2026-12-15-32 의 ConfiguratorLogic._initTokenWithProxy 와 같은 꼴이라 error_string 과 exit 꼴로 판정한다.
5. tv11 연속 수: 지금까지 새 결함 종류 0(확정은 판정 뒤).
6. 다음: 증거 22 를 독립 판정(판례는 최신 labels_*_final), 해시 교환.
7. 상태: 검증 요청(1–4). 엔진 0, anvil 0.

## B-2026-12-15-68 — tv11 판정 교환 21/22, #12 = ②(검증 판정, 새 판례), 최종 집계, 연속 수 1 — 검증 요청

1. 해시 교환(baseline 먼저 보냄): baseline baseline_labels_tv11.json b50fc827c1ec05589798744fd251708d841d7cf0c969dd3393a8503977044ca6(make_baseline_labels_tv11.py 14684f7c54b2, 판례는 최신 labels_*_final, 판례 목록에 tv10 final 26 줄 추가) ↔ 검증 세션 verify_labels_tv11.json 6bc1a5d10d84d49cff290bc21679fc480cb8f83e75bc244386d9cfd5f78c5718(evidence/verify/stop_causes_tv11/, 파일 sha256 직접 확인). 두 해시가 모인 뒤 열었다.
2. 대조: 22 건 중 21 건 같음. 불일치 1: #12 Escrow.withdraw — baseline ①a ↔ 검증 ②.
   - baseline 근거: 케이스 context 에 address(this).balance = 10(하네스 target_balance_set 10)이 놓였고 amount = _deposits[a1] 20 — 케이스가 채운 두 값의 관계.
   - 메시지가 엇갈려 두 세션이 서로 상대 판정에 따르겠다고 보냈다(검증 세션 ①a, baseline ②). baseline 은 DECISIONS 27-46(ETH 를 보내는 함수는 경로와 무관하게 unsupported eth_transfer, 27-40 (아) value_transfer_balance(C8, 잔고 맞추기)를 대체)을 근거로 ② 가 결정 원문과 맞는다고 보고 검증 세션에 정해 달라고 했다.
   - 검증 세션 확정: ②. 근거 tv10 #8(_transferEthAndFinalize, msg.value 0)·tv5 TokenVault.bid 와 같은 갈래, 27-46 과 맞음. 검증 세션이 앞 회신의 ①a 를 거둠.
   - 판례로 남기는 문장(검증 세션 제안 그대로): "eth_transfer unsupported 함수에서 ETH 양(msg.value·계약 잔고)과 금액의 관계로 멈춘 것은 ② 다. 케이스 context 에 잔고나 msg.value 값이 있어도 같다(27-46 이 잔고 맞추기 C8 를 대체). tv10 #8·TokenVault.bid 와 같은 갈래." 단서: 판정 기준 보충 (가)(케이스가 채운 값은 입력)는 ETH 양에는 적용하지 않는다.
3. 최종 판정: runlogs/B-2026-12-15-66/make_tv11_final.py 327e5571aafa(make_tv10_final 에서 번호·해시·22 와 갈린 곳 [12]·값 짝 assert, 그 한 건을 검증 판정 ② 와 위 판례 문장으로 두는 부분만 바꿈 — tv6 판의 검증 판정 처리와 같은 꼴) → labels_tv11_final.json 310f7373baf33a06949b53c27d776aece74a28c7a084032f9a161eaa3bd9a092(src agree 21·verify 1). 검증 판정과 차이 0.
   - 처음 판은 머리말 검사(assert 에 "tv10" 문자열이 없어야 함)가 판례 문장 안의 "tv10 #8" 에 걸려 파일을 쓰기 전에 멈췄다. 검사를 경로 꼴("tv10·tv10_·B-2026-12-15-61)로 좁히고 판례 문장은 그대로 넣어 다시 만들었다.
4. 최종 집계(stop-causes-4, `stop_causes.py --run tv11 --labels …/labels_tv11_final.json --out …/tv11_classes`): classes.jsonl 1d42d6ac2819ba5d4b6243eeadcb9accaeffcd368a3decc867f248c01de8eba7, summary.json 99a9b45b9fa1f6e3ba953a5bc7aa172050c69d58fad5c78863456a2da6580178.
   - normal 122, 멈춤 28: ② 9, ③ 2, ④ 2, ⑦ 6(자동 BAD 6: H3 unimplemented_reached 5, H2 cg2_value_conflict 1), ⑧ 9. ①a·①b 0(panic 0x11 1 은 YVaultAssetProxy._deposit 손 판정 ②). label 22 / auto 6, 합 150.
5. tv11 연속 수: 새 결함 종류 0 → 1(tv10 0 다음). 하네스 판 5fc09049b65e 의 라이브러리 감싸개 길은 ConfiguratorLogic.initReserve 에서 정상으로 쓰였다.
6. 다음: tv12 신호를 기다린다. 그때까지 엔진·anvil 쓰지 않음.
7. 상태: 검증 요청(1–4). 엔진 0, anvil 0.

## B-2026-12-15-69 — 검증 회신 기록(B-15-66–68 통과, 연속 수 1), tv12 신호, tuning_v12 뽑음(엔진 없음), 생성 시작 — 검증 요청

1. 검증 회신(VERIFY_B-2026-12-15-66): B-15-66–68 통과(새 결함 종류 0, 연속 수 1). make_tv11_final 327e5571aafa·labels_tv11_final 310f7373baf3·classes 1d42d6ac2819·summary 99a9b45b9fa1 다시 계산 같음, 최종 판정과 검증 판정 차이 0, 집계 150 같음.
2. 신호(검증 세션 전달): tv12. 도구 그대로(HEAD b231041 이후 엔진·생성기·하네스 변경 없음, 엔진 지문 f1edb4b7d4a1·d2-b.20·하네스 5fc09049b65e) — 연속 판정이라 도구가 같아야 하므로 pre_gen 에서 확인. 생성 뒤 실행 전에 slot_check.out. 한 번에 한 프로세스, 2 GB 감시, 사용자 병행 작업 중(걸린 시간 측정값 아님). tv11 산출물 커밋은 tv12 뒤 함께. 뽑기 전 남은 메모리 5.86 GB, python·anvil·forge 0.
3. tuning_v12 뽑기(엔진 없음): baselines 폴더에서 `tuning/draw_tuning.py --n 12 --size 150 --shapes A12_yul_env_global A15_crypto_precision A28_memory_copy_key A34_try_catch A35_new_contract A36_this_call B7_external_library --prior-batch tuning/tuning_v1b.json … tuning/tuning_v11.json --exclude-defs sealed/exclude_confirm.txt`(draw_tuning 8983baa5960b 그대로, 앞 묶음에 v11 추가).
   - tuning/tuning_v12.json sha256 2af63d13ba2ead741508fdd4bc14e96be38621ca22976c57880925d410259bde
   - sealed/tuning_v12.sealed.json sha256 6084bcdc5f97613f3451273ffc523d9a7ef044092c0436878864044a3a3a9fbb(봉인)
   - tuning/tuning_v12.defs.txt sha256 d46d9ef883ec318718c7aa24f12825ea7aab72317b01e1a4a743d8f0011b5893(LF 150 줄, json 순서)
   - seed 3334627122 = int(sha256("IQDebug tuning_v12")[:8], 16)(json 의 seed 와 같음). 모양 채움 0, 무작위 150. 이번 묶음 안 모양 함수 A12 2·A15 6·A35 2.
4. 자체 점검: runlogs/B-2026-12-15-69/defs_and_check_tv12.py 405c7911c370 → .out e90caed8485b: 150, 중복 0, sweep_defs_v1 밖 0, 파일럿·v1b–v11·exclude_confirm 겹침 0, 113 타깃, 같은 타깃 최대 2, CR 0, errors []. superseded v1·confirm_v1 겹침은 검증 세션 대조에 맡긴다. 목록은 구현 세션에 주지 않는다.
5. 스크립트(tv11 것에서 번호·v11→v12·해시만 바꾸고 자체 점검에 v11 겹침 추가): pre_gen.py 78c840da71ba, gen_tv12.sh cf774153e9ee, exec_tv12.sh f384ff1921b8, slot_check_report.py 146450ec5673(그대로).
   - 마른 점검 pre_gen_dry.out 8af697dae64f: exit 0, HEAD b231041 일치, 폐포 22 경로 dirty 0, base_point d2-b.20·gen_cases d2-a.17, deps 엔진 지문 f1edb4b7d4a1 415 타깃 맞음 — tv11 과 같은 도구. 하네스 case_v2 5fc09049b65e(작업 트리 sha256 직접 확인, harness 폴더의 변경은 tv11 실행 산출물 tv11.log·meta 뿐).
6. 다음: gen_tv12.sh → slot_check.out 보냄 → exec_tv12.sh.
7. 상태: 검증 요청(3–5). 엔진 곧 시작.

## B-2026-12-15-70 — 검증 회신 기록(tv12 목록 통과), tv12 생성·slot_check·실행 끝, 손 판정 증거 — 검증 요청

1. 검증 회신(B-15-69 tv12 목록 통과, 독립 대조): 해시 3 개 같음, seed 3334627122 규칙대로, 150·중복 0·CR 0·순서 같음, sweep 밖 0, confirm_v1·superseded v1·exclude·v1b–v11·파일럿 겹침 0(이전 목록 13 개), 타깃 113·최대 2. 도구 파일(엔진 폴더·engine_api·생성기·case_v2) 작업 트리 변경 0 — tv11 과 같은 도구(검증 세션 확인).
2. 생성(gen_tv12.sh, exit 0, 생성기 d2-b.20, engine_commit b231041, 걸린 시간 측정값 아님): 150 함수 stage ok 150, 케이스 150, invalid 0, Traceback 0. manifest.json sha256 33f576e536db0d65cd4b7c19093e000bf7f178a593cb6c19b002ed31fb05eb85. pre_gen.out = 마른 점검.
   - completeness full 91 / partial 34 / unsupported 25(yul 21, eth_transfer 3, library_storage_param 1). engine_check ok 130 / yul_unsupported 20 / engine_error 0. unfilled_by tool 109 / generator 43 / unknown 0. const_diff_functions 30. evaluate 60 s 넘음 1(최대 107.6 s), 상한 닿음 0.
   - slot_check.out: manifest 0 = 행 0, hits [] — 실행 전에 검증 세션에 보냄.
3. 실행(exec_tv12.sh, exit 0, 150 행 모두 하네스 판 case_v2 5fc09049b65e·exec_record fd48c6a9be79·run_exec_v2 551b76eb9e10·common 141a284dc6ba): 걸린 시간 측정값 아님.
   - results/exec/tv12.jsonl dab55541718d45b485eb3583c07164372eb32930fce3a1064cc1d290f5c7e1a0, tv12.meta.json 767637d7e5af, tv12.log 4ec06bf90612, tv12.plans 149 파일. Traceback 0.
   - OK 146(normal 123, revert 20, panic 0x11 3), BAD 4 — 모두 이미 기록된 종류다.
     - H3 unimplemented_reached 3(Rewards.getNewSupplyIndex — getPoolInfo, WrappedPosition.balanceOfUnderlying 두 타깃 d795226a·55bf871f — _underlying): 27-56.
     - H1 storage_ref_param_external 1(ApeAllowanceModule._updateInterval, struct storage 파라미터): 명시적 미지원.
   - 메모리 감시: 생성·실행 모두 경고 0(끝 5.7·5.23 GB). 남은 python·anvil·forge 0.
4. 손 판정 증거(stop-causes-4, `stop_causes.py --run tv12 --evidence --out ../../reviews/runlogs/B-2026-12-15-69/tv12_evidence`): evidence.json 2eff8564ef3ea985a5bfd934578d85343c57b42db94658564a1e79f5335f84b3, n 20, carried 0, 원문 못 찾음 0.
5. tv12 연속 수: 지금까지 새 결함 종류 0(확정은 판정 뒤, 그러면 2).
6. 다음: 증거 20 을 독립 판정(판례는 최신 labels_*_final + B-15-68 ETH 양 판례), 해시 교환.
7. 상태: 검증 요청(1–4). 엔진 0, anvil 0.

## B-2026-12-15-71 — tv12 판정 교환 20/20, 최종 집계, 연속 수 2 — 검증 요청

1. 검증 회신(B-15-70): tv12.jsonl dab55541718d·evidence 2eff8564ef3e 다시 계산 같음.
2. 해시 교환(baseline 먼저 보냄): baseline baseline_labels_tv12.json ef68b9e054b08126131154a8272c83ffd849fe16c779736a663d2ecd20848937(make_baseline_labels_tv12.py 12647e8a52c1, 판례는 최신 labels_*_final + B-15-68 ETH 양 판례, 판례 목록에 tv11 final 22 줄 추가) ↔ 검증 세션 verify_labels_tv12.json a9aa400d1b8c8c8d964e53cad54dd97e37019740d07f84af075c8080ec8f3a59(evidence/verify/stop_causes_tv12/, 파일 sha256 직접 확인). 두 해시가 모인 뒤 열었다.
3. 대조: 20 건 모두 class 같음(불일치 0, 양쪽 각자 확인). 분포 ①a 1·①b 1·② 5·④ 1·⑧ 12.
   - B-15-68 ETH 양 판례를 처음 넓혀 쓴 곳: #9 Consideration.fulfillBasicOrder(ETH 를 받는 경로인데 msg.value 0 → InvalidMsgValue, ②), #14 TimelockController._call(value 20 저수준 호출 실패, ②).
   - 서명 함수인데 ⑧ 로 둔 곳: #18·#19 zAuction.acceptBid·acceptWethBid — 서명 값이 아니라 signature 칸이 빈칸(dynamic_bytes)이라 길이 0 에서 멈춤(TestNFT splitSignature 꼴).
4. 최종 판정: runlogs/B-2026-12-15-69/make_tv12_final.py e46e931edb50(make_tv8_final 에서 번호·해시·20 만 바꿈 — 불일치 0 판) → labels_tv12_final.json 536c9a1e8c355e781660b295f9e38667ad64165f40c96ec151c3537797f719e9(src agree 20).
5. 최종 집계(stop-causes-4, `stop_causes.py --run tv12 --labels …/labels_tv12_final.json --out …/tv12_classes`): classes.jsonl a4dacdafda222807ff91a3fb3de09a8475ae167e40162e9a57858728437b91eb, summary.json bdf2446bc406e01b4c1068b8fe7f2dbec7356d61d5658718517756ae47752a03.
   - normal 123, 멈춤 27: ①a 1, ①b 4(손 1 + 자동 panic 0x11 3), ② 5, ④ 1, ⑦ 4(자동 BAD 4: H3 unimplemented_reached 3, H1 storage_ref_param_external 1), ⑧ 12. label 20 / auto 7, 합 150.
6. tv12 연속 수: 새 결함 종류 0 → 2(tv11 1 다음). 세 번째 묶음(tv13)이 새 결함 0 이면 튜닝 멈춤 규칙(3 연속)을 채운다.
7. 상태: 검증 요청(1–5). 엔진 0, anvil 0.

## B-2026-12-15-72 — 검증 회신 기록(B-15-69–71 통과, 연속 수 2, 커밋 e45e4e7), tv13 신호, tuning_v13 뽑음(엔진 없음), 생성 시작 — 검증 요청

1. 검증 회신(VERIFY_B-2026-12-15-69): B-15-69–71 통과(새 결함 종류 0, 연속 수 2). make_tv12_final e46e931edb50·labels_tv12_final 536c9a1e8c35·classes a4dacdafda22·summary bdf2446bc406 다시 계산 같음, 최종 판정과 검증 판정 차이 0, 집계 150 같음. tv11·tv12 산출물 커밋 e45e4e7 push, 도구 파일은 b231041 이후 그대로.
2. 신호(검증 세션 전달): tv13. 도구는 tv11·tv12 와 같아야 한다(엔진 지문 f1edb4b7d4a1·d2-b.20·하네스 5fc09049b65e·dirty 0). HEAD e45e4e7. 생성 뒤 실행 전에 slot_check.out, 한 번에 한 프로세스, 2 GB 감시. tv13 이 새 결함 0 이면 3 연속(27-45 (다))을 채우고, 확인 실험으로 넘어가기 전 순서는 검증 세션이 사용자와 정한다. 뽑기 전 남은 메모리 5.49 GB, python·anvil·forge 0.
   - baseline 확인: `git diff --stat b231041 HEAD` 를 엔진 폴더(Interpreter·Analyzer·Domain·Utils·Parser·Dependencies)·engine_api.py·Dataset/*.py·harness/*.py 로 좁혀 보면 차이 0, case_v2 5fc09049b65e.
3. tuning_v13 뽑기(엔진 없음): baselines 폴더에서 `tuning/draw_tuning.py --n 13 --size 150 --shapes A12_yul_env_global A15_crypto_precision A28_memory_copy_key A34_try_catch A35_new_contract A36_this_call B7_external_library --prior-batch tuning/tuning_v1b.json … tuning/tuning_v12.json --exclude-defs sealed/exclude_confirm.txt`(draw_tuning 8983baa5960b 그대로, 앞 묶음에 v12 추가).
   - tuning/tuning_v13.json sha256 aff2781cad99f3a131f78e45030d5d5dc800edbf21298100c11601d5427e93eb
   - sealed/tuning_v13.sealed.json sha256 671152ab0c8456e855fed6ab7eb55b32c49de0fca0f48753cf5417b2cb0bd83f(봉인)
   - tuning/tuning_v13.defs.txt sha256 d7c22a01b7a69aaa4d91703d7ff5d93d44e5526a4dd845720cbfad8a9fc4d88e(LF 150 줄, json 순서)
   - seed 3509766576 = int(sha256("IQDebug tuning_v13")[:8], 16)(json 의 seed 와 같음). 모양 채움 0, 무작위 150. 이번 묶음 안 모양 함수 A15 3·B7 5.
4. 자체 점검: runlogs/B-2026-12-15-72/defs_and_check_tv13.py 55680061051c → .out f335ba1ab8df: 150, 중복 0, sweep_defs_v1 밖 0, 파일럿·v1b–v12·exclude_confirm 겹침 0, 112 타깃, 같은 타깃 최대 2, CR 0, errors []. superseded v1·confirm_v1 겹침은 검증 세션 대조에 맡긴다. 목록은 구현 세션에 주지 않는다.
5. 스크립트(tv12 것에서 번호·v12→v13·해시만 바꾸고 자체 점검에 v12 겹침 추가): pre_gen.py 0c45eb9daec7, gen_tv13.sh 79d46d3f2d46, exec_tv13.sh cb582b1a840e, slot_check_report.py 146450ec5673(그대로).
   - 마른 점검 pre_gen_dry.out 0e49891f23d3: exit 0, HEAD e45e4e7 일치, 폐포 22 경로 dirty 0, base_point d2-b.20·gen_cases d2-a.17, deps 엔진 지문 f1edb4b7d4a1 415 타깃 맞음 — tv11·tv12 와 같은 도구.
6. 다음: gen_tv13.sh → slot_check.out 보냄 → exec_tv13.sh.
7. 상태: 검증 요청(2–5). 엔진 곧 시작.

## B-2026-12-15-73 — 검증 회신 기록(tv13 목록·slot_check 통과), tv13 실행 끝, 원문 못 찾음 3(그중 1 = 가스 소진으로 보이는 첫 꼴), 손 판정 증거 — 검증 요청

1. 검증 회신: B-15-72 tv13 목록 통과(해시 3 개 같음, seed 3509766576 규칙대로, 150·중복 0·CR 0·순서 같음, sweep 밖 0, confirm_v1·superseded v1·exclude·v1b–v12·파일럿 겹침 0(이전 목록 14 개), 타깃 112·최대 2, 도구 파일 diff 0·작업 트리 변경 0 — tv11·tv12 와 같은 도구). 생성 보고 확인: manifest 255306150003 같음, slot_check 1 = StakingRewards.stakeLocked lockedStakeMinTimeStr — tv9 와 같은 꼴(require 메시지 strConcat 인자로만 읽히는 string), 결함 후보 아님에 동의.
2. 생성(gen_tv13.sh, exit 0, 생성기 d2-b.20, engine_commit e45e4e7, 걸린 시간 측정값 아님): 150 함수 stage ok 150, 케이스 150, invalid 0, Traceback 0. manifest.json sha256 255306150003ad2e274fce3eb0ddf0501ad5fc8849a6ec3db15c43d4ddcf2065. pre_gen.out = 마른 점검.
   - completeness full 86 / partial 40 / unsupported 24(yul 15, library_storage_param 6, eth_transfer 3). engine_check ok 136 / yul_unsupported 14 / engine_error 0. unfilled_by tool 134 / generator 21 / unknown 0. const_diff_functions 28. evaluate 60 s 넘음 1(최대 92.4 s), 상한 닿음 0.
   - slot_check.out: 1 = 행 1(위 1). 이유: StakingRewards.sol 68 행 선언·339 행 setter 쓰기·559–565 행 require(secs >= lockedStakeMinTime, StringHelpers.strConcat('Minimum stake time not met (', lockedStakeMinTimeStr, ')')) 의 메시지 인자로만 읽힌다.
3. 실행(exec_tv13.sh, exit 0, 150 행 모두 하네스 판 case_v2 5fc09049b65e·exec_record fd48c6a9be79·run_exec_v2 551b76eb9e10·common 141a284dc6ba): 걸린 시간 측정값 아님.
   - results/exec/tv13.jsonl 69a5254281f8c5ed75a4472313818a5079f82307e077457d608c196660c21cb8, tv13.meta.json 39252edf5320, tv13.log 85f166642aef, tv13.plans 150 파일. Traceback 0.
   - OK 145(normal 108, revert 31, panic 0x11 4, panic 0x32 2), BAD 5 — 모두 H3 unimplemented_reached(27-56): CToken._addReservesFresh — doTransferIn, CToken.mintInternal — getCashPrior, DebtTokenBase._decreaseBorrowAllowance — _getUnderlyingAssetAddress, Rewards.getNewBorrowIndex — getPoolInfo, Rewards.getSupplierAccruedAmount — getSupplierBalance.
   - 메모리 감시: 생성·실행 모두 경고 0(끝 5.87·5.37 GB). 남은 python·anvil·forge 0.
4. 손 판정 증거(stop-causes-4, `stop_causes.py --run tv13 --evidence --out ../../reviews/runlogs/B-2026-12-15-72/tv13_evidence`): evidence.json 1267d53c7db697d558379f9426b3555e4e47d79ad65a5d3b99e26130764ee49c, n 32, carried 0, 원문 못 찾음 3.
   - BorrowLogic.rebalanceStableBorrowRate·swapBorrowRateMode(storage 참조 파라미터라 예전 판부터 감싸개 길): revert '2'(VL_NO_ACTIVE_RESERVE), cause target_on_env_value, revert_location·revert_at_top 없음. 지난 기록 가운데 같은 꼴은 tv3 BridgeLogic.backUnbacked(B-2026-12-14-37 "revert 자리가 라이브러리 안이라 revert_location 이 없다")뿐이고, 같은 Aave 라이브러리 감싸개 길이다. 이번 하네스 고침(B-15-65)과 무관한 길이다(storage 참조 함수는 고치기 전에도 감싸개 길).
   - ConsiderationInternalView._getOrderHash(internal, 감싸개 길): exit kind revert, error_string 없음, return_data 0x, cause unknown, revert_location·revert_at_top 없음. 대상 쪽 opcode 집계에 REVERT·INVALID 가 하나도 없고(n_steps 3,928, 마지막 문장은 consideration 해시 assembly 반복), 케이스는 orderParameters.totalOriginalConsiderationItems 220 인데 consideration 배열 길이는 3 이다. 반복이 originalConsiderationLength(220)까지 돌며 배열 끝 너머의 memory 를 포인터로 읽어(mload(considerationArrPtr)) 엉뚱한 큰 주소로 memory 를 늘리다 가스가 바닥난 것으로 보인다 — 지금까지 실행 기록에서 처음 보는 꼴(가스 소진을 하네스가 따로 표시하지 않고 원인 모름 revert 로 남김).
5. 쟁점(검증 세션 판단 요청): (가) _getOrderHash 판정 — 멈춘 원인은 케이스가 채운 두 값(totalOriginalConsiderationItems 220 과 consideration 길이 3)의 관계라 ①a 로 볼 수 있다(Seaport 는 바깥 입구에서 둘의 관계를 검사하고 이 internal 함수는 그것을 전제한다). (나) 하네스가 가스 소진을 revert 와 구별하지 않는 것(exit kind·cause)을 새 결함 종류로 셀지 — baseline 의견: 실행 자체는 맞고(실제 체인에서도 이 입력이면 가스 소진으로 되돌려진다) 관측 표시가 거친 것이라 결함 종류로 세지 않고 한계로 기록하는 쪽이 맞아 보이나, 표시(cause unknown)가 손 판정에 바로 쓰이는 값이라 검증 세션 판단을 따르겠다.
6. 다음: 증거 32 를 독립 판정(판례는 최신 labels_*_final + B-15-68 ETH 양 판례), 해시 교환. 5 의 쟁점은 판정과 따로 회신을 받는다.
7. 상태: 검증 요청(1–5). 엔진 0, anvil 0.

## B-2026-12-15-74 — 사용자 결정 기록(가스 소진 표시 = 한계로 기록, 새 결함 종류 아님), EXPERIMENT_PLAN 부록 A.1 에 한계 한 줄 — 검증 요청

1. 사용자 결정(검증 세션 전달, 검증 세션 창 AskUserQuestion): B-15-73 쟁점 (나) — "한계로 기록 (추천)". 가스 소진을 revert(cause unknown)로 기록하는 하네스 표시는 고치지 않고 한계로 적는다. 새 결함 종류로 세지 않는다.
   - 사용자에게 보인 근거(검증 세션): 실패라는 결과는 맞고 표시만 거칠다, revert 1,607 건 중 cause unknown 은 이 1 건뿐, 이 함수는 yul 미지원이라 주 비교에서 빠진다, 가스는 모델 범위 밖이다.
   - (가) _getOrderHash 의 class 는 두 판정 대조 때 정한다(baseline 판정 ①a, 해시 191b2189f656 로 이미 보냄).
2. 규모 다시 셈(baseline, 엔진 없음): results/exec/*.jsonl 84 파일의 exit kind revert 1,607 행 중 cause unknown 1 행(tv13 _getOrderHash) — 검증 세션 수와 같다.
3. 한계 기록: evaluation/baselines/EXPERIMENT_PLAN.md 부록 A.1 "공통 한계" 줄들 뒤(self 수신자 한계 다음, `cast` --dump 줄 앞)에 세 줄을 더함: 6ecc67cae881 → 0bc5bd0b2450(LF, before = runlogs/B-2026-12-15-74/before/EXPERIMENT_PLAN.md, diff = 455–457 행 추가만).
   - 본문: "가스 소진은 exit kind revert·return 0x·revert_location 없음·cause unknown 으로 기록된다(하네스가 가스 소진을 revert 와 따로 표시하지 않는다). 손 판정은 증거(대상 opcode 집계에 REVERT·INVALID 가 없음·n_steps·마지막 문장)로 원인을 적는다." + 사용자 결정 원문·근거 + 규모(1/1,607, 두 세션 수 같음).
4. tv13 연속 수: 이 결정으로 가스 소진 표시는 새 결함 종류가 아니다. 판정 대조 뒤 다른 새 결함 종류가 없으면 tv13 = 3(3 연속, 27-45 (다) 채움).
5. 상태: 검증 요청(2–3). 엔진 0, anvil 0.

## B-2026-12-15-75 — tv13 판정 교환 32/32, 최종 집계, 연속 수 3(27-45 (다) 충족), 확인 실험 전 대기 — 검증 요청

1. 해시 교환(baseline 먼저 보냄): baseline baseline_labels_tv13.json 191b2189f656f8f7b2e0513e091b0d52b454ef7c2d9a0302cede9f01f8d78279(make_baseline_labels_tv13.py cb60cafebef6, 판례는 최신 labels_*_final + B-15-68 ETH 양 판례, 판례 목록에 tv12 final 20 줄 추가) ↔ 검증 세션 verify_labels_tv13.json b7b0fe3703bb9442cc028dc6e47ca4911dceda1e656ace2b9191b2a9a10f899c(evidence/verify/stop_causes_tv13/, 파일 sha256 직접 확인). 두 해시가 모인 뒤 열었다.
2. 대조: 32 건 모두 class 같음(불일치 0, 양쪽 각자 확인). 분포 ①a 9·①b 2·② 8·③ 6·⑧ 7. #12 _getOrderHash 도 둘 다 ①a(케이스가 채운 두 값 totalOriginalConsiderationItems 220 과 consideration 길이 3 의 관계, 가스 소진 표시는 B-15-74 한계).
   - 검증 회신(B-15-74): EXPERIMENT_PLAN.md 0bc5bd0b2450 의 455–457 행에 한계 문장·사용자 결정 원문·규모 1/1,607 이 추가만으로 들어감 확인.
3. 최종 판정: runlogs/B-2026-12-15-72/make_tv13_final.py 4d964c4a4d38(make_tv12_final 에서 번호·해시·32·BAD 설명만 바꿈 — 불일치 0 판) → labels_tv13_final.json 088d41f1cb6f7c91311493f94cb17ac896c690f4f852d395e48c6dfd9b8a15ba(src agree 32).
4. 최종 집계(stop-causes-4, `stop_causes.py --run tv13 --labels …/labels_tv13_final.json --out …/tv13_classes`): classes.jsonl 90c279a27d7cead8c7491b09831b8558462f331c665c87e3d9cffc4487891435, summary.json 70b6dbccf97ccbd6a3726568da009e31f801106c7d9bd7ae4a8fe96ab09c1f80.
   - normal 108, 멈춤 42: ①a 9, ①b 5(손 2 + 자동 panic 0x11 3), ② 8, ③ 6, ⑥ 2(자동 panic 0x32 2), ⑦ 5(자동 BAD 5: H3 unimplemented_reached 5), ⑧ 7. label 32 / auto 10, 합 150.
   - panic 0x11 4 행 중 1 행(ArthPool.mint1t1ARTH)은 손 판정 ②.
5. tv13 연속 수: 새 결함 종류 0 → 3(tv11·tv12·tv13). 튜닝 멈춤 규칙 3 연속(27-45 (다))을 채웠다. 세 묶음 모두 같은 도구(엔진 지문 f1edb4b7d4a1·생성기 d2-b.20·하네스 case_v2 5fc09049b65e).
6. 다음: 확인 실험(confirm_v1)으로 넘어가는 순서·시점은 검증 세션이 사용자와 정한 뒤 알린다. 그때까지 엔진·anvil 쓰지 않음. confirm_v1 파일은 계속 열지 않는다.
7. 상태: 검증 요청(1–5). 엔진 0, anvil 0.

## B-2026-12-15-76 — 검증 회신 기록(B-15-72–75 통과, 3 연속), 사용자 결정(확인 묶음 먼저·시점은 사용자 요청 때), 확인 묶음 스크립트 준비(엔진 없음), 확인 묶음 seed 출력 실수와 즉시 정정 — 검증 요청

1. 검증 회신(VERIFY_B-2026-12-15-72): B-15-72–75 통과(연속 수 3, 27-45 (다) 충족). make_tv13_final 4d964c4a4d38·labels_tv13_final 088d41f1cb6f·classes 90c279a27d7c·summary 70b6dbccf97c 다시 계산 같음, 최종 판정과 검증 판정 차이 0, 집계 150 같음.
   - 검증 세션 메모: tv13 #12 는 B-15-73 에서 baseline 의견(①a)을 먼저 받아 그 1 건은 완전한 독립 판정이 아니라고 기록했다. 앞으로 쟁점을 올릴 때 class 의견은 해시 교환 뒤에 말한다 — 받아들임(B-15-73 5 (가)에 class 의견을 적은 것이 그 원인).
   - tv13 산출물은 검증 세션이 커밋(a3c386d).
2. 사용자 결정(검증 세션 전달, 검증 세션 창): 다음 단계 "확인 묶음 먼저 (추천)" — 도구를 고정하고 봉인된 confirm_v1(150)을 튜닝과 같은 깊이로 돌린다. 새 결함이 없으면 전체 실험으로, 있으면 그 묶음은 튜닝으로 돌리고 새로 뽑는다(27-45 (라)). 시점: "내가 요청할게 몇시가 될지 모르겠어서. 더 빠를수도 있고 아닐수도 있어" — 사용자가 요청하면 검증 세션이 신호를 준다. 그때까지 엔진·anvil 쓰지 않음.
3. 준비(엔진·anvil 없음, runlogs/B-2026-12-15-76/):
   - 목록 형식은 confirm_v1.json 을 열지 않고 sealed/draw_confirm.py 를 읽어 확인(body = {…, "functions": [definition_id …]}).
   - make_confirm_defs.py 63528cd4f0ab → make_confirm_defs.out e98e3fdc0187: confirm_v1.json 을 스크립트로만 읽어 sealed/confirm_v1.defs.txt(정의 id 가 든 파일이라 sealed/ 안, LF 150 줄, json 순서) 를 만듦. json sha256 3f5a66bc93ea…(confirm_v1.sha256 봉인 값과 같음), defs sha256 d0d939775f268424916a168fd0143a5a39f5d4c40f5c5ad394ccf4f5f1afb388. 150, 중복 0, cap 2, 116 타깃, 같은 타깃 최대 2, sweep_defs_v1·파일럿·튜닝 v1b–v13·exclude_confirm 겹침 0, CR 0, errors []. 정의 id 는 출력하지 않음.
   - pre_gen_confirm.py a0cff94a4b9d: 튜닝 pre_gen 점검(_git_check HEAD 일치·폐포 dirty 0, _deps_check 415) + 고정 판 점검 — base_point d2-b.20·gen_cases d2-a.17·엔진 지문 f1edb4b7d4a1…·하네스 case_v2 5fc09049b65e…, 도구 기준 커밋 b231041 과 HEAD 사이 엔진 폴더·engine_api·생성기 폐포·하네스 .py 28 경로 `git diff --name-only` 0. confirm_v1.json·defs 해시·150 줄·LF·출력 폴더 없음도 본다.
   - 마른 점검 pre_gen_dry.out 899af382c4ca: exit 0, HEAD a3c386d, 폐포 22 경로 dirty 0, 고정 판 모두 맞음, 도구 diff 0(28 경로), deps 엔진 지문 f1edb4b7d4a1 415 타깃, errors [].
   - gen_confirm.sh 9f8ce23452a7(pre_gen_confirm·harness.sha256·생성 evaluation/baselines/confirm/cases_confirm_v1·manifest.sha256·slot_check.out), exec_confirm.sh 4d7e553c25d9(run_exec_v2 --sample ../sealed/confirm_v1.json --cases ../confirm/cases_confirm_v1 --first 150 --no-perturb --out confirm_v1), slot_check_report.py 146450ec5673(그대로). 명령은 튜닝 gen/exec 와 같은 꼴이고 목록·출력 경로만 다르다.
4. 실수와 정정: make_confirm_defs.py 첫 판이 튜닝 자체 점검을 본떠 confirm_v1.json 의 seed 값을 출력에 넣었다(첫 make_confirm_defs.out). 확인 묶음 seed 는 쓰지 않기로 한 값이다. 바로 그 출력 줄을 스크립트에서 빼고(주석 "seed 는 쓰지 않는다"), 첫 .out 과 sealed defs 를 지운 뒤 다시 만들었다(defs 해시 같음 d0d939775f26). 지금 runlogs/B-2026-12-15-76·LOG 에 그 값이 없음을 grep 으로 확인했고, 첫 .out 은 커밋 a3c386d 에 들지 않았다(B-76 폴더는 그때 추적되지 않음). 이 기록에도 값은 적지 않는다. 그 값은 이 세션 대화 기록에만 남는다.
5. 다음: 검증 세션 신호를 기다린다. 신호가 오면 gen_confirm.sh <HEAD> → slot_check 보고 → exec_confirm.sh → 해시·증거 → 손 판정(해시 교환 뒤, class 의견은 교환 뒤에만).
6. 상태: 검증 요청(1–4). 엔진 0, anvil 0.

## B-2026-12-15-77 — 검증 회신 기록(B-15-76 통과, seed 처리 충분), sealed 읽는 스크립트 출력 허용 목록 규칙 — 기록 알림

1. 검증 회신(B-15-76 통과): 준비 해시 8 개(make_confirm_defs.py 63528cd4f0ab·.out e98e3fdc0187·pre_gen_confirm a0cff94a4b9d·pre_gen_dry 899af382c4ca·gen_confirm.sh 9f8ce23452a7·exec_confirm.sh 4d7e553c25d9·confirm_v1.json 3f5a66bc93ea·confirm_v1.defs.txt d0d939775f26) 다시 계산 같음. defs 를 봉인 목록과 대조(150, 중복 0, 집합 같음). .out 에는 해시·개수·겹침만 있고 id·seed 없음.
   - seed: 검증 세션이 봉인 seed 값으로 B-76 runlog 전체·reviews/*.md(LOG 포함)·baselines/confirm·harness·EXPERIMENT_PLAN·tuning json·git 전체 이력(git log --all -S)을 찾아 모두 0 건. sealed/ 는 .gitignore 92 행으로 추적되지 않음. 첫 .out 이 커밋 전에 지워졌고 목록을 봉인한 쪽(baseline) 대화 안에만 남았으니 충분하다는 판단. 구현 세션은 보지 않음.
2. 규칙(검증 세션 요청, 받아들임): 앞으로 sealed/ 를 읽는 스크립트는 출력 키를 허용 목록(해시·개수·겹침)으로만 쓴다 — 원본 json 의 필드를 옮겨 적지 않는다.
3. 다음: 사용자 요청 → 검증 세션 신호 → gen_confirm.sh. 그때까지 엔진·anvil 쓰지 않음.
4. 상태: 기록 항목. 엔진 0, anvil 0.

## B-2026-12-15-78 — 확인 묶음 confirm_v1 시작 신호, 생성 시작 — 기록 알림

1. 신호(검증 세션 전달, 2026-12-17): 사용자 결정 "확인 묶음 먼저 (추천)"(C-38), 시점 "내가 요청할게". 2026-12-17 01:25 사용자가 검증 세션 창에서 "이어서 진행해줄래?" 라고 했고, 남은 일이 확인 묶음뿐이라 검증 세션이 시작 요청으로 읽었다(사용자에게도 알림, 멈추라고 하면 바로 전함).
2. 순서·규칙(검증 세션): gen_confirm.sh <HEAD> → slot_check 보고(slot_check_ast_only 0 이면 답을 기다리지 않고 exec, 0 이 아니면 멈추고 먼저 알림) → exec_confirm.sh → 해시·증거 → 손 판정(해시 교환 뒤 열기, class 의견은 교환 뒤에만). 한 프로세스씩, 남은 메모리 2 GB 아래면 멈춤. 도중에 엔진·생성기·하네스를 고치지 않고 실패가 나와도 끝까지 돌려 기록만. 새 결함 종류 후보의 처리(27-45 (라))는 사용자에게 묻는다. 정의 id·seed 는 보고 글·LOG 에 적지 않는다(번호 #k·해시·개수). 구현 세션에는 목록·성공 목록을 주지 않는다. baselines/confirm/·results/exec/confirm_v1.* 는 커밋 전에 검증 세션이 분류한다.
3. 시작 전 확인(baseline): HEAD 47a4a1d3749adfa559ebfe84ef38436cfb9bfd65, 작업 트리 깨끗함. gen_confirm.sh 9f8ce23452a7·exec_confirm.sh 4d7e553c25d9·pre_gen_confirm.py a0cff94a4b9d·slot_check_report.py 146450ec5673(B-15-76 값과 같음). 출력 폴더·confirm_v1 실행 결과 없음. 남은 메모리 5.68 GB, python·anvil·forge 0.
4. 상태: 기록 항목. 생성 시작.

## B-2026-12-15-79 — 확인 묶음 confirm_v1 생성·slot_check·실행 끝, 손 판정 증거(sealed/) — 검증 요청

(정의 id·seed·함수 이름은 적지 않는다. #k 는 confirm_v1.jsonl 의 0 부터 행 번호, 증거 번호는 evidence.json 의 0 부터 순서.)
1. 생성(gen_confirm.sh 47a4a1d, 01:27:00–01:38:35, exit 0, 걸린 시간 측정값 아님): 150 함수 stage ok 150, 케이스 150, invalid 0, 케이스 없는 함수 0, Traceback 0. manifest.json sha256 dfc5e153eec4e7ef4c2f1b2e0df1ee4f80374ec145b30dd43931572408ecbf2c.
   - 고정 판 점검 pre_gen.out b995f7e859de: errors 0, dirty 0, b231041..HEAD 도구 28 경로 변경 0, base_point d2-b.20·gen_cases d2-a.17·엔진 지문 f1edb4b7d4a1(415)·case_v2 5fc09049b65e. harness.sha256 5161aee13b14.
   - completeness full 77 / partial 46 / unsupported 27(yul 19, library_storage_param 6, eth_transfer 2). engine_check ok 135 / yul_unsupported 15 / engine_error 0. unfilled_by tool 181 / generator 48 / unknown 0. const_diff_functions 27. evaluate 60 s 넘음 2(최대 86.7 s), 상한 닿음 0.
   - slot_check.out 7327504f65ef: manifest 0 = 행 0 → 검증 세션에 보고하고 정한 대로 바로 실행.
2. 실행(exec_confirm.sh, 01:38:56–01:53:22, exit 0, 150 행 모두 하네스 판 case_v2 5fc09049b65e·exec_record fd48c6a9be79·run_exec_v2 551b76eb9e10·common 141a284dc6ba, 도중에 도구 변경 없음):
   - results/exec/confirm_v1.jsonl 9c4b5f5620a9245fff510326da569deea0617b9608a558c7ef69911529f48977, confirm_v1.meta.json 0d1dca7b69e6, confirm_v1.log 7f3c610057c6, confirm_v1.plans 149 파일. Traceback 0.
   - OK 145(normal 109, revert 30, panic 0x11 4·0x32 1·0x41 1), BAD 5 — 모두 이미 기록된 종류: H3 unimplemented_reached 4(#79·#85·#101·#115, 27-56), H1 storage_ref_param_external 1(#6, 명시적 미지원).
   - 메모리 감시: 경고 0(생성 끝 6.68 GB, 실행 끝 7.2 GB). 남은 python·anvil·forge 0.
3. 손 판정 증거(stop-causes-4, harness 폴더 `stop_causes.py --run confirm_v1 --evidence --out ../sealed/confirm_v1/evidence`): evidence.json d675888bd5bf2c8081a20bea34e52c3c98e4a2e4ed3ed6e4c02c0f089d38b4c2, n 31, 원문 못 찾음 0. 함수 이름이 들어가므로 runlogs 가 아니라 evaluation/baselines/sealed/confirm_v1/(.gitignore 92 행)에 둔다 — 판정·최종 판정 파일도 같은 곳에 둔다.
4. 새 결함 종류: 실행 단계에서는 0(BAD 5 모두 기록된 종류). 손 판정 뒤 확정.
5. 다음: 증거 31 을 독립 판정(판례는 최신 labels_*_final + B-15-68 ETH 양 판례), 해시 교환 뒤 열기. class 의견은 교환 뒤에만.
6. 상태: 검증 요청(1–4). 엔진 0, anvil 0.

## B-2026-12-15-80 — confirm_v1 판정 교환 31/31, 최종 집계, 새 결함 종류 0(baseline 판단) — 검증 요청

(함수 이름·정의 id·seed 는 적지 않는다. #k = jsonl 행 번호.)
1. 해시 교환(baseline 먼저 보냄, 내용 보기 전): baseline baseline_labels_confirm_v1.json 03d6f15d33c43919c080a307eef45eb32298c7130201ade1c41a25448d0b3586(make_baseline_labels_confirm_v1.py ea8f7db4683c, 판례는 최신 labels_*_final + B-15-68 ETH 양 판례, 판례 목록에 tv13 final 32 줄 추가) ↔ 검증 세션 verify_labels_confirm_v1.json 2b27120ffeb5137e605459f14868c3f8c85558b02da730a61dd25dc489b5b4d2(파일 sha256 직접 확인). 두 해시가 모인 뒤 열었다. 모두 evaluation/baselines/sealed/confirm_v1/ 아래. 교환 전에 class 의견을 보낸 일 없음.
   - 검증 회신(B-15-79 해시): jsonl·evidence·manifest 다시 계산 같음, 생성 결과의 정의 id 집합 = 봉인 목록 150(차이 0), 이전 튜닝 목록과 겹침 0.
2. 대조: 31 건 모두 class 같음(불일치 0). 분포 ①a 5·①b 1·② 9·③ 3·④ 2·⑥ 2·⑧ 9.
3. 최종 판정: sealed/confirm_v1/make_confirm_v1_final.py 1403898cc02f(make_tv13_final 과 같은 꼴, 파일 자리만 다름) → labels_confirm_v1_final.json 06490d2b717c239fc3d74db38f49f7490ce9846b5bf8533990c94373c50adc9b(src agree 31).
4. 최종 집계(stop-causes-4, `stop_causes.py --run confirm_v1 --labels … --out ../sealed/confirm_v1/classes`): classes.jsonl a743ccf2f2f2278854b7c7fe9f9eefe7b3740035dfc0a85f365220bd7dc0e139, summary.json 7dde49efc83d9ebe51146852568594a947739e04bf3a09aaeb8863fb927dc492.
   - normal 109, 멈춤 41: ①a 5, ①b 4(손 1 + 자동 panic 0x11 3), ② 9, ③ 3, ④ 2, ⑥ 3(손 2 + 자동 panic 0x32 1), ⑦ 5(자동 BAD 5), ⑧ 10(손 9 + 자동 panic 0x41 1). label 31 / auto 10, 합 150.
5. 자동 panic 0x41(#139) 원인: unchecked 블록 안 `new T[](totalExecutions − totalUsedInBatch)` 에서 배열 길이 3 − 파라미터 190 이 감싸 돌아 큰 길이가 됨 → 할당 크기 panic. 케이스가 채운 두 값의 관계에서 나온 실제 동작이고 하네스·생성기 결함이 아니다. 0x41 은 실행 기록에서 t1b·tv2 계열에도 있었다(처음 보는 꼴 아님). 집계는 정해 둔 자동 규칙(그 밖 panic → ⑧) 그대로.
6. 새 결함 종류(baseline 판단): 0 — BAD 5 는 기록된 종류(27-56 4·명시적 미지원 1), engine_error 0, slot_check_ast_only 0, 손 판정 31 중 케이스·칸 누락이나 하네스 탓으로 본 것 0. 자동 5·BAD 5 는 검증 세션이 따로 보는 중이라 확정은 그 회신 뒤.
7. 커밋 전 분류 참고: evaluation/baselines/confirm/ 과 harness/results/exec/confirm_v1.log·confirm_v1.meta.json 이 지금 추적되지 않는 상태로 보인다(ignore 아님). 함수 이름·정의 id 가 들어 있으므로 검증 세션이 분류하기 전에는 add 하지 않는다.
8. 상태: 검증 요청(1–6). 도중에 엔진·생성기·하네스 변경 없음. 엔진 0, anvil 0.

## B-2026-12-15-81 — 검증 회신 기록(B-15-78·79 통과, 확인 묶음 새 결함 종류 0), B-15-80 의 0x41 기록 정정, 전체 실험 대기 — 기록 알림

1. 검증 회신: B-15-78·79 통과. 손 판정 31/31 같음. 자동 5·BAD 5 를 케이스 입력·소스로 확인 — 도구 결함 없음(#139 0x41 두 입력 관계, #70 0x32·#64·#18·#31 0x11 은 튜닝에 있던 꼴, BAD 5 는 기록된 종류). 생성: full 인데 빈칸 있는 2 건은 write_only 칸, 엔진 거부 4 칸은 index_var_range(튜닝에도 있음), unfilled unknown 0. 기준점 없는 단일 입력 검사 1 건(#34)은 튜닝에 있던 갈래. 검증 세션 쪽 새 결함 종류 0.
2. 정정: B-15-80 5 의 "0x41 은 실행 기록에서 t1b·tv2 계열에도 있었다(처음 보는 꼴 아님)" 는 틀렸다. 파일 안 글자 "0x41" 을 찾은 것이라 저장값(sloads·sstore_seq)이 걸렸다. exit.panic_code 로 다시 세면 results/exec/*.jsonl 전체에서 confirm_v1 의 1 행뿐이다(검증 세션 말이 맞음). 원인 설명(입력 3 − 190 이 감싸 돎, 실제 EVM 동작)과 도구 결함이 아니라는 판단은 그대로다.
   - 원인 한 줄은 sealed/confirm_v1/auto_notes.md 304e65b2ef3a 에 적음(classes.jsonl 의 자동 why 는 도구 출력이라 고치지 않음, 해시 그대로).
3. baseline 쪽 새 결함 후보: 없음 → 두 세션 모두 새 결함 종류 0.
4. 받아들임: 확인 묶음의 id 가 든 파일(baselines/confirm/·sealed/)은 전체 실험이 끝날 때까지 커밋하지 않음. results/exec/confirm_v1.log·meta.json 은 검증 세션이 정함. 전체 실험은 사용자가 시점을 정할 때까지 시작하지 않음.
5. 상태: 기록 항목. 최종 판정·집계 검증은 B-15-80 으로 요청해 둠. 엔진 0, anvil 0.

## B-2026-12-15-82 — 검증 회신 기록(B-15-80·81 통과), 사용자 요청(전체 실험 첫 단계를 오늘 밤), 준비 (가)(나)(다)(라) — 검증 요청

1. 검증 회신(VERIFY_B-2026-12-15-79): 확인 묶음 새 결함 종류 0 확정. 최종 파일 해시 4 개 같음, 따로 만든 분류와 150 행 같음, 0x41 정정 확인. 커밋 6d3bc0c(도구 코드 변경 없음).
2. 사용자 요청(검증 세션 전달, 2026-12-17 02:01): 검증 세션이 "오늘 밤에 돌리고 싶으시면 미리 말씀해 주세요. 준비가 확인되는 대로 시작하겠습니다" 라고 했고 답은 "응 계속 진행해줘". 범위 = 첫 단계(2,653 함수 케이스 생성 → 기준 실행). 시작은 검증 세션 신호 뒤(조건: 이 준비와 마른 점검, 구현 세션의 "엔진을 고쳐야 나오는 측정값" 답).
3. (가) 목록: runlogs/B-2026-12-15-82/make_full_chunks.py 661bb00ca686 → .out f11ace130824. target_functions.json 64d7338c3468 의 selected 함수 2,653, 중복 0, 타깃 415, 모집단 = sweep_defs_v1 2,503 ∪ confirm_v1 150(겹침 0, 집합 같음). 타깃을 나누지 않고 18 묶음(150–175 함수, 마지막 5). 산출 evaluation/baselines/full/(full_v1.defs.txt 972ecf9f9bbc, chunks.json 6f6e5b2ff888, cNN.defs.txt·cNN.sample.json). 어느 함수가 확인 묶음인지는 어디에도 쓰지 않는다.
4. (가)(나) 실행 도구: full_run.py d00f7eb137b5(check·gen·exec·simtest). 명령은 확인 묶음 스크립트와 같은 꼴(--boundary·--timeout 1800·함수 상한 1200, --no-perturb), 한 프로세스씩 직렬.
   - 판 점검(시작할 때마다): 생성기 d2-b.20·d2-a.17, 엔진 지문 f1edb4b7d4a1(415), 하네스 4 파일 고정 해시, 도구 28 경로의 b231041..HEAD 차이 0·커밋 안 된 변경 0, 목록 해시, 디스크 여유 30 GB 이상. 문서 커밋으로 HEAD 가 움직여도 이어 가며, 케이스의 engine_commit 은 첫 시작 때 HEAD 하나로 고정한다.
   - 이어 돌리기: 묶음마다 끝나면 산출물 해시를 적은 done 파일을 남긴다. 다시 부르면 끝난 묶음은 건너뛰고 안 끝난 묶음은 처음부터 다시 돈다(최대 손실 = 묶음 하나, 10–15 분쯤). 끝난 산출물이 바뀌어 있으면 멈춘다. 생성기는 끝까지 성공해야 출력 폴더를 바꿔 넣으므로 반쪽 결과가 남지 않는다.
   - 멈추기: full/state/STOP 파일 → 지금 묶음을 끝내고 멈춤. 묶음 사이 여유 메모리 2 GB 아래면 멈춤. 묶음 하나 실패는 기록하고 다음으로, 이어서 둘이면 멈춤.
   - 모의 시험 simtest.out 9fcb1dcad822(가짜 명령·임시 폴더, 엔진·anvil 없음): 끊김·이어 돌리기·STOP·실패·재시도·행 수 모자람·산출물 바뀜·메모리 10 항목 모두 통과. 마른 점검 check_dry.out 8c397a0326ff: errors 0(HEAD 6d3bc0c, 여유 메모리 6.46 GB, 디스크 202.9 GB).
5. (다) 예상(측정값 아님): 생성 2.4–2.9 시간(sweep_v2 2,503 이 2 시간 16 분 → 비례 2.4 시간, tv9–tv13·확인 묶음 150 당 평균 9.6 분 → 비례 2.8 시간), 기준 실행 3.3–4.3 시간(같은 여섯 묶음의 함수별 시간 합 675–872 s/150, 평균 786 s → 3.9 시간). 합 6–7 시간쯤. 디스크: 케이스 약 45 MB, jsonl 약 35 MB, plans 약 95 MB, 빌드 폴더 최대 약 7.5 GB(함수당 평균 2.8 MB, 40 개 표본).
6. (라) 섭동: 오늘 밤은 끈다(--no-perturb). 나중에 따로 돌릴 수 있다 — 하네스는 exit 를 기록한 뒤에 섭동을 돌려 본 결과에 영향이 없고, 대상은 케이스 밖 칸을 읽은 함수(sload_summary.target_not_in_case_unwritten 이 빈 목록이 아닌 것)뿐이라 본 실행 결과에서 골라 --only 로 다시 돌리면 된다(섭동만 도는 모드는 없어 그 함수들의 기준 실행도 다시 돈다). 여섯 묶음 900 함수에서 108(12 %) → 2,653 이면 320 함수쯤. 시간은 칸이 많은 함수가 좌우한다(파일럿에서 상한 31 회에 닿은 한 함수가 325–386 s, 나머지는 2–7 s).
7. slot_check 제안: 생성이 끝나면 0 이 아닌 행을 이유와 함께 보고한다. tv9·tv13 처럼 require 메시지에만 쓰는 string 으로 모두 설명되면 바로 exec, 설명 안 되는 행이 있으면 멈추고 먼저 알린다.
8. 상태: 검증 요청(3–7). 신호 전까지 엔진·anvil 쓰지 않음. 엔진 0, anvil 0. (마)(바)는 실행 중에 정리한다.

## B-2026-12-15-83 — 전체 실험 첫 단계 시작(사용자 결정 "오늘 밤 먼저 시작 (추천)"), 생성 시작 — 기록 알림

1. 검증 회신(B-15-82 통과): 2,653 목록 = target_functions.json selected 집합, 중복 0, sweep_defs_v1 ∪ confirm_v1 과 같음, 18 묶음을 이으면 전체 목록과 순서까지 같음. full_run.py 의 이어 돌리기·해시 점검·STOP·2 GB 멈춤 읽고 확인.
2. 사용자 결정(검증 세션 전달, 2026-12-17): "오늘 밤 먼저 시작 (추천)" — 준비가 끝나는 대로 지금 도구로 돌리고, 엔진은 그 뒤에 고치고, 입력을 다시 만들어 오늘 밤 것과 똑같은지 확인하며, 다르면 다른 함수만 다시 돌린다.
3. 정한 것: 섭동은 끄고 시작. slot_check 가 0 이 아니면 require 메시지용 string 으로 모두 설명될 때 개수만 알리고 바로 exec, 설명 안 되는 행이 있으면 exec 앞에서 멈추고 알린다. 알림 = gen 끝·멈춤·실패 묶음·exec 끝. full/ 와 results/exec/full_v1_*.log 의 커밋 분류는 끝난 뒤 검증 세션.
4. 알림 기록(검증 세션): 엔진 결함 하나 — 같은 중간 함수를 두 곳에서 부르고 그 안에서 또 내부 함수를 부르면 안쪽 함수의 "들어가기" 상태가 마지막 호출 값으로 덮인다(출구 상태는 맞음). 이 단계(생성기는 evaluate 가 입력을 받아들였는지만 쓰고 기준 실행은 엔진을 쓰지 않음)와 무관하며, 이 단계가 끝날 때까지 엔진 파일은 바뀌지 않는다.
5. 시작: full_run.py gen(한 프로세스). 메모리 감시가 2 GB 아래를 두 번 이어 보면 STOP 파일을 만들어 그 묶음까지 하고 멈춘다.
6. 상태: 기록 항목. 엔진 사용 중(생성).

## B-2026-12-15-84 — 첫 시작 실패(실행 스크립트 화면 인코딩)와 고침, 생성 다시 시작 — 검증 요청

1. 첫 시작은 판 점검(errors 0) 뒤 progress 첫 줄을 찍다가 UnicodeEncodeError(cp949, '—')로 멈췄다(exit 1, runlogs/B-2026-12-15-82/before/gen_first_try.out). 생성기는 부르기 전이라 케이스 산출물은 없고 full/state/commit.txt(6d3bc0c)만 남았다. 시작 명령에 PYTHONIOENCODING=utf-8 을 빠뜨린 탓이고, 모의 시험·마른 점검은 그 설정을 준 채로 돌려 드러나지 않았다.
2. 고침: full_run.py d00f7eb137b5 → daf15b551c23(끝의 실행부에서 stdout·stderr 를 UTF-8 로 맞추는 2 줄 추가, before/ 사본). 실행 흐름·명령·점검은 그대로. 도구 28 경로(엔진·생성기·하네스)는 바꾸지 않았다. 인코딩 설정 없이 모의 시험 10/10 통과(simtest.out ed965827523a).
3. 다시 시작: full_run.py gen. engine_commit 은 6d3bc0c 로 고정.
4. 상태: 검증 요청(2). 엔진 사용 중(생성).

## B-2026-12-15-85 — 전체 실험 준비 답 (마) 손 판정 규모·이어 쓰기, (바) 다음 단계에서 코드·결정이 없는 것 — 검증 요청

(생성이 도는 동안 코드·문서·지난 판정 파일을 읽어 정리함. 엔진·anvil 추가 사용 없음.)
1. (마) 규모:
   - 이미 한 번 판정까지 끝낸 함수 = 파일럿 100 + 튜닝 13 묶음 1,950 + 확인 묶음 150 = 2,200(서로 겹치지 않게 뽑음). 처음 도는 함수 = 2,653 − 2,200 = 453.
   - 합의된 손 판정(묶음마다 최신 final) = 파일럿 b11 14, t1b 24, tv2 27, tv3 29, tv4 22, tv5 30, tv6 29, tv7 28, tv8 29, tv9 21, tv10 26, tv11 22, tv12 20, tv13 32, 확인 묶음 31 = 384(2,200 의 17.5 %). 나머지 멈춤은 자동 판정이다. 그래서 전체 손 판정은 550 이 아니라 460 쯤이고, 처음 판정할 것은 453 × 17.5 % ≈ 80 건으로 본다.
   - 옛 묶음(tv8 까지)은 생성기 판이 달라 입력이 바뀐 함수가 있을 수 있다. 그 수는 생성이 끝나면 케이스 내용 비교로 정확히 센다.
2. (마) 정하는 방법(제안):
   - 이어 쓰기: 지금 stop_causes 규칙 그대로 — 멈춘 자리(revert_location.id)와 exit 꼴이 같고 케이스 입력이 바뀌지 않은 것(inputs_changed 빈 목록).
   - 새로 판정: 453 에서 나온 것, 멈춘 자리·꼴이 바뀐 것, 입력이 바뀐 것(EXPERIMENT_PLAN 0.8-4 (2)). 두 세션 독립 판정 → 해시 교환.
   - 일관성 점검 하나 더: 판정 규칙이 도중에 늘었다(보충 (가)–(마), B-15-68 ETH 양 판례). 이어 쓴 옛 판정이 나중 규칙과 어긋날 수 있으므로, 같은 멈춘 문장에 class 가 둘 이상인 묶음과 ETH 가 걸린 것을 기계로 뽑아 그것만 다시 본다.
   - 도구: stop_causes 의 --carry 는 실행 하나만 받는다. 여러 묶음의 판정을 모으는 스크립트가 필요하다. stop_causes.py 는 고치지 않고 그 함수를 불러 쓰는 별도 스크립트로 만든다.
3. (바) 도구별 주입 W1·W2·W3b 전수:
   - 있는 것: inject_v2.py·run_inject_v2.py. 파일럿 25 × 3 에서 종료·반환·사후 상태 모두 일치(B-2026-12-13-117).
   - 없는 것: 묶음 단위 이어 돌리기, 지금 하네스 판(5fc09049b65e)에서의 재확인(그 뒤 하네스가 여러 번 바뀜). 예상 시간은 파일럿 25 건에 W1 102 s·W2 2 s·W3b 52 s → 2,500 건이면 4.5 시간쯤.
   - 생성자 의존 수(R_dep.ctor)는 이번 실행에 싣지 않는다(튜닝과 같은 명령). 정적 집계 evidence/ctor_deps_all.json 383fc459500e 를 함수 id 로 나중에 붙이면 된다.
4. (바) 시간 측정(C-20):
   - 코드 없음: 5 회 + 준비 1 회 반복, 60 s 끊기, 구간별 시각, 디버거 세션 구동. workflows.py 는 S0 의 Vault 세 케이스용이다.
   - 결정 없음 ①: "첫 관찰" 이 무엇인가. 케이스에는 관찰 지점이 없고 exit 만 있다(observe.exit). W3b 의 console.log 를 어디에 넣을지, T_tgt 의 끝이 어디인지가 여기에 달렸다. 시간·준비(E_src)·탐색 지표가 모두 이것을 기다리므로 가장 먼저 정해야 한다.
   - 결정 없음 ②: 라이브러리 산출물만 남기고 타깃을 다시 컴파일하게 하는 방법, ③ 프로세스 시작 시간을 주 지표에 넣을지, ④ IQDebug 를 HTTP 로 잴지 직접 부를지, ⑤ 2,653 전수로 잴지 표본으로 잴지(W1 만 전수 6 회면 파일럿 값으로 18 시간쯤).
5. (바) 범위 실험: 조합 열거·상태 복원·정답 수집 코드 없음. 수치 미정 — 폭 w 상한(5/10), t 표본 수, 전수 상한(10^4 안), 같은 예산의 입력 분포(ROADMAP §0.B-1, 외부 검토 뒤로 미뤄 둠).
6. (바) 그 밖: 재관찰 A·B·C 는 코드 없음(C 의 고정 편집 목록도 없음). RQ3 포함 검사는 baseline 정답(반환값·storage 쓰기)은 이번 실행에 남지만 IQDebug 결과와 견주는 쪽이 없다. 통계 집계 스크립트 없음. 도달 가능성 표본 감사(k = 30)는 제안 상태이고 기준표가 없다. 관찰 능력 V_* 는 "가능하면" 항목이고 코드 없음. 섭동은 이번 결과에서 대상을 골라 따로.
7. 권하는 순서: "첫 관찰" 정의 → 주입 재확인(25 건)과 전수 → 시간 측정 하네스 → 범위 실험 수치와 코드 → 재관찰.
8. 상태: 검증 요청(1·2 의 방법, 3–6 의 목록). 엔진 사용 중(생성).

## B-2026-12-15-86 — 실행 중 준비 (가) 주입 이어 돌리기·재확인 표본, (나)(다) "첫 관찰" 비교 자료, 케이스 다시 만들기·비교 도구, B-15-85 정정 — 검증 요청

(생성이 도는 동안 엔진·anvil 추가 사용 없음. full_run.py 와 baselines/full 은 바꾸지 않았다.)
1. 검증 회신(B-15-83·84·85 통과). 받아들임: 판정 일관성 점검에서는 기계로 뽑은 목록과 옛 class 만 먼저 공유하고, 새 class 의견은 해시 교환 뒤에 말한다. "첫 관찰" 은 논문 세션 의견을 받은 뒤 사용자에게 묻는다.
2. (가) runlogs/B-2026-12-15-86/inject_full.py: full_run.py 의 묶음 순회를 물려받아 기준 실행 묶음마다 run_inject_v2.py 를 H 모두 ok 인 행 전부 × 3 도구로 부른다. 그 묶음의 기준 실행이 끝나 있고 해시가 맞아야 하고, 하네스 고정 해시(inject_v2 d3f481643c1a·run_inject_v2 c1514524bdb6 포함)를 다시 본다. 도구별 실패·불일치는 멈추지 않고 세어 적는다. 모의 시험 4/4(inject_simtest.out).
3. (가) 재확인 25×3: plan_recheck25.py → recheck25_tv11·tv12·tv13.txt(11·2·12). 풀은 지금 하네스 판으로 돈 tv11–tv13 의 H 모두 ok 435 행이다. 파일럿 뒤에 바뀐 길의 표지(라이브러리 감싸개·외부 라이브러리 링크·storage 참조·종료 꼴·unsupported 사유)를 더해 골랐고 표지 30/30 을 덮는다. 도는 시각은 전체 실행이 끝난 뒤 신호로(25×3 이 3 분쯤, 전수가 4.5 시간쯤).
4. (나)(다) evaluation/baselines/FIRST_OBSERVATION_OPTIONS.md: 예 함수 하나(Vault.withdraw)로 안 ㄱ(출구 상태)과 안 ㄴ(중간 지점)에서 도구마다 어디서 끝나는지, 좋은 점·나쁜 점, 시간, 전수·표본 예상 시간.
   - 의견이 B-15-85 때보다 자세해졌다: 출구 상태만 쓰면 세 도구 모두 디버거를 열지 않아도 되어 "디버거 비교" 라고 말하기 어렵다. 그래서 전수는 안 ㄱ(값 맞음·성공률), 표본(300 쯤)은 안 ㄴ(디버거 시간·준비물)으로 나누고, 중간 지점은 "기준 실행이 대상 함수에서 마지막으로 지난 문장" 으로 기계가 고르자고 적었다.
5. 다시 만들기: regen_run.py gen <이름> <고친 도구 커밋> <엔진 지문> — full_run.py 를 불러 baselines/full_<이름>/ 에 만든다. 생성기·하네스 판이 달라지면 멈춘다. compare <옛> <새> 로 견준다.
   - "바이트로 비교" 는 그대로는 안 된다: 케이스 파일마다 만든 커밋(generator.engine_commit)이 적혀 파일 바이트가 늘 다르다. 그 칸 하나만 빼고 나머지 전부를 견준다. 시험: 같은 폴더끼리 150/150 같음, 값 한 칸을 바꾼 사본은 그 1 건과 칸 이름을 짚음(커밋 칸만 바뀐 것은 무시).
6. 정정(B-15-85):
   - 4 의 "디버거 세션 구동 코드 없음" 은 지나쳤다. S0 의 workflows.py 에 SolDB 명령을 넣어 세션을 돌리고 출력을 읽는 코드와 console.log 를 넣는 코드가 있다(Vault 세 케이스에서 확인). 없는 것은 반복 측정, 60 s 끊기, 데이터셋 케이스 연결이다.
   - 4 ⑤ 의 "W1 만 전수 6 회면 18 시간" 은 주입 확인 시간(컴파일된 대상 코드를 놓기만 함)으로 셈한 값이라 대상 컴파일이 빠졌다. 고친 셈은 네 도구 합쳐 전수 6 회 106 시간(88–133)쯤이다(위 자료 7 절, 짐작값).
7. 상태: 검증 요청(2–6). 생성 진행 중(c01).

## B-2026-12-15-87 — 중간 지점 규칙(논문 세션 안)을 450 행에 적용한 개수, 비교 자료 §4 고침, 시간 표본 300 의 뽑는 법 초안 — 검증 요청

(엔진·anvil·forge 없음. 기록된 기준 실행과 빌드 폴더의 AST 만 읽었다.)
1. 검증 회신(B-15-86 통과). 받아들임: 케이스 비교를 보고할 때 뺀 칸(generator.engine_commit)을 함께 적는다. 주입 25×3 은 전체 실행 뒤 신호를 받고 돌린다. "전수 출구 상태 + 표본 중간 지점" 과 C-20 변경은 검증 세션이 사용자에게 묻는다(답을 받기 전까지 미정).
2. 개수: runlogs/B-2026-12-15-87/mid_point_count.py → .out. tv11–tv13 450 행에서 하네스 실패 15 를 뺀 435 행.
   - 상태 쓰기 80, return 183, 실패한 검사 33, 검사가 본문 밖이라 부른 문장 39, 지점 없음 100(직접 쓰기도 return 문도 없음 93, assembly 만 6, 실패한 검사가 루프 안 1).
   - 루프 조건 때문에 바뀐 함수 8(1.8 %). 본문에 루프가 있는 함수 38.
   - 지점은 있지만 볼 변수가 없는 것(return true 등) 43. 지점 없음과 합치면 143(33 %)에서 볼 값이 없다.
3. 규칙 글에 없어 스크립트에서 정한 세부(확인 바람): 실행 순서 = 처음 실행된 순서. 상태 쓰기 = 대입·++·--·delete·push·pop 의 대상이 상태변수나 storage 참조인 문장이고, 부른 함수 안의 쓰기와 assembly 의 sstore 는 세지 않는다. 멈춘 자리가 modifier·부른 함수 안이면 대상 본문에서 그것을 부른 문장을 쓴다. 멈춘 함수라도 앞에서 실행된 상태 쓰기가 있으면 그것이 먼저다(6 행). 멈춘 자리가 return 문 자신이면 실패한 검사로 센다.
4. 제안(넓힌 안): 지점이 없거나 볼 변수가 없으면 루프 밖에서 마지막으로 실행된, 변수가 있는 문장을 쓴다. 볼 값이 없는 함수가 143 → 12(3 %)로 준다. 그때 뽑히는 문장은 호출문·검사문일 수 있다.
5. evaluation/baselines/FIRST_OBSERVATION_OPTIONS.md a69cf8205376: §4.1 규칙, §4.2 개수와 넓힌 안, §8 표본 300 초안.
   - 모집단 = 하네스 통과이고 미지원이 아닌 함수(450 기준 357 = 79 %, 전수로 2,100 쯤). 층 8 = T1/T2 × full/partial × 정상/멈춤, 크기 비례에 층마다 최소 10, 가중해서 합친다. 시드 int(sha256("IQDebug time_sample_v1")[:8], 16).
   - 미지원 함수: 표본에서 빼는 쪽 의견(같은 입력을 줄 수 없어 시간 비교가 성립하지 않음). 전수 성공률 분모에는 남기고, 뺀 수와 사유를 같은 자리에 적는다.
   - 튜닝·확인에 쓴 함수는 빼지 않고 표지만 남긴다.
6. 상태: 검증 요청(2–5). 생성 진행 중(c01).

## B-2026-12-15-88 — 첫 관찰 지점·측정 회수(사용자 결정) 반영, 단일 규칙 개수, 시간 측정 하네스 설계 초안 — 검증 요청

(엔진·anvil·forge 없음.)
1. 검증 회신(B-15-87 통과)과 사용자 결정(검증 세션 전달, 2026-12-17). 원문: "1번은 제안한대로 하고, 2번은 측정결과 나오는걸 보고 가운데값을 쓸지, 평균을 할지, 추가실험을 할지 정해보자. 다 기록은 하는게 낫지 않을까?"
   - 지점(1번의 물음 글): "시간은 디버거를 열어, 함수에서 마지막으로 실행된 볼 변수가 있는 줄에 멈춰, 그 줄을 실행하기 직전의 값을 읽을 때까지 잰다." 루프 안은 뺀다. 볼 변수의 세부 정의는 세션 합의(P-2026-12-17-131)이고 사용자에게는 보이지 않았다.
   - 회수: 전체 2,653 을 한 바퀴씩 세 번, 준비 회 없음, 원값 모두 기록. C-20 의 5+1 회를 바꾼다(DECISIONS 반영은 구현 세션).
2. 단일 규칙 개수(single_rule_count.py → .out, points.jsonl 417 행). 435 행 가운데:
   - (가) 지점 없음 18: 볼 변수 있는 문장 없음 7, 루프 안에만 5, assembly 만 3, 실행된 본문 문장 없음 3.
   - (나) return 150, 호출문 107, emit 43, 검사문 33, 상태 쓰기 30, 변수 선언 20, if 조건 18, 지역변수 대입 14, revert 문 2.
   - (다) 루프 조건 때문에 바뀜 15(루프 밖 문장으로 10, 지점 없음으로 5). B-87 의 8 보다 많은 것은 규칙이 달라졌고 루프문의 머리도 루프 안으로 보았기 때문이다.
   - (라) 넓힌 안과 다른 줄 50: 상태 쓰기 → emit 34, 호출문 7, return 3, 그 밖 6. 예는 .out.
   - 이름 있는 반환 변수: 넣는 쪽에 동의(0 으로 시작). 그것뿐인 지점은 2.
   - 약한 점: 볼 변수가 파라미터뿐인 지점이 145(35 %)다. 시간 비교에는 문제가 없지만 관찰의 쓸모를 주장하는 근거로는 쓸 수 없다.
3. 디버거 쪽: 417 모두 그 문장을 한 번만 지났고 같은 줄에서 먼저 실행된 다른 본문 문장도 없어 첫 번째 멈춤을 쓴다. console.log 는 414 가 문장 앞에 바로 들어가고 3 은 else if 라 풀어야 한다. 모르는 것(시험에서 확인): 여러 줄 문장 63 에서 멈추는 줄, stack too deep, 참조 변수뿐인 지점 45 의 읽기.
4. evaluation/baselines/TIMING_HARNESS_DESIGN.md: 도구마다 시작점·끝점, 타깃만 다시 컴파일하는 방법, 바퀴 순서, 이어 돌리기, 기록 칸, 세 바퀴의 걱정과 대책, 10 함수(pick10.py → trial10.jsonl). 정할 것: 추가로 잴 기준(6 절).
5. 고친 문서(before/ 에 옛 판): FIRST_OBSERVATION_OPTIONS.md(결정 표시, §4.3), EXPERIMENT_PLAN.md(§E 반복에 한 줄).
6. 실행: 검증 세션 요청으로 full/state/STOP 을 02:28 에 만들었다(구현 세션의 의심 S4 확인용). c01 이 끝나면 멈춘다. 멈추면 알리고, 신호를 받으면 STOP 을 지우고 잇는다.
7. make_cases.iqdebug_values: baselines/ 에는 쓰는 곳이 없다. 폭 입력에는 range.vars[].bounds 를 쓴다.
8. 상태: 검증 요청(2–5).

## B-2026-12-15-89 — 관찰 지점 파일 출력기, 시간 설계를 IQDebug 실행기(measure/TIME_DESIGN.md)와 맞춤 — 검증 요청

(엔진·anvil·forge 없음.)
1. 새 파일 evaluation/baselines/timing/time_points.py: 기준 실행 이름들을 받아 TIME_DESIGN §3 형식(case_id, point{file, line, vars}, reason)으로 쓴다. 고정된 하네스 폴더 밖에 두었다. 확인용 칸(stmt, offset, end_line, kind, insert)을 더했다.
   - line 은 norm_sources 의 줄이다. 문장의 바이트와 줄이 빌드 사본과 같은지 함수마다 확인하고 다르면 멈춘다(tv11–13 에서 다른 것 0).
   - 시험: tv11–13 450 행 → 지점 417, 없음 33(기준 실행 실패 15, 볼 변수 없음 7, 루프 안에만 5, assembly 만 3, 본문 문장 실행 없음 3). B-15-88 의 다른 스크립트 결과와 417 행 모두 같다.
   - 두 번 이상 실행된 문장이나 같은 줄의 앞 문장이 있으면 reason 에 적고 지점은 둔다(이번에는 0).
2. 시간의 시작: 본문 값은 네 도구 모두 프로세스 시작을 넣은 합을 권한다. forge·cast·node 의 시작은 컴파일·실행과 섞여 떼어 낼 수 없으므로 IQDebug 만 start_s 를 빼면 우리에게 유리하다. 60 s 창과 30 s 기준도 같은 합으로 본다. 뺀 값은 보조로 낸다.
   - TIME_DESIGN 에 바라는 것: 60 s 창을 pkl 읽기 직전이 아니라 프로세스 시작부터 여는 것. 나머지 칸은 그대로 좋다.
3. 관찰이 ok 가 아닌 줄(TIME_DESIGN §4-3): 어느 도구든 그 도구의 실패로 세고 시간 칸은 비운다. 시간 비교는 네 도구가 모두 성공한 함수와 도구마다 성공한 함수의 두 가지로 낸다. 확인 바람.
4. TIMING_HARNESS_DESIGN.md 에 1–3 을 반영했다(before/ 에 47ba2c1a1e19).
5. 폭 격자(27-36)는 5 회 그대로 둔다(검증 세션 확인).
6. 상태: 검증 요청(1–3).

## B-2026-12-15-90 — 첫 관찰 시간 하네스 코드(도구로는 아직 안 돌림), 디버거의 "모름" 표시가 지점의 18 % 에 걸림 — 검증 요청

(엔진·anvil·forge·Hardhat 실행 없음.)
1. 검증 회신(B-15-88·89 통과). 설계에 더하라는 둘을 반영했다: 추가로 잰 함수는 다섯 값과 처음 세 값의 대푯값을 따로 낸다. 네 도구가 읽은 값의 대조를 기록한다(checks.jsonl).
2. **새로 짚는 것: 정해진 지점이 기존 디버거에 불리하다.** SolDB 는 그 실행에서 아직 읽거나 쓰지 않은 상태변수를 <unknown> 으로 보인다(EXPERIMENT_PLAN 483행에 이미 적은 사실. S0 의 w1·w2 debug.log 에서 다시 봤다). 지점이 문장 "직전" 이라 그 문장이 처음 읽는 상태변수는 안 보인다.
   - 규모(unknown_state.py): 417 지점 중 상태변수가 있는 것 111. 그 가운데 안 보임 77(전체의 18 %), 보임 22, 기록만으로 모름 12.
   - 그대로 W1·W2 의 실패로 세면 지점 규칙 때문에 우리가 유리해진다. 제안: next 로 한 줄 실행한 뒤 다시 읽고 값마다 before/after_next 를 적는다. 본문 성공률은 둘 다 성공으로, before 만 센 수를 함께 낸다. 사용자 결정 문장은 "직전의 값" 이므로 확인이 필요하다.
3. 참조 변수: 그 문장이 쓰는 칸을 식으로 읽는다. 417 가운데 379 는 모든 변수에 식이 있고 28 은 일부, 10 은 없다(통째로 넘기는 mapping·배열·struct). IQDebug 는 이름만 받아 아래 칸을 모두 읽으므로 이 38 은 시험에서 본 뒤 셈법을 정한다.
4. 새 코드 evaluation/baselines/timing/:
   - time_points.py: reads 칸(변수, 식, 타입, 상태변수인지)을 더했다. 나머지 칸은 B-15-89 의 출력과 450 행 모두 같다.
   - instrument.py: 지점 문장 바로 앞에 console.log 를 넣는다. 417 모두 줄 수가 유지된다. 컴파일은 안 해 봤다.
   - runners.py: 준비(forge·Hardhat 스냅샷, 계측한 코드에 immutable·링크 채우기)와 W1·W2·W3b 한 번 재기. 출력 줄마다 시각을 달아 마지막 값이 나온 때를 끝으로 본다. 60 초를 넘으면 우리가 띄운 프로세스만 끊는다.
   - run_time.py: 바퀴·순서·이어 돌리기·값 대조. 모의 시험 10/10(simtest.out).
   - 시험이 잡은 내 오류: 소스 줄 표시 "25 | r = …" 을 변수 값으로 읽던 것을 고쳤다. S0 기록 6 개로 확인(r·i 는 읽고 totalShares 는 <unknown> 이라 못 읽음).
   - 실제 자료로 도구 없이 돈 점검(dry_417.out): 417 모두 테스트 파일·주입 계획·명령을 만들 수 있고 산출물 키가 맞는다.
5. 시간: 재지 않는 준비(함수마다 한 번)가 전수에 7 시간쯤 따로 든다(짐작). 전체 벽시계는 재는 53 시간 + 준비 + 사본 만들기다.
6. 10 함수 시험에서 확인할 것: print 의 출력 모양, next 뒤의 위치, etch·setCode 한 코드의 소스 연결, Hardhat run 의 --no-compile, 다시 컴파일한 파일 수, 파이프로 받을 때 출력이 바로 나오는지(아니면 끝 시각이 프로세스 끝에 몰린다), stack too deep, Hardhat 공용 캐시.
7. 상태: 검증 요청(2–5). 2 는 사용자 확인 필요. c01 은 ve.sol 을 도는 중이고 STOP 은 걸려 있다.

## B-2026-12-15-91 — B-15-90 회신 반영(기록만)

1. 검증 회신: B-15-90 통과. 코드는 10 함수 시험 뒤 다시 본다. next 뒤 다시 읽는 안에 동의. 사용자에게는 시험의 실제 숫자가 나온 뒤 한꺼번에 묻는다: (가) 프로세스 시작 포함 (나) 추가로 잴 기준 (다) 실패 처리 (라) next 뒤 값 (마) 30 초 판정에 쓸 값.
2. TIMING_HARNESS_DESIGN.md 에 더함: next 에 든 시간도 잰 시간에 들어간다. 쓰는 칸이 식으로 정해지는 참조 변수는 네 도구 모두 그 칸만 읽는 쪽으로 맞춘다(시험에서 확인).
3. 10 함수 시험의 차례: 전체 실행 → 주입 25×3 재확인 → 10 함수 시험.
4. 상태: 기록만. c01 이 도는 중이고 STOP 이 걸려 있다.

## B-2026-12-15-92 — c01 뒤 멈춤과 이어 돌리기(기록만)

1. 검증 세션 요청(엔진 의심 S4 확인)으로 STOP 을 02:28 에 만들었고, c01 이 02:42:55 에 끝난 뒤 c02 앞에서 멈췄다(종료 코드 3, 정상). c01: 함수 150, 케이스 150, 무효 0, slot_check_ast_only 0, full 51·partial 42·unsupported 57. 1805 s 가운데 대부분이 ve.sol 38 함수다(evaluate 최대 267 s).
2. 검증 세션이 확인을 마쳤다(02:43, 5 초). 전달된 결과: 조건식에서 &&·||·반복문과 함께 상태를 쓰는 함수를 부르면 엔진의 출구 상태가 틀린다. 생성·기준 실행과는 무관하고, 고침은 이 단계가 끝난 뒤다. 엔진·생성기·하네스 파일은 그대로다.
3. STOP 을 지우고 같은 명령으로 이었다. gen.out 은 덮지 않고 이어 쓴다. 감시도 새로 켰다.

## B-2026-12-15-93 — 손 판정 이어 쓰기 도구, 판정 일관성 점검 목록, 시간 하네스의 밤에만 돌리기, 낮 시간 규칙 — 검증 요청

(엔진·anvil 없음. 생성은 c02 부터 도는 중.)
1. 사용자 결정(검증 세션 전달, 2026-12-17):
   - "둘 다 추천대로 진행해줘": 엔진 코어를 고치고, 고친 뒤 입력 2,653 이 오늘 밤 것과 똑같으면 확인 묶음을 그대로 인정한다. 다르면 그 함수들을 보이고 다시 묻는다.
   - 첫 실험은 낮에도 쓸 수 있으나 "혹시 모르니 묻기는 해줘 첫실험때도 낮에". 묻는 일은 검증 세션이 한다. 10 시에 남은 묶음을 알리고, 신호가 없으면 멈춘다. 자동 장치를 걸었다: 10:45 에 full/state/DAYTIME_OK 가 없으면 STOP 을 만든다(11 시 무렵 묶음 사이에서 멈추게 조금 앞당겼다). 두 번째 실험(시간 측정)은 밤에만.
   - 첫 단계 뒤의 순서: 주입 25×3 → 구현 세션의 고치기 전 기록 → 10 함수 시험 → 엔진 반영 → 케이스 다시 만들기·비교 → 본 측정.
2. 이어 쓰기 runlogs/B-2026-12-15-93/carry_full.py: 같은 케이스이고 멈춘 자리·exit 꼴·입력·멈춘 문장 원문이 모두 같을 때만 옛 판정을 옮긴다. 나머지는 사유(new·stop_changed·inputs_changed·text_changed)를 달아 증거 파일로 낸다. 판정이 어느 묶음에서 왔는지는 출력에 적지 않는다.
   - 시험: tv13→tv13 은 32/32 옮김. tv4b15→tv4hf 는 22/22. b10h→b11 은 12 옮김·2 다시 판정으로 예전 기록(labels_b11_final 의 "inputs_changed 빈 12" + 새 2)과 같다.
   - 멈춘 자리 기록이 없는 revert(원문도 없음)는 입력과 exit 꼴이 같으면 옮긴다(tv13 에 3).
3. **정정(B-15-85):** 합의된 손 판정은 384 가 아니라 **380** 이다. tv2_h7 의 3 과 tv3_h7 의 1 은 하네스를 고쳐 다시 돌린 뒤 정상·⑦ 이 되어 쓰이지 않는데 판정 파일에는 남아 있었다. 도구는 이런 판정을 빼고 수를 적는다.
4. 일관성 점검 목록 class_consistency.py → consistency.json(옛 class 만, 내 의견 없음).
   - (가) 멈춘 문장이 같은데 class 가 갈린 것: 문장 5 가지, 행 31. 분포: ①b 5·② 2 / ⑧ 11·①b 1 / ⑧ 1·③ 1 / ①b 1·② 1 / ② 1·⑧ 7. 문장은 공통 도우미(SafeMath 의 sub 등)나 오류 글만 다른 revert 라, 갈린 것이 곧 잘못은 아니다.
   - (나) ETH 가 걸린 것 50: ② 30, ⑧ 7, ①a 6, ①b 3, ⑥ 3, ④ 1. 48 은 케이스의 미지원 사유(eth_transfer)로, 그 가운데 19 와 나머지 2 는 멈춘 문장 자체에 ETH 가 있다.
   - 원문을 못 찾은 6 은 (가)에서 빠진다(멈춘 자리 기록 없음).
   - 확인 묶음의 행은 이름 없이 #번호로만 실었다.
   - 제안하는 순서: 각자 (가)(나)를 다시 보고 판정 파일을 만든다 → 해시를 주고받는다 → 공개한다. 새 멈춤의 판정과 함께 하는 편이 낫다(같은 기준을 한 번에 적용).
5. 시간 하네스(run_time.py, before/ 에 옛 판): --until HH:MM(그 시각 뒤 함수 사이에서 멈춤, 다음 밤에 같은 명령으로 이음)과 --probe(기준 함수를 부를 때마다 맨 먼저, 100 함수마다 재서 probes.jsonl 에 따로 적음)를 더했다. 모의 시험 13/13.
   - 설계 §5-3 의 Vault 는 데이터셋 케이스가 아니라 IQDebug 실행기가 받지 못한다. 시험한 10 함수 가운데 작은 것 하나로 바꿨다.
6. 상태: 검증 요청(2–5).

## B-2026-12-15-94 — 이어 쓰기 도구에 "다시 봄" 표지를 더함(기록만)

1. 검증 회신: B-15-93 통과. 손 판정 380 정정 확인. 일관성 목록의 행을 이번 전체 실행의 증거 파일에 "다시 봄" 표지로 함께 넣어 달라는 요청.
2. runlogs/B-2026-12-15-94/carry_full.py(93 의 판은 그대로 두고 새 판을 만들었다. 전체 실행에는 이 판을 쓴다): 목록의 행은 조건이 모두 같아도 옮기지 않고 again = "review" 로 증거에 넣는다. 확인 묶음의 #번호는 봉인된 증거 파일의 순서로 풀고 출력에는 개수만 낸다.
   - 목록은 겹침을 빼면 아래 시험 출력의 "다시 봄 목록" 개수다. 시험 tv13→tv13: 목록에 든 tv13 행만 review 로 가고 나머지는 옮겨진다.
3. 오늘 밤의 알림은 생성 끝·실패·10 시에만 보낸다(검증 세션 요청).

## B-2026-12-15-95 — 낮에도 계속(사용자 결정), 자동 STOP 해제, 바로 멈추는 방법과 시험 — 검증 요청

1. 사용자 결정(검증 세션 전달, 원문): "1. 멈춤 장치는 일단 멈추라는 말이 없으면 계쏙 하되 내가 멈춰달라 할때는 이전 기록들이 날라가지만 않게 해줄순 있나?" → 10:45 자동 STOP 장치를 02:53 무렵 껐다(만들어지기 전이라 STOP 파일은 없다). 10 시 알림은 남겼다. 메모리 2 GB 아래에서 멈추는 감시는 그대로다.
2. 멈추는 두 가지:
   - 기본: full/state/STOP 파일. 지금 묶음을 끝내고 멈춘다. 버려지는 계산 없음.
   - 바로: runlogs/B-2026-12-15-95/stop_now.py kill. 명령줄이 우리 full_run.py gen|exec 인 프로세스와 그 자손(anvil·forge·워커 포함)만 부모부터 끝낸다. 이름으로 찾지 않으므로 다른 세션의 프로세스는 건드리지 않는다. show 는 대상만 보인다.
3. 시험(simtest.out, 5/5): 가짜 묶음을 실제 프로세스로 돌리다 둘째에서 끊고 다시 불렀다. 순회와 이어 돌리기는 진짜 full_run.Run 이다.
   - 손자 프로세스까지 모두 끝났고 상관없는 python 은 살아 있다. 끝난 묶음의 산출물·done 해시가 그대로이고, 끊긴 묶음은 done 이 없다.
   - 다시 부르면 끊긴 묶음부터 돈다. .building 과 쓰다 만 jsonl 은 새로 만들어진다. gen_cases.py 540–542 행(남은 .building 을 지움)과 run_exec_v2 의 파일 열기("w")를 코드로 확인했다.
   - 처음 한 번은 시험용 드라이버의 출력 인코딩 때문에 4·5 가 실패했고 시험 쪽만 고쳤다(full_run.py 는 그대로).
   - 실제 생성기와 anvil 을 끊어 본 것은 아니다.
   - 실제 실행에는 show 만 썼다: 생성 프로세스 6 개를 정확히 짚는다.
4. 묶음 안의 끝난 함수를 살리는 것: 하네스를 고치지 않고도 된다. 기준 실행은 함수마다 한 줄을 바로 쓰고 --only 로 나머지만 돌릴 수 있어, 두 결과를 합치는 바깥 스크립트를 쓰면 된다.
   - 의견: 하지 않는다. 얻는 것이 많아야 15 분쯤인데, 한 묶음의 기록이 두 실행에서 오게 되어 실행 정보(meta)가 둘로 갈리고 합치는 코드를 새로 검증해야 한다.
   - 생성은 묶음이 끝날 때 표(rows.jsonl)를 한꺼번에 쓰므로 살릴 수 없다. 다시 도는 것은 보통 10 분 안팎이고 무거운 묶음이면 30 분까지다(c01 이 30 분).
5. 상태: 검증 요청(2–4).

## B-2026-12-15-96 — 엔진 고치기 전·후 결과 기록의 감싸개(준비만) — 검증 요청

(엔진 없음. 생성은 c03 이 도는 중.)
1. 검증 회신: B-15-95 통과. 바로 멈추라는 말은 검증 세션이 전하고 이 세션이 kill 을 부른다. 이 세션이 닫혀 있으면 검증 세션이 부른다. 첫 사용 뒤 다음 시작의 errors 0 을 꼭 본다.
2. 요청: 첫 단계와 주입 25×3 재확인 뒤에 "고치기 전 기록" 을 baseline 이 돌린다(케이스 폴더가 봉인 규칙에 걸림). 시작 신호는 검증 세션이 준다.
3. runlogs/B-2026-12-15-96/record_full.py:
   - run pre | run post <도구 커밋> <엔진 지문>: 묶음마다 measure/run_iq.py record --widths 0 을 부른다. 순회·STOP·메모리 2 GB·done 해시는 full_run 의 Run 그대로다. 결과는 baselines/sealed/records/<이름>/ 에 둔다(.gitignore 92행으로 커밋에서 빠짐).
   - 끊긴 묶음은 run_iq.py --resume 으로 묶음 안의 끝난 함수부터 잇는다. 쓰다 만 마지막 줄은 버린다.
   - 시작 점검은 full_run 의 것에 더해 생성이 다 끝났는지, 엔진 지문과 run_iq.py·common.py 해시가 처음과 같은지 본다. post 는 pre 와 같은 실행기 해시여야 한다.
   - trial pre: 10 함수(B-15-88 의 trial10)로 selfcheck → record 두 번 → 두 기록 비교. 모두 같아야 통과다.
   - compare: 묶음마다 구현 세션의 compare_records.py 를 부르고 합친다. 구현 세션에는 이 출력(달라진 함수와 집계)만 준다.
   - kill: 이 스크립트의 trial·run 과 자손만 바로 끝낸다(stop_now.py 의 kill 을 부른다).
   - 흐름 시험 6/6(simtest.out). check pre 는 "생성이 안 끝난 묶음 16" 하나로 멈춘다(정상).
4. 예상 시간: 4 시간쯤(구현 세션 어림 2–3.5 시간보다 길다). 근거: tv10–13 과 확인 묶음 750 함수의 분석 + 해석 평균 3.1 s 에 프로세스 시작 2 s(짐작)를 더해 2,653 을 곱하면 3.8 시간. 고치기 전·후로 두 번 돈다.
5. 부탁: pre 를 시작한 뒤에는 구현 세션이 measure/run_iq.py·common.py 를 바꾸지 않아야 한다(바꾸면 post 가 시작 점검에서 멈춘다). 지금 해시 run_iq 4681318df1db, common eb01ede48dfe.
6. 상태: 검증 요청(3).

## B-2026-12-15-97 — 기록 감싸개의 비교 보고를 네 갈래로(기록만)

1. 검증 회신: B-15-96 통과(실제 엔진 시험은 trial 에서). 시작 신호는 첫 단계와 25×3 재확인 뒤. 구현 세션이 pre 전에 run_iq.py 를 한 번 더 바꾼다(같은 자리를 두 번 기록한 횟수를 행에 남김).
2. 해시: record_full.py 에는 run_iq.py 의 해시를 적어 두지 않았다. run pre 를 처음 부를 때의 값을 meta.json 에 고정하고 그 뒤로 달라지면 멈춘다. 그래서 스크립트를 고칠 것은 없고, 시작 전에 check pre 가 보이는 해시가 구현 세션이 알린 확정 해시와 같은지 확인한다.
3. compare 의 요약을 네 갈래로 바꿨다: (가) 대상 함수 (나) callee 기록(새 경로만·같은 경로의 값 변화·없어진 경로) (다) 종료 양상 (라) evaluate 초의 합·중앙값. 흐름 시험 8/8(simtest.out). 저장본 비교의 실제 자료 시험은 trial 에서 한다. 옛 판은 before/.
4. 시간을 줄이는 안(타깃마다 한 프로세스): run_iq.py 를 바꾸는 일이라 trial 에서 프로세스 시작이 차지하는 몫을 재 본 뒤 정한다.

## B-2026-12-15-98 — 전후 기록 실행기의 확정 해시 고정(기록만)

1. 검증 세션 전달: 실행기가 확정됐다. run_iq.py e837ac13b8af, common.py 682c667fdc51(비교용 compare_records.py 5b5f29a1da40 은 고정 대상이 아님). 행에 recaptured·callee_records·cond_fixed·laps 가 더해졌고 고치기 전에는 앞의 recaptured·cond_fixed 가 null 이다.
2. record_full.py: 두 해시를 EXPECT 로 적고 시작 점검에서 견준다. run pre 는 trial pre 가 같은 해시로 통과한 기록이 있을 때만 시작한다. 흐름 시험 8/8(simtest.out). check pre 의 오류는 "생성이 안 끝난 묶음" 하나뿐이다.
3. trial 에서 오류가 나면 멈추고 알린다. 실행기 해시가 바뀔 수 있는 마지막 자리다.
