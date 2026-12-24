import copy
from typing import Dict, Any

from antlr4 import *
from Parser.SolidityLexer  import SolidityLexer
from Parser.SolidityParser import SolidityParser


# (3 차 묶음 (나), 2026-12-24 — 사용자 결정 "응 그렇게 하고 intent 쪽은 학위논문 때 고치자", LOG_impl 이어서 87, KNOWN_ISSUES I124) 디버그 값 줄의
#   칸 이름 구간 = 머리 토큰(@StateVar·@Param·@GlobalVar·@IReturn)부터 '=' 앞까지. 칸 이름은 소스 식 글이라 intent 문법이 쓰이지 않는데, 그 안의
#   코드 식 규칙(`[ … ]` 의 expression)이 intent 단어를 키워드로 받아 `array[array.length - 1]` 이 읽히지 않았다. 그 구간에서만 intent 전용 단어
#   토큰을 Identifier 로 바꾼다 — '=' 뒤의 값(array[…]·any·symbolicAddress …)과 @During·@Post 줄은 그대로(intent 쪽 같은 구멍은 I124 — 기록만).
_LIT = list(SolidityLexer.literalNames)
_DEBUG_KEY_START = frozenset(_LIT.index(x) for x in ("'@StateVar'", "'@Param'", "'@GlobalVar'", "'@IReturn'"))
_ASSIGN_TOKEN = _LIT.index("'='")
_INTENT_WORDS = frozenset(getattr(SolidityLexer, n) for n in (
    "BEFORE", "AFTER", "ENTRY", "EXIT", "ASSIGN", "ARRAY_KW", "ARRAY_ADDRESS_KW", "ANY_KW", "ARG_KW", "CEIL_KW", "FLOOR_KW", "CHANGED_KW",
    "NOT_KW", "RETURN_EXPR_KW", "PERCENT_OF_KW", "SYM_ADDRESS_KW", "SYM_BYTES_KW", "SYM_STRING_KW"))


class _IntentLexer(SolidityLexer):
    """intent 모드 렉서 — 디버그 값 줄의 칸 이름 구간에서 intent 전용 단어를 이름으로."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._in_key = False

    def nextToken(self):
        t = super().nextToken()
        ty = t.type
        if ty in _DEBUG_KEY_START:
            self._in_key = True
        elif ty == _ASSIGN_TOKEN:
            self._in_key = False
        elif self._in_key and ty in _INTENT_WORDS:
            t.type = SolidityLexer.Identifier
        return t
from antlr4.error.ErrorListener import ErrorListener, ConsoleErrorListener
from Utils.Errors import AnnotationSyntaxError, GrammarGapError

from Domain.Variable import (StorageRef, Variables, ArrayVariable, GlobalVariable,
                             StructVariable, MappingVariable, EnumVariable)
from Domain.Interval import *   # ← 딱 이 정도만 있으면 됨
from Domain.AddressSet import AddressSet
from Domain.Type import SolType
from Domain.IR import Expression

class ParserHelpers:
    # --------------------------- 컨텍스트 → 파싱 규칙 매핑
    _CTX_MAP: dict[str, str] = {
        'contract':'interactiveSourceUnit', 'abstract contract':'interactiveSourceUnit',
        'library':'interactiveSourceUnit',
        'interface':'interactiveSourceUnit', 'enum':'interactiveSourceUnit',
        'struct':'interactiveSourceUnit',   'functionDefinition':'interactiveSourceUnit',
        'constructor':'interactiveSourceUnit', 'fallback':'interactiveSourceUnit',
        'receive':'interactiveSourceUnit',  'event':'interactiveSourceUnit',
        'error':'interactiveSourceUnit',    'modifier':'interactiveSourceUnit',
        'stateVariableDeclaration':'interactiveSourceUnit',
        'constantVariableDeclaration': 'interactiveSourceUnit',
        'usingDirective':'interactiveSourceUnit',
        'enumMember':'interactiveEnumUnit',
        'structMember':'interactiveStructUnit',
        'fileLevelStruct':'interactiveSourceUnit',
        'fileLevelStructMember':'interactiveStructUnit',
        'fileLevelEnum':'interactiveSourceUnit',
        'fileLevelEnumMember':'interactiveEnumUnit',
        'fileLevelTypeAlias':'interactiveSourceUnit',
        'fileLevelConstant':'interactiveSourceUnit',

        'simpleStatement':'interactiveBlockUnit', 'if':'interactiveBlockUnit',
        'for':'interactiveBlockUnit',     'while':'interactiveBlockUnit',
        'do':'interactiveBlockUnit',      'try':'interactiveBlockUnit',
        'return':'interactiveBlockUnit',  'break':'interactiveBlockUnit',
        'continue':'interactiveBlockUnit','emit':'interactiveBlockUnit',
        'unchecked':'interactiveBlockUnit',

        'doWhileWhile':'interactiveDoWhileUnit',
        'do_while':'interactiveBlockUnit',
        'block':'interactiveBlockUnit',      # (2026-12-04, I9) 함수 안 단독 블록 `{ … }`   # (2026-12-04) `do {` — ContractAnalyzer 가 이 이름으로 준다(예전엔 사상이 없어 다른 규칙으로 파싱)

        'intentUnit':'intentUnit',  # @Param, @During, @Post etc.
        'catch':'interactiveCatchClauseUnit',
        'else_if':'interactiveIfElseUnit', 'else':'interactiveIfElseUnit',

        'IntentUnit':'intentUnit'
    }

    # --------------------------- map → 규칙 문자열
    @staticmethod
    def map_context_type(ctx_type: str) -> str|None:
        return ParserHelpers._CTX_MAP.get(ctx_type)

    # --------------------------- 렉서 생성 (2026-11-13)
    @staticmethod
    def new_lexer(src: str, *, intent: bool) -> SolidityLexer:
        """SolidityLexer 를 만드는 유일한 곳. `intent=True` 일 때만 intent 전용 단어(`array`, `Entry`, `not` …)가
        키워드 토큰이 되고, 코드에서는 일반 `Identifier` 다(문법의 lexer action). 렉서를 직접 만들면 기본값
        `intentMode=False` 라 코드로 렉싱된다 — 어노테이션을 파싱하는 곳은 반드시 이 함수를 쓴다.
        (2026-12-24) intent 렉서는 디버그 값 줄의 칸 이름 구간에서 intent 단어를 이름으로 읽는다(_IntentLexer)."""
        lexer = (_IntentLexer if intent else SolidityLexer)(InputStream(src))
        lexer.intentMode = intent
        return lexer

    # --------------------------- 파싱
    @staticmethod
    def annotation_syntax_errors(src: str) -> list:
        """어노테이션 한 줄(intentUnit)의 문법 오류 목록 — 빈 리스트면 문법에 맞다. (2026-10-25)"""
        errors = []

        class _Collect(ErrorListener):
            def syntaxError(self, recognizer, offendingSymbol, line, column, msg, e):
                errors.append(f"{column}: {msg}")

        lexer = ParserHelpers.new_lexer(src, intent=True)
        lexer.removeErrorListeners()
        lexer.addErrorListener(_Collect())
        parser = SolidityParser(CommonTokenStream(lexer))
        parser.removeErrorListeners()
        parser.addErrorListener(_Collect())
        parser.intentUnit()
        return errors

    @staticmethod
    def generate_parse_tree(src: str, ctx_type: str, verbose=False):
        # (2026-10-25) 어노테이션은 문법 오류가 있으면 해석하지 않는다 — 복구된 트리는 입력의 일부가 빠진 다른 문장이다.
        if ParserHelpers.map_context_type(ctx_type) == 'intentUnit':
            errs = ParserHelpers.annotation_syntax_errors(src)
            if errs:
                raise AnnotationSyntaxError(src, errs)
        lexer         = ParserHelpers.new_lexer(
            src, intent=ParserHelpers.map_context_type(ctx_type) == 'intentUnit')
        token_stream  = CommonTokenStream(lexer)
        parser        = SolidityParser(token_stream)

        # ── ① 에러 리스너 — (2026-12-04 사용자 승인, I9) 코드 줄의 구문 오류도 모아서 멈춘다(어노테이션 줄과 같다).
        #   해석하는 코드는 solc 게이트를 통과했으므로 여기서 나는 오류는 우리 문법·문맥 판정의 결손이다(GrammarGapError).
        #   예전엔 콘솔에만 찍고 ANTLR 이 복구한 트리(입력 일부가 빠진 다른 문장)를 그대로 분석했다.
        errors = []

        class _Collect(ErrorListener):
            def syntaxError(self, recognizer, offendingSymbol, line, column, msg, e):
                errors.append(f"{line}:{column} {msg}")
                if verbose:
                    print(f"[ANTLR] {line}:{column} {msg}")

        lexer.removeErrorListeners()
        lexer.addErrorListener(_Collect())
        parser.removeErrorListeners()
        parser.addErrorListener(_Collect())

        rule = ParserHelpers.map_context_type(ctx_type)

        match rule:
            case 'interactiveStructUnit':     tree = parser.interactiveStructUnit()
            case 'interactiveEnumUnit':       tree = parser.interactiveEnumUnit()
            case 'interactiveBlockUnit':      tree = parser.interactiveBlockUnit()
            case 'interactiveDoWhileUnit':    tree = parser.interactiveDoWhileUnit()
            case 'interactiveIfElseUnit':     tree = parser.interactiveIfElseUnit()
            case 'interactiveCatchClauseUnit':tree = parser.interactiveCatchClauseUnit()
            case 'intentUnit':                tree = parser.intentUnit()
            case _:                           tree = parser.interactiveSourceUnit()
        if errors:
            raise GrammarGapError(src, rule or f"interactiveSourceUnit(ctx={ctx_type})", errors)
        return tree


STR_TOP = "symbol_⊤"   # (2026-12-03) 동적 string·bytes 평평한 격자의 ⊤ — 내용을 모르는 아무 바이트열

class VariableEnv:
    """
    변수 환경(dict[str, Variables])을 deep-copy / 비교 / merge 하는 공통 유틸.
    * Engine, Semantics 모두 같은 로직을 필요로 하므로 여기로 끌어올렸다.
    """
    _GLOBAL_BASES = {"block", "msg", "tx"}

    # public façade --------------------------------------------------------
    join_variables_simple     = staticmethod(lambda l, r:
        VariableEnv._merge_by_mode(l, r, "join"))
    join_variables_with_widening = staticmethod(lambda l, r:
        VariableEnv._merge_by_mode(l, r, "widen"))
    narrow_variables          = staticmethod(lambda old, new:
        VariableEnv._merge_by_mode(old, new, "narrow"))

    # ─────────────────────────────────────────── 복사 / 비교
    @staticmethod
    def copy_single_variable(v: "Variables") -> "Variables":
        """
        단일 변수를 deep-copy (Array / Struct / Mapping 서브-클래스 유지)
        """
        if isinstance(v, ArrayVariable):
            new_arr = ArrayVariable(
                identifier=v.identifier,
                base_type=v.typeInfo.arrayBaseType,            # 타입 메타데이터는 공유(불변)
                array_length=v.typeInfo.arrayLength,
                is_dynamic=v.typeInfo.isDynamicArray,
                scope=v.scope,
                data_location=v.typeInfo.dataLocation
            )
            new_arr.elements = {i: VariableEnv.copy_single_variable(e) for i, e in v.elements.items()}
            VariableEnv._copy_indexed_state(new_arr, v)
            new_arr.sym_cells = VariableEnv.copy_variables(v.sym_cells)
            new_arr.length = v.length.copy() if v.length is not None else None
            new_arr.gone = {i: VariableEnv.copy_single_variable(e) for i, e in v.gone.items()}
            new_arr.out = VariableEnv.copy_variables(v.out)
            new_arr.loose, new_arr.shrunk, new_arr.inside = v.loose, v.shrunk, v.inside
            return new_arr

        if isinstance(v, StructVariable):
            new_st = StructVariable(
                identifier=v.identifier,
                struct_type=v.typeInfo,                        # 타입 메타데이터는 공유(불변)
                scope=v.scope
            )
            new_st.members = VariableEnv.copy_variables(v.members)
            return new_st

        if isinstance(v, MappingVariable):
            new_mp = MappingVariable(
                identifier=v.identifier,
                key_type=v.typeInfo.mappingKeyType,            # 타입 메타데이터는 공유(불변)
                value_type=v.typeInfo.mappingValueType,
                scope=v.scope,
                data_location=v.typeInfo.dataLocation
            )
            new_mp.mapping = VariableEnv.copy_variables(v.mapping)
            VariableEnv._copy_indexed_state(new_mp, v)
            return new_mp

        # ★ (Phase 3b, 성능) 일반 Variables: 값만 새로 만들고 타입 메타데이터(typeInfo)는 공유한다.
        #   elementary 변수의 typeInfo 를 제자리에서 바꾸는 코드는 없다(배열/구조체/매핑·생성자만 자기 객체를 바꾼다).
        #   예전 `copy.deepcopy(v)` 는 SolType 까지 매번 깊은 복사해 fixpoint 비용의 대부분을 차지했다
        #   (web3bugs_3_H_05 프로파일: 전체 1138s 중 deepcopy 1046s).
        if type(v) in (Variables, GlobalVariable, EnumVariable, StorageRef):
            nv = type(v).__new__(type(v))
            nv.__dict__ = dict(v.__dict__)
            nv.value = VariableEnv._copy_value(v.value)
            if type(v) is GlobalVariable:
                nv.default_value = VariableEnv._copy_value(v.default_value)
                nv.debug_override = VariableEnv._copy_value(v.debug_override)
            return nv

        return copy.deepcopy(v)

    @staticmethod
    def _copy_indexed_state(dst, src):
        """(2026-10-23) 선택자 셀 메타·summary 복사 (Domain/Variable.py `_init_indexed_storage` 참고)."""
        dst.sym = {k: dict(m) for k, m in src.sym.items()}
        dst.summary = VariableEnv.copy_single_variable(src.summary) if src.summary is not None else None
        dst.wild = src.wild
        dst.rest_hit, dst.rest_keys = src.rest_hit, src.rest_keys

    @staticmethod
    def adopt_storage(dst, src):
        """dst(Array/Mapping)의 저장소 상태를 src 것으로 통째로 바꾼다 — 식별자·스코프는 dst 유지.
        callee 복귀 되쓰기·참조 인자 되쓰기·통짜 재할당이 공유한다(필드를 하나씩 옮기면 새 필드가 빠진다)."""
        if isinstance(dst, MappingVariable):
            dst.mapping = VariableEnv.copy_variables(src.mapping)
        else:
            dst.elements = {i: VariableEnv.copy_single_variable(e) for i, e in src.elements.items()}
            dst.sym_cells = VariableEnv.copy_variables(src.sym_cells)
            dst.length = src.length.copy() if src.length is not None else None
            dst.gone = {i: VariableEnv.copy_single_variable(e) for i, e in src.gone.items()}
            dst.out = VariableEnv.copy_variables(src.out)
            dst.loose, dst.shrunk, dst.inside = src.loose, src.shrunk, src.inside
        VariableEnv._copy_indexed_state(dst, src)

    @staticmethod
    def _copy_value(val):
        """추상값 하나의 독립 사본 (Interval·AddressSet·BytesSet 는 가볍게, 나머지는 deepcopy)."""
        from Domain.BytesSet import BytesSet
        if val is None or isinstance(val, (str, int, bool)):
            return val
        if isinstance(val, (IntegerInterval, UnsignedIntegerInterval, BoolInterval)):
            nv = val.copy()
            if len(val.__dict__) > 3:      # 덧붙은 태그(있다면)도 보존
                nv.__dict__.update({k: x for k, x in val.__dict__.items()
                                    if k not in ("min_value", "max_value", "type_length")})
            return nv
        if isinstance(val, AddressSet):
            nv = AddressSet(ids=val.ids, is_top=val.is_top)
            nv._cast_interface = getattr(val, "_cast_interface", None)
            return nv
        if isinstance(val, BytesSet):
            return BytesSet(values=val.values, is_top=val.is_top, byte_size=val.byte_size)
        return copy.deepcopy(val)

    @staticmethod
    def copy_variables(src: Dict[str, "Variables"]) -> Dict[str, "Variables"]:
        """
        deep-copy 하되 Array / Struct / Mapping 의 서브-클래스를 유지한다.
        (원래 Engine.copy_variables 와 동일 로직)
        """
        dst: Dict[str, "Variables"] = {}

        for name, v in src.items():
            dst[name] = VariableEnv.copy_single_variable(v)

        return dst

    @staticmethod
    def deep_clone_variable(var_obj, new_name: str):
        """
        var_obj   : 복제할 원본 변수 객체
        new_name  : 로컬 변수로 선언될 새 이름

        반환      : var_obj 와 동일한 타입의 “독립적인” 복사본
        """
        import copy
        new_var = copy.deepcopy(var_obj)  # 깊은 복사
        new_var.identifier = new_name  # 최상위 이름 교체

        # ── Struct 내부 멤버 식별자 업데이트 ──────────────────────
        if hasattr(new_var, "members"):  # StructVariable
            for m in new_var.members.values():
                tail = m.identifier.split('.', 1)[-1]  # 기존 “a.b.c”
                m.identifier = f"{new_name}.{tail}"

        # ── 배열 요소 식별자 업데이트 ─────────────────────────────
        if isinstance(new_var, ArrayVariable):
            for i, e in new_var.elements.items():
                e.identifier = f"{new_name}[{i}]"

        # ── 매핑 value 식별자 업데이트 ───────────────────────────
        if hasattr(new_var, "mapping"):  # MappingVariable
            for k, v in new_var.mapping.items():
                v.identifier = f"{new_name}[{k}]"

        return new_var

    @staticmethod
    def variables_equal(a: Dict[str, "Variables"] | None,
                        b: Dict[str, "Variables"] | None) -> bool:
        """
        Engine.variables_equal 와 동일.  (간단화 버전)
        """
        if a is None or b is None:
            return a is b
        if a.keys() != b.keys():
            return False

        for k in a:
            v1, v2 = a[k], b[k]
            if type(v1) is not type(v2):
                return False

            if not VariableEnv._single_equal(v1, v2):
                return False
        return True

    @staticmethod
    def _single_equal(v1, v2) -> bool:
        """변수 하나 비교. (2026-10-23) 복합 타입을 **먼저** 본다 — 예전엔 Struct/Mapping 이 `.value`(항상 None)를 가져서
        leaf 비교(None == None)로 빠져 **내용을 전혀 비교하지 않았다**. fixpoint 가 mapping·struct 의 변화만 있는 후속 노드를
        다시 계산하지 않아(Engine._run_worklist 의 changed_succ) 루프 안의 저장소 쓰기가 반영되지 않을 수 있었다."""
        if type(v1) is not type(v2):
            return False
        if not isinstance(v1, Variables):              # 원소 자리에 값이 그대로 들어 있는 경우
            return v1.equals(v2) if hasattr(v1, "equals") else v1 == v2
        if isinstance(v1, ArrayVariable):
            from Interpreter.Semantics import Removed
            return (VariableEnv._compare_array_elements(v1, v2)
                    and VariableEnv._indexed_meta_equal(v1, v2)
                    and VariableEnv.variables_equal(v1.sym_cells, v2.sym_cells)
                    and VariableEnv._opt_value_equal(v1.length, v2.length)
                    and Removed.equal(v1, v2))
        if isinstance(v1, MappingVariable):
            return (VariableEnv.variables_equal(v1.mapping, v2.mapping)
                    and VariableEnv._indexed_meta_equal(v1, v2))
        if isinstance(v1, StructVariable):
            return VariableEnv.variables_equal(v1.members, v2.members)
        if hasattr(v1.value, "equals"):
            return type(v1.value) == type(v2.value) and v1.value.equals(v2.value)
        return v1.value == v2.value

    @staticmethod
    def _indexed_meta_equal(c1, c2) -> bool:
        if c1.sym.keys() != c2.sym.keys() or any(m.get("in") != c2.sym[k].get("in") for k, m in c1.sym.items()):
            return False
        if (c1.summary is None) != (c2.summary is None):
            return False
        if c1.summary is not None:
            return VariableEnv._single_equal(c1.summary, c2.summary)
        return (c1.wild == c2.wild and c1.rest_hit == c2.rest_hit and c1.rest_keys == c2.rest_keys
                and all(m.get("w") == c2.sym[k].get("w") for k, m in c1.sym.items()))

    @staticmethod
    def _merge_hits(v1, v2, new, mode):
        """rest_hit·rest_keys 의 합류 — 어느 한쪽이라도 건드렸으면 건드린 것이다. 쓴 자리를 든 선택자 칸이 합류 전에 사라졌으면 나머지를 건드린 것이다."""
        if mode == "narrow":
            new.rest_hit, new.rest_keys = v2.rest_hit, v2.rest_keys
            return
        lost = any(not c.sym.get(k, {}).get("w") for c in (v1, v2) for k in c.rest_keys)
        new.rest_hit, new.rest_keys = v1.rest_hit or v2.rest_hit or lost, v1.rest_keys | v2.rest_keys

    @staticmethod
    def _opt_value_equal(a, b) -> bool:
        if a is None or b is None:
            return a is b
        return a.equals(b)

    @staticmethod
    def _compare_array_elements(a1, a2) -> bool:
        """(2026-10-23, 희소 배열) 원소 비교 = 키 합집합에서 의미상 값(Read) 비교 — 한쪽만 구체화했어도 값이 같으면 같다."""
        for k in set(a1.elements) | set(a2.elements):
            if not VariableEnv._single_equal(a1.read_element(k), a2.read_element(k)):
                return False
        return True

    @staticmethod
    def env_equal(a: dict[str, Variables] | None,
                   b: dict[str, Variables] | None) -> bool:
        return VariableEnv.variables_equal(a or {}, b or {})

    # ─────────────────────────────────────────── join / widen / narrow
    @staticmethod
    def joinable(a, b) -> bool:
        """두 값(변수 객체가 아닌 값)을 합칠 수 있는가 — 종류가 같고 값 도메인이거나 둘 다 글. (2026-12-17, KNOWN_ISSUES I63) `hasattr(a, "join")`
        만 보면 파이썬 문자열도 통과해 str.join 이 글자 사이에 끼워 넣은 엉뚱한 글을 만든다."""
        return type(a) is type(b) and (isinstance(a, str) or (hasattr(a, "join") and not isinstance(a, (list, tuple))))

    @staticmethod
    def _merge_values(v1: Any, v2: Any, mode: str = "join") -> Any:

        def _should_widen(val):  # 작은 헬퍼
            return isinstance(val, (IntegerInterval, UnsignedIntegerInterval, BoolInterval))

        # ⓪ None 방어: 한쪽이 None이면 다른 쪽 반환 (초기화 안 된 branch)
        if v1 is None:
            return v2
        if v2 is None:
            return v1

        # ① primitive -----------------------------------------------------
        #   (2026-12-03 사용자 승인) 동적 string·bytes 값(심볼 문자열)은 **평평한 격자** — 특정 심볼 | ⊤(STR_TOP). 서로 다르면 join·widen
        #   = ⊤, narrow 는 ⊤ 가 아닌 쪽. 예전엔 `symbolicJoin(a,b)` 새 문자열을 만들어 높이가 무한했고 루프 고정점에서 문자열이 반복마다
        #   두 배로 자라 수렴하지 않았다(multicall·strConcat 의 메모리 상한, 수십~100 MB 문자열). 엔진은 문자열 내용을 의미에 쓰지 않는다
        #   (비교 = [0,1], keccak 정확 계산은 AST 상수만).
        if isinstance(v1, str) or isinstance(v2, str):
            if not (isinstance(v1, str) and isinstance(v2, str)):
                raise ValueError(f"merge: 값 종류가 다르다 — {type(v1).__name__} 와 {type(v2).__name__} "
                                 f"({str(v1)[:60]} / {str(v2)[:60]})")
            if v1 == v2:
                return v1
            if mode == "narrow":
                return v2 if v1 == STR_TOP else v1
            return STR_TOP
        if not isinstance(v1, (Variables, ArrayVariable, StructVariable,
                               MappingVariable, EnumVariable)):
            if mode == "widen" and not _should_widen(v1):
                return VariableEnv._merge_values(v1, v2, "join")
            if type(v1) is not type(v2) or not hasattr(v1, mode):
                # (2026-12-03 사용자 승인) 서로 다른 값 종류의 합류는 표현 오류 — 명시적 예외(예전엔 `symbolicJoin(..)` 문자열을 값 자리에
                #   넣어 원인과 먼 곳에서 터졌다. 예: 해시가 uint ⊤ 를 돌려줘 bytes32 변수와 합류 — get_deposit_root)
                raise ValueError(f"merge: 값 종류가 다르다 — {type(v1).__name__} 와 {type(v2).__name__} "
                                 f"({str(v1)[:60]} / {str(v2)[:60]})")
            return getattr(v1, mode)(v2)

        # ② 래퍼 타입이 서로 다른 클래스 — 같은 위치의 두 값이 다른 종류다(표현 오류) → 명시적 예외
        if type(v1) is not type(v2):
            raise ValueError(f"merge: 변수 종류가 다르다 — {type(v1).__name__} 와 {type(v2).__name__} "
                             f"({getattr(v1, 'identifier', '?')})")

        # ②-b storage 참조 — 후보 위치의 합집합(숨은 index 변수는 환경에서 따로 join 된다)
        if isinstance(v1, StorageRef):
            from Interpreter.Semantics.Storage import Storage
            return Storage.join_refs(v1, v2)

        # ③ leaf Variables / EnumVariable
        if isinstance(v1, (Variables, EnumVariable)) and \
           not isinstance(v1, (ArrayVariable, StructVariable, MappingVariable)):
            new = copy.copy(v1)
            # ★ v1.value가 Variables인 경우 방어 처리 (잘못된 초기화 감지)
            if isinstance(v1.value, Variables):
                new.value = v1.value  # 그대로 유지
            else:
                new.value = VariableEnv._merge_values(v1.value, v2.value, mode)
            return new

        # ④ Array
        #   (2026-10-23) 구체화한 원소 수가 다르면 짧은 쪽의 나머지를 **그쪽 summary 에서** 구체화해 join 한다.
        #   예전엔 긴 쪽을 그대로 돌려줘(짧은 쪽 경로의 값이 빠짐) unsound 였다. 원소 수 ≠ 길이 — 길이는 따로 join.
        if isinstance(v1, ArrayVariable):
            #   (희소 배열) 키 합집합에서 Read₁(k) ⊔ Read₂(k) — 한쪽에 구체화되지 않은 원소는 그쪽 D(summary)에서 만든다.
            new_arr = copy.copy(v1)
            new_arr.elements = {k: VariableEnv._merge_element(v1, v2, k, mode)
                                for k in sorted(set(v1.elements) | set(v2.elements))}
            new_arr.sym_cells, new_arr.sym = VariableEnv._merge_sym_cells(v1, v2, v1.sym_cells, v2.sym_cells, mode)
            new_arr.summary = VariableEnv._merge_summary(v1, v2, mode)
            if v1.length is None and v2.length is None:
                new_arr.length = None
            else:
                from Domain.Variable import array_length
                new_arr.length = VariableEnv._merge_values(array_length(v1), array_length(v2), mode)
            from Interpreter.Semantics import Removed
            new_arr.wild = Removed.merged_wild(v1, v2, mode)
            VariableEnv._merge_hits(v1, v2, new_arr, mode)
            Removed.merge(v1, v2, new_arr, mode)
            return new_arr

        # ⑤ Struct
        if isinstance(v1, StructVariable):
            new_st = copy.copy(v1)
            new_st.members = {}
            for m in [*v1.members, *(x for x in v2.members if x not in v1.members)]:      # 정해진 순서(집합은 해시 시드마다 다르다)
                if m in v1.members and m in v2.members:
                    new_st.members[m] = VariableEnv._merge_values(v1.members[m], v2.members[m], mode)
                else:
                    new_st.members[m] = copy.copy(v1.members.get(m, v2.members.get(m)))
            return new_st

        # ⑥ Mapping
        #   (2026-10-23) 한쪽에만 있는 구체 키는 다른 쪽에선 **구체화되지 않은 위치**(값 ∈ 그쪽 summary)다 — 그것과 join.
        #   예전엔 있는 쪽 값을 그대로 가져가 다른 경로의 값(⊤ 등)이 빠졌다(unsound).
        if isinstance(v1, MappingVariable):
            new_map = copy.copy(v1)
            con1 = {k: x for k, x in v1.mapping.items() if k not in v1.sym}
            con2 = {k: x for k, x in v2.mapping.items() if k not in v2.sym}
            new_map.mapping = {}
            for k in con1.keys() | con2.keys():
                a = con1[k] if k in con1 else v1.fresh_entry(k)
                b = con2[k] if k in con2 else v2.fresh_entry(k)
                new_map.mapping[k] = VariableEnv._merge_values(a, b, mode)
            cells, new_map.sym = VariableEnv._merge_sym_cells(
                v1, v2, {k: v1.mapping[k] for k in v1.sym}, {k: v2.mapping[k] for k in v2.sym}, mode)
            new_map.mapping.update(cells)
            new_map.summary = VariableEnv._merge_summary(v1, v2, mode)
            if v1.wild is not None or v2.wild is not None:
                from Interpreter.Semantics import Removed
                new_map.wild = Removed.merged_wild(v1, v2, mode)
            VariableEnv._merge_hits(v1, v2, new_map, mode)
            return new_map

        raise ValueError(f"merge: 합칠 수 없는 값 — {type(v1).__name__} ({str(v1)[:60]})")

    @staticmethod
    def _merge_sym_cells(c1, c2, cells1, cells2, mode):
        """선택자 셀 join — 양쪽 모두 **같은 바인딩**(프레임·의존 변수)으로 가진 셀만 남긴다. 한쪽에만 있으면 그 경로에선
        선택자가 다시 대입돼 바인딩이 끊긴 것이므로 버린다(값은 이미 다른 셀·summary 에 반영돼 있다 — Storage.py 불변식)."""
        cells, sym = {}, {}
        for k in cells1.keys() & cells2.keys():
            m1, m2 = c1.sym[k], c2.sym[k]
            if m1["scope"] != m2["scope"] or m1["deps"] != m2["deps"]:
                continue
            cells[k] = VariableEnv._merge_values(cells1[k], cells2[k], mode)
            sym[k] = {"scope": m1["scope"], "deps": m1["deps"],
                      "vals": VariableEnv._merge_values(m1["vals"], m2["vals"], "join"), **({"in": True} if m1.get("in") and m2.get("in") else {}),
                      **({"w": True} if m1.get("w") or m2.get("w") else {})}
        return cells, sym

    # (2026-12-17, KNOWN_ISSUES I59) memory 배열의 길이는 만들 때 정해진다 — 길이 밖의 원소는 없으므로 합류에서 아무것도 보태지 않는다.
    #   복합 원소(struct·배열)를 가진 memory 배열에만 쓴다: 그 원소는 참조인데 없는 원소에서는 참조를 만들 수 없다.
    @staticmethod
    def _fixed_refs(a) -> bool:
        return isinstance(a, ArrayVariable) and getattr(a.typeInfo, "dataLocation", None) == "memory" and \
            getattr(a.typeInfo.arrayBaseType, "typeCategory", None) in ("struct", "array")

    @staticmethod
    def _no_rest(a) -> bool:
        """구체화하지 않은 원소가 하나도 없는가(길이 안의 칸이 모두 구체 칸)."""
        from Domain.Variable import array_length
        n = array_length(a)
        return n.is_bottom() or (n.max_value <= len(a.elements) and all(k in a.elements for k in range(n.max_value)))

    @staticmethod
    def _merge_element(v1, v2, k, mode):
        if VariableEnv._fixed_refs(v1) and VariableEnv._fixed_refs(v2):
            from Domain.Variable import array_length
            for a, b in ((v1, v2), (v2, v1)):
                n = array_length(a)
                if k not in a.elements and (n.is_bottom() or n.max_value <= k):
                    return VariableEnv.copy_single_variable(b.elements[k])
        return VariableEnv._merge_values(v1.read_element(k), v2.read_element(k), mode)

    @staticmethod
    def _merge_summary(c1, c2, mode):
        if c1.summary is None and c2.summary is None:
            return None
        if VariableEnv._fixed_refs(c1) and VariableEnv._fixed_refs(c2) and (c1.summary is None or c2.summary is None):
            a, b = (c1, c2) if c1.summary is None else (c2, c1)
            if VariableEnv._no_rest(a):
                return VariableEnv.copy_single_variable(b.summary)
        a = c1.summary if c1.summary is not None else c1.fresh_default()
        b = c2.summary if c2.summary is not None else c2.fresh_default()
        return VariableEnv._merge_values(a, b, mode)

    @staticmethod
    def is_bottom_var(v) -> bool:
        """Variable 하나(또는 하위 원소)가 ⊥ 인가 — 엔진 전체의 기준(Engine._is_bottom_var 도 이것을 쓴다).
        (2026-12-03) ⊥ 참조(도달 불가 경로의 storage·memory 참조)도 ⊥ — 예전엔 값이 문자열이라 못 봤고 Engine 의 문장 실행 앞에
        참조 전용 검사가 따로 있었다."""
        if isinstance(v, StorageRef):
            return v.is_bottom() or (getattr(v, "memory", False) and not v.targets)
        if isinstance(v, ArrayVariable):
            return any(VariableEnv.is_bottom_var(e) for e in v.elements.values()) or \
                (v.summary is not None and VariableEnv.is_bottom_var(v.summary))
        if isinstance(v, StructVariable):
            return any(VariableEnv.is_bottom_var(m) for m in v.members.values())
        if isinstance(v, MappingVariable):
            return any(VariableEnv.is_bottom_var(mv) for mv in v.mapping.values())
        val = getattr(v, "value", None)
        return bool(val is not None and hasattr(val, "is_bottom") and val.is_bottom())

    @staticmethod
    def is_bottom_env(env) -> bool:
        """도달 불가 환경 — 변수 하나라도 ⊥ (엔진의 infeasibility 기준, `Engine._is_bottom_env`)."""
        return any(VariableEnv.is_bottom_var(v) for v in (env or {}).values())

    @staticmethod
    def _merge_by_mode(left, right, mode: str):
        if left is None:
            return VariableEnv.copy_variables(right or {})
        if not right:
            return VariableEnv.copy_variables(left)
        # (2026-12-01) 도달 불가 환경은 join·widen 의 항등원이다. 정제는 불가능한 갈래를 "변수 하나를 ⊥" 로 나타내므로
        #   그 환경의 나머지 변수는 실행되지 않은 경로의 낡은 값이다 — 변수별로 합치면 살아 있는 갈래를 오염시켰다
        #   (`if (b != owner) r = 1; else r = 2;` 에서 참 갈래가 불가인데 합류 후 r = 전 범위). 둘 다 불가면 ⊥ 그대로.
        if mode in ("join", "widen"):
            lb, rb = VariableEnv.is_bottom_env(left), VariableEnv.is_bottom_env(right)
            if rb and not lb:
                return VariableEnv.copy_variables(left)
            if lb and not rb:
                return VariableEnv.copy_variables(right)

        res = VariableEnv.copy_variables(left)
        for name, r_var in (right or {}).items():
            if name in res:
                try:
                    res[name] = VariableEnv._merge_values(res[name], r_var, mode)
                except AttributeError as e:
                    l_val = getattr(res[name], 'value', '?')
                    r_val = getattr(r_var, 'value', '?')
                    raise AttributeError(
                        f"merge '{name}': left.value={l_val} ({type(l_val).__name__}), "
                        f"right.value={r_val} ({type(r_val).__name__}) - {e}"
                    ) from e
            else:
                res[name] = VariableEnv.copy_variables({name: r_var})[name]
        return res

    @staticmethod
    def diff_changed(old_env: dict[str, Variables],
                     new_env: dict[str, Variables]) -> dict[str, Variables]:

        from Analyzer.RecordManager import RecordManager  # serialize 재사용
        rm = RecordManager()  # helper only

        def _flat(env: dict[str, Variables]) -> dict[str, str]:
            out = {}
            for k, v in env.items():
                # 방어 코드: v가 Variables 객체가 아니면 건너뛰기
                if not hasattr(v, 'identifier'):
                    continue
                rm._flatten_var(v, v.identifier, out)
            return out

        old_flat = _flat(old_env) if old_env else {}
        new_flat = _flat(new_env) if new_env else {}

        changed = {}
        for path, new_val in new_flat.items():
            old_val = old_flat.get(path)
            if old_val is None:
                # 이전에 없던 변수는 제외 (루프 내부 새 변수는 loopDelta에 포함 안 함)
                continue
            # old_val과 new_val은 이미 _flatten_var에서 직렬화된 문자열이므로 직접 비교
            if old_val != new_val:
                changed[path] = new_val  # path 는 "a[3].x" 같은 키
        return changed

    @staticmethod
    def is_interval(x) -> bool:
        """Integer / UnsignedInteger 계열인지 판단 (AddressSet은 제외)"""
        return isinstance(x, (IntegerInterval, UnsignedIntegerInterval))

    @staticmethod
    def top_from_soltype(sol_t: SolType, identifier: str = ""):
        """SolType → top-valued domain object 생성 (모든 타입 지원)"""
        from Domain.BytesSet import BytesSet
        if sol_t.typeCategory == "array":
            arr = ArrayVariable(
                identifier=identifier,
                base_type=sol_t.arrayBaseType,
                array_length=sol_t.arrayLength,
                is_dynamic=sol_t.isDynamicArray,
                data_location=sol_t.dataLocation,
            )
            arr.initialize_default_by_base_type()
            return arr

        if sol_t.typeCategory == "mapping":
            return MappingVariable(
                identifier=identifier,
                key_type=sol_t.mappingKeyType,
                value_type=sol_t.mappingValueType,
                data_location=sol_t.dataLocation,
            )

        if sol_t.typeCategory == "struct":
            sv = StructVariable(identifier=identifier, struct_type=sol_t)
            sv.initialize_struct()
            return sv

        if sol_t.typeCategory == "enum":
            ev = EnumVariable(identifier=identifier, enum_type=sol_t)
            ev.initialize_enum(top=True)       # (2026-11-27) ⊤ = 모든 멤버 (예전엔 첫 멤버 — unsound)
            return ev

        if sol_t.typeCategory == "function":          # (2026-10-23) 함수 포인터 = ⊤ (Domain/FunctionRef.py)
            from Domain.FunctionRef import FunctionRef
            v = Variables(identifier=identifier)
            v.typeInfo = sol_t
            v.value = FunctionRef.top()
            return v

        if sol_t.typeCategory == "interface":
            ifc_name = getattr(sol_t, 'interfaceName', None)
            v = Variables(identifier=identifier)
            v.typeInfo = sol_t
            v.value = AddressSet.top()
            if ifc_name:
                v.value._cast_interface = ifc_name
            return v

        # elementary
        et = sol_t.elementaryTypeName or ""
        if et.startswith("int"):
            bits = sol_t.intTypeLength or 256
            v = Variables(identifier=identifier)
            v.typeInfo = sol_t
            v.value = IntegerInterval.top(bits)
            return v
        if et.startswith("uint"):
            bits = sol_t.intTypeLength or 256
            v = Variables(identifier=identifier)
            v.typeInfo = sol_t
            v.value = UnsignedIntegerInterval.top(bits)
            return v
        if et == "bool":
            v = Variables(identifier=identifier)
            v.typeInfo = sol_t
            v.value = BoolInterval.top()
            return v
        if et == "address":
            v = Variables(identifier=identifier)
            v.typeInfo = sol_t
            v.value = AddressSet.top()
            return v
        if et.startswith("bytes") and len(et) > 5:
            byte_size = int(et[5:])
            v = Variables(identifier=identifier)
            v.typeInfo = sol_t
            v.value = BytesSet.top(byte_size)
            return v
        # string / bytes 등
        v = Variables(identifier=identifier)
        v.typeInfo = sol_t
        v.value = f"symbol_{identifier}"
        return v


    @staticmethod
    def convert_int_to_bool_interval(int_interval):
        """
        간단히 [0,0] => BoolInterval(0,0),
             [1,1] => BoolInterval(1,1)
             그외 => BoolInterval(0,1)
        """
        if int_interval.is_bottom():
            return BoolInterval(None, None)
        if int_interval.min_value == 0 and int_interval.max_value == 0:
            return BoolInterval(0, 0)  # always false
        elif int_interval.min_value == 1 and int_interval.max_value == 1:
            return BoolInterval(1, 1)  # always true
        else:
            return BoolInterval(0, 1)  # unknown

    @staticmethod
    def is_global_expr(expr: Expression) -> bool:
        """
        Expression 이 block.xxx / msg.xxx / tx.xxx 형태인지 검사.
        """
        return (
                expr.member is not None  # x.y 형태
                and expr.base is not None
                and getattr(expr.base, "identifier", None) in VariableEnv._GLOBAL_BASES
        )