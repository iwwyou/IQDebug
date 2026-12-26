"""분석 오류 분류 (2026-10-22, 사용자 결정 — 증분 편집 트랜잭션).

SourceError = **사용자 소스가 언어 규칙을 어긴다는 확실한 근거가 있는** 오류(예: 어디에도 선언되지 않은 타입).
  편집 중에는 흔히 생기므로 세션을 망가뜨리지 않는다 — 그 업데이트만 반영하지 않고 진단으로 돌려준다.
그 외 예외 = 엔진 내부 실패로 본다(애매하면 이쪽이 기본값 — 엔진 버그가 사용자 오류로 위장하면 발견되지 않는다).

ValueError 를 상속한다: 기존 호출부의 `except ValueError` 계약을 깨지 않기 위해서다.
"""


class SourceError(ValueError):
    def __init__(self, message: str, line: int | None = None):
        super().__init__(message)
        self.line = line


class UnresolvedName(ValueError):
    """(2026-10-23, 레지스트리) 다른 선언(컨트랙트·라이브러리·인터페이스·타입)을 **찾지 못한** 오류. `name` = 찾은 이름.
    의존성 레지스트리가 "선언이 아직 없다(Pending)" 와 "분석 실패(Invalid)" 를 가르는 데 쓴다.
    편집 세션의 분류(SourceError 냐 아니냐)는 바꾸지 않는다 — 소스 오류인 자리는 `UndefinedType` 을 쓴다."""
    def __init__(self, name: str, message: str):
        super().__init__(message)
        self.name = name


class UnsupportedShadowing(ValueError):
    """(2026-10-25, 사용자 결정) 파라미터·named return 이 같은 이름의 상태변수(상수 포함)를 가린다 — 합법 Solidity(경고만)지만
    환경이 변수를 이름 하나로 구분해(`env['want']`) 한쪽이 다른 쪽을 덮어쓴다(타입이 다르면 오류, 같으면 조용한 오분석).
    선언 정체성(DeclID) 기반 환경 = future work. 그 전까지는 명시적 미지원."""
    def __init__(self, func: str, name: str, kind: str):
        super().__init__(f"미지원: 함수 '{func}' 의 {kind} '{name}' 이 같은 이름의 상태변수를 가린다 "
                         f"(이름 충돌 — 선언 정체성 기반 환경은 future work)")
        self.func = func
        self.name = name


class AnnotationSyntaxError(ValueError):
    """(2026-10-25) 디버그 입력(`@StateVar/@Param/@GlobalVar/@IReturn`)·intent(`@During/@Post`) 한 줄이 문법에 맞지 않는다.
    예전엔 ANTLR 오류를 출력만 하고 복구된(일부가 빠진) 트리로 진행해 visitor 가 None 으로 죽거나 다른 술어로 조용히 처리됐다."""
    def __init__(self, text: str, errors: list):
        super().__init__(f"문법 오류 `{text}`: " + "; ".join(errors))
        self.text = text
        self.errors = errors


class GrammarGapError(ValueError):
    """(2026-12-04 사용자 승인, KNOWN_ISSUES I9) 코드 줄이 IQDebug 문법(Parser/Solidity.g4 의 interactive 규칙)에 맞지 않는다.
    해석하는 코드는 solc 컴파일 게이트를 통과했으므로 소스 오류(SourceError)가 아니라 **우리 문법·문맥 판정의 결손**이다 —
    엔진 내부 실패로 분류한다. 예전엔 ANTLR 오류를 콘솔에만 찍고 복구된 트리를 정상 입력처럼 분석했다(조용한 오분석 —
    `} while (c);` 가 빈 while 루프가 된 do-while, `revert Errors.NotGov();` 가 두 문장이 된 것)."""
    def __init__(self, text: str, rule: str, errors: list):
        super().__init__(f"문법 결손(파서 규칙 {rule}) `{text[:120]}`: " + "; ".join(errors[:3]))
        self.text = text
        self.rule = rule
        self.errors = errors


class SkippedCallStorageRef(ValueError):
    """(2026-12-24, DECISIONS 58 — 사용자 "전용 예외로 해야 하지 않을까 싶긴 한데 2번", LOG_impl I-218 이어서 96) storage 참조를 돌려주는 호출을 해석기가
    들어가지 않았다(재귀·본문 없음·함수 변수 — DECISIONS C-45 의 까닭) — 그 참조가 가리키는 자리를 계산하지 않으므로 명시적으로 멈춘다. 엔진 결손이 아니라
    정해 둔 미지원 범위다(Yul 미지원 27-21 과 같은 꼴, 생성기 unsupported 사유 `skipped_call_storage_ref` = 칸 덮기 감사 §8-6 의 7 과 같은 이름).
      why     recursion · no_body · variable(해석기 engine._skipped_call 의 까닭)
      callee  들어가지 않은 함수의 이름(`C.f`)·함수 변수 식
      name    그 참조를 묶는 storage 지역 이름"""
    WHYS = ("recursion", "no_body", "variable")

    def __init__(self, why: str, callee: str, name: str, text: str):
        assert why in self.WHYS, why
        super().__init__(f"storage 참조 '{name}' = `{text}`: 들어가지 않는 호출({why}, {callee})이 돌려준 storage 참조 — "
                         f"해석기가 본문을 따라가지 않아 그 자리를 계산하지 않는다(DECISIONS 58)")
        self.why = why
        self.callee = callee
        self.name = name


class YulUnsupported(ValueError):
    """(2026-12-11 사용자 승인, DECISIONS 27-21) 인라인 어셈블리(Yul) 중 엔진이 해석하지 않는 구문이 **실행되려 한다** —
    결과가 sound 하지 않으므로 명시적으로 멈춘다. 엔진 내부 실패가 아니라 정해 둔 미지원 범위다(생성기는 unsupported 사유 `yul`).
    `kind` 는 표식을 만든 자리(visitor·YulEval)가 정한다 — 메시지 문자열로 다시 가르지 않는다.
      control    Yul 제어 흐름·사용자 정의 함수(if·for·switch·case·default·function·leave·break·continue·다중 반환)
      terminate  실행 컨텍스트 종료(return·stop·selfdestruct, 식 안의 revert·invalid)
      pointer    참조의 위치를 직접 다룸 — storage 참조의 `.slot`/`.offset`, 참조 타입 변수에 Yul 대입(포인터 재지정)
      state_op   memory·storage·외부 호출·생성 연산(mload·mstore·sload·sstore·tstore·call·create …)
      value      Yul word 와 Solidity 값 도메인 사이를 옮기지 못함(string 리터럴, enum·그 밖 타입 변수에 대입)
      unparsed   줄 하나로는 문장이 아닌 Yul 조각
    그 밖의 Yul 오류(선언 안 된 이름, ⊥ word, 모르는 식 문맥)는 엔진 결손이므로 이 예외를 쓰지 않는다."""
    KINDS = ("control", "terminate", "pointer", "state_op", "value", "unparsed")

    def __init__(self, kind: str, what: str, message: str):
        assert kind in self.KINDS, kind
        super().__init__(message)
        self.kind = kind
        self.what = what


class StorageParamUnbound(ValueError):
    """(2026-12-26 사용자 결정 — 검증 세션 전달, LOG_impl I-2026-12-24-218 이어서 187 "응 그렇게 진행해줘", 이어서 190 "응 그렇게 미지원으로 하고 회귀에
    같이 넣자") 대상 함수 자신의 storage 참조 파라미터를 거치는 접근(읽기·쓰기·다른 함수에 넘기기)이 있다 — 입력과 상관없이 명시적으로 멈춘다(미지원).
    그 참조가 어느 상태변수를 가리키는지는 소스만으로 알 수 없다(같은 함수가 여러 자리에서 불림). 예전의 "어느 상태변수와도 겹치지 않는 따로 된 자리"
    가정은 실제 호출에서 일어나지 않는 가정이라 거두었고(이어서 187), 가리킬 곳을 골라 해석하던 길도 지웠다(이어서 190 — 무엇은 되고 무엇은 안 되는 것이
    일관되지 않음). 엔진 결손이 아니라 정해 둔 미지원 범위다(Yul 미지원 27-21 과 같은 꼴, 생성기 unsupported 사유 `storage_param_unbound`).
    라이브러리 대상 함수도 같다(27-20). 불린 함수의 storage 파라미터는 부르는 쪽 인자로 묶이므로 여기에 오지 않는다. 어디든 가리킬 수 있음(may-alias)으로
    해석하는 길은 학위논문.
      params  쓰이는 storage 참조 파라미터 이름들(선언 차례)
      fn      대상 함수 이름"""

    def __init__(self, params, fn: str):
        self.params = list(params)
        self.fn = fn
        super().__init__(f"{fn}: 대상 함수 자신의 storage 참조 파라미터 {', '.join(self.params)} 를 쓰는 함수는 지원하지 않는다 — 어느 상태변수를 "
                         f"가리키는지 소스만으로 알 수 없어 해석하지 않는다")


class UndefinedType(SourceError, UnresolvedName):
    """어디에도 선언이 없는 타입 이름 — 소스 오류(SourceError)이면서 미해석 이름(UnresolvedName)."""
    def __init__(self, name: str, message: str, line: int | None = None):
        ValueError.__init__(self, message)     # 두 부모의 __init__ 은 super() 로 이어져 인자가 맞지 않는다 — 필드를 직접 둔다
        self.line = line
        self.name = name
