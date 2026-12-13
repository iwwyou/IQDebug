# 입력 어긋남 기록 목록 — 하네스와 IQDebug 가 다른 입력으로 돈 케이스

2026-12-12, baseline 세션.

이 목록에 있는 케이스의 하네스 실행 기록은 두 도구 비교 집계(건전성·정밀도·경로)에서 따로 둔다. 하네스 결과 파일(`results/exec/*.jsonl`)은 고치지 않는다. 집계할 때 이 목록으로 거른다.

## 1. 생성기 값 어긋남 (VERIFY_I-2026-12-12-39 (A), d2-a.15 에서 해소)

해당 판: a9q ~ d2-a.14 기록.

1. `EnumerableMap_0fe8f604::EnumerableMap._get(...)#C0`
   - `params.fields` 의 `map._entries[0..2]._value` 가 IQDebug 입력과 달랐다.
   - d2-a.15 값으로도 같은 0x32 panic·같은 경로다(B-2026-12-12-07).
2. `Payment_5f352aea::Payment.approve(address,address,uint256)#C0`·`#C2a`
   - IQDebug 는 `allowance()` 두 칸에 20·30 을 받았다. 하네스는 같은 수신자·selector 라 한 값을 줬다.

## 2. CG2 미적용 (B-2026-12-12-29, VERIFY_B-2026-12-12-29) — d2-a.16 기준 목록(a9q ~ a16 기록에 해당)

해당 판: a9q ~ d2-a.16 기록. 처리 방식은 결정 대기다.

- 하네스는 `receiver_address` 가 없거나(`no_receiver`) 반환이 튜플·struct 멤버(`returns_member`)인 externals 행에 mock 값을 놓지 못한다. 그래서 기본 mock 반환(1, 튜플은 첫 word)을 준다. IQDebug 는 케이스 값을 받는다.
- 아래 목록은 d2-a.16 externals 기준이다(16 케이스, 71 행).
  - 이전 판에는 행이 더 있었다. 예: Pool 두 C0 의 `getAssetPrice()` 는 a9q ~ a15 에서 no_receiver 였고, a16 에서 IQDebug 쪽이 ⊤(`ireturn_varying_args`)가 되어 맞춰졌다.
  - 이전 판의 정확한 행은 그 판 기록의 `materialize.cg2_unresolved` 로 본다.

1. `BorrowLogic_7463c8f8::BorrowLogic.executeRepay(mapping(address => struct DataTypes.ReserveData),mapping(uint256 => address),struct DataTypes.ReserveData,struct DataTypes.UserConfigurationMap,struct DataTypes.ExecuteRepayParams)#C0` — completeness unsupported, 행 10(no_receiver 7, returns_member 3).
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[0]` (returns_member)
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[1]` (returns_member)
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[2]` (returns_member)
   - `IScaledBalanceToken(reserveCache.variableDebtTokenAddress).getPreviousIndex()` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[0]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[1]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[2]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[3]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getUserLastUpdated()` (no_receiver)
   - `IVariableDebtToken(reserveCache.variableDebtTokenAddress).scaledTotalSupply()` (no_receiver)
2. `BorrowLogic_7463c8f8::BorrowLogic.executeRepay(mapping(address => struct DataTypes.ReserveData),mapping(uint256 => address),struct DataTypes.ReserveData,struct DataTypes.UserConfigurationMap,struct DataTypes.ExecuteRepayParams)#C2a` — completeness unsupported, 행 10(no_receiver 7, returns_member 3).
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[0]` (returns_member)
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[1]` (returns_member)
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[2]` (returns_member)
   - `IScaledBalanceToken(reserveCache.variableDebtTokenAddress).getPreviousIndex()` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[0]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[1]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[2]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[3]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getUserLastUpdated()` (no_receiver)
   - `IVariableDebtToken(reserveCache.variableDebtTokenAddress).scaledTotalSupply()` (no_receiver)
3. `BorrowLogic_7463c8f8::BorrowLogic.executeRepay(mapping(address => struct DataTypes.ReserveData),mapping(uint256 => address),struct DataTypes.ReserveData,struct DataTypes.UserConfigurationMap,struct DataTypes.ExecuteRepayParams)#C2b` — completeness unsupported, 행 10(no_receiver 7, returns_member 3).
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[0]` (returns_member)
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[1]` (returns_member)
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[2]` (returns_member)
   - `IScaledBalanceToken(reserveCache.variableDebtTokenAddress).getPreviousIndex()` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[0]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[1]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[2]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[3]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getUserLastUpdated()` (no_receiver)
   - `IVariableDebtToken(reserveCache.variableDebtTokenAddress).scaledTotalSupply()` (no_receiver)
4. `BorrowLogic_7463c8f8::BorrowLogic.executeRepay(mapping(address => struct DataTypes.ReserveData),mapping(uint256 => address),struct DataTypes.ReserveData,struct DataTypes.UserConfigurationMap,struct DataTypes.ExecuteRepayParams)#C3` — completeness unsupported, 행 10(no_receiver 7, returns_member 3).
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[0]` (returns_member)
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[1]` (returns_member)
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[2]` (returns_member)
   - `IScaledBalanceToken(reserveCache.variableDebtTokenAddress).getPreviousIndex()` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[0]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[1]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[2]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[3]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getUserLastUpdated()` (no_receiver)
   - `IVariableDebtToken(reserveCache.variableDebtTokenAddress).scaledTotalSupply()` (no_receiver)
5. `ConsiderationInternal_1aec7f11::ConsiderationInternal._transfer(struct ReceivedItem,address,address)#C0` — completeness unsupported, 행 1(no_receiver 1, returns_member 0).
   - `ProxyInterface(proxy).implementation()` (no_receiver)
6. `ConsiderationInternal_1aec7f11::ConsiderationInternal._transfer(struct ReceivedItem,address,address)#C2a` — completeness full, 행 1(no_receiver 1, returns_member 0).
   - `ProxyInterface(proxy).implementation()` (no_receiver)
7. `ConsiderationInternal_1aec7f11::ConsiderationInternal._transfer(struct ReceivedItem,address,address)#C2b` — completeness unsupported, 행 1(no_receiver 1, returns_member 0).
   - `ProxyInterface(proxy).implementation()` (no_receiver)
8. `ERC721TokenVault_a6ab271f::TokenVault._sendETHOrWETH(address,uint256)#C0` — completeness full, 행 1(no_receiver 1, returns_member 0).
   - `IWETH(weth).balanceOf()` (no_receiver)
9. `Keep3rV2OracleFactory_b597777e::Keep3rV2OracleFactory.work()#C0` — completeness partial, 행 2(no_receiver 2, returns_member 0).
   - `IKeep3rV1Helper().getQuoteLimit()` (no_receiver)
   - `KP3R.KPRH()` (no_receiver)
10. `PoolConfigurator_4832e4e1::PoolConfigurator.disableBorrowingOnReserve(address)#C0` — completeness full, 행 3(no_receiver 2, returns_member 1).
   - `_pool.getConfiguration().data` (returns_member)
   - `aclManager.isPoolAdmin()` (no_receiver)
   - `aclManager.isRiskAdmin()` (no_receiver)
11. `PoolConfigurator_4832e4e1::PoolConfigurator.setSupplyCap(address,uint256)#C0` — completeness full, 행 3(no_receiver 2, returns_member 1).
   - `_pool.getConfiguration().data` (returns_member)
   - `aclManager.isPoolAdmin()` (no_receiver)
   - `aclManager.isRiskAdmin()` (no_receiver)
12. `PoolConfigurator_4832e4e1::PoolConfigurator.setSupplyCap(address,uint256)#C2a` — completeness full, 행 3(no_receiver 2, returns_member 1).
   - `_pool.getConfiguration().data` (returns_member)
   - `aclManager.isPoolAdmin()` (no_receiver)
   - `aclManager.isRiskAdmin()` (no_receiver)
13. `Pool_ed7a711b::Pool.getUserAccountData(address)#C0` — completeness partial, 행 3(no_receiver 3, returns_member 0).
   - `IERC20(currentReserve.stableDebtTokenAddress).balanceOf()` (no_receiver)
   - `IScaledBalanceToken(currentReserve.aTokenAddress).scaledBalanceOf()` (no_receiver)
   - `IScaledBalanceToken(currentReserve.variableDebtTokenAddress).scaledBalanceOf()` (no_receiver)
14. `Pool_ed7a711b::Pool.setUserUseReserveAsCollateral(address,bool)#C0` — completeness partial, 행 9(no_receiver 9, returns_member 0).
   - `IERC20(currentReserve.stableDebtTokenAddress).balanceOf()` (no_receiver)
   - `IERC20(reserveCache.aTokenAddress).balanceOf()` (no_receiver)
   - `IScaledBalanceToken(currentReserve.aTokenAddress).scaledBalanceOf()` (no_receiver)
   - `IScaledBalanceToken(currentReserve.variableDebtTokenAddress).scaledBalanceOf()` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[0]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[1]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[2]` (no_receiver)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[3]` (no_receiver)
   - `IVariableDebtToken(reserveCache.variableDebtTokenAddress).scaledTotalSupply()` (no_receiver)
15. `RewardsManager_5daae4e9::RewardsManager.rescueTokens(address[],uint256[],address)#C0` — completeness full, 행 2(no_receiver 2, returns_member 0).
   - `token.allowance()` (no_receiver)
   - `token.balanceOf()` (no_receiver)
16. `RewardsManager_5daae4e9::RewardsManager.rescueTokens(address[],uint256[],address)#C3` — completeness unsupported, 행 2(no_receiver 2, returns_member 0).
   - `token.allowance()` (no_receiver)
   - `token.balanceOf()` (no_receiver)

## 3. CG2 미적용 — d2-a.17 기준 남은 행(DECISIONS 27-37 뒤, 하네스 수정 전)

- 27-37 (1)(2)로 생성기가 칸을 비우거나 수신자를 풀어서 71 행이 45 행으로 줄었다.
- 남은 45 행은 하네스 몫((3) 실행 중 수신자, (4) 튜플·struct 반환)이거나 I41(엔진 키가 수신자 인자를 잃음)이다.
- 하네스를 고치기 전까지 d2-a.17 기록에서 아래 케이스는 입력 어긋남이다.

1. `BorrowLogic_7463c8f8::BorrowLogic.executeRepay(mapping(address => struct DataTypes.ReserveData),mapping(uint256 => address),struct DataTypes.ReserveData,struct DataTypes.UserConfigurationMap,struct DataTypes.ExecuteRepayParams)#C0` — completeness unsupported, 행 7(no_receiver 0, returns_member 7).
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[0]` (returns_member)
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[1]` (returns_member)
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[2]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[0]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[1]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[2]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[3]` (returns_member)
2. `BorrowLogic_7463c8f8::BorrowLogic.executeRepay(mapping(address => struct DataTypes.ReserveData),mapping(uint256 => address),struct DataTypes.ReserveData,struct DataTypes.UserConfigurationMap,struct DataTypes.ExecuteRepayParams)#C2a` — completeness unsupported, 행 7(no_receiver 0, returns_member 7).
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[0]` (returns_member)
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[1]` (returns_member)
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[2]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[0]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[1]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[2]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[3]` (returns_member)
3. `BorrowLogic_7463c8f8::BorrowLogic.executeRepay(mapping(address => struct DataTypes.ReserveData),mapping(uint256 => address),struct DataTypes.ReserveData,struct DataTypes.UserConfigurationMap,struct DataTypes.ExecuteRepayParams)#C2b` — completeness unsupported, 행 7(no_receiver 0, returns_member 7).
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[0]` (returns_member)
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[1]` (returns_member)
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[2]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[0]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[1]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[2]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[3]` (returns_member)
4. `BorrowLogic_7463c8f8::BorrowLogic.executeRepay(mapping(address => struct DataTypes.ReserveData),mapping(uint256 => address),struct DataTypes.ReserveData,struct DataTypes.UserConfigurationMap,struct DataTypes.ExecuteRepayParams)#C3` — completeness unsupported, 행 7(no_receiver 0, returns_member 7).
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[0]` (returns_member)
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[1]` (returns_member)
   - `IReserveInterestRateStrategy(reserve.interestRateStrategyAddress).calculateInterestRates()[2]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[0]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[1]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[2]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[3]` (returns_member)
5. `ConsiderationInternal_1aec7f11::ConsiderationInternal._transfer(struct ReceivedItem,address,address)#C0` — completeness unsupported, 행 1(no_receiver 1, returns_member 0).
   - `ProxyInterface(proxy).implementation()` (no_receiver)
6. `ConsiderationInternal_1aec7f11::ConsiderationInternal._transfer(struct ReceivedItem,address,address)#C2a` — completeness full, 행 1(no_receiver 1, returns_member 0).
   - `ProxyInterface(proxy).implementation()` (no_receiver)
7. `ConsiderationInternal_1aec7f11::ConsiderationInternal._transfer(struct ReceivedItem,address,address)#C2b` — completeness unsupported, 행 1(no_receiver 1, returns_member 0).
   - `ProxyInterface(proxy).implementation()` (no_receiver)
8. `Keep3rV2OracleFactory_b597777e::Keep3rV2OracleFactory.work()#C0` — completeness partial, 행 1(no_receiver 1, returns_member 0).
   - `IKeep3rV1Helper().getQuoteLimit()` (no_receiver)
9. `PoolConfigurator_4832e4e1::PoolConfigurator.disableBorrowingOnReserve(address)#C0` — completeness full, 행 3(no_receiver 2, returns_member 1).
   - `_pool.getConfiguration().data` (returns_member)
   - `aclManager.isPoolAdmin()` (no_receiver)
   - `aclManager.isRiskAdmin()` (no_receiver)
10. `PoolConfigurator_4832e4e1::PoolConfigurator.setSupplyCap(address,uint256)#C0` — completeness full, 행 3(no_receiver 2, returns_member 1).
   - `_pool.getConfiguration().data` (returns_member)
   - `aclManager.isPoolAdmin()` (no_receiver)
   - `aclManager.isRiskAdmin()` (no_receiver)
11. `PoolConfigurator_4832e4e1::PoolConfigurator.setSupplyCap(address,uint256)#C2a` — completeness full, 행 3(no_receiver 2, returns_member 1).
   - `_pool.getConfiguration().data` (returns_member)
   - `aclManager.isPoolAdmin()` (no_receiver)
   - `aclManager.isRiskAdmin()` (no_receiver)
12. `Pool_ed7a711b::Pool.setUserUseReserveAsCollateral(address,bool)#C0` — completeness partial, 행 4(no_receiver 0, returns_member 4).
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[0]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[1]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[2]` (returns_member)
   - `IStableDebtToken(reserveCache.stableDebtTokenAddress).getSupplyData()[3]` (returns_member)

합계: 12 케이스, 45 행.

## 4. 하네스 수정 뒤 상태(B-2026-12-12-34, DECISIONS 27-37 (3)(4) 반영)

- §3 의 45 행은 하네스 수정 뒤 d2-a.17 실행(`results/exec/a17_cg2fix_mismatch12`, `pilot_v2_100_a17_cg2fix`)에서 모두 처리된다. 처리 결과는 셋이다.
  - 자리에 값이 놓인 행 35: 튜플·struct 반환이다. `eth_call` 로 놓인 word 를 확인했다.
  - 실행 중 수신자를 찾아 놓인 행 4: `aclManager.isRiskAdmin()` 3, `IKeep3rV1Helper().getQuoteLimit()` 1.
  - 그 경로에서 호출되지 않은 행 6(`cg2_not_called`): `aclManager.isPoolAdmin()` 3, `ProxyInterface(proxy).implementation()` 3. 값이 쓰이지 않았으므로 어긋남이 아니다.
- 그래서 이 하네스 판의 d2-a.17 기록에서 CG2 미적용 어긋남은 0 이다. §2·§3 은 그 전 하네스 판 기록에 해당한다.

## 5. 대상 잔고 미적용 (VERIFY_R-2026-12-12-03 §3, VERIFY_B-2026-12-12-38) — d2-b.2 까지의 모든 기록

- 해당 케이스: Address.sendValue, AniaLottery.withdraw. 두 함수 모두 판·케이스 종류(C0·C2·C3·B0)를 가리지 않고 해당한다.
- 어긋남: 두 함수는 `iqdebug["address(this).balance"]` 에만 값이 있다(d2-b.2 에서 20, 10). 케이스의 state·context·externals 에는 그 값이 없다. 하네스는 대상 컨트랙트 잔고를 놓지 않아서, 구체 실행 쪽 잔고는 0 이다.
- 실행에 준 영향(d2-b.2 B0, `pilot_v2_b2_wo_merge`):
  - Address.sendValue 는 `require(address(this).balance >= amount)`(Address.sol:55)에서 되돌려진다. IQDebug 쪽은 통과한다.
  - AniaLottery.withdraw 는 정상 종료다. 경로는 같지만 보내는 값이 0 과 10 으로 다르다.
- 해소: 생성기 d2-b.3 이 `context["address(this).balance"]` 를 싣고(DECISIONS 27-40 (사)), 하네스가 호출 전 대상 잔고를 B − msg.value 로 놓는다(B-2026-12-12-38). 그 판 실행부터 어긋남이 없다. 확인 근거는 `materialize.target_balance_set` 이다.
- 같은 꼴이지만 입력 칸이 없는 경우(잔고 칸 없이 ETH 를 보냄, C8 `value_transfer_balance` partial)는 어긋남이 아니라 partial 한계로 센다. SpaceMonkey.transferToAddressETH, TokenVault._sendETHOrWETH(C8 범위는 확인 중), ConsiderationInternal._transfer 가 여기에 든다.
