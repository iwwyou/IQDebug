"""시간 실험의 묶음 나누기(사용자 결정 2026-12-22 "응 너가 제안한대로 가자", B-2026-12-15-284) — 850 함수를 씨앗을 고정한 무작위로 비슷한 크기의 K 묶음으로 나눈다.
밤마다 한 묶음을 세 바퀴 잰다(묶음 안의 차례 섞기·도구 차례 돌리기는 run_time 그대로).
usage(저장소 뿌리): .venv/Scripts/python.exe evaluation/baselines/timing/split_groups.py --ids IDS --out DIR [--k 4]
  나누는 법: id 를 정렬한 뒤 random.Random(int(sha256(SEED))) 로 섞고, 섞은 차례의 i 번째를 i mod K 번 묶음에 넣는다(크기 차이 ≤ 1).
  출력: DIR/g1.txt … gK.txt(한 줄에 id 하나, 정렬) — 함수 목록이 들어 있으므로 DIR 은 sealed/ 아래여야 한다. 화면에는 묶음마다 개수와 sha256 앞 16 자만 낸다.
  같은 입력이면 같은 묶음이 나온다(파일이 이미 있으면 내용이 같은지 견주고, 다르면 멈춘다)."""
import argparse, hashlib, pathlib, random, sys
SEED = "IQDebug timing groups 2026-12-22"


def split(ids, k):
    ids = sorted(ids)
    random.Random(int(hashlib.sha256(SEED.encode()).hexdigest(), 16)).shuffle(ids)
    return [sorted(ids[i::k]) for i in range(k)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ids", required=True); ap.add_argument("--out", required=True); ap.add_argument("--k", type=int, default=4)
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    if "sealed" not in out.resolve().parts: raise SystemExit("함수 목록은 sealed/ 아래에만 쓴다")
    ids = [l.strip() for l in pathlib.Path(a.ids).read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(ids) == len(set(ids)), "id 가 겹친다"
    gs = split(ids, a.k)
    assert sorted(x for g in gs for x in g) == sorted(ids)
    out.mkdir(parents=True, exist_ok=True)
    for i, g in enumerate(gs, 1):
        body = ("\n".join(g) + "\n").encode("utf-8"); f = out / f"g{i}.txt"
        if f.exists() and f.read_bytes() != body: raise SystemExit(f"{f.name} 가 이미 있고 내용이 다르다 — 지우지 말고 새 폴더에")
        f.write_bytes(body)
        print(f"g{i}", len(g), hashlib.sha256(body).hexdigest()[:16])
    print("전체", len(ids), "씨앗", SEED)


if __name__ == "__main__":
    main()
