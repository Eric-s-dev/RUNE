/* Local, server-rendered synthetic HTML only. WebKit receives no URL or file access. */
'use strict';
ObjC.import('AppKit');
ObjC.import('WebKit');

function inspect(kind, language) {
  const problems = [];
  const find = selector => document.querySelector(selector);
  function check(condition, label) {
    if (!condition) problems.push(label);
  }
  function fit(box, label) {
    check(box && box.scrollWidth <= box.clientWidth + 1, label);
  }
  function button(selector) {
    const el = find(selector);
    if (!el) return check(false, selector);
    el.scrollIntoView({block:'center',behavior:'instant'});
    const box = el.getBoundingClientRect();
    check(box.width >= 32 && box.height >= 30 && box.left >= -1 &&
          box.right <= innerWidth + 1 && box.bottom <= innerHeight + 1 && box.top >= -1,
          'visible '+selector);
    fit(el, 'label '+selector);
    check(el.contains(document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2)),
          'uncovered '+selector);
  }
  check(location.href === 'about:blank', 'document');
  check(document.documentElement.lang === language, 'language');
  check(!find('script,img,iframe,video,audio,link,object,embed'), 'inline document');
  fit(document.documentElement, 'page');
  if (kind === 'ad-queue') {
    button('[data-writeback]');
    button('form[action="./review-page"] [value=approved]');
    button('form[action="./review-page"] [value=rejected]');
    button('a[href*="panel=summary"]');
    check(find('.c-excerpt').innerText.includes('询价'),'attributed staff note');
    check(find('.c-platform').innerText.includes('长计划'),'campaign');
  } else if (kind === 'advance') {
    fit(find('aside'),'drawer');
    button('aside .fast button[value=approved]');
    button('aside .fast button[value=rejected]');
  } else if (kind === 'comparison') {
    fit(find('aside'),'summary');
    button('aside select[name=group_by]');
    button('aside input[name=start][type=date]');
    button('aside input[name=end][type=date]');
    for (const span of ['7','30','all']) button('aside button[name=span][value="'+span+'"]');
    button('aside button');
  } else if (kind === 'removal') {
    button('form[action="./delete-task"] button');
    check(!find('form').checkValidity(),'confirm deletion');
  } else if (kind === 'decision') {
    const first=find('.receipt li');
    const actions=document.querySelectorAll('form[action="./review-confirm"] button');
    check(document.querySelectorAll('.receipt li').length===20,'full page');
    check(window.scrollY===0 && find('h1').getBoundingClientRect().top>=0 &&
          first.getBoundingClientRect().bottom<=innerHeight,'starts at title');
    check(actions.length===2 && actions[0].getBoundingClientRect().bottom<innerHeight,'top controls');
    fit(first,'review summary');
    check(find('.receipt li').innerText.includes('询价'),'staff excerpt');
    button('form[action="./review-confirm"] button');
    button('form[action="./review-confirm"] nav:last-child button');
  } else if (kind === 'profile') {
    fit(find('.file-form'), 'industry');
    button('button[name=language]');
    find('details').open = true;
    button('textarea[name=buyer]');
    button('textarea[name=exclude]');
    button('input[name=business]');
    button('textarea[name=topics]');
    button('textarea[name=samples]');
    button('.file-form button');
    button('button[formaction="./profile-create"]');
  } else if (kind.startsWith('support-') || kind.startsWith('intake-')) {
    const ticket = kind.startsWith('support-');
    kind = kind.replace(/^support-/,'intake-');
    fit(find('.intake'), 'intake');
    fit(find('.steps'), 'stages');
    if (kind === 'intake-start') {
      if (ticket) {
        for (const id of ['cases','case-updates','case-withdrawals']) button('[data-sample='+id+']');
      } else {
        button('[data-sample=inquiries]');
        button('[data-sample=withdrawals]');
      }
    } else if (kind === 'intake-picker') {
      const pick=find('.sheet form');
      fit(pick,'picker');
      check(!pick.checkValidity(),'require choices');
      for (const name of ['mapid','maptext','decision0']) {
        const select=find('select[name='+name+']');
        check(select && select.required && select.options.length>1,'choose '+name);
        select.selectedIndex=1;
      }
      check(pick.checkValidity(),'choices selected');
      button('.sheet button');
    } else if (kind === 'intake-copy') {
      fit(find('.sheet form'),'call sheet');
      button('.sheet button[formaction="./intake-writeback"]');
      button('select[name=allrows]');
      check(find('[name=output]').value.endsWith('.xlsx'),'output path');
    } else if (kind === 'intake-file') {
      const form=find('.panel > .file-form');
      check(form && form.enctype==='multipart/form-data' && !form.checkValidity(),'file gate');
      if (!ticket) {
        check(find('.sheet').open && !find('.strict').open,'lead sheet first');
        find('.strict summary').click();
      }
      form.querySelector('details summary').click();
      fit(form, 'form');
      button('.panel > .file-form button');
      if (!ticket) {
        fit(find('.sheet .file-form'),'lead upload');
        button('.sheet .file-form button');
      }
    } else if (['intake-review','intake-hold','intake-update','intake-mixed'].includes(kind)) {
      if (ticket) {
        fit(find('.row-counts'),'ticket counters');
        const update = ['intake-update','intake-mixed'].includes(kind);
        check(!!find('[name=confirm_updates]')===update,'replacement gate');
        check(!!find('[name=confirm_holds]')===(kind!=='intake-update'),'hold gate');
      }
      fit(find('.results'), 'scope');
      fit(find('.hold'), 'notice');
      check(!find('#commit').checkValidity(), 'confirm gate');
      button('button[form=commit]');
      button('.confirm-row form button');
    } else if (kind === 'intake-receipt') {
      button('[data-queue]');
    } else {
      button('[role=alert] a');
    }
  } else if (kind === 'preview' || kind === 'replay') {
    const sample = find('form[action="./sample"]');
    const keys = Array.from(new FormData(sample).keys()).sort().join(',');
    check(keys === 'csrf,expected,ui' && sample.method === 'post', 'sample fields');
    check(!find('[action="./select"]'), 'selection disabled');
    find('details summary').click();
    check(document.querySelectorAll('.guide [data-outcome]').length === 12, '12 rows');
    fit(find('.guide'), 'guide after expanding');
    fit(document.documentElement, 'after expanding');
    button('.guide button');
  } else if (kind === 'evidence' || kind === 'download') {
    const box = find('aside');
    check(box && find('main[inert]'), 'dialog');
    fit(box, 'drawer');
    if (kind === 'evidence') {
      const form = find('aside form');
      const fields = new FormData(form);
      check(fields.get('ids') === '4' && fields.get('expected') === 'pending'
            && fields.get('status') === 'approved', 'approve only #4');
      check(box.textContent.includes('Could we get a quote?') &&
            box.textContent.includes('+50') && box.textContent.includes('+30'), 'score evidence');
      button('aside .approve button');
    } else {
      check(find('aside form[method=post]').getAttribute('action') === './approved', 'download target');
      const options = find('aside form[method=get]');
      check(options && !options.querySelector('[name=csrf]') &&
            !options.querySelector('[type=checkbox]:checked') &&
            options.querySelectorAll('[type=checkbox]').length === 2, 'default export fields');
      button('aside [value="json"]');
      button('aside [value="csv"]');
    }
  } else if (kind === 'batch-list') {
    fit(find('.meta'),'meta');
    button('a[href*="panel=follow"]');
    button('select[name=follow]');
    button('a[href*="panel=batches"]');
  } else if (kind === 'batches' || kind === 'batch-receipt') {
    if (kind === 'batches') button('form[action="./new"] button');
    button('form[action="./batch"] [value=json]');
    button('form[action="./batch"] [value=csv]');
  } else if (kind === 'follow') {
    fit(find('aside'), 'drawer');
    const form = find('aside form[action="./follow"]');
    for (const el of form.querySelectorAll('input[type=checkbox]')) el.click();
    check(new FormData(form).getAll('ids').length === 2, 'two outcomes');
    button('aside .outcome label');
    button('aside select[name=status]');
    button('aside input[name=note]');
    button('aside button');
  } else if (kind === 'assessment') {
    fit(find('.actions'), 'tabs');
    fit(find('.advice'), 'reason');
    fit(find('.assessment-filter'), 'filter');
    button('[data-customers]');
    button('select[name=assessment]');
    button('select[name=order]');
  } else if (kind === 'list' || kind === 'ready') {
    button('.guide [data-next]');
    fit(find('.actions'), 'tabs');
    fit(find('.review'), 'bulk review');
    fit(find('.meta'), 'exports');
    button('.review button');
  } else {
    button('.receipt [data-next]');
  }
  return JSON.stringify({width:innerWidth, problems});
}

function run() {
  const input = $.NSFileHandle.fileHandleWithStandardInput.readDataToEndOfFile;
  const pages = JSON.parse(ObjC.unwrap($.NSString.alloc.initWithDataEncoding(input,$.NSUTF8StringEncoding)));
  $.NSApplication.sharedApplication;
  const config = $.WKWebViewConfiguration.alloc.init;
  config.websiteDataStore = $.WKWebsiteDataStore.nonPersistentDataStore;
  function until(done) {
    for (let i=0; i<240 && !done(); ++i)
      $.NSRunLoop.currentRunLoop.runUntilDate($.NSDate.dateWithTimeIntervalSinceNow(0.02));
    if (!done()) throw Error('timeout');
  }
  let checks=0;
  const issues=[];
  for (const width of [1260,1200,390,320]) {
    const view = $.WKWebView.alloc.initWithFrameConfiguration($.NSMakeRect(0,0,width,740),config);
    for (const page of pages) {
      if (width===1200 && page.kind!=='profile') continue;
      const script='('+inspect.toString()+')('+JSON.stringify(page.kind)+','+JSON.stringify(page.language)+')';
      view.loadHTMLStringBaseURL($(page.html),$.NSURL.URLWithString('about:blank'));
      until(() => !view.loading);
      let finished=false, value='';
      view.evaluateJavaScriptCompletionHandler(script, (data,error) => {
        if (data && !data.isNil()) value=ObjC.unwrap(data);
        finished=true;
      });
      until(() => finished);
      const result=value ? JSON.parse(value) : {problems:['evaluation']};
      if (result.width!==width || result.problems.length)
        issues.push({kind:page.kind,language:page.language,width,result});
      checks++;
    }
  }
  return JSON.stringify({checks,issues});
}
