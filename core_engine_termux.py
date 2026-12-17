import asyncio, http.client, json, os, random, sqlite3, threading, time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse


class TxStatus(str, Enum):
    PENDING = "pending"
    QUEUED = "queued"
    SIMULATED = "simulated"
    SUBMITTED = "submitted"
    CONFIRMED = "confirmed"
    FAILED = "failed"
    COMPENSATED = "compensated"


@dataclass(slots=True)
class PoolConfig:
    max_queue_size: int = 256
    max_retries: int = 4
    base_backoff_sec: float = 1.5
    poll_interval_sec: float = 2.0
    fee_ratio: float = 1.2
    fee_max_ratio: float = 3.0
    priority_weight: float = 0.5
    use_progressions: bool = True


@dataclass(slots=True)
class TxIntent:
    tx_id: str
    chain_id: str
    sender: str
    payload: Dict[str, Any]
    priority_fee: int = 0
    group_id: Optional[str] = None
    retries: int = 0
    next_run_ts: float = field(default_factory=time.time)
    status: TxStatus = TxStatus.PENDING
    tx_hash: Optional[str] = None


class StateStore:
    def __init__(self, db_path: str = os.path.expanduser("~/tx_engine/tx_engine.db")):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.execute("PRAGMA synchronous=NORMAL;")
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS tx_queue (
                tx_id TEXT PRIMARY KEY,
                chain_id TEXT NOT NULL,
                sender TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                priority_fee INTEGER NOT NULL,
                group_id TEXT,
                retries INTEGER NOT NULL,
                next_run_ts REAL NOT NULL,
                status TEXT NOT NULL,
                tx_hash TEXT
            )""")
        self.conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_chain_status
            ON tx_queue (chain_id, status, priority_fee DESC, next_run_ts ASC)""")
        self._lock = threading.Lock()
        self.conn.commit()

    def save(self, tx: TxIntent) -> None:
        with self._lock:
            self.conn.execute(
                "INSERT OR REPLACE INTO tx_queue VALUES (?,?,?,?,?,?,?,?,?,?)",
                (tx.tx_id, tx.chain_id, tx.sender,
                 json.dumps(tx.payload, separators=(",", ":")),
                 tx.priority_fee, tx.group_id, tx.retries,
                 tx.next_run_ts, tx.status.value, tx.tx_hash))
            self.conn.commit()

    def load_active(self, chain_id: str) -> List[TxIntent]:
        with self._lock:
            cur = self.conn.execute(
                "SELECT tx_id,chain_id,sender,payload_json,priority_fee,"
                "group_id,retries,next_run_ts,status,tx_hash "
                "FROM tx_queue WHERE chain_id=? "
                "AND status IN ('queued','simulated','submitted') "
                "ORDER BY priority_fee DESC, next_run_ts ASC",
                (chain_id,))
            return [
                TxIntent(r[0], r[1], r[2], json.loads(r[3]), r[4],
                         r[5], r[6], r[7], TxStatus(r[8]), r[9])
                for r in cur.fetchall()
            ]

    def cleanup_confirmed(self, older_than_ts: float) -> int:
        with self._lock:
            cur = self.conn.execute(
                "DELETE FROM tx_queue "
                "WHERE status IN ('confirmed','failed','compensated') "
                "AND next_run_ts < ?",
                (older_than_ts,))
            self.conn.commit()
            return cur.rowcount


class KeepAliveRPC:
    def __init__(self, rpc_url: str, timeout: float = 10.0):
        u = urlparse(rpc_url)
        self.scheme = u.scheme
        self.host = u.hostname
        self.port = u.port or (443 if u.scheme == "https" else 80)
        self.path = u.path or "/"
        self.timeout = timeout
        self._conn = None

    def _get_conn(self):
        if self._conn is None:
            cls = (http.client.HTTPSConnection if self.scheme == "https"
                   else http.client.HTTPConnection)
            self._conn = cls(self.host, self.port, timeout=self.timeout)
        return self._conn

    def call_sync(self, method: str, params: list) -> Any:
        body = json.dumps({
            "jsonrpc": "2.0", "id": 1,
            "method": method, "params": params
        })
        for attempt in range(2):
            try:
                conn = self._get_conn()
                conn.request("POST", self.path, body,
                             {"Content-Type": "application/json"})
                resp = conn.getresponse()
                data = json.loads(resp.read())
                if "error" in data:
                    raise RuntimeError(data["error"])
                return data["result"]
            except Exception:
                if self._conn:
                    try:
                        self._conn.close()
                    except Exception:
                        pass
                self._conn = None
                if attempt == 1:
                    raise

    async def call(self, method: str, params: list) -> Any:
        return await asyncio.to_thread(self.call_sync, method, params)


class NetworkAdapter(ABC):
    def __init__(self, chain_id: str, rpc_url: str,
                 config: PoolConfig, store: StateStore):
        self.chain_id = chain_id
        self.rpc = KeepAliveRPC(rpc_url)
        self.config = config
        self.store = store
        self._wake = asyncio.Event()
        self.paused = False

    def enqueue(self, tx: TxIntent) -> None:
        tx.status = TxStatus.QUEUED
        self.store.save(tx)
        self._wake.set()

    def requeue_with_backoff(self, tx: TxIntent) -> bool:
        if tx.retries >= self.config.max_retries:
            tx.status = TxStatus.FAILED
            self.store.save(tx)
            return False
        tx.retries += 1
        
        if self.config.use_progressions:
            from fee_progression import RetryProgression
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
        return True

    @abstractmethod
    async def simulate(self, tx: TxIntent) -> bool: ...

    @abstractmethod
    async def submit(self, tx: TxIntent) -> str: ...

    @abstractmethod
    async def poll_status(self, tx_hash: str) -> TxStatus: ...

    async def worker_loop(self) -> None:
        while True:
            if self.paused:
                await asyncio.sleep(0.5)
                continue

            now = time.time()
            active = self.store.load_active(self.chain_id)

            if not active:
                self._wake.clear()
                await self._wake.wait()
                continue

            did_work = False
            for tx in active:
                # Пропустить уже завершённые
                if tx.status in (TxStatus.CONFIRMED, TxStatus.FAILED, TxStatus.COMPENSATED):
                    continue
                
                if tx.status == TxStatus.SUBMITTED and tx.tx_hash:
                    try:
                        st = await self.poll_status(tx.tx_hash)
                        if st != tx.status:
                            tx.status = st
                            self.store.save(tx)
                    except Exception:
                        pass
                    did_work = True

                elif (tx.status in (TxStatus.QUEUED, TxStatus.SIMULATED)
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
                    did_work = True

            await asyncio.sleep(
                self.config.poll_interval_sec if did_work else 1.0
            )


from pool_scorer import (
    ProfitNetCalculator, PoolEfficiencyTracker,
    AdaptivePoolRouter, PoolMetrics, TxProfile, TxType
)


class CoreEngine:
    def __init__(self, store: Optional[StateStore] = None):
        self.store = store or StateStore()
        self.adapters: Dict[str, NetworkAdapter] = {}
        self._locks: Dict[str, str] = {}
        self.pool_metrics: Dict[str, PoolMetrics] = {}
        self.profit_calc: Optional[ProfitNetCalculator] = None
        self.efficiency_tracker: Optional[PoolEfficiencyTracker] = None
        self.pool_router: Optional[AdaptivePoolRouter] = None

    def register(self, adapter: NetworkAdapter) -> None:
        self.adapters[adapter.chain_id] = adapter
        adapter._engine = self

    def init_profit_scorer(self) -> None:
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
        if not self.pool_router:
            self.init_profit_scorer()
        
        pool_id = f"chain_{tx.chain_id}"
        if pool_id not in self.pool_metrics:
            pool_id = list(self.pool_metrics.keys())[0] if self.pool_metrics else None
        
        if pool_id:
            result = self.profit_calc.calculate(tx.tx_id, pool_id, profile)
            return result.score
        
        route = self.pool_router.route(tx.tx_id, profile)
        if route:
            result = self.profit_calc.calculate(tx.tx_id, route[0], profile)
            return result.score
        
        return 0.5

    def record_result(self, chain_id: str, gas_wei: int, profit_wei: int) -> None:
        if self.efficiency_tracker:
            self.efficiency_tracker.record_tx(f"chain_{chain_id}", gas_wei, profit_wei)

    async def submit_group(self, group_id: str, txs: List[TxIntent]) -> bool:
        keys = [f"{t.chain_id}:{t.sender}" for t in txs]
        if any(k in self._locks for k in keys):
            return False
        for k in keys:
            self._locks[k] = group_id

        enqueued: List[TxIntent] = []
        try:
            for tx in txs:
                adapter = self.adapters.get(tx.chain_id)
                if not adapter:
                    raise KeyError(f"No adapter for chain {tx.chain_id}")
                if not await adapter.simulate(tx):
                    raise ValueError(f"Simulation failed for {tx.tx_id}")
                tx.group_id = group_id
                adapter.enqueue(tx)
                enqueued.append(tx)
            return True
        except Exception:
            for tx in enqueued:
                tx.status = TxStatus.FAILED
                self.store.save(tx)
            return False
        finally:
            for k in keys:
                self._locks.pop(k, None)

    async def run(self) -> None:
        await asyncio.gather(
            *(a.worker_loop() for a in self.adapters.values())
        )
