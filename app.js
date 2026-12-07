const seed=[
{id:1,title:'آخرین افق',en:'THE LAST HORIZON',type:'movie',year:2025,genre:'علمی‌تخیلی',rating:'8.7',desc:'گروهی از کاوشگران در سفری دوردست با رازهایی روبه‌رو می‌شوند که نگاهشان به جهان را تغییر می‌دهد.',symbol:'✦',glow:'#642535',featured:true,downloadable:true,art:'https://images.unsplash.com/photo-1446776811953-b23d57bd21aa?auto=format&fit=crop&w=700&q=80'},
{id:2,title:'شهر خاموش',en:'SILENT CITY',type:'movie',year:2024,genre:'معمایی',rating:'8.2',desc:'در شهری آرام، یک پرونده قدیمی دوباره باز می‌شود و همه‌چیز را به هم می‌ریزد.',symbol:'⌁',glow:'#334b58',downloadable:true,art:'https://images.unsplash.com/photo-1519608487953-e999c86e7455?auto=format&fit=crop&w=700&q=80'},
{id:3,title:'خط قرمز',en:'RED LINE',type:'movie',year:2025,genre:'اکشن',rating:'7.9',desc:'یک مأمور باید میان حقیقت و وظیفه دشوار خود تصمیم بگیرد.',symbol:'╱',glow:'#a72b2b',downloadable:false,art:'https://images.unsplash.com/photo-1519608487953-e999c86e7455?auto=format&fit=crop&w=700&q=80'},
{id:4,title:'فصل باران',en:'RAIN SEASON',type:'movie',year:2023,genre:'درام',rating:'8.4',desc:'روایتی درباره خانواده، انتخاب‌ها و فرصت دوباره.',symbol:'❋',glow:'#56634b',downloadable:true,art:'https://images.unsplash.com/photo-1470770841072-f978cf4d019e?auto=format&fit=crop&w=700&q=80'},
{id:5,title:'سرزمین ناشناخته',en:'UNKNOWN LAND',type:'movie',year:2024,genre:'ماجراجویی',rating:'8.1',desc:'دو دوست در جست‌وجوی شهری فراموش‌شده راهی سفری غیرمنتظره می‌شوند.',symbol:'◇',glow:'#85613b',downloadable:true,art:'https://images.unsplash.com/photo-1472396961693-142e6e269027?auto=format&fit=crop&w=700&q=80'},
{id:6,title:'مدار صفر',en:'ZERO ORBIT',type:'series',year:2025,genre:'علمی‌تخیلی',rating:'9.0',desc:'یک ایستگاه فضایی با پیام مرموزی از اعماق فضا روبه‌رو می‌شود.',symbol:'◎',glow:'#3c4d7b',downloadable:true,art:'https://images.unsplash.com/photo-1451187580459-43490279c0fa?auto=format&fit=crop&w=700&q=80'},
{id:7,title:'پرونده ۲۱',en:'CASE 21',type:'series',year:2024,genre:'معمایی',rating:'8.6',desc:'هر قسمت سرنخی تازه از معمایی پیچیده را آشکار می‌کند.',symbol:'⌕',glow:'#72513a',downloadable:false,art:'https://images.unsplash.com/photo-1519608487953-e999c86e7455?auto=format&fit=crop&w=700&q=80'},
{id:8,title:'روزهای روشن',en:'BRIGHT DAYS',type:'series',year:2023,genre:'درام',rating:'8.0',desc:'داستان چند شخصیت که مسیر زندگی‌شان به هم گره می‌خورد.',symbol:'☼',glow:'#8c5734',downloadable:true,art:'https://images.unsplash.com/photo-1470252649378-9c29740c9fa8?auto=format&fit=crop&w=700&q=80'}
];
let titles=(JSON.parse(localStorage.getItem('istanet_titles')||'null')||seed).map(t=>({...t,id:String(t.id)}));
let user=null;let currentFilter='all';let pendingOtp=null;let pendingEmail='';
const firebaseReady=!!(window.ISTANET_FIREBASE_CONFIG&&window.ISTANET_FIREBASE_CONFIG.apiKey&&window.ISTANET_FIREBASE_CONFIG.apiKey!=='YOUR_API_KEY'&&window.firebase);
let auth=null;
if(firebaseReady){try{if(!firebase.apps.length)firebase.initializeApp(window.ISTANET_FIREBASE_CONFIG);auth=firebase.auth();}catch(e){console.error('Firebase initialization:',e);}}
const LOGIN_EMAIL_KEY='istanet_login_email';
const savedLoginEmail=()=>{try{return localStorage.getItem(LOGIN_EMAIL_KEY)||''}catch{return ''}};
const rememberLoginEmail=value=>{try{const email=String(value||'').trim().toLowerCase();if(email)localStorage.setItem(LOGIN_EMAIL_KEY,email)}catch(e){console.warn('Email remember unavailable:',e)}};
// Keep Firebase's signed-in session across refreshes and browser restarts on this device.
const authPersistenceReady=auth?auth.setPersistence(firebase.auth.Auth.Persistence.LOCAL).catch(e=>{console.warn('Firebase local persistence:',e);throw e}):Promise.resolve();
function authErrorMessage(error){const c=error&&error.code||'';const m={'auth/email-already-in-use':'این ایمیل قبلاً ثبت شده است. وارد حساب شو.','auth/invalid-email':'فرمت ایمیل معتبر نیست.','auth/weak-password':'رمز عبور باید حداقل ۶ نویسه باشد.','auth/user-not-found':'حسابی با این ایمیل پیدا نشد.','auth/wrong-password':'رمز عبور اشتباه است.','auth/invalid-credential':'ایمیل یا رمز عبور اشتباه است.','auth/too-many-requests':'تعداد درخواست‌ها زیاد بوده؛ کمی بعد دوباره امتحان کن.','auth/network-request-failed':'اتصال اینترنت را بررسی کن.','auth/operation-not-allowed':'ورود با ایمیل و رمز عبور در Firebase فعال نشده است.','auth/unauthorized-domain':'دامنه سایت در Firebase مجاز نشده است. سایت را با آدرس HTTPS مجاز باز کن.','auth/missing-email':'ایمیل را وارد کن.'};return m[c]||('خطا: '+(error&&error.message||'عملیات انجام نشد'));}
function authNotReady(){openModal('<div class="auth-mark">!</div><h2>اتصال احراز هویت کامل نشده</h2><p>ابتدا پروژه Firebase بساز و تنظیمات وب را در فایل <b>firebase-config.js</b> وارد کن. سپس سایت را از یک آدرس HTTPS مجاز باز کن.</p>');}
const $=s=>document.querySelector(s);const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

const mediaDB=(()=>{let dbp;return()=>{if(!('indexedDB' in window))return Promise.reject(new Error('مرورگر از ذخیره‌سازی فایل پشتیبانی نمی‌کند'));return dbp||(dbp=new Promise((resolve,reject)=>{const r=indexedDB.open('istanet_media',2);r.onupgradeneeded=()=>{if(!r.result.objectStoreNames.contains('videos'))r.result.createObjectStore('videos')};r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);r.onblocked=()=>reject(new Error('پایگاه داده مشغول است؛ صفحه را یک‌بار ببند و باز کن'))}))}})();
async function saveMediaFile(key,file){const db=await mediaDB();return new Promise((resolve,reject)=>{const tx=db.transaction('videos','readwrite');tx.objectStore('videos').put(file,key);tx.oncomplete=()=>resolve(key);tx.onerror=()=>reject(tx.error)})}
async function getMediaFile(key){const db=await mediaDB();return new Promise((resolve,reject)=>{const r=db.transaction('videos').objectStore('videos').get(key);r.onsuccess=()=>resolve(r.result||null);r.onerror=()=>reject(r.error)})}

function persistUser(){localStorage.setItem('istanet_user',JSON.stringify(user))}function save(){localStorage.setItem('istanet_titles',JSON.stringify(titles))}
function card(t){const tags=[t.featured?'<b class="poster-badge badge-featured">منتخب</b>':'',t.isNew?'<b class="poster-badge badge-new">جدید</b>':'',t.top10?'<b class="poster-badge badge-top">TOP 10</b>':'',t.quality?`<b class="poster-badge badge-quality">${esc(t.quality)}</b>`:''].filter(Boolean).join('');return `<article class="poster-card" data-id="${t.id}"><div class="poster-art" style="--glow:${t.glow||'#722b35'};background-image:linear-gradient(0deg,#07080aee,transparent 65%),url('${esc(t.art||'')}')"><span class="poster-symbol">${esc(t.symbol||'✦')}</span>${tags}<small>${esc(t.en||'ISTANET ORIGINAL')}</small><button class="quick-save" data-save="${t.id}" aria-label="افزودن به فهرست من">＋</button></div><div class="poster-info"><b>${esc(t.title)}</b><small>${t.type==='series'?'سریال':'فیلم'} · ${t.year} · ${esc(t.genre)}</small><div class="poster-meta"><span>★ ${esc(t.rating||'—')}</span><strong>${t.downloadable?'دانلود با اشتراک':'تماشای آنلاین'}</strong></div></div></article>`}
function render(){const movies=titles.filter(t=>t.type==='movie'),series=titles.filter(t=>t.type==='series');$('#movieRow').innerHTML=movies.slice(0,12).map(card).join('');$('#seriesRow').innerHTML=series.slice(0,12).map(card).join('');$('#allGrid').innerHTML=titles.filter(t=>currentFilter==='all'||t.type===currentFilter||t.genre===currentFilter).map(card).join('');document.querySelectorAll('.poster-card').forEach(c=>c.addEventListener('click',()=>detail(c.dataset.id)));$('#accountLabel').textContent=user?(user.email.split('@')[0]):'ورود / عضویت'}
function openModal(html){$('#modalContent').innerHTML='<button class="close-btn" data-close="1">×</button>'+html;$('#modal').classList.remove('hidden');$('#modalContent').querySelectorAll('[data-close="1"]').forEach(x=>x.onclick=closeModal)}function closeModal(){$('#modal').classList.add('hidden')}
function detail(id){const t=titles.find(x=>x.id===id);if(!t)return;openModal(`<div class="detail-layout"><div class="detail-art" style="background:linear-gradient(0deg,#08090c66,#08090c22),url('${esc(t.art||'')}') center/cover">${esc(t.symbol||'✦')}</div><div><span class="overline">${esc(t.en||'ISTANET ORIGINAL')}</span><h2>${esc(t.title)}</h2><p>${t.type==='series'?'سریال':'فیلم'} · ${t.year} · ${esc(t.genre)} · ★ ${esc(t.rating||'—')}</p><p>${esc(t.desc||'توضیحی ثبت نشده است.')}</p>${t.episodes?.length?`<section class="episode-list"><h3>قسمت‌ها</h3>${t.episodes.map((ep,i)=>`<div class="episode-row"><button class="episode-play" data-episode="${i}"><span>${ep.season?'فصل '+esc(ep.season)+' · ':''}${esc(ep.title||('قسمت '+(i+1)))}</span><small>▶ پخش قسمت</small></button><button class="episode-download" data-episode-download="${i}" aria-label="دانلود قسمت">⇩</button></div>`).join('')}</section>`:''}<div class="detail-tags"><span>✦ انتخاب ISTANET</span>${t.quality?`<span>${esc(t.quality)}</span>`:''}<span>تماشای آنلاین</span></div><div class="modal-actions"><button class="primary-button" id="watchBtn">▶ تماشای آنلاین</button><button class="glass-button" id="downloadBtn">⇩ دانلود</button><button class="glass-button" id="saveTitle">＋ فهرست من</button></div></div></div>`);$('#watchBtn').onclick=()=>window.openWatchSetup?openWatchSetup(t):player(t);document.querySelectorAll('.episode-play').forEach(b=>b.onclick=()=>{const i=+b.dataset.episode;if(window.startWatch)startWatch(t,{episode:i});else{const ep=t.episodes[i];player({...t,title:ep.title||t.title,videoUrl:ep.videoUrl,fileId:ep.fileId,qualitySources:ep.qualitySources||{},art:ep.art||t.art})}});document.querySelectorAll('[data-episode-download]').forEach(b=>b.onclick=()=>{download(t,+b.dataset.episodeDownload)});$('#downloadBtn').onclick=()=>window.openDownloadSetup?openDownloadSetup(t):download(t);$('#saveTitle').onclick=()=>{toggleSaved(t.id);$('#saveTitle').textContent=isSaved(t.id)?'✓ در فهرست من':'＋ فهرست من'}}
function player(t){
 const sources=t.qualitySources||{};
 const hasVideo=t.fileId||t.videoUrl||Object.values(sources).some(Boolean);
 const getHostedEmbed=(raw)=>{
  try{
   const u=new URL(raw),h=u.hostname.toLowerCase().replace(/^www\./,'');
   let m;
   if(h==='aparat.com'&&(m=u.pathname.match(/^\/(?:v|video\/video\/embed\/videohash)\/([A-Za-z0-9_-]+)/i)))return {src:`https://www.aparat.com/video/video/embed/videohash/${m[1]}/vt/frame`,name:'پخش‌کننده آماده شد'};
   if((h==='youtube.com'||h==='m.youtube.com'||h==='youtube-nocookie.com')&&(m=(u.pathname.match(/^\/(?:embed|shorts|live)\/([\w-]+)/)||[null,u.searchParams.get('v')]))&&m[1])return {src:`https://www.youtube-nocookie.com/embed/${m[1]}?rel=0&modestbranding=1`,name:'پخش‌کننده آماده شد'};
   if(h==='youtu.be'&&(m=u.pathname.match(/^\/([\w-]+)/)))return {src:`https://www.youtube-nocookie.com/embed/${m[1]}?rel=0&modestbranding=1`,name:'پخش‌کننده آماده شد'};
   if(h==='vimeo.com'||h==='player.vimeo.com'){m=u.pathname.match(/\/(?:video\/)?(\d+)/);if(m)return {src:`https://player.vimeo.com/video/${m[1]}?title=0&byline=0&portrait=0`,name:'پخش‌کننده آماده شد'};}
   if(h==='dailymotion.com'||h==='dai.ly'){m=u.pathname.match(/\/(?:video\/)?([a-zA-Z0-9]+)/);if(m)return {src:`https://www.dailymotion.com/embed/video/${m[1]}?ui-logo=false`,name:'پخش‌کننده آماده شد'};}
   if(h==='streamable.com'){m=u.pathname.match(/^\/([a-zA-Z0-9]+)/);if(m)return {src:`https://streamable.com/e/${m[1]}`,name:'پخش‌کننده آماده شد'};}
   if(h==='tiktok.com'&&(m=u.pathname.match(/\/video\/(\d+)/)))return {src:`https://www.tiktok.com/player/v1/${m[1]}?music_info=0&description=0`,name:'پخش‌کننده آماده شد'};
   if(h==='instagram.com'&&(m=u.pathname.match(/^\/(?:reel|reels|p)\/([A-Za-z0-9_-]+)/)))return {src:`https://www.instagram.com/${u.pathname.split('/')[1]}/${m[1]}/embed/`,name:'پخش‌کننده آماده شد'};
   if(h==='facebook.com'||h==='m.facebook.com'){if(/\/watch\//.test(u.pathname)||/\/videos\//.test(u.pathname)||u.searchParams.has('v'))return {src:`https://www.facebook.com/plugins/video.php?href=${encodeURIComponent(u.href)}&show_text=false`,name:'پخش‌کننده آماده شد'};}
   if(h==='clips.twitch.tv'&&(m=u.pathname.match(/^\/([A-Za-z0-9_-]+)/)))return {src:`https://clips.twitch.tv/embed?clip=${m[1]}&parent=${encodeURIComponent(location.hostname)}`,name:'پخش‌کننده آماده شد'};
   if(h==='twitch.tv'){m=u.searchParams.get('video');if(m)return {src:`https://player.twitch.tv/?video=${encodeURIComponent(m)}&parent=${encodeURIComponent(location.hostname)}`,name:'پخش‌کننده آماده شد'};}
   return null;
  }catch{return null}
 };
 const rawUrl=t.fileId?'':(t.videoUrl||Object.values(sources).find(Boolean)||'');
 const hostedEmbed=getHostedEmbed(rawUrl);
 if(!hasVideo){openModal('<h2>ویدیو هنوز متصل نشده</h2><p>لینک مستقیم یا لینک صفحه ویدیویی را وارد کن.</p>');return}
 document.querySelector('.watch-page')?.remove();
 const page=document.createElement('section');page.className='watch-page';
 page.innerHTML=`<header class="watch-top"><button class="watch-back" id="watchBack">← بازگشت</button><div><b>${esc(t.title)}</b><small>ISTANET PLAYER</small></div><span class="watch-mark">ISTANET</span></header><div class="video-stage"><div class="portrait-frame"><video id="mainVideo" playsinline preload="metadata" poster="${esc(t.art||'')}"></video><div class="video-overlay" id="videoOverlay"><button class="big-play" id="bigPlay">▶</button><div class="video-title"><small>در حال تماشا در ISTANET</small><h2>${esc(t.title)}</h2></div></div><div class="player-controls" id="playerControls"><div class="seek-row"><span id="currentTime">00:00</span><input id="seekBar" type="range" min="0" max="1000" value="0"><span id="duration">00:00</span></div><div class="control-row"><button id="playPause">▶</button><button id="rewind">↶ ۱۰</button><button id="forward">۱۰ ↷</button><span class="control-spacer"></span><label>سرعت <select id="speedSelect"><option value="0.5">۰٫۵×</option><option value="0.75">۰٫۷۵×</option><option value="1" selected>۱×</option><option value="1.25">۱٫۲۵×</option><option value="1.5">۱٫۵×</option><option value="1.75">۱٫۷۵×</option><option value="2">۲×</option></select></label><label>کیفیت <select id="qualitySelect"><option value="auto">خودکار</option></select></label><button id="lockControls" class="lock-control" aria-label="قفل کنترل‌ها">🔓</button><button id="fullScreen" aria-label="تمام صفحه">⛶</button></div></div><button id="lockFloating" class="lock-floating hidden">🔒 بازکردن قفل</button></div></div><div class="player-status" id="playerStatus">قفل فعال</div><p class="player-caption">پخش اختصاصی ISTANET · نوع پخش به لینک و پشتیبانی سایت میزبان بستگی دارد.</p>`;
 document.body.appendChild(page);closeModal();
 const v=page.querySelector('#mainVideo'),play=page.querySelector('#playPause'),overlay=page.querySelector('#videoOverlay'),seek=page.querySelector('#seekBar'),controls=page.querySelector('#playerControls'),lock=page.querySelector('#lockControls'),lockFloating=page.querySelector('#lockFloating'),status=page.querySelector('#playerStatus'),quality=page.querySelector('#qualitySelect');
 let locked=false,hls=null,dashPlayer=null,toastTimer,usingFrame=!!hostedEmbed;
 const srcFor=k=>sources[k]||sources[k.replace('p','')]||'';
 const defaultSrc=t.fileId?'':(t.videoUrl||srcFor('720p')||srcFor('480p')||Object.values(sources).find(Boolean));
 function showHostedFrame(src){
  usingFrame=true;v.pause();v.style.display='none';overlay.style.display='none';controls.style.display='none';lockFloating.style.display='none';
  const frame=document.createElement('iframe');frame.className='external-player-frame';frame.src=src;frame.title='پخش ویدیو در ISTANET';frame.allow='autoplay; encrypted-media; picture-in-picture; fullscreen; clipboard-write';frame.allowFullscreen=true;frame.referrerPolicy='strict-origin-when-cross-origin';frame.loading='eager';
  page.querySelector('.external-player-frame')?.remove();page.querySelector('.portrait-frame').appendChild(frame);
  status.textContent='در حال بارگذاری ویدیو';status.classList.add('show');
  page.querySelector('.player-caption').textContent='پخش ویدیو در محیط ISTANET؛ دسترسی به پخش‌کننده به تنظیمات سایت میزبان بستگی دارد.';
 }
 if(hostedEmbed)showHostedFrame(hostedEmbed.src);
 function fmt(n){if(!Number.isFinite(n))return'00:00';return String(Math.floor(n/60)).padStart(2,'0')+':'+String(Math.floor(n%60)).padStart(2,'0')}
 function toggle(){if(v.paused){v.play().catch(()=>{});}else v.pause()}
 function showControls(){controls.classList.remove('controls-hidden')}
 function hideControls(){controls.classList.add('controls-hidden')}
 function setLock(next){locked=next;lock.textContent=locked?'🔒':'🔓';lock.classList.toggle('is-locked',locked);lockFloating.classList.toggle('hidden',!locked);status.classList.toggle('show',locked);if(locked)hideControls();else showControls()}
 function setSource(url){if(!url)return;const time=v.currentTime||0,wasPlaying=!v.paused;if(hls){hls.destroy();hls=null}if(dashPlayer){dashPlayer.reset();dashPlayer=null}v.src=url;v.load();v.addEventListener('loadedmetadata',function restore(){v.removeEventListener('loadedmetadata',restore);try{v.currentTime=time}catch{}if(wasPlaying)v.play().catch(()=>{})})}
 function setupSource(url){
  if(!url)return;
  if(/\.m3u8(?:$|[?#])/i.test(url)){
   const init=()=>{
    if(window.Hls&&Hls.isSupported()){
     hls=new Hls({enableWorker:true,lowLatencyMode:false});hls.loadSource(url);hls.attachMedia(v);
     hls.on(Hls.Events.MANIFEST_PARSED,()=>{[...hls.levels].forEach((l,i)=>{const o=document.createElement('option');o.value='hls:'+i;o.textContent=(l.height||'کیفیت')+'p';quality.appendChild(o)});status.textContent='ویدیو آماده پخش است';});
     hls.on(Hls.Events.ERROR,(_,data)=>{if(data.fatal){status.textContent='خطا در دریافت استریم؛ لینک یا دسترسی را بررسی کن';if(data.type===Hls.ErrorTypes.NETWORK_ERROR)hls.startLoad();else if(data.type===Hls.ErrorTypes.MEDIA_ERROR)hls.recoverMediaError();else{hls.destroy();hls=null;}status.classList.add('show');}});
    }else if(v.canPlayType('application/vnd.apple.mpegurl'))v.src=url;
    else{status.textContent='مرورگر از پخش HLS پشتیبانی نمی‌کند';status.classList.add('show');}
   };
   if(window.Hls)init();else{const script=document.createElement('script');script.src='https://cdn.jsdelivr.net/npm/hls.js@1.5.20/dist/hls.min.js';script.onload=init;script.onerror=()=>{status.textContent='بارگذاری موتور پخش HLS ناموفق بود';status.classList.add('show')};document.head.appendChild(script);}
  }else if(/\.mpd(?:$|[?#])/i.test(url)){
   const initDash=()=>{if(window.dashjs){dashPlayer=dashjs.MediaPlayer().create();dashPlayer.initialize(v,url,true);status.textContent='در حال آماده‌سازی استریم DASH';}else{status.textContent='موتور پخش DASH بارگذاری نشد';status.classList.add('show')}};
   if(window.dashjs)initDash();else{const script=document.createElement('script');script.src='https://cdn.jsdelivr.net/npm/dashjs@4.7.4/dist/dash.all.min.js';script.onload=initDash;script.onerror=()=>{status.textContent='بارگذاری موتور DASH ناموفق بود';status.classList.add('show')};document.head.appendChild(script);}
  }else{v.src=url;v.load();}
 }
 function fallbackToFrame(){
  if(usingFrame||!rawUrl)return;
  showHostedFrame(rawUrl);
 }

 if(t.fileId){getMediaFile(t.fileId).then(file=>{if(!file){status.textContent='فایل ویدیو در این مرورگر پیدا نشد؛ دوباره از گالری انتخابش کن';status.classList.add('show');return}const localUrl=URL.createObjectURL(file);v.src=localUrl;v.load();page.querySelector('#watchBack').addEventListener('click',()=>URL.revokeObjectURL(localUrl),{once:true})}).catch(()=>{status.textContent='خواندن فایل ویدیو ناموفق بود';status.classList.add('show')});}else if(!hostedEmbed)setupSource(defaultSrc);
 ['144p','240p','360p','480p','720p','1080p'].forEach(k=>{if(srcFor(k)){const o=document.createElement('option');o.value='mp4:'+k;o.textContent=k;quality.appendChild(o)}});
 quality.onchange=e=>{if(usingFrame)return;const val=e.target.value;if(val==='auto'){if(hls){hls.currentLevel=-1}else setSource(defaultSrc)}else if(val.startsWith('hls:')&&hls)hls.currentLevel=Number(val.split(':')[1]);else if(val.startsWith('mp4:'))setSource(srcFor(val.split(':')[1]))};
 v.addEventListener('loadedmetadata',()=>{page.querySelector('#duration').textContent=fmt(v.duration)});
 v.addEventListener('error',()=>{
   const code=v.error?.code;
   status.textContent=code===4?'فرمت یا کدک ویدیو پشتیبانی نمی‌شود':code===2?'ارتباط با سرور ویدیو قطع شد':'پخش ویدیو با خطا روبه‌رو شد';
   status.classList.add('show');
   if(!/\.(?:mp4|m4v|webm|ogv|ogg|mov|m3u8|mpd)(?:$|[?#])/i.test(rawUrl))fallbackToFrame();
 });
 v.addEventListener('canplay',()=>{status.textContent='';status.classList.remove('show')});
 v.addEventListener('waiting',()=>{if(!locked){status.textContent='در حال بارگذاری...';status.classList.add('show')}});v.addEventListener('playing',()=>{if(!locked){status.textContent='';status.classList.remove('show')}});
 const onOff=()=>{status.textContent='اتصال اینترنت قطع شد؛ پس از اتصال دوباره ادامه می‌یابد';status.classList.add('show')},onOn=()=>{status.textContent='اتصال برقرار شد';if(!usingFrame){const tm=v.currentTime;v.load();v.addEventListener('loadedmetadata',function r(){v.removeEventListener('loadedmetadata',r);try{v.currentTime=tm}catch{}v.play().catch(()=>{})})}setTimeout(()=>status.classList.remove('show'),1500)};
 window.addEventListener('offline',onOff);window.addEventListener('online',onOn);
 new MutationObserver((_,o)=>{if(!document.body.contains(page)){window.removeEventListener('offline',onOff);window.removeEventListener('online',onOn);o.disconnect()}}).observe(document.body,{childList:true});

 v.addEventListener('timeupdate',()=>{if(v.duration){seek.value=String(v.currentTime/v.duration*1000);page.querySelector('#currentTime').textContent=fmt(v.currentTime)}});
 v.addEventListener('play',()=>{play.textContent='Ⅱ';overlay.classList.add('is-playing')});v.addEventListener('pause',()=>{play.textContent='▶';overlay.classList.remove('is-playing')});
 play.onclick=toggle;page.querySelector('#bigPlay').onclick=e=>{e.stopPropagation();toggle()};
 v.onclick=()=>{if(locked)return;controls.classList.toggle('controls-hidden')};
 overlay.onclick=e=>{if(e.target===overlay&&!locked)controls.classList.toggle('controls-hidden')};
 controls.onclick=e=>e.stopPropagation();
 page.querySelector('#rewind').onclick=()=>v.currentTime=Math.max(0,v.currentTime-10);page.querySelector('#forward').onclick=()=>v.currentTime=Math.min(v.duration||Infinity,v.currentTime+10);seek.oninput=()=>{if(v.duration)v.currentTime=(Number(seek.value)/1000)*v.duration};page.querySelector('#speedSelect').onchange=e=>v.playbackRate=Number(e.target.value);
 page.querySelector('#fullScreen').onclick=()=>{const target=page.querySelector('.portrait-frame');if(target.requestFullscreen)target.requestFullscreen();else if(v.webkitEnterFullscreen)v.webkitEnterFullscreen()};
 lock.onclick=()=>setLock(!locked);lockFloating.onclick=()=>setLock(false);
 page.querySelector('#watchBack').onclick=()=>{v.pause();if(hls)hls.destroy();if(dashPlayer)dashPlayer.reset();page.remove()};
 if(!usingFrame)v.play().catch(()=>{});
}
function isSaved(id){return (user?.saved||[]).map(String).includes(String(id))}function toggleSaved(id){if(!user){login();return}id=String(id);user.saved=(user.saved||[]).map(String);user.saved=isSaved(id)?user.saved.filter(x=>x!==id):[...user.saved,id];persistUser();render()}function fmtDate(d){return d?new Date(d).toLocaleDateString((window.ISTANET_LOCALE?.()||'fa-IR')):'—'}
async function download(t,ep){
 if(!user){login();return}
 if(!user.premium){plans('برای دانلود این عنوان، اشتراک پلاس لازم است.');return}
 const epIdx=Number.isInteger(ep)?ep:null;
 const name=epIdx!==null?(t.title+' - '+(t.episodes?.[epIdx]?.title||'')):t.title;
 openModal('<span class="overline">DOWNLOAD</span><h2>'+esc(name)+'</h2><p>در حال بررسی اشتراک و کیفیت‌های موجود...</p>');
 try{
  const q=new URLSearchParams({title_id:t.id});if(epIdx!==null)q.set('episode',epIdx);
  const o=await apiRequest('/api/download/options?'+q);
  const label=x=>x==='original'?'کیفیت اصلی فایل':x;
  $('#modalContent').innerHTML='<button class="close-btn" data-close="1">×</button><span class="overline">DOWNLOAD</span><h2>'+esc(name)+'</h2><p>کیفیت مورد نظر را انتخاب کن. فایل از طریق ربات تلگرام ISTANET برایت ارسال می‌شود.</p><div class="quality-grid">'+o.qualities.map(x=>'<button class="glass-button" data-q="'+esc(x)+'">'+esc(label(x))+'</button>').join('')+'</div>';
  $('#modalContent [data-close]').onclick=closeModal;
  $('#modalContent').querySelectorAll('[data-q]').forEach(b=>b.onclick=async()=>{
   b.disabled=true;const ctx={title_id:t.id,episode:epIdx,quality:b.dataset.q};
   try{
    const r=await apiRequest('/api/download/token',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(ctx)});
    $('#modalContent').innerHTML='<button class="close-btn" data-close="1">×</button><span class="overline">DOWNLOAD</span><h2>لینک اختصاصی آماده است ✓</h2><p>روی دکمه زیر بزن تا ربات تلگرام باز شود و فایل ارسال شود.</p><a class="primary-button dl-open" href="'+esc(r.link)+'" target="_blank" rel="noopener noreferrer">باز کردن ربات و دریافت فایل</a><p class="note">این لینک فقط یک‌بار و به مدت '+Math.round(r.expires_in/60)+' دقیقه قابل استفاده است و مخصوص همین فایل و کیفیت است. آن را با کسی به اشتراک نگذار.</p><button class="glass-button" id="dlReport">مشکل دارم؟ پیام به پشتیبانی</button>';
    $('#modalContent [data-close]').onclick=closeModal;$('#dlReport').onclick=()=>support(ctx);
   }catch(e){b.disabled=false;alert(e.message)}
  });
 }catch(e){openModal('<h2>دانلود در دسترس نیست</h2><p>'+esc(e.message)+'</p>')}
}
function login(){
 if(!firebaseReady||!auth){authNotReady();return;}
 openModal(`<div class="auth-mark">I</div><span class="overline">WELCOME TO ISTANET</span><h2 class="auth-heading">ورود به دنیای <em style="color:var(--red2);font-style:normal">ISTANET</em></h2><p class="auth-sub">برای ورود یا ساخت حساب، ایمیل و رمز عبور را وارد کن.</p><label for="emailField">آدرس ایمیل</label><input class="field" id="emailField" type="email" autocomplete="email" placeholder="name@example.com" value="${esc(user?.email||savedLoginEmail())}"><label for="passwordField">رمز عبور</label><input class="field" id="passwordField" type="password" autocomplete="current-password" placeholder="حداقل ۶ نویسه"><p id="authMessage" class="note" aria-live="polite">پس از ثبت‌نام، لینک تأیید به ایمیلت ارسال می‌شود.</p><button class="primary-button" id="loginAccount" style="width:100%;justify-content:center;margin-top:8px">ورود به حساب ←</button><button class="glass-button" id="createAccount" style="width:100%;justify-content:center;margin-top:10px">ساخت حساب جدید</button><button class="see-all" id="resetPassword" style="margin-top:12px">فراموشی رمز عبور؟</button><button class="see-all" id="resendVerification" style="margin-top:8px">ارسال دوباره ایمیل تأیید</button>${user?'<button class="glass-button" id="logoutBtn" style="margin-top:12px">خروج از حساب</button>':''}<p class="note">حساب‌ها با Firebase مدیریت می‌شوند؛ ورود تا زمان تأیید ایمیل مجاز نیست.</p>`);
 const emailEl=$('#emailField'),passEl=$('#passwordField'),msg=$('#authMessage');
 const emailValue=()=>emailEl.value.trim().toLowerCase();
 emailEl.addEventListener('input',()=>rememberLoginEmail(emailValue()));
 emailEl.addEventListener('change',()=>rememberLoginEmail(emailValue()));
 if(emailValue())rememberLoginEmail(emailValue());
 const valid=()=>{if(!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(emailValue())){msg.textContent='آدرس ایمیل معتبر وارد کن.';emailEl.focus();return false;}if(passEl.value.length<6){msg.textContent='رمز عبور باید حداقل ۶ نویسه باشد.';passEl.focus();return false;}return true;};
 $('#loginAccount').onclick=async()=>{if(!valid())return;rememberLoginEmail(emailValue());msg.textContent='در حال بررسی حساب…';try{await authPersistenceReady;const cred=await auth.signInWithEmailAndPassword(emailValue(),passEl.value);await cred.user.reload();if(!cred.user.emailVerified){await cred.user.sendEmailVerification();await auth.signOut();msg.textContent='ایمیلت هنوز تأیید نشده است؛ لینک تأیید دوباره ارسال شد. صندوق ورودی و پوشه Spam را بررسی کن.';return;}msg.textContent='ورود موفق بود.';}catch(e){msg.textContent=authErrorMessage(e);}};
 $('#createAccount').onclick=async()=>{if(!valid())return;rememberLoginEmail(emailValue());msg.textContent='در حال ساخت حساب…';try{await authPersistenceReady;const cred=await auth.createUserWithEmailAndPassword(emailValue(),passEl.value);await cred.user.sendEmailVerification();await auth.signOut();msg.textContent='حساب ساخته شد و لینک تأیید ارسال شد. ایمیلت را باز کن و روی لینک تأیید بزن؛ سپس از همین‌جا وارد شو.';}catch(e){msg.textContent=authErrorMessage(e);}};
 $('#resetPassword').onclick=async()=>{const email=emailValue();if(!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)){msg.textContent='ابتدا ایمیلت را وارد کن.';emailEl.focus();return;}try{await auth.sendPasswordResetEmail(email);msg.textContent='لینک بازیابی رمز عبور ارسال شد.';}catch(e){msg.textContent=authErrorMessage(e);}};
 $('#resendVerification').onclick=async()=>{const email=emailValue();if(!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)||passEl.value.length<6){msg.textContent='ایمیل و رمز عبور حساب را وارد کن؛ سپس ورود را بزن تا لینک تأیید دوباره ارسال شود.';return;}try{const cred=await auth.signInWithEmailAndPassword(email,passEl.value);await cred.user.reload();if(cred.user.emailVerified){msg.textContent='این ایمیل قبلاً تأیید شده است.';return;}await cred.user.sendEmailVerification();await auth.signOut();msg.textContent='لینک تأیید دوباره ارسال شد.';}catch(e){msg.textContent=authErrorMessage(e);}};
 if($('#logoutBtn'))$('#logoutBtn').onclick=logout;
}
async function logout(){try{if(auth)await auth.signOut();}catch(e){console.error(e)}user=null;localStorage.removeItem('istanet_user');render();closeModal()}
const toman=n=>Number(n||0).toLocaleString((window.ISTANET_LOCALE?.()||'fa-IR'))+' تومان';
let livePlans=[];
const apiBase=()=>String(window.ISTANET_API_BASE||'').replace(/\/$/,'');
async function apiRequest(path,options={}){
 const base=apiBase(); if(!base) throw new Error('آدرس API هنوز تنظیم نشده است. پس از راه‌اندازی هاست، آدرس سرور در api-config.js قرار می‌گیرد.');
 const headers={...(options.headers||{})};
 if(auth?.currentUser){const token=await auth.currentUser.getIdToken();headers.Authorization='Bearer '+token;}
 let response;const isGet=!options.method||options.method==='GET';
 for(let i=0;;i++){try{response=await fetch(base+path,{...options,headers});break}catch(err){if(!isGet||i>=2)throw new Error('ارتباط با سرور برقرار نشد. اینترنت را بررسی کن و چند لحظه بعد دوباره تلاش کن (اگر سرور خواب بوده، تا یک دقیقه طول می‌کشد).');await new Promise(r=>setTimeout(r,2500*(i+1)))}}
 let data={};try{data=await response.json()}catch{}
 if(!response.ok)throw new Error(data.detail||data.message||'ارتباط با سرور انجام نشد.');
 return data;
}
function planBenefits(p){const b=Array.isArray(p.benefits)?p.benefits:[];return b.length?b:['مدت دسترسی: '+Number(p.days||0)+' روز','دانلود آثار دارای مجوز در دوره اشتراک','فعال‌سازی پس از تأیید پرداخت توسط مدیر'];}
async function plans(){
 if(!user){login();return}
 openModal('<span class="overline">ISTANET PLUS</span><h2>طرح اشتراک را انتخاب کن</h2><p>در حال دریافت طرح‌های فعال...</p>');
 try{
  livePlans=await apiRequest('/api/plans');
  if(!livePlans.length){$('#modalContent').innerHTML='<button class="close-btn" data-close="1">×</button><span class="overline">ISTANET PLUS</span><h2>فعلاً طرحی ثبت نشده</h2><p>مدیر می‌تواند پلن‌ها و قیمت‌ها را از ربات خصوصی ISTANET اضافه کند.</p>';$('#modalContent [data-close]').onclick=closeModal;return}
  $('#modalContent').innerHTML='<button class="close-btn" data-close="1">×</button><span class="overline">ISTANET PLUS</span><h2>طرح مناسب خودت را انتخاب کن</h2><p>مزایا و جزئیات هر طرح را بررسی کن.</p><div class="plan-grid">'+livePlans.map(p=>`<article class="plan"><span>ISTANET PLUS</span><h3>${esc(p.name)}</h3><strong>${toman(p.price)}</strong><small> · ${Number(p.days||0).toLocaleString((window.ISTANET_LOCALE?.()||'fa-IR'))} روز</small><ul class="plan-benefits">${planBenefits(p).map(x=>`<li>${esc(x)}</li>`).join('')}</ul><button class="primary-button" data-choose-plan="${esc(p.id)}">انتخاب و ادامه</button></article>`).join('')+'</div>';
  $('#modalContent [data-close]').onclick=closeModal;$('#modalContent').querySelectorAll('[data-choose-plan]').forEach(b=>b.onclick=()=>paymentStep(b.dataset.choosePlan));
 }catch(e){openModal('<span class="overline">ISTANET PLUS</span><h2>طرح‌های اشتراک</h2><p>'+esc(e.message)+'</p><p class="note">رابط خرید آماده است؛ برای دریافت قیمت‌ها و ارسال واقعی رسید، API باید روی هاست اجرا و آدرس آن تنظیم شود.</p>')}
}
async function paymentStep(planId){
 const p=livePlans.find(x=>String(x.id)===String(planId));if(!p)return;
 try{
  const cfg=await apiRequest('/api/payments/config').catch(()=>({online:false}));
  if(cfg.online){openModal('<span class="overline">مرحله پرداخت</span><h2>'+esc(p.name)+'</h2><p>مبلغ قابل پرداخت: <b>'+toman(p.price)+'</b></p><button class="primary-button" id="payOnline">پرداخت آنلاین امن</button><p class="note">پس از تأیید رسمی پرداخت، اشتراک خودکار فعال می‌شود.</p>');$('#payOnline').onclick=async()=>{try{const r=await apiRequest('/api/payments/zarinpal/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({plan_id:String(p.id)})});location.href=r.url}catch(e){alert(e.message)}};return}
  const settings=await apiRequest('/api/payment-settings');
  if(!settings.card_number||!settings.card_owner)throw new Error('اطلاعات کارت هنوز توسط مدیر در ربات ثبت نشده است.');
  openModal(`<span class="overline">مرحله پرداخت</span><h2>${esc(p.name)}</h2><p>مبلغ قابل پرداخت: <b>${toman(p.price)}</b></p><div class="payment-card"><small>شماره کارت</small><strong id="paymentCardNumber" dir="ltr">${esc(settings.card_number)}</strong><button class="glass-button" id="copyPaymentCard">کپی شماره کارت</button><small>نام صاحب کارت</small><b>${esc(settings.card_owner)}</b>${settings.payment_instructions?`<p>${esc(settings.payment_instructions)}</p>`:''}</div><label for="receiptFile">تصویر رسید پرداخت</label><input class="field" id="receiptFile" type="file" accept="image/jpeg,image/png,image/webp"><label for="transferReference">شماره پیگیری (اختیاری)</label><input class="field" id="transferReference" placeholder="شماره پیگیری تراکنش"><div class="receipt-preview" id="receiptPreview">هنوز تصویری انتخاب نشده است.</div><div class="modal-actions"><button class="primary-button" id="sendReceipt">ارسال رسید</button><button class="glass-button" id="backPlans">بازگشت</button></div><p class="note">پس از ارسال، رسید برای مدیر ISTANET فرستاده می‌شود. اشتراک فقط بعد از بررسی و تأیید مدیر فعال خواهد شد.</p>`);
  $('#copyPaymentCard').onclick=async()=>{try{if(navigator.clipboard?.writeText)await navigator.clipboard.writeText(settings.card_number);else{const t=document.createElement('textarea');t.value=settings.card_number;document.body.appendChild(t);t.select();if(!document.execCommand('copy'))throw new Error('copy failed');t.remove()}$('#copyPaymentCard').textContent='کپی شد ✓'}catch{$('#copyPaymentCard').textContent='کپی نشد؛ شماره را دستی انتخاب کن'}};
  const fileInput=$('#receiptFile');fileInput.onchange=()=>{const f=fileInput.files?.[0];$('#receiptPreview').textContent=f?f.name+' · '+Math.round(f.size/1024)+' KB':'هنوز تصویری انتخاب نشده است.'};
  $('#backPlans').onclick=plans;
  $('#sendReceipt').onclick=async()=>{const file=fileInput.files?.[0];if(!file){alert('ابتدا تصویر رسید را انتخاب کن.');return}if(!['image/jpeg','image/png','image/webp'].includes(file.type)){alert('فقط تصویر JPG، PNG یا WEBP قابل ارسال است.');return}if(file.size>19*1024*1024){alert('حجم تصویر باید حداکثر ۱۹ مگابایت باشد.');return}const btn=$('#sendReceipt');btn.disabled=true;btn.textContent='در حال ارسال...';try{const fd=new FormData();fd.append('plan_id',String(p.id));fd.append('transfer_reference',$('#transferReference').value.trim());fd.append('receipt',file,file.name);const result=await apiRequest('/api/receipts',{method:'POST',body:fd});openModal('<span class="overline">ISTANET PLUS</span><h2>رسید ارسال شد ✓</h2><p>'+esc(result.message||'رسید ثبت شد.')+' پس از بررسی و تأیید مدیر، اشتراک فعال می‌شود.</p><p class="note">کد پیگیری: '+esc(result.receipt_id||'ثبت شد')+'</p>'+(result.telegram_sent===false?'<p class="note">ارسال تصویر به مدیر ناموفق بود؛ لطفاً رسید را دوباره ارسال کن.</p>':'')+'')}catch(e){btn.disabled=false;btn.textContent='ارسال رسید';alert(e.message)}};
 }catch(e){openModal('<span class="overline">پرداخت اشتراک</span><h2>اطلاعات پرداخت در دسترس نیست</h2><p>'+esc(e.message)+'</p>')}
}
async function syncSubscription(){if(!auth?.currentUser||!apiBase())return;try{const d=await apiRequest('/api/me');const s=d.subscription||{};if(d.language&&window.ISTANET_LANGS?.[d.language]&&d.language!==window.ISTANET_LANG)setLanguage(d.language,false);user={...user,premium:!!s.active,planName:s.plan_name||null,activatedAt:s.activated_at||null,expiresAt:s.expires_at||null};persistUser()}catch(e){console.warn('Subscription sync:',e.message)}}
async function syncCatalog(){try{const rows=await apiRequest('/api/catalog');if(!Array.isArray(rows)||!rows.length)return;titles=rows.map(x=>({id:String(x.id),title:x.title||'بدون عنوان',en:x.en||'',type:x.type==='series'?'series':'movie',year:x.year||'',genre:x.genre||'',rating:x.rating||'',desc:x.description||x.desc||'',art:x.poster||x.art||'',videoUrl:x.video||x.videoUrl||'',episodes:Array.isArray(x.episodes)?x.episodes:[],downloadable:!!(x.video||x.videoUrl),qualitySources:x.qualitySources||{},translations:x.translations||{},quality:x.quality||'',skipStart:x.skip_start??null,skipEnd:x.skip_end??null,symbol:'✦',glow:'#642535'}));render()}catch(e){console.warn('Catalog sync:',e.message)}}
async function profile(){if(!user){login();return}document.querySelector('.account-page')?.remove();const page=document.createElement('section');page.className='account-page';const saved=titles.filter(t=>(user.saved||[]).includes(t.id));page.innerHTML=`<header class="account-head"><button id="accountBack" class="watch-back">← بازگشت به ISTANET</button><img src="assets/logo.svg" alt="ISTANET"><span>MY ISTANET</span></header><div class="account-shell"><aside class="account-side"><div class="account-avatar">${esc(user.email.slice(0,1).toUpperCase())}</div><b>${esc(user.email.split('@')[0])}</b><small>${esc(user.email)}</small><nav><button class="selected" data-tab="overview">◈ نمای کلی</button><button data-tab="saved">♡ فهرست من</button><button data-tab="history">◷ تاریخچه تماشا</button><button data-tab="downloads">⇩ دانلودها</button><button data-tab="membership">✦ اشتراک من</button><button data-tab="orders">🧾 تاریخچه خرید</button><button data-tab="support">🛟 پشتیبانی</button><button data-tab="settings">⚙ تنظیمات حساب</button></nav><button class="logout-link" id="accountLogout">خروج از حساب</button></aside><div class="account-content" id="accountContent"><div class="account-welcome"><span class="overline">YOUR ENTERTAINMENT SPACE</span><h1>خوش آمدی، <em>${esc(user.email.split('@')[0])}</em></h1><p>همه چیز درباره تجربه تماشای تو، اینجا جمع شده است.</p></div><div class="account-stats"><div><small>وضعیت حساب</small><b>${user.premium?'ISTANET PLUS':'رایگان'}</b></div><div><small>عضویت از</small><b>${fmtDate(user.joinedAt)}</b></div><div><small>فهرست من</small><b>${(user.saved||[]).length} عنوان</b></div></div><section class="account-panel"><h2>اشتراک و مزایا</h2><p>${user.premium?'اشتراک '+esc(user.planName||'پلاس')+' فعال است.':'با فعال‌سازی پلاس، دانلود آثار مجاز در دسترس قرار می‌گیرد.'}</p><button class="primary-button" id="accountManage">${user.premium?'مشاهده جزئیات اشتراک':'مشاهده طرح‌های اشتراک'}</button></section><section class="account-panel"><h2>ادامه کشف داستان‌ها</h2><p>کتابخانه ISTANET منتظر انتخاب بعدی توست.</p><button class="glass-button" id="accountExplore">رفتن به صفحه خانه ←</button></section></div></div>`;document.body.appendChild(page);page.querySelector('#accountBack').onclick=()=>page.remove();page.querySelector('#accountLogout').onclick=()=>{page.remove();logout()};page.querySelector('#accountManage').onclick=()=>{page.remove();user.premium?openModal(`<h2>اشتراک ${esc(user.planName||'پلاس')}</h2><p>وضعیت: فعال · تاریخ فعال‌سازی: ${fmtDate(user.activatedAt)}</p><p>پایان اشتراک: ${fmtDate(user.expiresAt)}</p>`):plans()};page.querySelector('#accountExplore').onclick=()=>page.remove();page.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>{page.querySelectorAll('[data-tab]').forEach(x=>x.classList.toggle('selected',x===b));const box=page.querySelector('#accountContent');const tab=b.dataset.tab;const heading={overview:'نمای کلی حساب',saved:'فهرست من',history:'تاریخچه تماشا',downloads:'دانلودهای من',membership:'اشتراک من',settings:'تنظیمات حساب',orders:'تاریخچه خرید',support:'پشتیبانی'}[tab];let body='';if(tab==='saved')body=`<div class="account-panel"><h2>عناوین ذخیره‌شده</h2><div class="account-title-list">${saved.length?saved.map(t=>`<button data-open-title="${t.id}">${esc(t.title)} <span>مشاهده ←</span></button>`).join(''):'هنوز عنوانی به فهرستت اضافه نکرده‌ای.'}</div></div>`;else if(tab==='orders'||tab==='support')body='<div class="account-panel" id="asyncTab"><p>در حال بارگذاری...</p></div>';else if(tab==='history')body='<div class="account-panel"><h2>تاریخچه تماشا</h2><p>تاریخچه تماشا در این نسخه ذخیره نمی‌شود.</p></div>';else if(tab==='downloads')body=`<div class="account-panel"><h2>دانلودها</h2><p>${user.premium?'اشتراک فعال است؛ فایل‌های دانلودی به سیاست انتشار هر عنوان بستگی دارد.':'برای استفاده از قابلیت دانلود، اشتراک لازم است.'}</p><button class="primary-button" id="downloadPlan">${user.premium?'مشاهده کتابخانه':'مشاهده اشتراک‌ها'}</button></div>`;else if(tab==='membership')body=`<div class="account-panel"><h2>${user.premium?'ISTANET PLUS':'حساب رایگان'}</h2><p>طرح: ${esc(user.planName||'بدون اشتراک')} · تاریخ شروع: ${fmtDate(user.activatedAt)} · تاریخ پایان: ${fmtDate(user.expiresAt)}</p><button class="primary-button" id="managePlan">مدیریت اشتراک</button></div>`;else if(tab==='settings')body=`<div class="account-panel"><h2>اطلاعات حساب</h2><label>ایمیل ثبت‌شده</label><input class="field" value="${esc(user.email)}" disabled><label for="langSelect">زبان</label><select class="field" id="langSelect">${Object.entries(window.ISTANET_LANGS).map(([k,v])=>`<option value="${k}" ${k===window.ISTANET_LANG?'selected':''}>${v}</option>`).join('')}</select><p class="note">زبان انتخابی در حساب تو ذخیره می‌شود.</p><button class="glass-button" id="settingsLogout">خروج از حساب</button></div>`;else body=`<div class="account-stats"><div><small>وضعیت حساب</small><b>${user.premium?'ISTANET PLUS':'رایگان'}</b></div><div><small>عضویت از</small><b>${fmtDate(user.joinedAt)}</b></div><div><small>فهرست من</small><b>${(user.saved||[]).length} عنوان</b></div></div><div class="account-panel"><h2>اشتراک و مزایا</h2><p>${user.premium?'اشتراک پلاس فعال است.':'برای دانلود عناوین دارای مجوز، اشتراک را بررسی کن.'}</p><button class="primary-button" id="accountManage2">مدیریت اشتراک</button></div>`;box.innerHTML=`<div class="account-welcome"><span class="overline">MY ISTANET</span><h1>${heading}</h1></div>${body}`;if(tab==='orders')loadOrders(box.querySelector('#asyncTab'));if(tab==='support')loadSupportTab(box.querySelector('#asyncTab'),page);box.querySelector('#langSelect')?.addEventListener('change',e=>setLanguage(e.target.value,true));box.querySelectorAll('[data-open-title]').forEach(x=>x.onclick=()=>{page.remove();detail(x.dataset.openTitle)});box.querySelector('#downloadPlan')?.addEventListener('click',()=>{page.remove();plans()});box.querySelector('#managePlan')?.addEventListener('click',()=>{page.remove();plans()});box.querySelector('#accountManage2')?.addEventListener('click',()=>{page.remove();plans()});box.querySelector('#settingsLogout')?.addEventListener('click',()=>{page.remove();logout()})})}
function showAll(filter='all'){currentFilter=filter;$('#allTitle').textContent=filter==='movie'?'همه فیلم‌ها':filter==='series'?'همه سریال‌ها':filter==='all'?'همه آثار':`ژانر ${filter}`;$('#all').classList.remove('hidden');render();$('#all').scrollIntoView({behavior:'smooth'})}
$('#searchToggle').onclick=()=>{$('#searchBar').classList.toggle('hidden');if(!$('#searchBar').classList.contains('hidden'))$('#searchInput').focus()};$('#mobileSearch').onclick=()=>{$('#searchBar').classList.toggle('hidden');$('#searchInput').focus()};$('#clearSearch').onclick=()=>{$('#searchInput').value='';$('#all').classList.add('hidden');render()};$('#searchInput').oninput=e=>{const q=e.target.value.trim().toLowerCase();$('#all').classList.remove('hidden');$('#allTitle').textContent='نتایج جست‌وجو';$('#allGrid').innerHTML=titles.filter(t=>(t.title+' '+t.en+' '+t.genre).toLowerCase().includes(q)).map(card).join('');document.querySelectorAll('#allGrid .poster-card').forEach(c=>c.onclick=()=>detail(c.dataset.id))};$('#profileBtn').onclick=profile;$('#mobileProfile').onclick=profile;$('#plansBtn').onclick=()=>plans();$('#navPlans').onclick=e=>{e.preventDefault();plans()};$('#heroPlay').onclick=()=>detail(titles[0]?.id);$('#heroInfo').onclick=()=>detail(titles[0]?.id);$('#discoverBtn').onclick=()=>showAll('all');$('#backHome').onclick=()=>$('#all').classList.add('hidden');document.querySelectorAll('.see-all[data-filter]').forEach(a=>a.onclick=()=>showAll(a.dataset.filter));$('#categoryGrid').onclick=e=>{const b=e.target.closest('button[data-genre]');if(b)showAll(b.dataset.genre)};document.addEventListener('click',e=>{const b=e.target.closest('[data-save]');if(b){e.preventDefault();e.stopPropagation();toggleSaved(b.dataset.save);b.textContent=isSaved(b.dataset.save)?'✓':'＋';}},true);$('#menuBtn').onclick=()=>openModal(`<span class="overline">ISTANET MENU</span><h2>منوی اصلی</h2><div class="admin-list"><div class="admin-item"><a href="#home" data-close="1">خانه</a></div><div class="admin-item"><a href="#movies" data-close="1">فیلم‌ها</a></div><div class="admin-item"><a href="#series" data-close="1">سریال‌ها</a></div><div class="admin-item"><button class="see-all" id="menuPlans">اشتراک‌ها</button></div><div class="admin-item"><button class="see-all" id="menuSupport">پشتیبانی</button></div></div>`);$('#modalContent').addEventListener('click',e=>{if(e.target.id==='menuPlans')plans();if(e.target.id==='menuAdmin')admin()});$('#modal').addEventListener('click',e=>{if(e.target.dataset.close==='1')closeModal()});if(firebaseReady&&auth){auth.onAuthStateChanged(async fbUser=>{if(fbUser){try{await fbUser.reload();}catch(e){}if(fbUser.emailVerified){const old=JSON.parse(localStorage.getItem('istanet_user')||'null');const keep=old&&old.email===fbUser.email?old:{};user={email:fbUser.email,premium:false,plan:null,planName:null,joinedAt:keep.joinedAt||new Date().toISOString(),saved:(keep.saved||[]).map(String)};await syncSubscription();persistUser();}else{user=null;localStorage.removeItem('istanet_user');}}else{user=null;localStorage.removeItem('istanet_user');}render();});}else{user=null;localStorage.removeItem('istanet_user');render();}syncCatalog();window.setInterval(()=>{if(auth?.currentUser)syncSubscription()},30000);if('serviceWorker'in navigator&&/^https?:$/.test(location.protocol))window.addEventListener('load',()=>navigator.serviceWorker.register('./sw.js').catch(()=>{}));

/* ---------- Support / tickets ---------- */
const TK_ST={open:'باز',closed:'بسته'};const fmtT=d=>d?new Date(d).toLocaleString((window.ISTANET_LOCALE?.()||'fa-IR')):'';
let supTimer=null;
function supStop(){if(supTimer){clearInterval(supTimer);supTimer=null}}
async function support(ctx){
 if(!user){login();return}
 supStop();
 openModal('<span class="overline">SUPPORT</span><h2>پشتیبانی ISTANET</h2><div id="supBody"><p>در حال بارگذاری...</p></div>');
 supList(ctx);
}
async function supList(ctx){
 supStop();const box=$('#supBody');if(!box)return;
 try{
  const rows=await apiRequest('/api/tickets');
  box.innerHTML='<button class="primary-button" id="supNew">＋ ارسال پیام جدید</button><div class="ticket-list">'+(rows.length?rows.map(r=>'<button class="ticket-row" data-tk="'+esc(r.id)+'"><b>'+esc(r.subject||r.id)+'</b><small>'+esc(r.id)+' · '+(TK_ST[r.status]||r.status)+' · '+fmtT(r.updated_at)+'</small>'+(r.unread?'<i class="ticket-new">پیام جدید</i>':'')+'</button>').join(''):'<p class="note">هنوز تیکتی ثبت نکرده‌ای.</p>')+'</div>';
  $('#supNew').onclick=()=>supNew(ctx);box.querySelectorAll('[data-tk]').forEach(b=>b.onclick=()=>supOpen(b.dataset.tk));
  if(ctx)supNew(ctx);
 }catch(e){box.innerHTML='<p>'+esc(e.message)+'</p>'}
}
function supNew(ctx){
 const box=$('#supBody');
 box.innerHTML='<label for="supText">پیام شما</label><textarea class="field" id="supText" rows="5" maxlength="2000" placeholder="مشکل یا سؤال خود را بنویس...">'+(ctx?'مشکل در دریافت فایل دانلود':'')+'</textarea><div class="modal-actions"><button class="primary-button" id="supSend">ارسال</button><button class="glass-button" id="supBack">بازگشت</button></div><p class="note">پیام برای مدیر ارسال می‌شود و پاسخ همین‌جا نمایش داده می‌شود.</p>';
 $('#supBack').onclick=()=>supList();
 $('#supSend').onclick=async()=>{const text=$('#supText').value.trim();if(text.length<2){alert('پیام را کامل‌تر بنویس.');return}const b=$('#supSend');b.disabled=true;b.textContent='در حال ارسال...';try{const r=await apiRequest('/api/tickets',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:text,download:ctx||null})});supOpen(r.ticket_id)}catch(e){b.disabled=false;b.textContent='ارسال';alert(e.message)}};
}
async function supOpen(id){
 supStop();const box=$('#supBody');if(!box)return;
 const paint=async(first)=>{
  try{
   const t=await apiRequest('/api/tickets/'+encodeURIComponent(id));
   const el=$('#supThread');const draft=$('#supReply')?.value||'';
   box.innerHTML='<div class="ticket-head"><b>'+esc(t.id)+'</b><span class="ticket-state '+t.status+'">'+(TK_ST[t.status]||t.status)+'</span><button class="see-all" id="supBackList">← فهرست</button></div><div class="ticket-thread" id="supThread">'+t.messages.map(m=>'<div class="tmsg '+m.from+'"><small>'+({user:'شما',admin:'پشتیبانی',system:'سیستم'}[m.from]||'')+' · '+fmtT(m.ts)+'</small><p>'+esc(m.text).replace(/(https:\/\/t\.me\/[A-Za-z0-9_?=&-]+)/g,'<a href="$1" target="_blank" rel="noopener noreferrer">$1</a>')+'</p></div>').join('')+'</div>'+(t.status==='open'?'<textarea class="field" id="supReply" rows="3" maxlength="2000" placeholder="پاسخ شما...">'+esc(draft)+'</textarea><button class="primary-button" id="supReplyBtn">ارسال پاسخ</button>':'<p class="note">این تیکت بسته شده است. برای موضوع جدید، پیام تازه بفرست.</p>');
   $('#supBackList').onclick=()=>supList();const th=$('#supThread');th.scrollTop=th.scrollHeight;
   $('#supReplyBtn')&&($('#supReplyBtn').onclick=async()=>{const text=$('#supReply').value.trim();if(text.length<2)return;const b=$('#supReplyBtn');b.disabled=true;try{await apiRequest('/api/tickets',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:text,ticket_id:id})});$('#supReply').value='';paint()}catch(e){b.disabled=false;alert(e.message)}});
  }catch(e){box.innerHTML='<p>'+esc(e.message)+'</p>';supStop()}
 };
 await paint(true);
 supTimer=setInterval(()=>{if(!document.getElementById('supThread')||$('#modal').classList.contains('hidden'))return supStop();if(document.activeElement?.id==='supReply'&&$('#supReply').value)return;paint()},12000);
}
document.addEventListener('click',e=>{
 if(e.target.id==='menuSupport'||e.target.id==='footSupport'){e.preventDefault();support()}
});

/* ---------- Professional search ---------- */
const nrm=x=>String(x??'').normalize('NFKD').replace(/[ً-ٰٟـ‌‍]/g,'').replace(/[يى]/g,'ی').replace(/ك/g,'ک').replace(/[أإآٱ]/g,'ا').replace(/ة/g,'ه').replace(/[۰-۹]/g,d=>'۰۱۲۳۴۵۶۷۸۹'.indexOf(d)).replace(/[٠-٩]/g,d=>'٠١٢٣٤٥٦٧٨٩'.indexOf(d)).replace(/[̀-ͯ]/g,'').toLowerCase().trim();
function titleNames(t){const tr=t.translations||{};return [t.title,t.en,...Object.values(tr).map(v=>v&&v.title)].filter(Boolean).map(nrm)}
function scoreTitle(t,q){let best=0;for(const name of titleNames(t)){let sc=0;if(name===q)sc=100;else if(name.startsWith(q))sc=80;else if(name.split(/\s+/).some(w=>w.startsWith(q)))sc=60;else if(name.includes(q))sc=40;best=Math.max(best,sc)}if(!best&&nrm(t.genre).includes(q))best=10;return best}
let searchOpen=false,prevView=null;
function searchResults(q){const qq=nrm(q);return titles.map(t=>({t,s:scoreTitle(t,qq)})).filter(x=>x.s>0).sort((a,b)=>b.s-a.s||String(a.t.title).localeCompare(String(b.t.title),'fa')).map(x=>x.t)}
function runSearch(){
 const q=$('#searchInput').value;if(!nrm(q)){if(!$('#all').classList.contains('hidden')&&searchOpen){$('#allTitle').textContent=ISTANET_TR('نتایج جست‌وجو');$('#allGrid').innerHTML=''}return}
 const r=searchResults(q),movies=r.filter(t=>t.type==='movie'),series=r.filter(t=>t.type==='series');
 $('#all').classList.remove('hidden');$('#allTitle').textContent=ISTANET_TR('نتایج جست‌وجو')+' ('+r.length+')';
 $('#allGrid').innerHTML=r.length?(movies.length?'<h3 class="search-group">'+ISTANET_TR('فیلم‌ها')+' · '+movies.length+'</h3><div class="search-sub">'+movies.map(card).join('')+'</div>':'')+(series.length?'<h3 class="search-group">'+ISTANET_TR('سریال‌ها')+' · '+series.length+'</h3><div class="search-sub">'+series.map(card).join('')+'</div>':''):'<p class="note">'+ISTANET_TR('نتیجه‌ای پیدا نشد.')+'</p>';
 document.querySelectorAll('#allGrid .poster-card').forEach(c=>c.onclick=()=>detail(c.dataset.id));
}
function openSearch(){
 if(!searchOpen){prevView={y:scrollY,all:!$('#all').classList.contains('hidden'),filter:currentFilter};searchOpen=true}
 $('#searchBar').classList.remove('hidden');$('#searchInput').focus();$('#searchInput').select();$('#all').scrollIntoView({behavior:'smooth',block:'start'})
}
function closeSearch(){
 $('#searchInput').value='';$('#searchBar').classList.add('hidden');searchOpen=false;
 if(prevView){currentFilter=prevView.filter;if(!prevView.all)$('#all').classList.add('hidden');render();scrollTo({top:prevView.y,behavior:'smooth'});prevView=null}else{$('#all').classList.add('hidden');render()}
}
const _render=render;render=function(){_render();if(searchOpen&&nrm($('#searchInput').value))runSearch()};
$('#searchToggle').onclick=()=>searchOpen?closeSearch():openSearch();$('#mobileSearch').onclick=()=>searchOpen?closeSearch():openSearch();
$('#clearSearch').onclick=closeSearch;$('#searchGo').onclick=runSearch;
$('#searchInput').oninput=runSearch;$('#searchInput').onkeydown=e=>{if(e.key==='Enter')runSearch();if(e.key==='Escape')closeSearch()};

/* ---------- Language ---------- */
async function setLanguage(l,save){
 ISTANET_SET_LANG(l);render();
 if(save&&auth?.currentUser){try{await apiRequest('/api/me/language',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({language:l})})}catch(e){console.warn('language save',e.message)}}
}
function langPicker(){return '<label for="menuLang">'+ISTANET_TR('زبان')+'</label><select class="field" id="menuLang">'+Object.entries(ISTANET_LANGS).map(([k,v])=>'<option value="'+k+'"'+(k===ISTANET_LANG?' selected':'')+'>'+v+'</option>').join('')+'</select>'}
document.addEventListener('change',e=>{if(e.target.id==='menuLang')setLanguage(e.target.value,true)});
{const _mb=$('#menuBtn').onclick;$('#menuBtn').onclick=()=>{_mb();$('#modalContent').insertAdjacentHTML('beforeend','<div class="menu-lang">'+langPicker()+'</div>')}}
if(auth){auth.onAuthStateChanged(async u=>{if(u&&u.emailVerified){try{const d=await apiRequest('/api/me');if(d.language&&ISTANET_LANGS[d.language]&&d.language!==ISTANET_LANG){ISTANET_SET_LANG(d.language);render()}}catch{}}})}

/* ---------- Profile: orders & support tabs ---------- */
async function loadOrders(box){
 try{const rows=await apiRequest('/api/orders');const st={approved:'تأیید شده',pending:'در انتظار بررسی',rejected:'رد شده',failed:'رد شده'};
  box.innerHTML='<h2>'+ISTANET_TR('تاریخچه خرید')+'</h2>'+(rows.length?'<div class="ticket-list">'+rows.map(r=>'<div class="ticket-row"><b>'+esc(r.plan_name||'—')+' · '+toman(r.amount)+'</b><small>'+ISTANET_TR(st[r.status]||r.status||'')+' · '+fmtT(r.created_at)+'</small></div>').join('')+'</div>':'<p class="note">'+ISTANET_TR('هنوز خریدی ثبت نشده است.')+'</p>')}
 catch(e){box.innerHTML='<p>'+esc(e.message)+'</p>'}
}
async function loadSupportTab(box,page){
 try{const rows=await apiRequest('/api/tickets');
  box.innerHTML='<h2>'+ISTANET_TR('پشتیبانی')+'</h2><div class="ticket-list">'+(rows.length?rows.map(r=>'<div class="ticket-row"><b>'+esc(r.subject||r.id)+'</b><small>'+esc(r.id)+' · '+ISTANET_TR(TK_ST[r.status]||r.status)+' · '+fmtT(r.updated_at)+'</small>'+(r.unread?'<i class="ticket-new">'+ISTANET_TR('پیام جدید')+'</i>':'')+'</div>').join(''):'<p class="note">'+ISTANET_TR('هنوز تیکتی ثبت نکرده‌ای.')+'</p>')+'</div><button class="primary-button" id="supOpenBtn">'+ISTANET_TR('پشتیبانی ISTANET')+'</button>';
  box.querySelector('#supOpenBtn').onclick=()=>{page.remove();support()}}
 catch(e){box.innerHTML='<p>'+esc(e.message)+'</p>'}
}
{const p=new URLSearchParams(location.search).get('pay');if(p){history.replaceState(null,'',location.pathname);setTimeout(()=>openModal(p==='ok'?'<h2>✓ '+ISTANET_TR('پرداخت تأیید شد')+'</h2><p>'+ISTANET_TR('اشتراک شما فعال شد.')+'</p>':'<h2>'+ISTANET_TR('پرداخت ناموفق بود')+'</h2><p>'+ISTANET_TR('مبلغی کسر شده باشد، طبق قوانین درگاه بازگردانده می‌شود.')+'</p>'),600)}}
