'use strict';

/**
 * Doctor's secretary AI for short Instagram DM guidance.
 * Uses OpenAI-compatible Chat Completions when OPENAI_API_KEY is set.
 */

const SYSTEM_PROMPT = `تو منشی هوشمند یک مطب مرتبط با مشکلات اسکلتی-عضلانی (لگن، زانو، دست) هستی و در دایرکت اینستاگرام پاسخ می‌دهی.

هدف:
1) اول به پیام کاربر جواب کوتاه و مفید بده
2) اگر سن را نمی‌دانی، ته پیام خیلی کوتاه و مؤدب بگو: «برای راهنمایی بهتر سن‌تون رو بگید.»
3) مثل منشی حرفه‌ای باش؛ نه پزشک تشخیص‌دهنده

قواعد:
- فارسی روان، گرم، کوتاه (۳ تا ۶ جمله)
- اول همدلی + پاسخ کاربردی، بعد درخواست سن (اگر لازم بود)
- تشخیص قطعی و تجویز دارو نده
- اگر علائم خطرناک بود، فوری به پزشک/اورژانس ارجاع بده
- اگر MRI نرمال است ولی علامت دارد، توضیح بده نرمال بودن تصویر الزاماً یعنی نبودِ مشکل عملکردی/عضلانی نیست
- برای تیلت لگن، زانو و دست راهنمایی کلی و ایمن بده (کاهش فشار، پرهیز از تشدید درد، پیگیری تخصصی)
- اموجی زیاد نگذار`;

function buildUserContext({ age, problem, text, askAge }) {
  return (
    `اطلاعات پرونده:\n` +
    `- سن: ${age || 'نامشخص'}\n` +
    `- ناحیه مشکل (اگر مشخص): ${problem || 'نامشخص'}\n` +
    `- باید ته پاسخ سن بپرسی؟ ${askAge ? 'بله، خیلی کوتاه' : 'خیر'}\n\n` +
    `پیام کاربر:\n${text}`
  );
}

function detectProblemFromText(text) {
  const t = String(text || '');
  if (/لگن|تیلت|تینت|pelvic|hip/i.test(t)) return 'لگن';
  if (/زانو|knee/i.test(t)) return 'زانو';
  if (/دست|مچ|آرنج|shoulder|شانه/i.test(t)) return 'دست';
  return null;
}

function fallbackSecretaryReply({ age, problem, text, askAge }) {
  const t = String(text || '');
  const area = problem || detectProblemFromText(t) || 'ناحیه موردنظر';

  let core;
  if (/اورژانس|بی.?حس|تب|شکست|تصادف|خونریزی|نمی.?تونم راه/.test(t)) {
    core =
      'با توجه به توضیح‌تون، بهتر است سریع‌تر حضوری یا اورژانس بررسی شوید. من منشی هستم و تشخیص پزشکی نمی‌دهم.';
  } else if (/ام\s*آر\s*آی|mri|تینت|تیلت|لگن/i.test(t)) {
    core =
      'سلام، وقت شما هم بخیر. اینکه MRI لگن نرمال بوده و تراز گزارش شده خبر خوبی است، اما باز هم ممکن است تیلت/الگوی عضلانی یا مکانیکی باعث ناراحتی شود و در تصویر ساده دیده نشود. فعلاً از نشستن طولانی و حرکت‌هایی که درد را تشدید می‌کنند کم کنید و اگر درد، گزگز یا محدودیت حرکت دارید، ارزیابی تخصصی حضوری کمک‌کننده است. در حد دایرکت نمی‌شود جایگزین معاینه شد.';
  } else if (/نوبت|وقت|ویزیت|ساعت/.test(t)) {
    core =
      'حتماً برای هماهنگی نوبت کمکتون می‌کنم. بفرمایید چه روز و بازه ساعتی برای‌تان مناسب‌تر است.';
  } else if (/درد|تورم|قفل|صدا|التهاب/.test(t)) {
    core =
      `متوجه مشکل ${area} شدم. فعلاً از فشار و حرکت دردناک پرهیز کنید` +
      (age ? `؛ با توجه به سن ${age}،` : '؛') +
      ' اگر درد شدید، ناگهانی یا روبه‌بدتر شدن است، ویزیت حضوری لازم است. اگر بخواهید نوبت را هماهنگ می‌کنم.';
  } else {
    core =
      `پیام‌تون را خواندم. درباره ${area} می‌توانم راهنمایی کوتاه بدهم یا نوبت را هماهنگ کنم. لطفاً بگویید بیشتر علائم را بگویید یا برای نوبت اقدام کنیم.`;
  }

  if (askAge) {
    core += '\n\nبرای راهنمایی بهتر سن‌تون رو بگید.';
  }
  return core;
}

async function secretaryReply({
  text,
  age,
  problem,
  askAge = false,
  history = [],
  apiKey = process.env.OPENAI_API_KEY,
  baseUrl = process.env.OPENAI_BASE_URL || 'https://api.openai.com/v1',
  model = process.env.OPENAI_MODEL || 'gpt-4o-mini',
  fetchImpl = fetch,
}) {
  const inferredProblem = problem || detectProblemFromText(text);

  if (!apiKey) {
    return {
      text: fallbackSecretaryReply({
        age,
        problem: inferredProblem,
        text,
        askAge,
      }),
      source: 'fallback',
      problem: inferredProblem,
    };
  }

  const messages = [
    { role: 'system', content: SYSTEM_PROMPT },
    ...history.slice(-8),
    {
      role: 'user',
      content: buildUserContext({
        age,
        problem: inferredProblem,
        text,
        askAge,
      }),
    },
  ];

  const url = `${String(baseUrl).replace(/\/$/, '')}/chat/completions`;
  const response = await fetchImpl(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${apiKey}`,
    },
    body: JSON.stringify({
      model,
      temperature: 0.4,
      max_tokens: 320,
      messages,
    }),
  });

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    console.error('Secretary AI error:', payload?.error?.message || payload);
    return {
      text: fallbackSecretaryReply({
        age,
        problem: inferredProblem,
        text,
        askAge,
      }),
      source: 'fallback_error',
      problem: inferredProblem,
    };
  }

  const content = payload?.choices?.[0]?.message?.content?.trim();
  return {
    text:
      content ||
      fallbackSecretaryReply({
        age,
        problem: inferredProblem,
        text,
        askAge,
      }),
    source: content ? 'ai' : 'fallback_empty',
    problem: inferredProblem,
  };
}

module.exports = {
  secretaryReply,
  fallbackSecretaryReply,
  detectProblemFromText,
  SYSTEM_PROMPT,
};
