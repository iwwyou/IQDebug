"""sweep 실행 중 메모리 기록(B-2026-12-14-05). psutil 없이 — 시스템 전체(GlobalMemoryStatusEx)와 python.exe 작업 집합 합(tasklist).
python.exe 합에는 다른 세션의 python 도 섞일 수 있다(구현 세션 동결 중이라 작다고 보지만 구별하지 못한다).
사용: python mem_sampler.py <출력 jsonl> <멈춤 파일> [간격 초=15]  — 멈춤 파일이 생기면 끝낸다."""
import csv, ctypes, io, json, os, subprocess, sys, time


class MS(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def sysmem():
    m = MS(); m.dwLength = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ullTotalPhys, m.ullAvailPhys


def py_ws():
    out = subprocess.run(["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq python.exe"], capture_output=True, text=True).stdout
    tot, n = 0, 0
    for row in csv.reader(io.StringIO(out)):
        if len(row) >= 5 and row[0].lower() == "python.exe":
            kb = int(row[4].replace(",", "").replace(".", "").split()[0])
            tot += kb * 1024; n += 1
    return tot, n


out, stop = sys.argv[1], sys.argv[2]
iv = float(sys.argv[3]) if len(sys.argv) > 3 else 15
with open(out, "a", encoding="utf-8") as f:
    while not os.path.exists(stop):
        tp, av = sysmem(); pw, pn = py_ws()
        f.write(json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "sys_used_gb": round((tp - av) / 2**30, 3),
                            "sys_total_gb": round(tp / 2**30, 3), "python_ws_gb": round(pw / 2**30, 3), "python_n": pn}) + "\n")
        f.flush()
        time.sleep(iv)
