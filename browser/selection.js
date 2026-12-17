/* Offline composer. Never inspect another tab or access the clipboard. */
'use strict';

(() => {
  const words = {
    brand: ['RUNE · 本地线索审核', 'RUNE · Local review desk', 'RUNE · 로컬 검토함'],
    title: ['选文预览', 'Review an excerpt', '선택문 미리보기'],
    intro: ['只处理你主动提供的内容。先圈选，再确认要带入审核工作台的文字。',
      'Provide text yourself. Highlight the part you want to take to the review desk.',
      '직접 제공한 내용만 다룹니다. 검토함에 전달할 부분을 선택하고 확인하세요.'],
    example: ['载入合成示例', 'Load synthetic sample', '가상 예시 불러오기'],
    choose: ['提供内容', 'Provide text', '내용 입력'],
    source: ['来源网址 · 仅 HTTPS，不含参数', 'Source URL · HTTPS without parameters', '출처 URL · 매개변수 없는 HTTPS'],
    platform: ['来源代号 · 小写字母开头', 'Source tag · start with a lowercase letter', '출처 코드 · 소문자로 시작'],
    region: ['地区（选填）', 'Region (optional)', '지역 (선택)'],
    language: ['语言（选填）', 'Language (optional)', '언어 (선택)'],
    metadata: ['只填有依据的地区与语言，不填联系方式。', 'Use only known region and language labels. No contact information.',
      '확인된 지역과 언어만 입력하세요. 연락처를 제외하세요.'],
    passage: ['已获许可的材料', 'Permitted material', '허가받은 자료'],
    highlight: ['只用选中部分', 'Use highlighted text', '선택한 부분만 사용'],
    whole: ['使用整段', 'Use whole passage', '전체 사용'],
    preview: ['核对与交接', 'Check and transfer', '확인 및 전달'],
    only: ['仅保留以下片段', 'Only this excerpt will transfer', '아래 부분만 전달'],
    permit: ['我已核对范围，有权按此用途保存选文和来源，其中不含个人信息、账号或凭据。',
      'I have permission to save this source and excerpt for this use. Both exclude personal data, accounts and credentials.',
      '출처와 선택문을 이 목적으로 저장할 권한이 있으며 개인정보, 계정, 인증 정보가 없음을 확인했습니다.'],
    build: ['生成并选中 JSON', 'Prepare and select JSON', 'JSON 생성 및 선택'],
    reset: ['清空', 'Clear', '지우기'],
    result: ['待手动复制的 JSON', 'JSON for manual copy', '직접 복사할 JSON'],
    next: ['用 ⌘C 或 Ctrl+C 复制，再到工作台「导入选文 → 粘贴选文 JSON」确认保存。',
      'Copy with ⌘C or Ctrl+C. Confirm in the desk under Add selection → Paste selection JSON.',
      '⌘C 또는 Ctrl+C로 복사한 뒤 검토함에서 선택문 추가 → 선택문 JSON 붙여 넣기로 확인하세요.'],
    privacy: ['本页不联网、不读取剪贴板、不入库。只处理公开且获准使用的文字。请勿提供登录页、私信或受限内容。',
      'No network, clipboard access or database writes on this page. Use only permitted public text. Exclude sign-in pages, private messages and restricted content.',
      '네트워크, 클립보드, 데이터베이스에 접근하지 않습니다. 허용된 공개 글만 사용하고 로그인 화면, 비공개 메시지, 제한된 자료는 제외하세요.'],
    missing: ['请先在左侧材料中选中文字。', 'First highlight a passage in the text box.', '먼저 입력란에서 글을 선택하세요.'],
    unsafe: ['仅支持 1–2000 个字符的纯文本。请检查敏感内容、格式和长度。',
      'Use 1–2000 characters of plain text. Check length, formatting and sensitive content.',
      '일반 텍스트 1~2000자만 허용합니다. 길이, 형식, 민감한 내용을 확인하세요.'],
    invalid: ['检查来源网址和代号。网址需为小写主机名，不含登录路径、凭据、参数或片段。',
      'Check the source tag and URL. Use a lowercase host with no login path, credentials, query or fragment.',
      '출처 코드와 URL을 확인하세요. 호스트는 소문자이며 로그인 경로, 인증 정보, 쿼리, 프래그먼트가 없어야 합니다.'],
    ready: ['已生成。请手动复制。当前尚未保存。', 'Ready to copy manually. Nothing saved yet.', '직접 복사하세요. 아직 저장되지 않았습니다.'],
    blocked: ['选文不可用、已过期或来源受限。本页未接收文字。',
      'Unavailable, expired or restricted selection. No text received.',
      '사용할 수 없거나 만료 또는 제한된 선택문입니다. 내용을 받지 못했습니다.'],
    sample: ['合成示例已载入。可直接点「只用选中部分」。', 'Synthetic sample loaded. Choose “Use highlighted text”.',
      '가상 예시를 불러왔습니다. “선택한 부분만 사용”을 누르세요.']
  };
  const $ = id => document.getElementById(id);
  let lang = 0, notice = '', version = 0, reviewed = null;
  function message(key = '', error = false) {
    notice = key;
    $('notice').textContent = key ? words[key][lang] : '';
    $('notice').className = error ? 'error' : '';
  }
  function translate() {
    lang = $('locale').selectedIndex;
    document.documentElement.lang = ['zh-Hans', 'en', 'ko'][lang];
    document.title = words.title[lang];
    $('region').placeholder = ['例如 CA', 'e.g. CA', '예시 CA'][lang];
    $('language').placeholder = ['例如 en', 'e.g. en', '예시 en'][lang];
    document.querySelectorAll('[data-label]').forEach(el => {
      el.textContent = words[el.dataset.label][lang];
    });
    message(notice, $('notice').className === 'error');
  }
  function invalidate() {
    version++;
    reviewed = null;
    $('count').textContent = '0 / 2000';
    $('review').textContent = $('result').value = '';
    $('permit').checked = false;
    $('permit').disabled = $('build').disabled = true;
    message();
  }
  function reset() {
    invalidate();
    $('platform').value = 'site';
    $('url').value = $('passage').value = $('region').value = $('language').value = '';
  }
  function choose(whole) {
    invalidate();
    const passage = $('passage');
    const text = (whole ? passage.value : passage.value.slice(passage.selectionStart, passage.selectionEnd)).trim();
    const url = $('url').value, platform = $('platform').value;
    if (!text) return message('missing', true);
    if (!Excerpt.safe(text)) return message('unsafe', true);
    if (!Excerpt.source(url) || !/^[a-z][a-z0-9_-]{0,39}$/.test(platform)) return message('invalid', true);
    const region = $('region').value.trim(), language = $('language').value.trim();
    if ((region && (!Excerpt.safe(region) || !/^[\p{L}\p{M}\p{N} ._-]{1,32}$/u.test(region))) ||
        (language && !/^[a-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,2}$/.test(language))) return message('metadata', true);
    reviewed = {platform, url, text};
    if (region) reviewed.region = region;
    if (language) reviewed.language = language;
    $('count').textContent = Array.from(text).length + ' / 2000';
    $('review').textContent = text;
    $('permit').disabled = false;
  }
  function build() {
    if (!reviewed || !$('permit').checked || $('url').value !== reviewed.url ||
        $('platform').value !== reviewed.platform || $('region').value.trim() !== (reviewed.region || '') ||
        $('language').value.trim() !== (reviewed.language || '')) return invalidate();
    $('result').value = JSON.stringify(reviewed);
    $('result').focus();
    $('result').select();
    message('ready');
  }

  $('locale').addEventListener('change', translate);
  for (const id of ['url', 'platform', 'region', 'language', 'passage']) $(id).addEventListener('input', invalidate);
  $('example').addEventListener('click', () => {
    reset();
    $('url').value = 'https://fixture.example.invalid/brief';
    const text = 'Looking for an AI search specialist. Can we get a quote?';
    const before = 'Synthetic sample\n';
    $('passage').value = before + text + '\nUnrelated footer.';
    $('passage').focus();
    $('passage').setSelectionRange(before.length, before.length + text.length);
    message('sample');
  });
  $('reset').addEventListener('click', reset);
  $('whole').addEventListener('click', () => choose(true));
  $('highlight').addEventListener('click', () => choose(false));
  $('permit').addEventListener('change', () => {
    $('build').disabled = !reviewed || !$('permit').checked;
    $('result').value = '';
    message();
  });
  $('build').addEventListener('click', build);
  window.addEventListener('pagehide', reset);
  window.addEventListener('pageshow', e => { if (e.persisted) reset(); });
  reset();
  translate();
  if (location.protocol === 'chrome-extension:' && location.hash) {
    const atRequest = version;
    const nonce = location.hash.slice(1);
    chrome.runtime.sendMessage({kind: 'local-excerpt', nonce}).then(item => {
      if (atRequest !== version) return;
      if (!item || !Excerpt.source(item.url, true) || !Excerpt.safe(item.text)) return message('blocked', true);
      $('url').value = item.url;
      $('passage').value = item.text;
      choose(true);
    }).catch(() => { if (atRequest === version) message('blocked', true); });
  }
})();
