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
