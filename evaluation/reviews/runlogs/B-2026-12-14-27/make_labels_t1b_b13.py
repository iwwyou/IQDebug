"""t1b_b13(d2-b.13 재실행) 최종 판정(B-2026-12-14-24, B-2026-12-14-27 에서 ConsiderationInternal 을 사용자 결정으로 ⑦ 로 바꿈). t1b 최종 판정(labels_t1b_final)에서 exit 꼴이 같은 케이스는 이어 쓰고,
꼴이 바뀐 ERC721.safeTransferFrom 둘은 ②(판정 기준 보충 (나): 빈 반환 nonview_return·extcodesize 빈칸 → mock 수신자 동작)로 둔다 —
baseline 판단에 검증 세션이 VERIFY_B-2026-12-14-23 §2 로 동의(독립 판정은 열지 않음, t1b 재실행은 묶음 수 밖).
H 실패(⑦)·정상은 stop_causes.status 가 자동으로 정한다. 사용: python make_labels_t1b_b13.py <옛 최종 판정> <출력>"""
import collections, hashlib, json, os, sys
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness"))
sys.path.insert(0, H)
import stop_causes as S
old_p, out_p = sys.argv[1:3]
old = json.load(open(old_p, encoding="utf-8"))["labels"]
rows = [json.loads(l) for l in open(os.path.join(H, "results", "exec", "t1b_b13.jsonl"), encoding="utf-8")]
NEW = {"ERC721_11a83c96::ERC721.safeTransferFrom(address,address,uint256,bytes)#B0",
       "ERC721_60ccc710::ERC721.safeTransferFrom(address,address,uint256)#B0"}
# t1b_hfix3(H-b)로 H1 을 지난 뒤 새 자리에서 멈춘 함수 — t1b 최종 판정 때는 ⑦ 이어서 판정이 없었다. 사용자 결정 ⑦(B-2026-12-14-27).
PENDING = {"ConsiderationInternal_1aec7f11::ConsiderationInternal._prepareBasicFulfillmentFromCalldata(struct BasicOrderParameters,enum OrderType,enum ItemType,enum ItemType,address,enum ItemType)#B0":
           {"class": "⑦", "why": "하네스 감싸개 호출 탓(H 단계는 통과) — _assertValidBasicOrderParameterOffsets(ConsiderationPure 1397 줄): assembly 로 calldataload(0x04)==0x20·calldataload(0x224)==0x240 등 원래 외부 입구 fulfillBasicOrder 의 calldata 배치를 검사한다. internal 대상이라 하네스 감싸개 __exposed 로 부르므로 calldata 배치가 달라 거짓 — 원인은 입력이 아니라 하네스의 호출 방식이다. 판정 기준 보충 (라)",
            "src": "사용자 결정(검증 세션 전달, B-2026-12-14-27) — baseline 처음 판단 ⑧ 을 바꿈"}}
labels, carried = {}, 0
for r in rows:
    cid = r["case_id"]
    if any(not v["ok"] for v in (r.get("H") or {}).values()) or (r.get("exit") or {}).get("kind") == "normal":
        continue
    shp = S.exit_shape(r)
    if cid in NEW:
        labels[cid] = {"class": "②", "why": "_checkOnERC721Received 의 try IERC721Receiver(to).onERC721Received 에서 revert: to = a2 는 env 기본 mock 주소(isContract 의 extcodesize 빈칸 yul_world_read), onERC721Received 반환 빈칸(nonview_return) → mock 응답으로 revert — 판정 기준 보충 (나)",
                       "src": "baseline, 검증 동의(VERIFY_B-2026-12-14-23 §2)", "exit": shp}
    elif cid in PENDING:
        labels[cid] = dict(PENDING[cid], exit=shp)
    elif cid in old and old[cid]["exit"] == shp:
        labels[cid] = dict(old[cid]); carried += 1
    elif (r.get("exit") or {}).get("kind") == "panic" and (r.get("exit") or {}).get("cause") == "target":
        continue                                  # 자동 판정(PANIC_AUTO)
    else:
        raise SystemExit(f"판정이 없다: {cid} {shp}")
st = [s for r in rows for s in S.status([r], labels)]
dist = collections.Counter(s["class"] if s["state"] == "stopped" else s["state"] for s in st)
assert not [s for s in st if s.get("by") == "needs_label" or s.get("stale_label")]
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
body = {"tool": S.TOOL_VERSION, "run": "t1b_b13", "jsonl_sha256_12": sha(os.path.join(H, "results", "exec", "t1b_b13.jsonl")),
        "carried_from": {"file": os.path.basename(old_p), "sha256_12": sha(old_p), "n": carried}, "n": len(labels),
        "distribution": dict(sorted(dist.items())), "labels": labels}
with open(out_p, "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(json.dumps({k: body[k] for k in ("n", "carried_from", "distribution")}, ensure_ascii=False))
