# -*- coding: utf-8 -*-
"""생성자 외부 의존 정적 집계 (2026-12-13 사용자 결정 — 보수적 비교·준비 요구량 B.1 "생성자 외부 의존", LOG_impl I-75).

트랜잭션 기반 도구는 대상 계약을 배포해야 하고, 배포는 생성자가 끝까지 돌아야 한다. 생성자가 다른 계약을 부르면 그 계약(코드·상태)을
먼저 놓아야 한다 — 이것이 도구의 준비 비용이다. 이 스크립트는 solc AST 만으로(엔진·forge 없이) 함수마다 "배포 때 도는 코드" 의 외부 의존을 센다.

배포 대상(baseline 하네스 case_v2.harness_for 와 같게)
  - 일반 계약의 public/external 함수: 그 계약 자체.
  - internal/private 함수 또는 abstract 계약: 하네스 `__H is C` — 생성자 폐포는 C 의 것과 같다(하네스 생성자는 인자를 넘기기만 한다).
  - library: 생성자가 없다(의존 0, `deploy = "library"`). interface 는 배포 대상이 아니다.

생성자 폐포(실제 배포 순서): C 의 선형화(linearizedBaseContracts)를 가장 기반부터 —
  (1) 그 계약의 상태변수 초기식(constant 제외 — immutable 초기식 포함), (2) 상속 지정자 `B(args)` 의 인자식,
  (3) 생성자의 modifier(일반 modifier 본문 · 기반 생성자 인자식), (4) 생성자 본문.
  여기서 닿는 내부 호출(이름·`super`·기반 이름·using-for·라이브러리 internal)과 public/external 라이브러리 함수(DELEGATECALL)는
  본문을 따라 들어가고(파라미터는 호출 지점 인자로 치환), `new X(…)` 는 X 의 생성 폐포를 따라 들어간다(재귀, 같은 함수 재진입 금지).
  가상 함수는 C 의 선형화로 푼다.

세는 것 — 외부 의존 지점(site) 종류 `kind`
  - `msg_sender`   : 수신자가 msg.sender(·tx.origin) — 팩토리 꼴 `IFactory(msg.sender).args()`.
  - `arg_or_state` : 수신자가 생성자 인자 또는 상태변수(값이 인자·상태에서 옴) — `IERC20(token).decimals()`.
  - `computed`     : 수신자가 계산된 주소 — 함수 호출 결과(pairFor·CREATE2 계산·다른 호출의 반환값).
  - `constant_addr`: 수신자가 주소 리터럴·constant.
  - `self`         : `this.f()` — 배포 중에는 대상 주소에 코드가 아직 없다.
  - `other`        : 위로 못 푼 수신자(지역 변수 초기식 없음 등).
  - `lowlevel`     : 주소의 `.call/.staticcall/.delegatecall/.send/.transfer`.
  - `new_contract` : `new X(…)` — 다른 계약 생성(그 생성자 안의 의존은 따로 센다, via 에 `new X`).
  - `yul_call`     : 인라인 어셈블리 call·staticcall·delegatecall·callcode·create·create2.
  정보만(의존 수 `deps` 에 넣지 않음): `library_link` — public/external 라이브러리 함수 호출(링크·배포가 필요, 하네스가 자동으로 한다).
  지점마다 `in_try`(try 안의 외부 호출 — 실패해도 진행할 수 있음), `in_branch`(if·삼항·`&&`/`||` 오른쪽 안), `result_used`(저수준 호출 결과를 씀),
  `via`(생성자 폐포 안 경로)를 남긴다. 실패 시 배포가 되돌려지는지는 실행 사실(baseline ctor_revert)과 대조한다.

사용(저장소 루트에서, 엔진 실행 없음 — solc AST):
  PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe evaluation/Dataset/ctor_deps.py \
      [--defs evaluation/Dataset/pilot_defs.txt] --out evaluation/reviews/evidence/ctor_deps_pilot.json
출력: JSON {"summary", "functions": [{definition_id, target, contract, name, sig, visibility, contract_kind, abstract, deploy,
        deploy_contract, deps, kinds{kind: n}, library_link, sites[{kind, text, where, via, in_try, in_branch, result_used?}]}]}
      와 같은 이름의 .csv(함수별 한 행, 종류별 개수 칸).
"""
import argparse, collections, csv, json, os, pathlib, sys, time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

VERSION = "ctor-deps-2"   # 2: 지점마다 수신자 뿌리 root, 함수마다 receivers·receivers_list·new_contracts (baseline B-103 형식 요구)
KINDS = ("msg_sender", "arg_or_state", "computed", "constant_addr", "self", "other", "lowlevel", "new_contract", "yul_call")
LOWLEVEL = ("call", "staticcall", "delegatecall", "send", "transfer")
YUL_CALLS = ("call", "staticcall", "delegatecall", "callcode", "create", "create2")


def _ts(n):
    return ((n or {}).get("typeDescriptions") or {}).get("typeString") or ""


class CtorDeps:
    def __init__(self, ast):
        self.ast = ast

    def _decl(self, n):
        return self.ast.nodes.get((n or {}).get("referencedDeclaration"))

    def _owner(self, n):
        p = self.ast.parent.get(n["id"])
        while p is not None and p.get("nodeType") != "ContractDefinition":
            p = self.ast.parent.get(p["id"])
        return p

    def _ctor(self, cdef):
        return next((x for x in cdef.get("nodes", []) if x.get("nodeType") == "FunctionDefinition" and x.get("kind") == "constructor"), None)

    def _resolve_virtual(self, fd):
        """가상 함수 → 배포 계약 선형화에서 같은 이름·같은 시그니처의 가장 파생된 구현."""
        if fd is None or fd.get("nodeType") != "FunctionDefinition" or self._lin is None:
            return fd
        sel = fd.get("functionSelector")
        for cid in self._lin:
            c = self.ast.nodes.get(cid) or {}
            for x in c.get("nodes", []):
                if x.get("nodeType") == "FunctionDefinition" and x.get("name") == fd.get("name") and x.get("implemented") \
                        and (x.get("functionSelector") == sel if sel else
                             [_ts(p) for p in x["parameters"]["parameters"]] == [_ts(p) for p in fd["parameters"]["parameters"]]):
                    return x
        return fd

    # ── 계약 하나의 생성 폐포 ──────────────────────────────────────────────
    def contract(self, cdef):
        self.sites, self.lib_links, self._stack = [], [], []
        self._seen_sites = set()
        self._lin = list(cdef.get("linearizedBaseContracts") or [cdef["id"]])
        self._assigned_from = {}
        for cid in self._lin:
            cf = self._ctor(self.ast.nodes.get(cid) or {})
            if cf is None:
                continue
            ps = {p["id"]: p["name"] for p in cf["parameters"]["parameters"]}
            stack = [cf.get("body")]
            while stack:
                x = stack.pop()
                if isinstance(x, list):
                    stack.extend(x)
                elif isinstance(x, dict):
                    if x.get("nodeType") == "Assignment":
                        l, r = x.get("leftHandSide") or {}, x.get("rightHandSide") or {}
                        while r.get("nodeType") == "FunctionCall" and r.get("kind") == "typeConversion" and r.get("arguments"):
                            r = r["arguments"][0]
                        if r.get("nodeType") == "Identifier" and r.get("referencedDeclaration") in ps:
                            self._assigned_from.setdefault(l.get("referencedDeclaration"), ps[r["referencedDeclaration"]])
                    stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
        self._construct(cdef, {}, ["ctor " + cdef["name"]], None)
        return self.sites, self.lib_links

    def _construct(self, cdef, ctor_subst, via, new_site):
        """cdef 의 생성: 선형화 기반부터 상태변수 초기식 → 상속 지정자 인자 → 생성자(modifier·본문). ctor_subst = 가장 파생 생성자의 인자 치환."""
        if ("C", cdef["id"]) in self._stack:
            return
        self._stack.append(("C", cdef["id"]))
        lin = list(cdef.get("linearizedBaseContracts") or [cdef["id"]])
        saved = self._lin
        self._lin = lin
        # 기반 생성자 인자: 상속 지정자 B(args)·생성자 modifier 자리 B(args) — 인자식은 그 지정이 있는 계약 문맥(파생 생성자 파라미터 치환)
        base_args = {}
        for cid in lin:
            c = self.ast.nodes.get(cid) or {}
            sub = ctor_subst if cid == cdef["id"] else None
            for spec in c.get("baseContracts", []):
                if spec.get("arguments"):
                    base_args.setdefault((spec.get("baseName") or {}).get("referencedDeclaration"), (spec["arguments"], cid))
            cf = self._ctor(c)
            for m in (cf or {}).get("modifiers") or []:
                d = self._decl(m.get("modifierName"))
                if d is not None and d.get("nodeType") == "ContractDefinition" and m.get("arguments") is not None:
                    base_args.setdefault(d["id"], (m["arguments"], cid))
        # 계약마다 생성자 치환(파라미터 id → (인자식, 그 식의 치환)) — 가장 파생 생성자는 ctor_subst, 기반은 base_args 로
        subst_of = {cdef["id"]: ctor_subst}
        for cid in lin:                       # 파생 → 기반 순(인자식은 더 파생된 계약 생성자 치환으로 푼다)
            c = self.ast.nodes.get(cid) or {}
            cf = self._ctor(c)
            if cid == cdef["id"] or cf is None:
                continue
            ent = base_args.get(cid)
            if ent is None:
                subst_of[cid] = {}
                continue
            args, where_cid = ent
            outer = subst_of.get(where_cid, {})
            subst_of[cid] = {p["id"]: (a, outer) for p, a in zip(cf["parameters"]["parameters"], args)}
        for cid in reversed(lin):              # 실행 순서: 기반부터
            c = self.ast.nodes.get(cid) or {}
            sv = via + ([c.get("name")] if cid != cdef["id"] else [])
            for x in c.get("nodes", []):
                if x.get("nodeType") == "VariableDeclaration" and x.get("stateVariable") and not x.get("constant") and x.get("value"):
                    self._walk(x["value"], {}, sv + ["init " + x.get("name", "?")], False, False)
            if cid in base_args:
                args, where_cid = base_args[cid]
                for a in args:
                    self._walk(a, subst_of.get(where_cid, {}), sv + ["base args " + c.get("name", "?")], False, False)
            cf = self._ctor(c)
            if cf is not None:
                self._fn(cf, subst_of.get(cid, {}), sv + ["constructor"] if cid != cdef["id"] else sv)
        self._lin = saved
        self._stack.pop()

    def _fn(self, fd, subst, via):
        key = ("F", fd["id"])
        if key in self._stack:
            return
        self._stack.append(key)
        for mi in fd.get("modifiers") or []:
            md = self._decl(mi.get("modifierName"))
            if md is None or md.get("nodeType") != "ModifierDefinition":
                continue                                    # 기반 생성자 인자는 _construct 가 따로 걷는다
            md = self._resolve_modifier(md)
            ms = {p["id"]: (a, subst) for p, a in zip((md.get("parameters") or {}).get("parameters", []), mi.get("arguments") or [])}
            for a in mi.get("arguments") or []:
                self._walk(a, subst, via, False, False)
            self._walk(md.get("body"), ms, via + ["modifier " + md.get("name", "?")], False, False)
        self._walk(fd.get("body"), subst, via, False, False)
        self._stack.pop()

    def _resolve_modifier(self, md):
        for cid in self._lin or []:
            c = self.ast.nodes.get(cid) or {}
            for x in c.get("nodes", []):
                if x.get("nodeType") == "ModifierDefinition" and x.get("name") == md.get("name") and x.get("body"):
                    return x
        return md

    # ── 식·문장 걷기 ───────────────────────────────────────────────────────
    def _walk(self, n, subst, via, in_try, in_branch):
        if isinstance(n, list):
            for x in n:
                self._walk(x, subst, via, in_try, in_branch)
            return
        if not isinstance(n, dict):
            return
        t = n.get("nodeType")
        if t == "TryStatement":
            self._walk(n.get("externalCall"), subst, via, True, in_branch)
            for c in n.get("clauses") or []:
                self._walk(c.get("block"), subst, via, in_try, True)
            return
        if t == "IfStatement":
            self._walk(n.get("condition"), subst, via, in_try, in_branch)
            self._walk(n.get("trueBody"), subst, via, in_try, True)
            self._walk(n.get("falseBody"), subst, via, in_try, True)
            return
        if t == "Conditional":
            self._walk(n.get("condition"), subst, via, in_try, in_branch)
            self._walk(n.get("trueExpression"), subst, via, in_try, True)
            self._walk(n.get("falseExpression"), subst, via, in_try, True)
            return
        if t == "BinaryOperation" and n.get("operator") in ("&&", "||"):
            self._walk(n.get("leftExpression"), subst, via, in_try, in_branch)
            self._walk(n.get("rightExpression"), subst, via, in_try, True)
            return
        if t == "InlineAssembly":
            self._yul(n, via, in_try, in_branch)
            return
        if t == "FunctionCall":
            self._call(n, subst, via, in_try, in_branch)
            return                                          # _call 이 인자·하위식을 걷는다
        for k, v in n.items():
            if k in ("typeDescriptions", "src", "id", "nodeType"):
                continue
            if isinstance(v, (dict, list)):
                self._walk(v, subst, via, in_try, in_branch)

    def _site(self, kind, n, via, in_try, in_branch, **extra):
        w = self.ast.where(n)
        key = (kind, w["src"], extra.get("root"))
        if key in self._seen_sites:
            return
        self._seen_sites.add(key)
        from ast_conds import _raw
        txt = _raw(n)
        if txt.startswith("?"):
            e = n.get("expression") or {}
            txt = _raw((e.get("expression") or {}) if e.get("nodeType") == "FunctionCallOptions" else e) + "(…)"
        self.sites.append({"kind": kind, "text": txt[:160], "where": w, "via": list(via), "in_try": in_try,
                           "in_branch": in_branch, **extra})

    def _call(self, n, subst, via, in_try, in_branch):
        e = n.get("expression") or {}
        opts = None
        if e.get("nodeType") == "FunctionCallOptions":
            opts, e = e, e.get("expression") or {}
            for o in opts.get("options") or []:
                self._walk(o, subst, via, in_try, in_branch)
        args = n.get("arguments") or []
        for a in args:
            self._walk(a, subst, via, in_try, in_branch)
        if n.get("kind") == "typeConversion" or n.get("kind") == "structConstructorCall":
            return
        et = e.get("nodeType")
        if et == "NewExpression":
            tn = e.get("typeName") or {}
            d = self.ast.nodes.get(((tn.get("pathNode") or {}).get("referencedDeclaration")) or tn.get("referencedDeclaration"))
            if d is not None and d.get("nodeType") == "ContractDefinition":
                self._site("new_contract", n, via, in_try, in_branch, contract=d.get("name"))
                cf = self._ctor(d)
                sub = {p["id"]: (a, subst) for p, a in zip(cf["parameters"]["parameters"], args)} if cf else {}
                self._construct(d, sub, via + ["new " + d.get("name", "?")], n)
            return
        if et == "Identifier":
            d = self._decl(e)
            if d is not None and d.get("nodeType") == "FunctionDefinition":
                self._internal(self._resolve_virtual(d), args, subst, via)
            return
        if et != "MemberAccess":
            self._walk(e, subst, via, in_try, in_branch)
            return
        base = e.get("expression") or {}
        m = e.get("memberName")
        bt = _ts(base)
        d = self._decl(e)
        # 저수준 호출(주소)
        if bt.startswith("address") and m in LOWLEVEL:
            par = self.ast.parent.get(n["id"])
            used = (par or {}).get("nodeType") != "ExpressionStatement"
            _k, root = self._recv(base, subst, 0)
            self._site("lowlevel", n, via, in_try, in_branch, result_used=used, member=m, root=root, root_kind=_k)
            self._walk(base, subst, via, in_try, in_branch)
            return
        # 내부 호출: super.f · B.f(기반 이름) · using-for/라이브러리
        if base.get("nodeType") == "Identifier" and base.get("name") == "super" and d is not None:
            self._internal(self._super(d), args, subst, via)
            return
        if d is not None and d.get("nodeType") == "FunctionDefinition":
            owner = self._owner(d) or {}
            if owner.get("contractKind") == "library":
                bound = bt.startswith("type(library ") is False      # using-for: 첫 인자 = base
                cargs = ([base] + list(args)) if bound else list(args)
                if not bound:
                    pass
                else:
                    self._walk(base, subst, via, in_try, in_branch)
                if d.get("visibility") in ("public", "external"):
                    w = self.ast.where(n)
                    self.lib_links.append({"text": "%s.%s" % (owner.get("name"), d.get("name")), "where": w, "via": list(via)})
                self._internal(d, cargs, subst, via + ["lib " + owner.get("name", "?")])
                return
            if bt.startswith("type(contract ") or bt.startswith("type(abstract contract "):
                self._internal(d, args, subst, via)                   # 기반 이름 호출 B.f() — 내부
                return
        if bt.startswith("contract ") or (d is not None and d.get("nodeType") in ("FunctionDefinition", "VariableDeclaration")
                                          and (self._owner(d) or {}).get("contractKind") in ("contract", "interface")
                                          and not bt.startswith("type(")):
            if base.get("nodeType") == "Identifier" and base.get("name") == "this":
                self._site("self", n, via, in_try, in_branch, root="this")
                return
            kind, root = self._recv(base, subst, 0)
            self._site(kind, n, via, in_try, in_branch, root=root)
            self._walk(base, subst, via, in_try, in_branch)
            return
        self._walk(base, subst, via, in_try, in_branch)

    def _super(self, d):
        """super.f → 선형화에서 d 가 속한 계약 다음부터 같은 이름 구현."""
        owner = self._owner(d) or {}
        lin = self._lin or []
        try:
            i = lin.index(owner.get("id"))
        except ValueError:
            return d
        for cid in lin[i:]:
            c = self.ast.nodes.get(cid) or {}
            for x in c.get("nodes", []):
                if x.get("nodeType") == "FunctionDefinition" and x.get("name") == d.get("name") and x.get("implemented"):
                    return x
        return d

    def _internal(self, fd, args, subst, via):
        if fd is None or fd.get("nodeType") != "FunctionDefinition" or not fd.get("body"):
            return
        sub = {p["id"]: (a, subst) for p, a in zip(fd["parameters"]["parameters"], args)}
        self._fn(fd, sub, via + [fd.get("name") or fd.get("kind")])

    def _recv(self, x, subst, depth):
        """외부 호출 수신자(주소) 식 → (kind, root). root = 구성해야 하는 의존의 이름:
        배포 계약 생성자 파라미터 `param:<이름>` · 상태변수 `state:<이름>`(생성자 폐포에서 파라미터를 대입받으면 `state:<이름><-param:<p>`) ·
        `msg.sender` · 계산식 원문 `computed:<식>` · 리터럴·constant `const:<값/이름>` · `this` · 못 푼 것 `other:<식>`."""
        from ast_conds import _raw
        if depth > 12 or not isinstance(x, dict):
            return "other", "other:?"
        t = x.get("nodeType")
        if t == "FunctionCall":
            if x.get("kind") == "typeConversion" and x.get("arguments"):
                return self._recv(x["arguments"][0], subst, depth + 1)
            return "computed", "computed:" + _raw(x)[:120]
        if t == "TupleExpression" and len(x.get("components") or []) == 1:
            return self._recv(x["components"][0], subst, depth + 1)
        if t == "MemberAccess":
            b = x.get("expression") or {}
            if b.get("nodeType") == "Identifier" and b.get("name") in ("msg", "tx") and x.get("memberName") in ("sender", "origin"):
                return "msg_sender", "msg.sender" if x.get("memberName") == "sender" else "tx.origin"
            k, r = self._recv(b, subst, depth + 1)
            return self._container_kind(k), r + "." + str(x.get("memberName"))
        if t == "IndexAccess":
            k, r = self._recv(x.get("baseExpression"), subst, depth + 1)
            return self._container_kind(k), r + "[" + _raw(x.get("indexExpression"))[:40] + "]"
        if t == "Literal":
            return "constant_addr", "const:" + str(x.get("value"))
        if t == "Identifier":
            if x.get("name") == "this":
                return "self", "this"
            d = self._decl(x)
            if d is None or d.get("nodeType") != "VariableDeclaration":
                return "other", "other:" + _raw(x)
            if d["id"] in subst:
                a, s = subst[d["id"]]
                return self._recv(a, s, depth + 1)
            if d.get("constant"):
                return "constant_addr", "const:" + d["name"]
            if d.get("stateVariable"):
                src = self._assigned_from.get(d["id"])
                return "arg_or_state", "state:" + d["name"] + ("<-param:" + src if src else "")
            par = self.ast.parent.get(d["id"]) or {}
            if par.get("nodeType") == "ParameterList":
                return "arg_or_state", "param:" + d["name"]        # 치환 없는 파라미터 = 가장 바깥(배포 계약) 생성자 인자
            if par.get("nodeType") == "VariableDeclarationStatement" and par.get("initialValue") is not None:
                iv = par["initialValue"]
                if iv.get("nodeType") == "TupleExpression" or len(par.get("declarations") or []) > 1:
                    return "computed", "computed:" + _raw(iv)[:120]
                return self._recv(iv, subst, depth + 1)
            return "other", "other:" + d["name"]
        return "other", "other:" + _raw(x)[:80]

    @staticmethod
    def _container_kind(k):
        return k if k in ("arg_or_state", "msg_sender", "computed", "other") else ("arg_or_state" if k == "constant_addr" else k)

    def _yul(self, n, via, in_try, in_branch):
        stack = [n.get("AST")]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack.extend(x)
            elif isinstance(x, dict):
                if x.get("nodeType") == "YulFunctionCall" and (x.get("functionName") or {}).get("name") in YUL_CALLS:
                    self._site("yul_call", n, via + ["yul " + x["functionName"]["name"]], in_try, in_branch, root="yul:" + self.ast.where(n)["src"])
                stack.extend(v for v in x.values() if isinstance(v, (dict, list)))


def deploy_of(f, cdef):
    """하네스가 배포하는 것(case_v2.harness_for 와 같은 분기)."""
    kind = f.get("contract_kind") or (cdef or {}).get("contractKind")
    if kind == "library":
        return "library"
    if kind == "interface":
        return "interface"
    abstract = (cdef or {}).get("abstract", False) or not (cdef or {}).get("fullyImplemented", True)
    if f.get("visibility") in ("internal", "private") or abstract:
        return "harness_subcontract"
    return "contract"


def main():
    import f0_measure as F, gen_cases as G
    ap = argparse.ArgumentParser()
    ap.add_argument("--defs")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    defs = None
    if a.defs:
        defs = {x.strip() for x in pathlib.Path(a.defs).read_text(encoding="utf-8").splitlines() if x.strip()}
    man_all = json.loads((F.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
    rows, t0, n_targets, comp_fail = [], time.perf_counter(), 0, []
    for r in F.selected_files():
        fs = [f for f in r["functions"] if f["selected"] and (defs is None or f["definition_id"] in defs)]
        if not fs:
            continue
        n_targets += 1
        man = man_all.get(r["target"])
        ast, rel_of = G._ast_for(r["target"], man)
        if ast is None:
            comp_fail.append(r["target"])
            for f in fs:
                rows.append({"definition_id": f["definition_id"], "target": r["target"], "status": "compile_failed"})
            continue
        cd = CtorDeps(ast)
        cache = {}
        for f in fs:
            parts = f["definition_id"].split("|")
            rel = rel_of.get(parts[-3])
            cdef = next((c for c in ast.contracts.get(f["contract"], []) if ast.src_file.get(int(c["src"].split(":")[-1])) == rel),
                        (ast.contracts.get(f["contract"]) or [None])[0])
            dep = deploy_of(f, cdef)
            row = {"definition_id": f["definition_id"], "target": r["target"], "contract": f["contract"], "name": f["name"],
                   "sig": f["sig"], "visibility": f["visibility"], "contract_kind": f.get("contract_kind"),
                   "abstract": bool(f.get("abstract")), "tier": f.get("tier"), "deploy": dep,
                   "deploy_contract": None, "status": "ok"}
            sites, links = [], []
            if dep in ("contract", "harness_subcontract") and cdef is not None:
                row["deploy_contract"] = cdef["name"]
                if cdef["id"] not in cache:
                    cache[cdef["id"]] = cd.contract(cdef)
                sites, links = cache[cdef["id"]]
            elif cdef is None:
                row["status"] = "contract_not_found"
            ks = collections.Counter(s["kind"] for s in sites)
            recv = collections.OrderedDict()
            for s in sites:
                if s["kind"] in ("new_contract",):
                    continue
                e = recv.setdefault(s.get("root") or "?", {"root": s.get("root") or "?", "kind": s.get("root_kind") or s["kind"], "sites": 0,
                                                            "call_kinds": []})
                e["sites"] += 1
                if s["kind"] not in e["call_kinds"]:
                    e["call_kinds"].append(s["kind"])
            newc = collections.Counter(s.get("contract") for s in sites if s["kind"] == "new_contract")
            row.update({"deps": len(sites), "receivers": len(recv), "kinds": {k: ks[k] for k in KINDS if ks[k]},
                        "receivers_list": list(recv.values()), "new_contracts": dict(newc),
                        "library_link": len(links), "in_try_sites": sum(1 for s in sites if s["in_try"]),
                        "in_branch_sites": sum(1 for s in sites if s["in_branch"]),
                        "sites": sites, "library_links": links})
            rows.append(row)
    ok = [x for x in rows if x.get("status") == "ok"]
    import hashlib, storage_paths as SP
    msha = hashlib.sha256((F.NORM / "manifest.json").read_bytes()).hexdigest()
    solcs = dict(collections.Counter(r.get("solc") for r in F.selected_files()
                                     if any(f["selected"] and (defs is None or f["definition_id"] in defs) for f in r["functions"])))
    summ = {"version": VERSION, "script_sha256": hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
            "norm_sources_manifest_sha256": msha, "solc": solcs, "solc_dir": str(SP.SOLC_DIR),
            "scope": a.defs or "all", "targets": n_targets, "functions": len(rows),
            "compile_failed_targets": comp_fail, "status": dict(collections.Counter(x.get("status") for x in rows)),
            "deploy": dict(collections.Counter(x.get("deploy") for x in ok)),
            "functions_with_deps": sum(1 for x in ok if x["deps"]),
            "functions_with_receivers": sum(1 for x in ok if x["receivers"]),
            "receivers_total": sum(x["receivers"] for x in ok),
            "functions_with_new_contract": sum(1 for x in ok if x["new_contracts"]),
            "functions_by_kind": {k: sum(1 for x in ok if x["kinds"].get(k)) for k in KINDS},
            "sites_by_kind": {k: sum(x["kinds"].get(k, 0) for x in ok) for k in KINDS},
            "functions_with_library_link": sum(1 for x in ok if x["library_link"]),
            "deploy_contracts_with_deps": len({(x["target"], x["deploy_contract"]) for x in ok if x["deps"]}),
            "sec": round(time.perf_counter() - t0, 1)}
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"summary": summ, "functions": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(out.with_suffix(".csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["definition_id", "contract", "name", "sig", "deploy", "deploy_contract", "status", "deps", "receivers", *KINDS,
                    "new_contracts", "library_link", "in_try_sites", "in_branch_sites", "receiver_roots"])
        for x in rows:
            k = x.get("kinds") or {}
            w.writerow([x["definition_id"], x.get("contract"), x.get("name"), x.get("sig"), x.get("deploy"), x.get("deploy_contract"),
                        x.get("status"), x.get("deps"), x.get("receivers"), *[k.get(kk, 0) for kk in KINDS],
                        " ; ".join("%s×%d" % kv for kv in (x.get("new_contracts") or {}).items()), x.get("library_link"),
                        x.get("in_try_sites"), x.get("in_branch_sites"),
                        " ; ".join(r["root"] for r in x.get("receivers_list") or [])])
    print(json.dumps(summ, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
