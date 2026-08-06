'use strict';

/**
 * Detect whether a token is an Instagram User token (Instagram Login).
 * These start with "IG" and must use graph.instagram.com.
 * @param {string} token
 * @returns {boolean}
 */
function isInstagramUserToken(token) {
  return typeof token === 'string' && /^IG/i.test(token.trim());
}

function graphHost(accessToken) {
  return isInstagramUserToken(accessToken)
    ? 'https://graph.instagram.com'
    : 'https://graph.facebook.com';
}

/**
 * Low-level send helper for Instagram/Messenger messages.
 *
 * @param {{
 *   accessToken: string,
 *   recipientId: string,
 *   message: object,
 *   apiVersion?: string,
 *   igUserId?: string,
 *   fetchImpl?: typeof fetch
 * }} options
 */
async function sendMessage({
  accessToken,
  recipientId,
  message,
  apiVersion = 'v21.0',
  igUserId = 'me',
  fetchImpl = fetch,
}) {
  if (!accessToken) throw new Error('ACCESS_TOKEN is missing');
  if (!recipientId) throw new Error('recipientId is required');
  if (!message) throw new Error('message is required');

  const useInstagram = isInstagramUserToken(accessToken);
  const pathId = useInstagram ? igUserId || 'me' : 'me';
  const url = `${graphHost(accessToken)}/${apiVersion}/${pathId}/messages`;

  const body = {
    recipient: { id: recipientId },
    message,
  };
  if (!useInstagram) {
    body.messaging_type = 'RESPONSE';
  }

  const response = await fetchImpl(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(body),
  });

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail =
      payload?.error?.message ||
      payload?.error?.error_user_msg ||
      JSON.stringify(payload);
    throw new Error(`Graph API ${response.status}: ${detail}`);
  }
  return payload;
}

/**
 * Send a text DM (optionally with Instagram quick replies).
 */
async function sendTextMessage({
  accessToken,
  recipientId,
  text,
  quick_replies,
  apiVersion = 'v21.0',
  igUserId = 'me',
  fetchImpl = fetch,
}) {
  if (!text) throw new Error('text is required');
  const message = { text };
  if (Array.isArray(quick_replies) && quick_replies.length) {
    message.quick_replies = quick_replies;
  }
  return sendMessage({
    accessToken,
    recipientId,
    message,
    apiVersion,
    igUserId,
    fetchImpl,
  });
}

/**
 * Send an Instagram generic template card with a URL button.
 */
async function sendGenericTemplate({
  accessToken,
  recipientId,
  title,
  subtitle,
  buttonTitle,
  buttonUrl,
  imageUrl,
  apiVersion = 'v21.0',
  igUserId = 'me',
  fetchImpl = fetch,
}) {
  const element = {
    title,
    subtitle,
    buttons: [
      {
        type: 'web_url',
        url: buttonUrl,
        title: buttonTitle,
      },
    ],
  };
  if (imageUrl) element.image_url = imageUrl;

  return sendMessage({
    accessToken,
    recipientId,
    message: {
      attachment: {
        type: 'template',
        payload: {
          template_type: 'generic',
          elements: [element],
        },
      },
    },
    apiVersion,
    igUserId,
    fetchImpl,
  });
}

/**
 * Meta often delivers incomplete message_edit webhooks for new Instagram DMs.
 * Resolve mid → sender + text via Graph API (with short retries; IG is eventually consistent).
 */
async function fetchMessageByMid({
  accessToken,
  mid,
  apiVersion = 'v21.0',
  fetchImpl = fetch,
  retries = 4,
}) {
  if (!accessToken || !mid) return null;

  let lastError = null;
  for (let attempt = 0; attempt < retries; attempt++) {
    if (attempt > 0) {
      await new Promise((r) => setTimeout(r, 350 * attempt));
    }

    const url = new URL(
      `https://graph.facebook.com/${apiVersion}/${encodeURIComponent(mid)}`
    );
    url.searchParams.set('fields', 'id,message,from,to,created_time');
    url.searchParams.set('access_token', accessToken);

    const response = await fetchImpl(url);
    const payload = await response.json().catch(() => ({}));
    if (response.ok) {
      return {
        senderId: payload?.from?.id || null,
        text: payload?.message || '',
        mid: payload?.id || mid,
        username: payload?.from?.username || null,
      };
    }

    lastError =
      payload?.error?.message ||
      payload?.error?.error_user_msg ||
      JSON.stringify(payload);
  }

  throw new Error(`Lookup mid failed: ${lastError}`);
}

/**
 * Extract inbound Instagram/Messenger message events from a webhook body.
 * Includes quick_reply payloads and incomplete message_edit events.
 */
function extractInboundMessages(body) {
  const results = [];
  if (!body || !Array.isArray(body.entry)) {
    return results;
  }

  for (const entry of body.entry) {
    const messagingEvents = entry.messaging || entry.standby || [];
    for (const event of messagingEvents) {
      // Postback button taps
      if (event?.postback) {
        const senderId = event.sender?.id || null;
        if (!senderId) continue;
        results.push({
          senderId,
          text: event.postback.title || '',
          payload: event.postback.payload || null,
          mid: event.postback.mid,
          needsLookup: false,
        });
        continue;
      }

      // Normal message payload
      if (event?.message && !event.message.is_echo && !event.message.is_deleted) {
        const senderId = event.sender?.id || null;
        if (!senderId && !event.message.mid) continue;
        results.push({
          senderId,
          text: event.message.text || '',
          payload: event.message.quick_reply?.payload || null,
          mid: event.message.mid,
          needsLookup: !senderId,
        });
        continue;
      }

      // Broken/incomplete Instagram webhook: message_edit with only mid
      if (event?.message_edit?.mid) {
        results.push({
          senderId: event.sender?.id || null,
          text: event.message_edit.text || '',
          payload: null,
          mid: event.message_edit.mid,
          needsLookup: !event.sender?.id || !event.message_edit.text,
        });
      }
    }
  }

  return results;
}

module.exports = {
  sendMessage,
  sendTextMessage,
  sendGenericTemplate,
  extractInboundMessages,
  fetchMessageByMid,
  isInstagramUserToken,
};
