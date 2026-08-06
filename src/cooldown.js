'use strict';

/**
 * Simple in-memory cooldown so the same sender is not spammed.
 * For production, replace with Redis or a database.
 */
class ReplyCooldown {
  /**
   * @param {number} hours
   */
  constructor(hours = 24) {
    this.ttlMs = Math.max(0, hours) * 60 * 60 * 1000;
    /** @type {Map<string, number>} */
    this.lastRepliedAt = new Map();
  }

  /**
   * @param {string} senderId
   * @returns {boolean}
   */
  shouldReply(senderId) {
    if (!senderId) return false;
    if (this.ttlMs === 0) return true;

    const last = this.lastRepliedAt.get(senderId);
    if (last == null) return true;
    return Date.now() - last >= this.ttlMs;
  }

  /**
   * @param {string} senderId
   */
  markReplied(senderId) {
    if (!senderId) return;
    this.lastRepliedAt.set(senderId, Date.now());
  }
}

module.exports = { ReplyCooldown };
