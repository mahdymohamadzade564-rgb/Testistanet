"""Large-file admin uploads (up to 5 GB): the browser uploads straight to Firebase Storage via a
resumable session, so Render never handles the bytes. Access is controlled by an admin-only, expiring token."""
import hashlib, re, secrets, uuid
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote
from common import db, bucket, utcnow

MAX_BYTES = 5 * 1024 ** 3
TTL = timedelta(hours=6)
COL = 'uploads'

class UploadError(Exception):
    def __init__(self, status, msg): super().__init__(msg); self.status = status; self.msg = msg

def _h(t): return hashlib.sha256(t.encode()).hexdigest()

def create(purpose, target=None, flow=None):
    """purpose: 'flow' (continue the add-flow) or 'apply' (update an existing document). Returns the token."""
    tok = secrets.token_urlsafe(24); now = utcnow()
    db.collection(COL).document(_h(tok)).set({'purpose': purpose, 'target': target, 'flow': flow, 'status': 'pending',
                                              'created_at': now, 'expires_at': now + TTL})
    return tok

def _load(token):
    if not re.fullmatch(r'[A-Za-z0-9_-]{20,64}', token or ''): raise UploadError(404, 'لینک آپلود نامعتبر است')
    ref = db.collection(COL).document(_h(token)); d = ref.get().to_dict()
    if not d: raise UploadError(404, 'لینک آپلود نامعتبر است')
    if d['expires_at'] < utcnow(): raise UploadError(410, 'لینک آپلود منقضی شده است؛ از ربات لینک تازه بگیر')
    return ref, d

def init(token, filename, content_type, size, origin):
    ref, d = _load(token)
    if d['status'] == 'done': raise UploadError(409, 'این آپلود قبلاً تکمیل شده است')
    if not isinstance(size, int) or size <= 0 or size > MAX_BYTES: raise UploadError(413, 'حجم فایل باید حداکثر ۵ گیگابایت باشد')
    if not (content_type or '').startswith('video/'): raise UploadError(415, 'فقط فایل ویدیویی مجاز است')
    if d.get('session_url') and d.get('size') == size: return {'session_url': d['session_url'], 'size': size}
    safe = re.sub(r'[^A-Za-z0-9._-]', '_', Path(filename or 'video.mp4').name)[:80] or 'video.mp4'
    blob = bucket.blob(f'catalog/{uuid.uuid4().hex}/{safe}')
    url = blob.create_resumable_upload_session(content_type=content_type, size=size, origin=origin or None)
    ref.update({'status': 'uploading', 'blob': blob.name, 'size': size, 'content_type': content_type, 'session_url': url})
    return {'session_url': url, 'size': size}

def complete(token):
    ref, d = _load(token)
    if d['status'] == 'done': return {**d, '_id': ref.id, '_already': True}
    if not d.get('blob'): raise UploadError(409, 'آپلود شروع نشده است')
    blob = bucket.blob(d['blob'])
    if not blob.exists(): raise UploadError(409, 'فایل کامل آپلود نشده است')
    blob.reload()
    if blob.size != d.get('size'): raise UploadError(409, 'آپلود هنوز کامل نیست')
    tok = str(uuid.uuid4()); blob.metadata = {'firebaseStorageDownloadTokens': tok}; blob.patch()
    url = f'https://firebasestorage.googleapis.com/v0/b/{bucket.name}/o/{quote(blob.name, safe="")}?alt=media&token={tok}'
    ref.update({'status': 'done', 'url': url, 'completed_at': utcnow(), 'session_url': None})
    return {**d, 'url': url, 'status': 'done', '_id': ref.id}
