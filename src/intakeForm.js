'use strict';

const PROBLEM_OPTIONS = [
  { title: 'لگن', payload: 'PROBLEM_HIP', label: 'لگن' },
  { title: 'زانو', payload: 'PROBLEM_KNEE', label: 'زانو' },
  { title: 'دست', payload: 'PROBLEM_HAND', label: 'دست' },
];

/**
 * In-memory intake submissions + session markers.
 */
class IntakeFormStore {
  constructor() {
    /** @type {Map<string, { status: string, age?: number, problem?: string, updatedAt: number }>} */
    this.sessions = new Map();
    /** @type {Array<object>} */
    this.submissions = [];
  }

  get(senderId) {
    return (
      this.sessions.get(senderId) || {
        status: 'idle',
        updatedAt: Date.now(),
      }
    );
  }

  set(senderId, data) {
    this.sessions.set(senderId, { ...data, updatedAt: Date.now() });
  }

  addSubmission(entry) {
    this.submissions.unshift(entry);
    if (this.submissions.length > 200) this.submissions.length = 200;
  }
}

function parseAge(value) {
  if (value == null || value === '') return null;
  const normalized = String(value)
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
  if (payload) {
    const byPayload = PROBLEM_OPTIONS.find((o) => o.payload === payload);
    if (byPayload) return byPayload.label;
  }
  const cleaned = String(text || '').trim();
  const byText = PROBLEM_OPTIONS.find((o) => o.label === cleaned);
  return byText ? byText.label : null;
}

/**
 * Opening DM: explain why we need info, then a card button to the form.
 */
async function handleIntakeForm({
  senderId,
  text,
  store,
  sendText,
  sendTemplate,
  formUrl,
}) {
  const session = store.get(senderId);
  const incoming = String(text || '').trim().toLowerCase();
  const wantsRestart =
    incoming === 'شروع' ||
    incoming === 'start' ||
    incoming === 'از اول' ||
    incoming === 'فرم';

  if (session.status === 'submitted' && !wantsRestart) {
    await sendText(
      'اطلاعات شما قبلاً ثبت شده است.\nاگر می‌خواهید دوباره فرم را پر کنید، بنویسید: شروع'
    );
    return { status: 'already_submitted' };
  }

  store.set(senderId, { status: 'form_sent' });

  await sendText(
    'سلام، ممنون از پیام‌تون 🌿\n\n' +
      'قبل از اینکه بتونیم دقیق راهنمایی‌تون کنیم، لازم است این دو مورد را به ما بگویید:\n' +
      '• سن\n' +
      '• نوع مشکل (لگن / زانو / دست)\n\n' +
      'لطفاً فرم زیر را در یک صفحه تکمیل کنید.'
  );

  await sendTemplate({
    title: 'فرم ارزیابی اولیه',
    subtitle: 'سن و نوع مشکل را در یک کارت وارد کنید',
    buttonTitle: 'تکمیل فرم',
    buttonUrl: formUrl,
  });

  return { status: 'form_sent' };
}

module.exports = {
  IntakeFormStore,
  handleIntakeForm,
  parseAge,
  resolveProblem,
  PROBLEM_OPTIONS,
};
