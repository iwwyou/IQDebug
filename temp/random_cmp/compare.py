# -*- coding: utf-8 -*-
"""저장된 무작위·조합 함수로 두 엔진을 견준다 — 놓친 값과 **앞 판보다 넓어진 값**을 함께 센다 (2026-12-19).
놓친 값만 세는 시험은 D5 가 되찾은 정밀도 손실(KNOWN_ISSUES I103)을 잡지 못했다. 엔진을 고치면 늘 이것을 돌린다.

  compare.py run <엔진 폴더> [K N]     그 엔진으로 모든 함수를 돌려 answers/<지문>.json.gz 에 적는다. K N = N 으로 나눈 K 번째만(조각 파일)
                                      지문 = 엔진 지문 앞 12 자 + "_" + engine_api.py(CRLF → LF 뒤) sha256 앞 12 자(2026-12-27 — 엔진 지문에는 engine_api 가
                                      없어서 engine_api 만 다른 두 판의 답이 같은 이름으로 덮였다, LOG_impl 이어서 198; 줄끝 규칙은 evaluation/measure/api_hash.py,
                                      이어서 209). 옛 답은 앞 12 자 이름 그대로
  compare.py join <지문>               조각 파일을 합친다(빠진 조각이 있으면 멈춘다)
  compare.py cmp <앞 지문> <새 지문>    견준다. 놓침이나 까닭을 적지 않은 넓어짐이 있거나, 새 판의 답이 빠졌으면 종료값 1
  compare.py list                      묶음과 가진 답

cases.json.gz   = {묶음: {"pre": 글, "cases": [{"src": pre 뒤의 글, "func", "real": [실제 값], "reverts": 되돌려진 실행이 있는가}]}}. 실제 값은 forge 로 얻었고 입력은 모두 비운다.
accepted.json   = {"앞 지문>새 지문": {"묶음:번호": 까닭}} — 하나씩 까닭을 확인한 넓어짐만 적는다.
known.json      = {"묶음:번호": KNOWN_ISSUES 번호} — 아직 고치지 않은 결함의 놓침. 고치면 지운다(맞게 되면 "아는 결함이 나음" 으로 센다)."""
import collections, contextlib, glob, gzip, io, json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); A = os.path.join(H, "answers"); TOP = str(2 ** 256 - 1)


def load(p):
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return json.load(f)


def save(p, x):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as f:      # 같은 내용이면 같은 파일
        f.write(json.dumps(x, ensure_ascii=False, sort_keys=True).encode("utf-8"))


def interval(v):
    m = re.match(r"\[(\d+),(\d+)\]", v)
    return (int(m[1]), int(m[2])) if m else None


def verdict(v, real):
    """오류 · 놓침 · 맞음. ⊥ 는 실제로 늘 되돌려질 때만 맞다."""
    if v.startswith("오류"):
        return "오류"
    r = interval(v)
    return "맞음" if all(r and r[0] <= x <= r[1] for x in real) else "놓침"


def _engine_api_hash(root):
    """(2026-12-27, LOG_impl 이어서 209) 이 저장소의 evaluation/measure/api_hash.py 를 경로 없이 파일로 불러 부른다 — common.py 를 불러오면
    본 폴더 REPO·Dataset·temp 가 sys.path 앞에 들어가 다른 엔진 폴더(root) 실행에 섞일 수 있다."""
    import importlib.util
    p = os.path.join(H, os.pardir, os.pardir, "evaluation", "measure", "api_hash.py")
    spec = importlib.util.spec_from_file_location("iq_api_hash", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.engine_api_hash(root)


def run(root, k=0, n=1):
    sys.path.insert(0, os.path.abspath(root))
    import engine_api
    from Dependencies import registry
    from Dependencies.main import slice_solidity
    api = _engine_api_hash(root)                      # (2026-12-27, 이어서 209) CRLF → LF 뒤 sha256 앞 12 자 — evaluation/measure/api_hash.py
    assert os.path.normcase(os.path.abspath(engine_api.__file__)) == os.path.normcase(os.path.join(os.path.abspath(root), "engine_api.py")), \
        "불러온 engine_api 가 그 엔진 폴더의 것이 아니다: %s" % engine_api.__file__
    fp, out, at = registry.engine_fingerprint()[:12] + "_" + api, {}, -1     # (2026-12-27) 답 이름에 engine_api 해시
    for g, d in sorted(load(os.path.join(H, "cases.json.gz")).items()):
        for j, c in enumerate(d["cases"]):
            at += 1
            if at % n != k:
                continue
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    s = engine_api.EngineSession()
                    s.analyze(slice_solidity(d["pre"] + c["src"]), contract="C", func=c["func"])
                    ev = s.evaluate({}, contract="C", func=c["func"])
                v = str(next(x for x in ev.cfg.nodes if x.id == ev.cfg.exit).state.get("out"))
            except Exception as e:                       # noqa: BLE001
                v = "오류 %s %s" % (type(e).__name__, str(e)[:110])
            out["%s:%d" % (g, j)] = v
    save(os.path.join(A, fp + (".json.gz" if n == 1 else ".part%dof%d.json.gz" % (k, n))), out)
    print(fp, len(out))


def join(fp):
    ps = glob.glob(os.path.join(A, fp + ".part*of*.json.gz"))
    ns = {int(re.search(r"of(\d+)\.", p)[1]) for p in ps}
    assert len(ns) == 1 and len(ps) == ns.pop(), "조각이 빠졌거나 섞였다: %s" % [os.path.basename(p) for p in ps]
    save(os.path.join(A, fp + ".json.gz"), {k: v for p in ps for k, v in load(p).items()})
    print("합쳤다 — 조각 파일은 지워도 된다", len(ps))


def cmp(old, new):
    D, X, Y = load(os.path.join(H, "cases.json.gz")), load(os.path.join(A, old + ".json.gz")), load(os.path.join(A, new + ".json.gz"))
    ok = json.load(open(os.path.join(H, "accepted.json"), encoding="utf-8")).get("%s>%s" % (old, new), {})
    known = json.load(open(os.path.join(H, "known.json"), encoding="utf-8"))
    C, bad, G = collections.Counter(), [], collections.defaultdict(collections.Counter)
    for g, d in sorted(D.items()):
        for j, c in enumerate(d["cases"]):
            t = "%s:%d" % (g, j)
            if t not in Y:
                C["새 판의 답이 없음"] += 1
                continue
            b = Y[t]
            vb = verdict(b, c["real"])
            tag = None
            if t not in X:
                C["앞 판의 답이 없음(놓침만 봄)"] += 1
                tag = {"놓침": "새 놓침 또는 모름", "오류": "오류"}.get(vb)
            else:
                a = X[t]
                va, x, y = verdict(a, c["real"]), interval(a), interval(b)
                C["견줌"] += 1
                if vb != "맞음":
                    tag = "%s(앞도 같음)" % vb if va == vb else "새 %s" % vb
                elif y and (x is None and va == "맞음" or x and (y[0] < x[0] or y[1] > x[1])):
                    tag = "넓어짐" if va == "맞음" else "넓어짐(앞은 틀림)"
                elif a == b:
                    tag = "같음"
                else:
                    tag = "좁아짐" if va == "맞음" else "고쳐짐"
            if t in known:
                C["아는 결함의 놓침" if vb == "놓침" else "아는 결함이 나음"] += 1
                if vb == "놓침":
                    continue
            if tag:
                C[tag] += 1
                G[g][tag] += 1
            if tag in ("새 놓침", "새 오류", "새 놓침 또는 모름") or tag == "넓어짐" and t not in ok:
                bad.append((tag, t, c, X.get(t, "—"), b))
            elif tag == "넓어짐":
                C["넓어짐 가운데 까닭을 적은 것"] += 1
    print("%s → %s" % (old, new), dict(C))
    for g in sorted(G):
        if set(G[g]) - {"같음", "좁아짐", "고쳐짐"}:
            print("  ", g, dict(G[g]))
    for tag, t, c, a, b in bad[:int(os.environ.get("SHOW", "8"))]:
        print("★ %s %s 실제 %s%s  앞 %s  새 %s" % (tag, t, c["real"][:8], " 되돌림" if c["reverts"] else "", a.replace(TOP, "최대")[:90], b.replace(TOP, "최대")[:90]))
        print("\n".join("      " + x[8:] for x in c["src"].split("\n")[1:-3][-int(os.environ.get("LINES", "16")):]))
    fail = bool(bad or C["새 판의 답이 없음"] or not C["견줌"])
    print("FAILED" if fail else "PASSED", "보고할 것", len(bad))
    return fail


def main():
    a = sys.argv[1:]
    if a[:1] == ["run"]:
        run(a[1], *map(int, a[2:4]))
    elif a[:1] == ["join"]:
        join(a[1])
    elif a[:1] == ["cmp"]:
        sys.exit(cmp(a[1], a[2]))
    elif a[:1] == ["list"]:
        D = load(os.path.join(H, "cases.json.gz"))
        print({g: len(d["cases"]) for g, d in D.items()}, sum(len(d["cases"]) for d in D.values()))
        print({os.path.basename(p)[:-8]: len(load(p)) for p in sorted(glob.glob(os.path.join(A, "*.json.gz")))})
    else:
        print(__doc__)


main()
