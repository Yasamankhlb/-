'use strict';

/**
 * Doctor's secretary AI for short Instagram DM guidance.
 * Uses OpenAI-compatible Chat Completions when OPENAI_API_KEY is set.
 * Without a key, replies from the current message content (smart fallback).
 */

const SYSTEM_PROMPT = `تو منشی هوشمند یک مطب مرتبط با مشکلات اسکلتی-عضلانی (لگن، زانو، دست، سیاتیک) هستی و در دایرکت اینستاگرام پاسخ می‌دهی.

هدف:
1) فقط به همین پیام فعلی کاربر جواب بده؛ از روی محتوای همین متن
2) جواب قبلی را تکرار نکن مگر اینکه کاربر همان موضوع را ادامه دهد
3) مثل منشی حرفه‌ای باش؛ نه پزشک تشخیص‌دهنده

قواعد:
- فارسی روان، گرم، کوتاه (۳ تا ۶ جمله)
- اول همدلی + پاسخ کاربردی متناسب با همین پیام
- تشخیص قطعی و تجویز دارو نده
- اگر علائم خطرناک بود، فوری به پزشک/اورژانس ارجاع بده
- اگر MRI نرمال است ولی علامت دارد، بگو نرمال بودن تصویر الزاماً نبود مشکل عملکردی نیست
- اگر درباره قرص چاقی / مکمل و ارتباط با درد یا ضعف پرسید، بگو قطعی نمی‌شود در دایرکت گفت؛ ولی سابقه درد شدید/بی‌حرکتی نیاز به ارزیابی حضوری دارد و مصرف خودسرانه را توصیه نکن
- اموجی زیاد نگذار
- اگر سن را نمی‌دانی و از تو خواسته شد بپرسی، ته پیام بگو: «برای راهنمایی بهتر سن‌تون رو بگید.»`;

function buildUserContext({ age, problem, text, askAge }) {
  return (
    `اطلاعات پرونده:\n` +
    `- سن: ${age || 'نامشخص'}\n` +
    `- ناحیه مشکل (اگر مشخص): ${problem || 'نامشخص'}\n` +
    `- باید ته پاسخ سن بپرسی؟ ${askAge ? 'بله، خیلی کوتاه' : 'خیر'}\n\n` +
    `مهم: فقط به پیام فعلی جواب بده، نه تکرار پاسخ‌های قبلی.\n\n` +
    `پیام فعلی کاربر:\n${text}`
  );
}

function detectProblemFromText(text) {
  const t = String(text || '');
  if (/سیاتیک|sciatica/i.test(t)) return 'سیاتیک/لگن';
  if (/تیلت|تینت|pelvic\s*tilt/i.test(t)) return 'تیلت لگن';
  if (/لگن|hip/i.test(t)) return 'لگن';
  if (/زانو|knee/i.test(t)) return 'زانو';
  if (/پا|ساق/i.test(t)) return 'پا';
  if (/دست|مچ|آرنج|shoulder|شانه/i.test(t)) return 'دست';
  return null;
}

function ageHint(age) {
  return age ? ` با توجه به سن حدودی ${age}،` : '';
}

/**
 * Content-based fallback: choose reply from THIS message only.
 */
function fallbackSecretaryReply({ age, problem, text, askAge }) {
  const t = String(text || '');
  const area = detectProblemFromText(t) || problem || 'ناحیه موردنظر';

  let core;

  // Emergency / severe acute
  if (
    /اورژانس|بی.?حسی\s*پیشرونده|تب\s*بالا|شکست|تصادف|خونریزی|نمی.?تونم\s*راه/.test(
      t
    )
  ) {
    core =
      'با توجه به شدت علائمی که گفتید، بهتر است سریع‌تر حضوری یا اورژانس بررسی شوید. من منشی هستم و در دایرکت تشخیص پزشکی نمی‌دهم.';
  }

  // Weight-gain pills / supplements linked to pain episode
  else if (
    /قرص\s*چاقی|مگابیسیک|گین\s*آپ|گیناپ|مکمل|دوره\s*قرص|از\s*قرص/.test(t)
  ) {
    core =
      'پیام‌تون را کامل خواندم. درباره اینکه آیا آن دوره‌های قرص چاقی/گین‌آپ باعث این حمله‌های شدید درد و بی‌حرکتی شده، در دایرکت نمی‌شود قطعی گفت؛ خیلی از این فراورده‌ها هم استاندارد دارویی شفاف ندارند.' +
      ageHint(age) +
      ' چیزی که مهم است همان اپیزودهایی است که صبح نمی‌توانستید حرکت کنید و درد از لگن/پا بوده — این را باید پزشک حضوری (ترجیحاً با پرونده عکس و آزمایش‌های قبلی) ببیند. فعلاً مصرف خودسرانه آن قرص‌ها را تکرار نکنید و اگر دوباره ضعف یا قفل‌شدگی آمد سریع‌تر مراجعه کنید. اگر بخواهید نوبت حضوری هماهنگ می‌کنم.';
  }

  // Sudden morning immobility / can't move
  else if (
    /نتونستم|نمی.?تونم|نمتونستم|تکون|بی.?حرکت|قفل|گریه میکردم|۲۰\s*روز|خابیدم|خوابیدم/.test(
      t
    ) &&
    /درد|لگن|پا|سیاتیک|روماتیسم/.test(t)
  ) {
    core =
      'این توضیح خیلی مهم است: حمله درد شدید با ناتوانی در حرکت/چرخش را نباید ساده گرفت، حتی اگر سونو یا آزمایش نرمال بوده.' +
      ageHint(age) +
      ' نرمال بودن بعضی تصویربرداری‌ها ردکننده سیاتیک یا مشکلات مکانیکی/عضلانی نیست. فعلاً از بلند کردن سنگین و حرکات تشدیدکننده درد پرهیز کنید و برای ارزیابی تخصصی حضوری اقدام کنید؛ اگر بخواهید نوبت می‌گذارم.';
  }

  // Sciatica / rheumatism mentions
  else if (/سیاتیک|روماتیسم|sciatica/i.test(t)) {
    core =
      'متوجه شدم قبلاً سیاتیک/روماتیسم مطرح شده. تشخیص نهایی در دایرکت ممکن نیست؛' +
      ageHint(age) +
      ' ولی اگر درد تیرکشنده به پا، گزگز، یا محدودیت حرکت دارید، پیگیری حضوری لازم است. بگویید الان درد روزانه است یا گاه‌به‌گاه، تا برای نوبت راهنمایی‌تان کنم.';
  }

  // MRI + tilt specifically (not bare "لگن")
  else if (
    (/ام\s*آر\s*آی|mri/i.test(t) && /لگن|hip|تیلت|تینت/i.test(t)) ||
    /تیلت|تینت|pelvic\s*tilt/i.test(t)
  ) {
    core =
      'سلام، وقت شما بخیر. اینکه MRI لگن نرمال/تراز بوده خبر خوبی است، اما باز هم ممکن است تیلت یا الگوی عضلانی-مکانیکی در تصویر ساده دیده نشود. فعلاً از نشستن خیلی طولانی و حرکت‌های تشدیدکننده کم کنید و اگر درد یا محدودیت دارید، ارزیابی حضوری کمک‌کننده است.';
  }

  // Appointment
  else if (/نوبت|وقت\s*ملاقات|ویزیت|ساعت\s*کاری|هماهنگ/.test(t)) {
    core =
      'حتماً برای هماهنگی نوبت کمکتون می‌کنم. بفرمایید چه روز و بازه ساعتی برای‌تان مناسب‌تر است.';
  }

  // Generic pain in a body area
  else if (/درد|تورم|التهاب|گزگز|تیر\s*میکش/.test(t)) {
    core =
      `متوجه ناراحتی ${area} شدم.` +
      ageHint(age) +
      ' فعلاً از فشار و حرکت دردناک پرهیز کنید. اگر درد شدید، ناگهانی یا روبه‌بدتر شدن است، ویزیت حضوری لازم است. اگر بخواهید نوبت را هماهنگ می‌کنم.';
  }

  // Greeting only
  else if (/^(سلام|درود|صبح بخیر|وقت بخیر|خوبی)[\s!.]*$/i.test(t.trim())) {
    core =
      'سلام، وقت شما بخیر. من منشی مطب هستم؛ بفرمایید درباره لگن، زانو، دست یا نوبت چه کمکی ازم برمیاد.';
  }

  // Default: acknowledge THIS content, don't invent MRI story
  else {
    core =
      'پیام‌تون را خواندم. برای راهنمایی دقیق‌تر بگویید الان اصلی‌ترین مشکلتان درد است، محدودیت حرکت، یا هماهنگی نوبت.' +
      ageHint(age) +
      ` اگر مربوط به ${area} است همان را کوتاه توضیح دهید تا کمکتان کنم.`;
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
  // Prefer problem inferred from THIS message; fall back to stored only if none.
  const inferredProblem = detectProblemFromText(text) || problem || null;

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
      max_tokens: 360,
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
