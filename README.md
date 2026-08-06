# Instagram DM Auto-Reply

ربات ساده برای **جواب خودکار دایرکت اینستاگرام** با Meta Graph API و Webhook.

هر کسی که بهت دایرکت بده، این پیام را می‌گیرد:

> سلام؛ به زودی به شما جواب خواهم داد

---

## هشدار امنیتی مهم

اگر **App Secret** را جایی مثل چت عمومی فرستادی، فوراً در Meta Developer Dashboard آن را **Reset** کن. Secret را فقط داخل فایل `.env` بگذار — هرگز داخل کد یا گیت نگذار.

---

## پیش‌نیازها

1. اکانت **Instagram Professional** (Business یا Creator)
2. وصل بودن اینستاگرام به یک **Facebook Page**
3. اپ Meta با App ID (verified)
4. محصول‌های اپ:
   - **Messenger** (برای Instagram Messaging)
   - **Webhooks**
   - در صورت نیاز **Instagram Graph API**

### دسترسی‌های لازم (Permissions)

- `instagram_basic`
- `instagram_manage_messages`
- `pages_manage_metadata`
- `pages_messaging`
- `pages_show_list`

در حالت Development فقط اکانت‌هایی که به عنوان **Tester / Admin / Developer** اضافه شده‌اند می‌توانند پیام بفرستند و جواب بگیرند. برای عموم باید App Review بگیری.

---

## نصب و اجرا

```bash
cp .env.example .env
npm install
```

فایل `.env` را پر کن:

| متغیر | توضیح |
|--------|--------|
| `META_APP_ID` | App ID |
| `META_APP_SECRET` | App Secret (جدید، بعد از rotate) |
| `PAGE_ACCESS_TOKEN` | توکن Page (نه User token کوتاه‌مدت) |
| `VERIFY_TOKEN` | یک رشته تصادفی که خودت می‌سازی |
| `AUTO_REPLY_TEXT` | متن جواب خودکار |
| `REPLY_COOLDOWN_HOURS` | چند ساعت یک‌بار به همان نفر جواب بدهد (پیش‌فرض ۲۴) |

### گرفتن Page Access Token

1. برو به [Graph API Explorer](https://developers.facebook.com/tools/explorer/)
2. اپ خودت را انتخاب کن
3. با User Token این permissionها را بگیر
4. توکن کوتاه‌مدت را بده به اسکریپت:

```bash
node scripts/get-page-token.js YOUR_SHORT_LIVED_USER_TOKEN
```

خروجی `PAGE_ACCESS_TOKEN` را در `.env` بگذار.

### اجرای لوکال + ngrok

```bash
npm start
```

در ترمینال دیگر (بعد از نصب [ngrok](https://ngrok.com/)):

```bash
ngrok http 3000
```

URL عمومی را کپی کن، مثلاً `https://abc123.ngrok-free.app`

---

## تنظیم Webhook در Meta

1. App Dashboard → **Webhooks** (یا Messenger → Instagram settings)
2. Callback URL: `https://YOUR_NGROK_URL/webhook`
3. Verify Token: همان `VERIFY_TOKEN` داخل `.env`
4. Subscribe به فیلد **`messages`** برای object مربوط به Instagram / Page
5. Page را به اپ وصل کن و webhook فیلد `messages` را برای Page subscribe کن:

```bash
curl -X POST "https://graph.facebook.com/v21.0/me/subscribed_apps?access_token=PAGE_ACCESS_TOKEN" \
  -d "subscribed_fields=messages"
```

---

## تست

1. از یک اکانت تست (اضافه شده در Roles) به اینستاگرام بیزنس خودت دایرکت بفرست
2. در لاگ سرور باید `Inbound DM` و بعد `Auto-replied` ببینی
3. جواب خودکار در دایرکت ظاهر می‌شود

```bash
npm test
```

---

## ساختار پروژه

```
src/server.js           # Express webhook server
src/instagram.js        # پارس رویداد + ارسال پیام
src/verifySignature.js  # تأیید امضای Meta
src/cooldown.js         # جلوگیری از اسپم جواب به یک نفر
scripts/get-page-token.js
```

---

## نکات مهم Meta

- فقط داخل **پنجره ۲۴ ساعته** بعد از پیام کاربر می‌توانی آزادانه جواب بدهی (`messaging_type: RESPONSE`)
- نمی‌توانی به کسی که اول پیام نداده cold DM بزنی
- سرور باید HTTPS عمومی داشته باشد (ngrok برای تست، سرور واقعی برای production)
- توکن Page معمولاً long-lived است؛ اگر منقضی شد دوباره از اسکریپت بگیر

---

## تغییر متن جواب

در `.env`:

```env
AUTO_REPLY_TEXT=سلام؛ به زودی به شما جواب خواهم داد
```

یا برای جواب بدون محدودیت زمانی به همان نفر:

```env
REPLY_COOLDOWN_HOURS=0
```
