"""
Математические прогрессии для TX Engine:
- Fee bump: геометрическая прогрессия
- Retry backoff: экспоненциальная + джиттер
- Priority scoring: арифметическая прогрессия по срочности
- Pool sizing: логарифмическая шкала для очереди
"""
import math
from dataclasses import dataclass
from typing import Optional


@dataclass
class FeeProgression:
    """
    Геометрическая прогрессия для fee bump при retry.
    
    fee(n) = base_fee * ratio^(n-1)
    
    где:
        base_fee  — начальная цена газа
        ratio     — знаменатель прогрессии (обычно 1.1–1.5)
        n         — номер попытки (1-based)
    """
    base_fee: int
    ratio: float = 1.2
    max_ratio: float = 3.0  # потолок чтобы не сжигать весь баланс

    def fee_for_attempt(self, attempt: int) -> int:
        """Fee для n-й попытки"""
        fee = int(self.base_fee * (self.ratio ** (attempt - 1)))
        return min(fee, int(self.base_fee * self.max_ratio))

    def fee_series(self, max_attempts: int) -> list[int]:
        """Полная серия fee для всех попыток"""
        return [self.fee_for_attempt(i + 1) for i in range(max_attempts)]


@dataclass
class RetryProgression:
    """
    Экспоненциальная прогрессия с джиттером для retry.
    
    delay(n) = base_delay * 2^(n-1) + jitter
    
    где:
        base_delay  — базовая задержка (сек)
        n           — номер попытки
        jitter      — случайная добавка для разгрузки сети
    """
    base_delay: float = 1.0
    multiplier: float = 2.0
    max_delay: float = 300.0  # 5 минут потолок
    jitter_range: float = 0.5  # ±50%

    def delay_for_attempt(self, attempt: int, jitter: float = 0.0) -> float:
        """Задержка перед n-й попыткой"""
        delay = self.base_delay * (self.multiplier ** (attempt - 1))
        delay = min(delay, self.max_delay)
        # Джиттер: uniform в [delay * (1 - jitter_range), delay * (1 + jitter_range)]
        import random
        jitter_factor = 1.0 + random.uniform(-self.jitter_range, self.jitter_range)
        return delay * jitter_factor

    def delay_series(self, max_attempts: int) -> list[float]:
        """Полная серия задержек"""
        return [self.delay_for_attempt(i + 1) for i in range(max_attempts)]


@dataclass
class PriorityScorer:
    """
    Арифметическая прогрессия для скоринга приоритета транзакции.
    
    score = base_score + weight * urgency_factor
    
    где:
        base_score      — базовый скор (1.0)
        weight          — вес срочности
        urgency_factor  — нормализованная срочность [0, 1]
    """
    base_score: float = 1.0
    weight: float = 0.5
    time_decay: float = 0.95  # скор падает со временем ожидания

    def score(self, urgency: float, wait_time: float = 0.0) -> float:
        """
        Скор транзакции.
        
        urgency: 0.0 (низкий) — 1.0 (критический)
        wait_time: сколько секунд ждёт транзакция
        """
        urgency_score = self.base_score + self.weight * urgency
        # Экспоненциальное затухание: чем дольше ждёт, тем выше приоритет
        aging_bonus = (1.0 - self.time_decay) * wait_time / 60.0  # за минуту
        return urgency_score + aging_bonus

    def rank(self, txs: list[dict]) -> list[dict]:
        """Сортировка транзакций по убыванию скора"""
        return sorted(
            txs,
            key=lambda tx: self.score(
                tx.get("urgency", 0.5),
                tx.get("wait_time", 0.0)
            ),
            reverse=True
        )


@dataclass
class PoolSizing:
    """
    Логарифмическая шкала для размера пула.
    
    size(n) = base_size * log(1 + load_factor * n)
    
    где:
        base_size   — базовый размер очереди
        load_factor — коэффициент нагрузки
        n           — количество активных транзакций
    """
    base_size: int = 256
    load_factor: float = 0.1
    max_size: int = 10000

    def optimal_size(self, active_txs: int) -> int:
        """Оптимальный размер пула при текущей нагрузке"""
        size = int(self.base_size * math.log(1 + self.load_factor * active_txs))
        return min(size, self.max_size)

    def size_series(self, max_load: int = 1000) -> list[int]:
        """Серия размеров пула для растущей нагрузки"""
        return [self.optimal_size(i) for i in range(1, max_load + 1, 50)]


# === Примеры использования ===

if __name__ == "__main__":
    print("=== Fee Progression (геометрическая) ===")
    fp = FeeProgression(base_fee=1_000_000_000, ratio=1.3)
    for i, fee in enumerate(fp.fee_series(5), 1):
        print(f"  Attempt {i}: {fee:,} wei")

    print("\n=== Retry Progression (экспоненциальная + jitter) ===")
    rp = RetryProgression(base_delay=2.0, multiplier=2.0)
    for i, delay in enumerate(rp.delay_series(5), 1):
        print(f"  Attempt {i}: {delay:.1f}s")

    print("\n=== Priority Scorer (арифметическая) ===")
    ps = PriorityScorer(base_score=1.0, weight=0.5)
    test_txs = [
        {"id": "urgent", "urgency": 1.0, "wait_time": 0},
        {"id": "normal", "urgency": 0.5, "wait_time": 30},
        {"id": "old", "urgency": 0.3, "wait_time": 300},
    ]
    ranked = ps.rank(test_txs)
    for tx in ranked:
        s = ps.score(tx["urgency"], tx["wait_time"])
        print(f"  {tx['id']:8s}: score={s:.2f}")

    print("\n=== Pool Sizing (логарифмическая) ===")
    psize = PoolSizing(base_size=256, load_factor=0.05)
    for load in [10, 50, 100, 500, 1000]:
        size = psize.optimal_size(load)
        print(f"  {load:4d} active txs -> pool size: {size}")
