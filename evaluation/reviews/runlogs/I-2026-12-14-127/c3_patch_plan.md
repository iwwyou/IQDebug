# C3 구현 적용안 — (5) 단계에서 적용 (before 를 뜬 뒤)

## 1. 코어 고리 (사용자 승인: 이 고리에 한함, C-37 덧붙임)

`Interpreter/Engine.py` `_capture_callee_states` 끝, `store[...] = {...}` 바로 뒤:

```python
        # (2026-12-14 사용자 결정 C-37 ② — LOG_impl I-128) callee 상태를 떠내는 자리의 명시적 고리. 기본 None = 아무 일도 하지 않는다.
        #   engine_api 가 evaluate 동안만 C3(require·assert 실패 쪽 MayFail) 계산 함수를 단다 — 살아 있는 callee 환경은 여기에만 있다.
        hook = getattr(an, "callee_capture_hook", None)
        if hook is not None:
            hook(self, fcfg, (site, ordinal, cname, fname))
```

## 2. engine_api

1. `CFGNode` 마지막에 `may_fail: Optional[str] = None`, `CfgWithStates` 마지막에 `termination: Optional[dict] = None`.
2. 모듈 함수 `_c3_nodes(engine, ca, fcfg) -> dict[uid, str]`(c3_draft.c3_target 의 노드 루프 — 대상·callee 공용),
   `_c3_tags(fcfg) -> list[str]`(꼬리표: has_checked_arith = unchecked 밖 `+ - * ** ++ --`, has_div_mod = `/ %`,
   has_array_index = index 접근, has_external_call = 노드 callees 에 enterable=False).
   계산 전후 저장·복원: `_frozen_callee_states`(사전 사본), `analysis_per_line`, `engine._call_site_node`, `_record_enabled`,
   `ca.callee_capture_hook`(계산 중엔 None — 조건식 안 호출이 다시 고리를 부르지 않게).
3. `_interpret()` 앞에서 `ca.callee_capture_hook = hook`(callee 결과를 `self._c3_callee[(site, ordinal, cname, fname)]` 에 적재),
   `finally` 에서 None. `_build_callees` 가 만든 key(`site#ordinal#cname.cfunc`)로 callee CFG 노드에 may_fail 을 채운다.
4. evaluate 끝에서(직렬화가 끝난 뒤) 대상 노드 MayFail → `cfg.nodes[i].may_fail`, termination = c3_draft 의 규칙 +
   callee 쪽 revert 도달(도달한 호출 지점의 callee 노드에 may_fail 이 있으면)·`tags`·`scope`.
5. `frontend/src/types/result.ts`: `CFGNode.may_fail?: string | null`, `CfgWithStates`(또는 AnalysisResult 쪽 해당 타입)
   `termination?: { mode, normal_exit, revert_reach, sources, unknown, tags, scope } | null`. `npx tsc --noEmit`.

## 3. 회귀
- (a) c3_replay cmp before/after — 250 케이스 sha 동일.
- (b) temp/test_*.py 전부(test_determinism 포함), (c) 생성기 t1b 일부 재생성 비교(deps 재빌드 뒤), (d) 새 손 예제 + forge 실측(never_fails 인데 revert 하는 사례 없음).
- deps 재빌드: `build_deps.py --jobs 1`(약 7 분) — 코어 지문이 바뀐다.
