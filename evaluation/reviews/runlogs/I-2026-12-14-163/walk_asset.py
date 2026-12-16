"""(LOG_impl I-163) 생성기 AST 걸음이 markAsRedeemed 에서 _owners 읽기를 보는가. 엔진 없음."""
import json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent; REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP
T = "QuillAudits-Amplify Smart Contract/contracts-d8af5f11f3b6ab59d09a56ebc229012900dc1cc8/protocol/contracts/Asset/Asset.sol"
DID = "QuillAudits-Amplify Smart Contract/contracts-d8af5f11f3b6ab59d09a56ebc229012900dc1cc8|" + T + "|Asset|1982:197:0"
man = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"][T]
root = SP.NORM / man["id"]; u = SP.unit_of(T)
a = AC.Ast(u.out, {rel: (root / rel).read_bytes() for rel in man["files"]})
w = AC.function_walk(a, DID, {o: r for r, o in man["files"].items()})
for k in ("reads", "read_paths", "pure_write_paths", "env_reads", "comparisons"):
    v = getattr(w, k, None)
    print(k, json.dumps(sorted(v) if isinstance(v, set) else v, default=str, ensure_ascii=False)[:600])
