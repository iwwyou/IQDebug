# -*- coding: utf-8 -*-
"""(B-2026-12-15-458, 검증 세션 요청) 엔진 칸 키 == 생성기 AST 글 대조 — interface 조회 자리마다.

1. 정규 렌더(solc AST → 글): 엔진 Analyzer/IrWalk.render(구현 세션 정규형, IRETURN_WHOLE_DESIGN 2.4)와 같은 글을 solc AST 에서 낸다.
   괄호는 IrWalk.operand·atom(같은 함수를 불러 씀), 이항·대입 양쪽 한 칸, 쉼표 뒤 빈칸 없음, 삼항 `c ? a : b`,
   리터럴 = 엔진 IR 글(단위 리터럴은 10 진 값, 리터럴만의 상수식은 접은 값, 16 진·지수·문자열은 소스 글), 호출 `f(a,b)`·이름 붙인 인자
   `f({b:x,a:2})`(소스 차례)·호출 옵션 `f{gas:g}(x)`, 형변환 `T(x)`(받는 쪽 형변환도 남는다 — 엔진 T13 recvcast), 단항·후위·delete·배열 리터럴·
   슬라이스·new. 다루지 못하는 마디는 `<?>`(대조가 다름으로 센다).
2. 자리 번호 k: 같은 글의 자리 번호 이름 자리(서로 다른 호출식) 가운데 차례, 1 부터. 차례 = 대상 문맥(소스 차례) → modifier 문맥(붙은 차례) →
   callee 문맥(부르는 차례), 깊이 우선 — 구현 세션이 알려 온 규칙. 같은 호출식이 여러 사슬로 닿아도 번호는 처음 닿은 하나다.
3. 대조: 엔진 자리 표(EngineSession.ireturn_sites)의 view 행마다 AST 기록(서명·사슬이 같은 것 하나)을 찾고
   - 자리 번호 이름 행: 엔진 키 == 생성기 `글#k`
   - 이름 있는 행: 엔진 키 == 생성기 AST 키(ast_conds.Walk._render_ireturn — 받는 쪽 주소 꼴 형변환을 벗김). 엔진 키에 `{σ}` 가 붙은 꼴(같은 글이
     서로 다른 서명)은 σ 를 뺀 글로 견주고 sig_split 으로 표시한다.
   결과 [{kind, engine, generator, same, why?}]. 목표는 다름 0."""
import re
from fractions import Fraction

from Analyzer.IrWalk import operand, atom, UNARY, PREC

_UNITS = {"wei": 1, "gwei": 10 ** 9, "ether": 10 ** 18, "seconds": 1, "minutes": 60, "hours": 3600, "days": 86400, "weeks": 604800,
          "finney": 10 ** 15, "szabo": 10 ** 12, "years": 31536000}


class Render:
    def __init__(self, ast):
        self.ast = ast

    def _text(self, n):
        try:
            st, ln, fi = (int(x) for x in n["src"].split(":"))
        except (KeyError, ValueError):
            return None
        rel = self.ast.src_file.get(fi)
        t = self.ast.texts.get(rel)
        return None if t is None else t[st:st + ln].decode("utf-8")

    # 리터럴만의 상수식 — 엔진 visitor 가 유리수로 접는 것과 같게(정수면 10 진)
    def _fold(self, n):
        t = n.get("nodeType")
        if t == "Literal":
            if n.get("kind") != "number":
                raise ValueError("not_number")
            v = str(n.get("value")).replace("_", "")
            x = Fraction(int(v, 16)) if v.lower().startswith("0x") else Fraction(v) if "e" not in v.lower() else \
                Fraction(v.lower().split("e")[0]) * Fraction(10) ** int(v.lower().split("e")[1])
            return x * _UNITS.get(n.get("subdenomination") or "wei", 1)
        if t == "TupleExpression" and len(n.get("components") or []) == 1 and not n.get("isInlineArray"):
            return self._fold(n["components"][0])
        if t == "UnaryOperation" and n.get("operator") == "-":
            return -self._fold(n["subExpression"])
        if t == "BinaryOperation":
            a, b, o = self._fold(n["leftExpression"]), self._fold(n["rightExpression"]), n.get("operator")
            if o == "+":
                return a + b
            if o == "-":
                return a - b
            if o == "*":
                return a * b
            if o == "/":
                return a / b
            if o == "%" and a.denominator == 1 and b.denominator == 1:
                return Fraction(int(a) % int(b))
            if o == "**" and b.denominator == 1:
                return a ** int(b)
            if o in ("<<", ">>") and a.denominator == 1 and b.denominator == 1:
                return Fraction(int(a) << int(b) if o == "<<" else int(a) >> int(b))
        raise ValueError("not_const")

    def _const(self, n):
        """리터럴만으로 된 상수식이면 엔진 글(정수 10 진 | 분수는 `<?>`), 아니면 None. 낱 리터럴은 접지 않는다(소스 글 그대로)."""
        if n.get("nodeType") in ("Literal", "Identifier"):
            return None
        ts = str((n.get("typeDescriptions") or {}).get("typeString") or "")
        if not (ts.startswith("int_const") or ts.startswith("rational_const")):
            return None
        try:
            v = self._fold(n)
        except (ValueError, ZeroDivisionError, KeyError, OverflowError):
            return None
        return str(v.numerator) if v.denominator == 1 else "<?>"

    def _type_text(self, t):
        if not isinstance(t, dict):
            return "<?>"
        k = t.get("nodeType")
        if k == "ElementaryTypeName":
            return str(t.get("name"))
        if k == "ArrayTypeName":
            ln = t.get("length")
            return "%s[%s]" % (self._type_text(t.get("baseType")), "" if ln is None else self.render(ln))
        if k == "UserDefinedTypeName":
            return str((t.get("pathNode") or {}).get("name") or t.get("name") or "<?>")
        return "<?>"

    def render(self, n):
        if not isinstance(n, dict):
            return "<?>"
        c = self._const(n)
        if c is not None:
            return c
        t = n.get("nodeType")
        if t == "Literal":
            if n.get("kind") == "number":
                sub = n.get("subdenomination")
                if sub:
                    try:
                        return str(int(self._fold(n)))
                    except (ValueError, TypeError):
                        return "<?>"
                return str(n.get("value"))
            if n.get("kind") == "bool":
                return str(n.get("value"))
            s = self._text(n)                                       # 문자열·hex 문자열 — 소스 글(따옴표 포함)
            return s if s is not None else "<?>"
        if t == "Identifier":
            return str(n.get("name"))
        if t == "ElementaryTypeNameExpression":
            tn = n.get("typeName")
            return str(tn.get("name")) if isinstance(tn, dict) else str(tn)
        if t == "MemberAccess":
            return "%s.%s" % (atom(self.render(n.get("expression"))), n.get("memberName"))
        if t == "IndexAccess":
            ix = n.get("indexExpression")
            return "%s[%s]" % (atom(self.render(n.get("baseExpression"))), "" if ix is None else self.render(ix))
        if t == "IndexRangeAccess":
            s, e = n.get("startExpression"), n.get("endExpression")
            return "%s[%s:%s]" % (atom(self.render(n.get("baseExpression"))), "" if s is None else self.render(s), "" if e is None else self.render(e))
        if t == "TupleExpression":
            cs = n.get("components") or []
            if n.get("isInlineArray"):
                return "[" + ",".join(self.render(x) for x in cs) + "]"
            if len(cs) == 1 and cs[0] is not None:
                return self.render(cs[0])                           # 괄호 — 필요한 곳에서 다시 씌운다
            return "(" + ",".join("" if x is None else self.render(x) for x in cs) + ")"
        if t == "FunctionCallOptions":
            return "%s{%s}" % (atom(self.render(n.get("expression"))),
                               ",".join("%s:%s" % (k, self.render(v)) for k, v in zip(n.get("names") or [], n.get("options") or [])))
        if t == "NewExpression":
            return "new " + self._type_text(n.get("typeName"))
        if t == "FunctionCall":
            e = n.get("expression") or {}
            args = n.get("arguments") or []
            names = n.get("names") or []
            if n.get("kind") == "typeConversion" and len(args) == 1:
                tn = re.sub(r"\s+", "", self._text(e) or "")      # 형변환 이름은 소스 글(uint256·address·payable·IT·A.B)
                return "%s(%s)" % (tn or "<?>", self.render(args[0]))
            if names:
                at = "{" + ",".join("%s:%s" % (k, self.render(a)) for k, a in zip(names, args)) + "}"
            else:
                at = ",".join(self.render(a) for a in args)
            return "%s(%s)" % (atom(self.render(e)), at)
        if t == "Conditional":
            c_, a_, f_ = self.render(n.get("condition")), self.render(n.get("trueExpression")), self.render(n.get("falseExpression"))
            return "%s ? %s : %s" % (operand(c_, "?", False), operand(a_, "?", True), operand(f_, ":", True))
        if t in ("BinaryOperation", "Assignment"):
            op = n.get("operator")
            l_ = n.get("leftExpression") if t == "BinaryOperation" else n.get("leftHandSide")
            r_ = n.get("rightExpression") if t == "BinaryOperation" else n.get("rightHandSide")
            if op not in PREC:
                return "<?>"
            return "%s %s %s" % (operand(self.render(l_), op, False), op, operand(self.render(r_), op, True))
        if t == "UnaryOperation":
            op = n.get("operator")
            x = self.render(n.get("subExpression"))
            if not n.get("prefix", True):
                return "%s%s" % (atom(x, UNARY), op)
            if op == "delete":
                return "delete %s" % atom(x, UNARY)
            return "%s%s" % (op, atom(x, UNARY + 1 if x[:1] == op[:1] else UNARY))
        return "<?>"


def _site_order_key(walk, rec):
    """대상 → modifier(붙은 차례) → callee(부르는 차례) 깊이 우선. 같은 문맥 안은 소스 자리(바이트) 차례.
    열쇠 = (사슬 경로, 문맥 안 종류 0 함수·1 modifier, modifier 차례, 바이트 자리). 사슬 경로 = 걸음마다 (부른 줄, 같은 줄 안 차례) — 짧은(바깥) 경로가 먼저라
    한 문맥의 자리·modifier 가 그 문맥의 callee 보다 앞선다. callee 문맥 안 modifier 의 붙은 차례는 보지 않는다(0)."""
    fn_name = walk.fn.get("name")
    mods = [(m.get("modifierName") or {}).get("name") for m in (walk.fn.get("modifiers") or [])]
    path = tuple((int(step[1] or 0), int(step[3] or 0)) for step in (rec.get("chain") or []))
    if rec.get("chain"):
        fn_name = rec["chain"][-1][4]
    ctxfn = (rec.get("site") or [None])[0]
    kind = 0 if ctxfn == fn_name else 1
    mi = mods.index(ctxfn) if (kind == 1 and not rec.get("chain") and ctxfn in mods) else 0
    st = int(str(rec["node"].get("src", "0:0:0")).split(":")[0])
    return (path, kind, mi, st)


def compare_site_keys(rows, walk):
    """rows = EngineSession.ireturn_sites(), walk = ast_conds.Walk. → [{kind, engine, generator, same, why?}]."""
    R = Render(walk.ast)
    recs_of = []
    for r in rows or []:
        if not r.get("key") or not r.get("view", True):
            continue
        site = r.get("site") or [None] * 4
        m, seen = [], set()
        for c in walk.iface_calls:
            if c.get("site") == site and c.get("chain") == r.get("chain") and id(c["node"]) not in seen:
                seen.add(id(c["node"]))
                m.append(c)
        recs_of.append((r, m))
    # 자리 번호: 자리 번호 이름 행의 AST 호출식을 글로 묶어 깊이 우선 차례로 번호
    glyph, first = {}, {}
    for r, m in recs_of:
        if r.get("site_named") and len(m) == 1:
            node = m[0]["node"]
            g = R.render(node)
            glyph[id(node)] = g
            k = _site_order_key(walk, m[0])
            first[id(node)] = min(first.get(id(node), k), k) if id(node) in first else k
    by_g = {}
    for nid, g in glyph.items():
        by_g.setdefault(g, []).append(nid)
    num = {}
    for g, ids in by_g.items():
        for i, nid in enumerate(sorted(ids, key=lambda x: first[x]), 1):
            num[nid] = "%s#%d" % (g, i)
    out = []
    for r, m in recs_of:
        ek = r["key"]
        if len(m) != 1:
            out.append({"kind": "site_named" if r.get("site_named") else "named", "engine": ek, "generator": None, "same": False,
                        "why": "ast_site_%s" % ("missing" if not m else "ambiguous")})
            continue
        c = m[0]
        if r.get("site_named"):
            gk = num.get(id(c["node"]))
            same = ek == gk
            out.append({"kind": "site_named", "engine": ek, "generator": gk, "same": same})
            continue
        gk = c.get("key")
        e2, why = ek, None
        if re.search(r"\.[A-Za-z_$][\w$]*\{[^}]*\}\(", ek):
            e2, why = re.sub(r"(\.[A-Za-z_$][\w$]*)\{[^}]*\}\(", r"\1(", ek, count=1), "sig_split"
        rec = {"kind": "named", "engine": ek, "generator": gk, "same": e2 == gk}
        if why:
            rec["why"] = why
        out.append(rec)
    return out
