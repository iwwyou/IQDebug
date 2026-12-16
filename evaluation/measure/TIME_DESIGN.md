# IQDebug 시간 실행기 — 설계

2026-12-17, 구현 세션(LOG_impl I-171). 결정: DECISIONS C-20(2026-12-17 변경)·C-41. **엔진으로 돌려 본 적은 없다.** 가짜 세션과 저장된 결과로만 시험했다.

## 1. 도는 법

1. 케이스 하나·한 번마다 새 프로세스다. 감싸지 않는다(세는 실행은 `count`, 저장은 `record` 로 따로).
2. `run_iq.py time` 은 전체를 한 바퀴 돌고 다음 바퀴로 간다. 기본 세 번이고 원값을 모두 한 줄씩 남긴다. 대푯값은 내지 않는다(미정).
3. 도구를 번갈아 재려면 다른 하네스가 `run_iq.py time-one --points FILE --rep N CASE` 를 부른다. 한 번 재고 JSON 한 줄을 낸다.

## 2. 시작과 끝

- **시작:** 프로세스를 띄운 때. 두 값을 따로 남긴다.
  - `start_s` = 프로세스 시작 + 엔진 불러오기(import). `t_tgt_s` = 의존성 pkl 을 읽기 직전부터 끝까지. `t_total_s` 는 둘의 합이다.
  - 본문 값은 네 도구 모두 시작을 넣은 합, 곧 `t_total_s` 로 하자는 안이다(baseline TIMING_HARNESS_DESIGN §2, 검증 세션 동의, **사용자 확인 대기**).
    forge·cast·node 는 시작 시간을 떼어 낼 수 없기 때문이다.
  - 하네스가 케이스와 소스를 찾는 시간(`inputs`)은 도구의 일이 아니라서 어느 쪽에도 넣지 않고 따로 남긴다.
- **끝: 첫 관찰 지점의 노드에서 볼 변수의 값을 읽은 때.** 기존 디버거에서 `vars` 출력에 값이 보이는 때와 짝이다.
  - 단계별로 남기므로 "엔진 결과를 받은 때" 로도 계산할 수 있다(`observe` 를 빼면 된다).
  - 화면에서 그 줄까지 가는 이동(Continue)과 화면 그리기는 들어가지 않는다. 이동 시간은 `nav_measure.ts` 가 따로 잰다.
  - 화면으로 보낼 모양을 만드는 시간은 `to_view` 로 따로 남긴다. HTTP 전송은 아직 재지 않는다.
- `t_tgt_s` = `deps_read + analyze + slots + evaluate + observe`.
- `analyze` 에는 solc 컴파일 검사가, `evaluate` 에는 종료 양상 계산(C3)이 들어 있다. 도구가 실제로 하는 일이라 빼지 않는다.
- 창 60 초는 프로세스 시작부터 센다. `t_total_s` 와 같은 기준이다. 넘으면 그 회를 끊고 `censored` 와 그때까지의 단계를 남긴다.

## 3. 파일 형식 (제안 — baseline 하네스에 맞춰 바꾼다)

관찰 지점 파일, 한 줄에 케이스 하나. 지점은 기준 실행에서 나오므로 baseline 이 만든다.

```
{"case_id": "…", "point": {"file": "Vault.sol", "line": 19, "vars": ["totalShares", "amt"]}, "reason": null}
{"case_id": "…", "point": null, "reason": "no_variable"}
```

- `line` 은 `norm_sources` 파일의 줄이다. 엔진에 넣는 소스와 줄이 같다(415 타깃 확인).
- `vars` 는 소스의 이름이다. struct·배열·mapping 이면 이름만 적고, 그 아래 칸을 모두 읽는다(`shares` → `shares[…]`).

결과, 한 줄에 한 번: `tool, case_id, file, w, rep, status, t_total_s, t_tgt_s, start_s, laps{…}, process_s, point, observation{status, values, missing}`.

- `status`: `ok` | `error` | `censored`(60 초) | `timeout`·`worker_fail`(프로세스 이상).
- `observation.status`: `ok` | `no_point` | `not_landable`(그 줄에 멈출 수 없음) | `unreachable`(⊥) | `var_missing`. `ok` 가 아닌 것은 시간 비교에서 어떻게 셀지 정해야 한다.

## 4. 정해야 할 것

1. DECISIONS 27-36 의 범위 실험 "최소 5 회 반복" 은 이번 변경에 들어 있지 않아 그대로다. 검증 세션이 범위 실험 수치를 물을 때 함께 묻는다.
2. 관찰이 `ok` 가 아닌 함수: 시간 비교(둘 다 성공한 함수의 쌍)에서는 빼고 성공률에서는 그 도구의 실패로 센다 — 검증 세션 안(C-8 의 분모와 맞음). 개수가 나오면 사용자에게 확인받는다.

정해진 것: 준비 회는 없다(C-20 의 2026-12-17 변경).
