"""B-2026-12-15-86 엔진(engine_api) 고침 뒤 2,653 케이스를 다시 만들어 오늘 밤 판(baselines/full)과 견주기.
usage(저장소 뿌리):
  .venv/Scripts/python.exe <이 파일> gen <판 이름> <고친 도구 커밋 전체> <엔진 지문 전체>    새 폴더 baselines/full_<판 이름>/ 에 생성
  .venv/Scripts/python.exe <이 파일> compare <옛 cases 폴더> <새 cases 폴더> [<출력 json>]     케이스 비교(엔진 없음)
- 생성은 B-2026-12-15-82/full_run.py 를 불러 쓴다(그 파일과 baselines/full 은 바꾸지 않는다). 목록 파일은 full/ 에서 복사하고 해시를 다시 본다.
- 판 점검은 기준 커밋과 엔진 지문만 인자로 받은 값으로 바꾸고 나머지(생성기 판·하네스·목록·dirty)는 그대로다 — 생성기까지 바뀌었으면 멈춘다.
- 비교: 케이스 파일 안에 만든 커밋(generator.engine_commit)이 적히므로 파일 바이트는 늘 다르다. 그 칸 하나만 지우고 나머지 전부를 견준다.
  다른 케이스는 어느 칸이 다른지(맨 위 칸 이름)와 개수를 내고, 다른 함수의 definition_id 는 출력 json 에만 적는다.
  폴더는 cNN 들이 든 cases/ 또는 manifest.json 이 바로 든 폴더 하나를 받는다. 양쪽에 다 있는 케이스만 내용을 견주고 한쪽에만 있는 수를 따로 낸다.
"""
import collections, importlib.util, json, pathlib, shutil, sys
HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("full_run", HERE.parent / "B-2026-12-15-82" / "full_run.py")
F = importlib.util.module_from_spec(spec); spec.loader.exec_module(F)


def load(d):
    d = pathlib.Path(d)
    mans = [d / "manifest.json"] if (d / "manifest.json").exists() else sorted(d.glob("c*/manifest.json"))
    if not mans:
        sys.exit(f"manifest.json 이 없다: {d}")
    res = {}
    for m in mans:
        j = json.loads(m.read_text(encoding="utf-8"))
        for cid, rel in {**j["cases"], **j.get("invalid", {})}.items():
            if cid in res:
                sys.exit("같은 케이스가 두 묶음에 있다")
            res[cid] = m.parent / rel
    return res


def norm(p):
    c = json.loads(p.read_text(encoding="utf-8"))
    (c.get("generator") or {}).pop("engine_commit", None)
    return c


def compare(a, b, out=None):
    A, B = load(a), load(b)
    both, keys, diff = sorted(set(A) & set(B)), collections.Counter(), []
    for cid in both:
        x, y = norm(A[cid]), norm(B[cid])
        if x != y:
            ks = sorted(k for k in set(x) | set(y) if x.get(k) != y.get(k))
            keys.update(ks); diff.append({"definition_id": x["definition_id"], "case_id": cid, "keys": ks})
    rep = {"old": len(A), "new": len(B), "both": len(both), "only_old": len(A) - len(both), "only_new": len(B) - len(both),
           "same": len(both) - len(diff), "different": len(diff), "different_keys": dict(keys.most_common())}
    if out:
        pathlib.Path(out).write_text(json.dumps({**rep, "diff": diff}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    return 0 if not diff and not rep["only_old"] and not rep["only_new"] else 2


def gen(name, base, fp):
    src, dst = F.B / "full", F.B / f"full_{name}"
    dst.mkdir(exist_ok=True)
    for p in [src / "full_v1.defs.txt", src / "chunks.json", *src.glob("c*.defs.txt"), *src.glob("c*.sample.json")]:
        if not (dst / p.name).exists():
            shutil.copyfile(p, dst / p.name)
    F.FIXED.update(tool_base=base, engine_fingerprint=fp)
    rep = F.precheck(dst)
    print(json.dumps(rep, ensure_ascii=False, indent=1), flush=True)
    if rep["errors"]:
        return 1
    run = F.Run(dst, F.B / "harness" / "results" / "exec", F.gen_cmd, None)
    cf = run.st / "commit.txt"
    if not cf.exists():
        cf.write_text(rep["head"], encoding="utf-8")
    return run.stage("gen", cf.read_text(encoding="utf-8").strip())


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if len(a) == 4 and a[0] == "gen":
        sys.exit(gen(*a[1:]))
    if len(a) in (3, 4) and a[0] == "compare":
        sys.exit(compare(*a[1:]))
    sys.exit(__doc__)
