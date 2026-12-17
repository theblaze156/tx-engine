with open("core_engine_termux.py", "r") as f:
    content = f.read()

# Добавить импорт
if "from pool_scorer import" not in content:
    content = "from pool_scorer import (\n    ProfitNetCalculator, PoolEfficiencyTracker,\n    AdaptivePoolRouter, PoolMetrics, TxProfile, TxType\n)\n" + content

# Расширить CoreEngine — добавить router и profit tracking
old_init = '''class CoreEngine:
    def __init__(self, store: Optional[StateStore] = None):
        self.store = store or StateStore()
        self.adapters: Dict[str, NetworkAdapter] = {}
        self._locks: Dict[str, str] = {}'''

new_init = '''class CoreEngine:
    def __init__(self, store: Optional[StateStore] = None):
        self.store = store or StateStore()
        self.adapters: Dict[str, NetworkAdapter] = {}
        self._locks: Dict[str, str] = {}
        # ProfitNet scoring
        self.pool_metrics: Dict[str, PoolMetrics] = {}
        self.profit_calc: Optional[ProfitNetCalculator] = None
        self.efficiency_tracker: Optional[PoolEfficiencyTracker] = None
        self.pool_router: Optional[AdaptivePoolRouter] = None

    def init_profit_scorer(self) -> None:
        """Инициализация скоринга после регистрации адаптеров"""
        # Собрать метрики из адаптеров
        for chain_id, adapter in self.adapters.items():
            self.pool_metrics[chain_id] = PoolMetrics(
                pool_id=f"chain_{chain_id}",
                chain_id=chain_id,
                avg_gas_price_gwei=1.0,
                avg_block_time_sec=12.0,
                success_rate=0.95,
            )
        self.profit_calc = ProfitNetCalculator(self.pool_metrics)
        self.efficiency_tracker = PoolEfficiencyTracker(self.pool_metrics)
        self.pool_router = AdaptivePoolRouter(self.profit_calc, self.efficiency_tracker)

    def score_transaction(self, tx: TxIntent, profile: TxProfile) -> Optional[float]:
        """Оценить profit_net транзакции. Вернуть скор лучшего пула."""
        if not self.pool_router:
            self.init_profit_scorer()
        route = self.pool_router.route(tx.tx_id, profile)
        if route:
            result = self.profit_calc.calculate(tx.tx_id, route[0], profile)
            return result.score
        return None

    def record_result(self, chain_id: str, gas_wei: int, profit_wei: int) -> None:
        """Записать результат подтверждённой транзакции"""
        if self.efficiency_tracker:
            self.efficiency_tracker.record_tx(f"chain_{chain_id}", gas_wei, profit_wei)'''

content = content.replace(old_init, new_init)

with open("core_engine_termux.py", "w") as f:
    f.write(content)

print("OK")
