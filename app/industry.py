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


HIRING = {'招聘','hiring','채용'}


def common_terms(profiles):
    groups = dict(profiles['_common'])
    groups['intent'] = groups['intent'] + ['报价','怎么收费']
    return {k:set(map(core.norm,v)) for k,v in groups.items()}


def containing(topics,word):
    return next((topic for topic in topics if next(core._term_starts(word,topic),None) is not None),None)


def conflicts(topics,excluded):
    for word in sorted(excluded):
        topic = containing(topics,word)
        if topic:
            raise core.Problem('topic_excluded',field='exclude',topic=topic,exclude=word)


def overlaps(topics,groups):
    removed = {}
    for key,words in groups.items():
        skip = {word for word in words if containing(topics,word)}
        if key=='exclude' and HIRING & skip:
            skip.update(HIRING.intersection(words))
        if skip:
            removed[key] = sorted(skip)
    return removed


def configure(profiles, options, source=None):
    return prepare(profiles, options, source)[0]


def prepare(profiles, options, source=None):
    """Return the effective configuration and trial-only explanations separately."""
    with core.validating('business','lowercase industry code'):
        business = core.tag(options.get('business'))
    discard = options.get('discard_unmatched',False)
    fields = {k:v for k,v in options.items() if k not in ('business','discard_unmatched')}
    if source is not None:
        require(not fields and source['business']==business,'business_mismatch')
        fields = profile(source)
        common = False
    elif business in ('geo','logistics'):
        if fields:
            raise core.Problem('reserved_business',field='business')
        return core.task_config(profiles,business,discard_unmatched=discard),{}
    else:
        common = fields.pop('use_common',True)
        require(type(common) is bool and fields.keys() <= set(KEYS),'invalid_profile')
        if not fields.get('topics'):
            raise core.Problem('topics_required',field='topics')
    with core.validating('business','non-contact code'):
        checked(business,40)
    terms = dict(intent=[],exclude=[])
    for key,words in fields.items():
        with core.validating(key,'up to 100 non-contact terms including defaults, 64 characters each'):
            require(isinstance(words,list) and len(words)<=100,'invalid_terms')
            terms[key] = sorted({checked(word,64) for word in words})
    conflicts(terms['topics'],terms['exclude'])
    defaults = common_terms(profiles) if common else {}
    removed = overlaps(terms['topics'],defaults)
    for key,words in defaults.items():
        terms[key] = sorted(words.difference(removed.get(key,())).union(terms.get(key,())))
        if len(terms[key])>100:
            raise core.Problem('invalid_terms',field=key)
    cfg = core.task_config({business:terms},business,discard_unmatched=discard,allow_empty_intent=True)
    return cfg,removed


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


def preview(cfg,samples,removed=None):
    with core.validating('samples','1 to 500 messages'):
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
    return dict(plan_id=core.digest(cfg),removed_common=removed or {},warnings=list(warnings(cfg)),items=items,exclude=cfg['exclude'])
