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

/**
 * Send a text DM via Meta Graph API.
 * Supports:
 * - Instagram Login tokens → graph.instagram.com/me/messages
 * - Page tokens → graph.facebook.com/me/messages
 *
 * @param {{
 *   accessToken: string,
 *   recipientId: string,
 *   text: string,
 *   apiVersion?: string,
 *   igUserId?: string,
 *   fetchImpl?: typeof fetch
 * }} options
 */
async function sendTextMessage({
  accessToken,
  recipientId,
  text,
  apiVersion = 'v21.0',
  igUserId = 'me',
  fetchImpl = fetch,
}) {
  if (!accessToken) {
    throw new Error('ACCESS_TOKEN is missing');
  }
  if (!recipientId) {
    throw new Error('recipientId is required');
  }
  if (!text) {
    throw new Error('text is required');
  }

  const useInstagram = isInstagramUserToken(accessToken);
  const host = useInstagram
    ? 'https://graph.instagram.com'
    : 'https://graph.facebook.com';
  const pathId = useInstagram ? igUserId || 'me' : 'me';
  const url = `${host}/${apiVersion}/${pathId}/messages`;

  const body = {
    recipient: { id: recipientId },
    message: { text },
  };

  // messaging_type is for Messenger Platform / Facebook Page tokens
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
 * Meta often delivers incomplete message_edit webhooks for new Instagram DMs.
 * Resolve mid → sender + text via Graph API.
 *
 * @param {{
 *   accessToken: string,
 *   mid: string,
 *   apiVersion?: string,
 *   fetchImpl?: typeof fetch
 * }} options
 */
async function fetchMessageByMid({
  accessToken,
  mid,
  apiVersion = 'v21.0',
  fetchImpl = fetch,
}) {
  if (!accessToken || !mid) return null;

  const url = new URL(
    `https://graph.facebook.com/${apiVersion}/${encodeURIComponent(mid)}`
  );
  url.searchParams.set('fields', 'id,message,from,to,created_time');
  url.searchParams.set('access_token', accessToken);

  const response = await fetchImpl(url);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail =
      payload?.error?.message ||
      payload?.error?.error_user_msg ||
      JSON.stringify(payload);
    throw new Error(`Lookup mid failed ${response.status}: ${detail}`);
  }

  return {
    senderId: payload?.from?.id || null,
    text: payload?.message || '',
    mid: payload?.id || mid,
    username: payload?.from?.username || null,
  };
}

/**
 * Extract inbound Instagram/Messenger message events from a webhook body.
 * Includes incomplete message_edit events (needs mid lookup later).
 * Skips echoes (messages we sent ourselves).
 *
 * @param {object} body
 * @returns {{ senderId: string|null, text: string, mid?: string, needsLookup?: boolean }[]}
 */
function extractInboundMessages(body) {
  const results = [];
  if (!body || !Array.isArray(body.entry)) {
    return results;
  }

  for (const entry of body.entry) {
    const messagingEvents = entry.messaging || entry.standby || [];
    for (const event of messagingEvents) {
      // Normal message payload
      if (event?.message && !event.message.is_echo && !event.message.is_deleted) {
        const senderId = event.sender?.id || null;
        if (!senderId && !event.message.mid) continue;
        results.push({
          senderId,
          text: event.message.text || '',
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
          mid: event.message_edit.mid,
          needsLookup: !event.sender?.id || !event.message_edit.text,
        });
      }
    }
  }

  return results;
}

module.exports = {
  sendTextMessage,
  extractInboundMessages,
  fetchMessageByMid,
  isInstagramUserToken,
};
