"""Support tickets stored in Firestore: tickets/{id} with messages subcollection."""
import re, secrets
from datetime import timedelta
from firebase_admin import firestore
from common import db, utcnow

MAX_LEN, MIN_LEN = 2000, 2
RATE_MAX, RATE_WINDOW = 5, timedelta(minutes=10)

class TicketError(Exception):
    def __init__(self, status, msg): super().__init__(msg); self.status = status; self.msg = msg

def clean(text):
    t = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', str(text or '')).strip()
    if len(t) < MIN_LEN: raise TicketError(400, 'پیام خیلی کوتاه است')
    if len(t) > MAX_LEN: raise TicketError(400, f'پیام نباید بیش از {MAX_LEN} نویسه باشد')
    return t

@firestore.transactional
def _rate(tx, ref):
    now = utcnow(); snap = ref.get(transaction=tx)
    times = [t for t in ((snap.to_dict() or {}).get('times') or []) if t > now - RATE_WINDOW]
    if len(times) >= RATE_MAX: return False
    tx.set(ref, {'times': times + [now]}); return True

def post_user_message(uid, email, text, ticket_id=None, subject='', download_ref=None):
    text = clean(text)
    if not _rate(db.transaction(), db.collection('ticket_rate').document(uid)):
        raise TicketError(429, 'تعداد پیام‌ها زیاد است؛ چند دقیقه بعد دوباره تلاش کن')
    if ticket_id:
        ref = db.collection('tickets').document(ticket_id); t = ref.get().to_dict()
        if not t or t.get('uid') != uid: raise TicketError(404, 'تیکت پیدا نشد')
        if t.get('status') != 'open': raise TicketError(409, 'این تیکت بسته است؛ تیکت جدید بساز')
        last = [m.to_dict() for m in ref.collection('messages').order_by('ts', direction=firestore.Query.DESCENDING).limit(1).stream()]
        if last and last[0].get('from') == 'user' and last[0].get('text') == text and (utcnow() - last[0]['ts']).total_seconds() < 60:
            return ticket_id, None, t, True       # duplicate request
        new = False
    else:
        ticket_id = 'T-' + secrets.token_hex(3).upper()
        ref = db.collection('tickets').document(ticket_id)
        t = {'uid': uid, 'email': email or '', 'subject': (subject or text)[:80], 'status': 'open', 'created_at': utcnow(),
             'download_ref': download_ref, 'unread_user': 0}
        new = True
    t.update({'updated_at': utcnow()})
    ref.set(t, merge=True)
    mref = ref.collection('messages').document()
    mref.set({'from': 'user', 'text': text, 'ts': utcnow()})
    return ticket_id, mref.id, {**t, '_new': new}, False

def post_system_ticket(uid, email, text, download_ref=None):
    ticket_id = 'T-' + secrets.token_hex(3).upper(); ref = db.collection('tickets').document(ticket_id)
    t = {'uid': uid, 'email': email or '', 'subject': 'مشکل در ارسال دانلود', 'status': 'open', 'created_at': utcnow(),
         'updated_at': utcnow(), 'download_ref': download_ref, 'unread_user': 1}
    ref.set(t); ref.collection('messages').document().set({'from': 'system', 'text': text, 'ts': utcnow()})
    return ticket_id, {**t, '_new': True}

def post_admin_message(ticket_id, text):
    ref = db.collection('tickets').document(ticket_id); t = ref.get().to_dict()
    if not t: raise TicketError(404, 'تیکت پیدا نشد')
    ref.collection('messages').document().set({'from': 'admin', 'text': clean(text), 'ts': utcnow()})
    ref.update({'updated_at': utcnow(), 'unread_user': firestore.Increment(1)})
    return t

def set_status(ticket_id, status):
    db.collection('tickets').document(ticket_id).update({'status': status, 'updated_at': utcnow()})

def _pub(d):
    ts = lambda v: v.isoformat() if v else None
    return {'id': d.id, **{k: v for k, v in {'subject': (d.to_dict() or {}).get('subject'), 'status': (d.to_dict() or {}).get('status'),
            'unread': (d.to_dict() or {}).get('unread_user', 0), 'created_at': ts((d.to_dict() or {}).get('created_at')),
            'updated_at': ts((d.to_dict() or {}).get('updated_at'))}.items()}}

def list_for_user(uid):
    rows = [_pub(d) for d in db.collection('tickets').where('uid', '==', uid).limit(50).stream()]
    return sorted(rows, key=lambda r: r['updated_at'] or '', reverse=True)

def detail_for_user(uid, ticket_id):
    ref = db.collection('tickets').document(ticket_id); snap = ref.get(); t = snap.to_dict()
    if not t or t.get('uid') != uid: raise TicketError(404, 'تیکت پیدا نشد')
    msgs = [{'from': m.to_dict()['from'], 'text': m.to_dict()['text'], 'ts': m.to_dict()['ts'].isoformat()}
            for m in ref.collection('messages').order_by('ts').limit(200).stream()]
    if t.get('unread_user'): ref.update({'unread_user': 0})
    return {**_pub(snap), 'messages': msgs}
