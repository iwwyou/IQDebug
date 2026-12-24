# -*- coding: utf-8 -*-
"""(2026-12-24, DECISIONS 57 — 사용자 "문자열은 고치자", LOG_impl I-218 이어서 96) Solidity 문자열 리터럴의 값(바이트열)과 정규 글.

같은 값의 리터럴(`"a"`·`'a'`·`"\\x61"`·`"\\u0061"`·`"a" "b"` = `"ab"`·`unicode"a"`·`hex"61"`)은 같은 칸이다 — 해석기의 칸 찾기와 칸 이름(화면 글)이 모두
decode(글) → canon(바이트) 의 한 꼴을 쓴다(visitor 가 리터럴 식을 만들 때 정규 글로 바꾼다).

정규 글: 큰따옴표 하나, 바이트마다 — 0x20–0x7E 가운데 `"`·`\\` 가 아닌 것은 그 글자, `"` → `\\"`, `\\` → `\\\\`, 그 밖(제어 문자·0x7F 이상)은 `\\xNN`(소문자).
그래서 정규 글에는 날 제어 문자가 없고(StartFlow 의 내부 표지와 겹치지 않음 — 이어서 26·27 의 합의를 대신함), 다시 읽으면 같은 바이트다(올바른 Solidity 글).
"""
from __future__ import annotations

import re

_SIMPLE = {"\\": b"\\", "'": b"'", '"': b'"', "n": b"\n", "r": b"\r", "t": b"\t"}
_PREFIX = re.compile(r"\s*(hex|unicode)?(['\"])")


def decode(text) -> bytes | None:
    """리터럴 글(이어 붙인 조각 `"a""b"`·`hex"…"`·`unicode"…"` 포함) → 바이트열 | None(문자열 리터럴이 아니거나 읽을 수 없음)."""
    if not isinstance(text, str):
        return None
    t = text.strip()
    if not t:
        return None
    i, out = 0, bytearray()
    while i < len(t):
        m = _PREFIX.match(t, i)
        if m is None:
            return None
        kind, q = m.group(1), m.group(2)
        j = m.end()
        buf = []
        while j < len(t) and t[j] != q:
            if t[j] == "\\" and kind != "hex":
                if j + 1 >= len(t):
                    return None
                buf.append(t[j:j + 2] if t[j + 1] not in "xu" else t[j:j + (4 if t[j + 1] == "x" else 6)])
                j += len(buf[-1])
            else:
                buf.append(t[j])
                j += 1
        if j >= len(t):
            return None
        body = "".join(buf)
        if kind == "hex":
            h = body.replace("_", "")
            if len(h) % 2 or not re.fullmatch(r"[0-9a-fA-F]*", h):
                return None
            out += bytes.fromhex(h)
        else:
            k = 0
            while k < len(body):
                c = body[k]
                if c == "\\":
                    e = body[k + 1]
                    if e in _SIMPLE:
                        out += _SIMPLE[e]
                        k += 2
                    elif e == "x" and re.fullmatch(r"[0-9a-fA-F]{2}", body[k + 2:k + 4] or ""):
                        out.append(int(body[k + 2:k + 4], 16))
                        k += 4
                    elif e == "u" and re.fullmatch(r"[0-9a-fA-F]{4}", body[k + 2:k + 6] or ""):
                        out += chr(int(body[k + 2:k + 6], 16)).encode("utf-8")
                        k += 6
                    elif e == "\n":
                        k += 2                       # 줄 이음
                    else:
                        return None
                else:
                    out += c.encode("utf-8")
                    k += 1
        i = j + 1
    return bytes(out)


def canon(b: bytes) -> str:
    """바이트열 → 정규 리터럴 글(위 규칙)."""
    s = []
    for x in b:
        if x == 0x22:
            s.append('\\"')
        elif x == 0x5C:
            s.append("\\\\")
        elif 0x20 <= x <= 0x7E:
            s.append(chr(x))
        else:
            s.append("\\x%02x" % x)
    return '"' + "".join(s) + '"'


def is_literal_text(text) -> bool:
    """문자열 리터럴 글처럼 시작하는가(따옴표·hex"·unicode")."""
    return isinstance(text, str) and _PREFIX.match(text.strip() or " ") is not None


def normalize(text):
    """문자열 리터럴 글이면 정규 글, 아니면 그대로."""
    if not is_literal_text(text):
        return text
    b = decode(text)
    return text if b is None else canon(b)


def to_bytes_n(text, n: int) -> int | None:
    """문자열 리터럴 글 → bytesN 값(왼쪽 정렬·오른쪽 0 채움 — Solidity 규칙) | None(리터럴 아님·n 바이트 넘음)."""
    b = decode(text) if is_literal_text(text) else None
    if b is None or len(b) > n:
        return None
    return int.from_bytes(b + bytes(n - len(b)), "big")
