"""ISTANET single-service app: website, API and Telegram webhook."""
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
import hmac
import mimetypes
import os
import re
import uuid
import asyncio
import logging

from fastapi import FastAPI, HTTPException, Header, UploadFile, File, Form, Request
from fastapi.responses import RedirectResponse, JSONResponse
import time, collections
import zarinpal
import uploads as up
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from firebase_admin import auth, firestore
from telegram import Bot, InputFile, InlineKeyboardButton, InlineKeyboardMarkup, Update

from config import BOT_TOKEN, ADMIN_CHAT_ID, ALLOWED_ORIGINS
from common import db, public_media
from bot import app as telegram_app, send_receipt_to_admin, notify_ticket, upload_done
import downloads as dl
import tickets as tk
from pydantic import BaseModel, Field

log = logging.getLogger('istanet.server')

SITE_ROOT = Path(__file__).resolve().parent.parent
WEBHOOK_PATH = "/telegram/webhook"
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "").strip()
PUBLIC_BASE_URL = (os.getenv("PUBLIC_BASE_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").rstrip("/")

BOT_READY = False
_tasks = set()

async def _storage_cors():
    """Best effort: allow the site origin to upload straight to Storage (resumable uploads)."""
    try:
        import storage_backend as sb
        if sb.enabled():
            await asyncio.to_thread(sb.setup_cors, [o for o in {PUBLIC_BASE_URL, "https://istanet.onrender.com", "https://testistanet.onrender.com"} if o]); return
        from common import bucket
        origins = [o for o in {PUBLIC_BASE_URL, "https://istanet.onrender.com", "https://testistanet.onrender.com"} if o]
        def _do():
            bucket.cors = [{"origin": origins, "method": ["GET", "HEAD", "PUT", "POST", "OPTIONS"],
                            "responseHeader": ["Content-Type", "Content-Range", "Range", "x-goog-resumable"], "maxAgeSeconds": 3600}]
            bucket.patch()
        await asyncio.to_thread(_do)
    except Exception as e:
        log.warning("storage CORS setup skipped: %s", type(e).__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup problems must never take the whole site/API down; they disable only the bot and are logged + shown on /health."""
    global BOT_READY
    problem = None
    if not BOT_TOKEN or not ADMIN_CHAT_ID: problem = "BOT_TOKEN و ADMIN_CHAT_ID تنظیم نشده‌اند"
    elif not WEBHOOK_SECRET: problem = "WEBHOOK_SECRET تنظیم نشده است"
    elif not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", WEBHOOK_SECRET): problem = "WEBHOOK_SECRET فقط باید شامل حروف انگلیسی، عدد، - و _ باشد"
    elif not PUBLIC_BASE_URL: problem = "PUBLIC_BASE_URL/RENDER_EXTERNAL_URL مشخص نیست"
    if problem: log.error("Telegram bot disabled: %s", problem)
    else:
        try:
            await telegram_app.initialize(); await telegram_app.start()
            await telegram_app.bot.set_webhook(url=f"{PUBLIC_BASE_URL}{WEBHOOK_PATH}", secret_token=WEBHOOK_SECRET,
                                               allowed_updates=Update.ALL_TYPES, drop_pending_updates=False)
            BOT_READY = True
        except Exception as e:
            log.error("Telegram bot startup failed (%s): check BOT_TOKEN / WEBHOOK_SECRET", type(e).__name__)
    t = asyncio.create_task(_storage_cors()); _tasks.add(t); t.add_done_callback(_tasks.discard)
    try:
        yield
    finally:
        if BOT_READY:
            try: await telegram_app.stop(); await telegram_app.shutdown()
            except Exception: pass

api = FastAPI(title="ISTANET", docs_url=None, redoc_url=None, lifespan=lifespan)

_hits = collections.defaultdict(collections.deque)
@api.middleware("http")
async def rate_limit(request: Request, call_next):
    if request.url.path.startswith("/api/") or request.url.path == WEBHOOK_PATH:
        if request.url.path != WEBHOOK_PATH:
            ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "?")).split(",")[0].strip()
            q = _hits[ip]; now = time.monotonic()
            while q and q[0] < now - 60: q.popleft()
            if len(q) >= 150: return JSONResponse({"detail": "درخواست‌ها زیاد است؛ کمی بعد تلاش کن"}, status_code=429)
            q.append(now)
            if len(_hits) > 5000: _hits.clear()
    try:
        return await call_next(request)
    except Exception:
        log.exception("unhandled error on %s", request.url.path)
        return JSONResponse({"detail": "خطای داخلی سرور؛ دوباره تلاش کن"}, status_code=500)

# CORS is added LAST so it is the outermost layer: even 429/500 answers carry CORS headers (no opaque 'Failed to fetch').
api.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type", "X-Telegram-Bot-Api-Secret-Token"],
)

async def verified_user(authorization: str | None):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "ورود لازم است")
    try:
        return auth.verify_id_token(authorization[7:])
    except Exception:
        raise HTTPException(401, "توکن ورود نامعتبر است")

@api.get("/health")
def health():
    return {"ok": True, "service": "istanet-single-service", "bot": BOT_READY}

@api.post(WEBHOOK_PATH)
async def telegram_webhook(request: Request, x_telegram_bot_api_secret_token: str | None = Header(default=None)):
    if not WEBHOOK_SECRET or not x_telegram_bot_api_secret_token or not hmac.compare_digest(x_telegram_bot_api_secret_token, WEBHOOK_SECRET):
        raise HTTPException(403, "Forbidden")
    if not BOT_READY: raise HTTPException(503, "bot disabled")
    payload = await request.json()
    update = Update.de_json(payload, telegram_app.bot)
    async def _run():
        try: await telegram_app.process_update(update)
        except Exception: log.exception("update processing failed")
    t = asyncio.create_task(_run()); _tasks.add(t); t.add_done_callback(_tasks.discard)   # answer Telegram immediately; long jobs must not trigger retries
    return {"ok": True}

@api.get("/api/catalog")
def catalog():
    rows = [{"id": d.id, **(d.to_dict() or {})} for d in db.collection("movies").stream()]
    rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)     # newest first
    return JSONResponse(jsonable_encoder(rows), headers={"Cache-Control": "no-store"})

@api.get("/api/plans")
def plans():
    docs = db.collection("plans").stream()
    return [{"id": d.id, **(d.to_dict() or {})} for d in docs]

@api.get("/api/payment-settings")
def payment_settings():
    s = db.collection("settings").document("main").get().to_dict() or {}
    return {"card_number": s.get("card_number", ""), "card_owner": s.get("card_owner", ""), "payment_instructions": s.get("payment_instructions", "")}

@api.get("/api/me")
async def me(authorization: str | None = Header(default=None)):
    u = await verified_user(authorization)
    doc = db.collection("users").document(u["uid"]).get()
    data = doc.to_dict() or {"status": "free"}
    expiry = data.get("expires_at")
    active = bool(data.get("status") == "active" and expiry and expiry > datetime.now(timezone.utc))
    return {"uid": u["uid"], "email": u.get("email"), "language": data.get("language"), "subscription": {**data, "active": active}}

class LangReq(BaseModel):
    language: str = Field(pattern=r"^(fa|en|de|zh)$")

@api.post("/api/me/language")
async def set_language(req: LangReq, authorization: str | None = Header(default=None)):
    u = await verified_user(authorization)
    db.collection("users").document(u["uid"]).set({"language": req.language}, merge=True)
    return {"ok": True, "language": req.language}

# ---------- online payment (ZarinPal; disabled until configured) ----------
@api.get("/api/payments/config")
def payments_config():
    return {"online": zarinpal.enabled(), "card_to_card": not zarinpal.enabled()}

class PayReq(BaseModel):
    plan_id: str = Field(min_length=1, max_length=128)

@api.post("/api/payments/zarinpal/start")
async def zp_start(req: PayReq, authorization: str | None = Header(default=None)):
    if not zarinpal.enabled(): raise HTTPException(503, "پرداخت آنلاین فعال نیست")
    u = await verified_user(authorization)
    if not u.get("email_verified"): raise HTTPException(403, "ابتدا ایمیل حساب را تأیید کن")
    try: url = await zarinpal.start(u["uid"], u.get("email", ""), req.plan_id, f"{PUBLIC_BASE_URL}/api/payments/zarinpal/callback")
    except ValueError: raise HTTPException(400, "پلن نامعتبر است")
    except Exception: log.exception("zarinpal start failed"); raise HTTPException(502, "ایجاد تراکنش ناموفق بود")
    return {"url": url}

@api.get("/api/payments/zarinpal/callback")
async def zp_callback(Authority: str = "", Status: str = ""):
    if not zarinpal.enabled() or not re.fullmatch(r"[A-Za-z0-9]{10,64}", Authority): return RedirectResponse("/?pay=failed")
    try: res = await zarinpal.callback(Authority, Status)
    except Exception: log.exception("zarinpal verify failed"); res = "failed"
    return RedirectResponse("/?pay=" + ("ok" if res in ("paid", "already") else "failed"))

@api.post("/api/receipts")
async def upload_receipt(
    authorization: str | None = Header(default=None),
    plan_id: str = Form(...),
    transfer_reference: str = Form(""),
    note: str = Form(""),
    receipt: UploadFile = File(...),
):
    u = await verified_user(authorization)
    if not u.get("email_verified"):
        raise HTTPException(403, "ابتدا ایمیل حساب را تأیید کن")
    if not BOT_TOKEN or not ADMIN_CHAT_ID:
        raise HTTPException(503, "سرویس بررسی رسید هنوز راه‌اندازی نشده است")
    plan_doc = db.collection("plans").document(plan_id).get()
    if not plan_doc.exists:
        raise HTTPException(404, "پلن انتخاب‌شده وجود ندارد")
    plan = plan_doc.to_dict() or {}
    content = await receipt.read()
    if not content or len(content) > 19 * 1024 * 1024:
        raise HTTPException(413, "حجم رسید باید حداکثر ۱۹ مگابایت باشد")
    ctype = receipt.content_type or mimetypes.guess_type(receipt.filename or "")[0] or ""
    if ctype not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(415, "رسید باید JPG، PNG یا WEBP باشد")
    valid_image = (
        (ctype == "image/jpeg" and content.startswith(b"\xff\xd8\xff"))
        or (ctype == "image/png" and content.startswith(b"\x89PNG\r\n\x1a\n"))
        or (ctype == "image/webp" and content[:4] == b"RIFF" and content[8:12] == b"WEBP")
    )
    if not valid_image:
        raise HTTPException(415, "محتوای فایل تصویر معتبر نیست")
    rid = uuid.uuid4().hex
    record = {
        "uid": u["uid"], "email": u.get("email", ""), "plan_id": plan_id,
        "plan_name": plan.get("name", ""), "amount": int(plan.get("price", 0)),
        "days": int(plan.get("days", 0)),
        "transfer_reference": transfer_reference[:120], "note": note[:500],
        "status": "pending", "created_at": datetime.now(timezone.utc),
        "telegram_status": "pending",
    }
    # Store only order metadata in Firestore; send the image directly to Telegram.
    db.collection("receipts").document(rid).set(record)
    sent = await send_receipt_to_admin(
        rid, file_bytes=content, filename=Path(receipt.filename or "receipt.jpg").name
    )
    if not sent:
        # Do not leave an unreviewable pending order when Telegram did not receive the image.
        db.collection("receipts").document(rid).delete()
        raise HTTPException(502, "ارسال رسید به تلگرام ناموفق بود؛ لطفاً دوباره تلاش کن")
    return {
        "ok": True, "receipt_id": rid, "status": "pending", "telegram_sent": True,
        "message": "رسید ثبت شد و تصویر برای مدیر در تلگرام ارسال شد.",
    }

@api.post("/api/receipts/{rid}/retry")
async def retry_receipt(rid: str, authorization: str | None = Header(default=None)):
    u = await verified_user(authorization)
    snap = db.collection("receipts").document(rid).get(); r = snap.to_dict() or {}
    if not snap.exists or r.get("uid") != u["uid"]: raise HTTPException(404, "سفارش پیدا نشد")
    if r.get("status") != "pending" or r.get("telegram_status") == "sent":
        return {"ok": True, "telegram_sent": r.get("telegram_status") == "sent"}
    sent = await send_receipt_to_admin(rid)
    return {"ok": True, "telegram_sent": sent,
            "message": "تصویر قبلی برای ارسال مجدد ذخیره نشده؛ لطفاً رسید را دوباره از بخش خرید ارسال کن." if not sent else "رسید دوباره ارسال شد."}

@api.get("/api/orders")
async def orders(authorization: str | None = Header(default=None)):
    u = await verified_user(authorization)
    rows = []
    for d in db.collection("receipts").where("uid", "==", u["uid"]).limit(50).stream():
        r = d.to_dict() or {}
        rows.append({"id": d.id, "plan_name": r.get("plan_name"), "amount": r.get("amount"), "status": r.get("status"),
                     "telegram_status": r.get("telegram_status"),
                     "created_at": r["created_at"].isoformat() if r.get("created_at") else None})
    for d in db.collection("orders").where("uid", "==", u["uid"]).limit(50).stream():
        r = d.to_dict() or {}
        rows.append({"id": d.id, "plan_name": r.get("plan_name"), "amount": r.get("amount"), "status": {"paid": "approved", "created": "pending"}.get(r.get("status"), r.get("status")),
                     "method": "online", "created_at": r["created_at"].isoformat() if r.get("created_at") else None})
    return sorted(rows, key=lambda x: x["created_at"] or "", reverse=True)

# ---------- downloads (token → Telegram bot) ----------
class DlReq(BaseModel):
    title_id: str = Field(min_length=1, max_length=128)
    episode: int | None = Field(default=None, ge=0, le=5000)
    quality: str = Field(default="", max_length=16)

def _dl_call(fn, *a):
    try: return fn(*a)
    except dl.DownloadError as e: raise HTTPException(e.status, e.msg)

@api.get("/api/download/options")
async def download_options(title_id: str, episode: int | None = None, authorization: str | None = Header(default=None)):
    u = await verified_user(authorization)
    return await asyncio.to_thread(_dl_call, dl.options, u["uid"], title_id, episode)

@api.post("/api/download/token")
async def download_token(req: DlReq, authorization: str | None = Header(default=None)):
    u = await verified_user(authorization)
    r = await asyncio.to_thread(_dl_call, dl.create_token, u["uid"], req.title_id, req.episode, req.quality)
    return {"link": r["link"], "expires_in": r["expires_in"], "download_id": r["download_id"]}

# ---------- support tickets ----------
class TicketReq(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    ticket_id: str | None = Field(default=None, max_length=16, pattern=r"^T-[0-9A-F]{6}$")
    subject: str = Field(default="", max_length=80)
    download: dict | None = None

def _tk_call(fn, *a, **kw):
    try: return fn(*a, **kw)
    except tk.TicketError as e: raise HTTPException(e.status, e.msg)

@api.post("/api/tickets")
async def ticket_post(req: TicketReq, authorization: str | None = Header(default=None)):
    u = await verified_user(authorization)
    ref = None
    if req.download and isinstance(req.download.get("title_id"), str) and req.download.get("quality") in (*dl.QUALITIES, "original"):
        ref = {"title_id": req.download["title_id"][:128], "episode": req.download.get("episode") if isinstance(req.download.get("episode"), int) else None, "quality": req.download["quality"]}
    tid, mid, t, dup = await asyncio.to_thread(_tk_call, tk.post_user_message, u["uid"], u.get("email", ""), req.message, req.ticket_id, req.subject, ref)
    sent = True
    if not dup: sent = await notify_ticket(tid, t, req.message.strip())
    return {"ok": True, "ticket_id": tid, "duplicate": dup, "telegram_sent": sent}

@api.get("/api/tickets")
async def ticket_list(authorization: str | None = Header(default=None)):
    u = await verified_user(authorization)
    return await asyncio.to_thread(tk.list_for_user, u["uid"])

@api.get("/api/tickets/{ticket_id}")
async def ticket_get(ticket_id: str, authorization: str | None = Header(default=None)):
    u = await verified_user(authorization)
    return await asyncio.to_thread(_tk_call, tk.detail_for_user, u["uid"], ticket_id)

# ---------- large admin uploads (direct to Storage) ----------
class UpInit(BaseModel):
    token: str = Field(min_length=20, max_length=64)
    filename: str = Field(max_length=200)
    content_type: str = Field(max_length=100)
    size: int

class UpDone(BaseModel):
    token: str = Field(min_length=20, max_length=64)
    parts: list[dict] | None = None

class UpParts(BaseModel):
    token: str = Field(min_length=20, max_length=64)
    numbers: list[int] = Field(max_length=200)

def _up_call(fn, *a):
    try: return fn(*a)
    except up.UploadError as e: raise HTTPException(e.status, e.msg)

@api.post("/api/upload/init")
async def upload_init(req: UpInit, request: Request):
    origin = request.headers.get("origin") or PUBLIC_BASE_URL
    return await asyncio.to_thread(_up_call, up.init, req.token, req.filename, req.content_type, req.size, origin)

@api.post("/api/upload/parts")
async def upload_parts(req: UpParts):
    return await asyncio.to_thread(_up_call, up.part_urls, req.token, req.numbers)

@api.get("/media/{key:path}")
def media(key: str):
    """Private S3 objects are served through a short-lived presigned redirect (Range/seek works on the target)."""
    import storage_backend as sb
    if not sb.enabled() or not key.startswith("catalog/") or ".." in key: raise HTTPException(404, "not found")
    return RedirectResponse(sb.presign_get(key), status_code=302, headers={"Cache-Control": "no-store"})

@api.post("/api/upload/complete")
async def upload_complete(req: UpDone):
    d = await asyncio.to_thread(_up_call, up.complete, req.token, req.parts)
    if BOT_READY and not d.get('_already'):
        t = asyncio.create_task(upload_done(d)); _tasks.add(t); t.add_done_callback(_tasks.discard)
    return {"ok": True}

# Serve the existing site from the same process and domain, after API routes.
api.mount("/", StaticFiles(directory=str(SITE_ROOT), html=True), name="site")
