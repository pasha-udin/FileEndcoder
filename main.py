from pathlib import Path
import os
import sys
import shutil
import tempfile
import threading
import webview
from crypto_utils import encrypt_file, decrypt_file

BASE_DIR = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
FRONTEND = BASE_DIR / 'frontend' / 'index.html'

class FileEncoderAPI:
    def __init__(self):
        self.window = None
        self.lock = threading.Lock()
        self.selected = None

    def choose_file(self):
        result = self.window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=False)
        if not result:
            return {'cancelled': True}
        path = str(result[0])
        if not os.path.isfile(path):
            return {'error': 'Выбранный файл не существует.'}
        self.selected = path
        return {'name': os.path.basename(path), 'size': os.path.getsize(path), 'encrypted': path.lower().endswith('.enc')}

    def process_file(self, mode, password):
        if mode not in ('encrypt', 'decrypt'):
            return {'error': 'Неизвестная операция.'}
        if not isinstance(password, str) or not password:
            return {'error': 'Введите пароль.'}
        if not self.lock.acquire(blocking=False):
            return {'error': 'Другая операция ещё выполняется.'}
        try:
            source = self.selected
            if not source or not os.path.isfile(source):
                return {'error': 'Сначала выберите существующий файл.'}
            if mode == 'decrypt' and not source.lower().endswith('.enc'):
                return {'error': 'Для расшифровки выберите файл .enc.'}
            name = os.path.basename(source)
            suggested = name + '.enc' if mode == 'encrypt' else name[:-4]
            chosen = self.window.create_file_dialog(
                webview.FileDialog.SAVE,
                directory=os.path.dirname(source),
                save_filename=suggested,
            )
            if not chosen:
                return {'cancelled': True}
            destination = str(chosen[0]) if isinstance(chosen, (tuple, list)) else str(chosen)
            if mode == 'encrypt' and not destination.lower().endswith('.enc'):
                destination += '.enc'
            if os.path.normcase(os.path.abspath(source)) == os.path.normcase(os.path.abspath(destination)):
                return {'error': 'Нельзя перезаписывать исходный файл.'}
            if os.path.exists(destination):
                return {'error': 'Файл с таким именем уже существует. Выберите другое имя.'}
            # Preserve the original crypto_utils format, while letting users choose a destination.
            with tempfile.TemporaryDirectory(prefix='fileencoder_') as tmp:
                temp_source = os.path.join(tmp, os.path.basename(source))
                shutil.copyfile(source, temp_source)
                result = (encrypt_file if mode == 'encrypt' else decrypt_file)(temp_source, password)
                with open(result, 'rb') as inp, open(destination, 'xb') as out:
                    shutil.copyfileobj(inp, out, length=1024 * 1024)
            return {'success': True, 'name': os.path.basename(destination), 'path': destination}
        except (ValueError, OSError) as exc:
            return {'error': str(exc)}
        except Exception as exc:
            return {'error': f'Не удалось выполнить операцию: {exc}'}
        finally:
            self.lock.release()

if __name__ == '__main__':
    if not FRONTEND.is_file():
        raise FileNotFoundError(f'Не найден интерфейс: {FRONTEND}')
    api = FileEncoderAPI()
    window = webview.create_window(
        'File Encoder 2.1', FRONTEND.as_uri(), js_api=api,
        width=1150, height=790, min_size=(850, 640),
        background_color='#0c151b',
    )
    api.window = window
    webview.start(debug=False)
