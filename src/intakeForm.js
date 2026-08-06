'use strict';

/** @typedef {'idle' | 'awaiting_age' | 'awaiting_problem' | 'done'} FormStep */

const PROBLEM_OPTIONS = [
  { title: 'لگن', payload: 'PROBLEM_HIP', label: 'لگن' },
  { title: 'زانو', payload: 'PROBLEM_KNEE', label: 'زانو' },
  { title: 'دست', payload: 'PROBLEM_HAND', label: 'دست' },
];

const PROBLEM_BY_PAYLOAD = Object.fromEntries(
  PROBLEM_OPTIONS.map((o) => [o.payload, o.label])
);

const PROBLEM_BY_TEXT = Object.fromEntries(
  PROBLEM_OPTIONS.map((o) => [o.label, o.label])
);

/**
 * In-memory intake form sessions per Instagram sender.
 * Replace with Redis/DB for production multi-instance deploys.
 */
class IntakeFormStore {
  constructor() {
    /** @type {Map<string, { step: FormStep, age?: number, problem?: string, updatedAt: number }>} */
    this.sessions = new Map();
  }

  get(senderId) {
    return this.sessions.get(senderId) || { step: 'idle', updatedAt: Date.now() };
  }

  set(senderId, data) {
    this.sessions.set(senderId, { ...data, updatedAt: Date.now() });
  }

  clear(senderId) {
    this.sessions.delete(senderId);
  }
}

function parseAge(text) {
  if (!text) return null;
  const normalized = String(text)
    .replace(/[۰-۹]/g, (d) => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d)))
    .replace(/[٠-٩]/g, (d) => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)))
    .trim();
  const match = normalized.match(/\d{1,3}/);
  if (!match) return null;
  const age = Number(match[0]);
  if (!Number.isFinite(age) || age < 1 || age > 120) return null;
  return age;
}

function resolveProblem(text, payload) {
  if (payload && PROBLEM_BY_PAYLOAD[payload]) {
    return PROBLEM_BY_PAYLOAD[payload];
  }
  const cleaned = String(text || '').trim();
  if (PROBLEM_BY_TEXT[cleaned]) return PROBLEM_BY_TEXT[cleaned];
  return null;
}

/**
 * Build Instagram quick-reply options for problem type.
 */
function problemQuickReplies() {
  return PROBLEM_OPTIONS.map((o) => ({
    content_type: 'text',
    title: o.title,
    payload: o.payload,
  }));
}

/**
 * Drive the intake form conversation.
 *
 * @param {{
 *   senderId: string,
 *   text: string,
 *   payload?: string|null,
 *   store: IntakeFormStore,
 *   send: (message: object) => Promise<unknown>
 * }} args
 */
async function handleIntakeForm({ senderId, text, payload = null, store, send }) {
  const session = store.get(senderId);
  const incoming = String(text || '').trim();
  const lower = incoming.toLowerCase();
  const wantsRestart =
    lower === 'شروع' ||
    lower === 'start' ||
    lower === 'از اول' ||
    incoming === '🔄';

  if (session.step === 'idle' || wantsRestart || session.step === 'done') {
    store.set(senderId, { step: 'awaiting_age' });
    await send({
      text:
        'سلام 👋\nبرای ثبت نوبت، لطفاً سنتان را به عدد وارد کنید.\n(مثال: ۳۲)',
    });
    return { step: 'awaiting_age' };
  }

  if (session.step === 'awaiting_age') {
    const age = parseAge(incoming);
    if (age == null) {
      await send({
        text: 'سن معتبر نیست. لطفاً فقط عدد سن را بفرستید (مثلاً ۲۸).',
      });
      return { step: 'awaiting_age' };
    }

    store.set(senderId, { step: 'awaiting_problem', age });
    await send({
      text: 'نوع مشکل خود را انتخاب کنید:',
      quick_replies: problemQuickReplies(),
    });
    return { step: 'awaiting_problem', age };
  }

  if (session.step === 'awaiting_problem') {
    const problem = resolveProblem(incoming, payload);
    if (!problem) {
      await send({
        text: 'لطفاً یکی از گزینه‌های زیر را انتخاب کنید:',
        quick_replies: problemQuickReplies(),
      });
      return { step: 'awaiting_problem', age: session.age };
    }

    store.set(senderId, {
      step: 'done',
      age: session.age,
      problem,
    });

    await send({
      text:
        `ثبت شد ✅\n\n` +
        `سن: ${session.age}\n` +
        `مشکل: ${problem}\n\n` +
        `به زودی با شما تماس می‌گیریم.\n` +
        `برای شروع دوباره بنویسید: شروع`,
    });
    return { step: 'done', age: session.age, problem };
  }

  store.set(senderId, { step: 'awaiting_age' });
  await send({
    text: 'سلام 👋\nلطفاً سنتان را به عدد وارد کنید.',
  });
  return { step: 'awaiting_age' };
}

module.exports = {
  IntakeFormStore,
  handleIntakeForm,
  parseAge,
  resolveProblem,
  problemQuickReplies,
  PROBLEM_OPTIONS,
};
