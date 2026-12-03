"""FENC3 chunked authenticated encryption; backward-compatible FENC1/FENC2 reads."""
import base64
import os
import secrets
import string
import struct
from pathlib import Path
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

MAGIC_V1=b'FENC1'
MAGIC_V2=b'FENC2'
MAGIC_V3=b'FENC3'
CHUNK_SIZE=4*1024*1024
LEGACY_LIMIT=128*1024*1024
HEADER_SIZE=5+16+8+4+8
class CancelledError(Exception): pass

def _derive(password,salt,n):
    if not isinstance(password,str) or not password: raise ValueError('Введите пароль')
    return Scrypt(salt=salt,length=32,n=n,r=8,p=1).derive(password.encode('utf-8'))

def generate_password(length=24):
    if not isinstance(length,int) or not 16<=length<=128: raise ValueError('Длина пароля: 16–128')
    alphabet=string.ascii_letters+string.digits+'!@#$%^&*_-+=?'
    return ''.join(secrets.choice(alphabet) for _ in range(length))

def check_password(password):
    if not isinstance(password,str) or len(password)<12 or password.casefold() in {'password','password123','12345678','qwerty123','пароль123'} or len(set(password))<5:
        return {'level':'weak','message':'Слабый пароль. Используйте случайный пароль от 16 символов.'}
    if len(password)<20: return {'level':'medium','message':'Рекомендуем 20–24 случайных символа.'}
    return {'level':'strong','message':'Длина хорошая; безопасность зависит от случайности.'}

def _legacy_decrypt(stream,password):
    stream.seek(0,os.SEEK_END);size=stream.tell();stream.seek(0)
    if size>LEGACY_LIMIT: raise ValueError('Для FENC1/FENC2 поддерживается максимум 128 МиБ')
    data=stream.read()
    magic=data[:5]
    if magic not in (MAGIC_V1,MAGIC_V2) or len(data)<22: raise ValueError('Неверный формат файла')
    key=base64.urlsafe_b64encode(_derive(password,data[5:21],2**14 if magic==MAGIC_V1 else 2**17))
    try: return Fernet(key).decrypt(data[21:])
    except InvalidToken as exc: raise ValueError('Неверный пароль или повреждённый файл') from exc

def _progress(cb,done,total):
    if cb: cb(done,total)

def _check(cancel):
    if cancel is not None and cancel.is_set(): raise CancelledError('Операция отменена')

def _safe_output(source,destination,worker):
    from core.path_safety import atomic_file
    def run(out):
        with open(source,'rb') as inp:
            worker(inp,out)
    return atomic_file(source,destination,run)

def encrypt_file(file_path,password,output_path=None,progress=None,cancel=None):
    source=Path(file_path)
    destination=output_path or str(source)+'.enc'
    def work(inp,out):
        total=os.fstat(inp.fileno()).st_size
        salt=os.urandom(16);prefix=os.urandom(8)
        header=MAGIC_V3+salt+prefix+struct.pack('>IQ',CHUNK_SIZE,total)
        aes=AESGCM(_derive(password,salt,2**17))
        out.write(header); done=0; index=0
        _progress(progress,0,total)
        # Include an authenticated terminal record even for empty files.
        while done<total:
            _check(cancel)
            chunk=inp.read(min(CHUNK_SIZE,total-done))
            if not chunk: raise ValueError('Исходный файл изменился во время чтения')
            nonce=prefix+struct.pack('>I',index)
            ct=aes.encrypt(nonce,chunk,header+struct.pack('>I',index)+b'D')
            out.write(struct.pack('>I',len(ct)));out.write(ct)
            done+=len(chunk);index+=1
            if index>=2**32-1: raise ValueError('Слишком много блоков')
            _progress(progress,done,total)
        _check(cancel)
        nonce=prefix+struct.pack('>I',index)
        tag=aes.encrypt(nonce,b'',header+struct.pack('>I',index)+b'F')
        out.write(struct.pack('>I',len(tag)));out.write(tag)
        if inp.read(1): raise ValueError('Исходный файл изменился во время шифрования')
    return _safe_output(source,destination,work)

def decrypt_file(file_path,password,output_path=None,progress=None,cancel=None):
    source=Path(file_path)
    if source.suffix.lower()!='.enc': raise ValueError('Выберите файл .enc')
    destination=output_path or str(source)[:-4]
    def work(inp,out):
        magic=inp.read(5)
        if magic in (MAGIC_V1,MAGIC_V2):
            _check(cancel)
            inp.seek(0);plaintext=_legacy_decrypt(inp,password)
            _check(cancel);out.write(plaintext);_progress(progress,len(plaintext),len(plaintext));return
        if magic!=MAGIC_V3: raise ValueError('Неизвестный формат файла')
        rest=inp.read(HEADER_SIZE-5)
        if len(rest)!=HEADER_SIZE-5: raise ValueError('Повреждён заголовок')
        header=magic+rest;salt=rest[:16];prefix=rest[16:24]
        chunk_size,total=struct.unpack('>IQ',rest[24:])
        if chunk_size!=CHUNK_SIZE: raise ValueError('Неподдерживаемый размер блока')
        aes=AESGCM(_derive(password,salt,2**17));done=0;index=0
        _progress(progress,0,total)
        try:
            while done<total:
                _check(cancel)
                length_raw=inp.read(4)
                if len(length_raw)!=4: raise ValueError('Файл обрезан')
                length=struct.unpack('>I',length_raw)[0]
                expected=min(CHUNK_SIZE,total-done)+16
                if length!=expected: raise ValueError('Неверный размер блока')
                ct=inp.read(length)
                if len(ct)!=length: raise ValueError('Файл обрезан')
                nonce=prefix+struct.pack('>I',index)
                pt=aes.decrypt(nonce,ct,header+struct.pack('>I',index)+b'D')
                out.write(pt);done+=len(pt);index+=1
                if index>=2**32-1: raise ValueError('Слишком много блоков')
                _progress(progress,done,total)
            _check(cancel)
            length_raw=inp.read(4)
            if len(length_raw)!=4 or struct.unpack('>I',length_raw)[0]!=16: raise ValueError('Отсутствует завершающий блок')
            tag=inp.read(16)
            if len(tag)!=16: raise ValueError('Файл обрезан')
            aes.decrypt(prefix+struct.pack('>I',index),tag,header+struct.pack('>I',index)+b'F')
            if inp.read(1): raise ValueError('Лишние данные после конца файла')
        except Exception as exc:
            if isinstance(exc,(ValueError,CancelledError)): raise
            raise ValueError('Неверный пароль или повреждённый файл') from exc
    return _safe_output(source,destination,work)
