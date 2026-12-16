import hashlib, pathlib, re
sha = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:12]
D = "evaluation/reviews/runlogs/I-2026-12-14-168/"

# KNOWN_ISSUES (CRLF)
p = pathlib.Path("evaluation/KNOWN_ISSUES.md"); t = p.read_bytes().decode("utf-8")
assert t.count("\r\n") == t.count("\n")
t = t.replace("\r\n", "\n")
new = """## I49. 중첩 callee 를 여러 경로에서 부르면 마지막 호출의 상태만 남는다 — Step Into 가 틀린 값을 보이고 종료 양상이 틀린다 (2026-12-17) — 미수정(고치는 시점 = 사용자 결정)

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
고침 설계: `evaluation/CALLEE_PATH_KEY_DESIGN.md`(LOG_impl I-168). 같은 자리의 미확인 의심 세 가지(조건식 안 호출의 좁혀진 값·callee 루프 탈출 요약·오버로드와 modifier callee 의 구조)도 그 문서 §5 에 있다.

## I50. Continue 가 같은 함수의 두 호출을 구별하지 못해 도달 가능한 breakpoint 를 건너뛴다 (2026-12-17) — 미수정(I49 와 함께)

재현(Node 로 `navCore.ts` 를 바로 실행, 손으로 만든 CFG, `evaluation/reviews/runlogs/I-2026-12-14-168/continue_memo_probe.test.ts`):
대상의 두 줄이 같은 함수 h 를 부른다. h 안의 breakpoint 가 첫 호출에서는 도달 불가, 둘째 호출에서는 도달 가능하다.
Continue 는 함수 끝(EXIT)으로 간다. 맞는 답은 둘째 호출 안의 breakpoint 다. 도달 가능한 쪽이 첫 호출이면 맞게 멈춘다.
원인: `findNext` 의 `memoKey` 가 (파일, 노드, 깊이, `cfg.entry`)인데 같은 함수의 CFG 는 노드 uid 와 entry 가 같다. 첫 호출에서 얻은 "없음" 을 둘째 호출에 다시 쓴다.
고침: `memoKey` 에 프레임의 `cfgKey` 를 넣는다. 범위: 같은 함수를 두 경로 이상에서 부르는 함수 815(정적 상한). 엔진과는 무관하다.

"""
assert t.count("\n## 해결됨\n") == 1
t = t.replace("\n## 해결됨\n", "\n" + new + "## 해결됨\n")
p.write_bytes(t.replace("\n", "\r\n").encode("utf-8"))

# MEASUREMENT_READINESS 바로잡기
p = pathlib.Path("evaluation/MEASUREMENT_READINESS.md"); t = p.read_bytes().decode("utf-8")
def sub(a, b):
    global t
    assert t.count(a) == 1, (a, t.count(a)); t = t.replace(a, b)
sub("   - 하강했지만 이름이 오버로드라 `callees` 에서 빠진 호출은 `_frozen_callee_states` 의 키와 비교해야 보인다(나-2).",
    "   - (2026-12-17 바로잡음) 오버로드된 callee 는 `callees` 에서 빠지는 것이 아니라 같은 이름의 첫 번째 함수 구조로 나올 수 있다 — 코드 읽기, CALLEE_PATH_KEY_DESIGN §5-3.")
sub("## 4. 확인이 필요한 의심 — 중첩 callee 의 상태가 덮인다\n",
    "## 4. 중첩 callee 의 상태가 덮인다 — 사실로 확인됨\n\n"
    "**(2026-12-17 갱신)** 검증 세션이 엔진으로 확인했다(KNOWN_ISSUES I49). Step Into 화면도 틀린 값을 보이므로 아래의 \"측정 스크립트가 모은다\" 로는 부족하다.\n"
    "고침 설계는 `evaluation/CALLEE_PATH_KEY_DESIGN.md`. 아래는 확인 전의 글이다.\n")
p.write_bytes(t.encode("utf-8"))

files = ["evaluation/CALLEE_PATH_KEY_DESIGN.md", "evaluation/KNOWN_ISSUES.md", "evaluation/MEASUREMENT_READINESS.md", D + "scan_paths.py", D + "run_paths.py",
         D + "check_scan.py", D + "paths_static.json", D + "paths_rows.json", D + "test_callee_paths.draft.py", D + "continue_memo_probe.test.ts"]
txt = """
## I-2026-12-14-168 — callee 상태 저장 키를 호출 경로로: 설계, KNOWN_ISSUES I49·I50, 정적 규모 (2026-12-17, 문서와 정적 집계만 — 엔진 실행 0, 코드 변경 0)

요청: 검증 세션 회신(2026-12-17). I-167 통과, §4 의심은 엔진 실행으로 사실 확인. 고치는 방법은 사용자에게 묻는 중이라 설계만 한다. (나-2) 방식은 고정 규칙에 맞음 — 조건: 시간 재는 실행과 나눌 것, 감싼 실행과 안 감싼 실행의 출력이 같다는 점검을 넣을 것. C8 memo 적중률은 뺀다.

1. 설계: 엔진 코어를 고치지 않고 engine_api 만으로 된다. callee_capture_hook 이 불릴 때 _call_frames 의 길이로 깊이를 알아 호출 나무를 만든다. 첫 단계 키는 지금과 같다. 엔진 지문·의존성 빌드는 그대로다. engine_api 도 고정 대상이므로 시점은 사용자 결정이다.
2. 프론트는 새 키를 그대로 받는다. 별개 결함 I50(Continue 의 memoKey)을 찾아 Node 로 확인했다. 엔진은 쓰지 않았다.
3. 규모(solc AST 정적 상한, 2,653, 오류 0): 겹치는 함수 375, 겹치는 callee 에 직접 쓴 require·assert·revert 가 있는 것 171, 같은 함수를 두 경로 이상에서 부르는 것 815. 키 수 합 16,441 → 21,716. 세는 법은 답을 아는 함수 4 개로 점검했다(check_scan.py, 4/4).
4. 새 의심(코드 읽기만, 미확인): 조건식 안 호출이 좁힌 환경의 값으로 남는다(사실이면 코어 수정 필요) · callee 의 loop_exits 가 마지막 호출 것이다 · 오버로드·modifier callee 의 구조가 실행된 것과 다르다.
5. I-167 바로잡음: MEASUREMENT_READINESS §2-7 에 "오버로드 callee 가 callees 에서 빠진다" 고 적은 것은 틀렸다. get_function_cfg(이름)은 첫 번째 오버로드를 돌려준다.
6. 회귀 시험은 초안으로 둔다(실행한 적 없음). 지금 temp/ 에 넣으면 고치기 전까지 회귀가 실패한다.

파일: FILES
바꾸기 전 사본: before/ (KNOWN_ISSUES.md db363cc54b3c, MEASUREMENT_READINESS.md fa15f74b9bd6).
""".replace("FILES", ", ".join("%s %s" % (f.replace(D, "runlogs/I-2026-12-14-168/").replace("evaluation/runlogs", "runlogs"), sha(f)) for f in files))
assert chr(92) not in txt
with open("evaluation/reviews/LOG_impl.md", "ab") as f:
    f.write(txt.replace("\n", "\r\n").encode("utf-8"))
for f in files: print(sha(f), f)
print("LOG", sha("evaluation/reviews/LOG_impl.md"))
