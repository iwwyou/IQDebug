# -*- coding: utf-8 -*-
"""엔진이 계약 자신의 주소에 쓰는 번호(KNOWN_ISSUES I46). 고치기 전 엔진과 v14·v16 은 1, v18 부터는 주소 모양의 상수다(사용자 결정, B-2026-12-15-144).
번호는 기록 폴더의 meta 에 적힌 엔진 지문으로 정한다(self_ids.json). 모르는 지문이면 멈춘다. 폴더 이름은 보지 않는다.
(baseline B-2026-12-15-522, 검증 부탁) engine_api.py 는 엔진 지문 밖이지만 이 번호를 바꾸지 않는다 — 번호는 Domain/AddressSet.py 의 THIS_ADDRESS(지문 안)이고
engine_api 는 그것을 불러 쓰기만 한다(w24 engine_api 1020 행 `from Domain.AddressSet import THIS_ADDRESS`). 그래서 지문만으로 고른다."""
import json, pathlib, re

IDS = {k: int(str(v), 0) for k, v in json.loads(pathlib.Path(__file__).with_name("self_ids.json").read_text(encoding="utf-8")).items()}


class Own(int):
    """계약 자신의 실제 주소 + 엔진이 그것을 적는 번호."""
    def __new__(cls, addr, sid=1):
        x = super().__new__(cls, addr)
        x.sid = sid
        return x


def fingerprint(d):
    d = pathlib.Path(d)
    for m in (d / "meta.json", d.parent / "meta.json", d.parent.parent / "meta.json"):      # pre/c01 과 pre/trial/A
        if m.exists():
            j = json.loads(m.read_text(encoding="utf-8"))
            return j.get("engine_fingerprint") or j["start"]["fingerprint"]
    raise SystemExit("기록의 meta 가 없어 엔진을 모른다: %s" % d)


def of(d, ids=None):
    fp = fingerprint(d)[:12]
    if fp not in (ids or IDS):
        raise SystemExit("자기 주소의 번호를 모르는 엔진이다(self_ids.json 에 더한다): " + fp)
    return (ids or IDS)[fp]


def seen(rec, sid, every=None):
    """기록에서 번호를 다시 본다: 입력 칸 `m[address(this)]` 이 있는 함수에서 m 의 열쇠에 sid 가 있으면 True, 다른 엔진의 번호만 있으면 False, 알 수 없으면 None."""
    out = None
    for s in (rec.get("inputs") or {}).get("slots") or []:
        m = re.fullmatch(r"(\w+)\[address\(this\)\].*", s["key"])
        if not m or not s.get("given"):
            continue
        keys = {i for v in rec["exit"]["vars"] if v["name"] == m.group(1) for p, _ in v["cells"] if p and "k" in p[0] and not p[0].get("sym") for i in (p[0].get("at") or {}).get("addr") or []}
        if sid in keys:
            out = True
        elif keys & (set(every or IDS.values()) - {sid}):
            return False
    return out


SETS = re.compile(r"(AddressSet|address)\(\{(\d+(?:, \d+)*)\}\)")


def norm(x, sid):
    """기록의 자기 주소 번호를 1 로 맞춘다(앞뒤 비교용). 뒤의 번호는 하나뿐인 수라 되돌려도 다른 값과 섞이지 않는다. 앞의 1 을 바꾸지 않는 까닭: 앞에서는 상수 0x1 도 1 이다.
    한 사전에서 두 열쇠가 같아지면(자기 주소의 칸과 0x1 의 칸) 뒤의 것에 «겹침» 을 붙여 남긴다 — 비교에서 새 항목으로 드러난다."""
    if sid == 1:
        return x
    pat = re.compile(r"(?<![0-9A-Za-z])(?:%d|0x0*%x)(?![0-9A-Za-z])" % (sid, sid), re.I)
    order = lambda m: "%s({%s})" % (m.group(1), ", ".join(map(str, sorted(set(map(int, m.group(2).split(", ")))))))

    def s(t):
        return SETS.sub(order, pat.sub("1", t)) if pat.search(t) else t

    def f(v):
        if isinstance(v, str):
            return s(v)
        if isinstance(v, bool) or v is None or isinstance(v, float):
            return v
        if isinstance(v, int):
            return 1 if v == sid else v
        if isinstance(v, list):
            return [f(y) for y in v]
        out = {}
        for k, y in v.items():
            q = s(k) if isinstance(k, str) else k
            while q in out or q != k and q in v:
                q += "«겹침»"
            out[q] = sorted({1 if i == sid else i for i in y}) if k == "addr" and isinstance(y, list) and all(type(i) is int for i in y) else f(y)
        return out
    return f(x)
