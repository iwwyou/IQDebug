"""메모리 측정용 감싸개(B-2026-12-12-82) — run_exec_v2.main() 을 그대로 부르되, 하네스 파일은 고치지 않고 실행 중에만 덧씌운다.

사용: .venv/Scripts/python.exe -u evaluation/baselines/harness/mem_probe.py --limit-gb 4 -- <run_exec_v2 인자들>
기록(results/exec/<--out>.):
  mem.jsonl  1 초마다 이 python 과 이 실행이 띄운 anvil 의 작업 집합(working set)·private bytes, 시스템 가용 메모리
  rpc.jsonl  debug_traceCall 한 번마다 tracer 종류(structLog·proj·callTracer…)·응답 바이트·단계 수·걸린 시간, analyze_trace 시간
  probe.json 요약: 프로세스별 최고 작업 집합, 합의 최고값, 끊었는지
끊기: 이 python + 이 실행의 anvil 작업 집합 합이 --limit-gb 를 넘으면 그 anvil 들만 죽이고 종료 코드 3 으로 멈춘다.
이 파일은 HARNESS_FILES 에 들지 않는다(측정 도구일 뿐 하네스 판에 넣지 않는다).
"""
import ctypes
import ctypes.wintypes as W
import json
import os
import sys
import threading
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C          # noqa: E402
import exec_record as X     # noqa: E402
import run_exec_v2 as R     # noqa: E402


class PMC(ctypes.Structure):
    _fields_ = [("cb", W.DWORD), ("PageFaultCount", W.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t), ("PrivateUsage", ctypes.c_size_t)]


class MSX(ctypes.Structure):
    _fields_ = [("dwLength", W.DWORD), ("dwMemoryLoad", W.DWORD), ("ullTotalPhys", ctypes.c_uint64),
                ("ullAvailPhys", ctypes.c_uint64), ("ullTotalPageFile", ctypes.c_uint64),
                ("ullAvailPageFile", ctypes.c_uint64), ("ullTotalVirtual", ctypes.c_uint64),
                ("ullAvailVirtual", ctypes.c_uint64), ("ullAvailExtendedVirtual", ctypes.c_uint64)]


K32 = ctypes.WinDLL("kernel32", use_last_error=True)
PSAPI = ctypes.WinDLL("psapi", use_last_error=True)
K32.OpenProcess.restype = W.HANDLE
PSAPI.GetProcessMemoryInfo.argtypes = [W.HANDLE, ctypes.POINTER(PMC), W.DWORD]


def mem_of(pid):
    h = K32.OpenProcess(0x1000 | 0x0010, False, pid)   # QUERY_LIMITED_INFORMATION | VM_READ
    if not h:
        return None
    try:
        m = PMC()
        m.cb = ctypes.sizeof(PMC)
        if not PSAPI.GetProcessMemoryInfo(h, ctypes.byref(m), m.cb):
            return None
        return {"ws": m.WorkingSetSize, "peak_ws": m.PeakWorkingSetSize, "private": m.PrivateUsage}
    finally:
        K32.CloseHandle(h)


def avail_phys():
    s = MSX()
    s.dwLength = ctypes.sizeof(MSX)
    K32.GlobalMemoryStatusEx(ctypes.byref(s))
    return s.ullAvailPhys


def main():
    argv = sys.argv[1:]
    sep = argv.index("--")
    own, rest = argv[:sep], argv[sep + 1:]
    limit = float(own[own.index("--limit-gb") + 1]) * 1024 ** 3
    out = rest[rest.index("--out") + 1]
    base = os.path.join(C.RESULTS, "exec", out)
    f_mem = open(base + ".mem.jsonl", "w", encoding="utf-8")
    f_rpc = open(base + ".rpc.jsonl", "w", encoding="utf-8")
    t_start = time.perf_counter()
    anvils = []                       # 이 실행이 띄운 anvil Popen
    peak = {}                         # pid → 최고 작업 집합(자체 PeakWorkingSetSize 포함)
    state = {"peak_sum": 0, "killed": False, "stage": "start"}
    lock = threading.Lock()

    def now():
        return round(time.perf_counter() - t_start, 3)

    def write(fh, d):
        with lock:
            fh.write(json.dumps(d, ensure_ascii=False) + "\n")
            fh.flush()

    # --- anvil 등록
    orig_enter = C.Anvil.__enter__

    def enter(self):
        r = orig_enter(self)
        anvils.append(self.p)
        write(f_rpc, {"t": now(), "event": "anvil_start", "pid": self.p.pid})
        return r
    C.Anvil.__enter__ = enter

    # --- debug_traceCall 응답 바이트·단계 수·시간
    orig_rpc = C.rpc

    def rpc(url, method, params):
        if method != "debug_traceCall":
            return orig_rpc(url, method, params)
        tracer = (params[2] or {}).get("tracer", "structLog") if len(params) > 2 else "structLog"
        if tracer == X.PROJ_TRACER:          # 투영 추적기(B-3′, B-2026-12-13-88) — JS 본문 대신 이름으로 남긴다
            tracer = "proj"
        elif tracer.lstrip().startswith("{"):
            tracer = "js_other"
        state["stage"] = f"rpc:{tracer}"
        t0 = time.perf_counter()
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:      # common.rpc 와 같은 60 초
                raw = r.read()
        except Exception as e:
            write(f_rpc, {"t": now(), "event": "trace", "tracer": tracer, "error": repr(e)[:200],
                          "sec": round(time.perf_counter() - t0, 3)})
            raise
        t1 = time.perf_counter()
        d = json.loads(raw)
        t2 = time.perf_counter()
        rec = {"t": now(), "event": "trace", "tracer": tracer, "bytes": len(raw),
               "sec_rpc": round(t1 - t0, 3), "sec_parse": round(t2 - t1, 3)}
        del raw
        if "error" in d:
            rec["error"] = str(d["error"])[:200]
            write(f_rpc, rec)
            raise RuntimeError(f"{method}: {d['error']}")
        res = d["result"]
        if isinstance(res, dict) and "structLogs" in res:
            rec["steps"] = len(res["structLogs"])
            rec["max_stack"] = max((len(s.get("stack") or []) for s in res["structLogs"]), default=0)
        elif isinstance(res, dict) and "steps" in res:      # 투영: stack 은 필요한 것만이라 max_stack 은 남기지 않는다
            rec["steps"] = len(res["steps"])
        write(f_rpc, rec)
        state["stage"] = "harness"
        return res
    C.rpc = rpc

    # --- analyze_trace 시간
    orig_an = X.analyze_trace

    def analyze(tr, *a, **k):
        state["stage"] = "analyze_trace"
        t0 = time.perf_counter()
        r = orig_an(tr, *a, **k)
        write(f_rpc, {"t": now(), "event": "analyze_trace", "steps": len(tr.get("structLogs", [])),
                      "sec": round(time.perf_counter() - t0, 3)})
        state["stage"] = "harness"
        return r
    X.analyze_trace = analyze

    # --- 1 초 표본·끊기
    stop = threading.Event()
    me = os.getpid()

    def sampler():
        while not stop.is_set():
            pids = [("python", me)] + [("anvil", p.pid) for p in anvils if p.poll() is None]
            row = {"t": now(), "stage": state["stage"], "avail_phys": avail_phys(), "procs": {}}
            total = 0
            for name, pid in pids:
                m = mem_of(pid)
                if m is None:
                    continue
                row["procs"][f"{name}:{pid}"] = m
                total += m["ws"]
                peak[f"{name}:{pid}"] = max(peak.get(f"{name}:{pid}", 0), m["ws"], m["peak_ws"])
            row["ws_sum"] = total
            state["peak_sum"] = max(state["peak_sum"], total)
            write(f_mem, row)
            if total > limit and not state["killed"]:
                state["killed"] = True
                for p in anvils:
                    if p.poll() is None:
                        p.kill()
                finish()
                print(f"KILLED: ws_sum {total / 1024 ** 3:.2f} GB > limit at t={row['t']} stage={row['stage']}", flush=True)
                os._exit(3)
            stop.wait(1.0)

    def finish():
        summary = {"limit_gb": limit / 1024 ** 3, "killed": state["killed"], "wall_s": now(),
                   "peak_ws_by_proc": peak, "peak_ws_sum": state["peak_sum"], "last_stage": state["stage"]}
        with open(base + ".probe.json", "w", encoding="utf-8") as fp:
            json.dump(summary, fp, ensure_ascii=False, indent=1)
        with lock:
            f_mem.flush(); f_rpc.flush()

    th = threading.Thread(target=sampler, daemon=True)
    th.start()
    sys.argv = [os.path.join(HERE, "run_exec_v2.py")] + rest
    try:
        R.main()
    finally:
        stop.set()
        th.join(timeout=3)
        finish()
        print("probe: " + open(base + ".probe.json", encoding="utf-8").read(), flush=True)


if __name__ == "__main__":
    main()
