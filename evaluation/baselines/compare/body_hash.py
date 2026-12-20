# -*- coding: utf-8 -*-
"""함수마다 본문의 해시 — 복사해 쓰는 함수를 한 번만 세어 볼 수 있게 한다(엔진·anvil·solc 없음).
규칙: 대상 함수의 글(머리부터 닫는 괄호까지)에서 주석과 빈칸을 뺀 것이 같으면 같은 본문이다. 글의 자리는 definition_id 의 위치(정규화한 파일의 바이트 자리와 길이)이다. 문자열 안의 // 와 빈칸은 글이므로 남긴다.
usage(저장소 뿌리): body_hash.py → baselines/body_hash.jsonl(case_id, body, size, 사본의 수). 수를 화면에 낸다"""
import collections, glob, hashlib, json, pathlib, re, sys
sys.stdout.reconfigure(encoding="utf-8"); B = pathlib.Path(__file__).resolve().parents[1]; SRC = B.parent / "Dataset"
TOKEN = re.compile(rb'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|//[^\n]*|/\*.*?\*/|\s+', re.S)
strip = lambda b: TOKEN.sub(lambda m: m[0] if m[0][:1] in b"\"'" else b"", b)


def main():
    out = []
    for f in sorted(glob.glob(str(B / "full/cases/c[0-9][0-9]/**/*.json"), recursive=True)):
        c = json.loads(open(f, encoding="utf-8").read())
        if "state" not in c: continue
        p = c["definition_id"].split("|"); st, ln, _ = map(int, p[-1].split(":")); t = (SRC / c["file"]).read_bytes()[st:st + ln]
        if not re.match(rb"(function\b|constructor\b|receive\b|fallback\b)", t) or not t.rstrip().endswith(b"}") or not re.match(rb"function\s+" + re.escape(c["function"].encode()) + rb"\b|constructor|receive|fallback", t): sys.exit("함수의 글이 아니다: " + c["case_id"])
        s = strip(t); out.append({"case_id": c["case_id"], "body": hashlib.sha256(s).hexdigest()[:16], "size": len(s)})
    n = collections.Counter(x["body"] for x in out)
    for x in out: x["copies"] = n[x["body"]]
    assert len(out) == len({x["case_id"] for x in out}) == 2653
    (B / "body_hash.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out), encoding="utf-8", newline="\n"); T = {t["case_id"] for t in json.loads((B / "sealed/records/range_exec/targets.json").read_text(encoding="utf-8"))}; m = collections.Counter(x["body"] for x in out if x["case_id"] in T)
    print("함수", len(out), "서로 다른 본문", len(n), "사본이 있는 본문", sum(v > 1 for v in n.values()), "| 범위 실험", sum(m.values()), len(m), sum(v > 1 for v in m.values()), "| 가장 많은 사본", max(n.values()))


if __name__ == "__main__": main()
