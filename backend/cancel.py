"""ユーザー操作による処理中断（ジョブ単位）。

SSE 処理 1 件を 1 ジョブとして扱い、中断フラグはジョブごとに持つ。推論ループ
（ASR のセグメント走査・llama.cpp のストリーム読み取り）が ``is_canceled()`` を
ポーリングし、自分のジョブに中断要求があれば ``CanceledError`` を送出して止まる。

「自分のジョブ」は ContextVar で判定する。スレッドには自動で引き継がれないため、
ワーカーは次のどれかで起動すること（素の ThreadPoolExecutor / Thread だと中断が効かない）:

- ``loop.run_in_executor(None, ...)`` … server.py の lifespan が既定を ``ContextExecutor`` にしている
- ``ContextExecutor`` … 並列フレーム抽出など
- ``context_thread()`` … 専用スレッド

ジョブの外（``/lookup`` などの非 SSE 推論）では常に「中断なし」になる。
"""
import threading
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar, copy_context


class CanceledError(Exception):
    """ユーザーが処理を中止したことを表す。"""


class Job:
    def __init__(self, kind: str = ""):
        self.kind = kind
        self.event = threading.Event()


_lock = threading.Lock()
_jobs: list[Job] = []
_current: ContextVar[Job | None] = ContextVar("cancel_job", default=None)


def begin_job(kind: str = "") -> Job:
    """SSE 処理の開始を登録し、現在のコンテキストに結び付ける。"""
    job = Job(kind)
    with _lock:
        _jobs.append(job)
    _current.set(job)
    return job


def end_job(job: Job) -> None:
    """SSE 処理の終了を登録する。

    切断時はワーカーがまだ走っていることがあるが、フラグはジョブ自身が持つので
    登録を外しても中断は効き続け、後続のジョブにも影響しない。
    """
    with _lock:
        if job in _jobs:
            _jobs.remove(job)


def request_cancel(kind: str | None = None) -> bool:
    """実行中のジョブに中断を要求する。kind 省略時は全ジョブ。対象が無ければ False。"""
    with _lock:
        targets = [j for j in _jobs if kind is None or j.kind == kind]
        for job in targets:
            job.event.set()
    return bool(targets)


def is_canceled() -> bool:
    job = _current.get()
    return job is not None and job.event.is_set()


def raise_if_canceled() -> None:
    if is_canceled():
        raise CanceledError()


class ContextExecutor(ThreadPoolExecutor):
    """呼び出し元のコンテキスト（＝ジョブ）を引き継ぐ ThreadPoolExecutor。"""

    def submit(self, fn, /, *args, **kwargs):
        return super().submit(copy_context().run, fn, *args, **kwargs)


def context_thread(target) -> threading.Thread:
    """呼び出し元のコンテキスト（＝ジョブ）を引き継ぐデーモンスレッドを作る。"""
    return threading.Thread(target=copy_context().run, args=(target,), daemon=True)
