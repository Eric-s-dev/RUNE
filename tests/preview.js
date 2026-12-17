/* Runs only the local selection page and synthetic strings in a private WebKit. */
'use strict';
ObjC.import('AppKit');
ObjC.import('WebKit');

function exercise(locale) {
  const $ = id => document.getElementById(id);
  let total = 0;
  function check(ok) {
    if (!ok) throw Error('assertion ' + total);
    total++;
  }
  function click(id) { $(id).click(); }
  function edit(id, value) {
    $(id).value = value;
    $(id).dispatchEvent(new Event('input'));
  }
  $('locale').value = locale;
  $('locale').dispatchEvent(new Event('change'));
  check(document.documentElement.lang.startsWith(locale));
  check(document.querySelector('h1').textContent.length > 0);
  check(document.body.scrollWidth <= window.innerWidth);
  check($('build').disabled && $('permit').disabled && !$('result').value);
  click('example');
  click('highlight');
  check(!$('permit').disabled && $('build').disabled);
  check(!$('review').textContent.includes('footer'));
  click('permit');
  click('build');
  const result = JSON.parse($('result').value);
  check($('result').selectionStart === 0 && $('result').selectionEnd === $('result').value.length);
  check(result.text === $('review').textContent);
  click('permit');
  check(!$('result').value);
  click('permit');
  click('build');
  edit('platform', 'custom');
  check($('permit').disabled && !$('permit').checked && !$('result').value);
  click('whole');
  check($('review').textContent.includes('footer'));
  edit('region', '서울');
  check($('permit').disabled && !$('result').value);
  edit('language', 'en-CA');
  click('whole');
  click('permit');
  click('build');
  check(JSON.parse($('result').value).region === '서울' && JSON.parse($('result').value).language === 'en-CA');
  edit('language', 'invalid!');
  click('whole');
  check($('permit').disabled && !$('result').value);
  edit('language', 'en');
  edit('url', 'https://fixture.example.invalid/brief?x=1');
  click('whole');
  check($('permit').disabled && !$('review').textContent);
  click('example');
  edit('passage', '<img src="do-not-load"> example');
  click('whole');
  check(!$('review').querySelector('img'));
  edit('passage', 'Cookie: synthetic');
  click('whole');
  check($('permit').disabled && !$('result').value);
  edit('passage', 'x'.repeat(2001));
  click('whole');
  check($('permit').disabled);
  click('reset');
  check(!$('url').value && !$('passage').value && !$('review').textContent && !$('result').value);
  check(document.body.scrollWidth <= window.innerWidth);
  return JSON.stringify({total, result});
}

function run(argv) {
  $.NSApplication.sharedApplication;
  const config = $.WKWebViewConfiguration.alloc.init;
  config.websiteDataStore = $.WKWebsiteDataStore.nonPersistentDataStore;
  const view = $.WKWebView.alloc.initWithFrameConfiguration($.NSMakeRect(0,0,Number(argv[2]),990),config);
  view.loadFileURLAllowingReadAccessToURL($.NSURL.fileURLWithPath(argv[0]+'/selection.html'), $.NSURL.fileURLWithPath(argv[0]));
  function waitFor(done) {
    for (let i=0; i<160 && !done(); ++i) {
      $.NSRunLoop.currentRunLoop.runUntilDate($.NSDate.dateWithTimeIntervalSinceNow(0.025));
    }
    if (!done()) throw Error('timeout');
  }
  waitFor(() => !view.loading);
  let done = false, value = '';
  const script = '('+ exercise.toString() + ')(' + JSON.stringify(argv[1]) + ')';
  view.evaluateJavaScriptCompletionHandler(script, (data, error) => {
    if (data && !data.isNil()) value = ObjC.unwrap(data);
    done = true;
  });
  waitFor(() => done);
  if (!value) throw Error('preview failed');
  return value;
}
