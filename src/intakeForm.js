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

const WEEKDAY_FA = [
  'یکشنبه',
  'دوشنبه',
  'سه‌شنبه',
  'چهارشنبه',
  'پنجشنبه',
  'جمعه',
  'شنبه',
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

function toFaDigits(value) {
  return String(value).replace(/\d/g, (d) => '۰۱۲۳۴۵۶۷۸۹'[Number(d)]);
}

function pad2(n) {
  return String(n).padStart(2, '0');
}

/**
 * Random appointment chips on even calendar days, hours 14–20 (۲ تا ۸).
 * Instagram quick-reply title max length is 20.
 */
function generateEvenDaySlots({
  count = 5,
  fromDate = new Date(),
  random = Math.random,
} = {}) {
  const hours = [14, 15, 16, 17, 18, 19, 20];
  const start = new Date(fromDate);
  start.setHours(0, 0, 0, 0);

  const evenDays = [];
  for (let i = 1; i <= 40 && evenDays.length < 12; i++) {
    const d = new Date(start);
    d.setDate(start.getDate() + i);
    if (d.getDate() % 2 === 0) evenDays.push(d);
  }

  const pool = [];
  for (const d of evenDays) {
    for (const h of hours) {
      const y = d.getFullYear();
      const m = pad2(d.getMonth() + 1);
      const day = pad2(d.getDate());
      const iso = `${y}-${m}-${day}`;
      const time = `${pad2(h)}:00`;
      const weekday = WEEKDAY_FA[d.getDay()];
      // e.g. "۴ شنبه ۱۶:۰۰" — keep ≤ 20 chars
      const title = toFaDigits(`${d.getDate()} ${weekday} ${h}:۰۰`);
      pool.push({
        title: title.slice(0, 20),
        payload: `SLOT_${iso}_${pad2(h)}00`,
        label: `${weekday} ${toFaDigits(d.getDate())} — ساعت ${toFaDigits(h)}`,
        iso,
        hour: h,
      });
    }
  }

  const slots = [];
  const used = new Set();
  while (slots.length < count && used.size < pool.length) {
    const idx = Math.floor(random() * pool.length);
    if (used.has(idx)) continue;
    used.add(idx);
    slots.push(pool[idx]);
  }
  return slots.sort((a, b) =>
    a.iso === b.iso ? a.hour - b.hour : a.iso.localeCompare(b.iso)
  );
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

function resolveSlot(text, payload, offeredSlots = []) {
  if (payload && String(payload).startsWith('SLOT_')) {
    const found = offeredSlots.find((s) => s.payload === payload);
    if (found) return found;
    return { payload, label: String(text || payload), title: String(text || payload) };
  }
  const cleaned = String(text || '').trim();
  const byTitle = offeredSlots.find((s) => s.title === cleaned || s.label === cleaned);
  return byTitle || null;
}

const AGE_ASK_TEXT = 'برای راهنمایی بهتر سن‌تون رو بگید.';
const VISIT_ASK_TEXT = 'کدوم نوع ویزیت براتون مناسبه؟';
const SLOT_ASK_TEXT =
  'لطفاً یکی از زمان‌های زیر را انتخاب کنید (روزهای زوج، ساعت ۲ تا ۸):';

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function askVisitType(send) {
  await send({
    text: VISIT_ASK_TEXT,
    quick_replies: toQuickReplies(VISIT_OPTIONS),
  });
}

async function askSlotChips(send, store, senderId, sessionExtra = {}) {
  const slots = generateEvenDaySlots({ count: 5 });
  store.set(senderId, {
    ...store.get(senderId),
    ...sessionExtra,
    offeredSlots: slots,
    step: 'chatting',
  });
  await send({
    text: SLOT_ASK_TEXT,
    quick_replies: toQuickReplies(slots),
  });
  return slots;
}

/**
 * Flow:
 * 1) answer content
 * 2) ask visit type with glass chips (never free-text day)
 * 3) after visit type → random even-day slots 2–8 as glass chips
 */
async function handleConversation({
  senderId,
  text,
  payload = null,
  store,
  send,
  askAi,
  ageAskDelayMs = 1200,
  stepDelayMs = 600,
}) {
  const session = store.get(senderId);
  const incoming = String(text || '').trim();
  const ageValue = resolveAge(incoming, payload);
  const visitValue = resolveVisit(incoming, payload);
  const slotValue = resolveSlot(incoming, payload, session.offeredSlots || []);
  const wantsRestart =
    ['شروع', 'start', 'از اول', 'فرم'].includes(incoming.toLowerCase());

  // Slot chip
  if (slotValue) {
    const visit = session.preferredVisit || 'نوبت';
    store.set(senderId, {
      step: 'chatting',
      age: session.age,
      problem: session.problem,
      preferredVisit: visit,
      bookedSlot: slotValue.label || slotValue.title,
      offeredSlots: session.offeredSlots || [],
      history: session.history || [],
    });
    await send({
      text:
        `ثبت شد.\n` +
        `نوع ویزیت: ${visit}\n` +
        `زمان: ${slotValue.label || slotValue.title}\n\n` +
        'اگر نیاز به تغییر داشتید دوباره نوع ویزیت را انتخاب کنید.',
      quick_replies: toQuickReplies(VISIT_OPTIONS),
    });
    return {
      step: 'chatting',
      savedSlot: true,
      bookedSlot: slotValue.label || slotValue.title,
      chips: 'visit',
    };
  }

  // Age chip → then ask visit type (not day)
  if (ageValue) {
    store.set(senderId, {
      step: 'chatting',
      age: ageValue,
      problem: session.problem,
      history: session.history || [],
    });
    await send({
      text: `متشکرم، سن‌تان ثبت شد: ${ageValue}.`,
    });
    await sleep(stepDelayMs);
    await askVisitType(send);
    return { step: 'chatting', age: ageValue, savedAge: true, chips: 'visit' };
  }

  // Visit type chip → even-day random slots
  if (visitValue) {
    store.set(senderId, {
      step: 'chatting',
      age: session.age,
      problem: session.problem,
      preferredVisit: visitValue,
      history: session.history || [],
    });
    await send({
      text: `عالی، «${visitValue}» انتخاب شد.`,
    });
    await sleep(stepDelayMs);
    const slots = await askSlotChips(send, store, senderId, {
      preferredVisit: visitValue,
      age: session.age,
      problem: session.problem,
    });
    return {
      step: 'chatting',
      age: session.age,
      preferredVisit: visitValue,
      savedVisit: true,
      chips: 'slot',
      slotCount: slots.length,
    };
  }

  if (wantsRestart) {
    store.set(senderId, {
      step: 'idle',
      age: undefined,
      problem: undefined,
      preferredVisit: undefined,
      bookedSlot: undefined,
      offeredSlots: [],
      history: [],
    });
  }

  const current = store.get(senderId);
  const askAge = !current.age;

  // Reply ONLY from this message's text — never inject stored age/problem/history.
  const ai = await askAi({
    text: incoming,
    age: null,
    problem: null,
    askAge: false,
    history: [],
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
    askAge ? `${answerText}\n\n${AGE_ASK_TEXT}` : `${answerText}\n\n${VISIT_ASK_TEXT}`
  );

  // 1) medical answer (no free-text day ask)
  await send({ text: answerText });

  if (askAge) {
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

  // 2) always ask visit type with glass chips
  await sleep(ageAskDelayMs);
  await askVisitType(send);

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
  resolveSlot,
  generateEvenDaySlots,
  AGE_OPTIONS,
  VISIT_OPTIONS,
  AGE_ASK_TEXT,
  VISIT_ASK_TEXT,
  SLOT_ASK_TEXT,
  toQuickReplies,
};
