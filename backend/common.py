from pathlib import Path
import json, uuid
from urllib.parse import quote
import firebase_admin
from firebase_admin import credentials, firestore, storage
from config import FIREBASE_SERVICE_ACCOUNT, FIREBASE_SERVICE_ACCOUNT_JSON, FIREBASE_STORAGE_BUCKET

if not firebase_admin._apps:
    cred = credentials.Certificate(json.loads(FIREBASE_SERVICE_ACCOUNT_JSON)) if FIREBASE_SERVICE_ACCOUNT_JSON else credentials.Certificate(str(Path(__file__).with_name(FIREBASE_SERVICE_ACCOUNT)))
    firebase_admin.initialize_app(cred, {'storageBucket': FIREBASE_STORAGE_BUCKET})
db = firestore.client(database_id="default")
bucket = storage.bucket()

def public_media(blob_name: str, data: bytes, content_type: str) -> str:
    import storage_backend as sb
    if sb.enabled():
        return sb.put_bytes(blob_name, data, content_type)
    blob = bucket.blob(blob_name)
    token = str(uuid.uuid4())
    blob.metadata = {'firebaseStorageDownloadTokens': token}
    blob.upload_from_string(data, content_type=content_type)
    encoded_name = quote(blob.name, safe='')
    return f'https://firebasestorage.googleapis.com/v0/b/{bucket.name}/o/{encoded_name}?alt=media&token={token}'

def private_media(blob_name: str, data: bytes, content_type: str) -> str:
    blob = bucket.blob(blob_name)
    blob.upload_from_string(data, content_type=content_type)
    return blob_name

from datetime import datetime, timezone

def utcnow():
    return datetime.now(timezone.utc)

def subscription_state(uid: str):
    """Server-side subscription check. Returns (active, user_dict)."""
    d = db.collection('users').document(uid).get().to_dict() or {}
    exp = d.get('expires_at')
    return bool(d.get('status') == 'active' and exp and exp > utcnow()), d
