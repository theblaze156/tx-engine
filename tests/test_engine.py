import asyncio
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from core_engine_termux import StateStore, TxIntent, TxStatus
from evm_adapters import FeeEstimator, NonceManager
from fee_progression import PoolSizing
from pool_scorer import PoolMetrics, ProfitNetCalculator, TxProfile, TxType

ADDR = "0x7e3141Ff10DA06d90Cef4DB27b4D024d202bda15"


class FakeRPC:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    async def call(self, method, params):
        self.calls.append((method, params))
        value = self.responses[method]
        return value(method, params) if callable(value) else value


def test_state_store_save_and_load(tmp_path):
    store = StateStore(str(tmp_path / "test.db"))
    tx = TxIntent(
        tx_id="tx-save-1",
        chain_id="8453",
        sender=ADDR,
        payload={"to": ADDR, "value": 1, "data": "0x", "gas": 21000},
        status=TxStatus.QUEUED,
    )
    store.save(tx)

    active = store.load_active("8453")
    assert len(active) == 1
    assert active[0].tx_id == "tx-save-1"
    assert active[0].chain_id == "8453"
    assert active[0].sender == ADDR
    assert active[0].status == TxStatus.QUEUED


def test_nonce_manager_acquire():
    rpc = FakeRPC({"eth_getTransactionCount": "0x5"})
    manager = NonceManager(rpc)

    async def scenario():
        first = await manager.acquire(ADDR)
        second = await manager.acquire(ADDR)
        resynced = await manager.resync(ADDR)
        return first, second, resynced

    first, second, resynced = asyncio.run(scenario())
    assert first == 5
    assert second == 6
    assert resynced == 5


def test_fee_estimator_eip1559():
    rpc = FakeRPC({
        "eth_gasPrice": "0x3b9aca00",              # 1 gwei
        "eth_maxPriorityFeePerGas": "0x77359400",  # 2 gwei
    })
    estimator = FeeEstimator(rpc, eip1559=True)

    fees = asyncio.run(estimator.estimate(bump=1.0))
    assert fees["maxPriorityFeePerGas"] == 2_000_000_000
    assert fees["maxFeePerGas"] == 4_000_000_000

    legacy = asyncio.run(FeeEstimator(rpc, eip1559=False).estimate(bump=1.5))
    assert legacy == {"gasPrice": 1_500_000_000}


def test_profit_net_ranking():
    pools = {
        "ethereum": PoolMetrics(
            pool_id="ethereum",
            chain_id="1",
            base_fee_gwei=10.0,
            priority_fee_gwei=2.0,
            l1_fee_gwei=0.0,
            MEV_risk_score=0.7,
        ),
        "base": PoolMetrics(
            pool_id="base",
            chain_id="8453",
            base_fee_gwei=0.03,
            priority_fee_gwei=0.01,
            l1_fee_gwei=0.02,
            MEV_risk_score=0.2,
        ),
    }
    calculator = ProfitNetCalculator(pools)
    profile = TxProfile(
        tx_type=TxType.SIMPLE_TRANSFER,
        value_wei=10**16,
        gas_limit=21000,
        urgency=0.5,
        max_fee_gwei=100.0,
    )

    ranked = calculator.rank_pools("tx-rank-1", profile)
    assert [r.pool_id for r in ranked] == ["base", "ethereum"]
    assert ranked[0].net_profit_wei > ranked[1].net_profit_wei
    assert calculator.best_pool("tx-rank-1", profile).pool_id == "base"


def test_pool_sizing_logarithmic():
    sizing = PoolSizing(base_size=256, load_factor=0.1, max_size=10000)
    small = sizing.optimal_size(10)
    medium = sizing.optimal_size(100)
    large = sizing.optimal_size(1000)

    assert 0 < small < medium < large
    assert large == min(int(256 * math.log(1 + 0.1 * 1000)), 10000)
    assert sizing.optimal_size(10**9) <= sizing.max_size
