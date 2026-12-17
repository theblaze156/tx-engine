with open("core_engine_termux.py", "r") as f:
    content = f.read()

# Добавить scoring в worker_loop после simulate
old_worker = '''                elif (tx.status in (TxStatus.QUEUED, TxStatus.SIMULATED)
                      and tx.next_run_ts <= now):
                    try:
                        print(f"  [{self.chain_id}] Processing {tx.tx_id}")
                        if await self.simulate(tx):
                            print(f"  [{self.chain_id}] Simulated OK, submitting...")
                            tx.tx_hash = await self.submit(tx)
                            tx.status = TxStatus.SUBMITTED
                            self.store.save(tx)
                            print(f"  [{self.chain_id}] Submitted: {tx.tx_hash[:20]}...")
                        else:
                            print(f"  [{self.chain_id}] Simulate failed, requeue")
                            self.requeue_with_backoff(tx)
                    except Exception as e:
                        print(f"  [{self.chain_id}] ERROR: {e}")
                        self.requeue_with_backoff(tx)
                    did_work = True'''

new_worker = '''                elif (tx.status in (TxStatus.QUEUED, TxStatus.SIMULATED)
                      and tx.next_run_ts <= now):
                    try:
                        print(f"  [{self.chain_id}] Processing {tx.tx_id}")
                        
                        # ProfitNet scoring перед simulate
                        from pool_scorer import TxProfile, TxType
                        profile = TxProfile(
                            tx_type=TxType.CONTRACT_CALL,
                            value_wei=tx.payload.get("value", 0),
                            gas_limit=tx.payload.get("gas", 21000),
                            urgency=0.5,
                            max_fee_gwei=100.0,
                        )
                        
                        # Оценить skor этого пула
                        if hasattr(self, '_engine') and self._engine:
                            score = self._engine.score_transaction(tx, profile)
                            print(f"  [{self.chain_id}] ProfitNet score: {score:.3f}")
                        
                        if await self.simulate(tx):
                            print(f"  [{self.chain_id}] Simulated OK, submitting...")
                            tx.tx_hash = await self.submit(tx)
                            tx.status = TxStatus.SUBMITTED
                            self.store.save(tx)
                            print(f"  [{self.chain_id}] Submitted: {tx.tx_hash[:20]}...")
                            
                            # Записать результат для efficiency tracker
                            if hasattr(self, '_engine') and self._engine:
                                gas_wei = tx.payload.get("gas", 21000) * 1e9
                                profit_wei = tx.payload.get("value", 0)
                                self._engine.record_result(self.chain_id, gas_wei, profit_wei)
                        else:
                            print(f"  [{self.chain_id}] Simulate failed, requeue")
                            self.requeue_with_backoff(tx)
                    except Exception as e:
                        print(f"  [{self.chain_id}] ERROR: {e}")
                        self.requeue_with_backoff(tx)
                    did_work = True'''

content = content.replace(old_worker, new_worker)

# Добавить ссылку на engine в адаптер
old_register = '''    def register(self, adapter: NetworkAdapter) -> None:
        self.adapters[adapter.chain_id] = adapter'''

new_register = '''    def register(self, adapter: NetworkAdapter) -> None:
        self.adapters[adapter.chain_id] = adapter
        # Связать адаптер с engine для scoring
        adapter._engine = self'''

content = content.replace(old_register, new_register)

with open("core_engine_termux.py", "w") as f:
    f.write(content)

print("OK")
