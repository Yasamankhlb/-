'use strict';

const fs = require('fs');
const path = require('path');

/** @typedef {'idle' | 'awaiting_age' | 'awaiting_problem' | 'done'} FormStep */

const AGE_OPTIONS = [
  { title: 'زیر ۲۰', payload: 'AGE_LT_20', label: 'زیر ۲۰' },
  { title: '۲۰ تا ۳۰', payload: 'AGE_20_30', label: '۲۰ تا ۳۰' },
  { title: '۳۰ تا ۴۵', payload: 'AGE_30_45', label: '۳۰ تا ۴۵' },
  { title: '۴۵ تا ۶۰', payload: 'AGE_45_60', label: '۴۵ تا ۶۰' },
  { title: 'بالای ۶۰', payload: 'AGE_GT_60', label: 'بالای ۶۰' },
];

const PROBLEM_OPTIONS = [
  { title: 'لگن', payload: 'PROBLEM_HIP', label: 'لگن' },
  { title: 'زانو', payload: 'PROBLEM_KNEE', label: 'زانو' },
  { title: 'دست', payload: 'PROBLEM_HAND', label: 'دست' },
];

const AGE_BY_PAYLOAD = Object.fromEntries(AGE_OPTIONS.map((o) => [o.payload, o.label]));
const AGE_BY_TEXT = Object.fromEntries(AGE_OPTIONS.map((o) => [o.label, o.label]));
const PROBLEM_BY_PAYLOAD = Object.fromEntries(
  PROBLEM_OPTIONS.map((o) => [o.payload, o.label])
);
const PROBLEM_BY_TEXT = Object.fromEntries(
  PROBLEM_OPTIONS.map((o) => [o.label, o.label])
);

const SESSION_FILE = path.join(__dirname, '..', '.sessions.json');

class IntakeFormStore {
  constructor(filePath = SESSION_FILE) {
    this.filePath = filePath;
    /** @type {Map<string, { step: FormStep, age?: string, problem?: string, updatedAt: number }>} */
    this.sessions = new Map();
    this.#load();
  }

  #load() {
    try {
      if (!fs.existsSync(this.filePath)) return;
      const raw = JSON.parse(fs.readFileSync(this.filePath, 'utf8'));
      for (const [k, v] of Object.entries(raw || {})) {
        this.sessions.set(k, v);
      }
    } catch (_err) {
      // ignore corrupt session file
    }
  }

  #save() {
    const obj = Object.fromEntries(this.sessions.entries());
    fs.writeFileSync(this.filePath, JSON.stringify(obj, null, 2));
  }

  get(senderId) {
    return this.sessions.get(senderId) || { step: 'idle', updatedAt: Date.now() };
  }

  set(senderId, data) {
    this.sessions.set(senderId, { ...data, updatedAt: Date.now() });
    this.#save();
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

function resolveProblem(text, payload) {
  if (payload && PROBLEM_BY_PAYLOAD[payload]) return PROBLEM_BY_PAYLOAD[payload];
  const cleaned = String(text || '').trim();
  return PROBLEM_BY_TEXT[cleaned] || null;
}

function introText() {
  return (
    'سلام، ممنون از پیام‌تون.\n\n' +
    'قبل از اینکه بتونیم جواب بدیم، لازم است این دو مورد را به ما بگویید:\n' +
    '۱) سن\n' +
    '۲) نوع مشکل (لگن / زانو / دست)\n\n' +
    'از گزینه‌های شیشه‌ای زیر انتخاب کنید.'
  );
}

async function handleIntakeForm({ senderId, text, payload = null, store, send }) {
  const session = store.get(senderId);
  const incoming = String(text || '').trim();
  const lower = incoming.toLowerCase();
  const wantsRestart =
    lower === 'شروع' ||
    lower === 'start' ||
    lower === 'از اول' ||
    incoming === 'فرم';

  const ageValue = resolveAge(incoming, payload);
  const problemValue = resolveProblem(incoming, payload);

  if (session.step === 'idle' || session.step === 'done' || wantsRestart) {
    if (ageValue && !wantsRestart) {
      store.set(senderId, { step: 'awaiting_problem', age: ageValue });
      await send({
        text: `سن ثبت شد: ${ageValue}\n\nنوع مشکل را انتخاب کنید:`,
        quick_replies: toQuickReplies(PROBLEM_OPTIONS),
      });
      return { step: 'awaiting_problem', age: ageValue };
    }

    store.set(senderId, { step: 'awaiting_age' });
    await send({ text: introText() });
    await send({
      text: 'سن شما کدام است؟',
      quick_replies: toQuickReplies(AGE_OPTIONS),
    });
    return { step: 'awaiting_age' };
  }

  if (session.step === 'awaiting_age') {
    if (!ageValue) {
      await send({
        text: 'لطفاً یکی از گزینه‌های سن را لمس کنید:',
        quick_replies: toQuickReplies(AGE_OPTIONS),
      });
      return { step: 'awaiting_age' };
    }

    store.set(senderId, { step: 'awaiting_problem', age: ageValue });
    await send({
      text: `سن ثبت شد: ${ageValue}\n\nنوع مشکل را انتخاب کنید:`,
      quick_replies: toQuickReplies(PROBLEM_OPTIONS),
    });
    return { step: 'awaiting_problem', age: ageValue };
  }

  if (session.step === 'awaiting_problem') {
    if (!problemValue) {
      if (ageValue) {
        store.set(senderId, { step: 'awaiting_problem', age: ageValue });
      }
      await send({
        text: 'لطفاً یکی از گزینه‌های مشکل را لمس کنید:',
        quick_replies: toQuickReplies(PROBLEM_OPTIONS),
      });
      return { step: 'awaiting_problem', age: store.get(senderId).age };
    }

    const age = session.age;
    store.set(senderId, {
      step: 'done',
      age,
      problem: problemValue,
    });

    await send({
      text:
        'ثبت شد.\n\n' +
        `سن: ${age}\n` +
        `مشکل: ${problemValue}\n\n` +
        'ممنون. الان می‌تونیم بهتر راهنمایی‌تون کنیم.\n' +
        'برای شروع دوباره بنویسید: شروع',
    });
    return { step: 'done', age, problem: problemValue };
  }

  store.set(senderId, { step: 'awaiting_age' });
  await send({ text: introText() });
  await send({
    text: 'سن شما کدام است؟',
    quick_replies: toQuickReplies(AGE_OPTIONS),
  });
  return { step: 'awaiting_age' };
}

module.exports = {
  IntakeFormStore,
  handleIntakeForm,
  resolveAge,
  resolveProblem,
  AGE_OPTIONS,
  PROBLEM_OPTIONS,
  toQuickReplies,
  introText,
};
