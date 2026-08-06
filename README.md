# اینستاگرام DM Auto-Reply

بات ساده که با **Meta Instagram Messaging API** هر دایرکت ورودی را
با یک پیام ثابت جواب می‌دهد:

> سلام؛ به زودی به شما جواب خواهم داد

---

## ⚠️ امنیت

اگر `App Secret` را جایی (چت، اسکرین‌شات، گیت) فرستاده‌ای، **همین الان** در
[Meta App Dashboard → Settings → Basic → App Secret → Reset](https://developers.facebook.com/apps/)
آن را عوض کن. هیچوقت Secret / Token را داخل کد یا گیت نگذار — فقط در `.env`.

---

## پیش‌نیازهای متا (بدون این‌ها API کار نمی‌کند)

| مورد | توضیح |
|---|---|
| اکانت اینستاگرام **Professional** (Business یا Creator) | اکانت شخصی معمولی API ندارد |
| اتصال اینستا به یک **Facebook Page** | Settings → Linked accounts / Professional dashboard |
| Meta App (Business type) | همان App ID که ساختی |
| محصول **Messenger → Instagram Messaging** (یا Instagram API) داخل App | در App Dashboard اضافه کن |
| پرمیشن‌ها | `instagram_manage_messages`, `pages_manage_metadata`, `pages_messaging`, `pages_show_list`, `instagram_basic` |
| **Page Access Token** (بلندمدت) | از Graph API Explorer با Page انتخاب‌شده |
| Webhook روی URL **عمومی HTTPS** | لوکال با ngrok |

> در حالت Development فقط اکانت‌هایی که به App به‌عنوان Tester/Admin/Developer اضافه شده‌اند می‌توانند پیام بفرستند و جواب بگیرند. برای همه کاربران باید App را Live کنی و App Review بگیری.

---

## نصب و اجرا

```bash
cp .env.example .env
# .env را پر کن: PAGE_ACCESS_TOKEN, VERIFY_TOKEN, AUTO_REPLY_TEXT, ...

pip install -e ".[dev]"
python3 -m instagram_auto_reply.main
# → http://0.0.0.0:8000
```

تست‌ها:

```bash
python3 -m pytest -q
```

---

## گرفتن Page Access Token

1. برو به [Graph API Explorer](https://developers.facebook.com/tools/explorer/)
2. App خودت را انتخاب کن
3. پرمیشن‌های بالا را Add کن و **Generate Access Token** بزن (لاگین با فیسبوکی که ادمین Page است)
4. از منوی User/Page، **Page** متصل به اینستاگرام را انتخاب کن تا Token از نوع Page شود
5. برای Token بلندمدت:

```bash
curl -G "https://graph.facebook.com/v21.0/oauth/access_token" \
  --data-urlencode "grant_type=fb_exchange_token" \
  --data-urlencode "client_id=YOUR_APP_ID" \
  --data-urlencode "client_secret=YOUR_APP_SECRET" \
  --data-urlencode "fb_exchange_token=SHORT_LIVED_TOKEN"
```

خروجی را در `.env` به‌عنوان `PAGE_ACCESS_TOKEN` بگذار.

صفحه و اکانت اینستا را چک کن:

```bash
curl -G "https://graph.facebook.com/v21.0/me/accounts" \
  --data-urlencode "access_token=PAGE_OR_USER_TOKEN"

# برای یک Page:
curl -G "https://graph.facebook.com/v21.0/PAGE_ID" \
  --data-urlencode "fields=instagram_business_account,name" \
  --data-urlencode "access_token=PAGE_ACCESS_TOKEN"
```

`PAGE_ID` را (اختیاری) در `.env` بگذار. اگر خالی باشد، ارسال از مسیر `/me/messages` انجام می‌شود.

---

## تنظیم Webhook در Meta

1. سرور را بالا بیاور: `python3 -m instagram_auto_reply.main`
2. یک تونل HTTPS بساز (مثال با ngrok):

```bash
ngrok http 8000
# مثلاً: https://abcd1234.ngrok-free.app
```

3. در App Dashboard → **Webhooks** (یا Messenger → Instagram Settings):
   - Callback URL: `https://YOUR-NGROK/webhook`
   - Verify Token: همان مقدار `VERIFY_TOKEN` در `.env`
4. Subscribe به فیلد **`messages`** برای آبجکت Instagram (و در صورت نیاز Page)
5. از یک اکانت تست به اینستاگرام بیزنس‌ات دایرکت بفرست → باید جواب خودکار بیاید

Health check:

```bash
curl http://127.0.0.1:8000/health
```

---

## متغیرهای `.env`

| کلید | الزامی | توضیح |
|---|---|---|
| `PAGE_ACCESS_TOKEN` | بله | Page Access Token بلندمدت |
| `VERIFY_TOKEN` | بله | رشته تصادفی؛ باید با Meta Dashboard یکی باشد |
| `AUTO_REPLY_TEXT` | خیر | متن جواب (پیش‌فرض فارسی بالا) |
| `PAGE_ID` | خیر | اگر خالی باشد از `/me/messages` استفاده می‌شود |
| `META_APP_ID` / `META_APP_SECRET` | برای تمدید Token | برای ارسال پیام مستقیم لازم نیست |
| `GRAPH_API_VERSION` | خیر | پیش‌فرض `v21.0` |
| `PORT` | خیر | پیش‌فرض `8000` |

---

## معماری

```
کاربر اینستا ──DM──► Meta ──Webhook POST /webhook──► این سرور
                                                      │
                                                      ▼
                                         Graph API POST /{page}/messages
                                                      │
کاربر اینستا ◄── جواب خودکار «سلام؛ به زودی...» ◄── Meta
```

ایونت‌های `is_echo` (پیام‌هایی که خودت فرستادی) نادیده گرفته می‌شوند تا لوپ ساخته نشود.

---

## محدودیت‌های مهم Meta

- فقط به کسی جواب می‌دهی که **اول خودش** بهت پیام داده (پنجره ۲۴ ساعته).
- اکانت شخصی معمولی پشتیبانی نمی‌شود — باید Professional باشد.
- در Development Mode فقط Testerها.
- App Secret را Rotate کن اگر لو رفته.

## لایسنس

Apache-2.0 (کد نمونه).
