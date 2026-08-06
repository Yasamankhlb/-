'use strict';

require('dotenv').config();

const express = require('express');
const { verifySignature } = require('./verifySignature');
const {
  sendTextMessage,
  extractInboundMessages,
  fetchMessageByMid,
  isInstagramUserToken,
} = require('./instagram');
const { IntakeFormStore, handleIntakeForm } = require('./intakeForm');

const {
  PORT = '3000',
  VERIFY_TOKEN,
  META_APP_SECRET,
  PAGE_ACCESS_TOKEN,
  INSTAGRAM_ACCESS_TOKEN,
  IG_USER_ID = 'me',
  IG_BUSINESS_ID = '17841404286513145',
  GRAPH_API_VERSION = 'v21.0',
  SKIP_SIGNATURE_VERIFY = 'false',
} = process.env;

const ACCESS_TOKEN = INSTAGRAM_ACCESS_TOKEN || PAGE_ACCESS_TOKEN;

const app = express();
const formStore = new IntakeFormStore();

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
    .send(`Instagram glass-option intake bot is running (${mode}).`);
});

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

app.post('/webhook', async (req, res) => {
  res.sendStatus(200);

  try {
    console.log(
      'Webhook POST received',
      JSON.stringify({
        object: req.body?.object,
        entryCount: Array.isArray(req.body?.entry) ? req.body.entry.length : 0,
      })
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
      let payload = msg.payload || null;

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

      // Ignore echoes of our own outbound Instagram messages
      if (
        senderId === IG_BUSINESS_ID ||
        senderId === IG_USER_ID ||
        senderId === String(process.env.PAGE_ID || '')
      ) {
        console.log('Skip self/echo message from', senderId);
        continue;
      }

      console.log('Inbound DM', {
        from: senderId,
        text: text?.slice(0, 80) || '(non-text)',
        payload,
      });

      try {
        const result = await handleIntakeForm({
          senderId,
          text,
          payload,
          store: formStore,
          send: (message) =>
            sendTextMessage({
              accessToken: ACCESS_TOKEN,
              recipientId: senderId,
              text: message.text,
              quick_replies: message.quick_replies,
              apiVersion: GRAPH_API_VERSION,
              igUserId: IG_USER_ID,
            }),
        });
        console.log('Form step →', result);
      } catch (err) {
        console.error('Failed form reply:', err.message);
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
    console.warn('Missing env vars:', missing.join(', '));
  } else {
    console.log(
      'Auth mode:',
      isInstagramUserToken(ACCESS_TOKEN) ? 'Instagram Login' : 'Facebook Page'
    );
  }
}

assertConfig();

if (require.main === module) {
  app.listen(Number(PORT), () => {
    console.log(`Listening on http://0.0.0.0:${PORT}`);
    console.log('In-app glass options: age ranges → لگن/زانو/دست');
  });
}

module.exports = { app, formStore };
