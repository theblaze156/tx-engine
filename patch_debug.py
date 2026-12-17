with open("core_engine_termux.py", "r") as f:
    content = f.read()

old = '''                elif (tx.status in (TxStatus.QUEUED, TxStatus.SIMULATED)
                      and tx.next_run_ts <= now):
                    try:
                        if await self.simulate(tx):
                            tx.tx_hash = await self.submit(tx)
                            tx.status = TxStatus.SUBMITTED
                            self.store.save(tx)
                        else:
                            self.requeue_with_backoff(tx)
                    except Exception:
                        self.requeue_with_backoff(tx)
                    did_work = True'''

new = '''                elif (tx.status in (TxStatus.QUEUED, TxStatus.SIMULATED)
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

content = content.replace(old, new)

with open("core_engine_termux.py", "w") as f:
    f.write(content)

print("OK")
