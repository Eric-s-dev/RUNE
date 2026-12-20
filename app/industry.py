"""Build an empty task profile and try synthetic text without storage."""
import re

import assessment
import core
from core import require

KEYS = ('topics','intent','exclude','intent_ignore','buyer','promotion','promotion_prefix')


def profile(config):
    return {k:config[k] for k in KEYS if k in config}


GENERIC = {'服务','公司','业务','产品','service','services','company','business','product','업체','회사','서비스','제품'}
SCRIPTS = {'zh':'[一-鿿]', 'en':'[a-z]', 'ko':'[가-힣]'}


def checked(value,limit):
    assessment.validate_reason(value,limit)
    normalized = core.norm(value)
    core.clean(normalized,limit)
    core.check_numbers(normalized)
    return normalized


def configure(profiles, options, source=None):
    """Copy only industry terms, never permissions, scope filters or decisions."""
    business = core.tag(options.get('business'))
    discard = options.get('discard_unmatched',False)
    fields = {k:v for k,v in options.items() if k not in ('business','discard_unmatched')}
    if source is not None:
        require(not fields and source['business']==business,'business_mismatch')
        fields = profile(source)
        common = False
    elif business in ('geo','logistics'):
        require(not fields,'reserved_business')
        return core.task_config(profiles,business,discard_unmatched=discard)
    else:
        common = fields.pop('use_common',True)
        require(type(common) is bool and fields.keys() <= set(KEYS),'invalid_profile')
        require(fields.get('topics'),'topics_required')
    checked(business,40)
    terms = dict(intent=[],exclude=[])
    if common:
        terms.update(profiles['_common'])
        # General quote phrases that only one of the two built-ins uses.
        terms['intent'] = terms['intent'] + ['报价','怎么收费']
    for key,words in fields.items():
        with core.validating(key,'up to 100 non-contact terms including defaults, 64 characters each'):
            require(isinstance(words,list) and len(words)<=100,'invalid_terms')
            values = [checked(word,64) for word in words]
            terms[key] = sorted(set(terms.get(key,[])+values))
            require(len(terms[key])<=100,'invalid_terms')
    return core.task_config({business:terms},business,discard_unmatched=discard,allow_empty_intent=True)


def warnings(cfg):
    topics = cfg['topics']
    missing = [lang for lang,pattern in SCRIPTS.items() if not any(re.search(pattern,t) for t in topics)]
    if missing:
        yield dict(code='missing_languages',languages=missing)
    for term in topics:
        if len(term)<2:
            yield dict(code='short',term=term)
        if term in GENERIC:
            yield dict(code='generic',term=term)
        for key in ('buyer','intent','exclude','promotion'):
            if any(next(core._term_starts(w,term),None) is not None for w in cfg.get(key,())):
                yield dict(code='overlap',term=term,field=key)
    for term in cfg['exclude']:
        if term in cfg['intent'] or term in cfg.get('buyer',()):
            yield dict(code='overlap',term=term,field='exclude')


def preview(cfg,samples):
    core.check_batch(samples)
    items = []
    for n,text in enumerate(samples,1):
        with core.validating('samples','plain synthetic text without contact details'):
            checked(text,4000)
        # Retained scoring also explains what would have been filtered.
        score,why = core.score(dict(text=text),cfg,retained=True)
        status = core.initial_status(why)
        if why['exclude']:
            status = 'excluded'
        elif status=='unmatched' and not cfg.get('keep_unmatched'):
            status = 'off_topic'
        why.pop('points')
        items.append(dict(row=n,status=status,score=score,matches={k:v for k,v in why.items() if v}))
    return dict(plan_id=core.digest(cfg),warnings=list(warnings(cfg)),items=items,exclude=cfg['exclude'])
