"""Server-rendered desk. Only bounded, escaped records enter the page."""
from contextlib import nullcontext
from datetime import date, datetime, timedelta
from html import escape
import json
from pathlib import Path
from urllib.parse import urlencode

import core
import exports
import handoff
import notice
import rescore
import performance
import queue_review
import selection
from labels import LANGUAGES, labels

STYLE = Path(__file__).with_name('desk.css').read_text(encoding='utf-8')
MAIN = ('query', 'platform', 'region')
MORE = ('alias', 'bio', 'author_ref', 'work_url', 'since', 'until', 'after_id', 'minimum', 'limit')
NUMERIC = {'after_id': 0, 'minimum': 0, 'limit': 20, 'offset': 0}
COLUMNS = ('id', 'platform', 'excerpt', 'terms', 'score', 'heat', 'region', 'published', 'status', 'evidence')
MARK = """<svg class="mark" aria-hidden="true" viewBox="0 0 36 36" fill="none">
<rect width="36" height="36" rx="10" fill="#2456d0"/>
<path d="M9.5 27V8.5H20a6.25 6.25 0 0 1 0 12.5h-4l7 6" fill="none" stroke="#fff" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/>
<path d="m15 14.7 3.8 3.5 6.6-7.1" fill="none" stroke="#2456d0" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round"/>
<path d="m15 14.7 3.8 3.5 8.6-9.1" fill="none" stroke="#71f0c6" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
</svg>"""


def h(value):
    return escape(str(value), quote=True)


def page(ui, title, content):
    return f"""<!doctype html><html lang="{h(ui)}"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>RUNE · {h(title)}</title><style>{STYLE}</style></head><body>{content}</body></html>"""


def href(params, path='./', **changes):
    query = {k: v for k, v in dict(params, **changes).items()
             if v != '' and v != NUMERIC.get(k) and not (k == 'order' and v == 'priority')}
    return path + ('?' + h(urlencode(query)) if query else '')


def hidden(name, value):
    return f'<input type="hidden" name="{name}" value="{h(value)}">'


def field(t, key, value='', prompt=None, required=False):
    attrs = ' required' if required else ''
    if key in NUMERIC:
        attrs += ' type="number" min="{}"'.format(1 if key == 'limit' else 0)
        if key in ('minimum', 'limit'):
            attrs += ' max="100"'
    else:
        attrs += ' maxlength="{}"'.format({'work_url':1024, 'url':1024, 'note':300}.get(key,200))
    hint = h(prompt or t[key])
    return f'<input name="{key}" value="{h(value)}" placeholder="{hint}" aria-label="{t[key]}"{attrs}>'


def choice(t, key, options, current):
    entries = ''.join(f'<option value="{v}"{" selected" if v == current else ""}>{t[v or "all"]}</option>'
                      for v in options)
    required = ''
    if key in ('expected','status') and current is None:
        required = ' required'
        entries = f'<option value="" disabled selected>{t["choose_state"]}</option>' + entries
    return f'<select aria-label="{t[key]}" name="{key}"{required}>{entries}</select>'


def channel_panel(t, ui, channels):
    groups = {'active_sample': [], 'inactive_sample': [], 'isolated_sample': []}
    for row in channels:
        group = 'isolated_sample' if row['isolated'] else 'active_sample' if row['active'] else 'inactive_sample'
        name = h(t.get("channel_"+row["platform"], row["platform"]))
        if row['active']:
            name = f'<a href="{href({},ui=ui,platform=row["platform"])}">{name} →</a>'
        stats = t['channel_stats'].format(**row)
        kind = h(t.get('kind_'+row['kind'], row['kind']))
        groups[group].append(f'<li><strong>{name}</strong> <span class="tag">{kind}</span>'
                             f'<code>{h(row["capability"])}</code><small>{stats}</small></li>')
    summary = t['channel_summary'].format(n=len({r['platform'] for r in channels}), m=len(channels))
    body = f'<h2>{t["channels"]}</h2><b>{summary}</b><p>{t["channel_help"]}</p>'
    for group, lines in groups.items():
        if lines:
            body += f'<section><h3>{t[group]}</h3><ul class="channels">{"".join(lines)}</ul></section>'
    return body


def sample_label(t, demo, params):
    batch = t['batch'].format(skipped=sum(demo['filtered'].values()), **demo)
    button = ''
    if demo.get('engine'):
        button = (f'<span>{t[demo["engine"]]}</span>'
                  f'<a href="{href(params,panel="browser")}">{t["browser"]} →</a>')
    if demo.get('channels'):
        button = f'<a href="{href(params,panel="channels")}">{t["channels"]} →</a>'
    return f'<div class="sample"><b>{t["synthetic"]}</b><span>{batch}</span>{button}<span>{t["reset"]}</span></div>'


def guided_banner(t, ui, db, info, guided, csrf):
    """Offer the next action for the whole temporary task, independent of list filters."""
    extra = ''
    approved = info['counts']['approved']
    if not guided.replayed:
        step = 2 if info['total'] else 1
        plan = guided.preview()
        message = t['plan_summary'].format(skipped=sum(plan['filtered'].values()), **plan)
        label = t['retry_sample'] if step == 2 else t['apply_sample']
        action = (f'<form method="post" action="./sample">{csrf}{hidden("expected",plan["plan_id"])}'
                  f'<button type="submit">{label}</button></form>')
        lines = []
        for row, sample in zip(plan['rows'], guided.rows):
            outcome = row['outcome']
            outcome_text = t['plan_'+row.get('reason',outcome)].format(**row)
            lines.append(f'<li data-outcome="{outcome}"><b>{row["row"]} · {h(sample["source_id"])}</b>'
                         f'<span dir="auto">{h(sample["text"])}</span><em>{outcome_text}</em></li>')
        extra = f'<details><summary>{t["show_plan"]}</summary><ol>{"".join(lines)}</ol></details>'
    elif not approved:
        step = 3
        records = core.search(db,info['task'])['items']
        selected = next((r for r in records if r['source_id'] in ('g4','l3')),records[0])
        ident = selected['id']
        message = t['inspect_hint']
        action = (f'<a class="btn accent" data-next href="{href({},ui=ui,id=ident)}">'
                  f'{t["inspect_sample"].format(id=ident)} →</a>')
    else:
        step = 4
        message = t['save_hint'].format(n=approved)
        action = (f'<a class="btn accent" data-next href="{export_target(ui)}">'
                  f'{t["approved_export"]} →</a>')
    return f"""<section class="guide" data-step="{step}">
    <div><small>{t['synthetic']} · {t['reset']}</small>
    <h2><span>{step} / 4</span>{t['guide_'+str(step)]}</h2><p>{message}</p></div>
    {action}{extra}</section>"""


def export_target(ui):
    return href({}, ui=ui, status='approved', panel='approved_export')


def evidence_approval(t, item, csrf):
    if item['status'] == 'approved':
        return ''
    ident = item['id']
    return f"""<form method="post" action="./review" class="approve">{csrf}
    {hidden('ids',ident)}{hidden('expected',item['status'])}{hidden('status','approved')}
    <span>{t['status']} · {t[item['status']]}</span>
    <button type="submit">{t['approve_sample'].format(id=ident)}</button></form>"""


def languages(current, params):
    return '<nav class="langs">' + ''.join(
        f'<a lang="{code}" aria-current="{"true" if code == current else "false"}" '
        f'href="{href(params,ui=code)}">{name}</a>' for code,name in LANGUAGES.items()) + '</nav>'


def toolbar(t, info, params, basis, browser=False, intake_enabled=False, company_enabled=False):
    counts = info['counts']
    totals = t['totals'].format(total=info['total'], **dict({'unmatched':0},**counts))
    result = f'<div class="actions"><nav class="tabs" aria-label="{totals}">'
    for key, count in dict(all=info['total']-counts.get('unmatched',0), **counts).items():
        value = '' if key == 'all' else key
        selected = 'true' if value == params['status'] else 'false'
        link = href(params, status=value, offset=0, follow='', due='')
        label = t['main_list'] if key=='all' and 'unmatched' in counts else t[key]
        result += f'<a href="{link}" aria-current="{selected}">{label} <b>{count}</b></a>'
    if 'unmatched' in counts:
        target = href({},ui=params['ui'],status='unmatched',assessment='customer')
        result += (f'<a data-customers href="{target}">{t["candidates"]} '
                   f'<b>{info["unmatched_customers"]}</b></a>')
    result += f'</nav><nav><a class="btn" href="{href(params,panel="rules")}">{t["rules"]}</a>'
    if browser:
        result += f'<a class="btn" href="{href(params,panel="browser")}">{t["browser"]}</a>'
    if intake_enabled:
        title = t['support'] if intake_enabled=='support' else t['intake']
        result += f'<a class="btn" data-intake href="{href({},path="./intake",ui=params["ui"])}">{title}</a>'
    if company_enabled:
        from business_desk import link
        result += link(params['ui'])
    if basis:
        result += f'<a class="btn accent" href="{href(params,panel="selection")}">＋ {t["import"]}</a>'
    platform = 'company' if params['platform']=='company' else ''
    links = ''.join(f'<a href="{href({},ui=params["ui"],status="approved",follow=k,platform=platform)}">'
                    f'{t[k]} <b>{v}</b></a>' for k,v in info['follow_counts'].items())
    links += f'<a href="{href({},ui=params["ui"],due="yes",platform=platform)}">{t["due"]} <b>{info.get("due",0)}</b></a>'
    return result + f'</nav><nav class="tabs">{t["follow"]} {links}</nav></div>'


def filters(t, params):
    ui = params['ui']
    active = any(params[k] != NUMERIC.get(k, '') for k in MORE)
    order = choice(t, 'order', tuple(core.SORTS), params['order'])
    simple = ''.join(field(t,k,params[k]) for k in MAIN)
    expanded = ''
    for k in MORE:
        hint = {'since':'2026-05-14T00:00:00Z','until':'2026-05-15T00:00:00Z'}.get(k)
        expanded += f'<label>{t[k]}{field(t,k,params[k],hint)}</label>'
    return f"""<form class="search" action="./" method="get">
    {hidden("ui",ui)}{hidden("status",params['status'])}
    <div class="primary">{simple}{order}<button>{t['search']}</button>
    <a href="{href({},ui=ui)}">{t['clear']}</a></div>
    <div class="follow-filters"><label class="assessment-filter">{t["assessment"]}
    {choice(t,"assessment",core.ASSESSMENT_FILTERS,params["assessment"])}</label>
    <label class="assessment-filter"><input type="checkbox" name="due" value="yes"{' checked' if params.get('due') else ''}> {t['due']}</label>
    <label class="assessment-filter">{t["follow"]}
    {choice(t,"follow",("",*core.FOLLOW),params["follow"])}</label>
    <label class="assessment-filter"><input type="checkbox" name="updated" value="yes"{' checked' if params.get('updated') else ''}> {t['updated']}</label>
    <label class="assessment-filter"><input type="checkbox" name="possible_refusal" value="yes"{' checked' if params.get('possible_refusal') else ''}> {t['possible_refusal']}</label></div>
    <details{' open' if active else ''}><summary>{t['more']}</summary>
    <div class="advanced">{expanded}</div></details></form>"""


def tags(words, limit=None):
    display = words[:limit]
    more = len(words) - len(display)
    return ''.join(f'<span class="tag" dir="auto">{h(w)}</span>' for w in display) + (
        f'<small>+{more}</small>' if more else '')


def time_cell(value):
    if not value:
        return '—'
    day, _, tm = value.partition('T')
    return f'<time datetime="{h(value)}">{h(day)}<small>{h(tm[:5])}</small></time>'


def suggestion(t, item, *, detail=False):
    advice = item.get('assessment')
    if not advice:
        return f'<small>{t["none"]}</small>'
    when = f' · {h(advice["at"])}' if detail else ''
    return (f'<small class="advice">{t["unverified"]}{when}<br>'
            f'<b>{t[advice["category"]]}</b> · <bdi>{h(advice["reason"])}</bdi></small>')


def outcome(t,item):
    entry = item.get('follow')
    if not entry:
        return ''
    return f'<small><b>{t[entry["status"]]}</b> <bdi>{h(entry.get("next_contact",""))} {h(entry["note"])}</bdi></small>'


def follow_form(t,items,fields,*,single=False):
    entries = ''
    for item in items:
        value = f'{item["id"]}:{item["follow"]["version"]}'
        if single:
            entries = hidden('ids',value)
        else:
            entries += (f'<label><input type="checkbox" name="ids" value="{value}">'
                        f'<span>#{item["id"]} · {h(item.get("source_id",""))}'
                        f' · {h(item["excerpt"][:60])}{outcome(t,item)}</span></label>')
    status = items[0]['follow']['status'] if single else ''
    options = choice(t,'status',core.FOLLOW,status)
    if not single:
        options = options.replace('><option',' required><option value="">—</option><option',1)
    return f"""<form class="outcome" method="post" action="./follow">{fields}
        <h2>{t["follow"]}</h2>{entries}{options}
        <label>{t["follow_note"]}<input name="note" maxlength="240"></label>
        <label><input type="checkbox" name="clear_note" value="yes">{t["clear_note"]}</label>
        <label>{t["next_contact"]}<input name="day" type="date"></label>
        {choice(dict(t,all=t["keep_date"]),"shortcut",("","tomorrow","three_days","monday","clear_date"),"")}
        <button>{t["save_follow"]}</button></form>"""


def customer(t,item,ui):
    lines = []
    if item.get('possible_refusal'):
        lines.append('<strong class="caution">'+t['possible_refusal']+'</strong>')
    if item.get('updated_after_review'):
        lines.append(t['updated'])
    if (item.get('assessment') or {}).get('before_update'):
        lines.append(t['old_advice'])
    if 'refusal_source' in item:
        lines.append(t['refusal_other']+' · '+h(item['refusal_source']['source'])+
                     ' #'+str(item['refusal_source']['sheet_row']))
    if 'refusal_lead' in item:
        ident = item['refusal_lead']
        lines.append(t['refusal_origin'].format(n=ident) if ident else t['refusal_other'])
    if item.get('possible_customer'):
        lines.append(t['possible_customer'])
    if 'customer_count' in item:
        lines.append(t['customer_group'].format(n=item['customer_count']))
    for peer in item.get('related',[]):
        target = href({},ui=ui,id=peer['id'])
        state = t[peer['status']]
        if peer.get('follow'):
            state += ' · '+t[peer['follow']]
        lines.append(f'<a href="{target}">#{peer["id"]} · {state}</a>')
    return ''.join(f'<small class="customer">{line}</small>' for line in lines)


def table(t, params, result, writable):
    company = params.get('platform')=='company'
    if company:
        from business_labels import get
        ui = params.get('ui','zh')
        t = dict(t,score=get(ui,'match_score'))
    head = ''.join(f'<th scope="col">{t[k]}</th>' for k in COLUMNS)
    rows = []
    for item in result['items']:
        i = item['id']
        check = f'<input type="checkbox" name="ids" value="{i}" aria-label="{t["id"]} {i}">' if writable else ''
        terms = list(dict.fromkeys(t['own_ad'] if k=='own_ad' else w for k,words in item['matches'].items() for w in words))
        signals = tags(terms,2)
        if item['matches'].get('promotion'):
            signals = f'<small>{t["promotion"]}</small>'+tags(item['matches']['promotion'],2)
        source = h(item['platform'])+customer(t,item,params.get('ui','zh'))
        if item.get('source_id'):
            ref = item['source_id']
            if ref.startswith('ad-') and len(ref)==27:
                source += f'<small><bdi title="{h(ref)}">{h(ref[:7])}…{h(ref[-4:])}</bdi></small>'
            else:
                source += '<small><bdi>'+h(ref)+'</bdi></small>'
        if item.get('campaign'):
            source += f'<small>{t["campaign"]} · <bdi>{h(item["campaign"])}</bdi></small>'
        excerpt = h(item['excerpt'])
        if item.get('no_message'):
            excerpt = (f'<b>{t["staff_note"]}</b> · '+h(item['staff_note'])
                       if item.get('staff_note') else t['no_message'])
        if item['platform']==core.IG_INTERACTION:
            source+='<br>'+h(t['ig_notice'])
        state = item['status']
        if company:
            source = h(get(ui,'company'))
            score = item.get('match_score')
            score_cell = (h(get(ui,'unscored')) if score is None else
                          f'<b class="score{" high" if score>=80 else ""}">{score}</b>')
        else:
            score = item['score']
            score_cell = f'<b class="score{" high" if score>=80 else ""}">{score}</b>'
        values = [
            f'<label>{check}{i}</label>', source,
            '<div dir="auto">'+excerpt+'</div>'+suggestion(t,item), signals,
            score_cell,
            h(item.get('heat','—')), h(item.get('region','—')), time_cell(item.get('published')),
            f'<span class="state {state}">{t[state]}</span>'+outcome(t,item),
            f'<a href="{href(params,id=i)}">{t["view"]}</a>',
        ]
        cells = ''.join(f'<td class="c-{k}" data-label="{t[k]}">{v}</td>' for k,v in zip(COLUMNS,values))
        rows.append('<tr>'+cells+'</tr>')
    if not rows:
        rows.append(f'<tr><td colspan="{len(COLUMNS)}" class="empty">{t["no_rows"]}</td></tr>')
    return f'<article><table><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></article>'


def review_controls(t, current):
    before = choice(t, 'expected', core.REVIEW_FROM, current)
    target = 'approved' if current == 'pending' else 'pending'
    after = choice(t, 'status', core.STATES, target if current else None)
    return f"""<div class="review">
    <label>{t["expected"]} {before}</label><label>{t["change"]} {after}</label>
    {field(t,"note")}<button>{t["review"]}</button></div>"""


def pager(t, params, result):
    offset, limit, total = params['offset'], params['limit'], result['total']
    rows = len(result['items'])
    span = f'{offset+1}–{offset+rows} / {total}' if rows else '—'
    items = [f'<span>{span}</span>']
    if rows and 'next_after_id' in result:
        target = href(params, after_id=result['next_after_id'])
        items.append(f'<a href="{target}">{t["newer"]}</a>')
    for step, label in [(-1,'previous'),(1,'next')]:
        pos = max(0,offset + step*limit)
        if pos != offset and (step < 0 or pos < total):
            items.append(f'<a href="{href(params,offset=pos)}">{t[label]}</a>')
    return '<nav class="pager">' + ''.join(items) + '</nav>'


def kv(name, content):
    return f'<div><dt>{name}</dt><dd>{content}</dd></div>'


def rules_panel(t, cfg):
    body = kv(t['business'],h(cfg['business']))
    regions = tags(cfg['regions']) or t['all']
    if cfg.get('include_unknown_region'):
        regions += ' · ' + h(t['unknown_included'])
    body += kv(t['region'],regions)
    for key in ('topics','intent','intent_ignore','buyer','promotion','promotion_prefix','inquiry','offer','qualified','triggers','exclude','block','alias_block'):
        if key in cfg:
            body += kv(t[key], tags(cfg[key]) or t['unset'])
    return f'<h2>{t["rules"]}</h2><dl>{body}</dl>'


def selection_panel(t, cfg, csrf, basis, demo):
    values = {}
    if demo:
        values = dict(platform='sample', url='https://example.invalid/demo',
                      text='AI 搜索服务求报价' if cfg['business']=='geo' else '海运怎么收费')
    inputs = ''.join(f'<label>{t[k]}{field(t,k,values.get(k,""),required=k in ("url","platform"))}</label>'
                     for k in ('platform','url','region','language','author_ref'))
    reason = t['synthetic'] if demo else h(basis)
    return f"""<h2>{t['permitted']}</h2><p>{reason} · {t['paste']}</p>
    <form method="post" action="./select" class="selection">{csrf}{inputs}
    <label>{t['text']}<textarea name="text" required maxlength="4000" rows="5">{h(values.get('text',''))}</textarea></label>
    <label class="permission"><input required type="checkbox" name="allowed" value="yes">{t['confirm']}</label>
    <button>{t['save']}</button></form>
    <details><summary>{t['selection_json']}</summary>
    <form method="post" action="./selection-json" class="selection">{csrf}
    <label>{t['json_help']}<textarea name="payload" required maxlength="16000" rows="6"
      autocomplete="off" spellcheck="false"></textarea></label>
    <label class="permission"><input required type="checkbox" name="allowed" value="yes">{t['confirm']}</label>
    <button>{t['save']}</button></form></details>"""


def browser_panel(t, db, task, params, csrf, allow_stop, demo):
    runs = handoff.panel(db, task)
    manual = selection.log(db, task)[:10]
    refresh = href(params, panel='browser')
    body = (f'<h2>{t["browser"]}</h2><p>{t["browser_help"]}</p>'
            f'<a class="btn" href="{refresh}">{t["search"]}</a>')
    if demo and demo.get('engine') and any(run['state'] in handoff.ACTIVE for run in runs):
        body += f'<blockquote>{t[demo["engine"]]} · {t["stop_exercise"]}</blockquote>'
    body += f'<h3>{t["run_list"]}</h3>'
    if not runs:
        body += f'<p>{t["no_reads"]}</p>'
    for run in runs:
        state = run['state']
        progress = t['run_progress'].format(n=run['processed'], m=run['total'])
        events = ''.join(f'<li><b>{h(e["event"])}</b> · #{h(e["slot"])}<small>{h(e["at"])}</small></li>'
                         for e in run['events'])
        until = run['ticket_expires'] or run['expires']
        body += f"""<section class="grant"><span class="tag">{t['stage_'+state]}</span> {progress}
        <strong>{h(run['permission_ref'])} · {h(run['basis'])}</strong>
        <small><code>{h(run['run'])}</code> {h(run['reason'])}</small>
        <small>{t['valid_time']} {h(until)}</small>"""
        if allow_stop and state in handoff.ACTIVE:
            body += (f'<form method="post" action="./browser-stop">{csrf}{hidden("run",run["run"])}'
                     f'<button>{t["stop_grant"]}</button></form>')
        body += (f'<details><summary>{t["recent_events"]}</summary>'
                 f'<ol class="channels">{events}</ol></details></section>')
    body += f'<h3>{t["selection_list"]}</h3>'
    if not manual:
        return body + f'<p>{t["no_reads"]}</p>'
    lines = ''.join(f'<li><b>{h(m["outcome"])}</b> · #{h(m["id"])}'
                    f'<small>{h(m["received"])}</small></li>' for m in manual)
    return body + f'<ul class="channels">{lines}</ul>'


def evidence_panel(t, item, *, company_summary=None):
    record, reasons = item['evidence'], item['reasons']
    why = reasons['points']
    body = f'<h2>{t["evidence"]} #{item["id"]}</h2><blockquote dir="auto">{h(record["text"])}</blockquote>'
    if record.get('no_message'):
        body += '<b>'+t['no_message']+'</b>'
    if record.get('campaign'):
        body += '<p>'+t['campaign']+' · '+h(record['campaign'])+'</p>'
    if record.get('staff_note'):
        body += '<p>'+t['staff_note']+' · '+h(record['staff_note'])+'</p>'
    body += suggestion(t,item,detail=True)+outcome(t,item)
    if record['platform']==core.IG_INTERACTION:
        body+='<p>'+h(t['ig_notice'])+'</p>'
    if record.get('context'):
        label = t['context_truncated' if record.get('context_truncated') else 'context']
        body += f'<small>{label}</small><p dir="auto">{h(record["context"])}</p>'
    if company_summary is not None:
        body += company_summary
    else:
        body += '<section class="points"><b>'+t['points'].format(n=item['score'])+'</b>'
        if 'own_ad' in why:
            body += f'<div>{t["own_ad"]} +{why["own_ad"]}</div>'
            if reasons['exclude']:
                body += t['exclude']+tags(reasons['exclude'])
        for field_name, label in [('topics','body'),('context','context'),('intent','demand')]:
            body += f'<div><span>{t[label]} +{why[field_name]}</span>{tags(reasons[field_name])}</div>'
        for key in ('buyer','promotion'):
            if key in why:
                body += f'<div><span>{t[key]} {why[key]:+d}</span>{tags(reasons[key])}</div>'
        if 'promotion' in why:
            if reasons.get('buyer'):
                body += f'<small>{t["mixed_signals"]}</small>'
            elif why['intent'] and (why['topics'] or why['context']) and item['score']==50:
                body += f'<small>{t["inquiry_floor"]}</small>'
        body += '</section>'
    body += '<dl>'
    if reasons.get('intent_ignore'):
        body += kv(t['intent_ignore'],tags(reasons['intent_ignore']))
    body += kv(t['origin'], h(item['origin'])+' · '+h(record['platform']))
    if record.get('source_id'):
        ref = h(record['source_id'])
        body += kv(t['id'], f'<input aria-label="{t["id"]}" readonly value="{ref}">' if ref.startswith('ad-') else ref)
    if 'support' in item:
        body += kv(t['revision'], h(item['support']['revision']))
        body += kv(t['customer_turns'], h(', '.join(map(str,item['support']['customer_turns']))))
    for key in ('url','published','region','language'):
        if record.get(key):
            body += kv(t[key], h(record[key]))
    if 'basis' in item:
        body += kv(t['basis'],h(item['basis']))
    body += kv(t['observed'],h(item['observed'])) + '</dl>'
    if item['history']:
        body += f'<h3>{t["history"]}</h3>'
        for entry in item['history']:
            note = ' · ' + h(entry['note']) if entry.get('note') else ''
            body += (f'<p>{t[entry["previous"]]} → {t[entry["current"]]}{note}'
                     f'<small>{h(entry["at"])}</small></p>')
    raw = h(json.dumps(item,indent=2,ensure_ascii=False,sort_keys=True))
    return body + f'<details><summary>{t["raw"]}</summary><pre>{raw}</pre></details>'


EXPORT_OPTIONS = {'include_context':'context','include_notes':'note'}


def export_options(fields):
    core.require(all(fields[key]=='yes' for key in EXPORT_OPTIONS if key in fields))
    return {key:True for key in EXPORT_OPTIONS if key in fields}


def batch_download(t,csrf,row,company=False):
    return f"""<form method="post" action="./batch" class="points">{csrf}
        {hidden('batch',row['batch'])}{hidden('platform','company') if company else ''}<p>{t['batch_count'].format(**row)}</p>
        <small>{h(row.get('at',''))}</small>
        <nav><button name="format" value="json">↓ JSON</button>
        <button name="format" value="csv">↓ CSV</button></nav></form>"""


def batch_receipt(ui,token,report,company=False):
    t = labels(ui)
    from business_labels import get
    title = get(ui,'company_batches') if company else t['batches']
    content = f'<h1>{title}</h1><p>{t["batch_scope"]}</p>'
    if report:
        content += batch_download(t,hidden('csrf',token)+hidden('ui',ui),report,company)
        if report['remaining']:
            content += f'<p>{t["remaining"].format(n=report["remaining"])}</p>'
    else:
        content += f'<p>{t["no_new"]}</p>'
    link = href({},ui=ui,panel='batches',platform='company' if company else '')
    return page(ui,title,f'<main class="receipt">{content}<a class="btn" href="{link}">{title}</a></main>')


def batch_panel(t,db,task,csrf,q,writable,ui):
    before = int(q['before']) if 'before' in q else None
    from business_labels import get
    company = q.get('platform')=='company'
    rows = exports.batches(db,task,before=before,company=company)
    title = get(ui,'company_batches') if company else t['batches']
    html = f'<h2>{title}</h2><p>{t["batch_scope"]}</p>'
    if writable:
        scope = hidden('platform','company') if company else ''
        html += f'<form method="post" action="./new">{csrf}{scope}<button>{t["new_batch"]}</button></form>'
    for row in rows:
        html += batch_download(t,csrf,row,company)
    if len(rows)==20:
        target = href({},ui=ui,panel='batches',before=rows[-1]['batch'],platform=q.get('platform',''))
        html += f'<a class="btn" href="{target}">{t["older"]}</a>'
    return html


def export_panel(t, db, task, params, csrf, q):
    selected = {key:params[key] for key in exports.FILTERS if params.get(key)}
    from business_labels import get
    company = params['platform']=='company'
    title = get(params['ui'],'export_company') if company else t['approved_export']
    body = f'<h2>{title}</h2>'
    if params['assessment'] or params.get('updated') or params.get('possible_refusal'):
        body += f'<p>{t["export_advice"]}</p>'
    try:
        options = export_options(q)
        report = exports.approved(db, task, selected, **options)
    except core.Problem as err:
        if str(err) != 'export_too_large':
            raise
        return body + f'<p>{t["export_large"]}</p>'
    if not report['total']:
        return body + f'<p>{t["no_rows"]}</p>'
    extras = ''.join(hidden(key,'yes') for key in options)
    controls = ''.join(f'<label><input type="checkbox" name="{key}" value="yes"'
                       f'{" checked" if key in options else ""}> {t[label]}</label>'
                       for key,label in EXPORT_OPTIONS.items())
    scope_fields = ''.join(hidden(k,v) for k,v in params.items() if v!='')
    body += (f'<form method="get" action="./">{scope_fields}{hidden("panel","approved_export")}'
             f'{controls}<button>{t["search"]}</button></form>')
    count = t['export_count'].format(n=report['total'])
    scope = kv(t['status'], t['approved'])
    scope += ''.join(kv(t[key], h(value)) for key,value in selected.items())
    return body + f"""<section class="points"><b>{count}</b><dl>{scope}</dl></section>
    <p>{t['export_scope']}</p><p>{t['export_privacy']}</p>
    <form method="post" action="./approved">{csrf}{extras}
    {hidden('filters',core.dumps(selected))}{hidden('expected',report['items_sha256'])}
    <nav><button class="accent" name="format" value="json">↓ JSON</button>
    <button name="format" value="csv">↓ CSV</button></nav></form>
    <small>SHA-256 · {report['items_sha256']}</small>"""


def summary_dates(q):
    start,end = q.get('start',''),q.get('end','')
    span = q.get('span','')
    core.require(span in ('','7','30','all'),'invalid_range')
    if span:
        today = date.today()
        start,end = ('','') if span=='all' else ((today-timedelta(days=int(span)-1)).isoformat(),today.isoformat())

    def boundary(value,after):
        if not value:
            return '',''
        if 'T' in value:  # Old links already specify an exact, exclusive end.
            core.instant(value)
            return value,''
        try:
            day = date.fromisoformat(value)
            core.require(day.isoformat()==value,'invalid_time')
            midnight = datetime.combine(day+timedelta(days=after),datetime.min.time()).astimezone()
            return midnight.isoformat(),value
        except (ValueError,OverflowError,OSError):
            raise core.Problem('invalid_time') from None

    since,left = boundary(start,0)
    until,right = boundary(end,1)
    return since,until,left,right


def summary_panel(t,db,task,q,ui):
    group = q.get('group_by','campaign')
    since,until,start,end = summary_dates(q)
    skip = int(q.get('skip','0'))
    result = performance.summary(db,task,group_by=group,since=since,until=until,offset=skip,limit=20)
    zone = datetime.now().astimezone().isoformat()[-6:]
    bounds = f'<small>[{h(since) or "…"}, {h(until) or "…"})</small>' if since or until else ''
    form = f"""<h2>{t['summary']}</h2><p>{t['scope_help']}</p>
      <form class="outcome" method="get" action="./">{hidden('ui',ui)}{hidden('panel','summary')}
      <label>{t['group_by']}{choice(t,'group_by',('source','campaign'),group)}</label>
      <p>{t['local_dates']} (UTC{zone})</p>
      <label>{t['first_day']}<input type="date" name="start" value="{start}"></label>
      <label>{t['last_day']}<input type="date" name="end" value="{end}"></label>
      <button>{t['view_summary']}</button><nav class="ranges">
      <button name="span" value="7" formnovalidate>{t['recent_days'].format(n=7)}</button>
      <button name="span" value="30" formnovalidate>{t['recent_days'].format(n=30)}</button>
      <button name="span" value="all" formnovalidate>{t['all']}</button></nav>{bounds}</form>"""
    body = form+f'<h3>{t["leads"]} · {result["total"]}</h3>'
    for row in result['items']:
        title = h(row['source'])
        if group=='campaign':
            title += ' · '+(t['missing_campaign'] if row['missing_campaign'] else h(row['campaign']))
        counts = ' · '.join(f'{t[k]} {row[k]}' for k in performance.COUNTS if k!='own_ad')
        body += f'<section class="points"><h3>{title}</h3><p>{counts}</p>'
        for key,numerator,base in [('approval','approved','reviewed'),('win','won','leads')]:
            rate = row[key+'_rate']
            value = t['not_reviewed'] if rate is None else f'{rate:.1%} ({row[numerator]}/{row[base]})'
            body += f'<div><b>{t[key+"_rate"]} · {value}</b>'
            if row[key+'_small_sample']:
                body += f'<small>{t["small_sample"]}</small>'
            body += '</div>'
        body += f'<small>{t["own_ad"]} · {row["own_ad"]}</small>'
        body += '</section>'
    for pos,label in ((skip-20,'previous'),(skip+20,'next')):
        if 0<=pos<result['groups']:
            body += f'<a class="btn" href="{href(q,skip=pos)}">{t[label]}</a> '
    return body


def check_query(q, *, page_export=False):
    fields = set(MAIN) | set(MORE) | set(NUMERIC) | {'ui', 'order', 'status', 'assessment','follow','updated','possible_refusal','due'}
    core.require(not page_export or q.get('status')!='unmatched','invalid_filter')
    if not page_export:
        fields.update(('panel', 'id'))
        if q.get('panel')=='summary':
            fields.update(('group_by','start','end','skip','span'))
        if q.get('panel')=='batches':
            fields.add('before')
        if q.get('panel')=='approved_export':
            fields.update(EXPORT_OPTIONS)
    core.require(set(q) <= fields)
    for name in set(NUMERIC) | {'id','before'}:
        if name in q:
            value = q[name]
            if not value and name in NUMERIC:
                continue
            core.require(value.isascii() and value.isdigit() and len(value) <= 19)


def review_return(db, task, raw, ids, expected):
    if raw is None:
        return {}
    args = queue_args(raw)
    page = core.search(db,task,desk_search=True,**args)
    selected = set(ids).intersection(item['id'] for item in page['items'])
    if args['status'] == expected and page['total']-len(selected) <= args['offset']:
        args['offset'] = max(0,args['offset']-args['limit'])
    return args


def queue_args(raw):
    args = core.decode(raw)
    fields = set(MAIN) | set(MORE) | set(NUMERIC) | {'status','order','assessment','follow','updated','possible_refusal','due'}
    core.require(isinstance(args,dict) and set(args)==fields and
                 all(type(v) is (int if k in NUMERIC else str) for k,v in args.items()))
    return args


def page_confirmation(ui,csrf,rows,status,args,token):
    t = labels(ui)
    title = t['review_confirm'].format(state=t[status],n=len(rows))
    def line(row):
        note = row.get('no_message') and row.get('staff_note')
        text = note or row.get('excerpt') or t['no_message']
        prefix = f'<b>{t["staff_note"]}</b> · ' if note else ''
        snippet = h(text[:96]) + ('…' if len(text)>96 else '')
        return (f'<li>#{row["id"]} · <bdi>{h(row.get("source_id",""))}</bdi> · {t[row["status"]]}'
                f'<div dir="auto">{prefix}<bdi>{snippet}</bdi></div></li>')
    lines = ''.join(line(row) for row in rows)
    pending = sum(bool(row.get('possible_refusal')) for row in rows)
    warning = (f'<p class="hold">{t["possible_total"].format(n=pending)} · {t["possible_batch"]}</p>'
               if pending and status=='approved' else '')
    controls = (f'<nav class="decide"><a class="btn" href="{href(args,ui=ui)}">{t["back"]}</a>'
                f'<button>{title}</button></nav>')
    return page(ui,title,f"""<main class="receipt"><h1>{title}</h1>{warning}
        <form method="post" action="./review-confirm">{hidden('csrf',csrf)}{hidden('ui',ui)}
        {hidden('plan',token)}{controls}<ol>{lines}</ol><p>{t['notice']}</p>{controls}</form></main>""")


def fast_form(t,fields,rows,item=None):
    action = 'next' if item else 'page'
    if item:
        fields += hidden('ids',item['id'])+hidden('expected',item['status'])
    choices = ''.join(f'<button name="status" value="{key}">{t[action+"_"+key]}</button>'
                      for key in ('approved','rejected') if any(r['status']!=key for r in rows))
    return f'<form class="fast" method="post" action="./review-{action}">{fields}{choices}</form>'


def delete_preview(ui,csrf,report):
    t = labels(ui)
    holds = report['holds'] + report['erased'] + report.get('contact_stops',0)
    warning = (f'<label class="hold"><input type="checkbox" required name="holds" value="yes">'
               f'{t["lost_holds"].format(n=holds)}</label>') if holds else ''
    return page(ui,t['delete_task'],f"""<main class="receipt">
        <h1>{t['delete_task']} · {h(report['task'])}</h1>
        <p class="points">{t['delete_counts'].format(**report)}</p>
        <form class="outcome" method="post" action="./delete-task">
        {hidden('csrf',csrf)}{hidden('ui',ui)}{hidden('plan_id',report['plan_id'])}
        <label><input type="checkbox" name="confirm" value="yes" required>{t['confirm_task']}</label>
        {warning}<nav><a class="btn" autofocus href="{href({},ui=ui)}">{t['back']}</a>
        <button>{t['delete_task']}</button></nav></form></main>""")


def render(db, task, q, token, basis, writable, demo=None, allow_stop=False, allow_export=False, *,
           guided=None, intake_enabled=False, intake_demo=False, page_export=False, allow_delete=False, undo=None, company_enabled=False):
    # GuidedSample owns an isolated in-memory DB and its own preview transaction.
    with (nullcontext() if guided is not None else core.read_snapshot(db)):
        return _render(db,task,q,token,basis,writable,demo,allow_stop,allow_export,
                       guided,intake_enabled,intake_demo,page_export,allow_delete,undo,company_enabled)


def _render(db,task,q,token,basis,writable,demo,allow_stop,allow_export,
            guided,intake_enabled,intake_demo,page_export,allow_delete,undo,company_enabled):
    ui = q.get('ui','zh')
    t = labels(ui)
    company_queue = q.get('platform')=='company'
    from business_labels import get as company_label
    if company_queue:
        t.update(title=company_label(ui,'company'),score=company_label(ui,'match_score'),
                 minimum=company_label(ui,'minimum_match'))
    info = core.details(db,task,company=company_queue)
    info['due'] = core.search(db,task,due='yes',limit=1,platform='company' if q.get('platform')=='company' else '')['total'] if core.ledger.exists(db,'follow_dates') else 0
    cfg = info['config']
    args = {k:q.get(k,'') for k in (*MAIN,*MORE,'status','assessment','follow','updated','possible_refusal','due') if k not in NUMERIC}
    args.update({k:int(q.get(k,v)) for k,v in NUMERIC.items()})
    args['order'] = q.get('order','priority')
    if args['follow'] or args['due']:
        args['status'] = 'approved'
    result = core.search(db,task,desk_search=not page_export,**args)
    params = dict(args,ui=ui)
    csrf = hidden('csrf',token)+hidden('ui',ui)
    review_fields = csrf + hidden('queue',core.dumps(args)) if writable else ''
    fast = writable and guided is None and result['items'] and not page_export
    fast_fields = review_fields
    if fast:
        fast_fields += hidden('version',queue_review.snapshot(db,task,args,result))
    undo_form = ''
    if undo and writable:
        undo_form = (f'<form class="fast" method="post" action="./review-undo">{csrf}'
                     f'{hidden("undo",undo["token"])}<button>{t["undo"].format(n=len(undo["changes"]))}</button></form>')
    panel = q.get('panel','')
    browser = allow_stop or handoff.has_history(db, task)
    panels = {'summary':'summary','':'evidence', 'rules':'rules', 'selection':'permitted', 'channels':'channels',
              'browser':'browser', 'license':'license'}
    approved = [i for i in result['items'] if 'follow' in i]
    if writable and approved:
        panels['follow'] = 'follow'
    if allow_export:
        panels['batches'] = 'batches'
    can_export = allow_export and params['status'] == 'approved'
    if can_export:
        panels['approved_export'] = 'approved_export'
    core.require(panel in panels and not (panel and 'id' in q))
    content = ''
    if panel == 'summary':
        content = summary_panel(t,db,task,q,ui)
    if panel == 'batches':
        content = batch_panel(t,db,task,csrf,q,writable,ui)
    if panel == 'follow':
        content = follow_form(t,approved,review_fields)
    if panel == 'license':
        content = (f'<h2>{t["license"]} · {notice.SPDX}</h2><p>{t["rights"]}</p>'
                   f'<pre lang="en">{h(notice.terms())}</pre>')
    if panel == 'approved_export':
        content = export_panel(t,db,task,params,csrf,q)
    if panel == 'browser':
        content = browser_panel(t,db,task,params,csrf,allow_stop,demo)
    if panel == 'channels':
        core.require(demo and demo.get('channels'))
        content = channel_panel(t,ui,demo['channels'])
    if panel == 'rules':
        content = rules_panel(t,cfg)
        reminder = rescore.info(db,task)
        if 'rescore_command' in reminder:
            content = (f'<p>{t["old_profile"]}</p><pre>{h(reminder["rescore_command"])}</pre>'
                       +content)
    if panel == 'selection':
        core.require(basis)
        content = selection_panel(t,cfg,csrf,basis,demo)
    if 'id' in q:
        item = core.get(db,task,int(q['id']))
        company_summary = None
        if item['origin']==core.BUSINESS_ORIGIN:
            import business
            import business_target
            from business_desk import _labels
            from business_target_views import explanation
            profile = business.fields(db,task,item['id'])
            match = business_target.match(profile,business_target.show(db,task))
            company_summary = (f'<p>{company_label(ui,"company")}</p>'+explanation(_labels(ui),match)
                               +f'<p>{company_label(ui,"intent_score")} · {item["score"]}</p>')
            if company_enabled:
                target = href({},path='./business',ui=ui,id=item['id'])
                company_summary += f'<a class="btn" href="{target}">{company_label(ui,"sources_company")}</a>'
        content = customer(t,item,ui)+evidence_panel(t,item,company_summary=company_summary)
        if writable and item.get('possible_refusal'):
            import calls
            version = calls.note_version(db,task,item['id'])
            content = f"""<form method="post" action="./note-decision" class="hold">{csrf}
                {hidden("ids",item["id"])}{hidden("version",version)}
                <b>{t["possible_refusal"]}</b><p>{t["possible_detail"]}</p>
                <button name="decision" value="stop">{t["note_stop"]}</button>
                <button name="decision" value="allow">{t["note_allow"]}</button></form>"""+content
        if writable and 'follow' in item:
            content += follow_form(t,[item],review_fields,single=True)
        if writable and guided is not None:
            content += evidence_approval(t,item,review_fields)
        elif fast and any(r['id']==item['id'] for r in result['items']):
            content = fast_form(t,fast_fields,[item],item)+undo_form+content

    page_link = '' if params['status']=='unmatched' else (
        f'''<a href="{href(params,path='./export')}">↓ {t['export']}{' · '+t['body'] if params['query'] else ''}</a>''')
    approved_link = ''
    if can_export and result['total']:
        approved_link = f'<a href="{href(params,panel="approved_export")}">↓ {t["approved_export"]}</a>'
    if allow_export:
        batch_label = company_label(ui,'company_batches') if company_queue else t['batches']
        batch_link = href({},ui=ui,panel='batches',platform=params['platform'] if company_queue else '')
        approved_link += f'<a class="btn" href="{batch_link}">{batch_label}</a>'
    if allow_export and writable and intake_enabled=='form' and not intake_demo and not company_queue:
        target = href({},path='./intake',ui=ui,panel='writeback')
        approved_link += f'<a class="btn" href="{target}#return">{t["return_calls"]}</a>'
        approved_link += f'<a class="btn accent" data-writeback href="{target}">{t["call_sheet"]}</a>'
    if writable and approved:
        approved_link += f'<a class="btn" href="{href(params,panel="follow")}">{t["save_follow"]}</a>'
    approved_link += f'<a class="btn" href="{href({},ui=ui,panel="summary")}">{t["summary"]}</a>'
    banner = sample_label(t,demo,params) if demo else ''
    if guided is not None:
        banner = guided_banner(t,ui,db,info,guided,csrf)
    mode = t['local'] + (' · '+t['read_only'] if not (writable or basis or allow_stop or intake_enabled or allow_delete) else '')
    if intake_demo:
        mode = t['synthetic']
    if allow_stop:
        mode += ' · '+t['stop_mode']
    body = f"""<main{' inert' if content else ''}><header>
    <div class="title">{MARK}<h1 title="{h(notice.PRODUCT)}">RUNE <span>{t["title"]}</span></h1><span class="project">{h(task)}</span>
    <span class="profile">{h(cfg['business'])}</span></div>
    <div class="right"><span class="mode">{mode}</span>{languages(ui,params)}</div></header>
    {banner}<section class="workspace">{toolbar(t,info,params,basis,browser,intake_enabled,company_enabled)}{filters(t,params)}
    <nav class="meta"><b>{t["matches"].format(n=result['total'])}</b>
    {page_link}{approved_link}</nav>"""
    grid = table(t,params,result,writable)
    if writable and result['items']:
        states = {item['status'] for item in result['items']}
        controls = review_controls(t, states.pop() if len(states)==1 else None)
        grid = f'<form method="post" action="./review">{fast_fields}{grid}{controls}</form>'
        if fast:
            grid = fast_form(t,fast_fields,result['items'])+grid
    if undo_form:
        grid = (f'<nav class="fast"><a autofocus href="{href(params)}">{t["back"]}</a>{undo_form}</nav>'+grid)
    license_link = f'<a href="{href(params,panel="license")}">{t["license"]} · {notice.SPDX}</a>'
    if allow_delete:
        license_link += f'<form method="post" action="./delete-task">{csrf}<button>{t["delete_task"]}…</button></form>'
    body += grid + pager(t,params,result) + f'</section><footer>{t["notice"]} {license_link}</footer></main>'
    if content:
        close = href(params)
        body += f"""<a class="shade" href="{close}" aria-hidden="true" tabindex="-1"></a>
        <aside role="dialog" aria-modal="true" aria-label="{t[panels[panel]]}" data-panel="{panel}">
        <a href="{close}" autofocus>← {t["back"]}</a>{content}</aside>"""
    return page(ui,t['title']+' · '+task,body), result


def receipt(ui, result=None, error=None, *, guided=False, queue=None):
    t = labels(ui)
    if guided and result and 'applied_plan' in result:
        skipped = sum(result['filtered'].values())
        title = t['sample_done']
        counts = t['sample_counts'].format(skipped=skipped, **result)
        return page(ui,title,f"""<main class="receipt">{MARK}<h1>{title}</h1>
        <p class="points" data-added="{result['added']}" data-duplicates="{result['duplicates']}"
        data-filtered="{skipped}">{counts}</p>
        <nav><a data-next class="btn accent" autofocus href="{href({},ui=ui)}">{t['sample_next']} →</a></nav>
        <footer>{t['notice']}</footer></main>""")
    if error:
        heading = t[error]
    elif 'run' in result:
        heading = t['stop_result']+' · '+t['stage_'+result['state']]
    elif 'updated' in result:
        heading = t['changed'].format(n=result['updated'])
    else:
        heading = t['receipt']
    data = '<pre>'+h(core.dumps(result))+'</pre>' if result is not None else ''
    next_link = ''
    if result and result.get('status') == 'approved':
        next_link = (f'<a class="btn" href="{href({},ui=ui,status="approved")}">'
                     f'{t["export_back"]}</a>')
        if guided:
            next_link = f'<a class="btn" data-next href="{export_target(ui)}">{t["approved_export"]} →</a>'
    return page(ui,heading,f"""<main class="receipt">{MARK}<h1>{heading}</h1>{data}
        <nav><a class="btn accent" autofocus href="{href(queue or {},ui=ui)}">← {t['back']}</a>{next_link}</nav>
        <footer>{t['notice']}</footer></main>""")
