/* Exercise only our loopback form flow in a new, nonpersistent system WebKit. */
'use strict';
ObjC.import('AppKit');
ObjC.import('WebKit');

function run(argv) {
  const data = $.NSFileHandle.fileHandleWithStandardInput.readDataToEndOfFile;
  const url = ObjC.unwrap($.NSString.alloc.initWithDataEncoding(data,$.NSUTF8StringEncoding));
  if (!/^http:\/\/127\.0\.0\.1:[0-9]{1,5}\/[A-Za-z0-9_-]{32}\/$/.test(url)) throw Error('loopback only');
  $.NSApplication.sharedApplication;
  const config = $.WKWebViewConfiguration.alloc.init;
  config.websiteDataStore = $.WKWebsiteDataStore.nonPersistentDataStore;
  const view = $.WKWebView.alloc.initWithFrameConfiguration($.NSMakeRect(0,0,1000,790),config);
  function tick() {
    $.NSRunLoop.currentRunLoop.runUntilDate($.NSDate.dateWithTimeIntervalSinceNow(0.02));
  }
  function evaluate(script) {
    let done = false, output = '';
    view.evaluateJavaScriptCompletionHandler(script, (v,error) => {
      if (v && !v.isNil()) output = ObjC.unwrap(v);
      done = true;
    });
    for (let i=0; i<180 && !done; ++i) tick();
    if (!done) throw Error('script timeout');
    return output;
  }
  function waitFor(selector) {
    const read = '('+function(selector) {
      if (location.href==='about:blank') return '';
      if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(location.origin)) return 'not-local';
      if (document.readyState!=='complete') return '';
      if (document.body.innerText.trim()==='Forbidden') return 'forbidden';
      if (document.querySelector(selector)) return 'ok';
      return '';
    }.toString()+')('+JSON.stringify(selector)+')';
    for (let i=0; i<240; ++i) {
      tick();
      if (!view.loading) {
        const result=evaluate(read);
        if (result==='ok') return;
        if (result) throw Error(selector+' '+result);
      }
    }
    throw Error('missing '+selector);
  }
  function click(selector, expected) {
    const script = '('+function(selector) {
      const target=document.querySelector(selector);
      if (!target) return 'no target';
      const dest=new URL(target.href || target.form.action);
      if (dest.origin!==location.origin ||
          dest.pathname.split('/')[1]!==location.pathname.split('/')[1]) return 'invalid path';
      target.click();
      return 'clicked';
    }.toString()+')('+JSON.stringify(selector)+')';
    if (evaluate(script)!=='clicked') throw Error('bad link');
    waitFor(expected);
  }
  view.loadRequest($.NSURLRequest.requestWithURL($.NSURL.URLWithString(url+'?ui=en')));
  if (argv[0]==='preloaded') {
    // Submit actual GET controls, then the ordinary bulk-review form.
    waitFor('tbody input[value="4"]');
    evaluate("document.querySelector('.search input[name=region]').value='CA'");
    click('.search button','.search input[name=region][value="CA"]');
    if (evaluate("String(document.querySelectorAll('tbody tr').length)")!=='1')
      throw Error('filter result');
    click('.c-evidence a','aside blockquote');
    if (evaluate("document.querySelector('aside blockquote').innerText")!=='Could we get a quote?')
      throw Error('evidence');
    click('aside > a','main:not([inert]) tbody input[value="4"]');
    evaluate("document.querySelector('tbody input[value=\"4\"]').click()");
    click('.review button','.receipt nav a + a');
    click('.receipt nav a + a','.meta a[href*="approved_export"]');
    click('.meta a[href*="approved_export"]','aside[data-panel=approved_export] button[value=csv]');
    click('aside > a','main:not([inert]) .actions a[href*="panel=selection"]');
    click('.actions a[href*="panel=selection"]','aside form[action="./select"]');
    const prepare='('+function(){
      const form=document.querySelector('aside form[action="./select"]');
      form.elements.text.value='AI search visibility\nGEO quote';
      if (form.checkValidity()) return 'not gated';
      form.elements.allowed.click();
      return form.checkValidity() ? 'ok' : 'unavailable';
    }.toString()+')()';
    if (evaluate(prepare)!=='ok') throw Error('permission check');
    click('form[action="./select"] button','.receipt pre');
    if (evaluate("String(JSON.parse(document.querySelector('.receipt pre').textContent).added)")!=='1')
      throw Error('selection');
    return 'selected';
  }
  if (argv[0]!=='guided') throw Error('unsupported exercise');
  waitFor('.guide[data-step="1"]');
  click('.guide button','.receipt [data-added="5"][data-duplicates="1"][data-filtered="6"]');
  click('.receipt [data-next]','.guide[data-step="2"]');
  click('.guide button','.receipt [data-added="0"][data-duplicates="6"][data-filtered="6"]');
  click('.receipt [data-next]','.guide[data-step="3"]');
  click('.guide [data-next]','aside .approve input[name=ids][value="4"]');
  click('aside .approve button','.receipt [data-next]');
  click('.receipt [data-next]','aside[data-panel=approved_export] button[value=json]');
  click('aside > a','.guide[data-step="4"]');
  return 'approved';
}
