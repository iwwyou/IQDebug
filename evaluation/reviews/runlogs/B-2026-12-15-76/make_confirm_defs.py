"""B-2026-12-15-76 확인 묶음 confirm_v1 의 defs 파일 만들기(json functions 순서, LF, sealed/ 안) + 자체 점검(엔진 없음).
usage(저장소 뿌리): .venv/Scripts/python.exe evaluation/reviews/runlogs/B-2026-12-15-76/make_confirm_defs.py
- sealed/confirm_v1.json 은 이 스크립트가 읽기만 한다. 바이트 sha256 이 봉인 값(confirm_v1.sha256, B-2026-12-13 기록)과 같아야 한다.
- defs 는 정의 id 가 든 파일이라 sealed/confirm_v1.defs.txt 에 둔다. 출력에는 정의 id 를 쓰지 않는다(개수·해시만).
- 점검: 150·중복 0, 모집단 = sweep_defs_v1 의 여집합(겹침 0), 파일럿·튜닝 v1b–v13·exclude_confirm 겹침 0, 같은 타깃 최대 ≤ cap, CR 0.
"""
import collections, hashlib, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[4]
B = ROOT / "evaluation" / "baselines"
S = B / "sealed"
T = B / "tuning"
SEALED_SHA = "3f5a66bc93ea19af80eec90889212a51af26a0e94d9c6aabeb959daf00ee2cb6"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


errs, rep = [], {}
src = S / "confirm_v1.json"
rep["json_sha256"] = sha(src)
if rep["json_sha256"] != SEALED_SHA or (S / "confirm_v1.sha256").read_text(encoding="utf-8").split()[0] != SEALED_SHA:
    sys.exit("confirm_v1.json 이 봉인 해시와 다르다")
d = json.loads(src.read_text(encoding="utf-8"))
fs = d["functions"]
defs = S / "confirm_v1.defs.txt"
if defs.exists():
    sys.exit("sealed/confirm_v1.defs.txt 가 이미 있다")
defs.write_bytes(("\n".join(fs) + "\n").encode("utf-8"))
rep["defs_sha256"] = sha(defs)
rep["cap"] = d["cap"]                                   # seed 는 쓰지 않는다(확인 묶음 seed 비공개)
rep["n"] = len(fs)
rep["dup"] = len(fs) - len(set(fs))
sweep = {l.strip() for l in (S / "sweep_defs_v1.txt").read_text(encoding="utf-8").splitlines() if l.strip()}
pilot = {f["definition_id"] for f in json.loads((ROOT / "evaluation/Dataset/pilot_sample.json").read_text(encoding="utf-8"))["functions"]}
ov = {"sweep_defs_v1": len(set(fs) & sweep), "pilot": len(set(fs) & pilot)}
for v in ("v1b", "v2", "v3", "v4", "v5", "v6", "v7", "v8", "v9", "v10", "v11", "v12", "v13"):
    ov[v] = len(set(fs) & set(json.loads((T / f"tuning_{v}.json").read_text(encoding="utf-8"))["functions"]))
exc = {l.strip() for l in (S / "exclude_confirm.txt").read_text(encoding="utf-8").splitlines() if l.strip()}
ov["exclude_confirm"] = len(set(fs) & exc)
rep["overlap"] = ov
tid = collections.Counter(f.split("|")[1] for f in fs)
rep["targets_by_file_path"] = len(tid)
rep["max_per_target"] = max(tid.values())
b = defs.read_bytes()
rep["defs_lines"] = len(b.decode("utf-8").splitlines())
rep["defs_has_cr"] = b"\r" in b
if b.decode("utf-8").splitlines() != fs:
    errs.append("defs 순서가 json 과 다름")
if rep["max_per_target"] > d["cap"]:
    errs.append("같은 타깃 최대 초과")
if rep["n"] != 150 or rep["dup"] or any(ov.values()) or rep["defs_has_cr"]:
    errs.append("개수·중복·겹침·CR 점검 실패")
rep["errors"] = errs
print(json.dumps(rep, ensure_ascii=False, indent=1))
sys.exit(1 if errs else 0)
