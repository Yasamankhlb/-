'use strict';

require('dotenv').config();

const path = require('path');
const express = require('express');
const { verifySignature } = require('./verifySignature');
const {
  sendTextMessage,
  sendGenericTemplate,
  extractInboundMessages,
  fetchMessageByMid,
  isInstagramUserToken,
} = require('./instagram');
const {
  IntakeFormStore,
  handleIntakeForm,
  parseAge,
  resolveProblem,
} = require('./intakeForm');

const {
  PORT = '3000',
  VERIFY_TOKEN,
  META_APP_SECRET,
  PAGE_ACCESS_TOKEN,
  INSTAGRAM_ACCESS_TOKEN,
  IG_USER_ID = 'me',
  GRAPH_API_VERSION = 'v21.0',
  SKIP_SIGNATURE_VERIFY = 'false',
  PUBLIC_BASE_URL = '',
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

app.use(express.static(path.join(__dirname, '..', 'public')));

function publicBase(req) {
  if (PUBLIC_BASE_URL) return PUBLIC_BASE_URL.replace(/\/$/, '');
  const proto = req.get('x-forwarded-proto') || req.protocol || 'https';
  const host = req.get('x-forwarded-host') || req.get('host');
  return `${proto}://${host}`;
}

app.get('/', (_req, res) => {
  const mode = isInstagramUserToken(ACCESS_TOKEN || '')
    ? 'instagram-login'
    : 'facebook-page';
  res
    .type('text')
    .send(`Instagram chic intake form webhook is running (${mode}).`);
});

app.get('/form', (req, res) => {
  res.sendFile(path.join(__dirname, '..', 'public', 'form.html'));
});

app.get('/api/submissions', (_req, res) => {
  res.json({ data: formStore.submissions.slice(0, 50) });
});

app.post('/api/intake', async (req, res) => {
  try {
    const uid = String(req.body?.uid || '').trim();
    const age = parseAge(req.body?.age);
    const problem = resolveProblem(req.body?.problem, null);

    if (age == null) {
      return res.status(400).json({ error: 'سن معتبر نیست' });
    }
    if (!problem) {
      return res.status(400).json({ error: 'نوع مشکل را انتخاب کنید' });
    }

    const entry = {
      uid: uid || null,
      age,
      problem,
      createdAt: new Date().toISOString(),
    };
    formStore.addSubmission(entry);
    if (uid) {
      formStore.set(uid, { status: 'submitted', age, problem });
    }

    console.log('Intake submitted', entry);

    if (uid && ACCESS_TOKEN) {
      try {
        await sendTextMessage({
          accessToken: ACCESS_TOKEN,
          recipientId: uid,
          text:
            `ثبت شد ✅\n\n` +
            `سن: ${age}\n` +
            `مشکل: ${problem}\n\n` +
            `ممنون. به‌زودی با شما هماهنگ می‌کنیم.`,
          apiVersion: GRAPH_API_VERSION,
          igUserId: IG_USER_ID,
        });
      } catch (err) {
        console.error('Confirm DM failed:', err.message);
      }
    }

    return res.json({ ok: true, age, problem });
  } catch (err) {
    console.error('Intake API error:', err);
    return res.status(500).json({ error: 'خطای سرور' });
  }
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

    const base = (PUBLIC_BASE_URL || '').replace(/\/$/, '');
    if (!base) {
      console.error('PUBLIC_BASE_URL missing; cannot build form link');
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

      const formUrl = `${base}/form?uid=${encodeURIComponent(senderId)}`;

      try {
        const result = await handleIntakeForm({
          senderId,
          text,
          store: formStore,
          formUrl,
          sendText: (messageText) =>
            sendTextMessage({
              accessToken: ACCESS_TOKEN,
              recipientId: senderId,
              text: messageText,
              apiVersion: GRAPH_API_VERSION,
              igUserId: IG_USER_ID,
            }),
          sendTemplate: ({ title, subtitle, buttonTitle, buttonUrl }) =>
            sendGenericTemplate({
              accessToken: ACCESS_TOKEN,
              recipientId: senderId,
              title,
              subtitle,
              buttonTitle,
              buttonUrl,
              apiVersion: GRAPH_API_VERSION,
              igUserId: IG_USER_ID,
            }),
        });
        console.log('Form flow →', result);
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
      isInstagramUserToken(ACCESS_TOKEN)
        ? 'Instagram Login'
        : 'Facebook Page'
    );
  }
  if (!PUBLIC_BASE_URL) {
    console.warn(
      'PUBLIC_BASE_URL is empty — set it to your public https URL for form links'
    );
  }
}

assertConfig();

if (require.main === module) {
  app.listen(Number(PORT), () => {
    console.log(`Listening on http://0.0.0.0:${PORT}`);
    console.log(`Form UI: /form`);
    console.log(`Webhook: /webhook`);
  });
}

module.exports = { app, formStore, publicBase };
