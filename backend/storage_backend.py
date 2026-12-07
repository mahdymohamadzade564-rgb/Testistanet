"""Optional S3-compatible object storage (ArvanCloud, Cloudflare R2, Backblaze B2, Wasabi, MinIO, AWS...).
Used when Firebase Storage is unavailable. Enabled only when ALL of S3_ENDPOINT, S3_BUCKET,
S3_ACCESS_KEY_ID, S3_SECRET_ACCESS_KEY are set. Files stay private; the site serves them via /media/<key>
(a short-lived presigned redirect), or via S3_PUBLIC_BASE_URL if you front the bucket with a public CDN."""
import os, uuid
from urllib.parse import quote

ENDPOINT = os.getenv('S3_ENDPOINT', '').strip().rstrip('/')
BUCKET = os.getenv('S3_BUCKET', '').strip()
KEY_ID = os.getenv('S3_ACCESS_KEY_ID', '').strip()
SECRET = os.getenv('S3_SECRET_ACCESS_KEY', '').strip()
REGION = os.getenv('S3_REGION', '').strip() or 'us-east-1'
PUBLIC_BASE = os.getenv('S3_PUBLIC_BASE_URL', '').strip().rstrip('/')
SITE = (os.getenv('PUBLIC_BASE_URL') or os.getenv('RENDER_EXTERNAL_URL') or '').rstrip('/')

def enabled(): return bool(ENDPOINT and BUCKET and KEY_ID and SECRET)

_client = None
def client():
    global _client
    if _client is None:
        import boto3
        from botocore.config import Config
        _client = boto3.client('s3', endpoint_url=ENDPOINT, aws_access_key_id=KEY_ID, aws_secret_access_key=SECRET,
                               region_name=REGION, config=Config(signature_version='s3v4', s3={'addressing_style': 'path'},
                                                                 retries={'max_attempts': 3}))
    return _client

def media_url(key):
    return f'{PUBLIC_BASE}/{quote(key)}' if PUBLIC_BASE else f'{SITE}/media/{quote(key)}'

def put_bytes(key, data: bytes, content_type: str) -> str:
    client().put_object(Bucket=BUCKET, Key=key, Body=data, ContentType=content_type)
    return media_url(key)

def presign_get(key, seconds=6 * 3600):
    return client().generate_presigned_url('get_object', Params={'Bucket': BUCKET, 'Key': key}, ExpiresIn=seconds)

def setup_cors(origins):
    client().put_bucket_cors(Bucket=BUCKET, CORSConfiguration={'CORSRules': [{
        'AllowedOrigins': origins, 'AllowedMethods': ['GET', 'HEAD', 'PUT'], 'AllowedHeaders': ['*'],
        'ExposeHeaders': ['ETag'], 'MaxAgeSeconds': 3600}]})
