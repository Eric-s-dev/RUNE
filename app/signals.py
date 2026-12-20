"""Frozen language rules. Matches explain the decision without copying free text."""
import re

# Customer speech includes reports of somebody else's pitch. A question
# followed by an invitation is a common advertising construction.
_REPORTED = re.compile(
    r'上家说|广告(?:上|里|中|写|说|提|显示)|看到.{0,8}(?:说|写)|你们说|你们写|之前.{0,8}说|'
    r'\b(?:ad|advert|advertisement|website|you|they|post) (?:says?|said|reads?|mentions?|promised|advertised)\b|'
    r'광고에|라고 (?:했|하|써)|라고요|라고 들었')
_INVITE = re.compile(
    r'欢迎|找我们|联系我[们]?|联系我们|马上下单|私信预约|扫码|来电|'
    r'\b(?:contact us|call us|dm us|book now|sign up|join us|get your|we provide)\b|'
    r'문의하세요|신청하세요|예약하세요|상담 ?환영')
_REQUEST = re.compile(
    r'[?]|吗|么[呀呢]?[,。! ]?$|你们|贵司|贵店|请问|请发|请给|想(?:问|要|找|约|预约|咨询|了解|知道|申请)|'
    r'求推荐|帮我|麻烦|有没有|能否|可否|能不能|可不可以|是否|会不会|多少钱|怎么算|几折|怎么收|怎么约|哪天|还有没|'
    r'\b(?:can|could|would|do|will|are|is|does|may) (?:you|i|we|it|there|your|this|that|the)\b|'
    r'\b(?:how much|how do|looking for|interested in|please|i need|we need|i would like|i.d like|wondering)\b|'
    r'나요|까요|인가요|되니|는지|한지|있는지|알려 ?주|부탁|궁금|찾고|찾습니다|구합니다|받고 싶|신청하고 싶|싶어요')
_STRONG = re.compile(
    r'我司|本店|本公司|我们(?:承接|提供|专|做)|专业承接|接单|立减|低至|限时|预约从速|名额有限|'
    r'\b(?:we (?:provide|handle|deliver|speciali[zs]e|help|are)|our (?:team|agency|company)|limited time|special offer)\b|'
    r'전문 ?업체|해 ?드립니다|제공합니다|예약 ?받|이벤트|특가')


def request(body):
    if _REPORTED.search(body):
        return 'reported speech'
    if '?' in body and _INVITE.search(body.rsplit('?',1)[1]):
        return None
    if _REQUEST.search(body) or re.search(r'^(?:is|are) .{1,48} (?:available|included|possible|free)\b',body):
        return 'customer question'
    return None


def soliciting(body,terms,cfg):
    return (len(terms)>1 or _STRONG.search(body) or _INVITE.search(body)
            or any(term in cfg.get('promotion',()) for term in terms))
