'use strict';

const { describe, it } = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const os = require('os');
const fs = require('fs');
const crypto = require('crypto');
const { verifySignature } = require('../src/verifySignature');
const { extractInboundMessages } = require('../src/instagram');
const {
  IntakeFormStore,
  handleConversation,
  resolveAge,
} = require('../src/intakeForm');
const {
  fallbackSecretaryReply,
  secretaryReply,
  detectProblemFromText,
  detectTriage,
} = require('../src/secretary');

describe('verifySignature', () => {
  it('accepts valid signature', () => {
    const secret = 's';
    const body = Buffer.from('{}');
    const signature =
      'sha256=' + crypto.createHmac('sha256', secret).update(body).digest('hex');
    assert.equal(verifySignature(body, signature, secret), true);
  });
});

describe('extractInboundMessages', () => {
  it('reads quick_reply payload', () => {
    const body = {
      object: 'instagram',
      entry: [
        {
          messaging: [
            {
              sender: { id: 'U1' },
              message: {
                mid: 'm',
                text: '۳۰ تا ۴۵',
                quick_reply: { payload: 'AGE_30_45' },
              },
            },
          ],
        },
      ],
    };
    assert.equal(extractInboundMessages(body)[0].payload, 'AGE_30_45');
  });
});

describe('AI-first conversation', () => {
  it('resolves age options', () => {
    assert.equal(resolveAge('۴۵ تا ۶۰', null), '۴۵ تا ۶۰');
    assert.equal(resolveAge('', 'AGE_20_30'), '۲۰ تا ۳۰');
  });

  it('detects pelvic tilt from text', () => {
    assert.equal(detectProblemFromText('تینت قد و لگن'), 'تیلت لگن');
  });

  it('answers first then soft-asks age with chips', async () => {
    const tmp = path.join(os.tmpdir(), `sess-${Date.now()}.json`);
    const store = new IntakeFormStore(tmp);
    const sent = [];
    const send = async (m) => sent.push(m);

    const first = await handleConversation({
      senderId: 'u1',
      text: 'MRI لگن نرمال است ولی تیلت دارم',
      store,
      send,
      ageAskDelayMs: 0,
      stepDelayMs: 0,
      askAi: async ({ text, askAge }) => {
        assert.equal(askAge, false);
        return {
          text: 'پاسخ منشی درباره ' + text.slice(0, 10),
          source: 'test',
          problem: 'لگن',
        };
      },
    });

    assert.equal(first.askedAge, true);
    assert.equal(first.problem, 'لگن');
    assert.equal(first.chips, 'age');
    assert.equal(sent.length, 2);
    assert.equal(sent[0].quick_replies, undefined);
    assert.match(sent[0].text, /پاسخ منشی/);
    assert.match(sent[1].text, /برای راهنمایی بهتر سن‌تون رو بگید/);
    assert.ok(Array.isArray(sent[1].quick_replies));

    const agePick = await handleConversation({
      senderId: 'u1',
      text: '۳۰ تا ۴۵',
      payload: 'AGE_30_45',
      store,
      send,
      ageAskDelayMs: 0,
      stepDelayMs: 0,
      askAi: async () => ({ text: 'should not run', source: 'test' }),
    });
    assert.equal(agePick.savedAge, true);
    assert.equal(agePick.age, '۳۰ تا ۴۵');
    assert.equal(agePick.chips, 'visit');
    assert.match(sent.at(-1).text, /کدوم نوع ویزیت براتون مناسبه/);
    assert.ok(Array.isArray(sent.at(-1).quick_replies));

    const follow = await handleConversation({
      senderId: 'u1',
      text: 'درد زانو دارم',
      store,
      send,
      ageAskDelayMs: 0,
      stepDelayMs: 0,
      askAi: async ({ askAge, age }) => ({
        text: askAge ? 'should not ask age' : `باشه سن ${age}`,
        source: 'test',
        problem: 'زانو',
        triage: 'injection_physio',
      }),
    });
    assert.equal(follow.askedAge, false);
    assert.equal(follow.chips, 'visit');
    assert.match(sent.at(-1).text, /کدوم نوع ویزیت براتون مناسبه/);
    assert.ok(Array.isArray(sent.at(-1).quick_replies));

    const visitPick = await handleConversation({
      senderId: 'u1',
      text: 'نوبت حضوری',
      payload: 'VISIT_IN_PERSON',
      store,
      send,
      ageAskDelayMs: 0,
      stepDelayMs: 0,
      askAi: async () => ({ text: 'should not run', source: 'test' }),
    });
    assert.equal(visitPick.savedVisit, true);
    assert.equal(visitPick.preferredVisit, 'نوبت حضوری');
    assert.equal(visitPick.chips, 'slot');
    assert.ok(visitPick.slotCount >= 3);
    assert.match(sent.at(-1).text, /روزهای زوج|ساعت ۲ تا ۸/);
    assert.ok(Array.isArray(sent.at(-1).quick_replies));
    assert.ok(sent.at(-1).quick_replies[0].payload.startsWith('SLOT_'));

    const slotPayload = sent.at(-1).quick_replies[0].payload;
    const slotTitle = sent.at(-1).quick_replies[0].title;
    const booked = await handleConversation({
      senderId: 'u1',
      text: slotTitle,
      payload: slotPayload,
      store,
      send,
      askAi: async () => ({ text: 'should not run', source: 'test' }),
    });
    assert.equal(booked.savedSlot, true);
    assert.match(sent.at(-1).text, /ثبت شد/);

    fs.unlinkSync(tmp);
  });

  it('fallback secretary answers MRI tilt then asks age', () => {
    const text = fallbackSecretaryReply({
      text: 'ام آر آی لگن نرمال ولی تینت قد دارم',
      askAge: true,
    });
    assert.match(text, /MRI|تیلت|لگن/);
    assert.match(text, /برای راهنمایی بهتر سن‌تون رو بگید/);
  });

  it('fallback answers pill history from current content not old MRI', () => {
    const userText =
      'من ۴ دوره قرص چاقی مگابیسیک مصرف کردم گین آپ خوردم پاهام ترک خورد صبح نتونستم تکون بدم سیاتیک گفتن بنظرتون از قرصا هست؟';
    const text = fallbackSecretaryReply({
      age: '۴۵ تا ۶۰',
      problem: 'لگن',
      text: userText,
      askAge: false,
    });
    assert.match(text, /قرص|گین|دایرکت/);
    assert.doesNotMatch(text, /MRI لگن نرمال/);
    assert.doesNotMatch(text, /۴۵ تا ۶۰|سن حدودی/);
    assert.match(text, /ویزیت حضوری|کاندید/);
    assert.equal(detectTriage(userText), 'surgery');
  });

  it('triage CTAs: surgery / physio / mild online', () => {
    assert.equal(
      detectTriage('صبح نتونستم تکون بدم درد لگن شدید'),
      'surgery'
    );
    const physio = fallbackSecretaryReply({
      text: 'تیلت لگن دارم و درد متوسط',
      askAge: false,
    });
    assert.match(physio, /فیزیوتراپی|تزریق|حضوری/);
    assert.equal(detectTriage('تیلت لگن دارم و درد متوسط'), 'injection_physio');

    const mild = fallbackSecretaryReply({
      text: 'فقط گاهی کمی سفتی دارم چیز خاصی نیست',
      askAge: false,
    });
    assert.match(mild, /ویزیت آنلاین|آنلاین/);
    assert.equal(detectTriage('فقط گاهی کمی سفتی دارم چیز خاصی نیست'), 'mild');
  });

  it('secretaryReply uses fallback without API key', async () => {
    const prev = process.env.OPENAI_API_KEY;
    delete process.env.OPENAI_API_KEY;
    const res = await secretaryReply({
      text: 'نوبت می‌خوام',
      age: '۲۰ تا ۳۰',
      problem: 'لگن',
      apiKey: '',
    });
    assert.equal(res.source, 'fallback');
    assert.match(res.text, /ویزیت|شیشه‌ای/);
    if (prev) process.env.OPENAI_API_KEY = prev;
  });
});
