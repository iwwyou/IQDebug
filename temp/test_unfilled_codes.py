# -*- coding: utf-8 -*-
"""(2026-12-25, LOG_impl I-2026-12-24-218 이어서 150, 검증 VERIFY_B §30 2) 빈 칸 사유 표(make_cases.UNFILLED_CODES)가 엔진이 내는 사유 글을 모두 덮는가 — 정적 시험.
엔진 engine_api.py 의 `varModeReason=…`(호출 인자)·`….varModeReason = …`(대입) 글자 리터럴을 AST 로 모두 모으고, 생성기 make_cases.py 가 직접 쓰는
사유(`"reason": … or "…"`)도 모아 classify_unfilled 로 분류한다 — "unknown" 이 하나라도 있으면 실패. 표의 code 가 겹치지 않는지·by 가 tool/generator 인지도 본다.
엔진을 실행하지 않는다(import 도 하지 않음 — 표는 make_cases.py 의 AST 에서 literal_eval). 실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_unfilled_codes.py (1 초)."""
import ast, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EA = os.path.join(ROOT, "engine_api.py")
MC = os.path.join(ROOT, "evaluation", "Dataset", "make_cases.py")
FAILS = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  — {info}"))
    if not cond:
        FAILS.append(name)


def strs(node):
    """사유 식이 만들 수 있는 글의 앞부분들 — 글자 리터럴, 삼항·or 의 갈래, `"…%d…" % x` 의 왼쪽, f-string 의 앞 고정 글, `"…".format(…)` 의 글.
    열쇠·속성 이름으로 쓰인 글(`x.get("callee")`, `d["bound"]`)은 사유가 아니라 빼고 들어가지 않는다."""
    if isinstance(node, ast.Constant):
        return [node.value] if isinstance(node.value, str) else []
    if isinstance(node, ast.JoinedStr):
        return [node.values[0].value] if node.values and isinstance(node.values[0], ast.Constant) else []
    if isinstance(node, ast.IfExp):
        return strs(node.body) + strs(node.orelse)
    if isinstance(node, ast.BoolOp):
        return [s for v in node.values for s in strs(v)]
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Mod, ast.Add)):
        return strs(node.left)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        return strs(node.func.value)
    return []                                  # 이름·속성·호출 결과 — 글이 실행 때 정해진다(앞 단계의 사유를 옮김)


ea = ast.parse(open(EA, encoding="utf-8").read())
reasons = []
for n in ast.walk(ea):
    if isinstance(n, ast.keyword) and n.arg == "varModeReason":
        reasons += [(n.value.lineno, s) for s in strs(n.value)]
    elif isinstance(n, ast.Assign) and any(isinstance(t, ast.Attribute) and t.attr == "varModeReason" for t in n.targets):
        reasons += [(n.lineno, s) for s in strs(n.value)]
check("엔진 varModeReason 글을 찾았다(8 개 이상)", len(reasons) >= 8, len(reasons))

mc_src = open(MC, encoding="utf-8").read()
mc = ast.parse(mc_src)
table = None
for n in mc.body:
    if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "UNFILLED_CODES" for t in n.targets):
        table = ast.literal_eval(n.value)
check("UNFILLED_CODES 를 읽었다", table is not None)
table = table or ()
codes = [c for _p, c, _b in table]
check("code 가 겹치지 않는다", len(codes) == len(set(codes)), sorted({c for c in codes if codes.count(c) > 1}))
check("by 는 tool·generator 뿐", all(b in ("tool", "generator") for _p, _c, b in table), sorted({b for *_x, b in table}))


def classify(r):
    for prefix, code, by in table:
        if r.startswith(prefix):
            return code, by
    if re.match(r"\S+ 값은 IQDebug 입력 형식이 없다", r):
        return "no_input_format", "tool"
    return "unknown", None


# make_cases.classify_unfilled 와 같은 규칙인지(글 비교) — 다르면 이 시험의 classify 를 고쳐야 한다
m = re.search(r"def classify_unfilled\(reason\):\n(.*?)\n\n", mc_src, re.S)
check("classify_unfilled 가 앞부분 맞추기 + no_input_format + unknown 꼴 그대로", m is not None and "r.startswith(prefix)" in m.group(1)
      and 'return "unknown", None' in m.group(1), m.group(1)[:200] if m else None)

for ln, r in reasons:
    code, by = classify(r)
    check("engine_api %d 행 사유 %r 가 표에 있다" % (ln, r[:30]), code != "unknown", r)

# 생성기가 빈 칸 목록에 직접 넣는 사유(`….unfilled.append({"slot": …, "reason": … or "글"})`) — 다른 dict 의 reason(기준점 충돌 등)은 빈 칸이 아니다
gen = []
for n in ast.walk(mc):
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "append" \
            and ((isinstance(n.func.value, ast.Attribute) and n.func.value.attr == "unfilled")
                 or (isinstance(n.func.value, ast.Name) and n.func.value.id == "unfilled")):
        for d in n.args:
            if isinstance(d, ast.Dict):
                for k, v in zip(d.keys, d.values):
                    if isinstance(k, ast.Constant) and k.value == "reason":
                        gen += [(v.lineno, s) for s in strs(v)]
check("생성기의 빈 칸 사유 자리를 찾았다", len(gen) > 0, len(gen))
# 사유를 표에서 고르는 자리(`"reason": _why[r["code"]]`)의 표 값들
for n in ast.walk(mc):
    if isinstance(n, ast.Assign) and any(isinstance(x, ast.Name) and x.id == "_why" for x in n.targets) and isinstance(n.value, ast.Dict):
        gen += [(v.lineno, s) for v in n.value.values for s in strs(v)]
for ln, r in gen:
    code, by = classify(r)
    check("make_cases %d 행 사유 %r 가 표에 있다" % (ln, r[:30]), code != "unknown", r)

print("FAILS", len(FAILS), FAILS)
sys.exit(1 if FAILS else 0)
