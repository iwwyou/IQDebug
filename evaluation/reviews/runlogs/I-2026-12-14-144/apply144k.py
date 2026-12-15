import sys
sys.path.insert(0, r"C:/Users/isjeon/AppData/Local/Temp/claude/s/148714511552/scratchpad")
from ed104a_lib import edit
o_h = "### I39. callee 안에서 지역 storage 포인터를 다른 지역 포인터로 묶으면(`Q storage r = p;`) 그 포인터를 거친 접근이 버려진다 (2026-12-12) — ⏸ 보류"
n_h = "### I39. 지역 storage 포인터를 다른 지역 포인터(의 접근)로 묶으면(`Q storage r = p;`, `R storage r = p.rs[u];`) 그 포인터를 거친 접근이 버려진다 (2026-12-12) — ✅ 2026-12-15"
o_b = "고치려면 포인터 묶음을 포인터의 묶음으로 이어야 한다(D2-30 (b) 의 합집합을 전이적으로). 파일럿·전체 데이터셋 감사에서 건수를 보고 정한다."
n_b = (o_b + "\n\n"
"(2026-12-15 정정, LOG_impl I-143) 위의 \"대상 함수(깊이 0)에서는 이 꼴이 아니다\" 는 틀렸다. 깊이 0 에서는 라벨이 지역 이름 그대로(`proposal.receipts[voter]`)라 "
"뿌리 분류가 없어(classify None) 역시 묶음이 빠진다. 감사 v6 의 dropped 19 중 GovernorAlpha 6·GovernorBravoDelegate 4 가 이 꼴(`Proposal storage proposal = proposals[proposalId]; "
"Receipt storage receipt = proposal.receipts[voter];`)이고, 깊이 0 인 _castVote·castVoteInternal 대상도 칸이 없었다. 칸 없는 receipt.hasVoted 를 엔진은 [0,1](⊤)로 읽었다(건전, 입력 자리 없음).\n\n"
"**해결 (2026-12-15, 사용자 결정 \"고친다 (추천)\", DECISIONS 27-64, LOG_impl I-144).** `pointer_bindings` 가 오른쪽 뿌리가 다른 지역 포인터인 묶음을 미뤄 두었다가 "
"그 포인터의 묶음마다 치환해 다시 옮긴다. 옮길 수 없으면 뿌리 전체 칸(G2)이다. 서로 닿는 순환(`r = p; p = r;`)만 예전처럼 버려짐으로 남아 감사가 잡는다. "
"회귀 `test_slot_audit` alias(기대값 뒤집음)·gv(깊이 0)·gvc(callee)·gu(G2)·cy(순환). 생성기 d2-b.16.")
edit("evaluation/KNOWN_ISSUES.md", [(o_h, n_h), (o_b, n_b)])
print("ok")
