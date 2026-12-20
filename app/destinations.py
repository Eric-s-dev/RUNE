"""Frozen transport-v2 destination names. No host locale or network lookup."""
import re
import unicodedata

# Localized display names from the offline Foundation locale catalog
# (zh_CN, en_US, ko_KR). Codes identify rows, never bare text matches.
REGIONS = {
    'AC': ('阿森松岛', 'Ascension Island', '어센션섬'),
    'AD': ('安道尔', 'Andorra', '안도라'),
    'AE': ('阿拉伯联合酋长国', 'United Arab Emirates', '아랍에미리트'),
    'AF': ('阿富汗', 'Afghanistan', '아프가니스탄'),
    'AG': ('安提瓜和巴布达', 'Antigua & Barbuda', '앤티가 바부다'),
    'AI': ('安圭拉', 'Anguilla', '앵귈라'),
    'AL': ('阿尔巴尼亚', 'Albania', '알바니아'),
    'AM': ('亚美尼亚', 'Armenia', '아르메니아'),
    'AO': ('安哥拉', 'Angola', '앙골라'),
    'AQ': ('南极洲', 'Antarctica', '남극 대륙'),
    'AR': ('阿根廷', 'Argentina', '아르헨티나'),
    'AS': ('美属萨摩亚', 'American Samoa', '아메리칸 사모아'),
    'AT': ('奥地利', 'Austria', '오스트리아'),
    'AU': ('澳大利亚', 'Australia', '오스트레일리아'),
    'AW': ('阿鲁巴', 'Aruba', '아루바'),
    'AX': ('奥兰群岛', 'Åland Islands', '올란드 제도'),
    'AZ': ('阿塞拜疆', 'Azerbaijan', '아제르바이잔'),
    'BA': ('波斯尼亚和黑塞哥维那', 'Bosnia & Herzegovina', '보스니아 헤르체고비나'),
    'BB': ('巴巴多斯', 'Barbados', '바베이도스'),
    'BD': ('孟加拉国', 'Bangladesh', '방글라데시'),
    'BE': ('比利时', 'Belgium', '벨기에'),
    'BF': ('布基纳法索', 'Burkina Faso', '부르키나파소'),
    'BG': ('保加利亚', 'Bulgaria', '불가리아'),
    'BH': ('巴林', 'Bahrain', '바레인'),
    'BI': ('布隆迪', 'Burundi', '부룬디'),
    'BJ': ('贝宁', 'Benin', '베냉'),
    'BL': ('圣巴泰勒米', 'St. Barthélemy', '생바르텔레미'),
    'BM': ('百慕大', 'Bermuda', '버뮤다'),
    'BN': ('文莱', 'Brunei', '브루나이'),
    'BO': ('玻利维亚', 'Bolivia', '볼리비아'),
    'BQ': ('荷属加勒比区', 'Caribbean Netherlands', '네덜란드령 카리브'),
    'BR': ('巴西', 'Brazil', '브라질'),
    'BS': ('巴哈马', 'Bahamas', '바하마'),
    'BT': ('不丹', 'Bhutan', '부탄'),
    'BV': ('布韦岛', 'Bouvet Island', '부베섬'),
    'BW': ('博茨瓦纳', 'Botswana', '보츠와나'),
    'BY': ('白俄罗斯', 'Belarus', '벨라루스'),
    'BZ': ('伯利兹', 'Belize', '벨리즈'),
    'CA': ('加拿大', 'Canada', '캐나다'),
    'CC': ('科科斯（基林）群岛', 'Cocos (Keeling) Islands', '코코스 제도'),
    'CD': ('刚果（金）', 'Congo - Kinshasa', '콩고-킨샤사'),
    'CF': ('中非共和国', 'Central African Republic', '중앙 아프리카 공화국'),
    'CG': ('刚果（布）', 'Congo - Brazzaville', '콩고-브라자빌'),
    'CH': ('瑞士', 'Switzerland', '스위스'),
    'CI': ('科特迪瓦', 'Côte d’Ivoire', '코트디부아르'),
    'CK': ('库克群岛', 'Cook Islands', '쿡 제도'),
    'CL': ('智利', 'Chile', '칠레'),
    'CM': ('喀麦隆', 'Cameroon', '카메룬'),
    'CN': ('中国大陆', 'China mainland', '중국 본토'),
    'CO': ('哥伦比亚', 'Colombia', '콜롬비아'),
    'CP': ('克利珀顿岛', 'Clipperton Island', '클리퍼턴섬'),
    'CQ': ('萨克岛', 'Sark', '사크'),
    'CR': ('哥斯达黎加', 'Costa Rica', '코스타리카'),
    'CU': ('古巴', 'Cuba', '쿠바'),
    'CV': ('佛得角', 'Cape Verde', '카보베르데'),
    'CW': ('库拉索', 'Curaçao', '퀴라소'),
    'CX': ('圣诞岛', 'Christmas Island', '크리스마스섬'),
    'CY': ('塞浦路斯', 'Cyprus', '키프로스'),
    'CZ': ('捷克', 'Czechia', '체코'),
    'DE': ('德国', 'Germany', '독일'),
    'DG': ('迪戈加西亚岛', 'Diego Garcia', '디에고 가르시아'),
    'DJ': ('吉布提', 'Djibouti', '지부티'),
    'DK': ('丹麦', 'Denmark', '덴마크'),
    'DM': ('多米尼克', 'Dominica', '도미니카'),
    'DO': ('多米尼加共和国', 'Dominican Republic', '도미니카 공화국'),
    'DZ': ('阿尔及利亚', 'Algeria', '알제리'),
    'EA': ('休达及梅利利亚', 'Ceuta & Melilla', '세우타 및 멜리야'),
    'EC': ('厄瓜多尔', 'Ecuador', '에콰도르'),
    'EE': ('爱沙尼亚', 'Estonia', '에스토니아'),
    'EG': ('埃及', 'Egypt', '이집트'),
    'EH': ('西撒哈拉', 'Western Sahara', '서사하라'),
    'ER': ('厄立特里亚', 'Eritrea', '에리트리아'),
    'ES': ('西班牙', 'Spain', '스페인'),
    'ET': ('埃塞俄比亚', 'Ethiopia', '에티오피아'),
    'FI': ('芬兰', 'Finland', '핀란드'),
    'FJ': ('斐济', 'Fiji', '피지'),
    'FK': ('福克兰群岛', 'Falkland Islands', '포클랜드 제도'),
    'FM': ('密克罗尼西亚', 'Micronesia', '미크로네시아'),
    'FO': ('法罗群岛', 'Faroe Islands', '페로 제도'),
    'FR': ('法国', 'France', '프랑스'),
    'GA': ('加蓬', 'Gabon', '가봉'),
    'GB': ('英国', 'United Kingdom', '영국'),
    'GD': ('格林纳达', 'Grenada', '그레나다'),
    'GE': ('格鲁吉亚', 'Georgia', '조지아'),
    'GF': ('法属圭亚那', 'French Guiana', '프랑스령 기아나'),
    'GG': ('根西岛', 'Guernsey', '건지'),
    'GH': ('加纳', 'Ghana', '가나'),
    'GI': ('直布罗陀', 'Gibraltar', '지브롤터'),
    'GL': ('格陵兰', 'Greenland', '그린란드'),
    'GM': ('冈比亚', 'Gambia', '감비아'),
    'GN': ('几内亚', 'Guinea', '기니'),
    'GP': ('瓜德罗普', 'Guadeloupe', '과들루프'),
    'GQ': ('赤道几内亚', 'Equatorial Guinea', '적도 기니'),
    'GR': ('希腊', 'Greece', '그리스'),
    'GS': ('南乔治亚和南桑威奇群岛', 'So. Georgia & So. Sandwich Isl.', '사우스조지아 사우스샌드위치 제도'),
    'GT': ('危地马拉', 'Guatemala', '과테말라'),
    'GU': ('关岛', 'Guam', '괌'),
    'GW': ('几内亚比绍', 'Guinea-Bissau', '기니비사우'),
    'GY': ('圭亚那', 'Guyana', '가이아나'),
    'HK': ('香港', 'Hong Kong', '홍콩'),
    'HM': ('赫德岛和麦克唐纳群岛', 'Heard & McDonald Islands', '허드 맥도널드 제도'),
    'HN': ('洪都拉斯', 'Honduras', '온두라스'),
    'HR': ('克罗地亚', 'Croatia', '크로아티아'),
    'HT': ('海地', 'Haiti', '아이티'),
    'HU': ('匈牙利', 'Hungary', '헝가리'),
    'IC': ('加纳利群岛', 'Canary Islands', '카나리아 제도'),
    'ID': ('印度尼西亚', 'Indonesia', '인도네시아'),
    'IE': ('爱尔兰', 'Ireland', '아일랜드'),
    'IL': ('以色列', 'Israel', '이스라엘'),
    'IM': ('马恩岛', 'Isle of Man', '맨섬'),
    'IN': ('印度', 'India', '인도'),
    'IO': ('查戈斯群岛', 'Chagos Archipelago', '차고스 제도'),
    'IQ': ('伊拉克', 'Iraq', '이라크'),
    'IR': ('伊朗', 'Iran', '이란'),
    'IS': ('冰岛', 'Iceland', '아이슬란드'),
    'IT': ('意大利', 'Italy', '이탈리아'),
    'JE': ('泽西岛', 'Jersey', '저지'),
    'JM': ('牙买加', 'Jamaica', '자메이카'),
    'JO': ('约旦', 'Jordan', '요르단'),
    'JP': ('日本', 'Japan', '일본'),
    'KE': ('肯尼亚', 'Kenya', '케냐'),
    'KG': ('吉尔吉斯斯坦', 'Kyrgyzstan', '키르기스스탄'),
    'KH': ('柬埔寨', 'Cambodia', '캄보디아'),
    'KI': ('基里巴斯', 'Kiribati', '키리바시'),
    'KM': ('科摩罗', 'Comoros', '코모로'),
    'KN': ('圣基茨和尼维斯', 'St. Kitts & Nevis', '세인트키츠 네비스'),
    'KP': ('朝鲜', 'North Korea', '북한'),
    'KR': ('韩国', 'South Korea', '대한민국'),
    'KW': ('科威特', 'Kuwait', '쿠웨이트'),
    'KY': ('开曼群岛', 'Cayman Islands', '케이맨 제도'),
    'KZ': ('哈萨克斯坦', 'Kazakhstan', '카자흐스탄'),
    'LA': ('老挝', 'Laos', '라오스'),
    'LB': ('黎巴嫩', 'Lebanon', '레바논'),
    'LC': ('圣卢西亚', 'St. Lucia', '세인트루시아'),
    'LI': ('列支敦士登', 'Liechtenstein', '리히텐슈타인'),
    'LK': ('斯里兰卡', 'Sri Lanka', '스리랑카'),
    'LR': ('利比里亚', 'Liberia', '라이베리아'),
    'LS': ('莱索托', 'Lesotho', '레소토'),
    'LT': ('立陶宛', 'Lithuania', '리투아니아'),
    'LU': ('卢森堡', 'Luxembourg', '룩셈부르크'),
    'LV': ('拉脱维亚', 'Latvia', '라트비아'),
    'LY': ('利比亚', 'Libya', '리비아'),
    'MA': ('摩洛哥', 'Morocco', '모로코'),
    'MC': ('摩纳哥', 'Monaco', '모나코'),
    'MD': ('摩尔多瓦', 'Moldova', '몰도바'),
    'ME': ('黑山', 'Montenegro', '몬테네그로'),
    'MF': ('法属圣马丁', 'St. Martin', '생마르탱'),
    'MG': ('马达加斯加', 'Madagascar', '마다가스카르'),
    'MH': ('马绍尔群岛', 'Marshall Islands', '마셜 제도'),
    'MK': ('北马其顿', 'North Macedonia', '북마케도니아'),
    'ML': ('马里', 'Mali', '말리'),
    'MM': ('缅甸', 'Myanmar (Burma)', '미얀마'),
    'MN': ('蒙古', 'Mongolia', '몽골'),
    'MO': ('澳门', 'Macao', '마카오'),
    'MP': ('北马里亚纳群岛', 'Northern Mariana Islands', '북마리아나제도'),
    'MQ': ('马提尼克', 'Martinique', '마르티니크'),
    'MR': ('毛里塔尼亚', 'Mauritania', '모리타니'),
    'MS': ('蒙特塞拉特', 'Montserrat', '몬트세라트'),
    'MT': ('马耳他', 'Malta', '몰타'),
    'MU': ('毛里求斯', 'Mauritius', '모리셔스'),
    'MV': ('马尔代夫', 'Maldives', '몰디브'),
    'MW': ('马拉维', 'Malawi', '말라위'),
    'MX': ('墨西哥', 'Mexico', '멕시코'),
    'MY': ('马来西亚', 'Malaysia', '말레이시아'),
    'MZ': ('莫桑比克', 'Mozambique', '모잠비크'),
    'NA': ('纳米比亚', 'Namibia', '나미비아'),
    'NC': ('新喀里多尼亚', 'New Caledonia', '뉴칼레도니아'),
    'NE': ('尼日尔', 'Niger', '니제르'),
    'NF': ('诺福克岛', 'Norfolk Island', '노퍽섬'),
    'NG': ('尼日利亚', 'Nigeria', '나이지리아'),
    'NI': ('尼加拉瓜', 'Nicaragua', '니카라과'),
    'NL': ('荷兰', 'Netherlands', '네덜란드'),
    'NO': ('挪威', 'Norway', '노르웨이'),
    'NP': ('尼泊尔', 'Nepal', '네팔'),
    'NR': ('瑙鲁', 'Nauru', '나우루'),
    'NU': ('纽埃', 'Niue', '니우에'),
    'NZ': ('新西兰', 'New Zealand', '뉴질랜드'),
    'OM': ('阿曼', 'Oman', '오만'),
    'PA': ('巴拿马', 'Panama', '파나마'),
    'PE': ('秘鲁', 'Peru', '페루'),
    'PF': ('法属波利尼西亚', 'French Polynesia', '프랑스령 폴리네시아'),
    'PG': ('巴布亚新几内亚', 'Papua New Guinea', '파푸아뉴기니'),
    'PH': ('菲律宾', 'Philippines', '필리핀'),
    'PK': ('巴基斯坦', 'Pakistan', '파키스탄'),
    'PL': ('波兰', 'Poland', '폴란드'),
    'PM': ('圣皮埃尔和密克隆群岛', 'St. Pierre & Miquelon', '생피에르 미클롱'),
    'PN': ('皮特凯恩群岛', 'Pitcairn Islands', '핏케언 제도'),
    'PR': ('波多黎各', 'Puerto Rico', '푸에르토리코'),
    'PS': ('巴勒斯坦领土', 'Palestinian Territories', '팔레스타인 지구'),
    'PT': ('葡萄牙', 'Portugal', '포르투갈'),
    'PW': ('帕劳', 'Palau', '팔라우'),
    'PY': ('巴拉圭', 'Paraguay', '파라과이'),
    'QA': ('卡塔尔', 'Qatar', '카타르'),
    'RE': ('留尼汪', 'Réunion', '레위니옹'),
    'RO': ('罗马尼亚', 'Romania', '루마니아'),
    'RS': ('塞尔维亚', 'Serbia', '세르비아'),
    'RU': ('俄罗斯', 'Russia', '러시아'),
    'RW': ('卢旺达', 'Rwanda', '르완다'),
    'SA': ('沙特阿拉伯', 'Saudi Arabia', '사우디아라비아'),
    'SB': ('所罗门群岛', 'Solomon Islands', '솔로몬 제도'),
    'SC': ('塞舌尔', 'Seychelles', '세이셸'),
    'SD': ('苏丹', 'Sudan', '수단'),
    'SE': ('瑞典', 'Sweden', '스웨덴'),
    'SG': ('新加坡', 'Singapore', '싱가포르'),
    'SH': ('圣赫勒拿', 'St. Helena', '세인트헬레나'),
    'SI': ('斯洛文尼亚', 'Slovenia', '슬로베니아'),
    'SJ': ('斯瓦尔巴和扬马延', 'Svalbard & Jan Mayen', '스발바르제도-얀마웬섬'),
    'SK': ('斯洛伐克', 'Slovakia', '슬로바키아'),
    'SL': ('塞拉利昂', 'Sierra Leone', '시에라리온'),
    'SM': ('圣马力诺', 'San Marino', '산마리노'),
    'SN': ('塞内加尔', 'Senegal', '세네갈'),
    'SO': ('索马里', 'Somalia', '소말리아'),
    'SR': ('苏里南', 'Suriname', '수리남'),
    'SS': ('南苏丹', 'South Sudan', '남수단'),
    'ST': ('圣多美和普林西比', 'São Tomé & Príncipe', '상투메 프린시페'),
    'SV': ('萨尔瓦多', 'El Salvador', '엘살바도르'),
    'SX': ('荷属圣马丁', 'Sint Maarten', '신트마르턴'),
    'SY': ('叙利亚', 'Syria', '시리아'),
    'SZ': ('斯威士兰', 'Eswatini', '에스와티니'),
    'TA': ('特里斯坦-达库尼亚群岛', 'Tristan da Cunha', '트리스탄다쿠나'),
    'TC': ('特克斯和凯科斯群岛', 'Turks & Caicos Islands', '터크스 케이커스 제도'),
    'TD': ('乍得', 'Chad', '차드'),
    'TF': ('法属南部领地', 'French Southern Territories', '프랑스령 남방 지역'),
    'TG': ('多哥', 'Togo', '토고'),
    'TH': ('泰国', 'Thailand', '태국'),
    'TJ': ('塔吉克斯坦', 'Tajikistan', '타지키스탄'),
    'TK': ('托克劳', 'Tokelau', '토켈라우'),
    'TL': ('东帝汶', 'Timor-Leste', '동티모르'),
    'TM': ('土库曼斯坦', 'Turkmenistan', '투르크메니스탄'),
    'TN': ('突尼斯', 'Tunisia', '튀니지'),
    'TO': ('汤加', 'Tonga', '통가'),
    'TR': ('土耳其', 'Türkiye', '튀르키예'),
    'TT': ('特立尼达和多巴哥', 'Trinidad & Tobago', '트리니다드 토바고'),
    'TV': ('图瓦卢', 'Tuvalu', '투발루'),
    'TW': ('台湾', 'Taiwan', '대만'),
    'TZ': ('坦桑尼亚', 'Tanzania', '탄자니아'),
    'UA': ('乌克兰', 'Ukraine', '우크라이나'),
    'UG': ('乌干达', 'Uganda', '우간다'),
    'UM': ('美国本土外小岛屿', 'U.S. Outlying Islands', '미국령 해외 제도'),
    'US': ('美国', 'United States', '미국'),
    'UY': ('乌拉圭', 'Uruguay', '우루과이'),
    'UZ': ('乌兹别克斯坦', 'Uzbekistan', '우즈베키스탄'),
    'VA': ('梵蒂冈', 'Vatican City', '바티칸 시국'),
    'VC': ('圣文森特和格林纳丁斯', 'St. Vincent & Grenadines', '세인트빈센트그레나딘'),
    'VE': ('委内瑞拉', 'Venezuela', '베네수엘라'),
    'VG': ('英属维尔京群岛', 'British Virgin Islands', '영국령 버진아일랜드'),
    'VI': ('美属维尔京群岛', 'U.S. Virgin Islands', '미국령 버진아일랜드'),
    'VN': ('越南', 'Vietnam', '베트남'),
    'VU': ('瓦努阿图', 'Vanuatu', '바누아투'),
    'WF': ('瓦利斯和富图纳', 'Wallis & Futuna', '왈리스-푸투나 제도'),
    'WS': ('萨摩亚', 'Samoa', '사모아'),
    'XK': ('科索沃', 'Kosovo', '코소보'),
    'YE': ('也门', 'Yemen', '예멘'),
    'YT': ('马约特', 'Mayotte', '마요트'),
    'ZA': ('南非', 'South Africa', '남아프리카'),
    'ZM': ('赞比亚', 'Zambia', '잠비아'),
    'ZW': ('津巴布韦', 'Zimbabwe', '짐바브웨'),
}

# Ports, airport hubs and common fulfillment destinations. Separate
# alternative spellings with slashes within each language column.
HUBS = """
洛杉矶/洛杉磯|Los Angeles/LA/LAX|로스앤젤레스/엘에이
长滩|Long Beach|롱비치
奥克兰港|Oakland|오클랜드항
旧金山/三藩市|San Francisco/SFO|샌프란시스코
西雅图|Seattle|시애틀
塔科马|Tacoma|터코마/타코마
波特兰|Portland|포틀랜드
圣迭戈/圣地亚哥|San Diego|샌디에이고
圣何塞|San Jose|새너제이/산호세
拉斯维加斯|Las Vegas|라스베이거스
菲尼克斯/凤凰城|Phoenix|피닉스
丹佛|Denver|덴버
盐湖城|Salt Lake City|솔트레이크시티
达拉斯|Dallas/DFW|댈러스/달라스
休斯敦/休斯顿|Houston|휴스턴
奥斯汀|Austin|오스틴
芝加哥|Chicago/ORD|시카고
底特律|Detroit|디트로이트
明尼阿波利斯|Minneapolis|미니애폴리스
孟菲斯|Memphis|멤피스
哥伦布|Columbus|콜럼버스
路易斯维尔|Louisville|루이빌
亚特兰大|Atlanta|애틀랜타
萨凡纳|Savannah|서배너
迈阿密|Miami|마이애미
奥兰多|Orlando|올랜도
杰克逊维尔|Jacksonville|잭슨빌
查尔斯顿|Charleston|찰스턴
诺福克|Norfolk|노퍽
华盛顿|Washington|워싱턴
巴尔的摩|Baltimore|볼티모어
费城|Philadelphia|필라델피아
纽瓦克|Newark/EWR|뉴어크
新泽西/新泽西州|New Jersey|뉴저지
纽约|New York/NYC/JFK|뉴욕
波士顿|Boston|보스턴
安克雷奇|Anchorage|앵커리지
安大略|Ontario|온타리오
温哥华|Vancouver/YVR|밴쿠버
卡尔加里|Calgary|캘거리
埃德蒙顿|Edmonton|에드먼턴
多伦多|Toronto/YYZ|토론토
渥太华|Ottawa|오타와
蒙特利尔|Montreal/Montréal|몬트리올
哈利法克斯|Halifax|핼리팩스
墨西哥城|Mexico City|멕시코시티
曼萨尼约|Manzanillo|만사니요
蒙特雷|Monterrey|몬테레이
瓜达拉哈拉|Guadalajara|과달라하라
巴拿马城|Panama City|파나마시티
波哥大|Bogota/Bogotá|보고타
卡塔赫纳|Cartagena|카르타헤나
基多|Quito|키토
瓜亚基尔|Guayaquil|과야킬
利马|Lima|리마
卡亚俄|Callao|카야오
圣保罗|Sao Paulo/São Paulo/GRU|상파울루
桑托斯|Santos|산투스
里约热内卢|Rio de Janeiro|리우데자네이루
布宜诺斯艾利斯|Buenos Aires|부에노스아이레스
蒙得维的亚|Montevideo|몬테비데오
圣地亚哥|Santiago|산티아고
瓦尔帕莱索|Valparaiso/Valparaíso|발파라이소
伦敦/希思罗|London/Heathrow/LHR|런던/히스로
伯明翰|Birmingham|버밍엄
曼彻斯特|Manchester|맨체스터
格拉斯哥|Glasgow|글래스고
爱丁堡|Edinburgh|에든버러
利物浦|Liverpool|리버풀
南安普敦/南安普顿|Southampton|사우샘프턴
费利克斯托/菲利克斯托|Felixstowe|펠릭스토
利兹|Leeds|리즈
都柏林|Dublin|더블린
巴黎/戴高乐|Paris/CDG|파리/샤를드골
马赛|Marseille|마르세유
里昂|Lyon|리옹
勒阿弗尔|Le Havre|르아브르
鹿特丹|Rotterdam|로테르담
阿姆斯特丹/史基浦|Amsterdam/Schiphol/AMS|암스테르담/스키폴
安特卫普|Antwerp/Antwerpen|앤트워프/안트베르펜
布鲁塞尔|Brussels|브뤼셀
列日|Liege/Liège/LGG|리에주
汉堡|Hamburg|함부르크
法兰克福|Frankfurt/FRA|프랑크푸르트
柏林|Berlin|베를린
慕尼黑|Munich/München|뮌헨
科隆|Cologne/Köln|쾰른
杜塞尔多夫|Dusseldorf/Düsseldorf|뒤셀도르프
杜伊斯堡|Duisburg|뒤스부르크
不来梅/不莱梅|Bremen/Bremerhaven|브레멘/브레머하펜
莱比锡|Leipzig|라이프치히
斯图加特|Stuttgart|슈투트가르트
苏黎世|Zurich/Zürich|취리히
日内瓦|Geneva|제네바
维也纳|Vienna|빈/비엔나
罗马|Rome/Roma|로마
米兰|Milan/Milano|밀라노
热那亚|Genoa|제노바
的里雅斯特|Trieste|트리에스테
那不勒斯|Naples|나폴리
马德里|Madrid|마드리드
巴塞罗那|Barcelona|바르셀로나
瓦伦西亚|Valencia|발렌시아
阿尔赫西拉斯|Algeciras|알헤시라스
里斯本|Lisbon|리스본
波尔图|Porto|포르투
奥斯陆|Oslo|오슬로
哥本哈根|Copenhagen|코펜하겐
斯德哥尔摩|Stockholm|스톡홀름
哥德堡|Gothenburg|예테보리
赫尔辛基|Helsinki|헬싱키
华沙|Warsaw|바르샤바
格但斯克|Gdansk/Gdańsk|그단스크
罗兹|Lodz/Łódź|우치
弗罗茨瓦夫|Wroclaw/Wrocław|브로츠와프
布达佩斯|Budapest|부다페스트
布拉格|Prague|프라하
布加勒斯特|Bucharest|부쿠레슈티
雅典|Athens|아테네
比雷埃夫斯|Piraeus|피레우스
塔林|Tallinn|탈린
里加|Riga|리가
维尔纽斯|Vilnius|빌뉴스
基辅|Kyiv/Kiev|키이우/키예프
明斯克|Minsk|민스크
莫斯科|Moscow|모스크바
圣彼得堡|Saint Petersburg/St Petersburg|상트페테르부르크
海参崴/符拉迪沃斯托克|Vladivostok|블라디보스토크
伊斯坦布尔|Istanbul|이스탄불
阿拉木图|Almaty|알마티
阿斯塔纳|Astana|아스타나
塔什干|Tashkent|타슈켄트
比什凯克|Bishkek|비슈케크
巴库|Baku|바쿠
第比利斯|Tbilisi|트빌리시
乌兰巴托|Ulaanbaatar|울란바토르
迪拜/杜拜|Dubai/DXB|두바이
杰贝阿里|Jebel Ali|제벨알리
阿布扎比|Abu Dhabi|아부다비
沙迦|Sharjah|샤르자
利雅得|Riyadh|리야드
吉达|Jeddah|제다
达曼|Dammam|담맘
多哈|Doha|도하
马斯喀特|Muscat|무스카트
巴格达|Baghdad|바그다드
德黑兰|Tehran|테헤란
特拉维夫|Tel Aviv|텔아비브
海法|Haifa|하이파
安曼|Amman|암만
开罗|Cairo|카이로
亚历山大港|Alexandria|알렉산드리아
塞得港|Port Said|포트사이드
卡萨布兰卡|Casablanca|카사블랑카
丹吉尔|Tangier/Tanger Med|탕헤르
阿尔及尔|Algiers|알제
拉各斯|Lagos|라고스
阿布贾|Abuja|아부자
阿克拉|Accra|아크라
特马|Tema|테마
阿比让|Abidjan|아비장
达喀尔|Dakar|다카르
罗安达|Luanda|루안다
内罗毕|Nairobi|나이로비
蒙巴萨|Mombasa|몸바사
达累斯萨拉姆/达累斯萨拉姆港|Dar es Salaam|다르에스살람
亚的斯亚贝巴|Addis Ababa|아디스아바바
德班|Durban|더반
约翰内斯堡/约堡|Johannesburg|요하네스버그
开普敦|Cape Town|케이프타운
卡拉奇|Karachi|카라치
拉合尔|Lahore|라호르
伊斯兰堡|Islamabad|이슬라마바드
孟买|Mumbai/Bombay|뭄바이
那瓦舍瓦|Nhava Sheva|나바셰바
新德里/德里|New Delhi/Delhi|뉴델리/델리
班加罗尔|Bangalore/Bengaluru|벵갈루루/방갈로르
海得拉巴|Hyderabad|하이데라바드
钦奈/金奈|Chennai|첸나이
加尔各答|Kolkata|콜카타
蒙德拉|Mundra|문드라
加德满都|Kathmandu|카트만두
科伦坡|Colombo|콜롬보
达卡|Dhaka|다카
吉大港|Chittagong/Chattogram|치타공
东京/成田/羽田|Tokyo/Narita/Haneda/NRT/HND|도쿄/나리타/하네다
大阪/关西机场|Osaka/Kansai/KIX|오사카/간사이
名古屋|Nagoya|나고야
横滨|Yokohama|요코하마
神户|Kobe|고베
福冈|Fukuoka|후쿠오카
札幌|Sapporo|삿포로
京都|Kyoto|교토
首尔/汉城|Seoul|서울
仁川|Incheon/ICN|인천
釜山|Busan/Pusan|부산
平泽|Pyeongtaek|평택
大邱|Daegu|대구
济州|Jeju|제주
京畿道|Gyeonggi|경기도
台北/桃园|Taipei/Taoyuan/TPE|타이베이/타오위안
高雄|Kaohsiung|가오슝
基隆|Keelung|지룽
香港|Hong Kong/Hongkong/HKG|홍콩
深圳/盐田/蛇口|Shenzhen/Yantian/Shekou/SZX|선전/심천/옌톈
上海/洋山/浦东|Shanghai/Yangshan/Pudong/PVG|상하이/상해/푸둥
广州/南沙|Guangzhou/Nansha|광저우
青岛|Qingdao|칭다오/청도
天津|Tianjin|톈진
北京|Beijing/PEK|베이징/북경
厦门|Xiamen|샤먼
宁波|Ningbo|닝보
佛山|Foshan|포산
义乌|Yiwu|이우
杭州|Hangzhou|항저우
东莞|Dongguan|둥관
威海|Weihai|웨이하이
大连|Dalian|다롄
河内|Hanoi/Ha Noi|하노이
海防|Haiphong/Hai Phong|하이퐁
胡志明市/胡志明/西贡|Ho Chi Minh City/Ho Chi Minh/Saigon/HCMC|호찌민/호치민
岘港|Da Nang|다낭
金边|Phnom Penh|프놈펜
仰光|Yangon|양곤
万象|Vientiane|비엔티안
曼谷|Bangkok/BKK|방콕
林查班|Laem Chabang|램차방
清迈|Chiang Mai|치앙마이
樟宜|Changi/SIN airport|창이
吉隆坡|Kuala Lumpur/KUL|쿠알라룸푸르
槟城|Penang|페낭
巴生港|Port Klang|포트클랑
新山|Johor Bahru|조호르바루
雅加达|Jakarta|자카르타
泗水|Surabaya|수라바야
马尼拉|Manila|마닐라
宿务|Cebu|세부
悉尼/雪梨|Sydney|시드니
墨尔本|Melbourne|멜버른
布里斯班|Brisbane|브리즈번
珀斯/帕斯|Perth|퍼스
阿德莱德|Adelaide|애들레이드
堪培拉|Canberra|캔버라
奥克兰|Auckland|오클랜드
惠灵顿|Wellington|웰링턴
基督城|Christchurch|크라이스트처치
""".strip().splitlines()

_ALIASES = """
美国 美西 美东 北美 南美 欧洲 欧盟 澳洲 英伦 俄国 东南亚 中东 非洲 海外 国外 国外仓
南韩 沙特 阿联酋 南非 捷克 俄罗斯联邦 马来 新西兰 纽西兰 巴勒斯坦 刚果金 刚果布 刚果 科特迪瓦
老挝 缅甸 文莱 马尔代夫 台湾 台灣 澳門 南美洲 英国本土 亚太
미국 미주 중국 한국 해외 외국 유럽 영국 호주 동남아 북미 중동 남미 튀르키예 터키 남아공 러시아 사우디
USA UK UAE EU NZ America Korea Turkey Czechia Macau Russia Vietnam Laos
Britain England Scotland Holland Saudi Europe Asia Africa overseas abroad LATAM GCC
""".split() + ['the us','to us warehouse','u.s.','u.s.a.','u.k.','new zealand','south africa',
               'south america','north america','south east asia','southeast asia','middle east',
               'ivory coast','cape verde','czech republic','east timor','hong kong','puerto rico']


def _build():
    names = set(_ALIASES)
    for row in REGIONS.values():
        for name in row:
            names.update((name,name.replace(' & ',' and '),name.replace('St. ','Saint ')))
    for row in HUBS:
        for language in row.split('|'):
            names.update(language.split('/'))
    local,latin = set(),set()
    for name in names:
        word = unicodedata.normalize('NFKC',name).casefold()
        if re.search('[a-z]',word):
            latin.add(re.escape(word))
        else:
            local.add(re.escape(word))
    # Don't recognize a short hub code inside an unrelated English word.
    return re.compile('|'.join(sorted(local))),re.compile(
        r'(?<![a-z])(?:'+'|'.join(sorted(latin))+r')(?![a-z])')


_LOCAL, _LATIN = _build()


def contains(text):
    return bool(_LOCAL.search(text) or _LATIN.search(text))
