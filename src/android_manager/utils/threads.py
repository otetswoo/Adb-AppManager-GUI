"""Safe shutdown helpers for background QThread workers."""

from typing import List

from PyQt5.QtCore import QThread

_DETACHED_WORKERS: List[QThread] = []


def detach_thread(worker: QThread) -> None:
    """Keep a still-running thread alive until it finishes.

    Qt aborts the process with "QThread: Destroyed while thread is still
    running" when a QThread object is destroyed while its OS thread executes.
    Detached workers remain referenced until ``finished`` is emitted and are
    deleted on the GUI thread afterwards.
    """
    if worker is None or any(item is worker for item in _DETACHED_WORKERS):
        return
    worker.setParent(None)
    _DETACHED_WORKERS.append(worker)

    def _cleanup(done_worker=worker):
        for index, item in enumerate(_DETACHED_WORKERS):
            if item is done_worker:
                del _DETACHED_WORKERS[index]
                break
        done_worker.deleteLater()

    worker.finished.connect(_cleanup)


def stop_thread(worker: QThread, timeout_ms: int = 1500) -> bool:
    """Cancel and wait for ``worker``, detaching it if it did not stop in time.

    Returns True when the worker finished before the timeout.
    """
    if worker is None:
        return True
    if worker.isRunning():
        cancel = getattr(worker, "cancel", None)
        if callable(cancel):
            try:
                cancel()
            except Exception:
                pass
        if not worker.wait(timeout_ms):
            detach_thread(worker)
            return False
    worker.deleteLater()
    return True
