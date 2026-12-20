"""Stateless editor, available only before creating a new lead desk task."""
import re

import core
import industry
from labels import LANGUAGES, labels
from views import h, hidden, page, tags

TEXT = {
    'optional': ('更多词（可选）','More terms (optional)','추가 표현 (선택)'),
    'intent': ('询价与需求词','Inquiry terms','견적과 수요 표현'),
    'buyer': ('买家求助词','Buyer requests','구매자 요청 표현'),
    'topics_help': ('客户通常怎样称呼你的业务？例如展会搭建。','Use the names customers use, such as booth construction.','고객이 쓰는 업종명을 넣으세요. 예를 들면 전시 부스입니다.'),
    'samples_help': ('分别试一句询价、闲聊和广告。','Try an inquiry, a casual remark and an ad.','견적 문의, 일상 대화, 광고를 각각 시험하세요.'),
    'intent_help': ('“报价”“多少钱”等询价或需求表达，最多加 50 分。','Price or demand phrases such as “quote” add up to 50 points.','“견적”, “비용” 같은 문의 표현에 최대 50점을 더합니다.'),
    'buyer_help': ('“想换一家”“求推荐”等买家表达也可加分，与需求词不重复加分，遇到推销词时少扣分。','“Seeking” or “budget” can earn the same points once and soften a sales penalty.','“찾습니다”, “예산”은 수요 표현과 중복 가산하지 않고 광고 감점을 줄입니다.'),
    'promotion_help': ('“欢迎咨询”等广告用语会降低分数。','Sales pitches such as “we provide” lower the score.','“상담 환영” 같은 광고 문구는 감점합니다.'),
    'promotion_prefix_help': ('例如“我司”，后面紧跟业务词才算推销。','“We do” counts as a pitch only immediately before a topic.','업종 키워드 바로 앞에 있을 때만 홍보로 보는 표현입니다.'),
    'exclude_help': ('含这些词的留言导入时整条过滤，无法从库中恢复。','Messages with these terms are filtered on import and cannot be recovered from the store.','이 표현이 있으면 가져올 때 제외하며 저장소에서 복구할 수 없습니다.'),
    'intent_ignore_help': ('短语内部的询价和买家求助词不加分。','Ignore inquiry and buyer signals inside these phrases.','이 문구 안에 있는 문의와 구매 요청 표현은 가산하지 않습니다.'),
    'plan_changed': ('词表已修改，刚才没有创建任务。请核对下方新结果，再确认。','Settings changed. No task was created. Review the updated trial before confirming.','키워드가 바뀌어 작업을 만들지 않았습니다. 새 결과를 확인하고 다시 승인하세요.'),
    'bad_code': ('请用 a-z 开头，只含小写字母、数字、下划线和连字符，最多 40 字。','Start with a-z. Use lowercase letters, digits, _ or - up to 40 characters.','a-z로 시작하고 소문자, 숫자, _, -만 40자 이내로 쓰세요.'),
    'reserved_business': ('geo 和 logistics 是内置代号，请换一个。','Choose a code other than the reserved geo and logistics.','기본 코드인 geo와 logistics 외의 코드를 선택하세요.'),
    'topics_required': ('请至少输入一个业务词。','Enter at least one topic.','업종 키워드를 하나 이상 입력하세요.'),
    'bad_term': ('每个词限 64 字，请检查空白和控制字符。','Use 1–64 printable characters per term.','표현마다 인쇄 가능한 문자 1~64자를 입력하세요.'),
    'bad_samples': ('请填 1 到 500 句，每句限 4000 个可打印字符。','Enter 1–500 messages, each up to 4000 printable characters.','문의 1~500개를 입력하세요. 각 4000자 이내로 인쇄 가능한 문자만 사용하세요.'),
    'capacity': ('每组可加 100 个自定义词，{defaults} 个默认词另计，还可加 {available} 个。','Up to 100 custom terms per group. The {defaults} defaults are free. Room for {available} more.','그룹당 직접 입력한 표현은 최대 100개입니다. 기본 표현 {defaults}개 외에 {available}개 더 추가할 수 있습니다.'),
    'invalid_terms': ('每组最多 100 个自定义词，默认词另计。','Up to 100 custom terms per group, excluding defaults.','기본 표현 외에 그룹별 최대 100개입니다.'),
    'sensitive_or_markup': ('请删除联系方式、链接或标记。','Remove contact details, links or markup.','연락처, 링크와 태그를 삭제하세요.'),
    'unsafe_cell': ('不能以 = + - @ 开头。','Remove a leading = + - or @.','맨 앞의 = + - @ 기호를 지우세요.'),
    'topic_excluded': ('排除词「{exclude}」会过滤业务词「{topic}」。','“{exclude}” would exclude the topic “{topic}”.','제외 표현 “{exclude}” 때문에 업종 키워드 “{topic}”가 제외됩니다.'),
    'task_exists': ('任务已存在，请换一个任务名重启。','Task exists. Restart with a new task name.','이미 있는 작업입니다. 새 작업명으로 다시 시작하세요.'),
    'storage_error': ('请检查本地数据库及写权限。','Check local storage and write permissions.','로컬 저장소와 쓰기 권한을 확인하세요.'),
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
        if data.get(key):
            options[key] = [v.strip() for v in re.split('[,，、;；\r\n]',data[key]) if v.strip()]
    cfg,removed = industry.prepare(profiles,options)
    samples = [v.strip() for v in data.get('samples','').splitlines() if v.strip()]
    report = industry.preview(cfg,samples,removed)
    report['topics'] = cfg['topics']
    for item,text in zip(report['items'],samples):
        item['excerpt'] = text[:240]+('…' if len(text)>240 else '')
    return cfg,report


def message(t,error):
    details = error.details
    key = str(error)
    field = details.get('field','')
    if key=='invalid_terms' and 'available' in details:
        key = 'capacity'
    if key in ('invalid_name','invalid_input','expected_1_to_500','split_sheet'):
        key = {'business':'bad_code','samples':'bad_samples'}.get(field,'bad_term')
    label = t['code'] if field=='business' else t.get(field,'')
    prefix = f'{label} ({field}) · ' if field else ''
    return h(prefix+t.get(key,t['invalid']).format(**details))


def render(task,ui,token,data=None,report=None,error=None):
    t = labels(ui)
    index = tuple(LANGUAGES).index(ui)
    t.update({k:v[index] for k,v in TEXT.items()})
    data = data if data is not None else dict(use_common='yes',business=task)
    output = ''
    confirm = ''
    if error:
        output = f'<p role="alert">{message(t,error)}</p>'
    if report:
        output += f'<p>{t["topics"]} · {tags(report["topics"])}</p>'
        output += f'<p>{t["exclude"]} · {tags(report["exclude"]) or "—"}</p>'
        for key,words in report['removed_common'].items():
            output += f'<p>{t["removed"]} · {t[key]} · {tags(words)}</p>'
        for warning in report['warnings']:
            issue = warning.get('term') or ', '.join(LANGUAGES[k] for k in warning['languages'])
            output += f'<p>{t[warning["code"]]} · {h(issue)} {t.get(warning.get("field"),"")}</p>'
        for item in report['items']:
            matches = ' '.join(t[k]+' '+tags(v) for k,v in item['matches'].items())
            output += f'<p>#{item["row"]} <bdi>{h(item["excerpt"])}</bdi><br>{t[item["status"]]} · {t["score"]} {item["score"]} · {matches}</p>'
        confirm = hidden('plan_id',report['plan_id'])+f'<button formaction="./profile-create">{t["create"]}</button>'
    def field(key,required=False):
        attrs = ' required' if required else ''
        return (f'<label>{t[key]}{" *" if required else ""}<small>{t[key+"_help"]}</small>'
                f'<textarea name="{key}" rows="{4 if key=="samples" else 2}"'
                f'{attrs}>{h(data.get(key,""))}</textarea></label>')

    optional = ('intent','buyer','promotion','promotion_prefix','exclude','intent_ignore')
    expanded = ' open' if any(data.get(key) for key in optional) else ''
    languages = ''.join(f'<button form="industry" formnovalidate formaction="./profile-language" '
                        f'name="language" value="{lang}" lang="{lang}" '
                        f'aria-current="{str(lang==ui).lower()}">{name}</button>'
                        for lang,name in LANGUAGES.items())
    return page(ui,t['title'],f"""<main class="intake industry">
        <form id="industry" class="panel file-form" method="post" action="./profile-preview" autocomplete="off">
        {hidden('ui',ui)}{hidden('csrf',token)}<p>{t['intro']}</p>
        {field('topics',True)}{field('samples',True)}
        <label>{t['code']} * <input required maxlength="40" name="business" value="{h(data.get('business',''))}"></label>
        <details{expanded}><summary>{t['optional']}</summary>{''.join(field(k) for k in optional)}</details>
        <label class="permission"><input type="checkbox" name="use_common" value="yes"
        {'checked' if 'use_common' in data else ''}>{t['common']}</label>
        <button>{t['try']}</button>{output}{confirm}</form>
        <header><h1>{t['title']} · {h(task)}</h1><nav class="langs">{languages}</nav></header></main>""")
