# -*- coding: utf-8 -*-
"""칸 이름 안의 상수식 접기와 정수 글 꼴 — 칸 도출(Analyzer/StartFlow)과 입력 생성기(evaluation/Dataset/ast_conds.render)가 함께 쓴다.
(2026-12-24, 사용자 "응 그렇게 고치고 상수식 접기도 같이 해줘" — VERIFY_I §80·§81, DECISIONS 57 의 Utils/StringLit 과 같은 꼴: 두 쪽이 한 함수)

규칙
  (가) 접은 값의 글 = 10진 정수(음수는 앞에 `-`).
  (나) 연산자 없는 정수 리터럴: 10진 꼴(1e3·1_000·1 ether)은 파서가 이미 10진으로 적는다(visitLiteralExp). 16진(0x10)은 정수 타입 자리
       — 정수 열쇠(mapping 열쇠 타입이 정수·배열 index)와 정수 타입 연산의 피연산자 — 에서만 10진으로 적는다(norm_int). 주소(40 자리)·bytesN
       열쇠의 리터럴은 지금 정규형 그대로.
  (다) 부분식마다 아래에서 위로 접는다 — 연산 노드의 두 피연산자 글이 모두 정수일 때 그 노드를 접는다(`a[i + (1 + 1)]` → `a[i + 2]`).
       순서를 바꾸는 접기(`i + 1 + 1` → `i + 2`)·항등식(`0 + x` → `x`)은 하지 않는다.
  (라) 이름 있는 constant 는 이름 그대로(DECISIONS 27-16 — 칸 글의 constant 는 이름) — `KC + 1` 은 접지 않는다. 리터럴로 묶인 callee 파라미터
       (`m[i + 1]`, i = 0)는 글이 "0" 이므로 그 연산 노드의 타입으로 접힌다.
  (마) 타입 규칙: 연산 노드의 정적 타입(uintN·intN, `uint`·`int` = 256)으로 계산한다. 결과가 범위 밖(넘침 — checked 면 되돌림, unchecked 면 감김)·
       0 으로 나눔·음수 시프트 양이면 접지 않는다(글 그대로) — 그래서 checked·unchecked 를 가리지 않아도 접은 값이 같다. 시프트는 Solidity 가
       넘침을 검사하지 않으므로 타입 폭으로 자른다(부호 있는 >> 는 내림). 부호 있는 / 는 0 쪽으로 자르고 % 의 부호는 왼쪽을 따른다.
       타입을 모르거나 정수가 아니면 접지 않는다. 비교·논리 연산(bool)은 접지 않는다.
       소스에서 두 피연산자가 모두 리터럴인 노드는 solc 의 int_const(임의 정밀) 규칙이다 — + - * / % ** 는 파서가 유리수로 이미 접고
       (EnhancedSolidityVisitor._fold_literals), 비트·시프트·단항 ~ 는 여기서 exact=True 로(범위 없이) 접는다.
  (바) 중첩(`a[b[0 + 1]]`)·멤버 사슬은 열쇠마다 따로 — 위 규칙이 안쪽 열쇠에도 그대로 쓰인다."""
import re

_INT = re.compile(r"-?(?:0[xX][0-9a-fA-F]+|[0-9]+)")
_HEX = re.compile(r"0[xX][0-9a-fA-F]+")
_ITY = re.compile(r"(u?)int(\d*)")
_SHIFT = ("<<", ">>")
_BIT = ("&", "|", "^")
_ARITH = ("+", "-", "*", "/", "%", "**")
MAX_EXP = 4096          # 리터럴끼리 거듭제곱·시프트의 상한(그보다 크면 접지 않는다 — 글 그대로)


def int_type(ty):
    """타입 글('uint256'·'int8'·'uint') → (부호 있음, 폭) | None."""
    m = _ITY.fullmatch(str(ty or "").strip())
    if not m:
        return None
    bits = int(m.group(2) or 256)
    return (m.group(1) == "", bits) if 8 <= bits <= 256 and bits % 8 == 0 else None


def int_value(txt):
    """정수 리터럴 글('16'·'0x10'·'-1') → int | None. 40 자리 16진은 주소라 None."""
    t = str(txt)
    if not _INT.fullmatch(t):
        return None
    neg = t.startswith("-")
    body = t[1:] if neg else t
    if _HEX.fullmatch(body):
        if len(body) == 42:
            return None
        v = int(body, 16)
    else:
        v = int(body)
    return -v if neg else v


def is_hex(txt):
    t = str(txt)
    return bool(_HEX.fullmatch(t)) and len(t) != 42


def norm_int(txt, ty):
    """정수 타입 ty 자리의 16진 리터럴 글을 10진으로. 그 밖은 그대로."""
    if int_type(ty) is None or not is_hex(txt):
        return txt
    return str(int(str(txt), 16))


def _rng(signed, bits):
    return (-(1 << (bits - 1)), (1 << (bits - 1)) - 1) if signed else (0, (1 << bits) - 1)


def _wrap(v, signed, bits):
    v &= (1 << bits) - 1
    return v - (1 << bits) if signed and v >> (bits - 1) else v


def fold(l, op, r, ty=None, exact=False):
    """이항 연산 `l op r` 의 접은 글 | None(접지 않음).
    exact=True: 소스의 리터럴끼리(solc int_const — 범위 없음). 비트·시프트만(산술은 파서가 유리수로 이미 접었다).
    exact=False: ty(그 연산 노드의 정적 타입 글)의 규칙 — 범위 밖·0 나눔·음수 시프트 양이면 None."""
    a, b = int_value(l), int_value(r)
    if a is None or b is None:
        return None
    if exact:
        if op in _BIT:
            return str({"&": a & b, "|": a | b, "^": a ^ b}[op])
        if op in _SHIFT and 0 <= b <= MAX_EXP:
            return str(a << b if op == "<<" else a >> b)
        return None
    it = int_type(ty)
    if it is None:
        return None
    signed, bits = it
    lo, hi = _rng(signed, bits)
    if not lo <= a <= hi:
        return None
    if op in _SHIFT:
        if b < 0:
            return None
        if op == "<<":
            return str(0 if b >= bits else _wrap(a << b, signed, bits))
        return str(a >> min(b, bits))
    if op == "**":
        if b < 0:
            return None
        if abs(a) > 1 and b > bits:
            return None                     # 반드시 넘친다
        v = a ** b
    else:
        if not lo <= b <= hi:
            return None
        if op in _BIT:
            v = {"&": a & b, "|": a | b, "^": a ^ b}[op]
        elif op == "+":
            v = a + b
        elif op == "-":
            v = a - b
        elif op == "*":
            v = a * b
        elif op in ("/", "%"):
            if b == 0:
                return None
            q, m = abs(a) // abs(b), abs(a) % abs(b)
            v = (q if (a < 0) == (b < 0) else -q) if op == "/" else (-m if a < 0 else m)
        else:
            return None
    return str(v) if lo <= v <= hi else None


def fold_unary(op, x, ty=None, exact=False):
    """단항 `op x`(`-`·`~`) 의 접은 글 | None."""
    a = int_value(x)
    if a is None or op not in ("-", "~"):
        return None
    if exact:
        return str(-a if op == "-" else ~a)
    it = int_type(ty)
    if it is None:
        return None
    signed, bits = it
    lo, hi = _rng(signed, bits)
    if not lo <= a <= hi:
        return None
    if op == "-":
        v = -a
        return str(v) if signed and lo <= v <= hi else None
    return str(~a if signed else hi - a)
