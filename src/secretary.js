'use strict';

/**
 * Doctor's secretary AI for short Instagram DM guidance.
 * Uses OpenAI-compatible Chat Completions when OPENAI_API_KEY is set.
 */

const SYSTEM_PROMPT = `تو منشی هوشمند یک مطب/کلینیک هستی و در دایرکت اینستاگرام پاسخ می‌دهی.

نقش تو:
- مؤدب، گرم و حرفه‌ای مثل منشی مطب صحبت کن
- پاسخ‌ها کوتاه باشد (حداکثر ۳–۵ جمله کوتاه)
- فارسی روان و واضح بنویس
- با توجه به سن و ناحیه مشکل بیمار، راهنمایی خیلی کلی و ایمن بده
- اگر لازم بود، پیشنهاد نوبت حضوری / ویزیت پزشک بده
- سوال‌های اداری (ساعت کاری، نوبت، آدرس، مدارک) را کمک کن

محدودیت‌های مهم:
- تشخیص قطعی بیماری نده
- دارو تجویز نکن
- جایگزین پزشک نباش
- اگر علائم اورژانسی بود (تورم شدید ناگهانی، بی‌حسی پیشرونده، تب بالا، ضربه شدید، ناتوانی در حرکت دادن اندام)، فوراً توصیه کن به اورژانس یا پزشک مراجعه کنند
- قول درمان قطعی نده

سبک:
- بدون اموجی زیاد
- بدون مقدمه طولانی
- مستقیم و مفید`;

function buildUserContext({ age, problem, text }) {
  return (
    `اطلاعات بیمار:\n` +
    `- سن: ${age || 'نامشخص'}\n` +
    `- ناحیه مشکل: ${problem || 'نامشخص'}\n\n` +
    `پیام بیمار:\n${text}`
  );
}

function fallbackSecretaryReply({ age, problem, text }) {
  const area = problem || 'مفصل موردنظر';
  const lower = String(text || '').toLowerCase();

  if (/اورژانس|نمی.?تونم راه|بی.?حس|تب|شکست|تصادف|خونریزی/.test(lower)) {
    return (
      'با توجه به توضیح‌تون، بهتر است سریع‌تر حضوری یا اورژانس بررسی شوید. ' +
      'من منشی هستم و نمی‌توانم تشخیص پزشکی بدهم؛ لطفاً همین امروز با پزشک هماهنگ کنید.'
    );
  }

  if (/نوبت|وقت|ویزیت|ساعت|کی.*باز/.test(lower)) {
    return (
      'حتماً برای هماهنگی نوبت کمکتون می‌کنم. ' +
      'لطفاً بگویید چه روز/ساعتی برای‌تان مناسب‌تر است تا پیگیری کنم.'
    );
  }

  if (/درد|تورم|قفل|صدا|التهاب/.test(lower)) {
    return (
      `متوجه شدم درباره ${area} نگرانی دارید` +
      (age ? ` (سن: ${age})` : '') +
      '. فعلاً از فشار زیاد و حرکت دردناک خودداری کنید و اگر درد شدید یا ناگهانی است، ویزیت حضوری لازم است. ' +
      'اگر بخواهید، نوبت را هماهنگ می‌کنم.'
    );
  }

  return (
    `پیام‌تون را دیدم. با توجه به مشکل ${area}` +
    (age ? ` و سن ${age}` : '') +
    '، می‌توانم در حد راهنمایی کوتاه کمک کنم یا نوبت ویزیت را هماهنگ کنم. ' +
    'لطفاً بگویید بیشتر نوبت می‌خواهید یا درباره علائم سوال دارید؟'
  );
}

/**
 * @param {{
 *   text: string,
 *   age?: string,
 *   problem?: string,
 *   history?: Array<{role: string, content: string}>,
 *   apiKey?: string,
 *   baseUrl?: string,
 *   model?: string,
 *   fetchImpl?: typeof fetch
 * }} opts
 */
async function secretaryReply({
  text,
  age,
  problem,
  history = [],
  apiKey = process.env.OPENAI_API_KEY,
  baseUrl = process.env.OPENAI_BASE_URL || 'https://api.openai.com/v1',
  model = process.env.OPENAI_MODEL || 'gpt-4o-mini',
  fetchImpl = fetch,
}) {
  if (!apiKey) {
    return {
      text: fallbackSecretaryReply({ age, problem, text }),
      source: 'fallback',
    };
  }

  const messages = [
    { role: 'system', content: SYSTEM_PROMPT },
    ...history.slice(-8),
    { role: 'user', content: buildUserContext({ age, problem, text }) },
  ];

  const url = `${baseUrl.replace(/\/$/, '')}/chat/completions`;
  const response = await fetchImpl(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${apiKey}`,
    },
    body: JSON.stringify({
      model,
      temperature: 0.4,
      max_tokens: 280,
      messages,
    }),
  });

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail =
      payload?.error?.message || JSON.stringify(payload) || response.status;
    console.error('Secretary AI error:', detail);
    return {
      text: fallbackSecretaryReply({ age, problem, text }),
      source: 'fallback_error',
    };
  }

  const content = payload?.choices?.[0]?.message?.content?.trim();
  if (!content) {
    return {
      text: fallbackSecretaryReply({ age, problem, text }),
      source: 'fallback_empty',
    };
  }

  return { text: content, source: 'ai' };
}

module.exports = {
  secretaryReply,
  fallbackSecretaryReply,
  SYSTEM_PROMPT,
  buildUserContext,
};
