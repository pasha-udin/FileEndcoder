const $ = id => document.getElementById(id);
const choose = $('choose'), encrypt = $('encrypt'), decrypt = $('decrypt');
let busy = false;
function status(message, kind = '') {
  $('status-text').textContent = message;
  $('status').className = 'status ' + kind;
}
function setBusy(value) {
  busy = value;
  [choose, encrypt, decrypt].forEach(button => button.disabled = value);
}
function readableSize(bytes) {
  if (bytes < 1024) return bytes + ' Б';
  if (bytes < 1048576) return (bytes / 1024).toFixed(1) + ' КБ';
  return (bytes / 1048576).toFixed(1) + ' МБ';
}
function apiReady() {
  return !!(window.pywebview && window.pywebview.api);
}
choose.addEventListener('click', async () => {
  if (busy) return;
  if (!apiReady()) { status('Запустите интерфейс через main.py', 'error'); return; }
  setBusy(true);
  try {
    const data = await window.pywebview.api.choose_file();
    if (data.error) { status(data.error, 'error'); return; }
    if (data.cancelled) return;
    $('filename').textContent = data.name;
    $('filehint').textContent = readableSize(data.size) + (data.encrypted ? ' · Зашифрованный файл' : ' · Готов к обработке');
    status('Файл выбран');
  } catch (error) { status('Не удалось выбрать файл: ' + error.message, 'error'); }
  finally { setBusy(false); }
});
async function process(mode) {
  if (busy) return;
  if (!apiReady()) { status('Запустите интерфейс через main.py', 'error'); return; }
  const password = $('password').value;
  if (!password) { status('Введите пароль', 'error'); $('password').focus(); return; }
  setBusy(true);
  status('Обработка файла…');
  try {
    const data = await window.pywebview.api.process_file(mode, password);
    if (data.error) { status(data.error, 'error'); return; }
    if (data.cancelled) { status('Операция отменена'); return; }
    if (data.success) { status('Готово: ' + data.name, 'success'); $('password').value = ''; }
  } catch (error) { status('Ошибка: ' + error.message, 'error'); }
  finally { setBusy(false); }
}
encrypt.addEventListener('click', () => process('encrypt'));
decrypt.addEventListener('click', () => process('decrypt'));
$('toggle').addEventListener('click', () => {
  const visible = $('password').type === 'text';
  $('password').type = visible ? 'password' : 'text';
  $('toggle').textContent = visible ? 'Показать' : 'Скрыть';
  $('toggle').setAttribute('aria-label', visible ? 'Показать пароль' : 'Скрыть пароль');
});
$('motion').addEventListener('click', () => {
  const disabled = document.body.classList.toggle('motion-off');
  $('motion').textContent = disabled ? 'Включить анимацию' : 'Отключить анимацию';
  $('motion').setAttribute('aria-pressed', String(disabled));
});
