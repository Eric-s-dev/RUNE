/* macOS only. Nonpersistent WebKit, a pinned synthetic string, no navigation. */
'use strict';
ObjC.import('AppKit');
ObjC.import('WebKit');

function run() {
  const sample = null; // Assigned only after digest verification in local_webkit.py.
  if (typeof sample !== 'string') throw Error('missing fixture');
  function receive() {
    const chunk = $.NSFileHandle.fileHandleWithStandardInput.availableData;
    if (!chunk.length) return 'close';
    return ObjC.unwrap($.NSString.alloc.initWithDataEncoding(chunk, $.NSUTF8StringEncoding)).trim();
  }
  function send(reply) {
    const line = $(JSON.stringify(reply) + '\n').dataUsingEncoding($.NSUTF8StringEncoding);
    $.NSFileHandle.fileHandleWithStandardOutput.writeData(line);
  }
  function waitFor(done) {
    for (let i = 0; i < 120 && !done(); ++i) {
      $.NSRunLoop.currentRunLoop.runUntilDate($.NSDate.dateWithTimeIntervalSinceNow(0.025));
    }
    if (!done()) throw Error('timeout');
  }
  $.NSApplication.sharedApplication;
  const config = $.WKWebViewConfiguration.alloc.init;
  config.websiteDataStore = $.WKWebsiteDataStore.nonPersistentDataStore;
  config.defaultWebpagePreferences.allowsContentJavaScript = false;
  const view = $.WKWebView.alloc.initWithFrameConfiguration($.NSMakeRect(0,0,960,600), config);
  view.loadHTMLStringBaseURL(sample, $.NSURL.URLWithString('about:blank'));
  waitFor(() => !view.loading);
  function evaluate(source) {
    let finished = false, reply;
    view.evaluateJavaScriptCompletionHandler(source, (data, error) => {
      if (data && !data.isNil()) reply = ObjC.unwrap(data);
      finished = true;
    });
    waitFor(() => finished);
    if (typeof reply !== 'string') throw Error('no result');
    return reply;
  }
  const healthy = "() => location.href === 'about:blank' && window.top === window && document.readyState === 'complete' && !document.querySelector('form, input, dialog, iframe, [contenteditable], script')";
  let spent = false;
  while (true) {
    const command = receive();
    if (command === 'close') return;
    if (command === 'inspect') {
      send({safe: !view.loading && evaluate('String((' + healthy + ')())') === 'true'});
    } else if (!spent && ['search', 'freight', 'other'].includes(command)) {
      spent = true;
      // All three IDs belong to the immutable fixture. No arbitrary selectors.
      const source = '(() => { const healthy = ' + healthy +
        '; if (!healthy()) return ""; const p = document.getElementById(' + JSON.stringify(command) +
        '); if (!p || p.tagName !== "P" || p.children.length || p.isContentEditable) return "";' +
        'const rect = p.getBoundingClientRect(), s = getComputedStyle(p);' +
        'if (!rect.width || !rect.height || rect.top < 0 || rect.bottom > innerHeight ||' +
        ' s.visibility !== "visible" || s.opacity !== "1" ||' +
        ' document.elementFromPoint(rect.left + 4, rect.top + 4) !== p) return "";' +
        'const text = p.innerText.trim(); return Array.from(text).length <= 2000 ? text : ""; })()';
      send({text: evaluate(source)});
    } else {
      send({error: 'missing'});
    }
  }
}
