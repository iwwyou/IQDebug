"""파일럿 밖에서 구현 세션이 개별로 본 함수 목록(확인 묶음 제외용). 읽기만 한다 — 엔진·생성기 실행 없음.
입력: index.json(build_index.py), 구현 세션 기록(아래 SRC). 출력: excluded_defs.txt · excluded_reasons.txt(같은 순서) · ambiguous.txt · summary.json
판정 규칙(문서화된 수동 표 포함):
  1. 언급 꼴 셋: `계약.함수`, 계약 `함수`(백틱), 회귀 시험 test_dataset_regressions 의 (타깃 부분 문자열, sig 접두) — 시험과 같은 해소 규칙.
  2. 그 (계약, 함수 이름)의 선정 정의가 하나뿐이고 파일럿이 아니면 → 확실(excluded). 단 NOT_SEEN 표(무늬 예·callee 목록·정적 집계 이름)는 애매로 보낸다.
  3. 정의가 여럿인데 파일럿 정의가 있으면 → 파일럿 쪽 언급으로 보고 뺀다(cases_v2·cases_b 는 파일럿 100 만 담는다, 확인함).
  4. 정의가 여럿이고 파일럿 정의가 없으면 → RESOLVE 표(프로젝트 단서)로 풀리면 확실, 아니면 애매.
"""
import json, os, re, sys, glob
ROOT, R = sys.argv[1], sys.argv[2]
os.chdir(ROOT)
idx = json.load(open(os.path.join(R, 'index.json'), encoding='utf-8'))
pairs = {}
for d, v in idx.items():
    pairs.setdefault((v['contract'], v['name']), []).append(d)

SRC = ['evaluation/reviews/LOG_impl.md', 'evaluation/KNOWN_ISSUES.md', 'evaluation/DECISIONS.md']
SRC += glob.glob('evaluation/*.md') + glob.glob('evaluation/Dataset/*.md')
SRC += glob.glob('temp/*.py') + glob.glob('temp/f0_tools/*.py')
SRC += ['engine_api.py'] + [p for d in ('Interpreter', 'Analyzer', 'Domain', 'Utils') for p in glob.glob(d + '/**/*.py', recursive=True)]
SRC += glob.glob('evaluation/Dataset/*.py')
SRC = sorted(set(s.replace(os.sep, '/') for s in SRC))

P1 = re.compile(r'(?<![A-Za-z0-9_$])([A-Za-z_$][A-Za-z0-9_$]*)\.([A-Za-z_$][A-Za-z0-9_$]*)(?![A-Za-z0-9_$])')
P2 = re.compile(r'(?<![A-Za-z0-9_$.])([A-Z][A-Za-z0-9_$]*)(?:\s*의)?\s+`([A-Za-z_$][A-Za-z0-9_$]*)(?:\(|`)')

# 개별로 본 것이 아니라 무늬 예·이름만 나온 것(애매로 보냄): 키 → 이유
NOT_SEEN = {
    'Address.functionCallWithValue': '모양 설명의 예(`…(target, data, 0)` 꼴)로만 나옴',
    'SafeMath.mul': '코드 주석의 일반 예(find_library_function)', 'SafeMath.sub': '코드 주석의 일반 예(overload 호출)',
    'TransferHelper.safeTransfer': '선정 파이프라인 기록의 "류" 표현',
    'ERC721.balanceOf': 'OZ 호출식 무늬 예(`ERC721.balanceOf(owner)` 를 부르는 쪽 해석)',
    'AniaStake.hasStakeWithRewards': '파일럿 함수의 외부 호출 목록에 callee 이름으로만 나옴',
    'CToken.getAccountSnapshot': '파일럿 함수의 외부 호출 목록에 callee 이름으로만 나옴',
    'Keep3rV2Oracle.updateable': '파일럿 함수의 외부 호출 목록에 callee 이름으로만 나옴',
    'ApeAllowanceModule._updateInterval': '정적 집계(storage 참조 파라미터 7 함수) 출력의 이름',
    'ERC20Snapshot._valueAt': '정적 집계 출력의 이름', 'ERC20Snapshot._updateSnapshot': '정적 집계 출력의 이름',
    'ERC20Snapshot._lastSnapshotId': '정적 집계 출력의 이름', 'VestingVault._syncVotingPower': '정적 집계 출력의 이름',
    'RewardsManager._deposit': '정적 집계 출력의 이름', 'RewardsManager._withdraw': '정적 집계 출력의 이름',
}
EXTRA_PAIRS = [('ERC20Snapshot', '_updateSnapshot', 'evaluation/DECISIONS.md'), ('ERC20Snapshot', '_lastSnapshotId', 'evaluation/DECISIONS.md'),
               ('RewardsManager', '_withdraw', 'evaluation/DECISIONS.md')]   # `A·B` 로 이어 써 P1 이 못 잡은 이름
# 정의가 여럿인데 기록의 단서로 풀리는 것: 키 → (줄에 있어야 할 단서, 타깃 경로에 있어야 할 글)
RESOLVE = {'ERC721.transferFrom': ('frax', 'frax'), 'ERC721._transfer': ('frax', 'frax'), 'ERC721._burn': ('frax', 'frax'),
           'ERC721.tokenOfOwnerByIndex': ('frax', 'frax'), 'ERC721.tokenByIndex': ('frax', 'frax')}

# 수동 추가(패턴이 못 잡은 이어 쓰기 `A`·`B` 와, 기록이 판을 밝힌 것): (단위, sig, 사유)
MANUAL = [
    ('ERC721_fefff26c', '_transfer(address,address,uint256)', 'evaluation/KNOWN_ISSUES.md:158 "frax ERC721 `transferFrom`·`_transfer`·`_burn`" (단위 = frax ERC721.sol)'),
    ('ERC721_fefff26c', '_burn(uint256)', 'evaluation/KNOWN_ISSUES.md:158 (frax ERC721 `_burn`), :159'),
    ('ERC721_fefff26c', 'tokenOfOwnerByIndex(address,uint256)', 'evaluation/KNOWN_ISSUES.md:153 "frax ERC721 `tokenByIndex`·`tokenOfOwnerByIndex` 통과"'),
    ('Multicall_9da7b2b0', 'multicall(bytes[])', 'evaluation/KNOWN_ISSUES.md:404 "`Multicall.multicall`(두 판, …)" — 두 판 모두'),
    ('Multicall_c590747b', 'multicall(bytes[])', 'evaluation/KNOWN_ISSUES.md:404 "`Multicall.multicall`(두 판, …)" — 두 판 모두'),
]
MANUAL_KEYS = {'Multicall.multicall', 'ERC721._burn'}   # 위 수동 항목이 대신하는 애매 키
hits = {}   # key → list of (src, line, text)
for s in SRC:
    try: lines = open(s, encoding='utf-8', errors='replace').read().splitlines()
    except Exception: continue
    for i, ln in enumerate(lines, 1):
        for P in (P1, P2):
            for m in P.finditer(ln):
                k = (m.group(1), m.group(2))
                if k in pairs:
                    hits.setdefault('%s.%s' % k, []).append((s, i, ln))
for c, n, s in EXTRA_PAIRS:
    lines = open(s, encoding='utf-8').read().splitlines()
    i = next(j for j, l in enumerate(lines, 1) if 'ERC20Snapshot._valueAt' in l)
    hits.setdefault('%s.%s' % (c, n), []).append((s, i, lines[i - 1]))

# 회귀 시험 (test_dataset_regressions CASES, 시험과 같은 해소: 처음 맞는 선정 파일, sig 접두)
REG = [("contracts/lib/ConsiderationPure.sol", "_applyCriteriaResolvers"), ("contracts/Harvester.sol", "getHarvestTransaction"),
       ("protocol/contracts/Liquidity/Lender.sol", "redeemInternal"), ("contracts/protocol/pool/Pool.sol", "mintUnbacked"),
       ("logic/BridgeLogic.sol", "mintUnbacked"), ("2d21bcc62d7a5b770a1f0ed1cf31eca/contracts/utils/Counters.sol", "decrement"),
       ("StableDebtToken.sol", "mint("), ("StableDebtToken.sol", "burn(")]
tf = json.load(open('evaluation/Dataset/target_functions.json', encoding='utf-8'))
files = [r for r in tf['files'] if r.get('stage') == 'selected']
certain = {}   # def → list of reasons
def add(d, why):
    certain.setdefault(d, [])
    if why not in certain[d]: certain[d].append(why)
for tsub, sig in REG:
    r = next(r for r in files if tsub.lower() in r['target'].lower())
    for f in r['functions']:
        if f['selected'] and f['sig'].startswith(sig) and not idx[f['definition_id']]['pilot']:
            add(f['definition_id'], 'temp/test_dataset_regressions.py CASES (%s, %s) — F0 워커로 그 함수만 돌리는 회귀 시험' % (tsub, sig))

for u, sig, why in MANUAL:
    ds = [d for d, v in idx.items() if v['unit'] == u and v['sig'] == sig]
    assert len(ds) == 1 and not idx[ds[0]]['pilot'], (u, sig, ds)
    add(ds[0], why)
amb = []
for k, hs in sorted(hits.items()):
    if k in MANUAL_KEYS: continue
    c, n = k.split('.', 1)
    ds = pairs[(c, n)]
    np_ = [d for d in ds if not idx[d]['pilot']]
    if not np_: continue
    where = sorted({'%s:%d' % (s, i) for s, i, _ in hs})
    wshort = ', '.join(where[:4]) + (' 외 %d' % (len(where) - 4) if len(where) > 4 else '')
    if k in NOT_SEEN:
        amb.append((k, [idx[d]['unit'] + ' ' + idx[d]['sig'] for d in np_], NOT_SEEN[k], wshort)); continue
    if len(ds) == 1:
        add(ds[0], '기록에 함수 이름으로 나옴: ' + wshort); continue
    if len(ds) > len(np_):
        continue   # 규칙 3: 파일럿 정의가 있으면 파일럿 쪽 언급
    if k in RESOLVE:
        cue, tgt = RESOLVE[k]
        if any(cue in t.lower() for _, _, t in hs):
            rs = [d for d in ds if tgt in idx[d]['target'].lower()]
            if len(rs) == 1:
                add(rs[0], '기록에 "%s" 단서와 함께 나옴: %s' % (cue, wshort)); continue
    amb.append((k, [idx[d]['unit'] + ' ' + idx[d]['sig'] for d in np_], '같은 이름 정의 %d 개(파일럿 아님) — 어느 것인지 기록에 없음' % len(np_), wshort))

order = sorted(certain, key=lambda d: (idx[d]['unit'], idx[d]['sig']))
open(os.path.join(R, 'excluded_defs.txt'), 'w', encoding='utf-8', newline='\n').write(''.join(d + '\n' for d in order))
open(os.path.join(R, 'excluded_reasons.txt'), 'w', encoding='utf-8', newline='\n').write(
    ''.join('%s | %s.%s | %s\n' % (idx[d]['unit'], idx[d]['contract'], idx[d]['sig'], ' / '.join(certain[d])) for d in order))
with open(os.path.join(R, 'ambiguous.txt'), 'w', encoding='utf-8', newline='\n') as f:
    for k, defs, why, w in amb:
        f.write('%s | %s | 출처 %s | 정의: %s\n' % (k, why, w, '; '.join(defs)))
units_pilot = {v['unit'] for v in idx.values() if v['pilot']}
sib = [d for d, v in idx.items() if not v['pilot'] and v['unit'] in units_pilot]
json.dump({'n_sources': len(SRC), 'n_excluded': len(order), 'n_ambiguous_keys': len(amb),
           'nonpilot_in_pilot_units': len(sib), 'n_pilot_units': len(units_pilot)},
          open(os.path.join(R, 'summary.json'), 'w', encoding='utf-8'), indent=1)
print(len(SRC), len(order), len(amb), len(sib), len(units_pilot))
