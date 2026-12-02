# baseline 세션 전달 메모 — 정본 케이스 d1-c.1 (2026-12-02, 구현 세션)

계약 문서: `evaluation/Dataset/CASE_SCHEMA.md`(d1-c.1 로 갱신). 입력 모델 설계: `evaluation/INPUT_KEY_MODEL_DESIGN.md` v0.6.
생성기: `evaluation/Dataset/make_cases.py`(직렬 실행이 기본). storage 위치 계산: `evaluation/Dataset/storage_paths.py`.
이 메모는 baseline 이 **같은 입력으로 실험**하기 위해 알아야 할 변경만 적는다. baseline 하네스 코드(`evaluation/baselines/`)는 구현 세션이 고치지 않는다.

## 1. 바뀐 것 (d1-b.4 → d1-c.1)

1. **인덱스 변수는 폭 0** — mapping 키 값에 데이터·제어 의존으로 영향을 주는 진입 변수(규칙 A)는 범위 실험에서 구체값 하나로 고정된다.
   `range.vars` 에서 빠지고 `range.index_fixed` 에 적힌다. 그래서 폭 w > 0 의 전수 실행에서도 **state 경로(`path`)가 조합마다 바뀌지 않는다** —
   `reinstantiate` 처리(조합마다 키 경로 재계산)가 필요 없다. (`reinstantiate: true` 는 더 나오지 않는다. 생성 요약 `with_reinstantiate` = 0 확인용.)
2. **범위 실험 제외 함수** — 규칙 A 분석이 흐름을 따라가지 못한 함수(인라인 어셈블리의 storage 쓰기 등)는 `range.excluded = "rule_a_unknown"`,
   `range.vars = []`. 폭 0 비교(w = 0)에는 그대로 쓰고, 범위 실험 집계에서는 빼고 개수만 따로 보고한다(사용자 결정).
3. **storage 위치를 케이스에 붙였다** — `state[]` 마다 `storage = {slot, offset, type, bytes, encoding}`(storage 참조 파라미터는 `location_storage`).
   정규화본(`norm_sources/<id>/`)을 manifest 의 solc 로 컴파일한 storageLayout + keccak 으로 계산했고, `cast index`·`cast keccak` 과 대조 회귀가 있다
   (`temp/test_storage_paths.py`). `vm.store(target, slot, word)` / `anvil_setStorageAt` 에 바로 쓸 수 있다.
   ⚠ 값 타입 압축: 같은 `slot` 에 `offset` 이 다른 줄이 여럿일 수 있다 — 한 word 로 합쳐 쓸 것(덮어쓰지 말 것). `bytes` = 그 값의 바이트 수.
   못 푼 줄은 `storage_unresolved` 에 사유가 있다: `self`(배포 주소)가 mapping 키 — 배포 후 주소를 넣어 keccak 으로 계산 / `path_expr` — 진입 상태에서 식 평가 /
   동적 bytes·string 키. 케이스 단위 `baseline.ready` = 전부 풀렸는가.
4. **별칭 주소** — `aN` 의 hex = `0x10000 + N`, IQDebug id = 그 hex 의 정수값(예전 id 1000 + N 은 hex 와 달랐다). baseline 은 `hex` 만 쓰면 된다.
   `sender` = `0xf39f…2266`(anvil 기본 계정), `self` = 배포 주소, `zero` = `address(0)`.
5. **bytesN 값** — 예전엔 `unfilled` 였다. 이제 값이 있다: `"0x1100…00"`(N 바이트 전체 hex, 슬롯마다 첫 바이트 0x11, 0x12 …). mapping 키로 쓰일 때 storage
   위치는 이미 계산돼 있다(bytesN 키 = 왼쪽 정렬). 동적 bytes·string 은 여전히 `unfilled`(baseline 은 빈 값).
6. **`rule_a`** 필드(인덱스 변수 목록과 unknown) — baseline 이 쓸 일은 없지만 위 1·2 의 근거.

## 2. 같은 입력이라는 것의 의미 (바뀌지 않은 원칙, 다시 적음)

- 채우는 상태 = IQDebug 가 도출한 디버깅 슬롯. 슬롯이 빠뜨린 상태·`unfilled` 는 IQDebug 에서 ⊤, baseline 에서 0(도구 기본값) — 포함 관계는 성립하지만
  같은 제약에서 출발하지 않으므로 `completeness` 로 나눠 집계한다(`full` = 주 비교, `partial` = 따로).
- 범위 입력 = `range.vars` 의 정수 슬롯마다 [c − ⌊w/2⌋, c + ⌈w/2⌉](타입 경계에서 자름). 조합 수 = Π(구간 크기). IQDebug 쪽 입력은 `iqdebug_values(case, w)`.
- 동적 배열: `{"path": arr, "length": n}` + 원소 줄. IQDebug 에서 원소를 넣은 배열의 길이 = 넣은 원소 수, 넣지 않은 배열 = 길이 ⊤(baseline 0 → `partial`).

## 3. baseline 세션에 부탁할 것

1. 하네스의 경로 → slot 해석(`harness/common.py` `resolve_slot`, 지금 1단 mapping 까지)을 케이스의 `storage` 를 읽는 방식으로 바꾸거나, 대조용으로 쓰기.
2. `reinstantiate` 처리 코드가 있으면 d1-c.1 에서는 쓰이지 않음을 확인.
3. `range.excluded` 케이스를 범위 실험에서 빼는 필터.
4. `storage_unresolved` 의 `self` 키 줄 — 배포 후 계산.
5. 이 형식에서 문제를 찾으면 `CASE_SCHEMA.md` 를 함께 고친다(계약 문서 — 양쪽이 함께 고친다는 원칙).

## 4. 케이스 위치·상태

- 정본 위치: `evaluation/Dataset/cases/`(manifest = `cases/manifest.json`). ⚠ 이 메모 작성 시점(2026-12-02)에는 d1-c.1 로 **전체 재생성 전**이다 —
  구현 세션이 전체 생성(직렬, 수 시간)을 돌린 뒤 manifest 의 `generator` = `d1-c.1` 인지 확인하고 쓸 것.
- 생성 요약(manifest `summary`)에 baseline 관련 지표: `baseline_ready`, `storage_unresolved_reasons`, `layout_errors`, `with_index_fixed`,
  `range_excluded`, `with_reinstantiate`(0).
