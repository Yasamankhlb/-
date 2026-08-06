#!/usr/bin/env node
'use strict';

/**
 * Exchange a short-lived User token for a long-lived one, then fetch Page tokens.
 *
 * Usage:
 *   node scripts/get-page-token.js <SHORT_LIVED_USER_ACCESS_TOKEN>
 *
 * Get the short-lived token from Graph API Explorer with permissions:
 *   pages_show_list, pages_messaging, instagram_basic,
 *   instagram_manage_messages, business_management (if needed)
 */

require('dotenv').config();

const token = process.argv[2] || process.env.SHORT_LIVED_USER_TOKEN;
const appId = process.env.META_APP_ID;
const appSecret = process.env.META_APP_SECRET;
const version = process.env.GRAPH_API_VERSION || 'v21.0';

async function main() {
  if (!token || !appId || !appSecret) {
    console.error(
      'Need SHORT_LIVED_USER_ACCESS_TOKEN arg + META_APP_ID + META_APP_SECRET in .env'
    );
    process.exit(1);
  }

  const longLivedUrl = new URL(
    `https://graph.facebook.com/${version}/oauth/access_token`
  );
  longLivedUrl.searchParams.set('grant_type', 'fb_exchange_token');
  longLivedUrl.searchParams.set('client_id', appId);
  longLivedUrl.searchParams.set('client_secret', appSecret);
  longLivedUrl.searchParams.set('fb_exchange_token', token);

  const longLivedRes = await fetch(longLivedUrl);
  const longLived = await longLivedRes.json();
  if (!longLived.access_token) {
    console.error('Failed to get long-lived user token:', longLived);
    process.exit(1);
  }

  console.log('\nLong-lived USER token (keep private):');
  console.log(longLived.access_token);
  if (longLived.expires_in) {
    console.log(`Expires in ~${Math.round(longLived.expires_in / 86400)} days`);
  }

  const pagesUrl = new URL(`https://graph.facebook.com/${version}/me/accounts`);
  pagesUrl.searchParams.set('access_token', longLived.access_token);
  pagesUrl.searchParams.set(
    'fields',
    'id,name,access_token,instagram_business_account'
  );

  const pagesRes = await fetch(pagesUrl);
  const pages = await pagesRes.json();
  if (!pages.data?.length) {
    console.error('\nNo Pages found. Link Instagram → Facebook Page first.', pages);
    process.exit(1);
  }

  console.log('\nPages / Instagram accounts:');
  for (const page of pages.data) {
    console.log('---');
    console.log('Page:', page.name, `(${page.id})`);
    console.log('IG Business Account:', page.instagram_business_account?.id || 'NOT LINKED');
    console.log('PAGE_ACCESS_TOKEN (put this in .env):');
    console.log(page.access_token);
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
