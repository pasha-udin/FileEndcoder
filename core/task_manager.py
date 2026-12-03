"""Sequential background queue with cancel, progress, speed and ETA."""
import os
import threading
import time
import uuid
from pathlib import Path
from crypto_utils import encrypt_file,decrypt_file,CancelledError
from core.folder_container import encrypt_folder,decrypt_folder,MAGIC

class TaskManager:
    def __init__(self):
        self.lock=threading.RLock()
        self.jobs=[];self.worker=None;self.cancel=threading.Event();self.active=False
    def add(self,paths):
        with self.lock:
            if self.active:raise ValueError('Дождитесь завершения текущей очереди')
            for path in paths:
                path=Path(path)
                if not path.exists():continue
                if any(j['path']==str(path) for j in self.jobs):continue
                self.jobs.append({'id':uuid.uuid4().hex,'path':str(path),'name':path.name,'folder':path.is_dir(),
                    'size':self._size(path),'status':'waiting','done':0,'total':0,'speed':0,'eta':None,'error':'','result':''})
            return self.snapshot()
    def _size(self,path):
        if path.is_file():return path.stat().st_size
        return sum(p.stat().st_size for p in path.rglob('*') if p.is_file() and not p.is_symlink())
    def clear(self):
        with self.lock:
            if self.active:raise ValueError('Нельзя очистить работающую очередь')
            self.jobs.clear()
    def snapshot(self):
        with self.lock:
            return {'active':self.active,'jobs':[dict(j) for j in self.jobs]}
    def stop(self):
        self.cancel.set()
        with self.lock:
            for job in self.jobs:
                if job['status']=='waiting':job['status']='cancelled'
        return {'requested':True}
    def start(self,mode,password,output_dir):
        if mode not in ('encrypt','decrypt'):raise ValueError('Неверная операция')
        if not password:raise ValueError('Введите пароль')
        if not Path(output_dir).is_dir():raise ValueError('Выберите папку для сохранения')
        with self.lock:
            if self.active:raise ValueError('Очередь уже работает')
            if not any(j['status']=='waiting' for j in self.jobs):raise ValueError('Добавьте файлы или папки')
            self.active=True;self.cancel.clear()
            self.worker=threading.Thread(target=self._run,args=(mode,password,str(output_dir)),daemon=True)
            self.worker.start()
        return {'started':True}
    def _run(self,mode,password,output_dir):
        try:
            for job in self.jobs:
                if self.cancel.is_set():break
                with self.lock:
                    if job['status']!='waiting':continue
                    job['status']='running'
                source=Path(job['path'])
                try:
                    if mode=='encrypt':
                        dest=Path(output_dir)/(source.name+('.folder.enc' if job['folder'] else '.enc'))
                        fn=encrypt_folder if job['folder'] else encrypt_file
                    else:
                        if job['folder']:raise ValueError('Для расшифровки выберите зашифрованный контейнер')
                        if source.suffix.lower()!='.enc':raise ValueError('Нужен файл .enc')
                        with open(source,'rb') as f:magic=f.read(5)
                        if magic==MAGIC:
                            fn=decrypt_folder
                            name=source.name[:-11] if source.name.lower().endswith('.folder.enc') else source.stem
                            dest=Path(output_dir)/name
                        else:
                            fn=decrypt_file;dest=Path(output_dir)/source.stem
                    start=time.monotonic();last=[start,0,0.0]
                    def progress(done,total):
                        now=time.monotonic()
                        if now-last[0]>=0.3 or done==total:
                            instant=(done-last[1])/max(now-last[0],0.001)
                            last[2]=instant if last[2]==0 else 0.3*instant+0.7*last[2]
                            with self.lock:
                                job.update(done=done,total=total,speed=round(last[2]),eta=round((total-done)/last[2]) if last[2]>0 and total>=done else None)
                            last[0]=now;last[1]=done
                    result=fn(source,password,output_path=str(dest),progress=progress,cancel=self.cancel) if fn in (encrypt_file,decrypt_file) else fn(source,password,str(dest),progress=progress,cancel=self.cancel)
                    with self.lock:job.update(status='done',result=str(result),eta=0)
                except CancelledError:
                    with self.lock:job['status']='cancelled'
                    break
                except Exception as exc:
                    with self.lock:job.update(status='error',error=str(exc))
        finally:
            with self.lock:
                for job in self.jobs:
                    if job['status']=='waiting' and self.cancel.is_set():job['status']='cancelled'
                self.active=False
