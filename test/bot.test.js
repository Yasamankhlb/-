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
  handleIntakeForm,
  resolveAge,
  resolveProblem,
} = require('../src/intakeForm');
const { fallbackSecretaryReply, secretaryReply } = require('../src/secretary');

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
                text: 'زانو',
                quick_reply: { payload: 'PROBLEM_KNEE' },
              },
            },
          ],
        },
      ],
    };
    assert.equal(extractInboundMessages(body)[0].payload, 'PROBLEM_KNEE');
  });
});

describe('intake + secretary', () => {
  it('resolves options', () => {
    assert.equal(resolveAge('۴۵ تا ۶۰', null), '۴۵ تا ۶۰');
    assert.equal(resolveProblem('دست', null), 'دست');
  });

  it('completes form then hands off to AI chat', async () => {
    const tmp = path.join(os.tmpdir(), `sess-${Date.now()}.json`);
    const store = new IntakeFormStore(tmp);
    const sent = [];
    const send = async (m) => sent.push(m);

    await handleIntakeForm({ senderId: 'u1', text: 'سلام', store, send });
    await handleIntakeForm({
      senderId: 'u1',
      text: '۳۰ تا ۴۵',
      payload: 'AGE_30_45',
      store,
      send,
    });
    const done = await handleIntakeForm({
      senderId: 'u1',
      text: 'زانو',
      payload: 'PROBLEM_KNEE',
      store,
      send,
    });
    assert.equal(done.step, 'chatting');

    const chat = await handleIntakeForm({
      senderId: 'u1',
      text: 'درد دارم وقتی راه می‌روم',
      store,
      send,
    });
    assert.equal(chat.handoffToAi, true);
    assert.equal(chat.problem, 'زانو');

    fs.unlinkSync(tmp);
  });

  it('fallback secretary stays short and safe', () => {
    const text = fallbackSecretaryReply({
      age: '۳۰ تا ۴۵',
      problem: 'زانو',
      text: 'درد و تورم دارم',
    });
    assert.match(text, /زانو|نوبت|ویزیت/);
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
    assert.match(res.text, /نوبت/);
    if (prev) process.env.OPENAI_API_KEY = prev;
  });
});
