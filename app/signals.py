"""Frozen language rules. Matches explain the decision without copying free text."""
import re

# Customer speech includes reports of somebody else's pitch. A question
# followed by an invitation is a common advertising construction.
_REPORTED = re.compile(
    r'上家说|宣传(?:上|里|写|说)|广告(?:上|里|中|写|说|提|显示)|看到.{0,8}(?:说|写)|广告词|你们说|你们写|之前.{0,8}说|'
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

# Product names and general assistant labels need exposure context.
_PRODUCTS = frozenset("""
chatgpt deepseek gemini claude perplexity copilot grok kimi qwen doubao openai
文心一言 文心大模型 百度ai 腾讯元宝 通义千问 千问 智谱清言 豆包ai 夸克ai 夸克搜索 讯飞星火 纳米搜索 秘塔 百度智能体 元宝ai
豆包 元宝 文心 夸克 谷歌ai 百度智能搜索 腾讯混元 混元大模型 天工ai 商汤日日新
챗gpt 딥시크 챗지피티 제미나이 퍼플렉시티 클로드 코파일럿 그록 生成式ai ai回答 ai问答 ai助手 大模型回答 智能搜索
""".split()) | {'chat gpt','google ai','ai mode','ai answers','챗 지피티','구글 ai','네이버 ai',
                'ai 回答','ai 问答','ai 답변','chatgpt search','챗지피티 검색'}
_ENGINE = re.compile(r'(?<![a-z])(?:ai|llms?|chatbots?)(?![a-z])|大模型|智能(?:助手|助理|问答)|语言模型|生成式引擎|人工智能|'
                     r'language models?|virtual assistant|인공지능|생성형|챗봇|언어 모델')
_ENTITY = re.compile(
    r'品牌|公司|产品|企业|同行|竞品|竞争对手|门店|商家|店铺|官网|网站|我们|咱们|我家|本店|我司|自家|我店|我的店|自己店|我方|我们的|'
    r'\b(?:brands?|compan(?:y|ies)|business(?:es)?|products?|competitors?|rivals?|our|us|my (?:shop|site|store|firm|clinic|restaurant))\b|'
    r'브랜드|회사|업체|가게|상호|매장|기업|제품|경쟁사|사이트|홈페이지|우리|저희')
_VISIBLE = re.compile(
    r'推荐|引用|提及|提到|不提|搜不到|搜不出|查不到|找不到|没搜到|排[名位]|排在|上榜|收录|不出现|不显示|展示|曝光|优化|能见度|可见度|'
    r'\b(?:recommend\w*|mentions?|mentioned|citations?|cite[ds]?|rank\w*|visibility|optimization|listed|appears?|show up|not showing)\b|'
    r'추천|노출|순위|인용|언급|검색이? 안|안 ?나[오와]|안 ?떠|안 ?보')
_ANSWER = re.compile(
    r'说|讲|答|问|提|信息|资料|内容|描述|介绍|错误|写错|不准|没[有提]|搜|查|出来|显示|找|出现|排|'
    r'\b(?:says?|answers?|shows?|lists?|wrong|inaccurate|missing|describes?|find|facts?|about|details|results?)\b|'
    r'정보|답변|잘못|틀[리렸]|알려|소개|검색|없어')
_PEER = re.compile(r'同行|竞品|竞争对手|\b(?:competitors?|rivals?)\b|경쟁사')
_SOFTWARE = re.compile(
    r'怎么用|怎么开通|怎么注册|会员|订阅|续费|充值|退款|账号|密码|登录|卸载|安装|下载|写代码|编程|论文|文献|作业|翻译|简历|机票|旅游|'
    r'推荐.{0,6}(?:手机|电脑|游戏|餐厅|电影|一本书|模型|软件|菜谱|歌曲|音乐|小说|电视剧|景点)|推荐(?:几|一)(?!家)|'
    r'\b(?:how to use|subscriptions?|subscribe|cancel|refund|password|log ?in|install|download|homework|thesis|essay|academic|pdf|coding|api key)\b|'
    r'어떻게 ?써|구독|가입|결제|환불|논문|과제|번역|로그인|비밀번호|설치|다운로드|코딩|사용법')


def discovery(text,terms):
    if _SOFTWARE.search(text):
        return [t for t in terms if t=='geo']
    entity = _ENTITY.search(text)
    visible = _VISIBLE.search(text)
    if not (entity or visible):
        return [t for t in terms if t not in _PRODUCTS]
    if not terms and ((_ENGINE.search(text) and ((entity and _ANSWER.search(text)) or
                          (visible and (entity or re.search('被推荐|被引用|曝光|上榜|收录|可见度|visibility|노출',text)))))
                      or (_PEER.search(text) and visible)):
        return ['discovery-v1']
    return terms


# A place by itself is never sufficient. Keep ASCII names on word boundaries.
_PLACE = re.compile(
    r'美国|美西|美东|北美|加拿大|墨西哥|南美|巴西|智利|英国|欧洲|德国|法国|意大利|西班牙|荷兰|比利时|波兰|俄罗斯|瑞士|瑞典|葡萄牙|'
    r'澳洲|澳大利亚|新西兰|日本|韩国|东南亚|新加坡|越南|泰国|菲律宾|印尼|马来|印度|中东|迪拜|阿联酋|沙特|土耳其|南非|非洲|国外|海外|香港|台湾|'
    r'悉尼|墨尔本|奥克兰|首尔|仁川|釜山|东京|大阪|横滨|曼谷|胡志明|河内|雅加达|吉隆坡|马尼拉|洛杉矶|长滩|纽约|芝加哥|西雅图|'
    r'旧金山|达拉斯|休斯顿|温哥华|多伦多|蒙特利尔|伦敦|巴黎|柏林|汉堡|法兰克福|鹿特丹|莫斯科|华沙|马德里|米兰|'
    r'\b(?:the us|usa|uk|uae|eu|la|nyc|canada|australia|new zealand|america|mexico|brazil|china|japan|korea|germany|france|'
    r'italy|spain|ireland|netherlands|poland|europe|india|thailand|vietnam|malaysia|indonesia|philippines|africa|overseas|abroad|'
    r'sydney|melbourne|auckland|singapore|seoul|busan|incheon|tokyo|osaka|taipei|hong kong|bangkok|dubai|manila|jakarta|'
    r'los angeles|new york|dallas|chicago|houston|miami|seattle|boston|san francisco|toronto|vancouver|montreal|'
    r'london|paris|berlin|hamburg|rotterdam|frankfurt|madrid|moscow|milan|shenzhen|shanghai|guangzhou|ningbo|qingdao)\b|'
    r'미국|중국|캐나다|영국|독일|프랑스|유럽|러시아|호주|뉴질랜드|일본|한국|베트남|인도|싱가포르|태국|홍콩|대만|해외|외국|'
    r'서울|부산|인천|도쿄|오사카|상하이|상해|칭다오|광저우|선전|심천|베이징|뉴욕|시드니|런던|파리|로스앤젤레스')
_ACTION = re.compile(
    r'寄|发[到往去运出货件]|运[到往去送出货]|走货|送[到往去货]|托运|运输|派送|邮递|邮到|[发送运走].{0,4}(?:美国|日本|海外|国外|澳洲|欧洲|韩国)|'
    r'\b(?:ship(?:ping|ped)?|send(?:ing)?|move|moving|deliver(?:y)?|transport|dispatch|forwarding|courier|mail|export|import)\b|'
    r'보내|보낼|부치|부칠|발송|배송|운송|운반|택배|수출|수입|옮기|옮길|실어')
_CARGO = re.compile(
    r'托盘|货物|货品|货件|木箱|纸箱|样品|机器|设备|公斤|千克|立方|吨|\d{1,7}\s*(?:方|箱|件|板|包|斤|kg|cbm)|'
    r'\b(?:pallets?|cartons?|parcels?|crates?|boxes|packages?|consignments?|containers?|cargo|samples?|machinery|goods|tons?|kilos?|kg|cbm)\b|'
    r'박스|샘플|파렛트|팔레트|팰릿|팔렛트|물건|물품|소포|킬로|키로|짐을|제품')
_FREIGHT = re.compile(
    r'陆运|陆路运输|汽运|铁路运输|铁路货运|订舱|舱位|仓位|门到门|门对门|整车运输|零担|回程车|货车班次|车次.{0,5}(?:装货|能装|截单)|整车|配载|中欧班车|货运班次|走铁路|走公路|专车直达|包车送货|'
    r'出口(?:资料|材料|单证|手续|文件|证明|需要)|(?:带电|电池|危险品|液体|粉末|敏感货|食品|化妆品|磁铁).{0,12}(?:出口|渠道|能走|能发|寄|运|发到|发往|能接|可以走)|'
    r'\b(?:trucking|road transport|cargo space|book a container|container space|sailing schedule|cargo booking|export (?:documents|paperwork|clearance|forms)|ltl|ftl|hazmat)\b|'
    r'(?:ship|send|transport).{0,25}(?:batteries|lithium|dangerous goods)|배터리.{0,12}(?:보낼|발송|배송)|육상 ?운송|육운|수출 ?서류|선적|도어 ?투 ?도어|위험물|항공 ?화물')
_UNIT = re.compile(r'(?:\d{1,7}|一|两|三|几|每)\s*(?:个)?(?:托盘|立方|方货|吨货|板货|箱货|木箱|车货|pallets?|cbm|팔레트|파렛트|박스)')
_NOT_FREIGHT = re.compile(
    r'搬家|移民|留学|旅游|机票|航班|飞机票|火车票|高铁票|通勤|上班|公交|地铁|接机|送机|签证|托运行李|'
    r'家具城|买家具|挑家具|买衣柜|衣柜定制|橱柜定制|快递柜|快递员|快递单号|查快递|快递查询|快递.{0,8}(?:怎么查|到哪|没到|取件|不见|丢了|查一下|到了|几号到|物流信息)|到哪了|签收|取件码|物流查询|'
    r'\b(?:moving (?:house|home|to)|relocat\w*|tourism|holiday|immigration|visa|studying abroad|flights?|airline|tickets?|commut\w*|tracking|track my|delivered|arrived)\b|'
    r'이사|유학|이민|여행|항공권|비행기|출근|퇴근|통근|배송 ?조회|택배 ?조회|도착했|운송장|취업')


def transport(text,terms):
    if _NOT_FREIGHT.search(text):
        return []
    if terms:
        return terms
    if (_FREIGHT.search(text) or _UNIT.search(text)
            or re.search(r'(?:\d{1,5}|一|两|三|几|每)\s*(?:方|吨|个柜|个高柜).{0,8}(?:多少钱|报价|能走|运费|怎么收|几天)',text)
            or re.search(r'에서.{1,20}까지.{0,30}(?:보내|보낼|발송|부치|실어)',text)
            or (_CARGO.search(text) and _ACTION.search(text))
            or (_PLACE.search(text) and (_ACTION.search(text) or _CARGO.search(text)))):
        return ['transport-v1']
    return []


# v2 separates a question about the reader's needs from the writer's
# request. Keep v1 intact for tasks created before this distinction.
_SEEKING = re.compile(
    r'(?:我司|本公司|本店|我们(?:公司|店)?|我方|我)(?:想|要|需要|打算|正在找|希望|有需求)|'
    r'(?:你们|贵司|贵店|您)(?:能否|能|可以|是否|可不可以|可)?(?:提供|出具|给我|做|开票|来安装)|'
    r'需要(?:我(?:们)?(?:先|再)?(?:准备|提供|做|付|发|交|提交|确认|配合)|哪些|什么|多少)|(?:请|帮我).{0,6}介绍.{0,5}(?:贵司|你们|您的)|'
    r'\b(?:(?:we|i) (?:need|want|require|would like|am interested|are interested)|(?:can|could|do) you (?:provide|install|supply|send)|'
    r'(?:need|require) .{0,20}from (?:us|me)|you need (?:from|me to|us to)|would you like (?:me|us) to (?:send|supply) (?:the |our )?(?:measurements|specs)|'
    r'(?:i.m|we.re|we are|our \w+ is) looking for)\b|'
    r'(?:어떤|뭐가|무엇이) .{0,8}필요|귀사.{0,10}(?:소개|제공)|(?:저희|우리).{0,20}(?:필요합니다|부탁|주실)|(?:견적|소개) 부탁')
_OUTBOUND = re.compile(
    r'(?:您|你们|贵司|老板|贵店|你家).{0,12}(?:需不需要|需要|想要|想换|想不想|要不要|想了解|考虑|有兴趣|感兴趣)|'
    r'(?:需要|需求|要不要|有兴趣|感兴趣|了解一下|想了解|要试试|想不想|想要).{0,28}(?:吗|不[?]?|[?])|'
    r'要吗|有需求|有需要|给(?:您|你).{0,5}介绍|介绍.{0,6}(?:我们的|我司)|'
    r'\b(?:would you like|(?:are )?you (?:looking for|interested)|(?:do you|does your \w+) (?:need|want)|'
    r'(?:need|looking for|interested in) [^?.!。！\n]{1,60}\?|(?:can|could|may) (?:i|we) (?:introduce|show|offer|send you|help you))|'
    r'필요 ?하(?:신|세|십)|관심 ?있으|찾고 ?계|(?:소개|설명|보여|해) ?(?:해 )?드릴까요')
_SUPPLY = re.compile(
    r'(?:我们(?:公司)?|我司|本公司|本店|我方|本厂|我)(?:可以|能|可|专门|专)?(?:提供|做|供应|承接|帮|为您|代理|生产|主营|有|给你|给您|是专业|是厂家|是团队)|'
    r'(?:我司|我们(?:公司)?|我家|本公司|本店|本厂)(?:的)?(?:新?产品|新品|业务|方案|系统|服务|项目)|厂家直供|源头工厂|私信我|加我|联系我|'
    r'\b(?:(?:we|i) (?:can|could|offer|provide|sell|deliver|supply|manufacture|help|specialize|introduce|show|run|own)|'
    r'(?:our|my) (?:new )?(?:\w+ )?(?:agency|team|products?|services?|platform|software|company|solution|demo|tool|catalog|program)|'
    r'(?:dm|message|contact|call|email) (?:me|us)|let (?:us|me) (?:show|help))\b|'
    r'(?:저희|우리)(?:가| 회사|의)? ?(?:업체|제품|서비스|상품|솔루션|직접|제작|판매|제공|도와|해|찾아)|'
    r'(?:해|보여|도와|소개|설명) ?드(?:립니다|릴까요)|연락 ?주세요|문의 ?주세요')
_INTERROGATIVE = re.compile(
    r'几个|几年|几天|几次|几号|多少|哪天|哪里|多久|什么时候|怎么|何时|何种|啥时候|'
    r'\b(?:how (?:long|many|much|soon)|where|when|what time|which day)\b|언제|몇|어디|얼마')


def direction(text):
    if _REPORTED.search(text) and not re.search('광고에 관심',text):
        return 'reported speech'
    if re.search(r'(?:想|可以|能否)?给(?:您|你).{0,5}介绍.{0,8}(?:我司|我们|本店|产品)|'
                 r'\b(?:can|may|could) (?:i|we) (?:introduce|show you) (?:our|my)\b',text):
        return 'pitch'
    if _SEEKING.search(text):
        return 'customer question'
    if _OUTBOUND.search(text):
        return 'pitch' if _SUPPLY.search(text) or _INVITE.search(text) else 'neutral'
    if _INTERROGATIVE.search(text) and not re.search('月入.{1,15}私信|扫码报名|私信领资料',text):
        return 'customer question'
    return request(text)


# Transport v2. Treat a route as a topic only with cargo or business
# evidence. A passenger count or a place mentioned in a chat is not cargo.
_PERSONAL = re.compile(
    r'移居|留学|游学|读书|读研|交换生|旅行|度假|出游|酒店|行李|登机|座位|车票|每人|车次表|入学|上学|访学|读大学|探亲|购物|代购|包邮|免邮|运费券|'
    r'(?:想买|购买|买了|买到|去买|帮买|买.{0,7}(?:鞋|包包|衣服|手机|家具))|邮件|短信|发消息|发照片|发图片|'
    r'\b(?:vacation|sightseeing|travell?ing|travel|tourist|passengers?|boarding|baggage|luggage|hotel|university|'
    r'study abroad|study in|moving abroad|move to|shopping|buying|bought|free shipping|online order|email|e-mail|postcard|text message)\b|'
    r'쇼핑|구매했|직구했|이삿짐|유학생|항공편|여권|휴가|관광|통학|비자|문자|이메일|수하물|여행객|입학|유학원|공항버스|공항철도')
_MOVEMENT = re.compile(
    r'到|往|去|飞|走|出口|进口|寄|发往|起运|装运|送货|派送|运[去至达]|'
    r'\b(?:to|into|bound for|destined for|via|by air|by sea|export\w*|import\w*|collect|haul|pickup|transport\w*)\b|'
    r'에서|까지|으로|행|납품|입고|출고|발송|운송|부쳐|보내|보낼')
_PRODUCTS_IN_TRANSIT = re.compile(
    r'货物|批货|普货|带电|电池|电芯|电器|充电|手机|耳机|光伏|电机|电缆|配件|零件|五金|模具|汽车|汽配|轮胎|灯具|机器|仪器|'
    r'设备|机械|玩具|桌椅|家具|样衣|小样|样本|面料|布料|服装|衣服|鞋子|卫衣|纺织|化妆品|食品|茶叶|液体|粉末|原料|'
    r'\b(?:stock|volume|units?|loads?|shipments?|cases?|skids?|batches|batter(?:y|ies)|lithium|packs?|parts?|'
    r'clothing|garments?|textiles?|shoes?|clothes|electronics|phones?|laptops?|computers?|clocks?|bikes?|bicycles?|chairs?|cameras?|equipment|machines?|furniture|tools?|cosmetics|prototypes?|'
    r'products?|lamps?|toys?|supplies|food|inventory|auto parts|orders?|merchandise)\b|'
    r'납품|부품|의류|화장품|식품|가구|자재|전지|배터리|원단|기계|전자제품|상품|상자|견본|침대|물량|수량|출고')
_QUANTITY = re.compile(
    r'(?:\d{1,7}(?:[.,]\d{1,3})?|[一二两三四五六七八九十百千万几半]{1,7})\s*(?:多|余)?\s*'
    r'(?:件|套|台|批|票|箱|双|包|袋|吨|斤|公斤|方|立方|板|托|柜|桶|卷|辆|千克|个(?!人|家庭|朋友|同事|学生|孩子|月|星期|小时|大人|小孩)|只|块|条|盏|张|把|根|米货|瓶|罐|'
    r'kg|kgs|cbm|m3|lbs?|pcs|units?|boxes|pallets?|crates?|cartons?|sets?|pieces?|pairs?|'
    r'개|건|벌|대|상자|톤|박스|키로|킬로|파렛트|팔레트)')
_TRADE = re.compile(
    r'装柜|装箱|发车|定舱|定.{0,2}舱|截单|截关|截仓|每月.{0,8}票|固定.{0,5}票|目的港|出发港|起运港|'
    r'到手价|完税价|包税|含税|双包|运价|运费|出口|进口|船期|航次|提货|上门取|派送|到仓|入仓|送仓|物流渠道|运输渠道|有渠道|报价|时效|交货|装货|'
    r'\b(?:landed cost|duties paid|port of (?:loading|discharge|destination)|consolidation|warehouse|'
    r'pickup|pick up|sailing|sailings|export\w*|import\w*|load\w*|dispatch\w*|door delivery|haulage)\b|'
    r'창고|납품|물량|입고|출고|출항|운임|단가|선박|선적|수출|수입|적재|운송비|운송료|배송비|물류센터')


def shipment(text,terms):
    if _PERSONAL.search(text) or _NOT_FREIGHT.search(text):
        return []
    if terms:
        return terms
    if '走' in text and not (_FREIGHT.search(text) or _TRADE.search(text) or _CARGO.search(text) or
                              _PRODUCTS_IN_TRANSIT.search(text) or _QUANTITY.search(text)):
        return []
    if transport(text,[]):
        return ['transport-v2']
    if re.search(r'창고.{0,6}납품|(?:出口|수출).{0,8}(?:文件|资料|单据|서류)',text):
        return ['transport-v2']
    movement = _MOVEMENT.search(text)
    trade = _TRADE.search(text)
    if trade or _ACTION.search(text) or _CARGO.search(text) or (
            movement and (_QUANTITY.search(text) or _PRODUCTS_IN_TRANSIT.search(text))):
        import destinations
        if destinations.contains(text) or re.search(r'\b(?:to|into|from) (?:the )?u\.?s\.?\b',text):
            return ['transport-v2']
    return []
