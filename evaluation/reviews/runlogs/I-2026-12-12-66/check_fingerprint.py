"""deps 빌드 지문 = 지금 엔진 지문인지 (I-66, 검증 세션 요청)."""
import collections, glob, json, os, sys
sys.path.insert(0, os.getcwd())
from Dependencies.registry import engine_fingerprint
cur = engine_fingerprint()
c = collections.Counter()
for m in glob.glob("evaluation/Dataset/deps/*/builds/*/manifest.json"):
    c[json.load(open(m, encoding="utf-8")).get("engine") == cur] += 1
print("current engine fingerprint", cur, "build manifests match:", dict(c))
