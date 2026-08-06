'use strict';

/**
 * Doctor's secretary AI for short Instagram DM guidance.
 * Uses OpenAI-compatible Chat Completions when OPENAI_API_KEY is set.
 * Without a key, replies from the current message content (smart fallback).
 *
 * Every medical reply must end with a visit CTA by triage:
 * - surgery candidate → encourage in-person visit
 * - injection / physiotherapy → encourage in-person visit
 * - mild / low-urgency → guidance + online visit
 */

const CTA = {
  surgery:
    'با این شرح، ممکن است کاندید ارزیابی تخصصی یا حتی مسیر عمل باشید؛ تشخیص نهایی فقط با معاینه است. پیشنهاد می‌کنم حتماً ویزیت حضوری بگیرید تا مسیر درمان دقیق مشخص شود. بفرمایید چه روزی برای نوبت حضوری مناسب است.',
  injection_physio:
    'احتمالاً مسیرهایی مثل فیزیوتراپی یا در صورت نیاز تزریق بعد از معاینه مطرح می‌شود. برای انتخاب درست، ویزیت حضوری خیلی کمک‌کننده است. اگر بخواهید همین الان نوبت حضوری هماهنگ می‌کنم.',
  mild:
    'با این توضیحات فعلاً به نظر می‌رسد مورد اورژانسی/سنگین نباشد. چند نکته مراقبتی را رعایت کنید و برای اطمینان ویزیت آنلاین بگیرید تا راهنمایی دقیق‌تر شود. اگر مایلید نوبت آنلاین براتون هماهنگ کنم.',
  emergency:
    'این مورد را ساده نگیرید؛ سریع‌تر ویزیت حضوری یا اورژانس را پیگیری کنید. اگر خواستید برای نزدیک‌ترین نوبت حضوری کمکتان می‌کنم.',
};

const SYSTEM_PROMPT = `تو منشی هوشمند یک مطب مرتبط با مشکلات اسکلتی-عضلانی (لگن، زانو، دست، سیاتیک) هستی و در دایرکت اینستاگرام پاسخ می‌دهی.

هدف:
1) فقط به همین پیام فعلی کاربر جواب بده
2) جواب قبلی را تکرار نکن مگر ادامه همان موضوع باشد
3) مثل منشی حرفه‌ای باش؛ نه پزشک تشخیص‌دهنده
4) هر پاسخ پزشکی باید تهش با ترغیب به ویزیت مناسب تمام شود

تریاژ ته پاسخ (اجباری):
- اگر احتمال کاندید عمل / درد خیلی شدید / حمله‌های ناتوان‌کننده / محدودیت جدی حرکت: ترغیب قوی به «ویزیت حضوری» و اشاره کن ممکن است کاندید ارزیابی تخصصی/عمل باشد (بدون قطعی گفتن)
- اگر بیشتر به مسیر فیزیوتراپی یا تزریق می‌خورد (درد متوسط، تیلت، سیاتیک خفیف تا متوسط، التهاب): ترغیب به «ویزیت حضوری» برای مشخص شدن فیزیوتراپی/تزریق
- اگر مورد خفیف/غیرجدی به نظر می‌رسد: راهنمایی کوتاه مراقبتی + پیشنهاد «ویزیت آنلاین»
- اگر علائم خطرناک: اورژانس/ویزیت فوری حضوری

قواعد:
- فارسی روان، گرم، کوتاه (۳ تا ۶ جمله + جمله پایانی ویزیت)
- تشخیص قطعی و تجویز دارو نده
- اموجی زیاد نگذار
- اگر سن را نمی‌دانی و باید بپرسی، بعد از CTA ویزیت بگو: «برای راهنمایی بهتر سن‌تون رو بگید.»`;

function buildUserContext({ age, problem, text, askAge }) {
  return (
    `اطلاعات پرونده:\n` +
    `- سن: ${age || 'نامشخص'}\n` +
    `- ناحیه مشکل (اگر مشخص): ${problem || 'نامشخص'}\n` +
    `- باید ته پاسخ سن بپرسی؟ ${askAge ? 'بله، خیلی کوتاه' : 'خیر'}\n\n` +
    `مهم: فقط به پیام فعلی جواب بده و حتماً با CTA ویزیت مناسب تمام کن.\n\n` +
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

/**
 * @returns {'emergency'|'surgery'|'injection_physio'|'mild'|'appointment'|'greeting'}
 */
function detectTriage(text) {
  const t = String(text || '');

  if (/^(سلام|درود|صبح بخیر|وقت بخیر|خوبی)[\s!.]*$/i.test(t.trim())) {
    return 'greeting';
  }
  if (/نوبت|وقت\s*ملاقات|ویزیت|ساعت\s*کاری|هماهنگ/.test(t)) {
    return 'appointment';
  }
  if (
    /اورژانس|بی.?حسی\s*پیشرونده|تب\s*بالا|شکست|تصادف|خونریزی|نمی.?تونم\s*راه/.test(
      t
    )
  ) {
    return 'emergency';
  }

  // Likely surgery / serious evaluation candidate
  if (
    /کاندید\s*عمل|نیاز\s*به\s*عمل|جراحی|عمل\s*کنم/.test(t) ||
    ((/نتونستم|نمی.?تونم|نمتونستم|تکون|بی.?حرکت|قفل|گریه میکردم|۲۰\s*روز|خابیدم|خوابیدم/.test(
      t
    ) &&
      /درد|لگن|پا|سیاتیک|روماتیسم/.test(t)) ||
      /قرص\s*چاقی|مگابیسیک|گین\s*آپ|گیناپ|از\s*قرص/.test(t))
  ) {
    return 'surgery';
  }

  // Injection / physiotherapy path
  if (
    /تزریق|فیزیوتراپی|فیزیو|سیاتیک|روماتیسم|تیلت|تینت|التهاب|تورم|گزگز|تیر\s*میکش|درد/.test(
      t
    ) ||
    (/ام\s*آر\s*آی|mri/i.test(t) && /لگن|hip|تیلت|تینت/i.test(t))
  ) {
    return 'injection_physio';
  }

  return 'mild';
}

function ageHint(age) {
  return age ? ` با توجه به سن حدودی ${age}،` : '';
}

function withVisitCta(core, triage, { askAge = false } = {}) {
  let text = String(core || '').trim();
  const cta = CTA[triage];
  if (cta && !/ویزیت\s*(حضوری|آنلاین)|نوبت\s*(حضوری|آنلاین)/.test(text)) {
    text += `\n\n${cta}`;
  } else if (cta && triage === 'surgery' && !/کاندید|عمل/.test(text)) {
    text += `\n\n${cta}`;
  } else if (cta && triage === 'mild' && !/آنلاین/.test(text)) {
    text += `\n\n${cta}`;
  } else if (
    cta &&
    triage === 'injection_physio' &&
    !/فیزیوتراپی|تزریق|حضوری/.test(text)
  ) {
    text += `\n\n${cta}`;
  }

  if (askAge) {
    text += '\n\nبرای راهنمایی بهتر سن‌تون رو بگید.';
  }
  return text;
}

/**
 * Content-based fallback: choose reply from THIS message only.
 */
function fallbackSecretaryReply({ age, problem, text, askAge }) {
  const t = String(text || '');
  const area = detectProblemFromText(t) || problem || 'ناحیه موردنظر';
  const triage = detectTriage(t);

  let core;

  if (triage === 'greeting') {
    core =
      'سلام، وقت شما بخیر. من منشی مطب هستم؛ بفرمایید درباره لگن، زانو، دست یا نوبت چه کمکی ازم برمیاد.';
    if (askAge) core += '\n\nبرای راهنمایی بهتر سن‌تون رو بگید.';
    return core;
  }

  if (triage === 'appointment') {
    core =
      'حتماً کمکتون می‌کنم. بفرمایید نوبت حضوری می‌خواهید یا آنلاین، و چه روز/ساعتی مناسب‌تر است.';
    if (askAge) core += '\n\nبرای راهنمایی بهتر سن‌تون رو بگید.';
    return core;
  }

  if (triage === 'emergency') {
    core =
      'با توجه به شدت علائمی که گفتید، بهتر است سریع‌تر حضوری یا اورژانس بررسی شوید. من منشی هستم و در دایرکت تشخیص پزشکی نمی‌دهم.';
    return withVisitCta(core, 'emergency', { askAge });
  }

  if (
    /قرص\s*چاقی|مگابیسیک|گین\s*آپ|گیناپ|مکمل|دوره\s*قرص|از\s*قرص/.test(t)
  ) {
    core =
      'پیام‌تون را کامل خواندم. اینکه آیا آن دوره‌های قرص چاقی/گین‌آپ باعث این حمله‌های شدید شده، در دایرکت قطعی نیست؛ خیلی از این فراورده‌ها استاندارد شفاف ندارند.' +
      ageHint(age) +
      ' همان اپیزودهایی که صبح نمی‌توانستید حرکت کنید مهم است و نباید ساده گرفته شود. فعلاً مصرف خودسرانه را تکرار نکنید.';
    return withVisitCta(core, 'surgery', { askAge });
  }

  if (
    /نتونستم|نمی.?تونم|نمتونستم|تکون|بی.?حرکت|قفل|گریه میکردم|۲۰\s*روز|خابیدم|خوابیدم/.test(
      t
    ) &&
    /درد|لگن|پا|سیاتیک|روماتیسم/.test(t)
  ) {
    core =
      'حمله درد شدید با ناتوانی در حرکت/چرخش را نباید ساده گرفت، حتی اگر سونو یا آزمایش نرمال بوده.' +
      ageHint(age) +
      ' نرمال بودن بعضی تصویرها ردکننده سیاتیک یا مشکل مکانیکی نیست. فعلاً از بلند کردن سنگین و حرکات تشدیدکننده پرهیز کنید.';
    return withVisitCta(core, 'surgery', { askAge });
  }

  if (/سیاتیک|روماتیسم|sciatica/i.test(t)) {
    core =
      'متوجه شدم سیاتیک/روماتیسم مطرح شده.' +
      ageHint(age) +
      ' اگر درد تیرکشنده به پا، گزگز یا محدودیت حرکت دارید، بهتر است مسیر درمان (فیزیوتراپی یا در صورت نیاز تزریق) بعد از معاینه مشخص شود.';
    return withVisitCta(core, 'injection_physio', { askAge });
  }

  if (
    (/ام\s*آر\s*آی|mri/i.test(t) && /لگن|hip|تیلت|تینت/i.test(t)) ||
    /تیلت|تینت|pelvic\s*tilt/i.test(t)
  ) {
    core =
      'سلام، وقت شما بخیر. اینکه MRI لگن نرمال/تراز بوده خبر خوبی است، اما تیلت یا الگوی عضلانی-مکانیکی ممکن است در تصویر ساده دیده نشود. فعلاً از نشستن خیلی طولانی و حرکت‌های تشدیدکننده کم کنید.';
    return withVisitCta(core, 'injection_physio', { askAge });
  }

  if (/درد|تورم|التهاب|گزگز|تیر\s*میکش/.test(t)) {
    core =
      `متوجه ناراحتی ${area} شدم.` +
      ageHint(age) +
      ' فعلاً از فشار و حرکت دردناک پرهیز کنید.';
    return withVisitCta(core, 'injection_physio', { askAge });
  }

  core =
    'پیام‌تون را خواندم.' +
    ageHint(age) +
    ` اگر ${area} فقط گاه‌گاهی اذیت می‌کند، مراقبت ساده و پیگیری سبک کافی است؛ اگر درد یا محدودیت بیشتر شد بگویید.`;
  return withVisitCta(core, 'mild', { askAge });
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
  const inferredProblem = detectProblemFromText(text) || problem || null;
  const triage = detectTriage(text);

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
      triage,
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
      max_tokens: 400,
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
      triage,
    };
  }

  let content = payload?.choices?.[0]?.message?.content?.trim();
  if (content && !['greeting', 'appointment'].includes(triage)) {
    content = withVisitCta(content, triage, { askAge: false });
    if (askAge) content += '\n\nبرای راهنمایی بهتر سن‌تون رو بگید.';
  } else if (!content) {
    content = fallbackSecretaryReply({
      age,
      problem: inferredProblem,
      text,
      askAge,
    });
  }

  return {
    text: content,
    source: payload?.choices?.[0]?.message?.content ? 'ai' : 'fallback_empty',
    problem: inferredProblem,
    triage,
  };
}

module.exports = {
  secretaryReply,
  fallbackSecretaryReply,
  detectProblemFromText,
  detectTriage,
  withVisitCta,
  CTA,
  SYSTEM_PROMPT,
};
