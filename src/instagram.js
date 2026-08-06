'use strict';

/**
 * Send a text DM via Meta Graph API (Instagram Messaging / Messenger Platform).
 *
 * @param {{
 *   pageAccessToken: string,
 *   recipientId: string,
 *   text: string,
 *   apiVersion?: string,
 *   fetchImpl?: typeof fetch
 * }} options
 */
async function sendTextMessage({
  pageAccessToken,
  recipientId,
  text,
  apiVersion = 'v21.0',
  fetchImpl = fetch,
}) {
  if (!pageAccessToken) {
    throw new Error('PAGE_ACCESS_TOKEN is missing');
  }
  if (!recipientId) {
    throw new Error('recipientId is required');
  }
  if (!text) {
    throw new Error('text is required');
  }

  const url = `https://graph.facebook.com/${apiVersion}/me/messages`;

  const response = await fetchImpl(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${pageAccessToken}`,
    },
    body: JSON.stringify({
      recipient: { id: recipientId },
      message: { text },
      messaging_type: 'RESPONSE',
    }),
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
 * Extract inbound Instagram/Messenger message events from a webhook body.
 * Skips echoes (messages we sent ourselves).
 *
 * @param {object} body
 * @returns {{ senderId: string, text: string, mid?: string }[]}
 */
function extractInboundMessages(body) {
  const results = [];
  if (!body || !Array.isArray(body.entry)) {
    return results;
  }

  for (const entry of body.entry) {
    const messagingEvents = entry.messaging || entry.standby || [];
    for (const event of messagingEvents) {
      if (!event?.message || event.message.is_echo) {
        continue;
      }
      if (event.message.is_deleted) {
        continue;
      }

      const senderId = event.sender?.id;
      const text = event.message.text;
      if (!senderId) continue;

      results.push({
        senderId,
        text: text || '',
        mid: event.message.mid,
      });
    }
  }

  return results;
}

module.exports = { sendTextMessage, extractInboundMessages };
