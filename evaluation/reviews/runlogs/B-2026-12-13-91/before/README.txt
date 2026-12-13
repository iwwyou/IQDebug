B-2026-12-13-91 판 보존 — B-88·B-89 하네스 판 변경 전 파일과 옛 측정 도구(다시 만들어 해시 확인한 사본)

case_v2.py      0074ee11bf37  (B-0 전)
exec_record.py  1ae8c5b30077  (투영 추적기 전, structLog trace_call)
mem_probe.py    23f75abdccda  (B-82 측정 판, 투영 형식 맞춤 전)
proj_probe.py   384f79eab1c2  (B-86 탐침 판, 합성 확장 전)
그 판과 같이 쓴 run_exec_v2.py 37cd36ef25df · common.py 50096fa4d71f 는 아직 바뀌지 않았다(바뀌면 그때 여기에 복사한다).

다시 만든 방법: 지금 파일에서 B-88·B-89·B-86 이후 바뀐 부분을 원래 글로 되돌리고(줄 끝 CRLF·LF 둘 다 시도) sha256 앞 12 자리가 기록과 같은 것만 남겼다.

실행: 파일들은 자기 위치 기준 경로(HERE/../..)를 쓰므로 여기서 바로 돌릴 수 없다. 작업 사본(예: git worktree 의 evaluation/baselines/harness/)에
이 파일들을 같은 이름으로 덮어쓴 뒤, REPRO_baseline.csv 의 command 를 그 사본에서 친다.
