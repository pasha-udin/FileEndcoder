const $ = id => document.getElementById(id);
let running=false, timer=null;
const hero=$('hero-banner');
const heroToggle=$('hero-toggle');
function setHeroCollapsed(collapsed){
  hero.classList.toggle('is-collapsed',collapsed);
  heroToggle.setAttribute('aria-expanded',String(!collapsed));
  heroToggle.setAttribute('title',collapsed?'Развернуть приветствие':'Свернуть приветствие');
  heroToggle.querySelector('.hero-toggle-label').textContent=collapsed?'РАЗВЕРНУТЬ':'СВЕРНУТЬ';
}
heroToggle.addEventListener('click',()=>setHeroCollapsed(!hero.classList.contains('is-collapsed')));
function beginWork(){setHeroCollapsed(true)}
const modal=$('settings-modal');
function setTheme(t){const light=t==='light';document.body.classList.toggle('light-theme',light);$('theme-light').classList.toggle('active',light);$('theme-dark').classList.toggle('active',!light);try{localStorage.setItem('fileencoder-theme',light?'light':'dark')}catch(e){}}
let theme='dark';try{theme=localStorage.getItem('fileencoder-theme')||'dark'}catch(e){}setTheme(theme);
$('theme-light').onclick=()=>setTheme('light');$('theme-dark').onclick=()=>setTheme('dark');
$('settings-open').onclick=()=>{modal.hidden=false;$('settings-close').focus()};$('settings-close').onclick=()=>modal.hidden=true;
modal.onclick=e=>{if(e.target===modal)modal.hidden=true};document.onkeydown=e=>{if(e.key==='Escape')modal.hidden=true};
let motionOff=false;try{motionOff=localStorage.getItem('fileencoder-motion-off')==='true'}catch(e){}
function setMotion(v){motionOff=v;document.body.classList.toggle('motion-off',v);$('motion').textContent=v?'Выключены':'Включены';try{localStorage.setItem('fileencoder-motion-off',String(v))}catch(e){}}
setMotion(motionOff);$('motion').onclick=()=>setMotion(!motionOff);
function status(msg,kind=''){$('status-text').textContent=msg;$('status').className='status '+kind}
function api(){return window.pywebview?.api}
function size(n){if(n<1024)return n+' Б';if(n<1048576)return (n/1024).toFixed(1)+' КиБ';if(n<1073741824)return (n/1048576).toFixed(1)+' МиБ';return (n/1073741824).toFixed(2)+' ГиБ'}
function render(data){const jobs=data.jobs||[];if(jobs.length)beginWork();$('queue-count').textContent='('+jobs.length+')';const q=$('queue');q.replaceChildren();if(!jobs.length){const p=document.createElement('p');p.className='empty';p.textContent='Очередь пуста';q.append(p)}
let total=0,done=0;for(const j of jobs){const el=document.createElement('div');el.className='queue-item';const label=document.createElement('strong');label.textContent=(j.folder?'📁 ':'📄 ')+j.name;const detail=document.createElement('small');const states={waiting:'Ожидание',running:'Обработка',done:'Готово',error:'Ошибка',cancelled:'Отменено'};detail.textContent=(states[j.status]||j.status)+' · '+size(j.size)+(j.status==='running'?' · '+size(j.speed)+'/с · '+(j.eta==null?'ETA —':'≈ '+j.eta+' с'):'')+(j.error?' · '+j.error:'');el.append(label,detail);if(j.status==='running'){const bar=document.createElement('div');bar.className='mini-track';const fill=document.createElement('div');fill.style.width=(j.total?Math.min(100,100*j.done/j.total):0)+'%';bar.append(fill);el.append(bar)}q.append(el);total+=j.size;done+=j.status==='done'?j.size:j.status==='running'?Math.min(j.done,j.size):0}
const percent=total?Math.min(100,Math.round(100*done/total)):0;$('progress-percent').textContent=percent+'%';$('progress-fill').style.width=percent+'%';$('progress-detail').textContent=size(done)+' / '+size(total)+' · '+jobs.filter(j=>j.status==='done').length+' из '+jobs.length+' завершено';
if(running&&!data.active){running=false;clearInterval(timer);timer=null;$('cancel').disabled=false;status('Обработка завершена. Проверьте результаты очереди.');}
$('progress-section').hidden=!running;for(const id of ['choose-files','choose-folder','clear','encrypt','decrypt'])$(id).disabled=running;}
async function refresh(){if(!api())return;try{render(await api().get_queue())}catch(e){status(String(e),'error')}}
async function invoke(method,...args){if(!api()){status('Запустите через main.py или FileEncoder.exe','error');return}try{const result=await api()[method](...args);if(result.error)status(result.error,'error');else if(result.jobs)render(result);return result}catch(e){status('Ошибка: '+String(e),'error')}}
$('choose-files').onclick=()=>{beginWork();invoke('choose_files')};$('choose-folder').onclick=()=>{beginWork();invoke('choose_folder')};$('clear').onclick=()=>{beginWork();invoke('clear_queue')};
async function start(mode){beginWork();const pass=$('password').value;if(!pass){status('Введите пароль','error');return}const result=await invoke('start_queue',mode,pass);if(result?.started){running=true;$('progress-section').hidden=false;status('Обработка запущена');timer=setInterval(refresh,400);refresh()}}
$('encrypt').onclick=()=>start('encrypt');$('decrypt').onclick=()=>start('decrypt');$('cancel').onclick=async()=>{await invoke('cancel_operation');status('Отмена запрошена…')};
$('toggle').onclick=()=>{const i=$('password');i.type=i.type==='password'?'text':'password';$('toggle').textContent=i.type==='password'?'Показать':'Скрыть'};
$('generate').onclick=async()=>{beginWork();const r=await invoke('generate_password');if(r?.password){$('password').value=r.password;$('password').dispatchEvent(new Event('input'))}};
$('copy').onclick=async()=>{const p=$('password').value;if(!p){status('Пароль пуст','error');return}try{await navigator.clipboard.writeText(p);status('Пароль скопирован')}catch(e){const i=$('password');i.focus();i.select();if(document.execCommand('copy'))status('Пароль скопирован');else status('Не удалось скопировать','error')}};
let strengthTimer;$('password').addEventListener('input',()=>{if($('password').value)beginWork();clearTimeout(strengthTimer);strengthTimer=setTimeout(async()=>{const r=await invoke('check_password',$('password').value);if(r?.message)$('strength').textContent=r.message},300)});
const dz=$('dropzone');for(const name of ['dragenter','dragover'])dz.addEventListener(name,e=>{e.preventDefault();beginWork();dz.classList.add('dragging')});for(const name of ['dragleave','drop'])dz.addEventListener(name,e=>{e.preventDefault();if(name==='drop')beginWork();dz.classList.remove('dragging')});
// Native pywebview exposes actual local paths through its dropped event.
// Browser File objects have no trustworthy filesystem paths; never use fakepath.
window.addEventListener('pywebviewready',()=>{refresh();setInterval(()=>{if(!running)refresh()},1600)});
