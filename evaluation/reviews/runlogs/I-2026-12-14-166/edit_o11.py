import pathlib

QUOTE = '"3. 나도 일단 빼는걸로 생각하긴 했어. 추후 필요하면 넣고"'
SRC = "LOG_paper P-2026-12-16-128 1항, 검증 세션 전달, LOG_impl I-166"

def sub(path, old, new, crlf):
    p = pathlib.Path(path)
    t = p.read_bytes().decode("utf-8")
    assert t.count("\r\n") == (t.count("\n") if crlf else 0), path
    assert t.count(old) == 1, (path, t.count(old))
    p.write_bytes(t.replace(old, new).encode("utf-8"))

old = "| A-O11 | intent operation 포함 | **확정**(포함, ordered positioning 계층) |"
sub("evaluation/ROADMAP.md", old,
    old[:-2] + " → **변경(2026-12-16, 사용자 결정):** 논문 3장의 연산 목록에서 일단 뺀다, 나중에 필요하면 넣는다. 원문 "
    + QUOTE + ". 구현(프론트의 Next/Prev Intent)은 그대로 둔다. — " + SRC + " |", False)

old = "intent 에 대한 RQ 는 두지 않고 IntentChecker 를 인용한다. — SA §5 O11, RM A-O11, IP §3 권고"
sub("evaluation/DECISIONS.md", old,
    old + " · **변경(2026-12-16, 사용자 결정):** Next/Prev Intent 를 논문 3장의 연산 목록에서 일단 뺀다. 나중에 필요하면 넣는다. "
    "구현을 지우라는 결정은 아니므로 프론트의 Next/Prev Intent 코드는 그대로 둔다. "
    "물음: \"intent 이동 연산(Next/Prev Intent)을 3장에서 뺄지\", 사용자 답: " + QUOTE + ". — " + SRC, True)
print("ok")
