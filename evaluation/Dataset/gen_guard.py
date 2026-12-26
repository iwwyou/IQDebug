# -*- coding: utf-8 -*-
"""(baseline B-2026-12-15-504) gen24 시험·도구가 gen24 생성기를 부르는지 지킨다.

까닭(B-502 결함 (나)): 시험은 sys.path[:0] = [GEN, <엔진>/evaluation/Dataset, <엔진>] 로 gen24 를 맨 앞에 두지만,
엔진 쪽 evaluation/Dataset/f0_measure.py(51–53 행)가 `if p not in sys.path: sys.path.insert(0, p)` 로 경로를 글로 견준다.
엔진 폴더를 다른 글 꼴(사선·대소문자·끝 사선)로 받으면 같은 폴더를 '없다' 고 보고 엔진 쪽 Dataset 을 gen24 앞에 끼우고,
그 뒤의 `import make_cases` 가 엔진 사본의 옛 생성기를 조용히 부른다.
  engine_root(default): 엔진 폴더 글을 디스크의 꼴(pathlib resolve — 역사선·실제 대소문자)로. f0_measure 가 견주는 글
      str(Path(__file__).resolve().parents[1]) 과 같은 꼴이어야 앞에 다시 끼워지지 않는다. (normcase 는 소문자로 바꿔 그 비교와 어긋나므로
      sys.path 에 넣는 글에는 쓰지 않는다.)
  check_generator(gen): 생성기 모듈 다섯(make_cases·gen_cases·base_point·ast_conds·key_compare)을 불러 각 __file__ 의 폴더가 gen 인지
      os.path.normcase(os.path.abspath(…)) 로 견주고, 하나라도 아니면 SystemExit 로 바로 멈춘다(경로 글이 어떤 꼴이든, 다른 모듈이
      sys.path 를 어떻게 바꾸든 틀린 생성기를 조용히 부르지 않게)."""
import importlib
import os
import pathlib

GEN_MODULES = ("make_cases", "gen_cases", "base_point", "ast_conds", "key_compare", "z3_ast")   # z3_ast: B-2026-12-15-509 부터 gen24 판


def engine_root(default):
    return str(pathlib.Path(os.environ.get("IQ_ENGINE_ROOT") or default).resolve())


def _norm(p):
    return os.path.normcase(os.path.abspath(p))


def check_generator(gen):
    g = _norm(gen)
    bad = []
    for name in GEN_MODULES:
        m = importlib.import_module(name)
        if _norm(os.path.dirname(m.__file__)) != g:
            bad.append((name, m.__file__))
    if bad:
        raise SystemExit("생성기 모듈이 %s 밖에서 왔다(sys.path 차례가 바뀜, B-2026-12-15-504) — %s" % (gen, bad))
    return [n for n in GEN_MODULES]
