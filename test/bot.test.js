'use strict';

const { describe, it } = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('crypto');
const { verifySignature } = require('../src/verifySignature');
const {
  extractInboundMessages,
  isInstagramUserToken,
} = require('../src/instagram');
const {
  IntakeFormStore,
  handleIntakeForm,
  resolveAge,
  resolveProblem,
} = require('../src/intakeForm');

describe('verifySignature', () => {
  it('accepts a valid Meta signature', () => {
    const secret = 'test_secret';
    const body = Buffer.from('{"object":"instagram"}');
    const signature =
      'sha256=' + crypto.createHmac('sha256', secret).update(body).digest('hex');
    assert.equal(verifySignature(body, signature, secret), true);
  });
});

describe('extractInboundMessages', () => {
  it('keeps quick_reply payload', () => {
    const body = {
      object: 'instagram',
      entry: [
        {
          messaging: [
            {
              sender: { id: 'U1' },
              message: {
                mid: 'm1',
                text: 'زانو',
                quick_reply: { payload: 'PROBLEM_KNEE' },
              },
            },
          ],
        },
      ],
    };
    const messages = extractInboundMessages(body);
    assert.equal(messages[0].payload, 'PROBLEM_KNEE');
  });
});

describe('isInstagramUserToken', () => {
  it('detects IG tokens', () => {
    assert.equal(isInstagramUserToken('IGAB'), true);
  });
});

describe('glass option intake', () => {
  it('resolves age and problem options', () => {
    assert.equal(resolveAge('۳۰ تا ۴۵', 'AGE_30_45'), '۳۰ تا ۴۵');
    assert.equal(resolveProblem('لگن', 'PROBLEM_HIP'), 'لگن');
  });

  it('explains first then shows age glass chips', async () => {
    const store = new IntakeFormStore();
    const sent = [];
    await handleIntakeForm({
      senderId: 'u1',
      text: 'سلام',
      store,
      send: async (msg) => sent.push(msg),
    });
    assert.match(sent[0].text, /قبل از اینکه بتونیم جواب بدیم/);
    assert.equal(sent[1].quick_replies?.length, 5);
    assert.equal(store.get('u1').step, 'awaiting_age');

    await handleIntakeForm({
      senderId: 'u1',
      text: '۳۰ تا ۴۵',
      payload: 'AGE_30_45',
      store,
      send: async (msg) => sent.push(msg),
    });
    assert.equal(sent.at(-1).quick_replies?.length, 3);
    assert.equal(store.get('u1').age, '۳۰ تا ۴۵');

    await handleIntakeForm({
      senderId: 'u1',
      text: 'زانو',
      payload: 'PROBLEM_KNEE',
      store,
      send: async (msg) => sent.push(msg),
    });
    assert.equal(store.get('u1').step, 'done');
    assert.match(sent.at(-1).text, /ثبت شد/);
  });
});
