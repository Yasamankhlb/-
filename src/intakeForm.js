'use strict';

const fs = require('fs');
const path = require('path');

/** @typedef {'idle' | 'awaiting_age' | 'chatting'} FormStep */

const AGE_OPTIONS = [
  { title: 'زیر ۲۰', payload: 'AGE_LT_20', label: 'زیر ۲۰' },
  { title: '۲۰ تا ۳۰', payload: 'AGE_20_30', label: '۲۰ تا ۳۰' },
  { title: '۳۰ تا ۴۵', payload: 'AGE_30_45', label: '۳۰ تا ۴۵' },
  { title: '۴۵ تا ۶۰', payload: 'AGE_45_60', label: '۴۵ تا ۶۰' },
  { title: 'بالای ۶۰', payload: 'AGE_GT_60', label: 'بالای ۶۰' },
];

const VISIT_OPTIONS = [
  { title: 'نوبت حضوری', payload: 'VISIT_IN_PERSON', label: 'نوبت حضوری' },
  { title: 'ویزیت آنلاین', payload: 'VISIT_ONLINE', label: 'ویزیت آنلاین' },
];

const AGE_BY_PAYLOAD = Object.fromEntries(AGE_OPTIONS.map((o) => [o.payload, o.label]));
const AGE_BY_TEXT = Object.fromEntries(AGE_OPTIONS.map((o) => [o.label, o.label]));
const VISIT_BY_PAYLOAD = Object.fromEntries(
  VISIT_OPTIONS.map((o) => [o.payload, o.label])
);
const VISIT_BY_TEXT = Object.fromEntries(
  VISIT_OPTIONS.map((o) => [o.label, o.label])
);

const SESSION_FILE = path.join(__dirname, '..', '.sessions.json');

class IntakeFormStore {
  constructor(filePath = SESSION_FILE) {
    this.filePath = filePath;
    /** @type {Map<string, any>} */
    this.sessions = new Map();
    this.#load();
  }

  #load() {
    try {
      if (!fs.existsSync(this.filePath)) return;
      const raw = JSON.parse(fs.readFileSync(this.filePath, 'utf8'));
      for (const [k, v] of Object.entries(raw || {})) {
        if (v?.step === 'done' || v?.step === 'awaiting_problem') {
          v.step = v.age ? 'chatting' : 'idle';
        }
        if (!Array.isArray(v.history)) v.history = [];
        this.sessions.set(k, v);
      }
    } catch (_err) {
      // ignore
    }
  }

  #save() {
    fs.writeFileSync(
      this.filePath,
      JSON.stringify(Object.fromEntries(this.sessions.entries()), null, 2)
    );
  }

  get(senderId) {
    return this.sessions.get(senderId) || { step: 'idle', history: [], updatedAt: Date.now() };
  }

  set(senderId, data) {
    const prev = this.get(senderId);
    this.sessions.set(senderId, {
      history: prev.history || [],
      ...prev,
      ...data,
      updatedAt: Date.now(),
    });
    this.#save();
  }

  appendHistory(senderId, role, content) {
    const session = this.get(senderId);
    const history = Array.isArray(session.history) ? session.history.slice() : [];
    history.push({ role, content });
    while (history.length > 12) history.shift();
    this.set(senderId, { ...session, history });
  }
}

function toQuickReplies(options) {
  return options.map((o) => ({
    content_type: 'text',
    title: o.title,
    payload: o.payload,
  }));
}

function resolveAge(text, payload) {
  if (payload && AGE_BY_PAYLOAD[payload]) return AGE_BY_PAYLOAD[payload];
  const cleaned = String(text || '').trim();
  if (AGE_BY_TEXT[cleaned]) return AGE_BY_TEXT[cleaned];
  const normalized = cleaned
    .replace(/[۰-۹]/g, (d) => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d)))
    .replace(/[٠-٩]/g, (d) => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)));
  for (const opt of AGE_OPTIONS) {
    const latin = opt.label.replace(/[۰-۹]/g, (d) =>
      String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d))
    );
    if (normalized === latin || cleaned === opt.title) return opt.label;
  }
  return null;
}

function resolveVisit(text, payload) {
  if (payload && VISIT_BY_PAYLOAD[payload]) return VISIT_BY_PAYLOAD[payload];
  const cleaned = String(text || '').trim();
  if (VISIT_BY_TEXT[cleaned]) return VISIT_BY_TEXT[cleaned];
  if (/حضوری/.test(cleaned) && /نوبت|ویزیت/.test(cleaned)) return 'نوبت حضوری';
  if (/آنلاین|online/i.test(cleaned) && /نوبت|ویزیت/.test(cleaned)) {
    return 'ویزیت آنلاین';
  }
  return null;
}

const AGE_ASK_TEXT = 'برای راهنمایی بهتر سن‌تون رو بگید.';
const VISIT_ASK_TEXT = 'برای ادامه، یکی از گزینه‌های زیر را انتخاب کنید:';

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/**
 * Always end with glass chips:
 * - if age missing → age chips
 * - otherwise → visit chips (حضوری / آنلاین)
 */
async function handleConversation({
  senderId,
  text,
  payload = null,
  store,
  send,
  askAi,
  ageAskDelayMs = 1200,
}) {
  const session = store.get(senderId);
  const incoming = String(text || '').trim();
  const ageValue = resolveAge(incoming, payload);
  const visitValue = resolveVisit(incoming, payload);
  const wantsRestart =
    ['شروع', 'start', 'از اول', 'فرم'].includes(incoming.toLowerCase());

  // Age chip
  if (ageValue) {
    store.set(senderId, {
      step: 'chatting',
      age: ageValue,
      problem: session.problem,
      history: session.history || [],
    });
    await send({
      text:
        `متشکرم، سن‌تان ثبت شد: ${ageValue}.\n` +
        'حالا بفرمایید نوبت حضوری می‌خواهید یا ویزیت آنلاین؟',
      quick_replies: toQuickReplies(VISIT_OPTIONS),
    });
    return { step: 'chatting', age: ageValue, savedAge: true, chips: 'visit' };
  }

  // Visit chip
  if (visitValue) {
    const kind = visitValue === 'ویزیت آنلاین' ? 'آنلاین' : 'حضوری';
    store.set(senderId, {
      step: 'chatting',
      age: session.age,
      problem: session.problem,
      preferredVisit: visitValue,
      history: session.history || [],
    });
    await send({
      text:
        `عالی، ${visitValue} ثبت شد.\n` +
        `بفرمایید چه روز و بازه ساعتی برای نوبت ${kind} مناسب‌تر است.`,
      quick_replies: toQuickReplies(VISIT_OPTIONS),
    });
    return {
      step: 'chatting',
      age: session.age,
      preferredVisit: visitValue,
      savedVisit: true,
      chips: 'visit',
    };
  }

  if (wantsRestart) {
    store.set(senderId, {
      step: 'idle',
      age: undefined,
      problem: undefined,
      preferredVisit: undefined,
      history: [],
    });
  }

  const current = store.get(senderId);
  const askAge = !current.age;

  const ai = await askAi({
    text: incoming,
    age: current.age,
    problem: current.problem,
    askAge: false,
    history: current.history || [],
  });

  const answerText = String(ai.text || '').trim();

  store.set(senderId, {
    step: 'chatting',
    age: current.age,
    problem: ai.problem || current.problem,
    preferredVisit: current.preferredVisit,
    history: current.history || [],
    lastTriage: ai.triage || null,
  });
  store.appendHistory(senderId, 'user', incoming);
  store.appendHistory(
    senderId,
    'assistant',
    askAge ? `${answerText}\n\n${AGE_ASK_TEXT}` : answerText
  );

  if (askAge) {
    // Answer first (still with visit chips so glass options always exist),
    // then age chips as the focused next step.
    await send({
      text: answerText,
      quick_replies: toQuickReplies(VISIT_OPTIONS),
    });
    await sleep(ageAskDelayMs);
    await send({
      text: AGE_ASK_TEXT,
      quick_replies: toQuickReplies(AGE_OPTIONS),
    });
    return {
      step: 'chatting',
      age: current.age,
      problem: ai.problem || current.problem,
      aiSource: ai.source,
      triage: ai.triage,
      askedAge: true,
      chips: 'age',
    };
  }

  // Age known → answer + visit glass chips (always)
  await send({
    text: answerText,
    quick_replies: toQuickReplies(VISIT_OPTIONS),
  });

  return {
    step: 'chatting',
    age: current.age,
    problem: ai.problem || current.problem,
    aiSource: ai.source,
    triage: ai.triage,
    askedAge: false,
    chips: 'visit',
  };
}

module.exports = {
  IntakeFormStore,
  handleConversation,
  resolveAge,
  resolveVisit,
  AGE_OPTIONS,
  VISIT_OPTIONS,
  AGE_ASK_TEXT,
  VISIT_ASK_TEXT,
  toQuickReplies,
};
