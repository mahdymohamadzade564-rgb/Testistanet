راهنمای بک‌اند ISTANET
======================

این پوشه در نسخه تک‌سرویسی به‌صورت داخلی توسط همان Render Web Service اجرا می‌شود. دستور اجرا از ریشه مخزن:
  pip install -r backend/requirements.txt
  cd backend && uvicorn server:api --host 0.0.0.0 --port $PORT

سایت از ریشه پوشه istanet-web توسط همان FastAPI ارائه می‌شود. API زیر مسیر /api و Webhook تلگرام زیر مسیر /telegram/webhook است. فایل render.yaml در ریشه پروژه فقط یک Web Service تعریف می‌کند.

متغیرهای محرمانه BOT_TOKEN، ADMIN_CHAT_ID، FIREBASE_SERVICE_ACCOUNT_JSON و WEBHOOK_SECRET باید در Render Environment تعریف شوند. FIREBASE_STORAGE_BUCKET برابر istanet-3d950.firebasestorage.app است. Render به‌صورت خودکار RENDER_EXTERNAL_URL را فراهم می‌کند؛ PUBLIC_BASE_URL اختیاری و برای override است.

برای جزئیات Firebase Rules، ربات، پرداخت و آزمون نهایی، فایل README_FA.txt در ریشه پروژه را بخوان.
