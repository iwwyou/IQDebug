"""B-2026-12-15-72 tuning_v13.defs.txt 만들기(json functions 순서, LF) + 자체 점검(엔진 없음).
usage(저장소 뿌리): .venv/Scripts/python.exe evaluation/reviews/runlogs/B-2026-12-15-72/defs_and_check_tv13.py
결과는 정의 id 없이 개수만 출력한다.
"""
import collections, hashlib, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[4]
B = ROOT / "evaluation" / "baselines"
T = B / "tuning"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


d = json.loads((T / "tuning_v13.json").read_text(encoding="utf-8"))
fs = d["functions"]
defs = T / "tuning_v13.defs.txt"
if defs.exists():
    sys.exit("tuning_v13.defs.txt 가 이미 있다")
defs.write_bytes(("\n".join(fs) + "\n").encode("utf-8"))
errs, rep = [], {}
rep["json_sha256"] = sha(T / "tuning_v13.json")
rep["sealed_sha256"] = sha(B / "sealed" / "tuning_v13.sealed.json")
rep["defs_sha256"] = sha(defs)
seed = int(hashlib.sha256(b"IQDebug tuning_v13").hexdigest()[:8], 16)
rep["seed"] = seed
if d["seed"] != seed:
    errs.append("seed 다름")
rep["n"] = len(fs)
rep["dup"] = len(fs) - len(set(fs))
pop = {l.strip() for l in (B / "sealed" / "sweep_defs_v1.txt").read_text(encoding="utf-8").splitlines() if l.strip()}
rep["outside_sweep_defs_v1"] = len(set(fs) - pop)
pilot = {f["definition_id"] for f in json.loads((ROOT / "evaluation/Dataset/pilot_sample.json").read_text(encoding="utf-8"))["functions"]}
ov = {"pilot": len(set(fs) & pilot)}
for v in ("v1b", "v2", "v3", "v4", "v5", "v6", "v7", "v8", "v9", "v10", "v11", "v12"):
    ov[v] = len(set(fs) & set(json.loads((T / f"tuning_{v}.json").read_text(encoding="utf-8"))["functions"]))
exc = {l.strip() for l in (B / "sealed" / "exclude_confirm.txt").read_text(encoding="utf-8").splitlines() if l.strip()}
ov["exclude_confirm"] = len(set(fs) & exc)
rep["overlap"] = ov
tid = collections.Counter(f.split("|")[1] for f in fs)
rep["targets_by_file_path"] = len(tid)
rep["max_per_target"] = max(tid.values())
if rep["max_per_target"] > d["max_per_tid_in_batch"]:
    errs.append("같은 타깃 최대 초과")
b = defs.read_bytes()
rep["defs_lines"] = len(b.decode("utf-8").splitlines())
rep["defs_has_cr"] = b"\r" in b
if b.decode("utf-8").splitlines() != fs:
    errs.append("defs 순서가 json 과 다름")
if rep["n"] != 150 or rep["dup"] or rep["outside_sweep_defs_v1"] or any(ov.values()) or rep["defs_has_cr"]:
    errs.append("개수·중복·모집단·겹침·CR 점검 실패")
rep["errors"] = errs
print(json.dumps(rep, ensure_ascii=False, indent=1))
sys.exit(1 if errs else 0)
