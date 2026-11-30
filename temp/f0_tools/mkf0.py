import sys,pathlib
# mkf0 <repo copy> <deps dir> <out dir>: f0_measure 사본의 경로만 바꾸고 표본 선택(--every) 추가
d,deps,out=sys.argv[1:4]; R=r"C:/Users/isjeon/PycharmProjects/pythonProject/IQDebug/evaluation/Dataset"
p=pathlib.Path(d)/"evaluation/Dataset/f0_measure.py"; s=p.read_text(encoding="utf-8")
s=s.replace('TARGETS = DS / "target_functions.json"','TARGETS = pathlib.Path(r"%s/target_functions.json")'%R)
s=s.replace('DEPS = DS / "deps"','DEPS = pathlib.Path(r"%s")'%deps).replace('NORM = DS / "norm_sources"','NORM = pathlib.Path(r"%s/norm_sources")'%R)
s=s.replace('OUT = DS / "f0_results"','OUT = pathlib.Path(r"%s")'%out)
s=s.replace('    OUT.mkdir(exist_ok=True)\n','    files = files[::int(os.environ.get("EVERY","1"))]\n    OUT.mkdir(exist_ok=True)\n',1)
p.write_text(s,encoding="utf-8")
