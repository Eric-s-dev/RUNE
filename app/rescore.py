"""Explicit, task-scoped profile replacement. No re-import or evidence mutation."""
import hashlib
from pathlib import Path
import portable

import core
import ledger

from industry import configure, edit, profile, KEYS, FROZEN


def info(db,task):
    result = core.details(db,task)
    cfg = result['config']
    business = cfg['business']
    root = Path(__file__).resolve().parents[1]
    bundled = core.decode((root/'profiles.json').read_text(encoding='utf-8'))
    if db.path and business in bundled and profile(cfg)!=profile(core.task_config(bundled,business)):
        result['profile_warning'] = ('Old or custom profile differs from bundled terms. '
                                     'Preview only if intended. Take a snapshot before applying.')
        result['rescore_command'] = portable.command(['python3','-I','-S','-B',str(root/'run.py'),
                                                 '--state',str(Path(db.path).parent),'rescore',task])
    return result


def _revision(db,task):
    # Include even a reverted review, an edit without a score change, and
    # receipts on older stores where individual actions may predate audit.
    revision = hashlib.sha256()
    for table in ('tasks','leads','history','assessments','followups','call_versions','follow_dates','approval_members',
                  'approval_batches','ad_sources','ad_stops','ad_people','ad_changes','ad_minutes','intake_keys','intake_holds','intake_log','support_cases',
                  'business_companies','business_sources','business_refs','business_holds','business_targets',
                  'retention','erased_leads','selections','browser_runs','browser_events','audit_events'):
        if not ledger.exists(db,table):
            continue
        key = 'task'
        if table == 'tasks':
            key = 'name'
        if table in ('history','assessments','followups','call_versions','follow_dates','approval_members'):
            key = 'lead IN (SELECT id FROM leads WHERE task=?)'
        elif table == 'browser_events':
            key = 'run IN (SELECT run FROM browser_runs WHERE task=?)'
        if key in ('task','name'):
            key += '=?'
        for row in db.execute(f'SELECT * FROM {table} WHERE {key} ORDER BY rowid',(task,)):
            revision.update(core.dumps([table,*row]).encode())
    return revision.hexdigest()


def run(db,task,profiles,expected=None,*,from_task=None,edits=None):
    core.require(not db.in_transaction,'transaction_in_progress')
    with db:
        db.execute('BEGIN' if expected is None else 'BEGIN IMMEDIATE')
        cfg = core.config(db,task)
        old = profile(cfg)
        if edits:
            core.require(from_task is None,'conflicting_edits')
            replacement = edit(profiles,cfg,edits)
        elif from_task is not None:
            replacement = configure(profiles,dict(business=cfg['business']),core.config(db,from_task))
        else:
            if isinstance(profiles,dict) and cfg['business'] not in profiles:
                raise core.Problem('custom_profile_required',
                    hint=f'Preview edits with rescore {task} --add-topic WORD or --remove-topic WORD. '
                         'Alternatively use --profiles FILE or --from-task TASK. Review before --apply PLAN_ID.')
            replacement = core.task_config(profiles,cfg['business'])
        new = profile(replacement)
        if old == new:
            core.require(expected is None,'stale_plan')
            return dict(task=task,up_to_date=True,applied=False)
        cfg = {k:v for k,v in cfg.items() if k not in FROZEN}
        cfg.update(new)
        cfg.pop('common_overrides',None)
        if 'common_overrides' in replacement:
            cfg['common_overrides'] = replacement['common_overrides']
        core.check_intake_links(db,task)
        changes = {}
        for key in FROZEN:
            a,b = set(old.get(key,())),set(new.get(key,()))
            if a != b or (key in old)!=(key in new):
                changes[key] = dict(added=sorted(b-a),removed=sorted(a-b))
        result = dict(task=task,old_sha256=core.digest(old),new_sha256=core.digest(new),
                      changes=changes,up=0,down=0,to_pending=0,to_unmatched=0,
                      sample_ids=[],excluded_ids=[],truncated_context_ids=[],applied=False,
                      warning='Previously filtered inputs were never stored and cannot be recovered. '
                              'Excluded IDs stay available for manual review. Take a snapshot before applying.')
        scope,params = ledger.visible(db,task)
        rows = db.execute("""SELECT id,status,score,reasons,evidence FROM leads
                             WHERE task=? AND status!='withheld'"""+scope+core.company_scope()+' ORDER BY id',[task]+params)
        updates = []
        for ident,status,score,reasons,raw in rows:
            evidence = core.decode(raw)
            known = ()
            if evidence.get('context_truncated'):
                # The original score used all customer turns. Carry forward
                # verified topic hits that still belong to the new profile.
                result['truncated_context_ids'].append(ident)
                known = core.decode(reasons)['context']
            points,why = core.score(evidence,cfg,retained=True,known_context=known)
            if why['exclude'] or why.get('context_exclude'):
                result['excluded_ids'].append(ident)
            state = core.initial_status(why) if status in ('pending','unmatched') else status
            result['up'] += points>score
            result['down'] += points<score
            if state!=status:
                result['to_'+state] += 1
            encoded = core.dumps(why)
            if (points,encoded,state)!=(score,reasons,status) and len(result['sample_ids'])<20:
                result['sample_ids'].append(ident)
            updates.append((points,encoded,state,ident))
        if result['truncated_context_ids']:
            result['warning'] += ' New terms cannot be checked against discarded ticket context.'
        result.update(total=len(updates),excluded=len(result['excluded_ids']))
        inputs = ['rescore',db.store_id,_revision(db,task),result,updates]
        if 'common_overrides' in cfg:
            inputs.append(cfg['common_overrides'])
        plan = core.digest(inputs)
        result['plan_id'] = plan
        if expected is not None:
            core.require(expected==plan,'stale_plan')
            db.executemany('UPDATE leads SET score=?,reasons=?,status=? WHERE id=?',updates)
            db.execute('UPDATE tasks SET config=? WHERE name=?',(core.dumps(cfg),task))
            ledger.log(db,task,'rescore',previous=result['old_sha256'],current=result['new_sha256'],
                       amount=len(updates),receipt=plan)
            result['applied'] = True
        db.check_store()
    return result
