# 재현 목록(REPRO) — 집계 수치마다 "어떤 파일이 무엇을 재현하는가"

> **주의: 줄 끝과 해시(B-2026-12-13-159, 검증 세션 요청)**
> 1. 이 저장소의 작업 사본은 Windows `core.autocrlf=true` 다. git index 에는 텍스트가 LF 로 들어가지만, 작업 사본의 줄 끝은 파일마다 다르다.
>    - 2026-12-13 `git ls-files --eol` 로 확인한 예: 하네스·survey 의 .py(`baselines/harness/case_v2.py` 등)와 REPRO CSV 는 i/lf w/crlf 이다.
>    - LOG·EXPERIMENT_PLAN·이 README 는 i/lf w/lf 다.
> 2. 표의 해시(`script_sha12`·`inputs`·`output_sha12`)는 기록한 세션의 **작업 사본 바이트**로 잰 값이다.
>    - 다른 설정(autocrlf=false·input, Linux·macOS)으로 체크아웃하면 git 이 추적하는 텍스트 파일의 줄 끝이 달라져 해시가 맞지 않을 수 있다.
>    - autocrlf=true 로 새로 체크아웃해도 작업 사본에서 LF 로 쓴 파일은 CRLF 로 나온다.
>    - git 이 추적하지 않는 출력(.gitignore 된 jsonl 등)은 체크아웃의 영향을 받지 않는다.
> 3. 맞춰 보는 법: 해시가 다르면 그 파일의 CRLF 를 LF 로 바꾼 바이트와, LF 를 CRLF 로 바꾼 바이트로 각각 다시 잰다. 둘 중 하나가 맞으면 같은 내용이다. 내용이 달라진 것과 구별된다.
> 4. 근본 해결(파일 종류별 줄 끝을 `.gitattributes` 로 고정)은 저장소 전체 설정이라 검증 세션이 정한다.

시작: 2026-12-13 사용자 제안.
사용자 원문:
- "집계한 것들 모두 재현이 가능하도록 재현파일들을 남겨놓고 따로 엑셀파일이나 csv로 어떤 파일이 뭘 재현하는앤지 구현 세션과 baseline 세션 각각에서 각자 다루는 파일들을 통합적으로 관리"
- 검증 세션 파일에 대해: "너는 지금은 남기되 논문 제출 시점에는 지워도 되지 않을까? 재현만 확실히 된다면?", "각 세션들이 구현쪽과 baseline쪽 그리고 정적집계나 이런것들에 대한 재현파일만 잘 관리한다면 말야".

형식 세부(CSV, 세션별 파일, 봉인 분리, 범위)는 검증 세션의 제안이다.

## 파일

1. 원본은 세션별 CSV 다. 각 세션은 자기 파일만 쓴다.
   - `REPRO_impl.csv` — 구현 세션(엔진·생성기·케이스·정적 집계·회귀).
   - `REPRO_baseline.csv` — baseline 세션(하네스 실행·주입·정적 조사 survey·측정).
   - `REPRO_verify.csv` — 검증 세션(독립 점검). 논문 제출 시 지워도 된다. 단, 논문 수치가 검증 스크립트로만 재현되면 지우기 전에 해당 세션 목록으로 옮긴다(`delete_at_submission = move`).
2. 봉인 행: 확인 묶음 목록을 드러내는 행은 `evaluation/baselines/sealed/REPRO_sealed.csv`(git 제외 폴더)에 둔다. 공용 목록에는 `claim` 을 "봉인됨" 으로 두고 출력 해시만 남긴다.
3. 통합 보기: `merge_repro.py` 가 세 CSV 를 합쳐 `REPRO_all.csv` 를 만든다(생성물). 스크립트 해시가 지금 파일과 다른 행은 `script_sha_now` 칸에 표시한다.
4. 인코딩: UTF-8(BOM) — Excel 에서 한글이 바로 보인다. 구분자는 쉼표다. 칸 안의 여러 값은 ` ; ` 로 나눈다.

## 칸(헤더 순서 고정)

1. `id` — 세션 머리글자-번호. 예: `V-001`·`I-001`·`B-001`. 지우지 않고, 대체되면 status 로 표시한다.
2. `claim` — 재현하는 수치·판정 한 줄. 예: "d2-b.4 completeness full 49 / partial 25 / unsupported 26".
3. `log_ref` — 출처 LOG 항목 번호와 VERIFY 파일.
4. `command` — 저장소 루트에서 그대로 칠 수 있는 명령. 환경 변수 포함. 예: `PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe …`.
5. `script` — 스크립트 경로(저장소 기준).
6. `script_sha12` — sha256 앞 12 자리.
7. `inputs` — 입력 경로=해시. 예: 케이스 판·manifest sha·의존성 지문·엔진 커밋(+dirty)·하네스 판.
8. `output` — 출력 경로.
9. `output_sha12` — 출력 해시. 실행마다 바뀌는 출력이면 비교 규칙을 note 에 적는다.
10. `volatile` — 실행마다 바뀌는 필드. 예: 시간 필드, 생성 시각, anvil 블록 시각·prevrandao. 없으면 비운다.
11. `tools` — 판이 결과에 영향을 주는 도구. 예: solc 0.8.38, anvil/forge 1.9.0, Python 3.10.11.
12. `runtime` — 대략 걸린 시간.
13. `status` — 셋 중 하나.
   - `current`: 지금 파일로 재현된다.
   - `superseded:<id>`: 더 새 행이 대신한다.
   - `archived`: 결정 근거로만 남는다. 그 판의 스크립트·하네스 파일이 보존되지 않아 재현할 수 없다. 이유는 note 에 적는다.
14. `paper` — 논문에서 쓰는 자리(절·표). 모르면 비운다.
15. `delete_at_submission` — `no`(아티팩트에 남김) / `yes` / `move`(다른 세션 목록으로 옮긴 뒤 삭제).
16. `note`.

## 범위(2026-12-13 사용자 조정)

사용자 원문: "지금은 재현 그렇게 신경 안써도 되는데 나중에 실험 완성했을 때 full, partial, unsupported 목록이라던가 ast 기반 정답지?(맞나?) 라던가 등 논문에 정의해야할 것들에 대해서만 확실히 재현될 수 있으면 돼. 그 전에 디벨롭 과정에서는 필요하면 하고 필요없으면 안해도 되고".

1. **개발 중**: 목록 관리는 선택이다. 필요하면 올리고, 필요 없으면 올리지 않는다. 이미 올린 행은 그대로 둔다. 지난 수치를 되짚어 올릴 필요는 없다.
2. **실험 완성 시(필수)**: 사용자가 예로 든 것만이 아니라 재현이 필요한 파일 전부가 대상이다. 사용자 보충 원문: "내가 말한 것들 외에도 재현이 필요한 파일에 대해서 그렇게 해달라는거야". 논문의 정의·수치·표가 기대는 산출물은 모두 확실히 재현되어야 한다. 검증 세션이 생각하는 대상(빠진 것이 있으면 더한다)은 다음과 같다.
   - 데이터셋 선정(415 파일·2,653 함수, DATASET_SELECTION).
   - 케이스와 full/partial/unsupported 목록(사유 포함) — 생성기와 그 안의 AST 정적 규칙(yul·eth_transfer·library_storage_param).
   - 실행 기반 입력 칸 정답지 — SLOT_COMPLETENESS_ORACLE, 하네스 기준 실행에서 나온다.
   - 측정 결과(도구별 시간·성공) — 논문에 쓰는 정적 조사(shape survey) 수치가 있으면 그것도 넣는다.
   - baseline 몫으로 더한 것(LOG_baseline B-2026-12-13-94, 검증 세션 동의):
     - 생성 전수 점검(gen_sweep run·report·compare)과 판 사이 비교. 생성 상한 도달·실패 건수를 논문에 쓰는 경우다.
     - 튜닝 묶음 추출(시드·목록)과 K 보정값. 계산식과 판을 고정한 시점을 함께 남긴다.
     - 섭동 판정(effect/same/capped)과 상한·가스 비례 설정. 정답지의 일부다.
     - INPUT_MISMATCH_RECORDS 의 사례별 원인 설명. 확인 묶음의 "설명 안 된 결과" 판정 근거다.
     - shape survey 와 실행의 대조(맞음·놓침·헛짚음). 정적 꼬리표의 정확도를 쓰는 경우다.
     - 도구·환경 판: forge/anvil, solc, Hardhat 설정, Python, 하네스 해시, before/ 사본.
     - 측정 원자료: 회별 시간, 검열 회, 프로세스 시작·HTTP 직렬화 구간.
3. 검증 세션의 독립 점검 스크립트(예: AST 독립 감사 audit_completeness)는 논문 정의가 아니라 검증 도구다. 논문에 인용할 때만 위 2 로 옮긴다.

## 판 보존(2026-12-13 추가)

1. 목록 행이 가리키는 스크립트·하네스 파일을 고치기 전에 지금 판을 먼저 복사해 둔다. 위치는 `evaluation/reviews/runlogs/<LOG 번호>/before/` 다(구현 세션이 써 온 방식).
2. 행의 script·inputs 에는 그 사본 경로를 적는다. 그러면 sha 불일치 행도 사본으로 재현할 수 있다.
3. 사본이 없는 옛 판 측정은 다시 만들 수 있으면 다시 만든다. 다시 만든 사본은 해시가 같아야 한다. 다시 만들 수 없으면 `archived` 로 둔다.
4. `output_sha12` 는 `output` 경로와 같은 개수·같은 순서로 적는다.
