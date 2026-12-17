with open("core_engine_termux.py", "r") as f:
    content = f.read()

old_score = '''    def score_transaction(self, tx: TxIntent, profile: TxProfile) -> Optional[float]:
        """Оценить profit_net транзакции. Вернуть скор лучшего пула."""
        if not self.pool_router:
            self.init_profit_scorer()
        route = self.pool_router.route(tx.tx_id, profile)
        if route:
            result = self.profit_calc.calculate(tx.tx_id, route[0], profile)
            return result.score
        return None'''

new_score = '''    def score_transaction(self, tx: TxIntent, profile: TxProfile) -> Optional[float]:
        """Оценить profit_net транзакции. Вернуть скор лучшего пула."""
        if not self.pool_router:
            self.init_profit_scorer()
        
        # Использовать chain_id из TxIntent для выбора пула
        pool_id = f"chain_{tx.chain_id}"
        if pool_id not in self.pool_metrics:
            # Если пула нет — использовать первый доступный
            pool_id = list(self.pool_metrics.keys())[0] if self.pool_metrics else None
        
        if pool_id:
            result = self.profit_calc.calculate(tx.tx_id, pool_id, profile)
            return result.score
        
        # Fallback: ранжировать все пулы
        route = self.pool_router.route(tx.tx_id, profile)
        if route:
            result = self.profit_calc.calculate(tx.tx_id, route[0], profile)
            return result.score
        
        return 0.5  # default score если ничего не подошло'''

content = content.replace(old_score, new_score)

with open("core_engine_termux.py", "w") as f:
    f.write(content)

print("OK")
