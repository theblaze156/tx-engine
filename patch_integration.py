with open("core_engine_termux.py", "r") as f:
    content = f.read()

# Добавить импорт прогрессий
if "from fee_progression import" not in content:
    content = "from fee_progression import FeeProgression, RetryProgression, PriorityScorer, PoolSizing\n" + content

# Заменить PoolConfig на расширенную версию
old_config = '''@dataclass(slots=True)
class PoolConfig:
    max_queue_size: int = 256
    max_retries: int = 4
    base_backoff_sec: float = 1.5
    poll_interval_sec: float = 2.0'''

new_config = '''@dataclass(slots=True)
class PoolConfig:
    max_queue_size: int = 256
    max_retries: int = 4
    base_backoff_sec: float = 1.5
    poll_interval_sec: float = 2.0
    fee_ratio: float = 1.2
    fee_max_ratio: float = 3.0
    priority_weight: float = 0.5
    use_progressions: bool = True'''

content = content.replace(old_config, new_config)

# Заменить requeue_with_backoff на версию с прогрессиями
old_requeue = '''    def requeue_with_backoff(self, tx: TxIntent) -> bool:
        if tx.retries >= self.config.max_retries:
            tx.status = TxStatus.FAILED
            self.store.save(tx)
            return False
        tx.retries += 1
        tx.next_run_ts = (time.time()
                          + self.config.base_backoff_sec * (2 ** (tx.retries - 1))
                          + random.uniform(0, 0.4))
        tx.status = TxStatus.QUEUED
        self.store.save(tx)
        return True'''

new_requeue = '''    def requeue_with_backoff(self, tx: TxIntent) -> bool:
        if tx.retries >= self.config.max_retries:
            tx.status = TxStatus.FAILED
            self.store.save(tx)
            return False
        tx.retries += 1
        
        if self.config.use_progressions:
            rp = RetryProgression(
                base_delay=self.config.base_backoff_sec,
                multiplier=2.0,
                max_delay=300.0,
                jitter_range=0.3,
            )
            delay = rp.delay_for_attempt(tx.retries)
        else:
            delay = (self.config.base_backoff_sec * (2 ** (tx.retries - 1))
                     + random.uniform(0, 0.4))
        
        tx.next_run_ts = time.time() + delay
        tx.status = TxStatus.QUEUED
        self.store.save(tx)
        return True'''

content = content.replace(old_requeue, new_requeue)

with open("core_engine_termux.py", "w") as f:
    f.write(content)

print("OK")
