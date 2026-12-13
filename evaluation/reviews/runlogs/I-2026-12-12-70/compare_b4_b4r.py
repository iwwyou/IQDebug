"""d2-b.4(확정, cases_b) 대 I-70 코드로 같은 입력 재생성한 폴더 비교. 사용: compare_b4_b4r.py <d2-b.4 폴더> <재생성 폴더>
같음의 증거 = manifest.json 을 뺀 케이스 파일 전부의 바이트 같음(evidence/cases_digest.py 는 manifest 를 포함하므로 쓰지 않는다 — manifest 에는
생성 시각·시간 필드가 있어 같은 입력이어도 매번 다르다).
(1) 케이스 파일 내용 해시(_validate·_export 제외는 evidence/cases_digest.py 와 같고, manifest.json 도 뺀다), 케이스 파일의 engine_commit 은 정규화하지 않는다
    (같으면 그대로 같음, HEAD 가 바뀌었으면 그 필드만 따로 보고)
(2) manifest 요약 — 시각·시간 필드(generated, evaluate_time_s, engine_commit) 를 뺀 나머지가 같은가
(3) eth_transfer 판정이 바뀐 함수 수, new_value 기록 수"""
import hashlib, json, os, pathlib, sys

A, B = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
VOL = {"generated", "evaluate_time_s", "engine_commit"}


def files(d):
    rels = sorted(p.relative_to(d).as_posix() for p in d.rglob("*.json"))
    return [r for r in rels if r.split("/", 1)[0] not in ("_validate", "_export") and r != "manifest.json"]


def digest(d, strip_commit=False):
    h = hashlib.sha256()
    for r in files(d):
        b = (d / r).read_bytes()
        if strip_commit:
            c = json.loads(b); c.pop("engine_commit", None); b = json.dumps(c, sort_keys=True, ensure_ascii=False).encode()
        h.update(r.encode()); h.update(b"\0"); h.update(b)
    return len(files(d)), h.hexdigest()


print("케이스 파일 해시(manifest 제외) A:", *digest(A))
print("케이스 파일 해시(manifest 제외) B:", *digest(B))
print("파일 목록 같음:", files(A) == files(B), len(files(A)), len(files(B)))
neq = [r for r in files(A) if not (B / r).exists() or (A / r).read_bytes() != (B / r).read_bytes()]
print("바이트가 다른 케이스 파일(manifest 제외, VERIFY 조건 (a)):", len(neq), neq[:20])
da, db = digest(A, True), digest(B, True)
print("engine_commit 뺀 해시 같음:", da == db, da[1][:16], db[1][:16])
sa = json.loads((A / "manifest.json").read_text(encoding="utf-8"))
sb = json.loads((B / "manifest.json").read_text(encoding="utf-8"))
diff = [k for k in sorted(set(sa["summary"]) | set(sb["summary"])) if k not in VOL and sa["summary"].get(k) != sb["summary"].get(k)]
print("manifest 요약 차이(시각·시간·커밋 제외):", diff or "없음")
print("manifest cases·invalid 같음:", sa.get("cases") == sb.get("cases"), sa.get("invalid") == sb.get("invalid"))
ch, nv = [], 0
for r in files(A):
    x = json.loads((A / r).read_text(encoding="utf-8"))
    p = B / r
    y = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    ex = "eth_transfer" in ([x.get("unsupported_reason")] + list(x.get("unsupported_reasons") or []))
    ey = "eth_transfer" in ([y.get("unsupported_reason")] + list(y.get("unsupported_reasons") or []))
    nv += sum(1 for k, _t in (y.get("eth_transfer") or []) if k == "new_value")
    if ex != ey or x.get("eth_transfer") != y.get("eth_transfer"):
        ch.append(r)
print("eth_transfer 판정·기록이 바뀐 케이스:", len(ch), ch)
print("재생성 쪽 new_value 기록 수:", nv)
