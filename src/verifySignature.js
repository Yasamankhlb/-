'use strict';

const crypto = require('crypto');

/**
 * Verify X-Hub-Signature-256 from Meta webhooks.
 * @param {Buffer} rawBody
 * @param {string|undefined} signatureHeader
 * @param {string} appSecret
 * @returns {boolean}
 */
function verifySignature(rawBody, signatureHeader, appSecret) {
  if (!appSecret || !signatureHeader || !Buffer.isBuffer(rawBody)) {
    return false;
  }

  const expected =
    'sha256=' +
    crypto.createHmac('sha256', appSecret).update(rawBody).digest('hex');

  const a = Buffer.from(expected);
  const b = Buffer.from(signatureHeader);

  if (a.length !== b.length) {
    return false;
  }

  return crypto.timingSafeEqual(a, b);
}

module.exports = { verifySignature };
