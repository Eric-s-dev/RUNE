"""Build an empty task profile and try synthetic text without storage."""
import re

import assessment
import core
from core import require

KEYS = ('topics','intent','exclude','intent_ignore','buyer','promotion','promotion_prefix','inquiry','offer','qualified')


FROZEN = KEYS + ('patterns',)


def profile(config):
    return {k:config[k] for k in FROZEN if k in config}


GENERIC = {'咨询','项目','合作','consult','consultation','consulting','inquiry','enquiry','project','projects',
           'cooperation','collaboration','partnership','상담','컨설팅','문의','프로젝트','사업','협력','협업','제휴',
           '服务','公司','业务','产品','service','services','company','business','product','업체','회사','서비스','제품'}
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
    groups.pop('patterns',None)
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


def check_capacity(key,received,defaults=0,existing=0):
    if received>100:
        available = max(0,100-existing)
        raise core.Problem('invalid_terms',field=key,defaults=defaults,existing=existing,
                           available=available,received=received,limit=100,
                           hint=f'{key} allows 100 custom terms. {defaults} defaults are free. {existing} existing '
                                f'custom terms leave room for {available} additional terms.')


def read_terms(key,words,defaults=0,credit=0):
    with core.validating(key,'up to 100 custom non-contact terms excluding defaults, 64 characters each'):
        require(isinstance(words,list),'invalid_terms')
        check_capacity(key,len(words)-credit,defaults)
        return sorted({checked(word,64) for word in words})


def included(profiles,cfg):
    business = cfg['business']
    if business in ('geo','logistics'):
        bundled = core.task_config(profiles,business)
        return {k:set(v) for k,v in profile(bundled).items()}
    return common_terms(profiles) if 'common_overrides' in cfg else {}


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
    free = included(profiles,source) if source else {}
    credits = {k:len(words.intersection(fields.get(k,()))) for k,words in free.items()}
    terms = dict(topics=read_terms('topics',fields.pop('topics',[]),credit=credits.get('topics',0)),intent=[],exclude=[])
    defaults = common_terms(profiles) if common else {}
    removed = overlaps(terms['topics'],defaults)
    for key,skip in removed.items():
        defaults[key].difference_update(skip)
    for key,words in fields.items():
        terms[key] = read_terms(key,words,len(defaults.get(key,())),credits.get(key,0))
    conflicts(terms['topics'],terms['exclude'])
    # Preserve deliberate choices even when a term also occurs in the defaults.
    manual = {k:sorted(v.intersection(terms.get(k,()))) for k,v in common_terms(profiles).items()} if common else {}
    for key,words in defaults.items():
        terms[key] = sorted(words.union(terms.get(key,())))
        credits[key] = len(words)
    if source is None and any(terms.get(k) for k in ('offer','promotion','promotion_prefix')):
        terms['patterns'] = profiles['_common'].get('patterns',[])
    cfg = core.task_config({business:terms},business,discard_unmatched=discard,allow_empty_intent=True,default_counts=credits)
    if common:
        cfg['common_overrides'] = {k:v for k,v in manual.items() if v}
    elif source is not None and 'common_overrides' in source:
        cfg['common_overrides'] = checked_overrides(source)
    return cfg,removed


def checked_overrides(cfg):
    choices = cfg['common_overrides']
    require(isinstance(choices,dict) and choices.keys()<=set(KEYS),'invalid_profile')
    for key,words in choices.items():
        require(isinstance(words,list) and len(words)<=100 and
                all(w in cfg.get(key,()) for w in words),'invalid_profile')
    return choices


def edit(profiles,cfg,edits):
    """Patch frozen terms only. Never fill back previously removed defaults."""
    current = profile(cfg)
    free = included(profiles,cfg)
    overrides = checked_overrides(cfg) if 'common_overrides' in cfg else None
    defaults = common_terms(profiles) if overrides is not None else {}
    manual = {k:set(v) for k,v in (overrides or {}).items()}
    for key,(add,remove) in edits.items():
        with core.validating(key,'distinct additions and existing removals'):
            require(key in KEYS,'invalid_terms')
            original = set(current.get(key,()))
            auto = original & free.get(key,set())
            check_capacity(key,max(len(add),len(remove)),len(auto),len(original)-len(auto))
            additions = {checked(w,64) for w in add}
            deletions = {checked(w,64) for w in remove}
            words = original
            require(not additions & deletions,'conflicting_edits')
            require(deletions<=words,'unknown_term')
            if key in defaults:
                manual[key] = (manual.get(key,set())-deletions) | (additions & defaults[key])
            words = (words-deletions) | additions
            if words or key in ('topics','intent','exclude'):
                current[key] = sorted(words)
            else:
                current.pop(key,None)
    require(current['topics'],'topics_required')
    automatic = {k:words.intersection(current.get(k,()))-manual.get(k,set()) for k,words in defaults.items()}
    for key,skip in overlaps(current['topics'],automatic).items():
        current[key] = sorted(set(current[key])-set(skip))
    credits = {}
    for key,words in current.items():
        builtins = free.get(key,set())
        credits[key] = len(builtins.intersection(words))
        existing = len(set(cfg.get(key,())).intersection(words)-builtins)
        check_capacity(key,len(words)-credits[key],credits[key],existing)
    conflicts(current['topics'],current['exclude'])
    business = cfg['business']
    result = core.task_config({business:current},business,allow_empty_intent=True,default_counts=credits)
    if overrides is not None:
        result['common_overrides'] = {k:sorted(v) for k,v in manual.items() if v}
    return result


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
