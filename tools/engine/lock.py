"""One lock in <home>/.lock, shared by every plugin copy and process.

It is a lock the operating system holds on the open file (flock, or msvcrt on Windows). The system
frees it when its holder ends, even by a crash, so a leftover file never blocks, a live holder is
never broken and only one waiter gets it next. Never delete the file: a waiter could then lock the
old one while another process locks a new one. The lock is not reentrant.
"""
import errno
import os
import time
from contextlib import contextmanager

from . import CustomizeError, paths

if os.name == "nt":
    import msvcrt

    def _take(fd):
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)

    def _free(fd):
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _take(fd):
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _free(fd):
        fcntl.flock(fd, fcntl.LOCK_UN)

TIMEOUT = 10.0                                      # seconds
PAUSE = 0.02                                        # seconds between two tries
BUSY = (errno.EACCES, errno.EAGAIN, errno.EDEADLK)  # someone else holds it


def path():
    return paths.home() / ".lock"


@contextmanager
def locked(timeout=TIMEOUT):
    """Hold the lock for the block, waiting up to timeout seconds for it."""
    file = path()
    file.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(file, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        deadline = time.monotonic() + timeout
        while True:
            try:
                _take(fd)
                break
            except OSError as e:
                if e.errno not in BUSY:
                    raise
            if time.monotonic() >= deadline:
                raise CustomizeError(f"Another customize command is still running (waited {timeout:g} seconds "
                                 f"for {file}), so nothing was changed. Try again when it ends.")
            time.sleep(PAUSE)
        try:
            yield
        finally:
            _free(fd)
    finally:
        os.close(fd)
