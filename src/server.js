'use strict';

require('dotenv').config();

const express = require('express');
const { verifySignature } = require('./verifySignature');
const { ReplyCooldown } = require('./cooldown');
const {
  sendTextMessage,
  extractInboundMessages,
  fetchMessageByMid,
  isInstagramUserToken,
} = require('./instagram');

const {
  PORT = '3000',
  VERIFY_TOKEN,
  META_APP_SECRET,
  PAGE_ACCESS_TOKEN,
  INSTAGRAM_ACCESS_TOKEN,
  IG_USER_ID = 'me',
  AUTO_REPLY_TEXT = 'سلام؛ به زودی به شما جواب خواهم داد',
  REPLY_COOLDOWN_HOURS = '24',
  GRAPH_API_VERSION = 'v21.0',
  SKIP_SIGNATURE_VERIFY = 'false',
} = process.env;

const ACCESS_TOKEN = INSTAGRAM_ACCESS_TOKEN || PAGE_ACCESS_TOKEN;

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
  const mode = isInstagramUserToken(ACCESS_TOKEN || '')
    ? 'instagram-login'
    : 'facebook-page';
  res
    .type('text')
    .send(`Instagram DM auto-reply webhook is running (${mode}).`);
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

  console.warn('Webhook verification failed', {
    mode,
    tokenMatch: token === VERIFY_TOKEN,
  });
  return res.sendStatus(403);
});

/**
 * Incoming Instagram / Messenger events (POST)
 */
app.post('/webhook', async (req, res) => {
  // Always acknowledge quickly so Meta does not retry
  res.sendStatus(200);

  try {
    console.log(
      'Webhook POST received',
      JSON.stringify(
        {
          object: req.body?.object,
          entryCount: Array.isArray(req.body?.entry) ? req.body.entry.length : 0,
          keys: req.body ? Object.keys(req.body) : [],
        },
        null,
        0
      )
    );
    console.log('Webhook body:', JSON.stringify(req.body));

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
      console.warn('Ignoring webhook object type:', objectType);
      return;
    }

    const messages = extractInboundMessages(req.body);
    for (const msg of messages) {
      let senderId = msg.senderId;
      let text = msg.text || '';

      if (msg.needsLookup && msg.mid) {
        try {
          const full = await fetchMessageByMid({
            accessToken: ACCESS_TOKEN,
            mid: msg.mid,
            apiVersion: GRAPH_API_VERSION,
          });
          if (full?.senderId) senderId = full.senderId;
          if (full?.text) text = full.text;
          console.log('Resolved message_edit mid', {
            username: full?.username,
            from: senderId,
            text: text?.slice(0, 80) || '(non-text)',
          });
        } catch (err) {
          console.error('Failed to resolve mid:', err.message);
          continue;
        }
      }

      if (!senderId) {
        console.warn('No senderId after lookup, skip');
        continue;
      }

      console.log('Inbound DM', {
        from: senderId,
        text: text?.slice(0, 80) || '(non-text)',
      });

      if (!cooldown.shouldReply(senderId)) {
        console.log('Cooldown active, skip reply for', senderId);
        continue;
      }

      try {
        await sendTextMessage({
          accessToken: ACCESS_TOKEN,
          recipientId: senderId,
          text: AUTO_REPLY_TEXT,
          apiVersion: GRAPH_API_VERSION,
          igUserId: IG_USER_ID,
        });
        cooldown.markReplied(senderId);
        console.log('Auto-replied to', senderId);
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
  if (!ACCESS_TOKEN) missing.push('INSTAGRAM_ACCESS_TOKEN or PAGE_ACCESS_TOKEN');
  if (!META_APP_SECRET && SKIP_SIGNATURE_VERIFY !== 'true') {
    missing.push('META_APP_SECRET');
  }
  if (missing.length) {
    console.warn(
      'Missing env vars (set them in .env before going live):',
      missing.join(', ')
    );
  } else if (isInstagramUserToken(ACCESS_TOKEN)) {
    console.log('Auth mode: Instagram Login (graph.instagram.com)');
  } else {
    console.log('Auth mode: Facebook Page (graph.facebook.com)');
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
