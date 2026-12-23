"""Local operator forms for company intake and dossier review."""
import re
import time

import business
import business_labels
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
    return f'''<header><div class="title">{views.MARK}<h1>{t["company"]}</h1>
        <span class="project">{h(s.task)}</span></div>{langs}</header>
        <nav class="intake-nav">{link(ui)}{ad}<a class="btn" href="{href({},ui=ui)}">{t["queue"]}</a></nav>'''


def _upload(t, label):
    return f'''<label class="company-drop">{t[label]}
        <input type="file" name="upload" accept=".xlsx,.csv,.tsv" required></label>'''


def _confirm(t, key):
    return f'''<label class="permission"><input type="checkbox" name="confirm" value="yes" required>
        {t[key]}</label><button class="accent">{t['commit']}</button>'''


def _form(t, csrf):
    return f'''<section class="panel"><form data-files action="./business-import" method="post" enctype="multipart/form-data">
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
    rows = ''.join(
        f'<tr><td>{row["row"]}</td><td>{h(row.get("fields",{}).get("name",""))}</td>'
        f'<td>{t[row["outcome"]]}</td><td>{_reason(t,row["reason"]) if row.get("reason") else ""}'
        f' {h(", ".join(t["operating_status" if key=="status" else key] for key in row.get("conflicts",())))}'
        f' {h(", ".join("#"+str(i) for i in row.get("candidates",())))}</td></tr>'
        for row in report['rows'])
    save = ''
    if report.get('plan_id') and report['evidence_rows']:
        save = f'''<form data-files action="./business-apply" method="post" enctype="multipart/form-data">
             {csrf}{hidden('plan',report['plan_id'])}<p>{t['same_bytes']}</p>
             {_upload(t,'choose_again')}{_confirm(t,'local_permission')}</form>'''
    title = t['reviewed'] if report.get('applied') else t['preview']
    return (f'<section class="panel"><h2>{title}</h2><p>{summary}</p>'
            f'<p>{t["stored_rows"]} {report["evidence_rows"]}</p>{ignored}{save}'
            f'<div class="grid"><table><thead><tr><th>{t["row"]}</th><th>{t["name"]}</th>'
            f'<th>{t["disposition"]}</th><th>{t["reason"]}</th></tr></thead><tbody>{rows}</tbody></table></div></section>')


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
        <h3>{t['sources_company']} · {item['source_total']}</h3>{cards}
        {_pager(query,t,item['source_total'],offset)}
        <form action="./business-withdraw" method="post">{csrf}{hidden('id',ident)}
        <button>{t['withdraw']}…</button></form></section>'''


def _directory(s, ui, t, query, offset):
    phrase = query.get('query','')
    state = query.get('status','')
    page = business.list_companies(s.db,s.task,query=phrase,status=state,offset=offset)
    rows = ''.join(f'''<tr><td><a href="{href({},path="./business",ui=ui,id=item['id'])}">
        {h(item['fields']['name'])}</a></td><td>{h(item['fields'].get('region',''))}</td>
        <td>{h(item['fields'].get('industry',''))}</td><td>{t[item['status']]}</td></tr>''' for item in page['items'])
    approved = href({},ui=ui,platform='company',status='approved',panel='approved_export')
    export = f'<a class="btn" href="{approved}">{t["export_company"]}</a>' if s.allow_export else ''
    return f'''<section class="panel"><form action="./business" method="get" class="search">
        {hidden('ui',ui)}<label>{t['query_company']}<input name="query" value="{h(phrase)}" maxlength="200"></label>
        <label>{t['status']}{views.choice(t,'status',('',*core.STATES),state)}</label>
        <button>{t['search']}</button></form><p>{t['matches'].format(n=page['total'])} {export}</p>
        <div class="grid"><table><thead><tr><th>{t['name']}</th><th>{t['region']}</th>
        <th>{t['industry']}</th><th>{t['status']}</th></tr></thead><tbody>{rows}</tbody></table></div>
        {_pager(query,t,page['total'],offset)}</section>'''


def render(s, ui, query=None, *, report=None, withdrawal=None, error=None):
    query = dict(query or {},ui=ui)
    t = _labels(ui)
    csrf = hidden('csrf',s.token)+hidden('ui',ui)
    content = _header(s,ui,t,query)
    if error:
        content += f'<p role="alert">{_reason(t,error)}</p>'
    elif report:
        content += _preview(t,csrf,report)
    elif withdrawal:
        content += (f'<section class="panel"><form action="./business-withdraw" method="post">{csrf}'
                    f'{hidden("id",withdrawal["id"])}{hidden("plan",withdrawal["plan_id"])}'
                    f'<h2>{t["withdraw"]} #{withdrawal["id"]}</h2>{_confirm(t,"confirm_withdraw")}</form></section>'
                    if withdrawal.get('plan_id') else f'<p role="status">{t["withdrawn"]}</p>')
    else:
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
            s.company_pending = time.monotonic()+300,report['plan_id'],scope
        return render(s,ui,report=report)
    if action=='apply':
        core.require(set(fields)-{'confirm'}=={'plan','suffix','upload'})
        core.require(fields.get('confirm')=='yes','confirm_business_required')
        pending,s.company_pending = s.company_pending,None
        core.require(pending and pending[0]>time.monotonic() and pending[1]==fields['plan'],'plan_changed')
        source,basis,fmt = pending[2]
        core.require(fmt==fields['suffix'][1:],'plan_changed')
        result = business.process(s.db,s.task,source,basis,fields['upload'],fmt,
                                  expected=fields['plan'],confirm=True)
        return render(s,ui,report=result)
    core.require(action=='withdraw' and set(fields)<={'id','plan','confirm'} and 'id' in fields)
    result = business.withdraw(s.db,s.task,_id(fields['id']),expected=fields.get('plan'),
                               confirm=fields.get('confirm')=='yes')
    return render(s,ui,withdrawal=result)
