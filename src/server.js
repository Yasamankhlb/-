'use strict';

require('dotenv').config();

const express = require('express');
const { verifySignature } = require('./verifySignature');
const { ReplyCooldown } = require('./cooldown');
const { sendTextMessage, extractInboundMessages } = require('./instagram');

const {
  PORT = '3000',
  VERIFY_TOKEN,
  META_APP_SECRET,
  PAGE_ACCESS_TOKEN,
  AUTO_REPLY_TEXT = 'سلام؛ به زودی به شما جواب خواهم داد',
  REPLY_COOLDOWN_HOURS = '24',
  GRAPH_API_VERSION = 'v21.0',
  SKIP_SIGNATURE_VERIFY = 'false',
} = process.env;

const app = express();
const cooldown = new ReplyCooldown(Number(REPLY_COOLDOWN_HOURS) || 24);

// Keep raw body for HMAC verification
app.use(
  express.json({
    verify: (req, _res, buf) => {
      req.rawBody = buf;
    },
  })
);

app.get('/', (_req, res) => {
  res.type('text').send('Instagram DM auto-reply webhook is running.');
});

/**
 * Meta webhook verification (GET)
 * Dashboard → Webhooks → Callback URL = https://YOUR_HOST/webhook
 */
app.get('/webhook', (req, res) => {
  const mode = req.query['hub.mode'];
  const token = req.query['hub.verify_token'];
  const challenge = req.query['hub.challenge'];

  if (mode === 'subscribe' && token && token === VERIFY_TOKEN) {
    console.log('Webhook verified');
    return res.status(200).send(challenge);
  }

  console.warn('Webhook verification failed', { mode, tokenMatch: token === VERIFY_TOKEN });
  return res.sendStatus(403);
});

/**
 * Incoming Instagram / Messenger events (POST)
 */
app.post('/webhook', async (req, res) => {
  // Always acknowledge quickly so Meta does not retry
  res.sendStatus(200);

  try {
    const skipVerify = SKIP_SIGNATURE_VERIFY === 'true';
    if (!skipVerify) {
      const signature = req.get('X-Hub-Signature-256');
      if (!verifySignature(req.rawBody, signature, META_APP_SECRET)) {
        console.warn('Invalid webhook signature — ignoring payload');
        return;
      }
    }

    const objectType = req.body?.object;
    if (objectType !== 'instagram' && objectType !== 'page') {
      return;
    }

    const messages = extractInboundMessages(req.body);
    for (const msg of messages) {
      console.log('Inbound DM', {
        from: msg.senderId,
        text: msg.text?.slice(0, 80) || '(non-text)',
      });

      if (!cooldown.shouldReply(msg.senderId)) {
        console.log('Cooldown active, skip reply for', msg.senderId);
        continue;
      }

      try {
        await sendTextMessage({
          pageAccessToken: PAGE_ACCESS_TOKEN,
          recipientId: msg.senderId,
          text: AUTO_REPLY_TEXT,
          apiVersion: GRAPH_API_VERSION,
        });
        cooldown.markReplied(msg.senderId);
        console.log('Auto-replied to', msg.senderId);
      } catch (err) {
        console.error('Failed to send reply:', err.message);
      }
    }
  } catch (err) {
    console.error('Webhook handler error:', err);
  }
});

function assertConfig() {
  const missing = [];
  if (!VERIFY_TOKEN) missing.push('VERIFY_TOKEN');
  if (!PAGE_ACCESS_TOKEN) missing.push('PAGE_ACCESS_TOKEN');
  if (!META_APP_SECRET && SKIP_SIGNATURE_VERIFY !== 'true') {
    missing.push('META_APP_SECRET');
  }
  if (missing.length) {
    console.warn(
      'Missing env vars (set them in .env before going live):',
      missing.join(', ')
    );
  }
}

assertConfig();

if (require.main === module) {
  app.listen(Number(PORT), () => {
    console.log(`Listening on http://0.0.0.0:${PORT}`);
    console.log(`Webhook path: /webhook`);
    console.log(`Auto-reply: ${AUTO_REPLY_TEXT}`);
  });
}

module.exports = { app };
