"""Stateless editor, available only before creating a new lead desk task."""
import re

import core
import industry
from labels import LANGUAGES, labels
from views import h, hidden, languages, page, tags

TEXT = {
    'title': ('其他行业','Other industry','기타 업종'),
    'intro': ('各组词用逗号、顿号、分号或换行分隔。只填虚构留言，每行一句。不要填联系方式。试算不会保存。',
              'Separate terms with commas, semicolons or new lines. Use one synthetic message per line. No contact details. Trials are never saved.',
              '키워드는 쉼표, 세미콜론 또는 줄바꿈으로 구분하세요. 가상 문의만 한 줄에 하나씩 입력하세요. 연락처는 제외하세요. 시험 결과는 저장되지 않습니다.'),
    'code': ('行业代号（小写英文开头）','Industry code (start with a lowercase letter)','업종 코드 (영문 소문자로 시작)'),
    'samples': ('试算留言','Sample messages','가상 문의'),
    'common': ('加入通用询价、求购、推销和排除词','Include common inquiry, buyer, promotion and exclusion terms','공통 견적, 구매, 홍보 및 제외 키워드 사용'),
    'try': ('试算','Try messages','시험하기'),
    'create': ('确认词表，创建空任务','Confirm terms and create empty task','키워드 확인 후 빈 작업 만들기'),
    'short': ('词太短','Short term','짧은 키워드'),
    'generic': ('范围可能太宽','Broad term','범위가 넓은 키워드'),
    'missing_languages': ('缺少以下语言的业务词','Consider terms in','추가할 언어'),
    'overlap': ('词义可能冲突','Check overlapping terms','겹치는 키워드 확인'),
    'removed': ('已略过冲突的通用词','Skipped conflicting defaults','겹치는 기본 표현 제외'),
    'excluded': ('将过滤','Filtered out','제외됨'),
    'invalid': ('请检查代号、词和样例后重新试算。','Check the code, terms and examples, then retry.','코드, 키워드와 예시를 확인하고 다시 시도하세요.'),
}


def parse(profiles,data):
    core.require(set(data) <= {'business','samples','use_common',*industry.KEYS})
    core.require(data.get('use_common','yes')=='yes')
    options = dict(business=data.get('business'),use_common='use_common' in data)
    for key in industry.KEYS:
        if key in data:
            options[key] = [v.strip() for v in re.split('[,，、;；\r\n]',data[key]) if v.strip()]
    cfg,removed = industry.prepare(profiles,options)
    samples = [v.strip() for v in data.get('samples','').splitlines() if v.strip()]
    report = industry.preview(cfg,samples,removed)
    report['topics'] = cfg['topics']
    return cfg,report


def render(task,ui,token,data=None,report=None,error=None):
    t = labels(ui)
    index = tuple(LANGUAGES).index(ui)
    t.update({k:v[index] for k,v in TEXT.items()})
    data = data if data is not None else dict(use_common='yes')
    output = ''
    confirm = ''
    if error:
        output = f'<p role="alert">{t["invalid"]} · {h(error)}</p>'
    if report:
        output = f'<p>{t["topics"]} · {tags(report["topics"])}</p>'
        output += f'<p>{t["exclude"]} · {tags(report["exclude"]) or "—"}</p>'
        for key,words in report['removed_common'].items():
            output += f'<p>{t["removed"]} · {t[key]} · {tags(words)}</p>'
        for warning in report['warnings']:
            issue = warning.get('term') or ', '.join(LANGUAGES[k] for k in warning['languages'])
            output += f'<p>{t[warning["code"]]} · {h(issue)} {t.get(warning.get("field"),"")}</p>'
        for item in report['items']:
            matches = ' '.join(t[k]+' '+tags(v) for k,v in item['matches'].items())
            output += f'<p>#{item["row"]} · {t[item["status"]]} · {t["score"]} {item["score"]} · {matches}</p>'
        confirm = hidden('plan_id',report['plan_id'])+f'<button formaction="./profile-create">{t["create"]}</button>'
    fields = ''
    for key in ('topics','intent','buyer','promotion','exclude','samples'):
        required = ' required' if key in ('topics','samples') else ''
        fields += (f'<label>{t[key]}{" *" if required else ""}<textarea name="{key}" rows="{4 if key=="samples" else 2}"'
                   f'{required}>{h(data.get(key,""))}</textarea></label>')
    return page(ui,t['title'],f"""<main class="intake" style="max-width:840px;overflow-wrap:anywhere">
        <header><h1>{t['title']} · {h(task)}</h1>{languages(ui,{})}</header>
        <form class="panel file-form" method="post" action="./profile-preview" autocomplete="off">
        {hidden('ui',ui)}{hidden('csrf',token)}<p>{t['intro']}</p>
        <label>{t['code']} * <input required maxlength="40" name="business" placeholder="expo"
        value="{h(data.get('business',''))}"></label>{fields}
        <label class="permission"><input type="checkbox" name="use_common" value="yes"
        {'checked' if 'use_common' in data else ''}>{t['common']}</label>
        <button>{t['try']}</button>{output}{confirm}</form></main>""")
