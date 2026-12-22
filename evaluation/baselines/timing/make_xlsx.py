"""세 번 잰 시간 결과(run_time.py 의 rows.jsonl)를 엑셀 파일 하나로 정리한다. 표준 라이브러리만 쓴다(실험용 파이썬에 패키지를 더하지 않으려고).
usage(저장소 뿌리): .venv/Scripts/python.exe evaluation/baselines/timing/make_xlsx.py --out FILE.xlsx --points FILE.jsonl --cases DIR[,DIR..] RESULT_DIR   |   simtest DIR
- 시트 넷: 요약(도구·회마다의 수), 함수별(함수마다 한 줄), 잰 값 전부(함수 × 도구 × 회마다 한 줄), 설명(열의 뜻과 조건).
- 값을 합치거나 버리지 않는다. 가운데값·평균·수는 엑셀 수식이고, 처음 열 때 보이도록 계산된 값도 함께 적는다. 어느 쪽을 대푯값으로 쓸지는 정하지 않는다(사용자 결정: 결과를 보고).
- 파일에는 이 컴퓨터의 경로를 넣지 않는다. 오류 글은 앞 200 자만 넣고 경로를 지운다.
"""
import collections, json, pathlib, re, statistics, sys, zipfile
from xml.sax.saxutils import escape
TOOLS = [("W1", "W1 Foundry 테스트 디버거"), ("W2", "W2 anvil + cast 디버거"), ("W3b", "W3 Hardhat console.log"), ("IQ", "제안 디버거"), ("IQ2", "제안 디버거(값 5 개짜리 범위, 비교에 쓰지 않음)")]
STATUS = {"ok": "성공", "partial": "일부 변수만 읽음", "unread": "멈췄으나 값을 못 읽음", "not_hit": "그 줄에서 멈추지 못함", "censored": "60초 넘음", "F_COMPILE": "컴파일 실패", "F_TOOL": "도구 오류",
          "F_PREPARE": "준비 실패", "no_point": "볼 지점이 없음", "case_unsupported": "대상이 아님(미지원 케이스)", "timeout": "60초 넘음", "error": "도구 오류"}
LAPS = (1, 2, 3)
S = {"text": 0, "head": 1, "num": 2, "int": 3, "title": 4, "wrap": 5, "group": 6}            # styles.xml 의 cellXfs 순서


def col(i):
    s = ""
    while i: i, r = divmod(i - 1, 26); s = chr(65 + r) + s
    return s


class F:
    """수식과 그 계산된 값."""
    def __init__(self, f, v): self.f, self.v = f, v


def cell(r, c, v, st):
    ref = f'{col(c)}{r}'
    if v is None or v == "": return f'<c r="{ref}" s="{S[st]}"/>'
    if isinstance(v, F):
        if isinstance(v.v, (int, float)): return f'<c r="{ref}" s="{S[st]}"><f>{escape(v.f)}</f><v>{v.v!r}</v></c>'
        return f'<c r="{ref}" s="{S[st]}" t="str"><f>{escape(v.f)}</f><v>{escape(v.v or "")}</v></c>'
    if isinstance(v, (int, float)) and not isinstance(v, bool): return f'<c r="{ref}" s="{S[st]}"><v>{v!r}</v></c>'
    t = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]|[\ud800-\udfff]", "", str(v))[:32000]
    return f'<c r="{ref}" s="{S[st]}" t="inlineStr"><is><t xml:space="preserve">{escape(t)}</t></is></c>'


def sheet(rows, widths, freeze=None, flt=None, merges=()):
    """rows: [[(값, 모양), …], …]"""
    x = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0">']
    if freeze:
        c, r = freeze; ref = f"{col(c + 1)}{r + 1}"
        x.append(f'<pane {f"""xSplit="{c}" """ if c else ""}ySplit="{r}" topLeftCell="{ref}" activePane="{"bottomRight" if c else "bottomLeft"}" state="frozen"/>')
    x.append('</sheetView></sheetViews><sheetFormatPr defaultRowHeight="15"/><cols>' + "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths, 1)) + "</cols><sheetData>")
    for i, row in enumerate(rows, 1):
        x.append(f'<row r="{i}">' + "".join(cell(i, j, v, st) for j, (v, st) in enumerate(row, 1)) + "</row>")
    x.append("</sheetData>" + (f'<autoFilter ref="{flt}"/>' if flt else "") + (f'<mergeCells count="{len(merges)}">' + "".join(f'<mergeCell ref="{m}"/>' for m in merges) + "</mergeCells>" if merges else "") + "</worksheet>")
    return "".join(x)


def put(z, name, text):
    """압축 파일 안의 시각을 고정한다: 같은 자료로 다시 만들면 바이트까지 같게."""
    i = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)); i.compress_type = zipfile.ZIP_DEFLATED; z.writestr(i, text)


STYLES = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="1"><numFmt numFmtId="164" formatCode="0.000"/></numFmts>
<fonts count="3"><font><sz val="10"/><name val="Arial"/></font><font><b/><sz val="10"/><name val="Arial"/></font><font><b/><sz val="13"/><name val="Arial"/></font></fonts>
<fills count="4"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFE7ECF3"/></patternFill></fill><fill><patternFill patternType="solid"><fgColor rgb="FFD3DCE8"/></patternFill></fill></fills>
<borders count="2"><border/><border><bottom style="thin"><color rgb="FF8A97A8"/></bottom></border></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>
<cellXfs count="7"><xf fontId="0"/><xf fontId="1" fillId="2" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment wrapText="1" vertical="center"/></xf><xf numFmtId="164" fontId="0" applyNumberFormat="1"/><xf numFmtId="3" fontId="0" applyNumberFormat="1"/><xf fontId="2" applyFont="1"/><xf fontId="0" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf><xf fontId="1" fillId="3" applyFont="1" applyFill="1" applyAlignment="1"><alignment horizontal="center"/></xf></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'''


def write(path, sheets):
    """sheets: [(이름, xml)]"""
    n = range(1, len(sheets) + 1); rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"; pk = "http://schemas.openxmlformats.org/package/2006"
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'; ct = "application/vnd.openxmlformats-officedocument.spreadsheetml."
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        put(z, "[Content_Types].xml", head + f'<Types xmlns="{pk}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="{ct}sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="{ct}styles+xml"/>' + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="{ct}worksheet+xml"/>' for i in n) + "</Types>")
        put(z, "_rels/.rels", head + f'<Relationships xmlns="{pk}/relationships"><Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        put(z, "xl/workbook.xml", head + f'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="{rel}"><sheets>' + "".join(f'<sheet name="{escape(s[0])}" sheetId="{i}" r:id="rId{i}"/>' for i, s in zip(n, sheets)) + '</sheets><calcPr calcId="191029" fullCalcOnLoad="1"/></workbook>')
        put(z, "xl/_rels/workbook.xml.rels", head + f'<Relationships xmlns="{pk}/relationships">' + "".join(f'<Relationship Id="rId{i}" Type="{rel}/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in n) + f'<Relationship Id="rId{len(sheets) + 1}" Type="{rel}/styles" Target="styles.xml"/></Relationships>')
        put(z, "xl/styles.xml", STYLES)
        for i, (_, x) in zip(n, sheets): put(z, f"xl/worksheets/sheet{i}.xml", x)


def clean(e):
    return re.sub(r"\s+", " ", re.sub(r"(?:[A-Za-z]:[\\/]|/(?:c|mnt|home|Users)/)[^\s'\":]+", "<경로>", str(e or "")))[:200]


def values(r):
    """읽은 값 — baseline 은 reads, 제안 디버거는 observation.values."""
    if r.get("reads"): return "; ".join(f"{k} = {v['value']}" for k, v in r["reads"].items())
    v = (r.get("observation") or {}); v = (v if r.get("at") == "before" else v.get("after") or {}).get("values") or {}      # 정본의 끝점에서 읽은 값
    return "; ".join(f"{k} = {x}" for k, x in v.items())


def build(rows, points, cases, meta):
    """cases: {case_id: {contract, function, project, completeness}}"""
    by = {(r["case_id"], r["tool"], r["lap"]): r for r in rows}; ids = sorted({r["case_id"] for r in rows}); why = lambda r: STATUS.get(r["status"], r["status"])
    T = lambda vs, st="text": [(v, st) for v in vs]
    # 잰 값 전부
    A = "잰 값 전부"; raw = [T(["회", "번호", "함수", "도구", "그 회의 차례", "도구 차례", "시작 시각", "결과", "시간(초)", "끝까지 걸린 시간(초)", "단계별 시간(초)", "읽은 값", "못 읽은 변수", "오류"], "head")]
    name = dict(TOOLS); num = {c: i for i, c in enumerate(ids, 1)}
    for r in sorted(rows, key=lambda r: (r["lap"], num[r["case_id"]], [t for t, _ in TOOLS].index(r["tool"]))):
        laps = "; ".join(f"{k} {v:.3f}" for k, v in (r.get("laps") or {}).items() if isinstance(v, (int, float)))
        raw.append([(r["lap"], "int"), (num[r["case_id"]], "int"), (cases[r["case_id"]]["function"], "text"), (name[r["tool"]], "text"), (r.get("pos", -1) + 1, "int"), (r.get("tool_pos", -1) + 1, "int"), (r.get("start"), "text"), (why(r), "text"),
                    (r.get("t_s"), "num"), (r.get("elapsed_s"), "num"), (laps, "text"), (values(r)[:2000], "text"), (", ".join(map(str, r.get("unread") or [])), "text"), (clean(r.get("error")), "text")])
    # 함수별
    base = ["번호", "함수", "프로젝트", "완전성", "파일", "줄", "볼 변수", "지점이 없는 까닭"]; per = ["1회(초)", "2회(초)", "3회(초)", "성공 횟수", "가운데값(초)", "평균(초)", "성공이 아닌 까닭"]
    top = T([""] * len(base), "group") + [(n if i == 0 else "", "group") for _, n in TOOLS for i in range(len(per))]; fn = [top, T(base + per * len(TOOLS), "head")]
    merges = [f"{col(len(base) + 1 + k * len(per))}1:{col(len(base) + (k + 1) * len(per))}1" for k in range(len(TOOLS))]
    for c in ids:
        p, m, i = points.get(c) or {}, cases[c], len(fn) + 1; pt = p.get("point") or {}
        row = [(num[c], "int")] + T([m["function"], m["project"], m["completeness"], pt.get("file")]) + [(pt.get("line"), "int"), (", ".join(pt.get("vars") or []), "text"), (p.get("reason") if not pt else None, "text")]
        for k, (t, _) in enumerate(TOOLS):
            rs = [by.get((c, t, l)) for l in LAPS]; ts = [r.get("t_s") if r else None for r in rs]; ok = [x for x in ts if x is not None]; s = len(base) + 1 + k * len(per); rng = f"{col(s)}{i}:{col(s + 2)}{i}"
            bad = [(l, "아직 재지 않음" if r is None else why(r)) for l, r in zip(LAPS, rs) if r is None or r["status"] != "ok"]
            txt = bad[0][1] if len(bad) == 3 and len({b for _, b in bad}) == 1 else "; ".join(f"{l}회 {b}" for l, b in bad)
            row += [(x, "num") for x in ts] + [(sum(bool(r) and r["status"] == "ok" for r in rs), "int"),
                    (F(f'IF(COUNT({rng})=0,"",MEDIAN({rng}))', statistics.median(ok) if ok else ""), "num"), (F(f'IF(COUNT({rng})=0,"",AVERAGE({rng}))', sum(ok) / len(ok) if ok else ""), "num"), (txt, "text")]
        fn.append(row)
    # 요약
    kinds = list(dict.fromkeys(STATUS.values())); used = [k for k in kinds if any(why(r) == k for r in rows)]; last = len(raw)
    sm = [T(["시간 측정 요약"], "title"), T(["수는 '잰 값 전부' 시트에서 셉니다. 시간은 성공과 '일부 변수만 읽음' 줄에만 있습니다."]), [], T(["도구", "회", "줄 수"] + used + ["시간이 있는 줄", "시간 평균(초)", "시간 합(초)"], "head")]
    R = lambda c: f"'{A}'!${c}$2:${c}${last}"
    for t, n in TOOLS:
        for l in LAPS:
            i = len(sm) + 1; rs = [r for r in rows if r["tool"] == t and r["lap"] == l]; ts = [r["t_s"] for r in rs if r.get("t_s") is not None]; q = f"{R('D')},$A{i},{R('A')},$B{i}"
            sm.append([(n, "text"), (l, "int"), (F(f"COUNTIFS({q})", len(rs)), "int")] + [(F(f"COUNTIFS({q},{R('H')},{col(4 + j)}$4)", sum(why(r) == k for r in rs)), "int") for j, k in enumerate(used)]
                      + [(F(f'COUNTIFS({q},{R("I")},">=0")', len(ts)), "int"), (F(f'IFERROR(AVERAGEIFS({R("I")},{q}),"")', sum(ts) / len(ts) if ts else ""), "num"), (F(f"SUMIFS({R('I')},{q})", sum(ts) if ts else 0), "num")])
    # 설명
    ex = [("잰 것", "디버거를 열어, 함수에서 마지막으로 실행된 볼 변수가 있는 줄에 멈춰, 그 줄을 실행하기 직전의 값을 모두 읽을 때까지의 시간. 루프 안의 줄은 뺀다."), ("횟수", "모든 함수를 한 바퀴씩 세 번 쟀다. 준비 회는 없다. 값을 버리거나 합치지 않았다."),
          ("가운데값·평균", "시간이 있는 회만으로 계산한다. '일부 변수만 읽음'도 시간이 있으므로 들어간다. 둘 가운데 무엇을 쓸지는 정해지지 않았다."), ("일부 변수만 읽음", "볼 변수 가운데 일부만 읽은 줄. 시간은 읽은 변수까지의 것이고 성공 횟수에 넣지 않는다."),
          ("60초 넘음", "60초 안에 값을 읽지 못해 끊은 줄. 시간은 비워 둔다."), ("볼 지점이 없음", "루프 밖에서 실행된 줄 가운데 볼 변수가 있는 줄이 없거나 실행 기록을 얻지 못한 함수."), ("대상이 아님(미지원 케이스)", "입력을 모두 만들 수 없어 시간 비교에서 뺀 함수."),
          ("(한 줄 뒤)", "그 줄 직전에는 값이 보이지 않아 한 줄 실행한 뒤에 읽은 값."), ("완전성", "full = 입력을 모두 채움, partial = 일부를 비움, unsupported = 미지원."), ("제안 디버거의 값", "[낮은 값, 높은 값] 은 가능한 값의 범위다.")]
    ex += [("도구 판: " + k, v) for k, v in (meta.get("tools") or {}).items()] + [("지점 파일 sha256", meta.get("points_sha256")), ("순서를 섞은 시드", meta.get("seed"))]
    return [("요약", sheet(sm, [28, 6, 9] + [13] * len(used) + [13, 13, 13], (0, 4))), ("함수별", sheet(fn, [7, 42, 34, 12, 34, 7, 26, 18] + [9, 9, 9, 9, 11, 9, 26] * 4, (2, 2), f"A2:{col(len(fn[1]))}{len(fn)}", merges)),
            (A, sheet(raw, [5, 7, 42, 25, 10, 9, 24, 24, 10, 12, 44, 50, 22, 40], (4, 1), f"A1:{col(len(raw[0]))}{len(raw)}")), ("설명", sheet([T(["항목", "뜻"], "head")] + [[(a, "wrap"), (b, "wrap")] for a, b in ex], [30, 110], (0, 1)))]


def main(a):
    o = {a[i]: a[i + 1] for i in range(0, len(a) - 1, 2)}; d = pathlib.Path(a[-1]); rows = [json.loads(l) for l in open(d / "rows.jsonl", encoding="utf-8")]; want = {r["case_id"] for r in rows}; cases = {}
    for p in (q for x in o["--cases"].split(",") for q in pathlib.Path(x).rglob("*__B0.json") if "_validate" not in q.parts):
        c = json.loads(p.read_text(encoding="utf-8"))
        if c["case_id"] in want: cases[c["case_id"]] = {"function": c["case_id"].split("::")[1].rsplit("#", 1)[0], "project": c["definition_id"].split("|")[0].split("/")[0], "completeness": c["completeness"]}
    miss = want - set(cases)
    if miss: sys.exit(f"케이스 파일이 없는 함수 {len(miss)}")
    write(o["--out"], build(rows, {p["case_id"]: p for p in map(json.loads, open(o["--points"], encoding="utf-8"))}, cases, json.loads((d / "meta.json").read_text(encoding="utf-8")))); print(o["--out"], "함수", len(want), "줄", len(rows))


def simtest(d):
    """지어낸 값으로 파일을 만든다 → 시험용. 결과와 다시 견줄 기대값도 적는다."""
    import random
    g = random.Random(1); rows, pts, cs = [], {}, {}
    for i in range(6):
        c = f"T::C{i}.f<&>(uint256)#B0"; cs[c] = {"function": f"C{i}.f<&>(uint256)", "project": "지어낸 프로젝트", "completeness": "full"}; pts[c] = {"point": None, "reason": "no_variable"} if i == 5 else {"point": {"file": "a.sol", "line": 9, "vars": ["x", "y"]}}
        for l in LAPS:
            for t, _ in TOOLS:
                st = "no_point" if i == 5 else "censored" if (i, t, l) == (1, "W3b", 2) else "F_COMPILE" if (i, t) == (2, "W3b") else "partial" if (i, t) == (3, "W1") else "ok"
                rows.append({"lap": l, "case_id": c, "tool": t, "pos": i, "tool_pos": 0, "start": "2026-12-18T21:00:00", "status": st, "t_s": round(g.uniform(1, 9), 6) if st in ("ok", "partial") else None, "elapsed_s": 1.5, "laps": {"compile": 0.5},
                             "reads": {"x": {"value": "5", "at": "before"}} if st == "ok" and t != "IQ" else None, "error": "C:\\Users\\someone\\x.sol: \x01깨짐" if st == "F_COMPILE" else None})
    write(pathlib.Path(d) / "sim.xlsx", build(rows, pts, cs, {"tools": {"forge": "1"}, "seed": "s"})); (pathlib.Path(d) / "sim.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8"); print("만듦", len(rows))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); a = sys.argv[1:]
    if a[:1] == ["simtest"] and len(a) == 2: sys.exit(simtest(a[1]))
    if len(a) != 7 or set(a[0:6:2]) != {"--out", "--points", "--cases"}: sys.exit(__doc__)
    main(a)
