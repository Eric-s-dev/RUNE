/* Concatenated with the extension sources in JavaScriptCore. Never loads Chrome. */
const listeners = {}, addresses = [], timers = [];
let fakeTime = 0, serial = 0, entry;
Date.now = () => fakeTime;
const crypto = {randomUUID: () => 'synthetic-' + (++serial)};
function importScripts(name) {
  if (name !== 'bounds.js') throw Error('unexpected script');
}
function setTimeout(callback, wait) {
  timers.push({callback, wait});
}
function listener(name) {
  return {addListener: fn => { listeners[name] = fn; }};
}
const chrome = {
  runtime: {
    id: 'example', getURL: s => 'chrome-extension://example/' + s,
    onInstalled: listener('install'), onMessage: listener('message')
  },
  contextMenus: {onClicked: listener('click'), create: v => { entry = v; }},
  tabs: {create: ({url}) => {
    addresses.push(url);
    return {catch: () => {}};
  }}
};

function test() {
  let count = 0;
  function assert(value) {
    if (!value) throw Error('assertion ' + count);
    count++;
  }
  for (const message of ['请先登录','로그인이 필요합니다','sign\nin to view','CAPTCHA',
                         'Verify you are human','验证码','HTTP 429','403 Forbidden',
                         '请求过于频繁','보안 문자','접근이 제한되었습니다']) {
    assert(!Excerpt.safe(message));
  }
  const info = {menuItemId: 'local-excerpt', pageUrl: 'https://partner.example.edu/brief',
                selectionText: '  Looking for an AI search specialist  ', editable: false, frameId: 0};
  const tab = {incognito: false};
  function click(input=info, context=tab) {
    listeners.click(input, context);
    const url = addresses[addresses.length - 1];
    assert(url.startsWith('chrome-extension://example/selection.html#synthetic-'));
    assert(!url.includes('partner') && !url.includes('Looking'));
    return url;
  }
  function claim(url, overrides={}) {
    let captured = null;
    const sender = Object.assign({url, id: 'example', frameId: 0, tab}, overrides);
    listeners.message({kind: 'local-excerpt', nonce: url.split('#')[1]}, sender, data => {captured = data;});
    return captured;
  }

  listeners.install();
  assert(entry.contexts.join() === 'selection' && entry.documentUrlPatterns.join() === 'https://*/*');
  listeners.click({menuItemId: 'other'}, tab);
  assert(addresses.length === 0);
  const first = click();
  assert(!claim(first, {id: 'other'}));
  assert(!claim(first, {frameId: 1}));
  assert(!claim(first, {url: first+'a'}));
  assert(!claim(first, {tab: {incognito:true}}));
  const item = claim(first);
  assert(item.url === info.pageUrl && item.text === info.selectionText.trim());
  assert(!claim(first));
  const old = click(), current = click();
  assert(!claim(old) && !!claim(current));
  const stale = click();
  fakeTime += 30000;
  assert(!claim(stale));
  const stopped = click();
  assert(timers.every(t => t.wait === 30000));
  timers.forEach(t => t.callback());
  assert(!claim(stopped));
  assert(!claim(click(info, {incognito:true})));
  for (const change of [
    {editable:true}, {frameId:5}, {frameUrl:info.pageUrl},
    {selectionText:''}, {selectionText:'x'.repeat(2001)}, {selectionText:'Cookie: example'},
    {pageUrl:'file:///blocked'}, {pageUrl:'https://test.edu/login'},
    {pageUrl:info.pageUrl+'?secret=sample'}, {pageUrl:'https://user@preview.invalid/'},
    {pageUrl:'https://xhslink.com/p'}, {pageUrl:'https://m.douyin.com/p'},
    {pageUrl:'https://mp.weixin.qq.com/p'}, {pageUrl:'https://www.reddit.com/p'},
    {pageUrl:'https://youtube.com/p'}
  ]) assert(!claim(click(Object.assign({}, info, change))));
  assert(Excerpt.safe('🦉'.repeat(2000)) && !Excerpt.safe('🦉'.repeat(2001)));
  assert(!Excerpt.safe('\ud800') && !Excerpt.safe('\u202eunicode'));
  assert(!Excerpt.safe('微信号：synthetic') && !Excerpt.safe('연락처: sample'));
  assert(!Excerpt.safe('电话000-0000-0000') && !Excerpt.safe('号码００００００００００'));
  assert(!Excerpt.source('https://login.partner.example.edu/page'));
  assert(Excerpt.source('https://fixture.example.invalid/brief'));
  return JSON.stringify({passed: count});
}
