from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:                                         # 타입 검사 전용
     from Analyzer.ContractAnalyzer import ContractAnalyzer

from Utils.CFG import ContractCFG, FunctionCFG
from Utils.Helper import VariableEnv
from Utils.Errors import UnsupportedShadowing
from Domain.Interval import UnsignedIntegerInterval, IntegerInterval, BoolInterval
from Domain.Variable import StorageRef, GlobalVariable, Variables, ArrayVariable, StructVariable, EnumVariable, MappingVariable
from Domain.AddressSet import AddressSet
from Domain.Builtins import GLOBALS, OWN_BALANCE
from Domain.FunctionRef import FunctionRef
from Domain.Type import SolType

HIDDEN_PARAM = "\x1earg"      # (2026-12-17 사용자 승인, KNOWN_ISSUES I65) 이름 없는 파라미터의 자리 — 소스에서 쓸 수 없고 화면·칸에 나오지 않는 이름


def param_name(name, i) -> str:
    """i 째 파라미터의 이름. 없으면 숨은 이름 — 목록에서 빼면 뒤의 인자가 한 자리씩 어긋나고 인자 수가 맞지 않는다."""
    return name or f"{HIDDEN_PARAM}{i}"


class StaticCFGFactory:

    @staticmethod
    def _create_global_variables(an: ContractAnalyzer) -> dict[str, GlobalVariable]:
        """
        글로벌 변수 테이블 생성 (block, msg, tx 등)
        ContractCFG와 AbstractContractCFG 모두에서 사용
        """
        # 이름과 타입은 Domain/Builtins 의 표. 값은 모두 **그 타입의 모름**이다 —
        # ★ (2026-10-20, 사용자 승인) 예전엔 [0,0] 이었다. block.timestamp 등은 Solidity 의 "기본값" 이 아니라 호출 시점의 환경이므로, @GlobalVar 로
        #   지정하지 않으면 알 수 없는 값이다. msg.value 는 non-payable 함수에서 EVM 이 0 을 강제하므로 ContractAnalyzer 가 함수별로 [0,0] 으로 좁힌다.
        # ★ (2026-12-16, 사용자 결정 안 B, LOG_impl I-2026-12-14-155, ADDRESS_INPUT_DESIGN §7) 빈 msg.sender·tx.origin 도 모름. 예전엔 기호 주소
        #   101·100 이라 다른 모든 주소와 달랐다(`require(msg.sender == owner)` 가 빈칸이어도 늘 거짓). 101·100 은 화면이 미리 채우는 값으로 옮겼다.
        # ★ (2026-12-17 사용자 승인, KNOWN_ISSUES I68) 같은 뿌리의 남은 둘 — block.coinbase 는 주소 0 으로 고정돼 `block.coinbase != address(0)` 이
        #   거짓이 됐고, msg.sig 는 bytes4 인데 글이라 bytes4 값과 합칠 수 없었다.
        out = {}
        # ★ (2026-12-17, I68) 이 컨트랙트의 잔고도 여기서 — 예전엔 입력했을 때만 cfg.globals 에 생기고 함수 환경에는 없어, 갈래의 합류와 부른 쪽으로의
        #   되쓰기가 "보낸 뒤에는 모름" 을 잃고 입력한 값으로 돌아갔다.
        for name, ty in {**GLOBALS, OWN_BALANCE: "uint256"}.items():
            T = SolType()
            T.typeCategory = "elementary"
            T.elementaryTypeName = "uint" if ty == "uint256" else ty
            if ty.startswith("uint") and ty != "uint256":
                T.intTypeLength = int(ty[4:])
            value = f"symbol_{name}" if ty == "bytes" else VariableEnv.top_from_soltype(T, name).value
            out[name] = GlobalVariable(identifier=name, value=value, typeInfo=T)
        return out

    @staticmethod
    def make_contract_cfg(an:ContractAnalyzer, contract_name: str) -> ContractCFG:
        # ★ 재사용은 **ContractCFG 일 때만**.
        #   `make_library_cfg` 가 LibraryCFG 를 `contract_cfgs` 에도 등록하고
        #   (호환성), `Dependencies/main.analyze_file` 이 이전에 분석한 라이브러리를
        #   `ca.contract_cfgs.update(_global_library_cfgs)` 로 주입한다.
        #   그래서 **다른 프로젝트의 동명 라이브러리**가 먼저 들어와 있으면
        #   contract 의 CFG 를 만들 때 그 LibraryCFG 를 그대로 돌려줬고,
        #   contract 의 함수들이 LibraryCFG 안에 쌓여 pkl 로 저장됐다.
        #   실측: `contracts/112/Roles.sol`(library) 가 먼저 분석되어
        #   `contracts/Roles.sol`(contract) 의 `con_Roles.pkl` 이
        #   **LibraryCFG 인데 내용은 contract 함수**인 상태가 됐고,
        #   그 결과 `RoleAware.sol` 의 `Roles public immutable roles;` 가
        #   타입 해석에서 계속 거부됐다(5건 연쇄).
        #   ContractCFG 와 LibraryCFG 는 상속 관계가 없는 형제 클래스다.
        _existing = an.contract_cfgs.get(contract_name)
        if isinstance(_existing, ContractCFG):
            return _existing

        cfg = ContractCFG(contract_name)

        # 글로벌 변수 설정
        cfg.globals = StaticCFGFactory._create_global_variables(an)

        for gv in cfg.globals.values():
            an.register_var(gv)

        an.contract_cfgs[contract_name] = cfg
        return cfg

    @staticmethod
    def make_modifier_cfg(an, contract_cfg, modifier_name: str,
                          parameters: dict[str, SolType] | None = None) -> FunctionCFG:
        """
        • modifier 정의부를 한 번만 호출
        • FunctionCFG 와 기본 abstract env 를 만들어 contract_cfg.functions 에 등록
        """
        if modifier_name in contract_cfg.functions:
            overloads = contract_cfg.functions[modifier_name]
            if isinstance(overloads, dict):
                return next(iter(overloads.values()))
            return overloads  # 중복 선언 방지

        mod_cfg = FunctionCFG(function_type="modifier",
                              function_name=modifier_name)

        # ────────── 1. 파라미터 변수 생성 ──────────
        # 2) 파라미터 처리 (없으면 {} 로 대체)
        parameters = parameters or {}
        for var_name, type_info in parameters.items():
            # 파라미터용 Variables 객체 한 개 생성
            var_obj = Variables(identifier=var_name, scope="local")
            var_obj.typeInfo = type_info
            mod_cfg.parameters.append(var_name)      # (Phase 4) 인자 바인딩 순서

            # elementary 타입이면 보수적 default 값 부여
            if type_info.typeCategory == "elementary":
                et = type_info.elementaryTypeName
                if et.startswith(("int", "uint", "bool")):
                    var_obj.value = an.evaluator.calculate_default_interval(et)
                elif et == "address":
                    # 파라미터 address → 전체 범위
                    var_obj.value = UnsignedIntegerInterval(0, 2 ** 160 - 1, 160)
                else:  # bytes / string 등
                    var_obj.value = f"symbol_{var_name}"

            mod_cfg.add_related_variable(var_obj)

        # 상태·글로벌 변수 복사
        ccf = an.contract_cfgs[an.current_target_contract]

        # (1) state / constant variables  ─ 현재 contract + parent 체인 순회
        def _inject_state_vars(cfg_obj):
            sv_node = getattr(cfg_obj, "state_variable_node", None)
            if sv_node and getattr(sv_node, "variables", None):
                for v in sv_node.variables.values():
                    mod_cfg.add_related_variable(v)
            for parent_cfg in getattr(cfg_obj, "parent_cfgs", {}).values():
                _inject_state_vars(parent_cfg)
        _inject_state_vars(ccf)

        # (2) 글로벌 변수 (block.timestamp 등) ─ ContractCFG 만 가짐
        if getattr(ccf, "globals", None):
            for gv in ccf.globals.values():
                mod_cfg.add_related_variable(gv)

        # ───────────────────────────────────────────────────────────────
        # ❷  entry-env 스냅 + entry_node.variables 초기화
        # ───────────────────────────────────────────────────────────────
        # ────────── 3. 저장 & snapshot 등록 ──────────
        contract_cfg.add_function_cfg(modifier_name, mod_cfg)
        an.snapman.register(mod_cfg, an.ser)

        entry_vars = VariableEnv.copy_variables(mod_cfg.related_variables)
        mod_cfg.entry_env = entry_vars  # ★ 함수 진입 스냅샷
        mod_cfg.assign_env.update(entry_vars)
        mod_cfg.entry_node.variables.update(entry_vars)  # ★ entry_node에도 복사
        return mod_cfg

    @staticmethod
    def make_constructor_cfg(an: ContractAnalyzer,
                             name: str,
                             params: list[tuple[SolType, str]],
                             modifiers: list[str]) -> FunctionCFG:
        cfg = FunctionCFG(function_type="constructor", function_name=name)
        # (Phase 4) modifier·기반 생성자 호출 기록 (생성자 의미론은 Phase 7 — 합성은 modifier 만)
        cfg.modifier_invocations = list(modifiers or [])

        # 파라미터->Variables
        for i, (typ, pname) in enumerate(params):
            pname = param_name(pname, i)
            var = StaticCFGFactory.make_param_variable(
                an,  # 🔑 ContractAnalyzer 인스턴스
                typ,  # SolType
                pname,  # 식별자
                scope="local"
            )
            cfg.add_related_variable(var)
            cfg.parameters.append(pname)

        # 상태·글로벌 변수 복사
        ccf = an.contract_cfgs[an.current_target_contract]

        # (1) state / constant variables  ─ 존재할 때만 주입
        sv_node = getattr(ccf, "state_variable_node", None)
        if sv_node and getattr(sv_node, "variables", None):
            for v in sv_node.variables.values():
                cfg.add_related_variable(v)

        # (2) 글로벌 변수 (block.timestamp 등) ─ ContractCFG 만 가짐
        if getattr(ccf, "globals", None):
            for gv in ccf.globals.values():
                cfg.add_related_variable(gv)

        # ───────────────────────────────────────────────────────────────
        # ❷  entry-env 스냅 + entry_node.variables 초기화
        # ───────────────────────────────────────────────────────────────
        entry_vars = VariableEnv.copy_variables(cfg.related_variables)
        cfg.entry_env = entry_vars  # ★ 함수 진입 스냅샷
        cfg.assign_env.update(entry_vars)
        cfg.entry_node.variables.update(entry_vars)  # ★ entry_node에도 복사
        return cfg

    @staticmethod
    def param_type_str(p_type) -> str:
        """파라미터 타입 → 시그니처 문자열 (오버로드 구분용). (2026-12-04 사용자 승인, B2) 정확한 선언 타입(`Utils/TypeKey.type_str`) —
        예전엔 배열 `array`·mapping `mapping`·컨트랙트 타입 `address` 로 거칠어 서로 다른 오버로드가 같은 키로 겹칠 수 있었다."""
        from Utils.TypeKey import type_str
        s = type_str(p_type)
        if s is None:
            raise ValueError(f"parameter type has no signature string: {getattr(p_type, 'typeCategory', None)}")
        return s

    @staticmethod
    def make_function_cfg(an: ContractAnalyzer,
                          name: str,
                          params,
                          modifiers,
                          returns) -> FunctionCFG:

        fcfg = FunctionCFG(function_type="function", function_name=name)

        for i, (p_type, p_name) in enumerate(params):
            # parameter_types에 타입 기록 (overloading signature용)
            fcfg.parameter_types.append(StaticCFGFactory.param_type_str(p_type))
            p_name = param_name(p_name, i)
            var = StaticCFGFactory.make_param_variable(
                an,  # 🔑
                p_type,
                p_name,
                scope="local"
            )
            fcfg.add_related_variable(var)
            fcfg.parameters.append(p_name)

        # (Phase 4, D6) modifier 는 구성 시점에 splice 하지 않는다 — (이름, 인자 식) 만 기록하고,
        #   디버깅 해석 때 실행 사본 위에서 합성한다(`Engine._compose_modifiers`). 정의가 뒤에 와도 된다.
        fcfg.modifier_invocations = list(modifiers or [])

        mixed = any(n for _t, n in returns) and not all(n for _t, n in returns)
        for i, (r_type, r_name) in enumerate(returns):
            if mixed and not r_name:                # (I65) 순서를 잃지 않게 — 이름 없는 반환도 값이 0 인 변수다
                r_name = f"\x1eret{i}"
            if r_name:
                rv = StaticCFGFactory.make_param_variable(
                    an,  # 🔑
                    r_type,
                    r_name,
                    scope="local",
                    is_return_param=True  # ★ Solidity 규약: 0으로 초기화
                )
                fcfg.add_related_variable(rv)
                fcfg.return_vars.append(rv)
            else:
                fcfg.return_types.append(r_type)

        # ───────────────────────────────────────────────────────────────
        # ❶  상태 변수 / 전역 변수 주입 – 라이브러리면 건너뛴다
        # ───────────────────────────────────────────────────────────────
        ccf = an.contract_cfgs[an.current_target_contract]

        # (1) state / constant variables  ─ 존재할 때만 주입
        #     현재 contract + parent 체인 순회
        # (2026-10-25) 파라미터·named return 이 같은 이름의 상태변수를 가리면 명시적 미지원 — 예전엔 아래 주입이 파라미터를
        #   덮어썼다(31_H_01 `wantToCVX(uint256 want)` vs 상태변수 `address want`).
        _locals = {p_name: "parameter" for _, p_name in params if p_name}
        _locals.update({r_name: "named return" for _, r_name in returns if r_name})

        def _inject_state_vars(cfg_obj):
            sv_node = getattr(cfg_obj, "state_variable_node", None)
            if sv_node and getattr(sv_node, "variables", None):
                for v in sv_node.variables.values():
                    if v.identifier in _locals:
                        raise UnsupportedShadowing(name, v.identifier, _locals[v.identifier])
                    fcfg.add_related_variable(v)
            # parent 체인 재귀
            for parent_cfg in getattr(cfg_obj, "parent_cfgs", {}).values():
                _inject_state_vars(parent_cfg)
        _inject_state_vars(ccf)

        # (2) 글로벌 변수 (block.timestamp 등) ─ ContractCFG 만 가짐
        if getattr(ccf, "globals", None):
            for gv in ccf.globals.values():
                fcfg.add_related_variable(gv)

        # ───────────────────────────────────────────────────────────────
        # ❷  entry-env 스냅 + entry_node.variables 초기화
        # ───────────────────────────────────────────────────────────────
        entry_vars = VariableEnv.copy_variables(fcfg.related_variables)
        fcfg.entry_env = entry_vars  # ★ 함수 진입 스냅샷
        fcfg.assign_env.update(entry_vars)
        fcfg.entry_node.variables.update(entry_vars)  # ★ entry_node에도 복사
        return fcfg

    @staticmethod
    def make_param_variable(an: ContractAnalyzer,
                            sol_type: SolType,
                            ident: str,
                            *,
                            scope: str = "local",
                            is_return_param: bool = False
                            ) -> Variables | ArrayVariable | StructVariable | EnumVariable:
        """
        파라미터·리턴 변수 1개 생성 + 기본 interval 초기화.
        ▶ 기존 ContractAnalyzer._make_param_variable 의 로직 그대로,
          차이점은 `an` 인스턴스를 첫 인자로 받아 snap·structDef 등에 접근.

        ★ is_return_param=True인 경우, Solidity 규약에 따라 0으로 초기화 (sound & precise)
           - input parameter: TOP으로 초기화 (호출자가 어떤 값이든 전달 가능)
           - return parameter: 0으로 초기화 (Solidity가 자동으로 0 초기화)
        """
        ccf = an.contract_cfgs[an.current_target_contract]

        # ──────────────────────────── ① array ────────────────────────────
        if sol_type.typeCategory == "array":
            arr = ArrayVariable(
                identifier=ident,
                base_type=sol_type.arrayBaseType,
                array_length=sol_type.arrayLength,
                is_dynamic=sol_type.isDynamicArray,
                scope=scope,
                data_location=sol_type.dataLocation,
            )

            arr.initialize_default_by_base_type(is_return_param=is_return_param)

            an.register_var(arr)
            return arr

        # (2026-11-26) named storage 반환 `returns (D storage d)` = 묶이지 않은 참조 — 함수 안에서 `d = 경로` 로 묶는다
        if is_return_param and getattr(sol_type, "dataLocation", None) == "storage" \
                and sol_type.typeCategory in ("struct", "array", "mapping"):
            ref = StorageRef(identifier=ident, typeInfo=sol_type, scope=scope)
            an.register_var(ref)
            return ref

        # ──────────────────────────── ② struct ───────────────────────────
        if sol_type.typeCategory == "struct":
            sv = StructVariable(identifier=ident, struct_type=sol_type, scope=scope)
            sv.initialize_struct()

            an.register_var(sv)
            return sv

        # ──────────────────────────── ③ enum ────────────────────────────
        if sol_type.typeCategory == "enum":
            ev = EnumVariable(identifier=ident,
                              enum_type=sol_type,
                              scope=scope)
            # (2026-11-27) 파라미터 = 모름(생성자 기본), named return 변수 = 0 값(첫 멤버)
            if is_return_param:
                ev.set_zero()
            return ev

        # ──────────────────────────── ④ interface (address로 취급) ────────
        if sol_type.typeCategory == "interface":
            v = Variables(identifier=ident, scope=scope)
            v.typeInfo = sol_type
            v.value = AddressSet.top()
            an.register_var(v)
            return v

        # ──────────────────────────── ④-b 함수 타입 (2026-10-23) ─────────
        #   함수 포인터 값은 ⊤ 만 표현한다(Domain/FunctionRef.py).
        if sol_type.typeCategory == "function":
            v = Variables(identifier=ident, scope=scope)
            v.typeInfo = sol_type
            v.value = FunctionRef.top()
            an.register_var(v)
            return v

        # ──────────────────────────── ⑥ mapping ──────────────────────────
        # storage 파라미터는 caller의 실제 mapping을 aliasing해야 하는 게
        # Solidity 시맨틱스지만, 이 함수의 ① array 분기도 storage 배열
        # 파라미터를 caller와 잇지 않고 독립적인 fresh 값으로 근사하는 것과
        # 같은 컨벤션으로, 여기서도 진짜 aliasing 없이 fresh & empty
        # MappingVariable을 만든다 — 키별 값은 기존 lazy 경로
        # (MappingVariable.get_or_create/_make_value)가 실제 접근 시점에
        # 알아서 채운다.
        if sol_type.typeCategory == "mapping":
            mv = MappingVariable(
                identifier=ident,
                key_type=sol_type.mappingKeyType,
                value_type=sol_type.mappingValueType,
                scope=scope,
                data_location=sol_type.dataLocation,
            )
            an.register_var(mv)
            return mv

        # ──────────────────────────── ⑤ elementary ───────────────────────
        if sol_type.typeCategory == "elementary":
            v = Variables(identifier=ident, scope=scope)
            v.typeInfo = sol_type
            et = sol_type.elementaryTypeName

            if et.startswith("int"):
                bits = sol_type.intTypeLength or 256
                v.value = IntegerInterval(0, 0, bits) if is_return_param else IntegerInterval.top(bits)
            elif et.startswith("uint"):
                bits = sol_type.intTypeLength or 256
                v.value = UnsignedIntegerInterval(0, 0, bits) if is_return_param else UnsignedIntegerInterval.top(bits)
            elif et == "bool":
                v.value = BoolInterval(0, 0) if is_return_param else BoolInterval.top()
            elif et == "address":
                # address의 기본값은 address(0)
                v.value = AddressSet(ids={0}) if is_return_param else AddressSet.top()
            elif et.startswith("bytes") and et[5:].isdigit():
                # (2026-12-04 사용자 승인) bytesN — 이름 붙은 반환 변수는 0 으로 시작한다(Solidity 기본값). 예전엔 둘 다 심볼 문자열이라
                #   0 으로 초기화되지 않았고 BytesSet 과 합류하면 예외였다.
                from Domain.BytesSet import BytesSet
                n = int(et[5:])
                v.value = BytesSet(values={0}, byte_size=n) if is_return_param else BytesSet.top(n)
            elif et in ("string", "bytes") and is_return_param:
                v.value = ""                # (2026-12-04) 빈 문자열·빈 bytes 로 시작(지역변수의 기본값과 같은 표현)
            else:  # 파라미터 string / bytes — 심볼(입력마다 다른 값)
                v.value = f"symbol_{ident}"

            an.register_var(v)
            return v

        raise ValueError(f"Unsupported typeCategory '{sol_type.typeCategory}'")
