"""W3b 소스 계측 — 관찰 지점 문장 바로 앞(같은 줄)에 console.log 를 넣는다. 줄 번호는 바뀌지 않는다.
지점 파일(time_points.py)의 offset·insert·reads 만 쓴다. 넣을 수 없는 변수는 skipped 로 돌려준다(가드가 아니라 기록 — 그 변수는 W3b 에서 못 읽은 것이다)."""
TAG = "__OBS__"


def log_call(expr, ts):
    """식의 타입에 맞는 console 호출. 값은 표지 다음 줄에 찍힌다. None = console 로 찍을 방법이 없다."""
    t = ts.split()[0]
    if ts.startswith("uint"): c = f"console.log({expr})"
    elif ts.startswith("int"): c = f"console.logInt(int256({expr}))"
    elif ts.startswith("address"): c = f"console.log(address({expr}))"
    elif t == "bool" or t == "string": c = f"console.log({expr})"
    elif t == "bytes": c = f"console.logBytes({expr})"
    elif ts.startswith("bytes"): c = f"console.logBytes32(bytes32({expr}))"
    elif t == "enum": c = f"console.log(uint256({expr}))"
    elif t == "contract" or t == "interface": c = f"console.log(address({expr}))"
    else: return None                       # 사용자 정의 값 타입·함수 타입
    return c


def instrument(src, pt):
    """(새 바이트, 넣은 문장 수(import 포함), 건너뛴 변수). src = 빌드 사본의 바이트."""
    calls, skipped = [], []
    for i, r in enumerate(pt["reads"]):
        c = log_call(r["expr"], r["type"]) if r["expr"] else None
        if c is None:
            skipped.append(r["var"]); continue
        calls.append(f'console.log("{TAG}{i}"); {c};')
    s, ln = pt["offset"]
    head, stmt, tail = src[:s], src[s:s + ln], src[s + ln:]
    ins = (" ".join(calls) + " ").encode()
    if pt["insert"] == "before":
        out = head + ins + stmt + tail
    else:                                   # else if (c) {…} → else { log; if (c) {…} }
        out = head + b"{ " + ins + stmt + b" }" + tail
    return out + b'\nimport "hardhat/console.sol";\n', 2 * len(calls) + 1, skipped
