"""File Encoder 2.4 desktop UI / native file-drop bridge."""
import os
import sys
from pathlib import Path
import webview
from crypto_utils import generate_password,check_password
from core.task_manager import TaskManager

BASE_DIR=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
FRONTEND=BASE_DIR/'frontend'/'index.html'

class FileEncoderAPI:
    def __init__(self):
        self.window=None;self.tasks=TaskManager()
    def choose_files(self):
        result=self.window.create_file_dialog(webview.FileDialog.OPEN,allow_multiple=True)
        return self.add_paths(result or [])
    def choose_folder(self):
        result=self.window.create_file_dialog(webview.FileDialog.FOLDER)
        return self.add_paths(result or [])

    def add_paths(self, paths):
        if paths is None:
            paths = []

        elif isinstance(paths, (str, os.PathLike)):
            paths = [paths]

        elif isinstance(paths, (list, tuple)):
            paths = list(paths)

        else:
            return {'error': 'Неверный формат списка файлов'}

        if len(paths) > 1000:
            return {'error': 'Слишком много объектов (максимум 1000)'}

        try:
            return self.tasks.add([str(p) for p in paths])
        except (OSError, ValueError) as exc:
            return {'error': str(exc)}
    def clear_queue(self):
        try:self.tasks.clear();return self.tasks.snapshot()
        except ValueError as exc:return {'error':str(exc)}
    def get_queue(self):return self.tasks.snapshot()
    def generate_password(self):return {'password':generate_password()}
    def check_password(self,password):return check_password(password)
    def start_queue(self,mode,password):
        folder=self.window.create_file_dialog(webview.FileDialog.FOLDER)
        if not folder:return {'cancelled':True}
        try:return self.tasks.start(mode,password,str(folder[0]))
        except (ValueError,OSError) as exc:return {'error':str(exc)}
    def cancel_operation(self):return self.tasks.stop()

if __name__=='__main__':
    if not FRONTEND.is_file():raise FileNotFoundError(FRONTEND)
    api=FileEncoderAPI()
    window=webview.create_window('File Encoder 2.4',FRONTEND.as_uri(),js_api=api,
        width=1150,height=810,min_size=(780,620),background_color='#0c151b')
    api.window=window
    def on_drop(event):
        try:
            paths=[str(p) for p in event.get('files',[])] if isinstance(event,dict) else [str(p) for p in event.files]
            if paths:api.add_paths(paths)
        except Exception:pass
    # pywebview native drag/drop: avoids browser fakepath and sandbox restrictions.
    if hasattr(window.events,'dropped'):
        window.events.dropped+=on_drop
    webview.start(debug=False)
