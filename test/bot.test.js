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
              message: { mid: 'm1', text: 'hi' },
            },
            {
              sender: { id: 'PAGE1' },
              message: { mid: 'm2', text: 'echo', is_echo: true },
            },
          ],
        },
      ],
    };
    const messages = extractInboundMessages(body);
    assert.equal(messages.length, 1);
    assert.equal(messages[0].senderId, 'USER1');
  });

  it('extracts incomplete message_edit events for mid lookup', () => {
    const body = {
      object: 'instagram',
      entry: [
        {
          messaging: [{ message_edit: { mid: 'MID123', num_edit: 0 } }],
        },
      ],
    };
    const messages = extractInboundMessages(body);
    assert.equal(messages[0].needsLookup, true);
    assert.equal(messages[0].mid, 'MID123');
  });
});

describe('isInstagramUserToken', () => {
  it('detects IG-prefixed tokens', () => {
    assert.equal(isInstagramUserToken('IGABBxxxx'), true);
    assert.equal(isInstagramUserToken('EAABxxxx'), false);
  });
});

describe('intake form', () => {
  it('parses age and problem', () => {
    assert.equal(parseAge('۳۲'), 32);
    assert.equal(resolveProblem('زانو', null), 'زانو');
    assert.equal(resolveProblem(null, 'PROBLEM_HAND'), 'دست');
  });

  it('sends explanation + form card', async () => {
    const store = new IntakeFormStore();
    const texts = [];
    const templates = [];

    const result = await handleIntakeForm({
      senderId: 'u1',
      text: 'سلام',
      store,
      formUrl: 'https://example.com/form?uid=u1',
      sendText: async (t) => {
        texts.push(t);
      },
      sendTemplate: async (t) => {
        templates.push(t);
      },
    });

    assert.equal(result.status, 'form_sent');
    assert.match(texts[0], /قبل از اینکه/);
    assert.match(texts[0], /سن/);
    assert.match(texts[0], /لگن/);
    assert.equal(templates[0].buttonTitle, 'تکمیل فرم');
    assert.equal(templates[0].buttonUrl, 'https://example.com/form?uid=u1');
    assert.equal(store.get('u1').status, 'form_sent');
  });
});
