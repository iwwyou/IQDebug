import sys, pathlib
# mkf0 <repo copy> <deps dir> <out dir>: f0_measure 사본의 경로만 바꾸고 표본 선택(--every) 추가.
# ⚠ 저장소에서 새로 복사한 사본에 한 번만 쓴다(이미 바꾼 사본에 다시 쓰면 표본 선택이 두 번 걸리고 OUT 이 안 바뀐다 — 2026-12-01 사고).
d, deps, out = sys.argv[1:4]
REPO = r"C:/Users/isjeon/PycharmProjects/pythonProject/IQDebug"
R = REPO + "/evaluation/Dataset"
p = pathlib.Path(d) / "evaluation/Dataset/f0_measure.py"
s = p.read_text(encoding="utf-8")
if 'files = files[::int(os.environ.get("EVERY"' in s:
    sys.exit("mkf0: 이미 바꾼 사본이다 — 저장소에서 새로 복사할 것")
s = s.replace('TARGETS = DS / "target_functions.json"', 'TARGETS = pathlib.Path(r"%s/target_functions.json")' % R)
s = s.replace('DEPS = DS / "deps"', 'DEPS = pathlib.Path(r"%s")' % deps).replace('NORM = DS / "norm_sources"', 'NORM = pathlib.Path(r"%s/norm_sources")' % R)
assert 'OUT = DS / "f0_results"' in s
s = s.replace('OUT = DS / "f0_results"', 'OUT = pathlib.Path(r"%s")' % out)
s = s.replace('    OUT.mkdir(exist_ok=True)\n', '    files = files[::int(os.environ.get("EVERY","1"))]\n    OUT.mkdir(exist_ok=True)\n', 1)
p.write_text(s, encoding="utf-8")
# (2026-12-01) AST 단계(compile_survey)는 저장소 루트 기준으로 evaluation/DAppSCAN(select_targets)·evaluation/solc 를 찾는다 —
#   사본에는 없어서 그동안 표본의 ast 항목이 전부 ModuleNotFoundError 였다. 실제 저장소를 가리키게 한다.
c = pathlib.Path(d) / "evaluation/Dataset/compile_survey.py"
cs = c.read_text(encoding="utf-8")
old = 'R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))'
assert old in cs
c.write_text(cs.replace(old, 'R = r"%s"' % REPO, 1), encoding="utf-8")
