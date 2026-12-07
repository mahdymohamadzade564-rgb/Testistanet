"""ZarinPal gateway — DISABLED until ZARINPAL_MERCHANT_ID is set. Untested against the live API (no merchant data yet).
Server-side transaction creation; payment is activated ONLY after the official verify API confirms it
(never trusting the callback query alone); idempotent via Firestore transaction."""
import os
from datetime import timedelta
import httpx
from firebase_admin import firestore
from common import db, utcnow

MERCHANT = os.getenv('ZARINPAL_MERCHANT_ID', '').strip()
SANDBOX = os.getenv('ZARINPAL_SANDBOX', '').lower() in ('1', 'true')
BASE = 'https://sandbox.zarinpal.com' if SANDBOX else 'https://api.zarinpal.com'
START = ('https://sandbox.zarinpal.com' if SANDBOX else 'https://www.zarinpal.com') + '/pg/StartPay/'

def enabled(): return bool(MERCHANT)

async def start(uid, email, plan_id, callback_url):
    plan = db.collection('plans').document(plan_id).get().to_dict()
    if not plan: raise ValueError('plan')
    amount = int(plan.get('price', 0))
    if amount < 1000: raise ValueError('amount')
    oref = db.collection('orders').document()
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post(f'{BASE}/pg/v4/payment/request.json', json={'merchant_id': MERCHANT, 'amount': amount, 'currency': 'IRT',
            'callback_url': callback_url, 'description': f"ISTANET {plan.get('name','')}", 'metadata': {'email': email or ''}})
    d = (r.json() or {}).get('data') or {}
    if d.get('code') != 100 or not d.get('authority'): raise RuntimeError('gateway_request_failed')
    oref.set({'uid': uid, 'email': email or '', 'plan_id': plan_id, 'plan_name': plan.get('name'), 'days': int(plan.get('days', 0)),
              'amount': amount, 'authority': d['authority'], 'status': 'created', 'created_at': utcnow()})
    return START + d['authority']

@firestore.transactional
def _activate(tx, oref, ref_id):
    snap = oref.get(transaction=tx); o = snap.to_dict() or {}
    if o.get('status') == 'paid': return 'already'
    now = utcnow(); uref = db.collection('users').document(o['uid']); old = uref.get(transaction=tx).to_dict() or {}
    oldexp = old.get('expires_at'); st = oldexp if old.get('status') == 'active' and oldexp and oldexp > now else now
    end = st + timedelta(days=int(o['days']))
    tx.set(uref, {'status': 'active', 'plan_id': o['plan_id'], 'plan_name': o['plan_name'], 'activated_at': now, 'expires_at': end, 'email': o.get('email', '')}, merge=True)
    tx.update(oref, {'status': 'paid', 'ref_id': ref_id, 'paid_at': now, 'subscription_start': st, 'subscription_end': end}); return 'paid'

async def callback(authority, status):
    docs = list(db.collection('orders').where('authority', '==', authority).limit(1).stream())
    if not docs: return 'unknown'
    oref = docs[0].reference; o = docs[0].to_dict()
    if o.get('status') == 'paid': return 'already'
    if status != 'OK': oref.update({'status': 'failed'}); return 'failed'
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post(f'{BASE}/pg/v4/payment/verify.json', json={'merchant_id': MERCHANT, 'amount': o['amount'], 'authority': authority})
    d = (r.json() or {}).get('data') or {}
    if d.get('code') in (100, 101): return _activate(db.transaction(), oref, str(d.get('ref_id', '')))
    oref.update({'status': 'failed'}); return 'failed'
