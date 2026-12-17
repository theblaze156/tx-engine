"""
Pool Scorer: ранжирование пулов и транзакций по profit_net.

Модели:
  1. ProfitNet Score    — нетто-прибыль после всех издержек
  2. Pool Efficiency    — эффективность пула (throughput / cost)
  3. Gas Optimization   — минимизация gas cost при заданном SLA
  4. Multi-Pool Router  — маршрутизация транзакции в лучший пул
"""
import math
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional


class TxType(str, Enum):
    SIMPLE_TRANSFER = "simple_transfer"
    TOKEN_SWAP = "token_swap"
    NFT_MINT = "nft_mint"
    CONTRACT_CALL = "contract_call"
    BRIDGE = "bridge"
    ARBITRAGE = "arbitrage"


@dataclass
class PoolMetrics:
    """Метрики одного пула (адаптера/сети)"""
    pool_id: str
    chain_id: str
    avg_gas_price_gwei: float = 1.0
    avg_block_time_sec: float = 12.0
    success_rate: float = 0.95
    avg_confirmations: int = 1
    base_fee_gwei: float = 0.5
    priority_fee_gwei: float = 0.1
    l1_fee_gwei: float = 0.0          # для L2: cost подачи в L1
    MEV_risk_score: float = 0.0       # 0=нет MEV риска, 1=высокий
    total_tx_processed: int = 0
    total_gas_spent_wei: int = 0
    total_profit_wei: int = 0


@dataclass
class TxProfile:
    """Профиль транзакции для скоринга"""
    tx_type: TxType = TxType.SIMPLE_TRANSFER
    value_wei: int = 0
    gas_limit: int = 21000
    urgency: float = 0.5              # 0=не срочно, 1=критично
    max_fee_gwei: float = 100.0       # максимум который готов заплатить
    min_profit_wei: int = 0           # минимальная прибыль для исполнения
    slack_tolerance_sec: float = 60.0 # допустимая задержка


@dataclass
class ProfitNetResult:
    """Результат расчёта profit_net для одной транзакции"""
    tx_id: str
    pool_id: str
    gross_profit_wei: int
    gas_cost_wei: int
    l1_cost_wei: int
    mev_risk_cost_wei: int
    retry_cost_wei: int
    net_profit_wei: int
    profit_margin: float              # net / gross
    score: float                      # нормализованный скор [0, 1]
    recommended: bool                 # рекомендовать к исполнению


class ProfitNetCalculator:
    """
    Калькулятор нетто-прибыли.
    
    profit_net = gross_profit 
               - gas_cost 
               - l1_cost (для L2)
               - mev_risk_cost 
               - retry_cost (ожидаемые потери от ретраев)
    
    Все величины в wei.
    """

    def __init__(self, pools: Dict[str, PoolMetrics]):
        self.pools = pools

    def gas_cost(self, pool: PoolMetrics, gas_limit: int) -> int:
        """Стоимость газа в wei"""
        total_fee_gwei = (
            pool.base_fee_gwei
            + pool.priority_fee_gwei
        )
        return int(gas_limit * total_fee_gwei * 1e9)

    def l1_cost(self, pool: PoolMetrics, gas_limit: int) -> int:
        """L1 cost для L2 транзакций (calldata compression)"""
        if pool.l1_fee_gwei <= 0:
            return 0
        # Приблизительно: L2 tx занимает ~16/21 часть L1 gas
        l1_gas = int(gas_limit * 0.76)
        return int(l1_gas * pool.l1_fee_gwei * 1e9)

    def mev_risk_cost(self, pool: PoolMetrics, value_wei: int) -> int:
        """
        Ожидаемые потери от MEV (sandwich, front-run).
        Модель: value * MEV_risk_score * 0.01 (1% от value при высоком риске)
        """
        if pool.MEV_risk_score <= 0 or value_wei <= 0:
            return 0
        return int(value_wei * pool.MEV_risk_score * 0.01)

    def retry_cost(self, pool: PoolMetrics, gas_limit: int, retries_expected: float = 0.3) -> int:
        """
        Ожидаемая стоимость ретраев.
        retries_expected = вероятность ретрая (0..1)
        """
        return int(self.gas_cost(pool, gas_limit) * retries_expected)

    def calculate(self, tx_id: str, pool_id: str, profile: TxProfile) -> ProfitNetResult:
        """Расчёт profit_net для транзакции в конкретном пуле"""
        pool = self.pools.get(pool_id)
        if not pool:
            raise ValueError(f"Unknown pool: {pool_id}")

        # Gross profit: value + urgency bonus (быстрее = ценнее)
        urgency_bonus = int(profile.value_wei * profile.urgency * 0.001)
        gross = profile.value_wei + urgency_bonus

        # Costs
        gas = self.gas_cost(pool, profile.gas_limit)
        l1 = self.l1_cost(pool, profile.gas_limit)
        mev = self.mev_risk_cost(pool, profile.value_wei)
        retry = self.retry_cost(pool, profile.gas_limit)

        # Net
        net = gross - gas - l1 - mev - retry
        margin = net / gross if gross > 0 else 0.0

        # Нормализованный скор [0, 1]
        # Скор = net_profit / max_fee (насколько укладываемся в бюджет)
        max_fee_wei = int(profile.max_fee_gwei * profile.gas_limit * 1e9)
        score = max(0.0, min(1.0, net / max_fee_wei)) if max_fee_wei > 0 else 0.0

        # Рекомендация: net > min_profit И score > 0.1
        recommended = net >= profile.min_profit_wei and score >= 0.1

        return ProfitNetResult(
            tx_id=tx_id,
            pool_id=pool_id,
            gross_profit_wei=gross,
            gas_cost_wei=gas,
            l1_cost_wei=l1,
            mev_risk_cost_wei=mev,
            retry_cost_wei=retry,
            net_profit_wei=net,
            profit_margin=margin,
            score=score,
            recommended=recommended,
        )

    def rank_pools(self, tx_id: str, profile: TxProfile) -> List[ProfitNetResult]:
        """Ранжировать все пулы по profit_net (убывание)"""
        results = []
        for pool_id in self.pools:
            try:
                r = self.calculate(tx_id, pool_id, profile)
                results.append(r)
            except Exception:
                pass
        return sorted(results, key=lambda x: x.net_profit_wei, reverse=True)

    def best_pool(self, tx_id: str, profile: TxProfile) -> Optional[ProfitNetResult]:
        """Лучший пул по profit_net"""
        ranked = self.rank_pools(tx_id, profile)
        return ranked[0] if ranked else None


class PoolEfficiencyTracker:
    """
    Отслеживание эффективности пулов в реальном времени.
    
    efficiency = (total_profit - total_gas_spent) / total_tx_processed
    
    Обновляется после каждой подтверждённой транзакции.
    """

    def __init__(self, pools: Dict[str, PoolMetrics]):
        self.pools = pools
        self._history: Dict[str, List[float]] = {pid: [] for pid in pools}

    def record_tx(
        self, pool_id: str, gas_spent_wei: int, profit_wei: int
    ) -> None:
        """Записать результат транзакции"""
        pool = self.pools.get(pool_id)
        if not pool:
            return
        pool.total_tx_processed += 1
        pool.total_gas_spent_wei += gas_spent_wei
        pool.total_profit_wei += profit_wei

        eff = self.efficiency(pool_id)
        self._history[pool_id].append(eff)
        # Хранить только последние 100 записей
        if len(self._history[pool_id]) > 100:
            self._history[pool_id] = self._history[pool_id][-100:]

    def efficiency(self, pool_id: str) -> float:
        """Текущая эффективность пула"""
        pool = self.pools.get(pool_id)
        if not pool or pool.total_tx_processed == 0:
            return 0.0
        net = pool.total_profit_wei - pool.total_gas_spent_wei
        return net / pool.total_tx_processed

    def avg_efficiency(self, pool_id: str, window: int = 20) -> float:
        """Средняя эффективность за последние N транзакций"""
        hist = self._history.get(pool_id, [])
        if not hist:
            return 0.0
        recent = hist[-window:]
        return sum(recent) / len(recent)

    def rank_by_efficiency(self) -> List[tuple[str, float]]:
        """Ранжирование пулов по эффективности (убывание)"""
        scored = [(pid, self.efficiency(pid)) for pid in self.pools]
        return sorted(scored, key=lambda x: x[1], reverse=True)


class AdaptivePoolRouter:
    """
    Маршрутизация транзакций с учётом profit_net и эффективности пулов.
    
    Алгоритм:
      1. Фильтр: пулы где score >= threshold
      2. Ранжирование: по combo_score = 0.6 * profit_score + 0.4 * efficiency
      3. Выбор: лучший пул с учётом load balancing
    """

    def __init__(
        self,
        calculator: ProfitNetCalculator,
        tracker: PoolEfficiencyTracker,
        profit_weight: float = 0.6,
        efficiency_weight: float = 0.4,
        load_balance_factor: float = 0.1,
    ):
        self.calc = calculator
        self.tracker = tracker
        self.profit_weight = profit_weight
        self.efficiency_weight = efficiency_weight
        self.load_balance_factor = load_balance_factor

    def combo_score(self, result: ProfitNetResult) -> float:
        """Комбинированный скор: profit + efficiency + load balance"""
        eff = self.tracker.avg_efficiency(result.pool_id)
        # Нормализовать efficiency к [0, 1] через tanh
        eff_norm = math.tanh(eff / 1e15) if eff != 0 else 0.5

        pool = self.calc.pools.get(result.pool_id)
        load = pool.total_tx_processed if pool else 0
        # Штраф за перегрузку (логарифмический)
        load_penalty = math.log(1 + load) / 10.0

        return (
            self.profit_weight * result.score
            + self.efficiency_weight * eff_norm
            - self.load_balance_factor * load_penalty
        )

    def route(self, tx_id: str, profile: TxProfile) -> List[str]:
        """
        Вернуть список pool_id в порядке приоритета.
        Первый = лучший для исполнения.
        """
        ranked = self.calc.rank_pools(tx_id, profile)
        if not ranked:
            return []

        scored = [(r.pool_id, self.combo_score(r)) for r in ranked if r.recommended]
        scored.sort(key=lambda x: x[1], reverse=True)

        return [pid for pid, _ in scored]


# === Демо с реальными параметрами сетей ===

def create_default_pools() -> Dict[str, PoolMetrics]:
    """Создать пулы с реалистичными параметрами mainnet сетей"""
    return {
        "ethereum": PoolMetrics(
            pool_id="ethereum",
            chain_id="1",
            avg_gas_price_gwei=15.0,
            avg_block_time_sec=12.0,
            success_rate=0.97,
            avg_confirmations=2,
            base_fee_gwei=12.0,
            priority_fee_gwei=2.0,
            l1_fee_gwei=0.0,
            MEV_risk_score=0.7,  # высокий MEV на mainnet
        ),
        "base": PoolMetrics(
            pool_id="base",
            chain_id="8453",
            avg_gas_price_gwei=0.05,
            avg_block_time_sec=2.0,
            success_rate=0.99,
            avg_confirmations=1,
            base_fee_gwei=0.03,
            priority_fee_gwei=0.01,
            l1_fee_gwei=0.02,  # L2 cost
            MEV_risk_score=0.2,  # низкий MEV
        ),
        "arbitrum": PoolMetrics(
            pool_id="arbitrum",
            chain_id="42161",
            avg_gas_price_gwei=0.1,
            avg_block_time_sec=0.25,
            success_rate=0.98,
            avg_confirmations=1,
            base_fee_gwei=0.08,
            priority_fee_gwei=0.01,
            l1_fee_gwei=0.015,
            MEV_risk_score=0.3,
        ),
    }


if __name__ == "__main__":
    pools = create_default_pools()
    calc = ProfitNetCalculator(pools)
    tracker = PoolEfficiencyTracker(pools)
    router = AdaptivePoolRouter(calc, tracker)

    # Тест: swap транзакция
    profile = TxProfile(
        tx_type=TxType.TOKEN_SWAP,
        value_wei=1_000_000_000_000_000_000,  # 1 ETH
        gas_limit=150_000,
        urgency=0.8,
        max_fee_gwei=50.0,
        min_profit_wei=100_000_000_000_000,  # 0.0001 ETH
    )

    print("=== ProfitNet Ranking ===")
    results = calc.rank_pools("swap-001", profile)
    for r in results:
        print(f"  {r.pool_id:12s}: net={r.net_profit_wei/1e18:.6f} ETH, "
              f"score={r.score:.3f}, recommended={r.recommended}")

    print("\n=== Pool Routing ===")
    route = router.route("swap-001", profile)
    print(f"  Best pools: {route}")

    print("\n=== Simulate 100 txs ===")
    import random
    for i in range(100):
        pool_id = random.choice(list(pools.keys()))
        gas = random.randint(100_000, 300_000)
        profit = random.randint(500_000_000_000_000, 2_000_000_000_000_000)
        tracker.record_tx(pool_id, gas * 1e9, profit)

    print("  Efficiency ranking:")
    for pid, eff in tracker.rank_by_efficiency():
        print(f"    {pid:12s}: {eff/1e15:.3f} QETH/tx")
