"""B-2026-12-15-93 판정 일관성 점검 목록 — 합의된 손 판정 384 개에서 (가) 같은 멈춘 문장인데 class 가 갈린 것 (나) ETH 가 걸린 것을 기계로 뽑는다. 새 class 의견은 적지 않는다.
usage(저장소 뿌리): .venv/Scripts/python.exe <이 파일> <출력 json>.  엔진·anvil 없음.
(가) 문장 = 멈춘 문장 원문에서 주석·공백·오류 글(문자열)을 지운 것. 같은 문장에 class 가 둘 이상이면 싣는다. 멈춘 함수 이름까지 같은지도 적는다.
(나) ETH = 멈춘 문장에 msg.value·.balance·.value{/(·.transfer(한 인자)·.send(·sendValue·call{value 가 있거나, 케이스 미지원 사유에 eth_transfer 가 있는 것.
확인 묶음의 행은 이름·파일·원문 없이 "#번호"(그 판정 파일의 증거 순서)와 옛 class 만 싣는다."""
import collections, json, pathlib, re, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import carry_full as CF
SC = CF.SC
ETH = re.compile(r"msg\.value|\.balance\b(?!Of)|\.value\s*[({]|\{\s*value\s*:|\.send\s*\(|sendValue\s*\(|\.transfer\s*\(\s*[^,()]*(\([^()]*\))?[^,()]*\)")
norm = lambda t: re.sub(r"\s+", "", re.sub(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'', '""', re.sub(r"//[^\n]*|/\*.*?\*/", "", t or "", flags=re.S)))
conf = [c["case_id"] for c in json.loads((CF.EV / "baselines/sealed/confirm_v1/evidence/evidence.json").read_text(encoding="utf-8"))["cases"]]
by, eth, n, miss = collections.defaultdict(list), [], 0, 0
for fp, run, h in CF.SRC:
    for cid, (lab, row, _) in CF.old_labels([(fp, run, h)]).items():
        n += 1; t = SC.stmt_text(row); enc = SC.enclosing_text(row) or {}; secret = run == "confirm_v1"
        miss += t is None
        ent = {"batch": run, "case": f"#{conf.index(cid)}" if secret else cid, "class": lab["class"]}
        if not secret: ent.update(stop_in=enc.get("name"), stmt=" ".join((t or "").split())[:200])
        if t: by[norm(t)].append((ent, enc.get("name")))
        why = [x for x in (("stmt" if ETH.search(t or "") else None), ("eth_transfer" if "eth_transfer" in (row.get("case_unsupported_reasons") or []) else None)) if x]
        if why: eth.append({**ent, "by": why})
split = [{"classes": dict(collections.Counter(e["class"] for e, _ in v)), "same_function_name": len({f for _, f in v}) == 1, "rows": [e for e, _ in v]}
         for v in by.values() if len({e["class"] for e, _ in v}) > 1]
pathlib.Path(sys.argv[1]).write_bytes(json.dumps({"n": n, "no_text": miss, "split": split, "eth": eth}, ensure_ascii=False, indent=1).encode())
print(json.dumps({"쓰이지 않던 판정": dict(CF.STALE), "판정": n, "원문 못 찾음": miss, "서로 다른 문장": len(by), "class 가 갈린 문장": len(split), "그 행": sum(len(x["rows"]) for x in split),
                  "ETH 행": len(eth), "ETH 행의 class": dict(collections.Counter(e["class"] for e in eth)), "ETH 근거": dict(collections.Counter("+".join(e["by"]) for e in eth))}, ensure_ascii=False))
