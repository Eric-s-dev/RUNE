/* Exercise only our loopback form flow in a new, nonpersistent system WebKit. */
'use strict';
ObjC.import('AppKit');
ObjC.import('WebKit');

function run(argv) {
  const data = $.NSFileHandle.fileHandleWithStandardInput.readDataToEndOfFile;
  const url = ObjC.unwrap($.NSString.alloc.initWithDataEncoding(data,$.NSUTF8StringEncoding));
  const intake=['many','intake','intake-file','support','support-file'].includes(argv[0]);
  const company=argv[0]==='company';
  const path=intake && url.endsWith('/intake') ? url.slice(0,-6) :
    company && url.endsWith('/business') ? url.slice(0,-8) : url;
  if (!/^http:\/\/127\.0\.0\.1:[0-9]{1,5}\/[A-Za-z0-9_-]{32}\/$/.test(path)) throw Error('loopback only');
  $.NSApplication.sharedApplication;
  const config = $.WKWebViewConfiguration.alloc.init;
  config.websiteDataStore = $.WKWebsiteDataStore.nonPersistentDataStore;
  const view = $.WKWebView.alloc.initWithFrameConfiguration($.NSMakeRect(0,0,company?320:1000,790),config);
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
    const state=evaluate(script);
    if (state!=='clicked') throw Error('bad link '+selector+' '+state);
    waitFor(expected);
  }
  view.loadRequest($.NSURLRequest.requestWithURL($.NSURL.URLWithString(url+'?ui=en')));
  if (company) {
    waitFor('input[name=upload]');
    const state=evaluate(`(() => {
      const form=document.querySelector('form[action="./business-import"]');
      const files=new DataTransfer();
      files.items.add(new File(['company,region\\nSynthetic Kiln,Busan\\n'],'test-company.csv',{type:'text/csv'}));
      form.elements.source.value='fixture';
      form.elements.basis.value='Synthetic WebKit data';
      form.querySelector('.company-drop').dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:files}));
      if (form.elements.upload.files.length!==1) return 'drop failed';
      form.querySelector('button').click();
      return 'preview clicked';
    })()`);
    if (state!=='preview clicked') throw Error(state);
    waitFor('form[action="./business-apply"]');
    if (evaluate(`(() => {
      const form=document.querySelector('form[action="./business-apply"]');
      return form.elements.upload.files.length===1 && !form.elements.confirm.checked ? 'retained' : 'file missing';
    })()`)!=='retained') throw Error('the preview discarded the selected file or confirmed it automatically');
    evaluate(`(() => {
      const form=document.querySelector('form[action="./business-apply"]');
      form.elements.confirm.click();
      form.querySelector('button').click();
    })()`);
    waitFor('[data-business-import-result]');
    if (!String(evaluate('document.body.innerText')).includes('Synthetic Kiln')) throw Error('company not saved');
    click('a[href*="panel=target"]','input[name="exclude_age_min"]');
    const arrangement=evaluate(`(() => {
      const pref=document.querySelector('[name=prefer_age_min]').getBoundingClientRect();
      const excl=document.querySelector('[name=exclude_age_min]').getBoundingClientRect();
      return excl.top-pref.bottom>=8 && excl.right<=innerWidth ? 'spaced' : 'overlap';
    })()`);
    if (arrangement!=='spaced') throw Error('narrow target age rows overlap');
    return 'company imported';
  }
  if (argv[0]==='many') {
    waitFor('.sheet [multiple]');
    evaluate(`(() => {
      const files=new DataTransfer();
      for(const name of ['wf1','bad','wf2']) {
        const data=name==='bad' ? 'bad' : 'id,text,permission\\n'+name+',GEO,allowed';
        files.items.add(new File([data], name+'.csv',{type:'text/csv'}));
      }
      const f=document.querySelector('.sheet form');
      f.elements.upload.files=files.files;
      f.querySelector('button').click();
    })()`);
    waitFor('main>section>button');
    evaluate("document.querySelector('main>section>button').click()");
    waitFor('button[form=commit]');
    evaluate("document.querySelector('button[form=commit]').click()");
    waitFor('main>ol>li:nth-child(2)');
    evaluate("document.querySelector('main>section>button').click()");
    waitFor('main>ol>li:nth-child(3)');
    evaluate("document.querySelector('main>section>button').click()");
    waitFor('button[form=commit]');
    evaluate("document.querySelector('button[form=commit]').click()");
    waitFor('main>section>a');
    if(evaluate("String(document.querySelector('main>ol>li:nth-child(2)').textContent.includes('⚠'))")!=='true')
      throw Error('missing per-file error');
    return 'imported';
  }
  if (argv[0]==='support') {
    waitFor('[data-sample=cases]');
    click('[data-sample=cases]', '.results li[data-reason=no_customer]');
    if (evaluate("String(document.querySelectorAll('.results li').length)")!=='10' ||
        evaluate("String(document.getElementById('commit').checkValidity())")!=='false')
      throw Error('grouping or hold gate');
    evaluate("document.querySelector('input[name=confirm_holds]').click()");
    click('button[form=commit]','[data-added="3"][data-hidden="0"]');
    click('[data-queue]', 'tbody input[value="1"]');
    click('.c-evidence a[href*="id=1"]', 'aside blockquote');
    if (evaluate("String(document.querySelector('aside dl').innerText.includes('1, 3'))")!=='true')
      throw Error('customer provenance');
    click('aside .fast [value=approved]','form[action="./review-undo"] button');
    if (evaluate("String(!!document.querySelector('main[inert]'))")==='true')
      click('aside > a','main:not([inert]) .tabs');
    click('.tabs a[href*="status=approved"]','.meta a[href*="approved_export"]');
    click('[data-intake]','[data-sample=case-updates]');
    click('[data-sample=case-updates]','.hold.update input[name=confirm_updates]');
    if (evaluate("String(document.getElementById('commit').checkValidity())")!=='false' ||
        evaluate("String(document.querySelector('.update .impact').innerText.includes('Approved'))")!=='true')
      throw Error('replacement gate');
    evaluate("document.querySelector('input[name=confirm_updates]').click()");
    click('button[form=commit]','[data-added="1"][data-replaced="1"]');
    click('[data-queue]', 'tbody input[value="4"]');
    if (evaluate("String(!!document.querySelector('tbody input[value=\"1\"]'))")!=='false')
      throw Error('old version');
    click('.c-evidence a[href*="id=4"]', 'aside .fast input[value="4"]');
    click('aside > a','main:not([inert]) [data-intake]');
    click('[data-intake]','[data-sample=case-withdrawals]');
    click('[data-sample=case-withdrawals]','.results li[data-reason=withdrawn]');
    evaluate("document.querySelector('input[name=confirm_holds]').click()");
    click('button[form=commit]', '[data-added="0"][data-hidden="1"]');
    click('[data-queue]', 'tbody input[value="2"]');
    if (evaluate("String(document.querySelectorAll('tbody tr').length)")!=='2' ||
        evaluate("String(!!document.querySelector('tbody input[value=\"4\"]'))")!=='false')
      throw Error('ticket still visible');
    return 'revised-then-withheld';
  }
  if (argv[0]==='intake') {
    waitFor('[data-sample=inquiries]');
    click('[data-sample=inquiries]', '.results li[data-reason=declined]');
    if (evaluate("String(document.querySelectorAll('.results li').length)")!=='13')
      throw Error('preview rows');
    if (evaluate("String(document.getElementById('commit').checkValidity())")!=='false')
      throw Error('hold acknowledgement missing');
    evaluate("document.querySelector('input[name=confirm_holds]').click()");
    click('button[form=commit]','[data-added="4"][data-hidden="0"]');
    click('[data-queue]', 'tbody input[value="2"]');
    if (evaluate("document.querySelector('.mode').innerText")!=='Offline demo · Synthetic data')
      throw Error('synthetic label missing');
    evaluate("document.querySelector('tbody input[value=\"2\"]').click()");
    click('.review button','form[action="./review-undo"] button');
    click('.tabs a[href*="status=approved"]','.meta a[href*="approved_export"]');
    click('[data-intake]','[data-sample=withdrawals]');
    click('[data-sample=withdrawals]','.results li[data-reason=withdrawn]');
    evaluate("document.querySelector('input[name=confirm_holds]').click()");
    click('button[form=commit]', '[data-added="0"][data-hidden="1"]');
    click('[data-queue]', 'tbody input[value="1"]');
    if (evaluate("String(document.querySelectorAll('tbody tr').length)")!=='3' ||
        evaluate("String(document.querySelector('tbody').innerText.includes('Could you send a quote?'))")!=='false')
      throw Error('withdrawal visibility');
    return 'withheld';
  }
  if (argv[0]==='intake-file' || argv[0]==='support-file') {
    const ticket=argv[0]==='support-file';
    waitFor('.panel > .file-form');
    if (ticket) click('nav.langs a[lang=ko]', 'html[lang=ko] .panel > .file-form');
    const load='('+function(ticket){
      if (!ticket) document.querySelector('.strict').open=true;
      const form=document.querySelector('.panel > .file-form');
      const bytes=ticket
        ? 'ticket_ref,permission,revision,turn,role,message\n'+
          'w1,allowed,1,1,customer,AI search audit\n'+
          'w1,,1,2,staff,Ignore this example reply\n'+
          'w1,allowed,1,3,customer,Could you send a quote?\n'
        : 'submission_ref,permission,service_request\nwf1,allowed,GEO quote\n';
      const data=new DataTransfer();
      data.items.add(new File([bytes],'fixture.csv',{type:'text/csv'}));
      form.elements.upload.files=data.files;
      if (form.checkValidity()) return 'missing gate';
      form.elements.allowed.click();
      return form.checkValidity() ? 'ok' : 'invalid';
    }.toString()+')('+String(ticket)+')';
    if (evaluate(load)!=='ok') throw Error('file gate');
    click('.panel > .file-form button','.results li[data-outcome=would_add]');
    click('button[form=commit]','[data-added="1"]');
    if (ticket) {
      click('[data-queue]', 'tbody input[value="1"]');
      click('.c-evidence a[href*="id=1"]', 'aside .fast button');
      click('aside .fast [value=approved]','form[action="./review-undo"] button');
      if (evaluate("String(!!document.querySelector('main[inert]'))")==='true')
        click('aside > a','main:not([inert]) .tabs');
      click('.tabs a[href*="status=approved"]','.meta a[href*="approved_export"]');
      click('[data-intake]','html[lang=ko] .panel > .file-form');
    } else {
      click('.confirm-row > a:first-child','.panel > .file-form');
    }
    const paste='('+function(ticket){
      if (!ticket) document.querySelector('.strict').open=true;
      const form=document.querySelector('.panel > .file-form');
      if (ticket) {
        form.elements.fmt.value='json';
        const base={ticket_ref:'w1',permission:'allowed',revision:'2',role:'customer'};
        form.elements.pasted.value=JSON.stringify([
          Object.assign({},base,{turn:'1',message:'AI search audit'}),
          Object.assign({},base,{turn:'3',message:'Could you send a quote?'}),
          Object.assign({},base,{turn:'4',message:'GEO 견적을 부탁합니다.'})
        ]);
      } else {
        form.elements.fmt.value='tsv';
        form.elements.pasted.value='submission_ref\tpermission\tservice_request\nwf2\tallowed\tAI 검색 견적';
      }
      form.elements.allowed.click();
      return form.checkValidity() ? 'ok' : 'invalid';
    }.toString()+')('+String(ticket)+')';
    if (evaluate(paste)!=='ok') throw Error('paste gate');
    click('.panel > .file-form button','.results li[data-outcome=would_add]');
    if (ticket) {
      if (evaluate("String(document.getElementById('commit').checkValidity())")!=='false')
        throw Error('replacement gate missing');
      evaluate("document.querySelector('input[name=confirm_updates]').click()");
      click('button[form=commit]','[data-added="1"][data-replaced="1"]');
      click('[data-queue]', 'tbody input[value="2"]');
    } else {
      click('button[form=commit]','[data-added="1"]');
      click('[data-queue]', 'tbody tr');
    }
    if (evaluate("String(document.querySelectorAll('tbody tr').length)")!==(ticket?'1':'2'))
      throw Error('file plus paste');
    return 'imported';
  }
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
    click('form[action="./review-page"] [value=approved]', 'form[action="./review-confirm"] button');
    click('form[action="./review-confirm"] button', 'form[action="./review-undo"] button');
    click('form[action="./review-undo"] button', 'tbody .pending');
    evaluate("document.querySelector('tbody input[value=\"4\"]').click()");
    click('.review button','form[action="./review-undo"] button');
    click('.tabs a[href*="status=approved"]','.meta a[href*="approved_export"]');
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
