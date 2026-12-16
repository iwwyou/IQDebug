import hashlib, pathlib
sha = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:12]
p = pathlib.Path("evaluation/CALLEE_PATH_KEY_DESIGN.md"); t = p.read_bytes().decode("utf-8")
a = "## 6. 고치는 시점 — 사용자 결정"; assert t.count(a) == 1
t = t.replace(a, """## 5e. 둘째 판 — 값의 비교가 아니라 쓰기 (2026-12-17, 검증 세션 검토 뒤)

1. **§5d-1 의 "환경이 실제로 달라진 호출만" 은 틀렸다.** t 가 모름(⊤)이면 `t += 1` 뒤에도 모름이라 달라지지 않는다. 그대로 두면 `inc() && t == 5` 에서
   정제가 t 를 5 로 좁힌 뒤 inc 를 다시 실행해 6 이 되고, 실제로 갈 수 있는 참 갈래가 사라진다.
   이제 **쓰기가 일어났는가**로 정한다. 상태변수·memory 객체·storage 파라미터에 쓰는 자리가 지날 때 뿌리 이름을 적는다(`Engine._write_log`, `Update._note_write`).
   좁힌 환경에서 일어날 수 있는 쓰기는 넓은 환경에서도 일어나므로, 들어온 환경에서 쓰지 않은 호출은 정제가 다시 실행해도 쓰지 않는다.
2. 적는 자리: 대입·증감·delete(`Update._finish_write` 한 곳), storage 배열의 push·pop, memory 객체 칸의 포인터 대입, 어느 bytes 인지 모르는 memory 쓰기.
   **읽기는 적지 않는다.** mapping 칸을 읽어 구체화하는 것은 이 자리들을 지나지 않는다. 정제의 좁히기(assume)도 적지 않는다.
   구현 없는 함수와 재귀의 요약(상태를 모름으로)은 적지 않는다. 여러 번 해도 같은 결과라 지금처럼 둔다(건전).
3. 같은 값을 다시 쓰는 호출은 쓴 것으로 센다. 값은 그대로이고 호출의 반환만 고정된다. 그래도 쓰는 호출이므로 정적 상한 16 안이다.
   memory 인자를 바꾸는 pure 함수는 정적 상한 16 을 셀 때 보지 않았다. 16 밖에서 `cond_fixed` 가 나오면 먼저 이것을 의심한다.
4. 왼쪽이 늘 revert 하면 오른쪽을 실행하지 않는다(검증 세션 의견 가).
5. 조건마다 고정한 자리를 `_cond_fixed` 에, 같은 자리를 두 번 기록한 횟수를 `_callee_recaptured` 에 남기고 record 행에 싣는다(의견 나).
6. 방문마다 고정 여부가 달라지는 경우(의견 다): 넓히는 동안은 입력이 커지기만 해 한 번 쓴 호출은 계속 쓴다. 좁히는 동안은 노드의 출력이 그 방문의 것으로 바뀐다.
   그래서 식과 출력이 짝이 맞는다. 임시 이름은 식의 자리로 정해 방문마다 같다. 시험 두 경우를 넣었다.

**16 밖에서 대상의 값이 달라질 수 있는 곳**(정적 상한, `runlogs/I-2026-12-14-175/right_static.json`): 단락의 오른쪽이나 삼항 갈래에서 부른 함수에 require·assert·revert 가 있는 함수 **78**,
단락의 양쪽에 호출이 있는 함수 62(왼쪽이 결과를 정하면 오른쪽을 이제 실행하지 않는다), 오른쪽에 호출이 있는 함수 전체 206. 산술·배열 범위의 revert 는 세지 않았다.
합격 기준(검증 세션 고침): 대상의 값이 달라진 함수는 16 안이거나 이 갈래이고, 모두 실제 실행과 맞는 쪽으로 달라졌음을 하나씩 보인다.

""" + a)
p.write_bytes(t.encode("utf-8"))
D = "evaluation/reviews/runlogs/I-2026-12-14-175/"
P = [D + x for x in ("core42_v2.patch", "v1_to_v2.diff", "check_condexec.py", "scan_right.py", "right_static.json", "right_rows.json")] + \
    ["evaluation/CALLEE_PATH_KEY_DESIGN.md", "evaluation/measure/run_iq.py", "evaluation/measure/common.py", "evaluation/measure/compare_records.py"]
txt = """
## I-2026-12-14-175 — 엔진 고침 초안 둘째 판, 기록 스크립트 확정 (2026-12-17, 엔진 실행 0, 이 폴더의 엔진 변경 0)

I-174 는 조건부 통과. 검토 의견 (가)-(마)를 반영했다.
1. 초안의 결함을 찾아 고쳤다: 호출이 썼는지를 값이 달라졌는가로 정하면, 모름인 칸에 쓴 호출을 놓쳐 inc() && t == 5 의 참 갈래가 사라진다. 쓰기가 일어난 자리를 적는 방식으로 바꿨다(설계 §5e).
2. 의견 반영: (가) 왼쪽이 늘 revert 면 오른쪽을 실행하지 않음. (나) recaptured·cond_fixed·callee_records 를 record 행에. (다)(라)(마) temp/test_cond_calls.py 를 37 경우로 늘림 — 방문마다 달라지는 쓰기 둘, 삼항 넷, for·do-while·중첩 루프, struct·mapping·배열·memory 인자·집합·index 안 호출, 비운 칸.
3. 같은 시험이 forge 시험 파일도 만든다(--forge). solc 0.8.38 로 컴파일되는 것까지 봤고 forge 실행은 차례를 기다린다.
4. 정적 상한: 단락 오른쪽·삼항 갈래의 호출에 revert 가 있는 함수 78, 단락 양쪽에 호출이 있는 함수 62. compare_records.py 가 이 표지와, 16 밖에서 고정이 일어난 케이스를 낸다.
5. 확인한 것: CondExec 논리 점검 19/19(가짜 해석기), 프론트 36/36, 묶음을 HEAD 의 빈 사본에 적용해 초안과 같음, 이 폴더에 대한 적용 검사 통과. 고친 엔진은 아직 한 번도 돌리지 않았다.
6. 확정: run_iq.py 와 common.py 는 고친 뒤 기록이 끝날 때까지 바꾸지 않는다.
앞의 묶음 5d3210676e2c 는 쓰지 않는다.
파일: FILES
""".replace("FILES", ", ".join("%s %s" % (x.replace("evaluation/reviews/", ""), sha(x)) for x in P))
assert chr(92) not in txt
with open("evaluation/reviews/LOG_impl.md", "ab") as f:
    f.write(txt.replace("\n", "\r\n").encode("utf-8"))
for x in P + ["evaluation/reviews/LOG_impl.md"]: print(sha(x), x)
