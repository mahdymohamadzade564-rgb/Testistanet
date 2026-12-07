#"""Private ISTANET Telegram administration bot. Only ADMIN_CHAT_ID can use it."""
import asyncio, html as _html, logging, os, re, uuid
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from firebase_admin import firestore
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ConversationHandler, ContextTypes, filters
from config import BOT_TOKEN, ADMIN_CHAT_ID
from common import db, public_media, bucket, utcnow, subscription_state
import downloads as dl
import uploads as upl
import tickets as tk

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
log=logging.getLogger('istanet')
FLOW = 20
PLAN_NAME, PLAN_DAYS, PLAN_PRICE = range(8,11)
VALUE = 11


def allowed(update):
    return bool(update.effective_user and update.effective_chat and update.effective_chat.type=='private' and update.effective_user.id==ADMIN_CHAT_ID and update.effective_chat.id==ADMIN_CHAT_ID)
async def guard(update):
    if not allowed(update):
        if update.callback_query and (update.callback_query.data or '').startswith('cust_'): await customer_cb(update,None)
        elif update.callback_query: await update.callback_query.answer('دسترسی ندارید.',show_alert=True)
        elif update.effective_message: await update.effective_message.reply_text('⛔ این ربات خصوصی است.')
        return False
    return True

@firestore.transactional
def _review_tx(tx,rid,action,admin_id):
    rref=db.collection('receipts').document(rid); snap=rref.get(transaction=tx)
    if not snap.exists: return 'missing'
    r=snap.to_dict() or {}
    if r.get('status')!='pending': return 'done'
    now=utcnow()
    if action=='approve':
        uref=db.collection('users').document(r['uid']); old=uref.get(transaction=tx).to_dict() or {}
        oldexp=old.get('expires_at'); start=oldexp if old.get('status')=='active' and oldexp and oldexp>now else now
        end=start+timedelta(days=int(r.get('days',0)))
        tx.set(uref,{'status':'active','plan_id':r.get('plan_id'),'plan_name':r.get('plan_name'),'activated_at':now,'expires_at':end,'email':r.get('email','')},merge=True)
        tx.update(rref,{'status':'approved','reviewed_at':now,'reviewed_by':admin_id,'subscription_start':start,'subscription_end':end}); return 'approved'
    tx.update(rref,{'status':'rejected','reviewed_at':now,'reviewed_by':admin_id}); return 'rejected'
def review_receipt(rid,action,admin_id):
    return _review_tx(db.transaction(),rid,action,admin_id)

async def send_receipt_to_admin(rid, file_bytes=None, filename="receipt.jpg"):
    """Send receipts directly to Telegram; retain only Telegram's file_id for retries."""
    ref=db.collection('receipts').document(rid)
    try:
        r=ref.get().to_dict() or {}
        cap=panel('🧾 رسید جدید',f"🆔 {rid}",f"📧 {esc(r.get('email'))}",f"💎 پلن: {esc(r.get('plan_name'))}",f"💰 مبلغ: {int(r.get('amount') or 0):,} تومان",f"🔖 شناسه واریز: {esc(r.get('transfer_reference'))}",LINE,'⚠️ واریز را در حساب بانکی بررسی کن؛ تصویر رسید به‌تنهایی اثبات پرداخت نیست.')
        kb=InlineKeyboardMarkup([[InlineKeyboardButton('✅ تأیید پرداخت',callback_data='receipt:approve:'+rid),InlineKeyboardButton('❌ رد رسید',callback_data='receipt:reject:'+rid)]])
        if file_bytes is not None:
            document=InputFile(BytesIO(file_bytes), filename=Path(filename).name)
        else:
            file_id=r.get('telegram_file_id')
            if not file_id:
                return False
            document=file_id
        msg=await app.bot.send_document(chat_id=ADMIN_CHAT_ID,document=document,caption=cap,parse_mode='HTML',reply_markup=kb)
        saved_file_id=msg.document.file_id if msg.document else r.get('telegram_file_id')
        ref.update({'telegram_status':'sent','telegram_error':'','telegram_file_id':saved_file_id,'telegram_sent_at':utcnow()})
        return True
    except Exception as e:
        log.warning('receipt %s telegram send failed: %s',rid,type(e).__name__)
        try: ref.update({'telegram_status':'failed','telegram_error':type(e).__name__,'telegram_attempts':firestore.Increment(1)})
        except Exception: pass
        return False

def _tk_kb(tid,t):
    rows=[[InlineKeyboardButton('✉️ پاسخ',callback_data='tk:reply:'+tid),InlineKeyboardButton('🔒 بستن' if t.get('status')=='open' else '🔓 بازکردن',callback_data=('tk:close:' if t.get('status')=='open' else 'tk:open:')+tid)]]
    if t.get('download_ref'): rows.append([InlineKeyboardButton('📤 صدور لینک دانلود جدید',callback_data='tk:link:'+tid)])
    rows.append([InlineKeyboardButton('↩️ تیکت‌ها',callback_data='tickets')]); return InlineKeyboardMarkup(rows)

async def notify_ticket(tid,t,text):
    """Push a ticket message to the admin. Failure is recorded; the ticket stays in Firestore."""
    try:
        body=panel(f"🛟 تیکت {tid}"+(' (جدید)' if t.get('_new') else ''),f"📧 {esc(t.get('email'))}",LINE,esc(text)[:3500],LINE,'↩️ با Reply روی همین پیام یا دکمه «پاسخ»، جواب فقط به همین تیکت می‌رسد.')
        m=await app.bot.send_message(chat_id=ADMIN_CHAT_ID,text=body,parse_mode='HTML',reply_markup=_tk_kb(tid,t))
        db.collection('ticket_tg').document(str(m.message_id)).set({'tid':tid,'ts':utcnow()})
        db.collection('tickets').document(tid).update({'tg_status':'sent'}); return True
    except Exception as e:
        log.warning('ticket %s telegram send failed: %s',tid,type(e).__name__)
        try: db.collection('tickets').document(tid).update({'tg_status':'failed'})
        except Exception: pass
        return False

class _Ctx:
    def __init__(s): s.user_data=app.user_data[ADMIN_CHAT_ID]; s.bot=app.bot
async def upload_done(d):
    """Called by the server after a large file finished uploading straight to Storage."""
    try:
        c=_Ctx(); url=d['url']
        if d.get('purpose')=='flow':
            snap=d.get('flow') or {}
            if 'flow' not in c.user_data: c.user_data['flow']={'kind':snap['kind'],'i':snap['i'],'data':snap['data'],'rp':snap.get('rp',False)}
            if snap.get('movie_id') and not c.user_data.get('movie_id'): c.user_data['movie_id']=snap['movie_id']
            f=c.user_data['flow']
            if _step(c)!='video' or f['data'].get('_method')!='big': await say(c,'⚠️ فایل آپلود شد ولی مرحله ثبت دیگر فعال نیست؛ لینک فایل:\n'+url); return
            f['data']['video']=url; await say(c,'✅ آپلود کامل شد.'); await advance(c); return
        t=d.get('target') or {}; ref=db.collection('movies').document(t['movie'])
        if t['kind']=='movie_video': ref.update({'video':url})
        elif t['kind']=='quality': ref.update({f"qualitySources.{t['q']}":url})
        elif t['kind']=='ep_video': _ep_update(t['movie'],int(t['i']),videoUrl=url)
        await say(c,'✅ آپلود کامل شد و در سایت ثبت شد.',back())
    except Exception as e:
        log.warning('upload_done failed: %s',type(e).__name__)
        try: await app.bot.send_message(chat_id=ADMIN_CHAT_ID,text='❌ پردازش آپلود ناموفق بود: '+type(e).__name__)
        except Exception: pass

async def handle_download_start(update,context,token):
    msg=update.effective_message; chat=update.effective_chat
    status,d=await asyncio.to_thread(dl.consume,token,chat.id)
    texts={'invalid':'❌ این لینک معتبر نیست.','used':'⚠️ این لینک قبلاً استفاده شده و دوباره قابل استفاده نیست.\nاگر خودت فایل را نگرفته‌ای، از بخش «پشتیبانی» سایت پیام بده.','expired':'⌛ این لینک منقضی شده است. دوباره از سایت درخواست دانلود بده.'}
    if status!='ok': return await msg.reply_text(texts[status])
    try:
        title,url=await asyncio.to_thread(dl.resolve_for_delivery,d)
        await msg.reply_text('⏳ در حال ارسال فایل…')
        cap=f"🎬 {title}\n🎞 کیفیت: {'اصلی' if d['quality']=='original' else d['quality']}"
        try: await context.bot.send_video(chat_id=chat.id,video=url,caption=cap,supports_streaming=True)
        except Exception: await context.bot.send_document(chat_id=chat.id,document=url,caption=cap)
        await asyncio.to_thread(dl.mark_delivery,d['_id'],'sent'); await msg.reply_text('✅ فایل ارسال شد. لذت ببر 🍿')
    except Exception as e:
        err=getattr(e,'msg',None) or type(e).__name__
        log.warning('download delivery failed: %s',type(e).__name__)
        await asyncio.to_thread(dl.mark_delivery,d['_id'],'failed',type(e).__name__)
        try:
            email=(db.collection('users').document(d['uid']).get().to_dict() or {}).get('email','')
            tid,t=await asyncio.to_thread(tk.post_system_ticket,d['uid'],email,f"ارسال فایل ناموفق بود ({err}). پشتیبانی بررسی می‌کند.",{'title_id':d['title_id'],'episode':d.get('episode'),'quality':d['quality']})
            await notify_ticket(tid,t,f"ارسال دانلود ناموفق بود: {err}")
            await msg.reply_text(f'❌ ارسال فایل انجام نشد.\n🛟 تیکت پشتیبانی {tid} خودکار ثبت شد؛ وضعیتش را در بخش پشتیبانی سایت ببین.')
        except Exception: await msg.reply_text('❌ ارسال فایل انجام نشد. از بخش «پشتیبانی» سایت پیام بده.')

LINE='━━━━━━━━━━━━━━━'
SITE_URL=(os.getenv('PUBLIC_BASE_URL') or os.getenv('RENDER_EXTERNAL_URL') or 'https://istanet.onrender.com').rstrip('/')
def panel(title,*lines):
    return '\n'.join([f'🎞 <b>{title}</b>',LINE,*lines])
def esc(v):
    import html
    return html.escape(str(v if v not in (None,'') else '—'))
def home_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton('➕ افزودن فیلم / سریال',callback_data='add_movie')],
        [InlineKeyboardButton('🎬 مدیریت آثار',callback_data='movies'),InlineKeyboardButton('🔎 جست‌وجو',callback_data='search')],
        [InlineKeyboardButton('🧾 رسیدهای در انتظار',callback_data='receipts'),InlineKeyboardButton('💳 پلن‌ها و کارت',callback_data='settings')],
        [InlineKeyboardButton('🛟 پشتیبانی',callback_data='tickets'),InlineKeyboardButton('📊 آمار سامانه',callback_data='stats')],
        [InlineKeyboardButton('🌐 باز کردن سایت',url=SITE_URL)]])
def home_text():
    try: pending=len(list(db.collection('receipts').where('status','==','pending').limit(50).stream()))
    except Exception: pending=0
    badge=f'🔔 <b>{pending}</b> رسید در انتظار بررسی' if pending else '✅ رسید در انتظار ندارید'
    return panel('پنل مدیریت ISTANET','سلام مدیر عزیز 👋',badge,LINE,'یک گزینه را انتخاب کن. همه تغییرات مستقیماً روی سایت اعمال می‌شود.')
def customer_kb():
    return InlineKeyboardMarkup([[InlineKeyboardButton('🌐 ورود به ISTANET',url=SITE_URL)],[InlineKeyboardButton('💎 مشاهده اشتراک‌ها',url=SITE_URL+'/#plans'),InlineKeyboardButton('🎬 فیلم‌ها و سریال‌ها',url=SITE_URL+'/#movies')],[InlineKeyboardButton('❓ راهنما',callback_data='cust_help')]])
CUSTOMER_TEXT=panel('به ISTANET خوش آمدی','🍿 فیلم و سریال را در سایت تماشا کن.','⬇️ کاربران دارای اشتراک فعال، فیلم‌ها را از طریق همین ربات دریافت می‌کنند.',LINE,'برای دانلود: وارد حساب خود در سایت شو، فیلم را باز کن، گزینه «دانلود» و سپس کیفیت دلخواه را بزن؛ سایت تو را به این ربات هدایت می‌کند.','🛟 در صورت بروز مشکل، از بخش «پشتیبانی» سایت پیام بده.')
async def customer_cb(update,context):
    q=update.callback_query; await q.answer()
    if q.data=='cust_help':
        await q.edit_message_text(panel('راهنمای دانلود','1️⃣ وارد حساب ISTANET شو','2️⃣ فیلم یا قسمت را باز کن','3️⃣ روی «دانلود» بزن و کیفیت را انتخاب کن','4️⃣ ربات فایل را برایت می‌فرستد',LINE,'⚠️ لینک دانلود اختصاصی و یک‌بار مصرف است؛ آن را برای کسی نفرست.'),parse_mode='HTML',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('↩️ بازگشت',callback_data='cust_home')]]))
    else: await q.edit_message_text(CUSTOMER_TEXT,parse_mode='HTML',reply_markup=customer_kb())
def back(): return InlineKeyboardMarkup([[InlineKeyboardButton('↩️ منوی اصلی',callback_data='home')]])
async def start(update,context):
    if context.args and update.effective_chat and update.effective_chat.type=='private': return await handle_download_start(update,context,context.args[0])
    if allowed(update): return await update.effective_message.reply_text(home_text(),parse_mode='HTML',reply_markup=home_kb())
    if update.effective_chat and update.effective_chat.type=='private': await update.effective_message.reply_text(CUSTOMER_TEXT,parse_mode='HTML',reply_markup=customer_kb())
async def menu_cb(update,context):
    q=update.callback_query
    if not await guard(update): return
    await q.answer(); d=q.data
    if d.startswith('nt:'): return await flow_cb(update,context,d)
    if d=='home': return await q.edit_message_text(home_text(),parse_mode='HTML',reply_markup=home_kb())
    if d=='movies':
        docs=list(db.collection('movies').order_by('title').limit(50).stream())
        rows=[[InlineKeyboardButton(('📺 ' if (x.to_dict() or {}).get('type')=='series' else '🎬 ')+(x.to_dict() or {}).get('title',x.id)[:50],callback_data='movie:'+x.id)] for x in docs]
        rows += [[InlineKeyboardButton('➕ افزودن اثر',callback_data='add_movie')],[InlineKeyboardButton('🔎 جست‌وجو',callback_data='search')],[InlineKeyboardButton('↩️ منو',callback_data='home')]]
        return await q.edit_message_text(f'🎬 فهرست آثار — {len(docs)} مورد (حداکثر ۵۰)',reply_markup=InlineKeyboardMarkup(rows))
    if d.startswith('movie:'):
        mid=d.split(':',1)[1]; snap=db.collection('movies').document(mid).get()
        if not snap.exists:return await q.edit_message_text('اثر پیدا نشد.',reply_markup=back())
        m=snap.to_dict() or {}; context.user_data['movie_id']=mid
        icon='📺' if m.get('type')=='series' else '🎬'
        text=panel(f"{icon} {esc(m.get('title'))}",f"🔤 انگلیسی: {esc(m.get('en'))}",f"🏷 نوع: {'سریال' if m.get('type')=='series' else 'فیلم'}   📅 سال: {esc(m.get('year'))}",f"🎭 ژانر: {esc(m.get('genre'))}",f"📝 {esc(m.get('description'))[:300]}",LINE,f"🖼 پوستر: {'✅ دارد' if m.get('poster') else '❌ ندارد'}",f"▶️ ویدیو: {'✅ ثبت شده' if m.get('video') else '❌ ثبت نشده'}",f"🎞 قسمت‌ها: {len(m.get('episodes',[]))}")
        kb=[[InlineKeyboardButton('✏️ عنوان',callback_data='edit:title'),InlineKeyboardButton('🖼 پوستر',callback_data='edit:poster')],[InlineKeyboardButton('🔗 لینک ویدیو',callback_data='edit:video'),InlineKeyboardButton('📝 توضیحات',callback_data='edit:description')],[InlineKeyboardButton('🎭 ژانر',callback_data='edit:genre'),InlineKeyboardButton('📅 سال',callback_data='edit:year')],[InlineKeyboardButton('📺 قسمت‌ها',callback_data='eps'),InlineKeyboardButton('➕ قسمت',callback_data='episode')],[InlineKeyboardButton('🎞 افزودن کیفیت',callback_data='edit:quality')],[InlineKeyboardButton('🗑 حذف',callback_data='delete:'+mid),InlineKeyboardButton('↩️ فهرست',callback_data='movies')]]
        return await q.edit_message_text(text,parse_mode='HTML',reply_markup=InlineKeyboardMarkup(kb))
    if d.startswith('delete:'):
        mid=d.split(':',1)[1]
        return await q.edit_message_text('⚠️ مطمئنی این اثر برای همیشه حذف شود؟',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('🗑 بله، حذف شود',callback_data='delok:'+mid),InlineKeyboardButton('↩️ لغو',callback_data='movie:'+mid)]]))
    if d.startswith('delok:'):
        db.collection('movies').document(d.split(':',1)[1]).delete(); return await q.edit_message_text('🗑 اثر حذف شد.',reply_markup=back())
    if d=='search': context.user_data['mode']='search'; return await q.edit_message_text('نام فارسی یا انگلیسی اثر را بفرست:',reply_markup=back())
    if d=='receipts':
        docs=list(db.collection('receipts').where('status','==','pending').limit(20).stream())
        if not docs:return await q.edit_message_text('رسید در انتظار بررسی وجود ندارد.',reply_markup=back())
        rows=[]
        for x in docs:
            r=x.to_dict() or {}; rows.append([InlineKeyboardButton(('⚠️ ' if r.get('telegram_status')=='failed' else '')+f"{r.get('email','کاربر')} · {r.get('plan_name','پلن')} · {r.get('amount',0):,} تومان",callback_data='receipt:view:'+x.id)])
        rows.append([InlineKeyboardButton('↩️ منو',callback_data='home')])
        return await q.edit_message_text('رسیدهای در انتظار بررسی:',reply_markup=InlineKeyboardMarkup(rows))
    if d.startswith('receipt:view:'):
        rid=d.split(':',2)[2]; r=db.collection('receipts').document(rid).get().to_dict() or {}
        kb=[[InlineKeyboardButton('✅ تأیید',callback_data='receipt:approve:'+rid),InlineKeyboardButton('❌ رد',callback_data='receipt:reject:'+rid)],[InlineKeyboardButton('↩️ رسیدها',callback_data='receipts')]]
        caption=panel('بررسی رسید',f"📧 {esc(r.get('email'))}",f"💎 پلن: {esc(r.get('plan_name'))}",f"💰 مبلغ: {int(r.get('amount') or 0):,} تومان",f"🔖 شناسه واریز: {esc(r.get('transfer_reference'))}",LINE,'⚠️ قبل از تأیید، واریز را در حساب بانکی بررسی کن.')
        file_id=r.get('telegram_file_id')
        if file_id:
            await context.bot.send_document(chat_id=ADMIN_CHAT_ID,document=file_id,caption=caption,parse_mode='HTML',reply_markup=InlineKeyboardMarkup(kb))
        else:
            await q.edit_message_text(caption + "\n\n⚠️ تصویر این رسید در تلگرام موجود نیست؛ از کاربر بخواه دوباره رسید را ارسال کند.",parse_mode='HTML',reply_markup=InlineKeyboardMarkup(kb))
        return
    if d.startswith('receipt:'):
        _,action,rid=d.split(':',2)
        if action=='resend':
            ok=await send_receipt_to_admin(rid); return await q.edit_message_text('✅ رسید دوباره ارسال شد.' if ok else '❌ ارسال ناموفق بود؛ لاگ را بررسی کن.',reply_markup=back())
        res=await asyncio.to_thread(review_receipt,rid,action,ADMIN_CHAT_ID)
        msg={'missing':'رسید پیدا نشد.','done':'ℹ️ این رسید قبلاً بررسی شده است (فعال‌سازی دوباره انجام نمی‌شود).','approved':'✅ پرداخت تأیید شد و اشتراک کاربر فعال شد.','rejected':'❌ رسید رد شد؛ اشتراکی فعال نشد.'}[res]
        return await q.edit_message_caption(caption=msg,reply_markup=back()) if (q.message.photo or q.message.document) else await q.edit_message_text(msg,reply_markup=back())
    if d=='tickets':
        docs=[x for x in db.collection('tickets').where('status','==','open').limit(30).stream()]
        rows=[[InlineKeyboardButton(f"🛟 {x.id} · {(x.to_dict() or {}).get('subject','')[:30]}",callback_data='tk:view:'+x.id)] for x in docs]+[[InlineKeyboardButton('↩️ منو',callback_data='home')]]
        return await q.edit_message_text(f'🛟 تیکت‌های باز: {len(docs)}',reply_markup=InlineKeyboardMarkup(rows))
    if d.startswith('tk:'):
        _,action,tid=d.split(':',2); ref=db.collection('tickets').document(tid); t=ref.get().to_dict()
        if not t: return await q.edit_message_text('تیکت پیدا نشد.',reply_markup=back())
        if action=='reply': context.user_data['reply_ticket']=tid; await q.message.reply_text(f'✉️ پاسخ تیکت {tid} را بفرست (یا /cancel):'); return VALUE
        if action in ('close','open'): tk.set_status(tid,'closed' if action=='close' else 'open'); t['status']='closed' if action=='close' else 'open'
        if action=='link':
            ref_=t.get('download_ref') or {}
            try:
                active,_=subscription_state(t['uid'])
                if not active: return await q.message.reply_text('⛔ اشتراک این کاربر فعال نیست؛ لینک صادر نشد.')
                r=dl.create_token(t['uid'],ref_['title_id'],ref_.get('episode'),ref_['quality'],issued_by='admin')
                tk.post_admin_message(tid,f"لینک دانلود جدید شما (یک‌بار مصرف، {r['expires_in']//60} دقیقه اعتبار):\n{r['link']}")
                return await q.message.reply_text('✅ لینک جدید برای کاربر در تیکت ثبت شد (فقط همان کاربر در سایت می‌بیند).')
            except Exception as e: return await q.message.reply_text('❌ صدور لینک ناموفق: '+str(getattr(e,'msg',type(e).__name__)))
        msgs=[m.to_dict() for m in ref.collection('messages').order_by('ts').limit(8).stream()]
        who={'user':'👤','admin':'🛠','system':'⚙️'}
        body='\n'.join(f"{who.get(m['from'],'•')} {esc(m['text'])[:300]}" for m in msgs)
        return await q.edit_message_text(panel(f"تیکت {tid}",f"📧 {esc(t.get('email'))} · {'🟢 باز' if t.get('status')=='open' else '🔴 بسته'}",LINE,body),parse_mode='HTML',reply_markup=_tk_kb(tid,t))
    if d=='settings':
        s=db.collection('settings').document('main').get().to_dict() or {}
        kb=[[InlineKeyboardButton('شماره کارت',callback_data='set:card_number'),InlineKeyboardButton('نام صاحب کارت',callback_data='set:card_owner')],[InlineKeyboardButton('دستور پرداخت',callback_data='set:payment_instructions')],[InlineKeyboardButton('➕ پلن جدید',callback_data='add_plan'),InlineKeyboardButton('📋 پلن‌ها',callback_data='plans')],[InlineKeyboardButton('↩️ منو',callback_data='home')]]
        return await q.edit_message_text(panel('پلن‌ها و پرداخت',f"💳 شماره کارت: <code>{esc(s.get('card_number'))}</code>",f"👤 صاحب کارت: {esc(s.get('card_owner'))}",f"📝 دستور پرداخت: {esc(s.get('payment_instructions'))}"),parse_mode='HTML',reply_markup=InlineKeyboardMarkup(kb))
    if d=='plans':
        docs=list(db.collection('plans').stream()); rows=[[InlineKeyboardButton(f"{(x.to_dict() or {}).get('name')} · {(x.to_dict() or {}).get('price')} تومان · {(x.to_dict() or {}).get('days')} روز",callback_data='plan:'+x.id)] for x in docs]
        rows += [[InlineKeyboardButton('➕ پلن جدید',callback_data='add_plan')],[InlineKeyboardButton('↩️ تنظیمات',callback_data='settings')]]
        return await q.edit_message_text('پلن‌ها:',reply_markup=InlineKeyboardMarkup(rows))
    if d.startswith('plan:'):
        pid=d.split(':',1)[1]; p=db.collection('plans').document(pid).get().to_dict() or {}
        kb=[[InlineKeyboardButton('✏️ نام',callback_data=f'planedit:{pid}:name'),InlineKeyboardButton('📅 روزها',callback_data=f'planedit:{pid}:days')],[InlineKeyboardButton('💰 قیمت',callback_data=f'planedit:{pid}:price')],[InlineKeyboardButton('🗑 حذف پلن',callback_data='delplan:'+pid)],[InlineKeyboardButton('↩️ پلن‌ها',callback_data='plans')]]
        return await q.edit_message_text(f"{p.get('name')}\n{p.get('days')} روز · {p.get('price')} تومان",reply_markup=InlineKeyboardMarkup(kb))
    if d.startswith('planedit:'):
        _,pid,field=d.split(':',2);context.user_data['plan_edit']={'id':pid,'field':field};await q.edit_message_text('مقدار جدید را ارسال کن:');return VALUE
    if d.startswith('delplan:'):
        db.collection('plans').document(d.split(':',1)[1]).delete(); return await q.edit_message_text('پلن حذف شد.',reply_markup=back())
    if d.startswith('set:'):
        context.user_data['setting']=d.split(':',1)[1]; await q.edit_message_text('مقدار جدید را ارسال کن:',reply_markup=back()); return VALUE
    if d=='stats':
        counts={k:len(list(db.collection(k).stream())) for k in ('movies','users','receipts','plans')}
        names={'movies':'🎬 آثار','users':'👥 کاربران','receipts':'🧾 رسیدها','plans':'💎 پلن‌ها'}
        return await q.edit_message_text(panel('آمار سامانه',*[f'{names[k]}: <b>{v}</b>' for k,v in counts.items()]),parse_mode='HTML',reply_markup=back())
    if d=='add_movie': return await start_flow('movie',context)
    if d=='add_plan':
        await q.edit_message_text('نام پلن را بفرست:',reply_markup=back()); return PLAN_NAME
    if d in ('edit:title','edit:poster','edit:video','edit:description','edit:genre','edit:year'):
        context.user_data['edit']=d.split(':',1)[1]
        kb=InlineKeyboardMarkup([[InlineKeyboardButton('📤 فایل بزرگ (تا ۵ گیگ)',callback_data='big:movie')],[InlineKeyboardButton('↩️ منوی اصلی',callback_data='home')]]) if d=='edit:video' else back()
        await q.edit_message_text('مقدار را ارسال کن؛ برای پوستر عکس و برای ویدیو فایل (تا ۲۰ مگابایت) یا لینک بفرست:',reply_markup=kb); return VALUE
    if d=='episode': return await start_flow('episode',context)
    mid=context.user_data.get('movie_id')
    if d.startswith('big:'):
        parts=d.split(':'); k=parts[1]
        target={'kind':'movie_video','movie':mid} if k=='movie' else {'kind':'quality','movie':mid,'q':parts[2]} if k=='q' else {'kind':'ep_video','movie':mid,'i':int(parts[2])}
        tok=await asyncio.to_thread(upl.create,'apply',target,None)
        await context.bot.send_message(chat_id=ADMIN_CHAT_ID,text='📤 آپلود فایل بزرگ (تا ۵ گیگابایت): صفحه را باز کن، فایل را انتخاب کن و تا پایان آپلود صفحه را باز نگه دار.',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('📤 باز کردن صفحه آپلود',url=f'{SITE_URL}/upload.html?t={tok}')]]))
        return ConversationHandler.END
    if d=='eps':
        m=db.collection('movies').document(mid).get().to_dict() or {}; eps=m.get('episodes') or []
        rows=[[InlineKeyboardButton(f"📺 ف{e.get('season',1)} · {str(e.get('title',''))[:40]}",callback_data=f'ep:view:{i}')] for i,e in enumerate(eps)]+[[InlineKeyboardButton('➕ قسمت جدید',callback_data='episode')],[InlineKeyboardButton('↩️ اثر',callback_data='movie:'+str(mid))]]
        return await q.edit_message_text(f'📺 قسمت‌ها: {len(eps)}',reply_markup=InlineKeyboardMarkup(rows))
    if d.startswith('ep:'):
        parts=d.split(':'); act=parts[1]; i=int(parts[2]); ref=db.collection('movies').document(mid); m=ref.get().to_dict() or {}; eps=m.get('episodes') or []
        if not 0<=i<len(eps): return await q.edit_message_text('قسمت پیدا نشد.',reply_markup=back())
        e=eps[i]
        if act=='view':
            kb=[[InlineKeyboardButton('✏️ عنوان',callback_data=f'ep:edit:{i}:title'),InlineKeyboardButton('🎥 منبع ویدیو',callback_data=f'ep:edit:{i}:video')],[InlineKeyboardButton('🗑 حذف',callback_data=f'ep:del:{i}'),InlineKeyboardButton('↩️ قسمت‌ها',callback_data='eps')]]
            return await q.edit_message_text(panel(f"فصل {esc(e.get('season',1))} · {esc(e.get('title'))}",f"▶️ منبع: {'✅ ثبت شده' if e.get('videoUrl') else '❌ ندارد'}",f"🎞 کیفیت‌ها: {esc(', '.join((e.get('qualitySources') or {}).keys()) or e.get('quality') or '—')}"),parse_mode='HTML',reply_markup=InlineKeyboardMarkup(kb))
        if act=='edit': context.user_data['ep_edit']={'i':i,'field':parts[3]}; await q.edit_message_text('عنوان جدید را بفرست:' if parts[3]=='title' else 'لینک مستقیم را بفرست یا فایل ویدیو را ارسال کن (فایل تا ۲۰ مگابایت؛ فایل بزرگ‌تر را از دکمه پایین آپلود کن):',reply_markup=back() if parts[3]=='title' else InlineKeyboardMarkup([[InlineKeyboardButton('📤 فایل بزرگ (تا ۵ گیگ)',callback_data=f'big:ep:{i}')],[InlineKeyboardButton('↩️ منوی اصلی',callback_data='home')]])); return VALUE
        if act=='del': return await q.edit_message_text('⚠️ این قسمت حذف شود؟',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('🗑 بله',callback_data=f'ep:delok:{i}'),InlineKeyboardButton('↩️ لغو',callback_data=f'ep:view:{i}')]]))
        if act=='delok': eps.pop(i); ref.update({'episodes':eps}); return await q.edit_message_text('🗑 قسمت حذف شد.',reply_markup=back())
    if d=='edit:quality':
        return await q.edit_message_text('کدام کیفیت را ثبت می‌کنی؟ (برچسب دستی؛ فایل تبدیل نمی‌شود)',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(x,callback_data='eq:'+x) for x in QUALS[:3]],[InlineKeyboardButton(x,callback_data='eq:'+x) for x in QUALS[3:]],[InlineKeyboardButton('↩️ اثر',callback_data='movie:'+str(mid))]]))
    if d.startswith('eq:'):
        context.user_data['edit_q']=d.split(':',1)[1]; qq=d.split(':',1)[1]; await q.edit_message_text(f'منبع کیفیت {qq} را بفرست: لینک مستقیم یا فایل ویدیو (تا ۲۰ مگابایت)، یا فایل بزرگ را آپلود کن:',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('📤 فایل بزرگ (تا ۵ گیگ)',callback_data=f'big:q:{qq}')],[InlineKeyboardButton('↩️ منوی اصلی',callback_data='home')]])); return VALUE
    return await q.edit_message_text('گزینه ناشناخته است.',reply_markup=back())

async def callback_conversation(update, context):
    result = await menu_cb(update, context)
    return result if isinstance(result, int) else ConversationHandler.END

async def upload_telegram_file(update, file_id, name, mime):
    f=await update.get_bot().get_file(file_id,read_timeout=120,connect_timeout=30); b=await f.download_as_bytearray(read_timeout=300,connect_timeout=30)
    return await asyncio.to_thread(public_media,f"catalog/{uuid.uuid4().hex}/{Path(name).name}",bytes(b),mime)
QUALS=('144p','240p','360p','480p','720p','1080p')
STEPS={'movie':['title','en','type','year','genre','desc','poster','vmethod','video','quality','skip','preview'],'episode':['season','etitle','eposter','vmethod','video','quality','skip','nexttime','preview']}
TIME_RE=re.compile(r'^(?:(\d{1,2}):)?(\d{1,3}):([0-5]\d)$')
def parse_time(t):
    m=TIME_RE.match(t.strip().translate(str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩','01234567890123456789')))
    return None if not m else int(m.group(1) or 0)*3600+int(m.group(2))*60+int(m.group(3))
def fmt_time(sec):
    return '—' if sec in (None,'') else f'{int(sec)//60}:{int(sec)%60:02d}'
URL_RE=re.compile(r'^https?://[^\s]+$',re.I)
def nav(extra=None,back=True):
    rows=list(extra or []); r=[]
    if back: r.append(InlineKeyboardButton('↩️ مرحله قبل',callback_data='nt:back'))
    r.append(InlineKeyboardButton('❌ لغو',callback_data='nt:cancel')); rows.append(r); return InlineKeyboardMarkup(rows)
def _step(c): f=c.user_data['flow']; return STEPS[f['kind']][f['i']]
def _skippable(f,step): return step in ('video','quality') and f['data'].get('_method')=='none'
async def say(c,text,kb=None): return await c.bot.send_message(chat_id=ADMIN_CHAT_ID,text=text,parse_mode='HTML',reply_markup=kb)
async def start_flow(kind,c):
    if kind=='episode' and not c.user_data.get('movie_id'): await say(c,'ابتدا اثر را از فهرست انتخاب کن.',back()); return ConversationHandler.END
    c.user_data['flow']={'kind':kind,'i':0,'data':{},'rp':False}; return await ask(c)
async def go(c,delta):
    f=c.user_data['flow']; n=len(STEPS[f['kind']])
    while True:
        f['i']=max(0,min(n-1,f['i']+delta))
        if not _skippable(f,STEPS[f['kind']][f['i']]) or f['i'] in (0,n-1): break
    return await ask(c)
async def advance(c):
    f=c.user_data['flow']; step=_step(c)
    if f.get('rp') and step not in ('vmethod','video'): f['rp']=False; f['i']=len(STEPS[f['kind']])-1; return await ask(c)
    return await go(c,1)
def preview_text(f):
    d=f['data']; src={'file':'📎 فایل بارگذاری‌شده','big':'📤 فایل بزرگ بارگذاری‌شده','link':'🔗 لینک مستقیم','none':'⏭ بعداً ثبت می‌شود'}.get(d.get('_method'),'—')
    q=d.get('quality') or 'بدون برچسب'
    if f['kind']=='movie':
        return panel('پیش‌نمایش ثبت اثر',f"🎬 {esc(d.get('title'))}",f"🔤 {esc(d.get('en'))}",f"🏷 {'سریال' if d.get('type')=='series' else 'فیلم'} · 📅 {esc(d.get('year'))} · 🎭 {esc(d.get('genre'))}",f"📝 {esc(d.get('description'))[:250]}",LINE,f"🖼 پوستر: {'✅' if d.get('poster') else '❌'}",f"▶️ منبع: {src}",f"🎞 برچسب کیفیت: {esc(q)} (ثبت دستی؛ فایل تبدیل نشده است)",f"⏭ تبلیغ: {fmt_time(d.get('skip_start'))} تا {fmt_time(d.get('skip_end'))}",LINE,'اگر درست است «ثبت نهایی» را بزن.')
    return panel('پیش‌نمایش ثبت قسمت',f"📺 فصل {esc(d.get('season'))} · {esc(d.get('title'))}",f"▶️ منبع: {src}",f"🎞 برچسب کیفیت: {esc(q)} (ثبت دستی)",f"🖼 پوستر قسمت: {'✅' if d.get('poster') else 'پوستر سریال'}",f"⏭ تبلیغ: {fmt_time(d.get('skip_start'))} تا {fmt_time(d.get('skip_end'))}",f"▶️ دکمه قسمت بعد: {fmt_time(d.get('next_at')) if d.get('next_at') is not None else 'پایان قسمت'}",LINE,'اگر درست است «ثبت نهایی» را بزن.')
async def ask(c):
    f=c.user_data['flow']; step=_step(c); d=f['data']
    B=InlineKeyboardButton
    if step=='title': await say(c,panel('افزودن فیلم / سریال','مرحله ۱: عنوان فارسی را بفرست:'),nav(back=False))
    elif step=='en': await say(c,'عنوان انگلیسی را بفرست (یا - ):',nav())
    elif step=='type': await say(c,'نوع اثر را انتخاب کن:',nav([[B('🎬 فیلم',callback_data='nt:type:movie'),B('📺 سریال',callback_data='nt:type:series')]]))
    elif step=='year': await say(c,'سال انتشار (عدد):',nav())
    elif step=='genre': await say(c,'ژانر را بفرست (مثلاً اکشن، درام، علمی‌تخیلی):',nav())
    elif step=='desc': await say(c,'توضیحات را بفرست (یا - ):',nav())
    elif step=='poster': await say(c,'پوستر را به‌صورت عکس بفرست:',nav([[B('⏭ بدون پوستر',callback_data='nt:skip')]]))
    elif step=='vmethod': await say(c,'منبع ویدیو را چطور ثبت کنیم؟',nav([[B('📎 ارسال فایل از گالری',callback_data='nt:vm:file')],[B('📤 فایل بزرگ (تا ۵ گیگ)',callback_data='nt:vm:big')],[B('🔗 ارسال لینک مستقیم',callback_data='nt:vm:link')],[B('⏭ بعداً',callback_data='nt:vm:none')]]))
    elif step=='video':
        if d.get('_method')=='big':
            tok=await asyncio.to_thread(upl.create,'flow',None,{'kind':f['kind'],'i':f['i'],'data':f['data'],'rp':f.get('rp',False),'movie_id':c.user_data.get('movie_id')})
            await say(c,'📤 <b>آپلود فایل بزرگ (تا ۵ گیگابایت)</b>\nدکمه زیر را بزن، فایل را از گالری انتخاب کن و تا پایان آپلود صفحه را باز نگه دار. بعد از اتمام، ربات خودکار ادامه می‌دهد.',nav([[B('📤 باز کردن صفحه آپلود',url=f'{SITE_URL}/upload.html?t={tok}')]]))
        elif d.get('_method')=='file': await say(c,'🎥 فایل ویدیو را بفرست.\n⚠️ ربات تلگرام فقط فایل‌های تا ۲۰ مگابایت را می‌تواند دریافت کند؛ برای فایل بزرگ‌تر از «لینک مستقیم» استفاده کن.',nav())
        else: await say(c,'🔗 لینک مستقیم ویدیو را بفرست (http یا https):',nav())
    elif step=='quality': await say(c,'برچسب کیفیت منبع را انتخاب کن.\nℹ️ این فقط برچسب دستی است و فایل به آن کیفیت تبدیل نمی‌شود.',nav([[B(x,callback_data='nt:q:'+x) for x in QUALS[:3]],[B(x,callback_data='nt:q:'+x) for x in QUALS[3:]],[B('بدون برچسب',callback_data='nt:q:none')]]))
    elif step=='season':
        m=db.collection('movies').document(c.user_data['movie_id']).get().to_dict() or {}
        last=max([int(e.get('season') or 1) for e in m.get('episodes',[])] or [1])
        await say(c,panel('افزودن قسمت',f"اثر: {esc(m.get('title'))}",'شماره فصل را انتخاب یا عدد بفرست:'),nav([[B(f'فصل {last}',callback_data=f'nt:season:{last}'),B(f'➕ فصل جدید ({last+1})',callback_data=f'nt:season:{last+1}')]],back=False))
    elif step=='skip': await say(c,'⏭ <b>رد کردن تریلر / تبلیغ</b>\nزمان شروع و پایان بخش تبلیغ را به‌صورت <code>شروع-پایان</code> بفرست؛ مثلاً <code>6:00-7:00</code>\nدر پلیر، هنگام رسیدن به این بازه دکمه «ردکردن تبلیغ» نمایش داده می‌شود و فیلم از ثانیه پایان ادامه می‌یابد.',nav([[B('⏭ تریلر/تبلیغ ندارد',callback_data='nt:skip')]]))
    elif step=='nexttime': await say(c,'⏱ <b>زمان نمایش دکمه «دیدن قسمت بعد»</b>\nدقیقه:ثانیه‌ای از همین قسمت که دکمه ظاهر شود را بفرست؛ مثلاً <code>41:30</code>',nav([[B('⏭ در پایان قسمت',callback_data='nt:skip')]]))
    elif step=='eposter': await say(c,'🖼 پوستر همین قسمت را به‌صورت عکس بفرست (در دکمه «قسمت بعد» دیده می‌شود):',nav([[B('⏭ از پوستر سریال استفاده شود',callback_data='nt:skip')]]))
    elif step=='etitle': await say(c,'عنوان قسمت را بفرست (مثلاً قسمت ۳):',nav())
    elif step=='preview':
        g=[('عنوان','title'),('انگلیسی','en'),('نوع','type'),('سال','year'),('ژانر','genre'),('توضیح','desc'),('پوستر','poster'),('ویدیو','vmethod'),('تبلیغ','skip')] if f['kind']=='movie' else [('عنوان','etitle'),('فصل','season'),('پوستر','eposter'),('ویدیو','vmethod'),('تبلیغ','skip'),('قسمت بعد','nexttime')]
        btns=[B('✏️ '+n,callback_data='nt:goto:'+k) for n,k in g]; rows=[btns[i:i+4] for i in range(0,len(btns),4)]
        await say(c,preview_text(f),InlineKeyboardMarkup([[B('✅ ثبت نهایی',callback_data='nt:save')],*rows,[B('↩️ مرحله قبل',callback_data='nt:back'),B('❌ لغو',callback_data='nt:cancel')]]))
    return FLOW
async def media_url(u,kind):
    """Download a Telegram media message into storage; returns URL or None (user already informed)."""
    m=u.message
    try:
        if kind=='photo' and m.photo: return await upload_telegram_file(u,m.photo[-1].file_id,'poster.jpg','image/jpeg')
        if kind=='photo' and m.document and (m.document.mime_type or '').startswith('image/'): return await upload_telegram_file(u,m.document.file_id,m.document.file_name or 'poster.jpg',m.document.mime_type)
        if kind=='video' and m.video: return await upload_telegram_file(u,m.video.file_id,'video.mp4','video/mp4')
        if kind=='video' and m.document and (m.document.mime_type or '').startswith('video/'): return await upload_telegram_file(u,m.document.file_id,m.document.file_name or 'video.mp4',m.document.mime_type)
    except Exception as e:
        log.warning('media download failed: %s: %s',type(e).__name__,str(e)[:150])
        big='too big' in str(e).lower()
        await m.reply_text(('❌ این فایل بیشتر از ۲۰ مگابایت است و ربات تلگرام نمی‌تواند آن را دریافت کند.\n📤 از گزینه «فایل بزرگ (تا ۵ گیگ)» استفاده کن.' if big else f'❌ دریافت یا ذخیره فایل ناموفق بود.\nعلت فنی: {type(e).__name__}: {str(e)[:150]}')); return None
    await m.reply_text('❌ نوع فایل درست نیست.'); return None
async def flow_input(u,c):
    if not await guard(u): return ConversationHandler.END
    f=c.user_data.get('flow')
    if not f: await u.message.reply_text('از منو شروع کن.',reply_markup=home_kb()); return ConversationHandler.END
    step=_step(c); d=f['data']; m=u.message; txt=(m.text or '').strip()
    if step in ('title','etitle'):
        if not txt or len(txt)>120: await m.reply_text('عنوان را به‌صورت متن (حداکثر ۱۲۰ نویسه) بفرست.'); return FLOW
        d['title']=txt
    elif step=='en': d['en']='' if txt=='-' else txt[:120]
    elif step=='year':
        if not txt.isdigit() or not 1880<=int(txt)<=2100: await m.reply_text('سال را عددی بین ۱۸۸۰ تا ۲۱۰۰ بفرست.'); return FLOW
        d['year']=int(txt)
    elif step=='genre':
        if not txt: await m.reply_text('ژانر را بنویس.'); return FLOW
        d['genre']=txt[:60]
    elif step=='desc': d['description']='' if txt=='-' else txt[:2000]
    elif step=='poster':
        url=await media_url(u,'photo')
        if url is None: return FLOW
        d['poster']=url
    elif step=='skip':
        m2=re.match(r'^\s*(\S+)\s*[-–—]\s*(\S+)\s*$',txt)
        a=parse_time(m2.group(1)) if m2 else None; b=parse_time(m2.group(2)) if m2 else None
        if a is None or b is None or b<=a: await m.reply_text('قالب درست نیست. مثال: 6:00-7:00 (پایان باید بعد از شروع باشد).'); return FLOW
        d['skip_start'],d['skip_end']=a,b
    elif step=='nexttime':
        a=parse_time(txt)
        if a is None: await m.reply_text('زمان را به‌صورت دقیقه:ثانیه بفرست؛ مثلاً 41:30'); return FLOW
        d['next_at']=a
    elif step=='eposter':
        url=await media_url(u,'photo')
        if url is None: return FLOW
        d['poster']=url
    elif step=='season':
        if not txt.isdigit() or not 1<=int(txt)<=99: await m.reply_text('شماره فصل را عددی بین ۱ تا ۹۹ بفرست.'); return FLOW
        d['season']=int(txt)
    elif step=='video':
        if d.get('_method')=='big':
            await m.reply_text('برای فایل بزرگ از دکمه «باز کردن صفحه آپلود» استفاده کن؛ یا با «مرحله قبل» روش را عوض کن.'); return FLOW
        if d.get('_method')=='link':
            if m.video or m.document or m.photo: await m.reply_text('روش «لینک» را انتخاب کرده‌ای؛ فایل لازم نیست. لینک را بفرست یا با «مرحله قبل» روش را عوض کن.'); return FLOW
            if not URL_RE.match(txt): await m.reply_text('لینک معتبر نیست؛ باید با http یا https شروع شود.'); return FLOW
            d['video']=txt
        else:
            if m.text: await m.reply_text('روش «فایل» را انتخاب کرده‌ای؛ فایل ویدیو را بفرست یا با «مرحله قبل» روش را عوض کن.'); return FLOW
            url=await media_url(u,'video')
            if url is None: return FLOW
            d['video']=url
    else: await m.reply_text('از دکمه‌های همین مرحله استفاده کن.'); return FLOW
    return await advance(c)
async def flow_cb(update,context,d):
    q=update.callback_query; f=context.user_data.get('flow'); parts=d.split(':')
    if parts[1]=='cancel': context.user_data.pop('flow',None); await q.edit_message_text('❎ لغو شد.',reply_markup=home_kb()); return ConversationHandler.END
    if not f: await q.edit_message_text('این مرحله منقضی شده است.',reply_markup=home_kb()); return ConversationHandler.END
    step=_step(context); data=f['data']; k=parts[1]
    await q.edit_message_reply_markup(None)
    if k=='back': return await go(context,-1)
    if k=='type' and step=='type': data['type']=parts[2]
    elif k=='vm' and step=='vmethod': data['_method']=parts[2]; 
    elif k=='q' and step=='quality': data['quality']='' if parts[2]=='none' else parts[2]
    elif k=='skip' and step in ('poster','eposter'): data['poster']=''
    elif k=='skip' and step=='skip': data.pop('skip_start',None); data.pop('skip_end',None)
    elif k=='skip' and step=='nexttime': data.pop('next_at',None)
    elif k=='season' and step=='season': data['season']=int(parts[2])
    elif k=='goto': f['i']=STEPS[f['kind']].index(parts[2]); f['rp']=True; return await ask(context)
    elif k=='save': return await flow_save(update,context)
    else: await context.bot.send_message(ADMIN_CHAT_ID,'این دکمه مربوط به مرحله قبلی است.'); return await ask(context)
    return await advance(context)
async def flow_save(update,context):
    f=context.user_data.pop('flow'); d=f['data']; q=d.get('quality') or ''; url=d.get('video','')
    qs={q:url} if (q and url) else {}
    try:
        if f['kind']=='movie':
            doc={'title':d['title'],'en':d.get('en',''),'type':d['type'],'year':d['year'],'genre':d['genre'],'description':d.get('description',''),'poster':d.get('poster',''),'video':url,'quality':q,'qualitySources':qs,'episodes':[],'created_at':utcnow()}
            if d.get('skip_start') is not None: doc['skip_start'],doc['skip_end']=d['skip_start'],d['skip_end']
            ref=db.collection('movies').document(); ref.set(doc); text=f'✅ اثر «{esc(d["title"])}» ثبت شد.\nشناسه: <code>{ref.id}</code>'
        else:
            mref=db.collection('movies').document(context.user_data['movie_id']); old=(mref.get().to_dict() or {}).get('episodes') or []
            number=sum(1 for e in old if int(e.get('season') or 1)==int(d['season']))+1
            ep={'season':d['season'],'number':number,'title':d['title'],'videoUrl':url,'quality':q,'qualitySources':qs}
            for k in ('poster','skip_start','skip_end','next_at'):
                if d.get(k) not in (None,''): ep[k]=d[k]
            mref.update({'episodes':firestore.ArrayUnion([ep])}); text='✅ قسمت ثبت شد.'
        await say(context,text,back())
    except Exception as e:
        log.warning('flow save failed: %s',type(e).__name__); await say(context,'❌ ثبت انجام نشد؛ دوباره تلاش کن.',back())
    return ConversationHandler.END
def _ep_update(mid,i,**ch):
    ref=db.collection('movies').document(mid); m=ref.get().to_dict() or {}; eps=m.get('episodes') or []
    if not 0<=i<len(eps): return False
    eps[i]={**eps[i],**ch}; ref.update({'episodes':eps}); return True
async def edit_source(u,c,text_or_none):
    """Handles 'ep_edit' (episode title/source) and 'edit_q' (add a quality source). Returns True if handled."""
    ee=c.user_data.get('ep_edit'); eq=c.user_data.get('edit_q'); m=u.message
    if not (ee or eq): return False
    wants_title=bool(ee and ee['field']=='title')
    if wants_title:
        if not text_or_none: await m.reply_text('عنوان را به‌صورت متن بفرست.'); return True
        c.user_data.pop('ep_edit'); _ep_update(c.user_data['movie_id'],ee['i'],title=text_or_none[:120]); await m.reply_text('✅ عنوان قسمت ثبت شد.',reply_markup=back()); return True
    url=None
    if text_or_none is not None:
        if not URL_RE.match(text_or_none): await m.reply_text('لینک معتبر نیست؛ باید با http یا https شروع شود.'); return True
        url=text_or_none
    else:
        url=await media_url(u,'video')
        if url is None: return True
    if eq:
        c.user_data.pop('edit_q'); mid=c.user_data['movie_id']; db.collection('movies').document(mid).update({f'qualitySources.{eq}':url}); await m.reply_text(f'✅ منبع کیفیت {eq} ثبت شد.',reply_markup=back()); return True
    c.user_data.pop('ep_edit')
    if ee['field']=='video': _ep_update(c.user_data['movie_id'],ee['i'],videoUrl=url)
    await m.reply_text('✅ منبع قسمت تغییر کرد.',reply_markup=back()); return True
async def add_plan_name(u,c):c.user_data['plan']={'name':u.message.text.strip()};await u.message.reply_text('مدت پلن به روز:');return PLAN_DAYS
async def add_plan_days(u,c):
    try:d=int(u.message.text.strip());assert d>0
    except:await u.message.reply_text('روز باید عدد مثبت باشد.');return PLAN_DAYS
    c.user_data['plan']['days']=d;await u.message.reply_text('قیمت به تومان:');return PLAN_PRICE
async def add_plan_price(u,c):
    try:p=int(u.message.text.strip());assert p>=0
    except:await u.message.reply_text('قیمت باید عدد معتبر باشد.');return PLAN_PRICE
    x=c.user_data.pop('plan');x['price']=p;db.collection('plans').document().set(x);await u.message.reply_text('✅ پلن ذخیره شد.',reply_markup=back());return ConversationHandler.END
async def handle_text(u,c):
    if not await guard(u):return ConversationHandler.END
    val=(u.message.text or '').strip()
    if await edit_source(u,c,val): return ConversationHandler.END
    tid=None; rt=u.message.reply_to_message
    if rt:
        m=db.collection('ticket_tg').document(str(rt.message_id)).get()
        if m.exists: tid=(m.to_dict() or {}).get('tid')
    if not tid: tid=c.user_data.pop('reply_ticket',None)
    if tid:
        try: tk.post_admin_message(tid,val); await u.message.reply_text(f'✅ پاسخ فقط به تیکت {tid} و همان کاربر ثبت شد.',reply_markup=back())
        except tk.TicketError as e: await u.message.reply_text('❌ '+e.msg)
        return ConversationHandler.END
    if 'plan_edit' in c.user_data:
        edit=c.user_data.pop('plan_edit'); field=edit['field']; value=val
        if field in ('days','price'):
            try:value=int(val); assert value>0 if field=='days' else value>=0
            except: await u.message.reply_text('مقدار عددی معتبر وارد کن.'); return ConversationHandler.END
        db.collection('plans').document(edit['id']).update({field:value}); await u.message.reply_text('✅ پلن به‌روزرسانی شد.',reply_markup=back()); return ConversationHandler.END
    if 'setting' in c.user_data:
        field=c.user_data.pop('setting')
        if field=='card_number' and not re.fullmatch(r'[0-9۰-۹ -]{16,23}',val):await u.message.reply_text('شماره کارت معتبر نیست.');return ConversationHandler.END
        db.collection('settings').document('main').set({field:val},merge=True);await u.message.reply_text('✅ تنظیم ذخیره شد.',reply_markup=back());return ConversationHandler.END
    if c.user_data.get('mode')=='search':
        c.user_data.pop('mode',None);q=val.casefold();docs=list(db.collection('movies').stream());found=[x for x in docs if q in (x.to_dict() or {}).get('title','').casefold() or q in (x.to_dict() or {}).get('en','').casefold()]
        rows=[[InlineKeyboardButton((x.to_dict() or {}).get('title',x.id),callback_data='movie:'+x.id)] for x in found[:30]] or [[InlineKeyboardButton('نتیجه‌ای نیست',callback_data='home')]]
        await u.message.reply_text(f'نتایج: {len(found)}',reply_markup=InlineKeyboardMarkup(rows));return ConversationHandler.END
    mid=c.user_data.get('movie_id');edit=c.user_data.pop('edit',None)
    if mid and edit:
        ref=db.collection('movies').document(mid)
        if edit=='episode':ref.update({'episodes':firestore.ArrayUnion([{'title':val,'videoUrl':''}])})
        else:ref.update({edit:val})
        await u.message.reply_text('✅ تغییر ثبت شد.',reply_markup=back());return ConversationHandler.END
    await u.message.reply_text('از منوی ربات گزینه‌ای انتخاب کن.',reply_markup=home_kb());return ConversationHandler.END
async def handle_media(u,c):
    if not await guard(u):return
    if await edit_source(u,c,None): return ConversationHandler.END
    mid=c.user_data.get('movie_id');edit=c.user_data.pop('edit',None)
    if not mid or edit not in ('poster','video'):return await u.message.reply_text('برای تغییر رسانه ابتدا اثر را از فهرست انتخاب کن.')
    msg=u.message
    if msg.photo:file_id=msg.photo[-1].file_id;name='poster.jpg';mime='image/jpeg'
    elif msg.document:file_id=msg.document.file_id;name=msg.document.file_name or 'media.bin';mime=msg.document.mime_type or 'application/octet-stream'
    elif msg.video:file_id=msg.video.file_id;name='video.mp4';mime='video/mp4'
    else:return await msg.reply_text('فایل قابل قبول ارسال کن.')
    if edit=='poster' and not mime.startswith('image/'):return await msg.reply_text('برای پوستر فقط تصویر بفرست.')
    if edit=='video' and not mime.startswith('video/'):return await msg.reply_text('برای ویدیو فقط فایل ویدیویی بفرست.')
    url=await upload_telegram_file(u,file_id,name,mime);db.collection('movies').document(mid).update({edit:url});await msg.reply_text('✅ فایل در فضای ذخیره‌سازی قرار گرفت و سایت به‌روزرسانی شد.',reply_markup=back())
async def cancel(u,c):
    for k in ('reply_ticket','flow','ep_edit','edit_q','edit','setting','plan_edit'): c.user_data.pop(k,None)
    await u.message.reply_text('❎ لغو شد.',reply_markup=home_kb());return ConversationHandler.END

app=Application.builder().token(BOT_TOKEN).read_timeout(120).write_timeout(120).connect_timeout(30).pool_timeout(30).build()
conv=ConversationHandler(entry_points=[CallbackQueryHandler(callback_conversation)],states={FLOW:[MessageHandler((filters.TEXT&~filters.COMMAND)|filters.PHOTO|filters.VIDEO|filters.Document.ALL,flow_input)],PLAN_NAME:[MessageHandler(filters.TEXT&~filters.COMMAND,add_plan_name)],PLAN_DAYS:[MessageHandler(filters.TEXT&~filters.COMMAND,add_plan_days)],PLAN_PRICE:[MessageHandler(filters.TEXT&~filters.COMMAND,add_plan_price)],VALUE:[MessageHandler(filters.PHOTO|filters.VIDEO|filters.Document.ALL,handle_media),MessageHandler(filters.TEXT&~filters.COMMAND,handle_text)]},fallbacks=[CommandHandler('cancel',cancel),CallbackQueryHandler(callback_conversation)],per_chat=True,per_user=True)
app.add_handler(CommandHandler('start',start));app.add_handler(conv);app.add_handler(CallbackQueryHandler(menu_cb));app.add_handler(MessageHandler(filters.PHOTO|filters.VIDEO|filters.Document.ALL,handle_media));app.add_handler(MessageHandler(filters.TEXT&~filters.COMMAND,handle_text))
if __name__ == '__main__':
    if not BOT_TOKEN or not ADMIN_CHAT_ID:
        raise SystemExit('BOT_TOKEN و ADMIN_CHAT_ID را در Environment هاست تنظیم کن.')
    log.info('ISTANET admin bot started')
    app.run_polling(allowed_updates=Update.ALL_TYPES)
