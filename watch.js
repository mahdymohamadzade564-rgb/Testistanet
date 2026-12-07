/* ISTANET watch experience: season/episode/quality picker, auto-landscape, resume, skip-ad, next-episode card. */
(function(){
const $=s=>document.querySelector(s);
const E=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const QS=['144p','240p','360p','480p','720p','1080p'];
const T=s=>window.ISTANET_TR?ISTANET_TR(s):s;
const uid=()=>{try{return (typeof auth!=='undefined'&&auth&&auth.currentUser&&auth.currentUser.uid)||'guest'}catch{return 'guest'}};
const lsGet=k=>{try{return JSON.parse(localStorage.getItem(k)||'null')}catch{return null}};
const lsSet=(k,v)=>{try{localStorage.setItem(k,JSON.stringify(v))}catch{}};
const lsDel=k=>{try{localStorage.removeItem(k)}catch{}};
const fmt=n=>{if(!Number.isFinite(n))return'00:00';n=Math.max(0,Math.floor(n));const h=Math.floor(n/3600),m=Math.floor(n%3600/60),s=n%60;return(h?h+':'+String(m).padStart(2,'0'):String(m).padStart(2,'0'))+':'+String(s).padStart(2,'0')};
const EMBED=/(^|\.)(aparat\.com|youtube\.com|youtube-nocookie\.com|youtu\.be|vimeo\.com|dailymotion\.com|dai\.ly|streamable\.com|tiktok\.com|instagram\.com|facebook\.com|twitch\.tv)$/i;
const isEmbed=u=>{try{return EMBED.test(new URL(u).hostname)}catch{return false}};

/* ---- data helpers ---- */
const eps=t=>Array.isArray(t.episodes)?t.episodes:[];
const seasonOf=e=>+e.season||1;
const seasons=t=>[...new Set(eps(t).map(seasonOf))].sort((a,b)=>a-b);
const inSeason=(t,s)=>eps(t).map((e,i)=>({e,i})).filter(x=>seasonOf(x.e)===s);
const numberOf=(t,i)=>{const e=eps(t)[i];if(e&&e.number)return e.number;return inSeason(t,seasonOf(e)).findIndex(x=>x.i===i)+1};
const nodeOf=(t,i)=>i==null?t:eps(t)[i];
const urlOf=n=>n.videoUrl||n.video||'';
const srcMap=n=>{const m={};const q=n.qualitySources||{};QS.forEach(k=>{const u=q[k]||q[k.replace('p','')];if(u)m[k]=u});return m};
const qualitiesOf=n=>Object.keys(srcMap(n));
const srcFor=(n,q)=>{const m=srcMap(n);if(q&&q!=='auto'&&m[q])return m[q];return urlOf(n)||m['720p']||m['480p']||Object.values(m)[0]||''};
const bestDefault='auto';
const skipOf=n=>{const a=n.skip_start??n.skipStart,b=n.skip_end??n.skipEnd;return(Number.isFinite(+a)&&Number.isFinite(+b)&&a!==null&&b!==null&&+b>+a)?[+a,+b]:null};
const posKey=(t,i)=>`istanet_pos:${uid()}:${t.id}:${i==null?'m':i}`;
const lastKey=t=>`istanet_last:${uid()}:${t.id}`;
const label=(t,i)=>i==null?'':`${T('فصل')} ${seasonOf(eps(t)[i])} · ${T('قسمت')} ${numberOf(t,i)}`;

/* ---- setup modals ---- */
function qOptions(n,withAuto=true){return (withAuto?`<option value="auto">${T('خودکار (پیش‌فرض)')}</option>`:'')+qualitiesOf(n).map(q=>`<option value="${q}">${q}</option>`).join('')}
function pickerHtml(t,mode){
 const sn=seasons(t);const has=sn.length>0;
 return `${has?`<label>${T('فصل')}<select class="field" id="pkSeason">${sn.map(s=>`<option value="${s}">${T('فصل')} ${s}</option>`).join('')}</select></label><label>${T('قسمت')}<select class="field" id="pkEp"></select></label>`:''}${mode==='watch'?`<label>${T('کیفیت')}<select class="field" id="pkQ"></select></label>`:''}`;
}
function wirePicker(t,mode,initial){
 const sS=$('#pkSeason'),sE=$('#pkEp'),sQ=$('#pkQ');
 const fillEp=()=>{if(!sS)return;const s=+sS.value;sE.innerHTML=inSeason(t,s).map(x=>`<option value="${x.i}">${T('قسمت')} ${numberOf(t,x.i)}${x.e.title&&!/^\s*(قسمت|episode)/i.test(x.e.title)?' · '+E(x.e.title):''}</option>`).join('');fillQ()};
 const fillQ=()=>{if(!sQ)return;const n=nodeOf(t,sE?+sE.value:null);sQ.innerHTML=qOptions(n)};
 if(sS){sS.onchange=fillEp;if(sE)sE.onchange=fillQ;if(initial!=null){sS.value=String(seasonOf(eps(t)[initial]));fillEp();sE.value=String(initial);fillQ()}else fillEp()}else fillQ();
 return ()=>({episode:sE&&sE.value!==''?+sE.value:null,quality:sQ?sQ.value:'auto'});
}
window.openWatchSetup=function(t){
 const hasEps=eps(t).length>0;
 const last=hasEps?lsGet(lastKey(t)):null;
 const initial=hasEps?(last&&eps(t)[last.episode]?last.episode:inSeason(t,seasons(t)[0])[0].i):null;
 if(!hasEps&&!srcFor(t,'auto')){return window.player?player(t):0}
 openModal(`<button class="close-btn" data-close="1">×</button><span class="overline">ISTANET PLAYER</span><h2>${E(t.title)}</h2><p class="note">${T('فصل، قسمت و کیفیت را انتخاب کن؛ با زدن «شروع» پخش‌کننده خودکار تمام‌صفحه و افقی می‌شود.')}</p><div class="pick-grid">${pickerHtml(t,'watch')}</div><div id="pkResume" class="resume-note"></div><button class="primary-button wp-start" id="pkStart">▶ ${T('شروع تماشا')}</button>`);
 $('#modalContent [data-close]')&&($('#modalContent [data-close]').onclick=closeModal);
 const get=wirePicker(t,'watch',initial);
 const showResume=()=>{const c=get();const p=lsGet(posKey(t,c.episode));$('#pkResume').textContent=p&&p.t>5?`${T('ادامه از')} ${fmt(p.t)}`:''};
 ['pkSeason','pkEp'].forEach(id=>$('#'+id)&&($('#'+id).addEventListener('change',showResume)));showResume();
 $('#pkStart').onclick=()=>{const c=get();startWatch(t,c)};   // synchronous: keeps the user gesture for fullscreen
};
window.openDownloadSetup=function(t){
 if(!eps(t).length)return download(t);
 openModal(`<button class="close-btn" data-close="1">×</button><span class="overline">DOWNLOAD</span><h2>${E(t.title)}</h2><p class="note">${T('فصل و قسمت را انتخاب کن؛ در مرحله بعد کیفیت را انتخاب می‌کنی.')}</p><div class="pick-grid">${pickerHtml(t,'download')}</div><button class="primary-button" id="pkNext">${T('ادامه و انتخاب کیفیت')}</button>`);
 $('#modalContent [data-close]')&&($('#modalContent [data-close]').onclick=closeModal);
 const get=wirePicker(t,'download',null);
 $('#pkNext').onclick=()=>{const c=get();download(t,c.episode)};
};

/* ---- the player ---- */
let cleanup=null;
window.startWatch=function(t,opt){
 opt=opt||{};let cur=opt.episode==null?null:+opt.episode;let q=opt.quality||'auto';
 const first=nodeOf(t,cur);const firstSrc=srcFor(first,q);
 if(!firstSrc){return window.player?player(t):0}
 if(isEmbed(firstSrc)&&window.player){closeModal();return player({...t,title:first.title||t.title,videoUrl:firstSrc,qualitySources:first.qualitySources||{},art:first.poster||first.art||t.art})}
 if(cleanup)cleanup();
 document.querySelector('.watch-page')?.remove();
 const wp=document.createElement('section');wp.className='wp';wp.setAttribute('dir','rtl');
 wp.innerHTML=`<video playsinline webkit-playsinline preload="auto" poster="${E(t.art||'')}"></video>
 <div class="wp-shade"></div>
 <div class="wp-top"><button class="wp-ic" id="wpBack" aria-label="${T('بازگشت')}">→</button><div class="wp-title"><b id="wpT"></b><small id="wpS"></small></div><span class="wp-brand">ISTANET</span></div>
 <button class="wp-big" id="wpBig" aria-label="play">▶</button>
 <div class="wp-spin hidden" id="wpSpin"></div>
 <div class="wp-toast" id="wpToast"></div>
 <button class="wp-chip wp-restart hidden" id="wpRestart">↺ ${T('تماشا از اول')}</button>
 <button class="wp-chip wp-skip hidden" id="wpSkip">${T('ردکردن تبلیغ')} ⏭</button>
 <div class="wp-next hidden" id="wpNext"><button class="wp-next-x" id="wpNextX" aria-label="x">×</button><button class="wp-next-go" id="wpNextGo"><img id="wpNextImg" alt=""><span><small>${T('دیدن قسمت بعد')}</small><b id="wpNextT"></b></span></button></div>
 <div class="wp-bar" id="wpBar"><div class="wp-seekrow"><span id="wpCur">00:00</span><input id="wpSeek" type="range" min="0" max="1000" value="0" step="1"><span id="wpDur">00:00</span></div>
 <div class="wp-row"><button class="wp-ic" id="wpPlay" aria-label="play">▶</button><button class="wp-ic" id="wpBk">↶<small>10</small></button><button class="wp-ic" id="wpFw"><small>10</small>↷</button><button class="wp-ic" id="wpMute" aria-label="mute">🔊</button><span class="wp-sp"></span>
 <label class="wp-sel">${T('سرعت')}<select id="wpSpeed"><option value="0.5">0.5×</option><option value="0.75">0.75×</option><option value="1" selected>1×</option><option value="1.25">1.25×</option><option value="1.5">1.5×</option><option value="2">2×</option></select></label>
 <label class="wp-sel">${T('کیفیت')}<select id="wpQ"></select></label>
 <button class="wp-ic" id="wpFs" aria-label="fullscreen">⛶</button></div></div>`;
 document.body.appendChild(wp);document.body.classList.add('wp-open');closeModal();
 const v=wp.querySelector('video'),g=id=>wp.querySelector('#'+id);
 let hls=null,hideTimer,saveTimer,nextDismissed=false,resumedFrom=0,lastSaved=0,rotated=false,destroyed=false;
 /* fullscreen + landscape: no manual button / manual rotation needed */
 const fsEl=()=>document.fullscreenElement||document.webkitFullscreenElement;
 async function goLandscape(){
  try{const f=wp.requestFullscreen||wp.webkitRequestFullscreen;if(f)await f.call(wp,{navigationUI:'hide'})}catch{}
  let locked=false;try{await screen.orientation.lock('landscape');locked=true}catch{}
  applyRotation(locked);
 }
 function applyRotation(locked){rotated=!locked&&window.innerHeight>window.innerWidth&&/Mobi|Android|iPhone|iPad/i.test(navigator.userAgent);wp.classList.toggle('wp-rotated',rotated)}
 const onResize=()=>{if(rotated||window.innerHeight>window.innerWidth||wp.classList.contains('wp-rotated')){const portrait=window.innerHeight>window.innerWidth;const lockedLandscape=screen.orientation&&/landscape/.test(screen.orientation.type||'');wp.classList.toggle('wp-rotated',portrait&&!lockedLandscape&&/Mobi|Android|iPhone|iPad/i.test(navigator.userAgent))}};
 window.addEventListener('resize',onResize);
 goLandscape();
 /* metadata for current node */
 const node=()=>nodeOf(t,cur);
 function setTitles(){g('wpT').textContent=cur==null?t.title:(t.title);g('wpS').textContent=cur==null?'':(label(t,cur)+(node().title?' · '+node().title:''));wp.querySelector('video').poster=(node().poster||node().art||t.art||'')}
 function fillQ(){const n=node();g('wpQ').innerHTML=qOptions(n);g('wpQ').value=qualitiesOf(n).includes(q)?q:'auto';if(!qualitiesOf(n).includes(q))q='auto'}
 function toast(m,ms=2200){const e=g('wpToast');e.textContent=m;e.classList.add('show');clearTimeout(toast.t);toast.t=setTimeout(()=>e.classList.remove('show'),ms)}
 async function loadHls(){if(window.Hls)return;await new Promise((res,rej)=>{const s=document.createElement('script');s.src='https://cdnjs.cloudflare.com/ajax/libs/hls.js/1.5.13/hls.min.js';s.onload=res;s.onerror=rej;document.head.appendChild(s)})}
 async function setSource(url,at,autoplay){
  if(hls){hls.destroy();hls=null}
  const isHls=/\.m3u8(\?|$)/i.test(url);
  const done=()=>{v.removeEventListener('loadedmetadata',done);if(at>0){try{v.currentTime=at}catch{}}if(autoplay)v.play().catch(()=>{})};
  v.addEventListener('loadedmetadata',done);
  if(isHls&&!v.canPlayType('application/vnd.apple.mpegurl')){try{await loadHls();hls=new Hls({enableWorker:true});hls.loadSource(url);hls.attachMedia(v);hls.on(Hls.Events.ERROR,(_,d)=>{if(d.fatal)toast(T('پخش ویدیو با خطا روبه‌رو شد'),4000)});return}catch{toast(T('پخش ویدیو با خطا روبه‌رو شد'),4000);return}}
  v.src=url;v.load();
 }
 function load(ep,quality,{resume=true}={}){
  cur=ep;q=quality;nextDismissed=false;g('wpNext').classList.add('hidden');g('wpSkip').classList.add('hidden');g('wpRestart').classList.add('hidden');
  setTitles();fillQ();lsSet(lastKey(t),{episode:cur});
  const saved=resume?lsGet(posKey(t,cur)):null;const at=saved&&saved.t>5?saved.t:0;resumedFrom=at;
  setSource(srcFor(node(),q),at,true);
  if(at>0){const r=g('wpRestart');r.classList.remove('hidden');toast(`${T('ادامه از')} ${fmt(at)}`);clearTimeout(load.rt);load.rt=setTimeout(()=>r.classList.add('hidden'),9000)}
 }
 /* resume + persistence */
 function save(force){const d=v.duration;if(!Number.isFinite(d)||d<=0)return;const ct=v.currentTime;if(!force&&Math.abs(ct-lastSaved)<3)return;lastSaved=ct;if(ct<5||ct>d-25)lsDel(posKey(t,cur));else lsSet(posKey(t,cur),{t:ct,d,ts:Date.now()})}
 saveTimer=setInterval(()=>{if(!v.paused)save()},4000);
 const vis=()=>{if(document.hidden)save(true)};document.addEventListener('visibilitychange',vis);window.addEventListener('pagehide',()=>save(true));
 g('wpRestart').onclick=()=>{v.currentTime=0;lsDel(posKey(t,cur));g('wpRestart').classList.add('hidden');v.play().catch(()=>{})};
 /* controls */
 const showBar=()=>{wp.classList.add('wp-ui');clearTimeout(hideTimer);if(!v.paused)hideTimer=setTimeout(()=>wp.classList.remove('wp-ui'),3200)};
 const toggle=()=>{if(v.paused)v.play().catch(()=>{});else v.pause()};
 const seekBy=s=>{v.currentTime=Math.max(0,Math.min(v.duration||1e9,v.currentTime+s));toast((s>0?'+':'')+s+'s',700)};
 let tap=0,tapT;
 v.addEventListener('click',e=>{const r=wp.getBoundingClientRect();const now=Date.now();const x=rotated?(e.clientY-r.top)/r.height:(e.clientX-r.left)/r.width;if(now-tap<320){clearTimeout(tapT);seekBy(x<.4?-10:x>.6?10:0);if(x>=.4&&x<=.6)toggle();tap=0;return}tap=now;tapT=setTimeout(()=>{if(wp.classList.contains('wp-ui')&&!v.paused)wp.classList.remove('wp-ui');else showBar()},320)});
 wp.addEventListener('mousemove',showBar);wp.addEventListener('touchstart',showBar,{passive:true});
 g('wpPlay').onclick=toggle;g('wpBig').onclick=toggle;g('wpBk').onclick=()=>seekBy(-10);g('wpFw').onclick=()=>seekBy(10);
 g('wpMute').onclick=()=>{v.muted=!v.muted;g('wpMute').textContent=v.muted?'🔇':'🔊'};
 g('wpSpeed').onchange=e=>{v.playbackRate=+e.target.value};
 g('wpQ').onchange=e=>{const at=v.currentTime,was=!v.paused;q=e.target.value;setSource(srcFor(node(),q),at,was)};
 g('wpFs').onclick=()=>{if(fsEl()){(document.exitFullscreen||document.webkitExitFullscreen).call(document)}else goLandscape()};
 const seek=g('wpSeek');let dragging=false;
 seek.addEventListener('input',()=>{dragging=true;if(v.duration)g('wpCur').textContent=fmt(seek.value/1000*v.duration)});
 seek.addEventListener('change',()=>{if(v.duration)v.currentTime=seek.value/1000*v.duration;dragging=false});
 v.addEventListener('play',()=>{wp.classList.add('wp-playing');showBar();g('wpPlay').textContent='❚❚';g('wpBig').classList.add('hidden')});
 v.addEventListener('pause',()=>{wp.classList.remove('wp-playing');wp.classList.add('wp-ui');clearTimeout(hideTimer);g('wpPlay').textContent='▶';if(!v.ended)g('wpBig').classList.remove('hidden');save(true)});
 v.addEventListener('waiting',()=>g('wpSpin').classList.remove('hidden'));v.addEventListener('playing',()=>g('wpSpin').classList.add('hidden'));v.addEventListener('canplay',()=>g('wpSpin').classList.add('hidden'));
 v.addEventListener('durationchange',()=>{g('wpDur').textContent=fmt(v.duration)});
 v.addEventListener('progress',()=>{try{if(v.buffered.length&&v.duration){const b=v.buffered.end(v.buffered.length-1)/v.duration*100;seek.style.setProperty('--buf',b+'%')}}catch{}});
 v.addEventListener('timeupdate',()=>{
  const d=v.duration,ct=v.currentTime;if(!dragging&&d){seek.value=ct/d*1000;g('wpCur').textContent=fmt(ct);seek.style.setProperty('--pos',(ct/d*100)+'%')}
  const sk=skipOf(node());g('wpSkip').classList.toggle('hidden',!(sk&&ct>=sk[0]&&ct<sk[1]));
  if(cur!=null&&nextIdx()!=null&&!nextDismissed){const at=Number.isFinite(+node().next_at)&&node().next_at!==undefined&&node().next_at!==null?+node().next_at:(d?d-20:Infinity);g('wpNext').classList.toggle('hidden',!(ct>=at))}
 });
 const nextIdx=()=>cur==null?null:(cur+1<eps(t).length?cur+1:null);
 g('wpSkip').onclick=()=>{const sk=skipOf(node());if(sk){v.currentTime=sk[1];g('wpSkip').classList.add('hidden')}};
 function prepNext(){const n=nextIdx();if(n==null)return;const ne=eps(t)[n];g('wpNextT').textContent=label(t,n);g('wpNextImg').src=ne.poster||ne.art||t.art||''}
 v.addEventListener('loadedmetadata',prepNext);
 g('wpNextX').onclick=()=>{nextDismissed=true;g('wpNext').classList.add('hidden')};
 g('wpNextGo').onclick=()=>{const n=nextIdx();if(n==null)return;save(true);lsDel(posKey(t,cur));load(n,qualitiesOf(eps(t)[n]).includes(q)?q:'auto',{resume:false})};
 v.addEventListener('ended',()=>{lsDel(posKey(t,cur));const n=nextIdx();if(n!=null){lsSet(lastKey(t),{episode:n});if(!nextDismissed)g('wpNext').classList.remove('hidden')}else g('wpBig').classList.remove('hidden');wp.classList.add('wp-ui')});
 v.addEventListener('error',()=>{const e=v.error;toast(T(e&&e.code===3?'فرمت یا کدک ویدیو پشتیبانی نمی‌شود':e&&e.code===2?'ارتباط با سرور ویدیو قطع شد':'پخش ویدیو با خطا روبه‌رو شد'),5000)});
 const off=()=>toast(T('اتصال اینترنت قطع شد؛ پس از اتصال دوباره ادامه می‌یابد'),4000),on=()=>{toast(T('اتصال برقرار شد'),1500);if(v.error||v.networkState===3){const at=v.currentTime;setSource(srcFor(node(),q),at,true)}};
 window.addEventListener('offline',off);window.addEventListener('online',on);
 const key=e=>{if(/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)&&e.key!==' ')return;if(e.key===' '||e.key==='k'){e.preventDefault();toggle()}else if(e.key==='ArrowLeft')seekBy(-10);else if(e.key==='ArrowRight')seekBy(10);else if(e.key==='f')g('wpFs').click();else if(e.key==='m')g('wpMute').click();else if(e.key==='Escape'&&!fsEl())exit()};
 document.addEventListener('keydown',key);
 function exit(){
  if(destroyed)return;destroyed=true;save(true);clearInterval(saveTimer);clearTimeout(hideTimer);
  document.removeEventListener('keydown',key);document.removeEventListener('visibilitychange',vis);window.removeEventListener('resize',onResize);window.removeEventListener('offline',off);window.removeEventListener('online',on);
  if(hls){hls.destroy();hls=null}v.pause();v.removeAttribute('src');v.load();
  try{screen.orientation.unlock()}catch{}
  if(fsEl())try{(document.exitFullscreen||document.webkitExitFullscreen).call(document)}catch{}
  wp.remove();document.body.classList.remove('wp-open');cleanup=null;
 }
 cleanup=exit;g('wpBack').onclick=exit;
 /* if the user leaves fullscreen with the system gesture, leave the player too (like a native player) */
 const onFs=()=>{if(!fsEl()&&!destroyed&&wp.dataset.fs==='1')exit();if(fsEl())wp.dataset.fs='1'};document.addEventListener('fullscreenchange',onFs);document.addEventListener('webkitfullscreenchange',onFs);
 load(cur,q);showBar();
};

/* ---- "can't find your title?" support banner ---- */
const BANNER=`<div class="support-banner"><div class="sb-text">اگه فیلم مد نظرتون پیدا نشد، پس به پشتیبانی بگید😉<br>در عرض چند روز فیلمتون آماده میشه 😎</div><button type="button" class="sb-link" data-open-support>پشتیبانی</button></div>`;
function addBanners(){
 ['#movies','#series','#all'].forEach(sel=>{const s=$(sel);if(s&&!s.querySelector('.support-banner'))s.insertAdjacentHTML('beforeend',BANNER)});
}
document.addEventListener('click',e=>{if(e.target.closest&&e.target.closest('[data-open-support]')){e.preventDefault();if(window.support)support()}});
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',addBanners);else addBanners();
setTimeout(addBanners,1200);

if(window.ISTANET_I18N_ADD)ISTANET_I18N_ADD([
['فصل','Season','Staffel','季'],['قسمت','Episode','Folge','集'],['خودکار (پیش‌فرض)','Auto (default)','Automatisch (Standard)','自动（默认）'],['شروع تماشا','Start watching','Jetzt ansehen','开始观看'],['ادامه از','Resume from','Fortsetzen bei','从此处继续'],['تماشا از اول','Watch from start','Von vorn ansehen','从头观看'],['ردکردن تبلیغ','Skip ad','Werbung überspringen','跳过广告'],['دیدن قسمت بعد','Next episode','Nächste Folge','观看下一集'],
['فصل، قسمت و کیفیت را انتخاب کن؛ با زدن «شروع» پخش‌کننده خودکار تمام‌صفحه و افقی می‌شود.','Choose season, episode and quality; the player opens fullscreen in landscape automatically.','Wähle Staffel, Folge und Qualität; der Player öffnet automatisch im Vollbild und Querformat.','选择季、集和画质；点击“开始”后播放器将自动全屏并横屏。'],['فصل و قسمت را انتخاب کن؛ در مرحله بعد کیفیت را انتخاب می‌کنی.','Choose season and episode; you pick the quality in the next step.','Wähle Staffel und Folge; die Qualität wählst du im nächsten Schritt.','请选择季和集；下一步选择画质。'],['ادامه و انتخاب کیفیت','Continue & choose quality','Weiter & Qualität wählen','继续并选择画质'],
['اگه فیلم مد نظرتون پیدا نشد، پس به پشتیبانی بگید😉','Can\'t find the title you want? Tell support 😉','Du findest deinen Film nicht? Sag dem Support Bescheid 😉','没找到想看的影片？请告诉客服 😉'],['در عرض چند روز فیلمتون آماده میشه 😎','Your title will be ready within a few days 😎','Dein Film ist in wenigen Tagen fertig 😎','几天内就会为你准备好 😎'],['اتصال برقرار شد','Back online','Wieder online','网络已恢复']
]);
})();
