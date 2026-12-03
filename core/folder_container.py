"""FENC4 encrypted tar stream. No plaintext temporary archives.

FENC4 = magic(5) + salt(16) + nonce_prefix(8) + records:
  uint32(ciphertext_length) + AES-GCM ciphertext
  terminal record length=16, AES-GCM(empty, AAD=header+index+F)
Each nonterminal record contains <= 4 MiB plaintext and uses AAD header+index+D.
"""
import os
import struct
import tarfile
import tempfile
import shutil
from pathlib import Path, PurePosixPath
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag
from crypto_utils import CHUNK_SIZE, _derive, _check, CancelledError
from core.path_safety import ensure_destination, atomic_file

MAGIC = b'FENC4'
HEADER_LENGTH = 29

class EncryptWriter:
    def __init__(self, output, password, progress=None, cancel=None, total=0):
        self.out=output; self.salt=os.urandom(16); self.prefix=os.urandom(8)
        self.header=MAGIC+self.salt+self.prefix
        self.out.write(self.header)
        self.aes=AESGCM(_derive(password,self.salt,2**17))
        self.index=0;self.buf=bytearray();self.done=0
        self.progress=progress;self.cancel=cancel;self.total=total
    def writable(self):return True
    def write(self, data):
        _check(self.cancel)
        self.buf.extend(data)
        while len(self.buf)>=CHUNK_SIZE:
            self._emit(bytes(self.buf[:CHUNK_SIZE]));del self.buf[:CHUNK_SIZE]
        return len(data)
    def _emit(self,chunk):
        _check(self.cancel)
        if self.index>=2**32-1:raise ValueError('Слишком много блоков')
        index=struct.pack('>I',self.index)
        ct=self.aes.encrypt(self.prefix+index,chunk,self.header+index+b'D')
        self.out.write(struct.pack('>I',len(ct)));self.out.write(ct)
        self.index+=1;self.done+=len(chunk)
        if self.progress:self.progress(self.done,self.total)
    def finish(self):
        if self.buf:self._emit(bytes(self.buf));self.buf.clear()
        _check(self.cancel)
        index=struct.pack('>I',self.index)
        ct=self.aes.encrypt(self.prefix+index,b'',self.header+index+b'F')
        self.out.write(struct.pack('>I',len(ct)));self.out.write(ct)

class DecryptReader:
    def __init__(self, stream,password,progress=None,cancel=None):
        self.stream=stream;self.header=stream.read(HEADER_LENGTH)
        if len(self.header)!=HEADER_LENGTH or not self.header.startswith(MAGIC):raise ValueError('Неверный формат папки')
        self.prefix=self.header[21:29];self.aes=AESGCM(_derive(password,self.header[5:21],2**17))
        self.index=0;self.buf=bytearray();self.finished=False
        self.progress=progress;self.cancel=cancel;self.done=0
        self.total=os.fstat(stream.fileno()).st_size
    def readable(self):return True
    def _next(self):
        _check(self.cancel)
        length_data=self.stream.read(4)
        if len(length_data)!=4:raise ValueError('Контейнер обрезан')
        length=struct.unpack('>I',length_data)[0]
        if length<16 or length>CHUNK_SIZE+16:raise ValueError('Повреждён размер блока')
        ct=self.stream.read(length)
        if len(ct)!=length:raise ValueError('Контейнер обрезан')
        index=struct.pack('>I',self.index)
        if length==16:
            self.aes.decrypt(self.prefix+index,ct,self.header+index+b'F')
            if self.stream.read(1):raise ValueError('Лишние данные в контейнере')
            self.finished=True;return
        data=self.aes.decrypt(self.prefix+index,ct,self.header+index+b'D')
        self.buf.extend(data);self.index+=1
        if self.index>=2**32:raise ValueError('Слишком много блоков')
        self.done=self.stream.tell()
        if self.progress:self.progress(self.done,self.total)
    def read(self,n=-1):
        if n<0:raise ValueError('Потоковое чтение требует размера')
        while len(self.buf)<n and not self.finished:self._next()
        result=bytes(self.buf[:n]);del self.buf[:n]
        return result
    def verify_end(self):
        # Tar streams end with zero padding; authenticate every remaining byte.
        while not self.finished:
            if self.buf and any(self.buf):raise ValueError('Лишние данные после архива')
            self.buf.clear()
            self._next()
        if any(self.buf):raise ValueError('Лишние данные после архива')
        self.buf.clear()


def _members(folder):
    root=Path(folder)
    if not root.is_dir() or root.is_symlink():raise ValueError('Выберите обычную папку')
    for base,dirs,files in os.walk(root,followlinks=False):
        dirs.sort();files.sort()
        for name in dirs+files:
            p=Path(base)/name
            if p.is_symlink():raise ValueError('Символические ссылки в папке не поддерживаются: '+str(p))
            if not (p.is_dir() or p.is_file()):raise ValueError('Неподдерживаемый тип файла: '+str(p))
            yield p


def encrypt_folder(folder,password,destination,progress=None,cancel=None):
    folder=Path(folder)
    members=list(_members(folder))
    total=sum(p.stat().st_size for p in members if p.is_file())
    def worker(out):
        writer=EncryptWriter(out,password,progress,cancel,total)
        with tarfile.open(fileobj=writer,mode='w|',format=tarfile.PAX_FORMAT) as tar:
            for p in members:
                _check(cancel)
                if p.is_symlink():raise ValueError('Ссылка обнаружена во время упаковки')
                arc=p.relative_to(folder).as_posix()
                tar.add(p,arcname=arc,recursive=False)
        writer.finish()
    return atomic_file(folder,destination,worker)


def _safe_member(member,root):
    name=member.name
    path=PurePosixPath(name)
    if not name or path.is_absolute() or '..' in path.parts or '\\' in name or ':' in name or '\x00' in name:
        raise ValueError('Небезопасный путь внутри контейнера')
    if not (member.isfile() or member.isdir()):raise ValueError('Ссылки и специальные файлы запрещены')
    dest=root.joinpath(*path.parts)
    if not dest.resolve().is_relative_to(root.resolve()):raise ValueError('Путь выходит за пределы папки')
    return dest


def decrypt_folder(source,password,destination,progress=None,cancel=None):
    source=Path(source);destination=Path(destination)
    ensure_destination(source,destination)
    stage=Path(tempfile.mkdtemp(prefix='.fenc-folder-',dir=destination.parent))
    try:
        with open(source,'rb') as inp:
            reader=DecryptReader(inp,password,progress,cancel)
            with tarfile.open(fileobj=reader,mode='r|') as tar:
                seen=set()
                for member in tar:
                    _check(cancel)
                    target=_safe_member(member,stage)
                    relative=target.relative_to(stage).as_posix().casefold()
                    if relative in seen:raise ValueError('Повторяющийся путь в контейнере')
                    seen.add(relative)
                    if member.isdir():target.mkdir(parents=True,exist_ok=True)
                    else:
                        target.parent.mkdir(parents=True,exist_ok=True)
                        if target.exists():raise ValueError('Конфликт путей в контейнере')
                        f=tar.extractfile(member)
                        if f is None:raise ValueError('Не удалось прочитать файл')
                        with open(target,'xb') as out:
                            remaining=member.size
                            while remaining:
                                _check(cancel)
                                block=f.read(min(1024*1024,remaining))
                                if not block:raise ValueError('Файл внутри контейнера обрезан')
                                out.write(block);remaining-=len(block)
            reader.verify_end()
        ensure_destination(source,destination)
        os.rename(stage,destination)
        return str(destination)
    except InvalidTag as exc:
        raise ValueError('Неверный пароль или повреждённый контейнер') from exc
    finally:
        if stage.exists():shutil.rmtree(stage)
