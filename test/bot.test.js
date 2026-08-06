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
  parseAge,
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

  it('rejects a bad signature', () => {
    const body = Buffer.from('{"object":"instagram"}');
    assert.equal(verifySignature(body, 'sha256=deadbeef', 'secret'), false);
  });
});

describe('extractInboundMessages', () => {
  it('extracts text DMs and skips echoes', () => {
    const body = {
      object: 'instagram',
      entry: [
        {
          messaging: [
            {
              sender: { id: 'USER1' },
              recipient: { id: 'PAGE1' },
              message: { mid: 'm1', text: 'hi' },
            },
            {
              sender: { id: 'PAGE1' },
              recipient: { id: 'USER1' },
              message: { mid: 'm2', text: 'echo', is_echo: true },
            },
          ],
        },
      ],
    };

    const messages = extractInboundMessages(body);
    assert.equal(messages.length, 1);
    assert.equal(messages[0].senderId, 'USER1');
    assert.equal(messages[0].text, 'hi');
  });

  it('extracts incomplete message_edit events for mid lookup', () => {
    const body = {
      object: 'instagram',
      entry: [
        {
          messaging: [
            {
              timestamp: 1,
              message_edit: { mid: 'MID123', num_edit: 0 },
            },
          ],
        },
      ],
    };

    const messages = extractInboundMessages(body);
    assert.equal(messages.length, 1);
    assert.equal(messages[0].mid, 'MID123');
    assert.equal(messages[0].needsLookup, true);
  });

  it('extracts quick_reply payload', () => {
    const body = {
      object: 'instagram',
      entry: [
        {
          messaging: [
            {
              sender: { id: 'USER1' },
              message: {
                mid: 'm3',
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
  it('detects IG-prefixed tokens', () => {
    assert.equal(isInstagramUserToken('IGABBxxxx'), true);
    assert.equal(isInstagramUserToken('EAABxxxx'), false);
  });
});

describe('intake form', () => {
  it('parses Persian digits for age', () => {
    assert.equal(parseAge('۳۲'), 32);
    assert.equal(parseAge('سن من 28 است'), 28);
    assert.equal(parseAge('abc'), null);
  });

  it('resolves problem from payload or text', () => {
    assert.equal(resolveProblem('زانو', 'PROBLEM_KNEE'), 'زانو');
    assert.equal(resolveProblem('لگن', null), 'لگن');
    assert.equal(resolveProblem('شانه', null), null);
  });

  it('walks age → problem → confirmation', async () => {
    const store = new IntakeFormStore();
    const sent = [];
    const send = async (msg) => {
      sent.push(msg);
    };

    await handleIntakeForm({
      senderId: 'u1',
      text: 'سلام',
      store,
      send,
    });
    assert.equal(store.get('u1').step, 'awaiting_age');
    assert.match(sent.at(-1).text, /سن/);

    await handleIntakeForm({
      senderId: 'u1',
      text: '۴۵',
      store,
      send,
    });
    assert.equal(store.get('u1').step, 'awaiting_problem');
    assert.equal(store.get('u1').age, 45);
    assert.ok(sent.at(-1).quick_replies?.length === 3);

    await handleIntakeForm({
      senderId: 'u1',
      text: 'زانو',
      payload: 'PROBLEM_KNEE',
      store,
      send,
    });
    assert.equal(store.get('u1').step, 'done');
    assert.match(sent.at(-1).text, /ثبت شد/);
    assert.match(sent.at(-1).text, /۴۵|45/);
    assert.match(sent.at(-1).text, /زانو/);
  });
});
