"""Local operator forms for company intake and dossier review."""
import re
import time

import business
import business_labels
import business_target
import business_target_views
import core
import views
from views import h, hidden, href


def link(ui):
    return f'<a class="btn" data-company href="{href({},path="./business",ui=ui)}">{business_labels.get(ui,"company")}</a>'


def _labels(ui):
    t = views.labels(ui)
    t.update({key:business_labels.get(ui,key) for key in business_labels.TEXT})
    return t


def _reason(t, code):
    return h(t.get(code,t['invalid_company_input']))


def _fields(t, fields):
    return '<dl>'+''.join(views.kv(t['operating_status' if key=='status' else key],h(value))
                         for key,value in fields.items())+'</dl>'


def _header(s, ui, t, query):
    langs = '<nav class="langs">'+''.join(
        f'<a lang="{code}" aria-current="{str(code==ui).lower()}" href="{href(query,path="./business",ui=code)}">{name}</a>'
        for code,name in views.LANGUAGES.items())+'</nav>'
    ad = (f'<a class="btn" href="{href({},path="./intake",ui=ui)}">{t["ad_desk"]}</a>'
          if s.intake and s.intake.lead_sheet else '')
    target = href({},path='./business',ui=ui,panel='target')
    return f'''<header><div class="title">{views.MARK}<h1>{t["company"]}</h1>
        <span class="project">{h(s.task)}</span></div>{langs}</header>
        <nav class="intake-nav">{link(ui)}<a class="btn" href="{target}">{t["target"]}</a>
        {ad}<a class="btn" href="{href({},ui=ui)}">{t["queue"]}</a></nav>'''


def _upload(t, label):
    title = (f'<span data-company-file-reselect>{t[label]}</span>'
             f'<span data-company-file-ready hidden>{t["file_ready"]}</span>'
             if label=='choose_again' else t[label])
    return f'''<label class="company-drop">{title}
        <input type="file" name="upload" accept=".xlsx,.csv,.tsv" required></label>'''


def _confirm(t, key):
    return f'''<label class="permission"><input type="checkbox" name="confirm" value="yes" required>
        {t[key]}</label><button class="accent">{t['commit']}</button>'''


def _form(t, csrf):
    return f'''<section class="panel"><form data-files data-company-preview action="./business-import" method="post" enctype="multipart/form-data">
        {csrf}<div class="advanced">
        <label>{t['source']} <input name="source" pattern="[a-z][a-z0-9_-]{{0,29}}" maxlength="30" placeholder="catalog" required></label>
        <label>{t['basis']} <input name="basis" maxlength="240" required></label></div>
        <p>{t['formats']}</p>{_upload(t,'drop')}<button class="accent">{t['preview']}</button></form>
        <details><summary>{t['sample']}</summary><pre>source_id,company,credit_code,region,industry,business_scope,operating_status,founded,website
r1,Example Kiln,,Busan,Ceramics,Kiln equipment,Active,2020-02-29,https://kiln.example.invalid</pre></details></section>'''


def _preview(t, csrf, report):
    summary = ' · '.join(f'{t[key]} {n}' for key,n in report['counts'].items())
    ignored = ''.join(f'<li>{t["column"]} {entry["column"]} · {_reason(t,entry["reason"])}</li>'
                      for entry in report['ignored_columns'])
    ignored = '<ul>'+ignored+'</ul>' if ignored else ''
    rows = []
    for row in report['rows']:
        fields = row.get('fields')
        name = ''
        if fields:
            name = (f'<details><summary>{h(fields["name"])}</summary>'
                    +_fields(t,dict(fields,source_id=row['source_id']))+'</details>')
        reason = _reason(t,row['reason']) if row.get('reason') else ''
        conflicts = ', '.join(t['operating_status' if key=='status' else key] for key in row.get('conflicts',()))
        candidates = ', '.join('#'+str(i) for i in row.get('candidates',()))
        rows.append(f'<tr><td>{row["row"]}</td><td>{name}</td><td>{t[row["outcome"]]}</td>'
                    f'<td>{reason} {h(conflicts)} {h(candidates)}</td></tr>')
    table_rows = ''.join(rows)
    save = ''
    if report.get('plan_id') and report['evidence_rows']:
        save = f'''<form data-files action="./business-apply" method="post" enctype="multipart/form-data">
             {csrf}{hidden('plan',report['plan_id'])}<p>{t['same_bytes']}</p>
             {_upload(t,'choose_again')}{_confirm(t,'local_permission')}</form>'''
    title = t['reviewed'] if report.get('applied') else t['preview']
    result = ' data-business-import-result' if report.get('applied') else ''
    return (f'<section class="panel"{result}><h2>{title}</h2><p>{t["source"]} {h(report["source"])} · '
            f'{t["basis"]} {h(report["basis"])}</p><p>{summary}</p>'
            f'<p>{t["stored_rows"]} {report["evidence_rows"]}</p>{ignored}{save}'
            f'<div class="grid"><table><thead><tr><th>{t["row"]}</th><th>{t["name"]}</th>'
            f'<th>{t["disposition"]}</th><th>{t["reason"]}</th></tr></thead><tbody>{table_rows}</tbody></table></div></section>')


def _id(raw):
    core.require(re.fullmatch('[1-9][0-9]{0,18}',raw),'invalid_id')
    return int(raw)


def _pager(query, t, total, offset, limit=20):
    nav = ''
    if offset:
        nav += f'<a class="btn" href="{href(query,path="./business",offset=max(0,offset-limit))}">← {t["previous"]}</a>'
    if offset+limit<total:
        nav += f'<a class="btn" href="{href(query,path="./business",offset=offset+limit)}">{t["next"]} →</a>'
    return '<nav class="pager">'+nav+'</nav>' if nav else ''


def _dossier(s,ui,t,csrf,query,ident,offset):
    item = business.show(s.db,s.task,ident,offset=offset)
    status = item['status']
    path = href({},ui=ui,platform='company',id=ident,status=status)
    cards = ''.join(f'''<details><summary>{h(source['source'])} · {h(source['source_id'])} ·
       {t['row']} {source['row']} · {h(source['observed'])}{(' · '+_reason(t,source['issue'])) if source['issue'] else ''}</summary>
       <p>{t['basis']} · {h(source['basis'])}</p>{_fields(t,source['fields'])}</details>''' for source in item['sources'])
    return f'''<section class="panel"><h2>{h(item['fields']['name'])} #{ident}</h2>
        <nav class="actions"><a class="btn" href="{path}">{t['review_company']}</a></nav>
        <p>{t[status]}</p>{_fields(t,item['fields'])}
        {business_target_views.explanation(t,item['match'])}
        <h3>{t['sources_company']} · {item['source_total']}</h3>{cards}
        {_pager(query,t,item['source_total'],offset)}
        <form action="./business-withdraw" method="post">{csrf}{hidden('id',ident)}
        <button>{t['withdraw']}…</button></form></section>'''


def _directory(s, ui, t, query, offset):
    phrase = query.get('query','')
    state = query.get('status','')
    order = query.get('order','recent')
    minimum = query.get('minimum','')
    eligibility = query.get('eligibility','')
    core.require(not minimum or re.fullmatch('[0-9]{1,3}',minimum),'invalid_range')
    page = business.list_companies(s.db,s.task,query=phrase,status=state,offset=offset,order=order,
                                   minimum=int(minimum) if minimum else None,eligibility=eligibility)
    order_labels = dict(t,recent=t['recent_company'],match=t['match_score'])
    def score(item):
        if 'match_score' not in item:
            return t['unscored']
        text = str(item['match_score'])
        return text+' · '+t['excluded'] if item['match_excluded'] else text
    rows = ''.join(f'''<tr><td><a href="{href({},path="./business",ui=ui,id=item['id'])}">
        {h(item['fields']['name'])}</a></td><td>{h(item['fields'].get('region',''))}</td>
        <td>{h(item['fields'].get('industry',''))}</td><td>{h(score(item))}</td><td>{t[item['status']]}</td></tr>''' for item in page['items'])
    approved = href({},ui=ui,platform='company',status='approved',panel='approved_export')
    batches = href({},ui=ui,platform='company',panel='batches')
    export = (f'<a class="btn" href="{approved}">{t["export_company"]}</a>'
              f'<a class="btn" href="{batches}">{t["company_batches"]}</a>' if s.allow_export else '')
    return f'''<section class="panel"><form action="./business" method="get" class="search">
        {hidden('ui',ui)}<label>{t['query_company']}<input name="query" value="{h(phrase)}" maxlength="200"></label>
        <label>{t['status']}{views.choice(t,'status',('',*core.STATES),state)}</label>
        <label>{t['order']}{views.choice(order_labels,'order',('recent','match'),order)}</label>
        <label>{t['minimum_match']}<input type="number" name="minimum" min="0" max="100" value="{h(minimum)}"></label>
        <label>{t['eligibility']}{views.choice(t,'eligibility',('','eligible','excluded'),eligibility)}</label>
        <button>{t['search']}</button></form><p>{t['matches'].format(n=page['total'])} {export}</p>
        <div class="grid"><table><thead><tr><th>{t['name']}</th><th>{t['region']}</th>
        <th>{t['industry']}</th><th>{t['match_score']}</th><th>{t['status']}</th></tr></thead><tbody>{rows}</tbody></table></div>
        {_pager(query,t,page['total'],offset)}</section>'''


def render(s, ui, query=None, *, report=None, withdrawal=None, target=None, error=None):
    query = dict(query or {},ui=ui)
    t = _labels(ui)
    csrf = hidden('csrf',s.token)+hidden('ui',ui)
    content = _header(s,ui,t,query)
    if error:
        content += f'<p role="alert">{_reason(t,error)}</p>'
    elif target:
        content += business_target_views.impact(t,csrf,target)
    elif report:
        content += _preview(t,csrf,report)
    elif withdrawal:
        content += (f'<section class="panel"><form action="./business-withdraw" method="post">{csrf}'
                    f'{hidden("id",withdrawal["id"])}{hidden("plan",withdrawal["plan_id"])}'
                    f'<h2>{t["withdraw"]} #{withdrawal["id"]}</h2>{_confirm(t,"confirm_withdraw")}</form></section>'
                    if withdrawal.get('plan_id') else f'<p role="status">{t["withdrawn"]}</p>')
    elif query.get('panel'):
        core.require(query['panel']=='target' and set(query)<={'ui','panel','sample'}
                     and query.get('sample','') in ('','yes'))
        content += business_target_views.edit(t,ui,csrf,business_target.show(s.db,s.task),query.get('sample')=='yes')
    else:
        core.require('sample' not in query)
        raw_offset = query.get('offset','0')
        core.require(re.fullmatch(r'[0-9]{1,8}',raw_offset),'invalid_range')
        offset = int(raw_offset)
        if query.get('id'):
            core.require(set(query)<={'id','ui','offset'})
            content += _dossier(s,ui,t,csrf,query,_id(query['id']),offset)
        else:
            content += _form(t,csrf)+_directory(s,ui,t,query,offset)
    return views.page(ui,t['company'],f'<main class="intake">{content}<footer>{t["notice"]}</footer></main>')


def post(s, ui, action, fields):
    if action=='import':
        s.company_pending = None
        core.require(set(fields)=={'source','basis','suffix','upload'})
        fmt = fields['suffix'][1:]
        scope = fields['source'],fields['basis'],fmt
        report = business.process(s.db,s.task,*scope[:2],fields['upload'],fmt)
        if report['evidence_rows']:
            s.company_pending = time.monotonic()+300,report['plan_id'],('import',*scope)
        return render(s,ui,report=report)
    if action=='apply':
        core.require(set(fields)-{'confirm'}=={'plan','suffix','upload'})
        core.require(fields.get('confirm')=='yes','confirm_business_required')
        pending,s.company_pending = s.company_pending,None
        core.require(pending and pending[0]>time.monotonic() and pending[1]==fields['plan'],'plan_changed')
        core.require(pending[2][0]=='import','plan_changed')
        _,source,basis,fmt = pending[2]
        core.require(fmt==fields['suffix'][1:],'plan_changed')
        result = business.process(s.db,s.task,source,basis,fields['upload'],fmt,
                                  expected=fields['plan'],confirm=True)
        return render(s,ui,report=result)
    if action=='target-preview':
        s.company_pending = None
        spec,day = business_target_views.parse(fields)
        report = business_target.change(s.db,s.task,spec,as_of=day)
        s.company_pending = time.monotonic()+300,report['plan_id'],('target',spec,day)
        return render(s,ui,target=report)
    if action=='target-apply':
        core.require(set(fields)-{'confirm'}=={'plan'})
        core.require(fields.get('confirm')=='yes','confirm_business_required')
        pending,s.company_pending = s.company_pending,None
        core.require(pending and pending[0]>time.monotonic() and pending[1]==fields['plan']
                     and pending[2][0]=='target','plan_changed')
        _,spec,day = pending[2]
        report = business_target.change(s.db,s.task,spec,as_of=day,expected=fields['plan'],confirm=True)
        return render(s,ui,target=report)
    core.require(action=='withdraw' and set(fields)<={'id','plan','confirm'} and 'id' in fields)
    result = business.withdraw(s.db,s.task,_id(fields['id']),expected=fields.get('plan'),
                               confirm=fields.get('confirm')=='yes')
    return render(s,ui,withdrawal=result)
