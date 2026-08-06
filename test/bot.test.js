'use strict';

const { describe, it } = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('crypto');
const { verifySignature } = require('../src/verifySignature');
const {
  extractInboundMessages,
  isInstagramUserToken,
} = require('../src/instagram');
const { ReplyCooldown } = require('../src/cooldown');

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
});

describe('ReplyCooldown', () => {
  it('allows first reply then blocks within window', () => {
    const c = new ReplyCooldown(24);
    assert.equal(c.shouldReply('u1'), true);
    c.markReplied('u1');
    assert.equal(c.shouldReply('u1'), false);
    assert.equal(c.shouldReply('u2'), true);
  });
});

describe('isInstagramUserToken', () => {
  it('detects IG-prefixed tokens', () => {
    assert.equal(isInstagramUserToken('IGABBxxxx'), true);
    assert.equal(isInstagramUserToken('EAABxxxx'), false);
  });
});
