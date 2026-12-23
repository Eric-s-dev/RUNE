"""Task-scoped, explainable company fit evaluated on a pinned local date."""
from datetime import date

import business
import business_input
import core
import follow
import ledger
from core import require


RULES = ('region','industry','scope','age','status','website')
MAX_TERMS = 20


def _rule(key, rule, weighted):
    require(isinstance(rule,dict),'invalid_company_target')
    payload = {k:v for k,v in rule.items() if k!='weight'} if weighted else rule.copy()
    if weighted:
        weight = rule.get('weight')
        require(type(weight) is int and 1<=weight<=100,'invalid_target_weight')
    if key=='age':
        require(payload and set(payload)<={'min','max'}
                and all(type(x) is int and 0<=x<=300 for x in payload.values())
                and payload.get('min',0)<=payload.get('max',300),'invalid_target_age')
    elif key=='website':
        require(set(payload)=={'value'} and type(payload['value']) is bool,'invalid_target_website')
    else:
        values = payload.get('values')
        require(set(payload)=={'values'} and isinstance(values,list) and 1<=len(values)<=MAX_TERMS,
                'invalid_target_values')
        terms = [core.norm(business_input.text(value,80)) for value in values]
        require(len(terms)==len(set(terms)),'duplicate_target_value')
        payload['values'] = sorted(terms)
    if weighted:
        payload['weight'] = weight
    return payload


def validate(spec):
    require(isinstance(spec,dict) and set(spec)=={'prefer','exclude'},'invalid_company_target')
    require(any(spec.values()),'empty_company_target')
    result = {}
    for kind,rules in spec.items():
        require(isinstance(rules,dict) and set(rules)<=set(RULES),'invalid_company_target')
        result[kind] = {key:_rule(key,rule,kind=='prefer') for key,rule in rules.items()}
    return result


def _explain(key, rule, fields, as_of):
    actual = fields.get('founded' if key=='age' else key)
    if not actual:
        return dict(field=key,state='unknown',reason='missing_field')
    if key=='age':
        start = date.fromisoformat(actual)
        if start>as_of:
            return dict(field=key,state='unknown',reason='future_founding_date')
        actual = as_of.year-start.year-((as_of.month,as_of.day)<(start.month,start.day))
        matched = (('min' not in rule or rule['min']<=actual) and
                   ('max' not in rule or actual<=rule['max']))
    elif key=='website':
        actual = actual!='none'
        matched = actual==rule['value']
    else:
        actual = core.norm(actual)
        values = rule['values']
        hits = ([term for term in values if term in actual] if key in ('industry','scope')
                else [actual] if actual in values else [])
        matched = bool(hits)
    reason = dict(field=key,state='matched' if matched else 'unmet')
    if key in ('age','website'):
        reason['actual'] = actual
    elif matched:
        reason['matched_values'] = hits
    return reason


def evaluate(fields, spec, as_of):
    when = date.fromisoformat(as_of)
    preferences,exclusions = [],[]
    earned = total = 0
    for key in RULES:
        if key in spec['prefer']:
            rule = spec['prefer'][key]
            result = _explain(key,rule,fields,when)
            weight = rule['weight']
            points = weight if result['state']=='matched' else 0
            preferences.append(dict(result,weight=weight,earned_weight=points))
            earned += points
            total += weight
        if key in spec['exclude']:
            exclusions.append(_explain(key,spec['exclude'][key],fields,when))
    excluded = any(row['state']=='matched' for row in exclusions)
    score = (100*earned+total//2)//total if total else 0
    return dict(score=0 if excluded else score,excluded=excluded,preferences=preferences,exclusions=exclusions,
                earned_weight=earned,total_weight=total,as_of=as_of)


def _show(db, task):
    if ledger.exists(db,'business_targets'):
        row = db.execute('SELECT version,as_of,spec FROM business_targets WHERE task=?',(task,)).fetchone()
        if row:
            return dict(version=row[0],as_of=row[1],spec=core.decode(row[2]))
    return None


@core.consistent_read
def show(db, task):
    core.config(db,task)
    return _show(db,task)


def match(fields, current):
    if current is not None:
        return dict(evaluate(fields,current['spec'],current['as_of']),version=current['version'])
    return None


def _impact(db, task, current, candidate):
    result = dict(total=0,up=0,down=0,unchanged=0,newly_scored=0,excluded=0,newly_excluded=0,
                  with_unknown=0,samples=[])
    if not ledger.exists(db,'business_companies'):
        return result
    sql,params = business._available(db,task)
    for ident,raw in db.execute('SELECT c.lead,c.fields'+sql+' ORDER BY c.lead',params):
        fields = core.decode(raw)
        before,after = match(fields,current),match(fields,candidate)
        former = before['score'] if before else 0
        score = after['score']
        result['total'] += 1
        result['newly_scored'] += before is None
        result['up' if score>former else 'down' if score<former else 'unchanged'] += 1
        result['excluded'] += after['excluded']
        result['newly_excluded'] += after['excluded'] and not (before and before['excluded'])
        result['with_unknown'] += any(r['state']=='unknown' for r in after['preferences']+after['exclusions'])
        if len(result['samples'])<12:
            result['samples'].append(dict(id=ident,name=fields['name'],before=former if before else None,**after))
    return result


def change(db, task, spec, *, as_of=None, expected=None, confirm=False):
    spec = validate(spec)
    as_of = date.today().isoformat() if as_of is None else as_of
    require(as_of,'invalid_date')
    follow.validate_date(as_of)
    with business.operation(db,task,expected,confirm):
        current = _show(db,task)
        version = current['version'] if current else 0
        identical = bool(current and current['as_of']==as_of and current['spec']==spec)
        candidate = dict(version=version if identical else version+1,as_of=as_of,spec=spec)
        result = dict(task=task,previous_version=version,**candidate,**_impact(db,task,current,candidate))
        token = business.plan(db,task,['target',result])
        if expected is None:
            return dict(result,plan_id=token,dry_run=True)
        require(token==expected,'plan_changed')
        if not identical:
            db.execute("""CREATE TABLE IF NOT EXISTS business_targets(
                       task TEXT PRIMARY KEY REFERENCES tasks(name),version INTEGER NOT NULL,
                       as_of TEXT NOT NULL,spec TEXT NOT NULL)""")
            db.execute("""INSERT INTO business_targets VALUES(?,?,?,?) ON CONFLICT(task)
                       DO UPDATE SET version=excluded.version,as_of=excluded.as_of,spec=excluded.spec""",
                       (task,candidate['version'],as_of,core.dumps(spec)))
            ledger.log(db,task,'business_target',previous=version,current=candidate['version'],amount=result['total'])
        return dict(result,applied=not identical)
