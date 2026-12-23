"""Local editor, impact preview and company match explanations."""
from datetime import date
import re

import business_target as target
import core
import views
from views import h, hidden, href


SAMPLE = {
    'prefer': {
        'region': {'values':['Busan','Seoul'],'weight':35},
        'industry': {'values':['Ceramics'],'weight':25},
        'scope': {'values':['equipment'],'weight':15},
        'age': {'min':3,'max':15,'weight':15},
        'status': {'values':['Active'],'weight':5},
        'website': {'value':True,'weight':5},
    },
    'exclude': {'status':{'values':['Closed']}},
}


def _name(t, field):
    return t['operating_status' if field=='status' else field]


def _control(t, name, rule, key):
    if key=='age':
        return ''.join(f'<label>{t[edge+"_age"]}<input type="number" min="0" max="300" '
                       f'name="{name}_{edge}" value="{h(rule.get(edge,""))}"></label>' for edge in ('min','max'))
    if key=='website':
        current = '' if 'value' not in rule else 'yes' if rule['value'] else 'no'
        options = {'':'no_rule','yes':'has_site','no':'no_site'}
        return (f'<select name="{name}">'+''.join(
            f'<option value="{key}"{" selected" if key==current else ""}>{t[label]}</option>'
            for key,label in options.items())+'</select>')
    values = h('\n'.join(rule.get('values',[])))
    return f'<textarea name="{name}" rows="2" maxlength="1620">{values}</textarea>'


def edit(t, ui, csrf, current, sample=False):
    spec = SAMPLE if sample else current['spec'] if current else {'prefer':{},'exclude':{}}
    version = (f'<p>{t["target_version"]} {current["version"]} · {t["asof"]} {h(current["as_of"])}</p>'
               if current else f'<p>{t["target_none"]}</p>')
    rows = []
    for key in target.RULES:
        pref = spec['prefer'].get(key,{})
        exclude = spec['exclude'].get(key,{})
        rows.append(f'''<fieldset class="target-rule"><legend>{_name(t,key)}</legend>
          <div class="target-conditions"><div><b>{t['prefer']}</b>{_control(t,'prefer_'+key,pref,key)}
          <label>{t['weight']}<input type="number" name="weight_{key}" min="1" max="100"
          value="{pref.get('weight',1)}"></label></div>
          <div><b>{t['exclusions']}</b>{_control(t,'exclude_'+key,exclude,key)}</div></div></fieldset>''')
    sample_link = href({},path='./business',ui=ui,panel='target',sample='yes')
    return f'''<section class="panel"><h2>{t["target"]}</h2>{version}<p>{t["target_help"]}</p>
        <a class="btn" href="{sample_link}">{t["target_sample"]}</a>
        <form action="./business-target-preview" method="post">{csrf}
        <label>{t['asof']}<input type="date" name="asof" value="{date.today().isoformat()}" required></label>
        {''.join(rows)}<button class="accent">{t["preview"]}</button></form></section>'''


def _number(raw, code):
    core.require(re.fullmatch('[0-9]{1,3}',raw),code)
    return int(raw)


def parse(fields):
    remaining = fields.copy()
    day = remaining.pop('asof',None)
    core.require(day,'invalid_date')
    spec = {'prefer':{},'exclude':{}}
    for mode in spec:
        for key in target.RULES:
            field = mode+'_'+key
            if key=='age':
                edges = [(edge,remaining.pop(field+'_'+edge,'')) for edge in ('min','max')]
                rule = {edge:_number(value,'invalid_target_age') for edge,value in edges if value}
            elif key=='website':
                raw = remaining.pop(field,'')
                core.require(raw in ('','yes','no'),'invalid_target_website')
                rule = {'value':raw=='yes'} if raw else {}
            else:
                values = [line.strip() for line in remaining.pop(field,'').splitlines() if line.strip()]
                rule = {'values':values} if values else {}
            if mode=='prefer':
                weight = remaining.pop('weight_'+key,'1')
                if rule:
                    rule['weight'] = _number(weight,'invalid_target_weight')
            if rule:
                spec[mode][key] = rule
    core.require(not remaining,'invalid_company_target')
    return spec,day


def _explanations(t, rows):
    items = ''
    for row in rows:
        explanation = [t[row['state']]]
        if row.get('reason'):
            explanation.append(t[row['reason']])
        if row.get('matched_values'):
            explanation.extend(row['matched_values'])
        if 'actual' in row:
            actual = row['actual']
            explanation.append(t['has_site' if actual else 'no_site'] if row['field']=='website' else str(actual))
        if 'weight' in row:
            explanation.append(f'{t["weight"]} {row["earned_weight"]} / {row["weight"]}')
        items += views.kv(_name(t,row['field']),h(' · '.join(explanation)))
    return '<dl>'+items+'</dl>' if items else ''


def explanation(t, match):
    if match is None:
        return f'<p>{t["target_none"]}</p>'
    excluded = f'<b>{t["excluded"]}</b>' if match['excluded'] else ''
    exclusions = (f'<h4>{t["exclusions"]}</h4>'+_explanations(t,match['exclusions'])
                  if match['exclusions'] else '')
    return (f'<h3>{t["match_score"]} · {match["score"]} / 100</h3>{excluded}'
            f'<p>{t["asof"]} {h(match["as_of"])} · {t["target_version"]} {match["version"]}</p>'
            +_explanations(t,match['preferences'])+exclusions)


def impact(t, csrf, report):
    changes = ' · '.join(f'{t[label]} {report[key]}' for label,key in (
        ('affected','total'),('newly_scored','newly_scored'),('up','up'),('down','down'),
        ('unchanged','unchanged'),('excluded','excluded'),('newly_excluded','newly_excluded'),('with_unknown','with_unknown')))
    samples = ''.join(
        f'<details><summary>{h(sample["name"])} #{sample["id"]} · '
        f'{sample["before"] if sample["before"] is not None else "—"} → {sample["score"]}</summary>'
        f'{explanation(t,sample)}</details>' for sample in report['samples'])
    if report.get('plan_id'):
        status = t['target_impact']
        form = f'''<form method="post" action="./business-target-apply">{csrf}{hidden('plan',report['plan_id'])}
          <label class="permission"><input type="checkbox" required name="confirm" value="yes">
          {t["target_confirm"]}</label><button class="accent">{t["commit"]}</button></form>'''
    else:
        status = t['target_saved' if report['applied'] else 'target_same']
        form = ''
    return (f'<section class="panel"><h2>{status}</h2><p>{t["asof"]} {h(report["as_of"])} · '
            f'{t["target_version"]} {report["previous_version"]} → {report["version"]}</p><p>{changes}</p>'
            + (f'<h3>{t["score_examples"]}</h3>{samples}' if samples else '')+form+'</section>')
