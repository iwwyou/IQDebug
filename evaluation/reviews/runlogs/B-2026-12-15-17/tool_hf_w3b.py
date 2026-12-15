"""(B-2026-12-15-17) W3b(inject_v2.w3b)와 같은 Hardhat 설정 꼴(HH_CONFIG, initialDate = 목표 시각 − 번호 − 3600)로 노드를 띄워,
목표 시각 1700000000 블록에서 CLZ(Osaka)·MCOPY(Cancun) 코드가 실행되는지 본다. 작업 폴더는 C.WORK 아래(node_modules 를 찾게).
사용: python tool_hf_w3b.py <harness 폴더>"""
import datetime, os, sys
sys.path.insert(0, sys.argv[1])
sys.dont_write_bytecode = True
import common as C, inject_v2 as I
d = os.path.join(C.WORK, "_hf_probe_B-2026-12-15-17")
os.makedirs(os.path.join(d, "scripts"), exist_ok=True)
ts, num = 1700000000, 1
init = datetime.datetime.fromtimestamp(ts - num - 3600, datetime.timezone.utc).isoformat()
open(os.path.join(d, "hardhat.config.mjs"), "w", encoding="utf-8").write(I.HH_CONFIG.format(chain=1, gaslimit=30000000, initial_date=init))
open(os.path.join(d, "package.json"), "w", encoding="utf-8").write('{"name":"hfprobe","private":true,"type":"module"}\n')
js = """import { network } from "hardhat";
const { provider } = await network.create();
const rq = (method, params) => provider.request({ method, params });
const CODES = { CLZ: "0x60011e60005260206000f3", MCOPY: "0x6000600060005e60206000f3" };
const T = "0x00000000000000000000000000000000000000c1";
await rq("evm_setNextBlockTimestamp", ["0x" + (%d).toString(16)]);
await rq("evm_mine", []);
const blk = await rq("eth_getBlockByNumber", ["latest", false]);
console.log("block", Number(BigInt(blk.number)), Number(BigInt(blk.timestamp)));
for (const [k, code] of Object.entries(CODES)) {
  await rq("hardhat_setCode", [T, code]);
  try { const r = await rq("eth_call", [{ to: T, data: "0x", gas: "0x186a0" }, "latest"]); console.log(k, "ok", r.slice(0, 10)); }
  catch (e) { console.log(k, "error", String(e.message).slice(0, 120)); }
}
""" % ts
open(os.path.join(d, "scripts", "hf.js"), "w", encoding="utf-8").write(js)
cli = os.path.join(C.WORK, "node_modules", "hardhat", "dist", "src", "cli.js")
rc, out, sec = C.run(["node", cli, "run", "scripts/hf.js", "--network", "sim", "--config", "hardhat.config.mjs"], cwd=d, timeout=300)
print("rc", rc, "dir", os.path.relpath(d, sys.argv[1]))
print("\n".join(l for l in out.splitlines() if l.startswith(("block", "CLZ", "MCOPY")) or "rror" in l)[-1500:])
