"""Single-use, expiring, server-validated download tokens delivered through the Telegram bot."""
import hashlib, os, re, secrets
from datetime import timedelta
from firebase_admin import firestore
from common import db, utcnow, subscription_state

QUALITIES = ('144p', '240p', '360p', '480p', '720p', '1080p')
TOKEN_TTL = timedelta(minutes=15)
TOKEN_RE = re.compile(r'^[A-Za-z0-9_-]{20,64}$')       # Telegram deep-link payload charset (max 64)
BOT_USERNAME = os.getenv('BOT_USERNAME', 'ISTANET_BOT').lstrip('@')
COL = 'download_tokens'

class DownloadError(Exception):
    def __init__(self, status, msg):
        super().__init__(msg); self.status = status; self.msg = msg

def _hash(token): return hashlib.sha256(token.encode()).hexdigest()

def _node(title_id, episode):
    snap = db.collection('movies').document(title_id).get()
    if not snap.exists: raise DownloadError(404, 'این اثر در سرور پیدا نشد')
    m = snap.to_dict() or {}
    if episode is None: return m, m, m.get('title', '')
    eps = m.get('episodes') or []
    if not isinstance(episode, int) or not 0 <= episode < len(eps): raise DownloadError(404, 'قسمت پیدا نشد')
    return m, eps[episode], f"{m.get('title','')} - {eps[episode].get('title','')}"

def sources(title_id, episode=None):
    """Real sources only: quality -> url. A single plain link is offered as 'original' (no fake quality)."""
    _, node, title = _node(title_id, episode)
    qs = {k: v for k, v in (node.get('qualitySources') or {}).items() if k in QUALITIES and v}
    out = {k: qs[k] for k in QUALITIES if k in qs}
    single = node.get('video') or node.get('videoUrl')
    if single and not out: out['original'] = single
    return title, out

def options(uid, title_id, episode=None):
    active, _ = subscription_state(uid)
    if not active: raise DownloadError(403, 'برای دانلود، اشتراک فعال لازم است')
    title, src = sources(title_id, episode)
    if not src: raise DownloadError(404, 'برای این اثر منبع دانلود ثبت نشده است')
    return {'title': title, 'qualities': list(src.keys())}

def create_token(uid, title_id, episode, quality, issued_by='user'):
    active, _ = subscription_state(uid)
    if not active: raise DownloadError(403, 'اشتراک فعال لازم است')
    _, src = sources(title_id, episode)
    if quality not in src: raise DownloadError(400, 'این کیفیت برای اثر موجود نیست')
    now = utcnow()
    recent = [d for d in db.collection(COL).where('uid', '==', uid).limit(60).stream()
              if (d.to_dict().get('created_at') or now) > now - timedelta(minutes=10)]
    if issued_by == 'user' and len(recent) >= 10: raise DownloadError(429, 'درخواست‌های دانلود زیاد است؛ کمی بعد تلاش کن')
    token = secrets.token_urlsafe(24)               # 32 chars, unguessable
    db.collection(COL).document(_hash(token)).set({
        'uid': uid, 'title_id': title_id, 'episode': episode, 'quality': quality,
        'created_at': now, 'expires_at': now + TOKEN_TTL, 'used': False, 'issued_by': issued_by})
    return {'token': token, 'link': f'https://t.me/{BOT_USERNAME}?start={token}', 'expires_in': int(TOKEN_TTL.total_seconds()), 'download_id': _hash(token)[:24]}

@firestore.transactional
def _consume(tx, ref, chat_id):
    snap = ref.get(transaction=tx)
    if not snap.exists: return 'invalid', None
    d = snap.to_dict() or {}
    if d.get('used'): return 'used', d
    if d['expires_at'] < utcnow(): return 'expired', d
    tx.update(ref, {'used': True, 'used_at': utcnow(), 'used_by_chat': chat_id, 'delivery': 'pending'})
    return 'ok', d

def consume(token, chat_id):
    """Atomic single use. Returns (status, data) with status ok/invalid/used/expired."""
    if not TOKEN_RE.match(token or ''): return 'invalid', None
    ref = db.collection(COL).document(_hash(token))
    status, d = _consume(db.transaction(), ref, chat_id)
    if d is not None: d = {**d, '_id': ref.id}
    return status, d

def resolve_for_delivery(d):
    """Re-validate subscription at delivery time and return (title, url)."""
    active, _ = subscription_state(d['uid'])
    if not active: raise DownloadError(403, 'اشتراک این حساب فعال نیست')
    title, src = sources(d['title_id'], d.get('episode'))
    url = src.get(d['quality'])
    if not url: raise DownloadError(404, 'منبع این کیفیت دیگر موجود نیست')
    return title, url

def mark_delivery(doc_id, status, err=''):
    db.collection(COL).document(doc_id).update({'delivery': status, 'delivery_error': err[:120], 'delivered_at': utcnow()})
