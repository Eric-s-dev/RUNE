/* Optional MV3 context menu. No content script, site permissions or storage. */
'use strict';
importScripts('bounds.js');

const pending = new Map();
const menu = 'local-excerpt';
const page = chrome.runtime.getURL('selection.html');
const lifetime = 30000;

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: menu, contexts: ['selection'], documentUrlPatterns: ['https://*/*'],
    title: '预览允许保存的选文 · Review permitted excerpt'
  });
});

chrome.contextMenus.onClicked.addListener((info, tab) => {
  if (!info || info.menuItemId !== menu) return;
  pending.clear(); // Only the most recent click can be claimed.
  const excerpt = Excerpt.capture(info, tab);
  const nonce = crypto.randomUUID();
  const address = page + '#' + nonce;
  if (excerpt) {
    pending.set(nonce, {address, excerpt, created: Date.now()});
    setTimeout(() => pending.delete(nonce), lifetime);
  }
  // An opaque, one-use handle only. No original URL or text in browser history.
  chrome.tabs.create({url: address}).catch(() => pending.delete(nonce));
});

chrome.runtime.onMessage.addListener((request, sender, reply) => {
  if (!request || request.kind !== menu || sender.id !== chrome.runtime.id ||
      !sender.tab || sender.tab.incognito !== false || sender.frameId !== 0) return;
  const payload = pending.get(request.nonce);
  if (!payload || sender.url !== payload.address) {
    reply(null);
    return;
  }
  pending.delete(request.nonce);
  const age = Date.now() - payload.created;
  reply(age >= 0 && age < lifetime ? payload.excerpt : null);
});
