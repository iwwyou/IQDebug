"""(2026-12-02) 진입 시점 동등 키 — mapping 키 식 안의 **내부 함수 호출**을 진입 시점 식으로 바꿀 수 있는지(`userInfo[_msgSender()]` →
`userInfo[msg.sender]`). `evaluation/INPUT_KEY_MODEL_DESIGN.md` §3.6, `evaluation/DECISIONS.md` A.

규칙(사용자 승인 2026-12-02, 외부 검토 의견 반영): 호출을 진입 시점 식으로 바꾸는 것은 아래가 **모두** 맞을 때만이다.
  1. 내부 호출이다 — 이름만 있는 호출(상속·override 는 타깃 컨트랙트 기준으로 해석). `this.f()`·외부 호출은 호출 문맥(msg.sender 등)이
     바뀌므로 대상이 아니고, `this.f()` 를 거쳐 들어간 함수 안의 호출도 바꾸지 않는다.
  2. 호출 대상이 하나로 정해진다(인자 개수로 거른 오버로드가 하나).
  3. 그 함수 본문이 `return E;` **한 문장**이다 — 분기·지역변수·다른 문장·modifier 가 없다. (ERC-2771 `_msgSender()` 처럼 분기·어셈블리가
     있으면 자동으로 빠진다. 지역변수를 거치는 래퍼도 이번 판에서는 뺀다.)
     (2026-12-10 사용자 승인, DECISIONS 27-18) 앞에 `require`/`assert` 가드만 있는 것도 받는다(`guarded_return_expr` — OZ `ERC721.balanceOf`).
  4. E 를 호출 인자로 번역한 식이 진입 시점 식이다 — 파라미터·상태변수·`msg`/`block`/`tx`·리터럴·형변환과 그 접근식(엔진 `_entry_index_ok`).
바꾼 식은 슬롯의 `entryKey` 로만 싣는다 — 원래 슬롯 키·해석 의미론은 그대로다. 입력은 이미 기존 키 특수화(`match_slot`)와 규칙 B 로 받아진다.
의존 분석(IndexDeps — "무엇이 키에 영향을 주는가", 과대 근사 허용)과 목적이 다르다: 이것은 "항상 같은 값인가" 이고, 확인하지 못하면 바꾸지 않는다.
"""
from __future__ import annotations


def guarded_return_expr(f):
    """(2026-12-10, KEY_REWRITE_DESIGN §1 — 27-11 의 직선 본문 조건) 본문이 `require`/`assert` 조건 노드들 뒤 `return E;` 한 문장이면 E.
    가드는 값을 바꾸지 않는다 — 가드가 거짓이면 그 접근에 닿지 않을 뿐이다. 그 밖의 분기·루프·문장·modifier 가 있으면 None."""
    if f is None or getattr(f, "graph", None) is None:
        return None
    if getattr(f, "modifier_invocations", None):
        return None
    found = None
    for n in f.graph.nodes():
        if getattr(n, "condition_expr", None) is not None:
            if getattr(n, "condition_node_type", None) not in ("require", "assert"):
                return None                 # 분기·루프
            continue
        for st in getattr(n, "statements", []) or []:
            if found is not None:
                return None                 # 두 문장 이상
            if getattr(st, "statement_type", None) != "return" or getattr(st, "return_expr", None) is None:
                return None
            found = st.return_expr
    return found


def single_return_expr(f):
    """함수 본문이 `return E;` 한 문장이면 E(IR Expression), 아니면 None."""
    if f is None or getattr(f, "graph", None) is None:
        return None
    if getattr(f, "modifier_invocations", None):
        return None
    found = None
    for n in f.graph.nodes():
        if getattr(n, "condition_expr", None) is not None:
            return None                     # 분기·루프
        for st in getattr(n, "statements", []) or []:
            if found is not None:
                return None                 # 두 문장 이상
            if getattr(st, "statement_type", None) != "return" or getattr(st, "return_expr", None) is None:
                return None
            found = st.return_expr
    return found
