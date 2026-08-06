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
const { IntakeFormStore, handleConversation } = require('./intakeForm');
const { secretaryReply } = require('./secretary');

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
  const ai = process.env.OPENAI_API_KEY ? 'ai-on' : 'ai-fallback';
  res.type('text').send(`Instagram medical-secretary bot (${mode}, ${ai}).`);
});

app.get('/webhook', (req, res) => {
  const mode = req.query['hub.mode'];
  const token = req.query['hub.verify_token'];
  const challenge = req.query['hub.challenge'];

  if (mode === 'subscribe' && token && token === VERIFY_TOKEN) {
    console.log('Webhook verified');
    return res.status(200).send(challenge);
  }
  return res.sendStatus(403);
});

async function replyText(senderId, text, quick_replies) {
  return sendTextMessage({
    accessToken: ACCESS_TOKEN,
    recipientId: senderId,
    text,
    quick_replies,
    apiVersion: GRAPH_API_VERSION,
    igUserId: IG_USER_ID,
  });
}

app.post('/webhook', async (req, res) => {
  res.sendStatus(200);

  try {
    console.log('Webhook POST received', JSON.stringify({ object: req.body?.object }));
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
    if (objectType !== 'instagram' && objectType !== 'page') return;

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

      if (!senderId) continue;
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
        text: text?.slice(0, 100) || '(non-text)',
        payload,
      });

      try {
        const result = await handleConversation({
          senderId,
          text,
          payload,
          store: formStore,
          send: (message) =>
            replyText(senderId, message.text, message.quick_replies),
          askAi: (args) => secretaryReply(args),
        });
        console.log('Conversation →', result);
      } catch (err) {
        console.error('Failed reply:', err.message);
      }
    }
  } catch (err) {
    console.error('Webhook handler error:', err);
  }
});

function assertConfig() {
  if (!ACCESS_TOKEN) console.warn('Missing PAGE/INSTAGRAM access token');
  if (!process.env.OPENAI_API_KEY) {
    console.warn('OPENAI_API_KEY missing — using smart fallback secretary');
  } else {
    console.log('Secretary AI enabled:', process.env.OPENAI_MODEL || 'gpt-4o-mini');
  }
}

assertConfig();

if (require.main === module) {
  app.listen(Number(PORT), () => {
    console.log(`Listening on http://0.0.0.0:${PORT}`);
    console.log('Flow: AI answer first → soft ask age chips if missing');
  });
}

module.exports = { app, formStore };
