"""No-overwrite publication of complete outputs; symlink-aware path checks."""
import os
import tempfile
from pathlib import Path


def same_path(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def ensure_destination(source, destination):
    if same_path(source, destination):
        raise ValueError('Нельзя перезаписывать исходный файл')
    if os.path.lexists(destination):
        raise FileExistsError('Файл уже существует: ' + str(destination))
    if not Path(destination).parent.is_dir():
        raise ValueError('Папка назначения не существует')


def publish_no_replace(temp, destination):
    """Hard-link publish: atomic no-clobber on local filesystems; fail closed otherwise."""
    os.link(temp, destination)
    os.unlink(temp)


def atomic_file(source, destination, worker):
    ensure_destination(source, destination)
    fd, temp = tempfile.mkstemp(prefix='.fenc-', suffix='.partial', dir=Path(destination).parent)
    try:
        with os.fdopen(fd, 'wb') as out:
            worker(out)
            out.flush()
            os.fsync(out.fileno())
        ensure_destination(source, destination)
        publish_no_replace(temp, destination)
        return str(destination)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
