"""Local advertising safety checks. Only return the matched instruction."""
import re
import unicodedata

_STOP = re.compile(
    r'(?:拒绝|谢绝|不同意|不希望|不愿意?|不想|不接受|不允许|不要|不必|不用|无需|不得|禁止|停止|请勿|勿|别)'
    r'(?:再|被|给我|给他|给她|给客户|给本人|任何|继续|向我|电话|主动|通过电话|打电话|进行|来){0,5}'
    r'(?:联系|联络|回访|拨打|来电|致电|打扰|骚扰|(?:接[听收]|收到)(?:短信|电话|营销信息)|发(?:送)?(?:消息|信息|短信)|打(?:电话|给我|过来|了|$)(?!折))'
    r'|免?打扰模式|勿扰|免打扰|退订|取消订阅|撤[销回](?:授权|同意)|(?:联系|电话|回访|营销)(?:拒绝|禁止|勿扰)'
    r'|\b(?:(?:do not|don.t|dont|not to|never|no more|stop|no|refuses? to receive|asked to stop) '
    r'(?:ever )?(?:contact(?:ing)?|phon(?:e|ing)|call(?:s|ing)?|text(?:s|ing)?|email(?:s|ing)?|disturb|reach out)'
    r'|(?:doesn.t|does not|don.t|do not) want (?:to be )?(?:contacted|called|calls|contact)'
    r'|remove (?:me|us|them) from (?:your |the )?(?:mailing |call |contact )?list'
    r'|withdrawn? consent|consent withdrawn|unsubscrib(?:e|ed)|opt(?:ed)?[ -]out|dnc)\b'
    r'|(?:전화|연락|문자|메시지|수신|마케팅|광고|상담|동의|구독)(?:을|를|은|는)?'
    r'(?:다시)?(?:하지마|하지말|보내지마|보내지말|금지|사절|거부|거절요청|차단|철회|취소|원(?:하지|치)않|하지않기를)'
    ,re.I)
_EXCEPTION = re.compile(
    r'(?:今天|后来|现在|又|重新).{0,8}(?:主动|问价|同意联系|要求回电)|(?:之前|曾经).{0,8}(?:现在|现已).*同意'
    r'|(?:上午|下午|晚上|周末|暂时|今天|现在|工作时间|\d+点前).{0,3}(?:别|请勿|不要)'
    r'|\b(?:not unsubscribed|opted back in|do not call (?:before|after|until|during|on|at|today))\b'
    r'|(?:오전|오후|야간|주말|오늘).{0,4}(?:전화|연락)|(?:거부|취소)(?:아님|해제|취소)',re.I)


def refusal(note):
    text = ' '.join(unicodedata.normalize('NFKC',note).split())
    text = re.sub(r'(?<=[가-힣一-鿿]) +(?=[가-힣一-鿿])','',text)
    if not _EXCEPTION.search(text):
        match = _STOP.search(text)
        if match:
            return match[0]
    return ''
