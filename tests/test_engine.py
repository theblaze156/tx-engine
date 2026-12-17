import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from fee_progression import FeeProgression, PriorityScorer, RetryProgression
from pool_scorer import PoolMetrics, ProfitNetCalculator, TxProfile, TxType
from core_engine_termux import StateStore, TxIntent, TxStatus


def test_fee_progression_is_geometric_and_capped():
    fp = FeeProgression(base_fee=1_000_000_000, ratio=1.2, max_ratio=3.0)
    fees = fp.fee_series(10)
    assert fees[0] == 1_000_000_000
    assert fees[1] == 1_200_000_000
    assert fees[-1] == 3_000_000_000


def test_retry_progression_grows_and_caps():
    rp = RetryProgression(base_delay=1.0, multiplier=2.0, max_delay=10.0)
    d1 = rp.delay_for_attempt(1)
    d3 = rp.delay_for_attempt(3)
    d10 = rp.delay_for_attempt(10)
    assert 0.5 <= d1 <= 1.5
    assert 0.5 * 4 <= d3 <= 1.5 * 4
    assert d10 <= 15.0  # capped at 10s plus jitter


def test_priority_scorer_ranks_urgent_first():
    ps = PriorityScorer(base_score=1.0, weight=0.5)
    txs = [
        {"id": "low", "urgency": 0.1, "wait_time": 0},
        {"id": "high", "urgency": 1.0, "wait_time": 0},
    ]
    assert [t["id"] for t in ps.rank(txs)] == ["high", "low"]


def test_profit_net_calculator():
    pools = {
        "base": PoolMetrics(
            pool_id="base",
            chain_id="8453",
            base_fee_gwei=0.01,
            priority_fee_gwei=0.01,
            l1_fee_gwei=0.005,
            MEV_risk_score=0.1,
        )
    }
    calc = ProfitNetCalculator(pools)
    profile = TxProfile(
        tx_type=TxType.SIMPLE_TRANSFER,
        value_wei=10**16,
        gas_limit=21000,
        urgency=0.5,
        max_fee_gwei=100.0,
    )
    result = calc.calculate("tx-1", "base", profile)
    assert result.gross_profit_wei > result.net_profit_wei
    assert result.gas_cost_wei > 0
    assert result.l1_cost_wei > 0
    assert 0.0 <= result.score <= 1.0


def test_state_store_round_trip(tmp_path):
    db = tmp_path / "test.db"
    store = StateStore(str(db))
    tx = TxIntent(
        tx_id="abc123",
        chain_id="8453",
        sender="0x7e3141Ff10DA06d90Cef4DB27b4D024d202bda15",
        payload={"to": "0x7e3141Ff10DA06d90Cef4DB27b4D024d202bda15", "value": 1, "data": "0x", "gas": 21000},
        status=TxStatus.QUEUED,
    )
    store.save(tx)
    active = store.load_active("8453")
    assert len(active) == 1
    assert active[0].tx_id == "abc123"
    assert active[0].status == TxStatus.QUEUED
