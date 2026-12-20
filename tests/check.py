import http.client
import os
from contextlib import closing
import json
from pathlib import Path
import re
import socket
import sqlite3
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler
from unittest.mock import patch
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'tests'))
import testenv
sys.path.insert(0, str(ROOT / "app"))
import core
import desk
import feeds
import mcp
import ports
import storage

PROFILES = core.decode((ROOT/'profiles.json').read_text('utf-8'))
SAMPLE = core.decode((ROOT/'examples/selection.json').read_text('utf-8'))
ROWS = core.parse((ROOT/'examples/items.csv').read_text('utf-8'),'csv')
RSS = b'<rss version="2.0"><channel><item><title>GEO quote</title><guid>1</guid><pubDate>Tue, 01 Sep 2026 12:00:01 GMT</pubDate></item></channel></rss>'
ATOM = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>AI search</title><summary>Looking for help</summary><id>a</id><link href="https://example.invalid/1"/><published>2026-08-11T00:00:00Z</published></entry></feed>'


class Db(unittest.TestCase):
    def setUp(self):
        self.db = core.database(':memory:')
        self.addCleanup(self.db.close)
        core.create(self.db,'one',core.task_config(PROFILES,'geo'))
        core.create(self.db,'two',core.task_config(PROFILES,'logistics'))

    def add(self, rows, task='one'):
        return core.ingest(self.db,task,rows,'json','synthetic')


class Review(Db):
    def test_industry_conflicts(self):
        import industry
        samples = ['招聘外包怎么收费','채용 대행 비용 얼마인가요','We are hiring engineers and need a headhunter']
        proposal = dict(business='recruit',topics=['招聘外包','채용 대행','headhunter'])
        cfg = industry.configure(PROFILES,proposal)
        self.assertEqual([r['status'] for r in industry.preview(cfg,samples)['items']],['pending']*3)
        for topic in ['招聘外包','채용 대행','HIRING agency']:
            cfg = industry.configure(PROFILES,dict(proposal,topics=[topic]))
            self.assertEqual(cfg['exclude'],['we offer'])
        cfg = industry.configure(PROFILES,dict(proposal,topics=['预算分析','招商加盟','我司业务','软件外包']))
        for key,word in [('buyer','预算'),('promotion','招商'),('promotion_prefix','我司'),('intent','外包')]:
            self.assertNotIn(word,cfg[key])
        self.assertEqual(core.score(dict(text='软件外包新闻'),cfg)[0],50)
        for common in (True,False):
            with self.assertRaisesRegex(core.Problem,'topic_excluded') as err:
                industry.configure(PROFILES,dict(proposal,exclude=['招聘'],use_common=common))
            self.assertEqual((err.exception.details['topic'],err.exception.details['exclude']),('招聘外包','招聘'))
        manual = industry.configure(PROFILES,dict(proposal,topics=['猎头'],exclude=['招聘']))
        with self.assertRaisesRegex(core.Problem,'topic_excluded'):
            industry.edit(PROFILES,manual,dict(topics=(['招聘外包'],[])))
        cfg = industry.configure(PROFILES,dict(proposal,topics=['shipping'],exclude=['hip']))
        self.assertIn('hip',cfg['exclude'])

    def test_synthetic_industries(self):
        import industry
        fixtures = core.decode((ROOT/'examples/industries.json').read_text(encoding='utf-8'))
        self.assertEqual(set(fixtures),{'expo','renovation','software'})
        for name,fixture in fixtures.items():
            with self.subTest(business=name):
                cfg = industry.configure(PROFILES,dict(business=name,topics=fixture['topics']))
                core.create(self.db,name,cfg)
                groups = fixture['samples']
                samples = sum(groups.values(),[])
                self.assertGreaterEqual(len(set(samples)),20)
                result = industry.preview(cfg,samples)['items']
                scores = {k:[r['score'] for text,r in zip(samples,result) if text in group]
                          for k,group in groups.items()}
                self.assertLessEqual(max(scores['chat']),50)
                self.assertGreaterEqual(min(scores['customer']),max(scores['chat']))
                self.assertGreater(min(scores['customer']),max(scores['seller']))
                self.assertTrue(all(r['status']=='pending' for r in result[:-2]))
                self.assertEqual([r['status'] for r in result[-2:]],['unmatched','excluded'])
                rows = [dict(platform='synthetic',source_id=str(i),region=('KR','SG')[i%2],text=text)
                        for i,text in enumerate(samples)]
                stored = self.add(rows+[rows[0]],name)
                self.assertEqual((stored['added'],stored['duplicates'],stored['filtered']),
                                 (len(samples)-1,1,{'excluded':1}))
                page = core.search(self.db,name,limit=100)
                self.assertEqual({int(r['source_id']):r['score'] for r in page['items']},
                                 {i:r['score'] for i,r in enumerate(result[:-2])})

    def test_industry_trial(self):
        import industry
        proposal = dict(business='expo',topics=['展会搭建','booth construction','부스 시공'])
        samples = ['展会搭建报价','we provide booth construction','부스 시공','预算','招聘展会搭建']
        cfg = industry.configure(PROFILES,proposal)
        report = industry.preview(cfg,samples)
        self.assertEqual([r['score'] for r in report['items']],[100,0,50,50,50])
        self.assertEqual([r['status'] for r in report['items']],['pending']*3+['unmatched','excluded'])
        self.assertEqual(report['items'][4]['matches']['exclude'],['招聘'])
        self.assertNotIn('we provide booth construction',str(report))
        self.assertFalse(report['warnings'])
        cfg = industry.configure(PROFILES,dict(proposal,use_common=False,discard_unmatched=True))
        self.assertEqual(industry.preview(cfg,samples)['items'][3]['status'],'off_topic')
        self.assertEqual(core.score(dict(text=samples[1]),cfg)[0],50)
        cfg = industry.configure(PROFILES,dict(proposal,topics=['展','服务','公司','预算','招聘'],buyer=['预算']))
        self.assertTrue({'short','generic','overlap','missing_languages'} <=
                        {w['code'] for w in industry.preview(cfg,samples)['warnings']})
        broad = ['咨询','项目','合作','consulting','inquiry','project','cooperation','collaboration','상담','문의','프로젝트','협력','협업']
        cfg = industry.configure(PROFILES,dict(proposal,topics=broad))
        self.assertEqual(set(broad),{w['term'] for w in industry.warnings(cfg) if w['code']=='generic'})
        for key,topics,n,defaults in [('intent',['软件外包'],101,74),('promotion',['展会'],101,83),
                                      ('exclude',['招聘外包'],101,1),('buyer',['展会'],101,82),('topics',[],101,0)]:
            opts = dict(proposal,topics=topics)
            opts[key] = ['extra '+str(i) for i in range(n)]
            with self.assertRaisesRegex(core.Problem,'invalid_terms') as err:
                industry.configure(PROFILES,opts)
            details = err.exception.details
            self.assertEqual((details['field'],details['defaults'],details['available']),(key,defaults,100))
        for bad in ['a'*65,'','<script>',False,'a@b.invalid','微信:abcd1234','010-1234-5678','=x','\u202eabc']:
            with self.assertRaises(core.Problem):
                industry.configure(PROFILES,dict(proposal,topics=[bad]))
            if bad!='a'*65:
                with self.assertRaises(core.Problem):
                    industry.preview(cfg,[bad])
        for bad in [[],['x']*101,'x',None]:
            with self.assertRaises(core.Problem):
                industry.configure(PROFILES,dict(proposal,topics=bad))
        for bad in [[],['a'*4001],['a']*501]:
            with self.assertRaises(core.Problem):
                industry.preview(cfg,bad)
        with self.assertRaises(core.Problem):
            industry.configure(PROFILES,dict(proposal,business='geo'))

    def test_speaker_direction(self):
        import csv
        import industry
        cfg = industry.configure(PROFILES,dict(business='local',topics=['sampletopic']))
        # Both reference columns are actual 4fe2c56 scores for this profile.
        with (ROOT/'examples/speaker_cases.csv').open(encoding='utf-8',newline='') as rows:
            for row in csv.DictReader(rows):
                for field,prefix in [('own',''),('keyword','sampletopic ')]:
                    text = prefix+row['message']
                    with self.subTest(mode=field,text=text):
                        value,why = core.score(dict(text=text,own_ad=not prefix),cfg)
                        if row['label']=='seller':
                            self.assertLessEqual(value,int(row[field]))
                            self.assertLess(value,100)
                            self.assertTrue(why.get('promotion'))
                        else:
                            self.assertGreaterEqual(value,int(row[field]))
                            self.assertNotIn('promotion',why)
                        self.assertEqual(value,sum(why['points'].values()))
        for text in ('需要扩大客户量吗，我们是专业团队','老板想不想看看我们的服务',
                     'Are you interested in trying my product?','Would you like more clients? I run an agency',
                     '필요하신가요? 저희 업체에서 진행합니다'):
            score,why = core.score(dict(text=text,own_ad=True),cfg)
            self.assertIn('promotion',why,text)
            self.assertLess(score,100)
        for text in ('你们需要我先交定金吗','Does your team need anything from me?',
                     '귀사에 견적을 요청하려면 뭐가 필요하신가요'):
            self.assertEqual(core.score(dict(text=text,own_ad=True),cfg)[0],100,text)
        for text in ('老板需要贷款吗','你们有需求吗','Are you looking for a cleaner?',
                     'Would you like help?','보험 필요하신가요'):
            score,why = core.score(dict(text=text,own_ad=True),cfg)
            self.assertEqual(score,50,text)
            self.assertNotIn('promotion',why)
        for term in cfg['offer']:
            for query in ('{}到哪天','How long is {} valid','{} 언제까지예요'):
                for prefix in ('','sampletopic '):
                    score,why = core.score(dict(text=prefix+query.format(term),own_ad=not prefix),cfg)
                    self.assertEqual(score,100,query.format(term))
                    self.assertNotIn('promotion',why)
        for question in ('几个','几年','哪天','到哪天','多久','什么时候','怎么','언제','몇','어디','얼마'):
            score,why = core.score(dict(text='限时优惠 '+question,own_ad=True),cfg)
            self.assertEqual(score,100,question)
        previous = dict(cfg,patterns=['speaker-v1'])
        self.assertEqual(core.score(dict(text='我们提供短信群发，要吗',own_ad=True),previous)[0],100)
        self.assertEqual(core.score(dict(text='名额有限是剩几个',own_ad=True),previous)[0],0)

    def test_speakers(self):
        import industry
        clean = industry.configure(PROFILES,dict(business='clean',topics=['保洁','cleaning','청소']))
        for cfg,topic in [(clean,'cleaning'),(core.config(self.db,'one'),'GEO'),(core.config(self.db,'two'),'shipping')]:
            for term in cfg['offer']+cfg['promotion']:
                for request in ('请问你们的 {} 是什么意思吗？','Does {} apply to me?', '{} 조건이 어떻게 되나요?'):
                    for own in (True,False):
                        text = topic+' '+request.format(term)
                        value,why = core.score(dict(text=text,own_ad=own),cfg,retained=True)
                        self.assertNotIn('promotion',why,text)
                        self.assertEqual(value,100,text)
        for body in ('首单有优惠吗','可以免费上门量尺寸吗','你们是本地团队吗','明码标价吗，会不会乱收费',
                     'is same-day service available?','첫 이용 할인 되나요','想预约免费上门','I would like a free estimate',
                     '广告说首单免费上门','무료 견적 부탁드립니다','请发一下优惠活动的细则'):
            value,why = core.score(dict(text=body,own_ad=True),clean)
            self.assertNotIn('promotion',why,body)
            self.assertGreaterEqual(value,50)
        for body in ('保洁首单立减，欢迎预约','We provide cleaning. Book now!','청소 전문업체입니다. 문의하세요'):
            for own in (True,False):
                value,why = core.score(dict(text=body,own_ad=own),clean)
                self.assertIn('promotion',why)
                self.assertLess(value,100)

    def test_transport_destinations(self):
        cfg = core.config(self.db,'two')
        def state(text,profile=cfg):
            result = core.score(dict(text=text),profile)
            return core.initial_status(result[1])
        for text in ('200套灯具到利马','发车去阿拉木图走哪边','几台仪器飞奥斯陆多少天',
                     '目的港达累斯萨拉姆，能做完税价么','往哈萨克斯坦每月固定十票',
                     '样衣装柜去蒙得维的亚','到马耳他有渠道么','去科特迪瓦怎么装货',
                     'Get 32 lamps to Accra','Twenty cases going to Glasgow',
                     'Coffee machines by air to Tallinn','Need 3 skids over to Brisbane',
                     '정기 물량 카자흐스탄행','폴란드 창고로 납품','콜롬비아로 의류 250벌 보내고 싶습니다'):
            self.assertEqual(state(text),'pending',text)
        for text in ('走美国','下周去亚特兰大','3 friends going to Lima','送孩子去韩国上学','去利马旅游','去慕尼黑买两双鞋','到乌干达办签证','留学搬家去华沙','六个人去雅典',
                     '飞机到吉隆坡几点','到葡萄牙两张机票','发车去学校','给我发邮件到德国',
                     'Going to Nairobi for a vacation','Buying three watches in Brussels',
                     'Moving to Warsaw with 8 boxes','Going to the airport in Lima',
                     '밴쿠버 가는 비행기표 두 장','마닐라 여행 비용','홍콩 쇼핑하러 가요','독일 유학 이삿짐'):
            self.assertEqual(state(text),'unmatched',text)
        legacy = dict(cfg,patterns=['speaker-v1','transport-v1'])
        self.assertEqual(state('200套灯具到利马',legacy),'unmatched')
        import destinations
        self.assertEqual(len(destinations.REGIONS),257)
        for code,names in destinations.REGIONS.items():
            self.assertEqual(len(names),3,code)
            for place in names:
                self.assertTrue(destinations.contains(core.norm(place)),place)
        for row in destinations.HUBS:
            self.assertEqual(len(row.split('|')),3,row)
            for column in row.split('|'):
                for name in column.split('/'):
                    self.assertTrue(destinations.contains(core.norm(name)),name)

    def test_cross_border_sentences(self):
        for task,requests,irrelevant in [
            ('two',['家具想从佛山发到悉尼','样品三公斤寄到首尔多少钱','Got 12 pallets in Shenzhen that need to get to Dallas',
                    '부산에서 도쿄까지 보내려고 하는데요','电池出口需要哪些资料','陆运班车有舱位吗','能做门到门吗'],
                    ['去首尔的机票多少钱','我在悉尼买家具','北京寄到广州的快递怎么查','上海到广州的快递查询',
                     '移民加拿大搬家','Moving house to London','Flights to Dallas','서울에서 부산까지 출근','미국 유학 준비']),
            ('one',['大模型里我们信息是错的','AI 说我们关门了','同行被推荐我们没有','Perplexity never lists our firm',
                    '클로드에 우리 가게가 안 나와요','Kimi 推荐的公司没有我们'],
                    ['ChatGPT会员多少钱一个月','Kimi能不能读PDF','how to cancel my Perplexity subscription','클로드 어떻게 써요',
                     'ChatGPT帮我写论文引用','DeepSeek 教程','AI推荐我买哪款手机','Claude pricing for students','챗GPT 논문 요약'])]:
            cfg = core.config(self.db,task)
            for rows,expected in [(requests,'pending'),(irrelevant,'unmatched')]:
                for body in rows:
                    result=core.score(dict(text=body),cfg)
                    self.assertEqual(core.initial_status(result[1]),expected,body)

    def test_natural_requests(self):
        import industry
        cfg = industry.configure(PROFILES,dict(business='clean',topics=['保洁','cleaning','청소']))
        for text in ('上门保洁首单优惠价格','Cleaning special offer','청소 무료 견적'):
            self.assertLess(core.score(dict(text=text),cfg)[0],100)
            self.assertIn('promotion',core.score(dict(text=text),cfg)[1])
        for task,examples in [('one',['豆包里怎么让品牌被推荐','Gemini brand visibility case studies','챗지피티 검색이 안 돼요','豆包里品牌曝光能不能发个方案','AI回答里没我们品牌','챗GPT에 안 떠요']),
                              ('two',['深圳到洛杉矶一个柜多少','中韩专线多久到','FBA头程能走吗','LCL rates','통관 견적','英国专线报价','韩国寄快递到北京怎么收费','国际快递可以寄电池吗','20 GP rate','海派到美国时效'])]:
            for text in examples:
                self.assertEqual(core.score(dict(text=text),core.config(self.db,task))[0],100,text)
        for text in ('柜','衣柜多少钱','电话专线','快递','快递柜多少钱','旅游专线怎么走','国际快递招聘','快递到哪了','快递到家了','快递到了没','衣柜整柜定制多少钱','快递到楼下了'):
            r = core.score(dict(text=text),core.config(self.db,'two'))
            self.assertTrue(r=='excluded' or core.initial_status(r[1])=='unmatched',text)

    def test_shared_signals(self):
        for key,digest in [('geo','eb162c160fc186799b9c25fe738e85eb88580b96ccf3bf981baf6ae2bb18256d'),
                           ('logistics','b129769fed01af8484fdf74c8c3742de66ffca7134d2fc8326b75db81eec6c34')]:
            self.assertEqual(core.digest(core.task_config(PROFILES,key)),digest)
        legacy = dict(topics=['展会搭建'],intent=['询价','quote','견적'],exclude=[])
        rows = [dict(text=x.replace('X','展会搭建')) for x in
                ('X预算','想换一家X','X budget','X 예산','X','我们提供X','X欢迎咨询','we provide X','X 전문업체')]
        for opts,expected in [({},[50]*9),({'use_common':True},[100]*4+[50]+[0]*4)]:
            cfg = core.task_config(dict(PROFILES,expo=dict(legacy,**opts)),'expo')
            self.assertEqual([core.score(row,cfg)[0] for row in rows],expected)

    def test_buyer_questions_versus_service_offers(self):
        examples={
            'one':(
                ('有推荐的GEO服务商吗','谁可以代做GEO','AI搜索能代做吗','请帮我做GEO优化',
                 'GEO代运营有人接吗','GEO代做有吗','GEO 대행사 소개 부탁드립니다',
                 'AI검색 최적화 해주실 분?','GEO 해 주실 분 계시나요?'),
                ('GEO专业团队，欢迎私信','可承接GEO优化','AI搜索培训班，想学的联系我',
                 'Our team provides GEO audits','I provide AI search services',
                 'DM me for a GEO quote','GEO 전문 대행사입니다. 견적 문의주세요')),
            'two':(
                ('海运到纽约怎么报价','空运有推荐的渠道吗','哪里能找到海运代理',
                 '国际物流有便宜的吗','Air freight rate? DM me','해상운송 해주실분 계신가요'),
                ('海运专线，欢迎询价','我司做空运，运费按公斤计算','We ship worldwide. DM for shipping rates',
                 'Freight forwarding. Get a quote today.', '포워딩 전문회사입니다. 운임 문의주세요'))}
        for task,(requests,ads) in examples.items():
            cfg=core.config(self.db,task)
            for body in requests+ads:
                with self.subTest(body=body):
                    value,why=core.score(dict(text=body),cfg)
                    if body in requests:
                        self.assertEqual(value,100)
                        self.assertNotIn('promotion',why)
                    else:
                        self.assertTrue(why.get('promotion'))
                        self.assertLess(value,100)

    def test_provider_prefix_requires_direct_topic_and_preserves_boundaries(self):
        base=dict(topics=['geo'],intent=['quote'],exclude=[])
        cfg=core.task_config({'x':dict(base,promotion_prefix=['我司','we do'])},'x')
        for text,phrase in [('我司GEO优化','我司geo'),('我司  ＧＥＯ','我司 geo'),
                            ('We do GEO','we do geo')]:
            value,why=core.score(dict(text=text),cfg)
            self.assertEqual((value,why['promotion']),(0,[phrase]))
        for text in ('我司需要GEO','我司是工厂，问一下GEO','we do not sell GEO',
                     'we do geography and read about GEO','awe do GEO','we do'):
            value,why=core.score(dict(text=text,context='GEO'),cfg)
            self.assertNotIn('promotion',why)
        self.assertEqual(core.score(dict(text='我司GEO'),core.task_config({'x':base},'x'))[0],50)

    def test_service_following_a_provider_introduction(self):
        for task,phrases in [('one',('我们做GEO优化，价格可谈','我司 AI搜索推广按月报价',
                                     '我们是GEO服务商，报价透明','We do GEO for retailers. DM me for pricing.')),
                             ('two',('本公司海运到美国，运费优惠','我司空运按公斤计价',
                                     '我们公司做国际物流','We do shipping from Europe'))]:
            for body in phrases:
                with self.subTest(body=body):
                    value,why=core.score(dict(text=body),core.config(self.db,task))
                    self.assertTrue(why.get('promotion'))
                    self.assertLessEqual(value,50)

    def test_stored_promotional_debit_on_localized_detail(self):
        import views
        cases=[
            ('GEO，欢迎咨询','',0,-50,None),
            ('GEO quote from our agency','',50,-50,'inquiry_floor'),
            ('Our agency provides pricing','GEO',50,-30,'inquiry_floor'),
            ('上家说欢迎咨询，想换一家GEO服务商，求报价','',100,None,None),
            ('GEO 얼마예요? 연락주세요','',100,None,None),
        ]
        rows=[dict(platform='sample',source_id=str(i),text=text,context=context)
              for i,(text,context,*_) in enumerate(cases)]
        self.assertEqual(self.add(rows)['added'],len(rows))
        ranked=core.search(self.db,'one',order='score')
        self.assertEqual([row['id'] for row in ranked['items']],[5,4,3,2,1])
        for i,(_,_,score,debit,hint) in enumerate(cases,1):
            item=core.get(self.db,'one',i)
            self.assertEqual((item['status'],item['score']),('pending',score))
            self.assertEqual(item['reasons']['points'].get('promotion'),debit)
            for lang in views.LANGUAGES:
                t=views.labels(lang)
                detail=views.evidence_panel(t,item).split('<details>')[0]
                self.assertIn(t['points'].format(n=score),detail)
                if debit is not None:
                    self.assertIn(t['promotion']+' '+str(debit),detail)
                else:
                    self.assertNotIn(t['promotion'],detail)
                for key in ('mixed_signals','inquiry_floor'):
                    self.assertEqual(t[key] in detail,key==hint)

    def test_korean_spacing_pairs_are_frozen_literals(self):
        pairs={
            'one':('AI 검색 대행 가능한 곳을 찾습니다','AI 추천 개선 업체 추천 부탁드려요',
                   '챗GPT 노출 대행 가능할까요','GEO 다음 주 시작할 팀 구합니다',
                   'AI 검색 대행사 알아보고 있어요','GEO 맡아 주실 분 있나요'),
            'two':('국제 배송 견적 문의 드립니다','해상 운송 업체 추천 좀 해주세요',
                   '항공 운송 이번 주에 가능할까요','포워딩 대행 가능 여부가 궁금합니다',
                   '해상 운송 맡아 주실 곳 있나요','국제 배송 가능한 곳 있나요')}
        for task,phrases in pairs.items():
            cfg=core.config(self.db,task)
            for text in phrases:
                for body in (text,text.replace(' ','')):
                    with self.subTest(body=body):
                        value,why=core.score(dict(text=body),cfg)
                        self.assertEqual((value,core.initial_status(why)),(100,'pending'))
                        self.assertNotIn('promotion',why)
            # No global whitespace stripping, particularly for custom rules.
            old=core.task_config({'old':dict(topics=['AI 검색'],intent=['추천 좀'],exclude=[])},'old')
            self.assertEqual(core.score(dict(text='AI검색추천좀'),old)[0],0)

    def test_outsourcing_and_supplier_requests(self):
        examples={
            'one':(
                '做AI搜索的联系我，这周上线','想请人代做GEO优化，给我私信',
                '谁做AI推荐？有案例的加我','GEO推广找人代运营','GEO项目外包，能接吗',
                '有做AI搜索的团队吗','找个GEO服务商合作','求靠谱的ChatGPT品牌优化团队',
                'Can someone run a GEO audit for my store?',
                'Want to hire an AI search consultant. DM me.',
                'Any good GEO agencies in Seoul?', 'Who can improve our AI visibility?',
                'GEO업체추천 부탁드립니다','AI 검색 운영을 맡길 곳이 있나요?',
                'GEO 대행 가능한 곳 알려 주세요','GEO 업체 구해요'),
            'two':(
                '做货代的私信我，下个月发货','想找靠谱的海运公司','空运代理能接吗',
                '国际物流找人帮忙清关','有做中韩海运的吗？','求靠谱货代，急用',
                'Who can handle customs for international shipping?',
                'Can someone arrange air freight to Sydney?',
                'Any good freight agents? Message me.',
                '포워딩 맡기고 싶습니다','항공 운송 업체 추천 좀 해 주세요',
                '해상 운송 대행 가능할까요?','국제 배송 업체 찾아요')}
        for task,phrases in examples.items():
            cfg=core.config(self.db,task)
            for body in phrases:
                with self.subTest(body=body):
                    value,why=core.score(dict(text=body),cfg)
                    self.assertEqual(value,100)
                    self.assertEqual(core.initial_status(why),'pending')
                    self.assertNotIn('promotion',why)

    def test_price_inquiries_survive_contact_directions(self):
        examples={
            'one':(
                'GEO代做一个月什么价，联系我','AI推荐如何收费？有空加我',
                'GEO优化报个价，低价优先','AI搜索费用大概多少？请私信',
                'What would a GEO audit cost? Inbox me.',
                'AI visibility price for a small store? DM us.',
                'Can you send me your AI search rates?',
                'GEO 가격 궁금합니다. 연락주세요','AI 검색 얼마예요? 문의 주세요',
                'AI 추천 요금 알려 주세요'),
            'two':(
                '寄到釜山走海运多少钱，最好私信','国际物流到英国怎么计费？',
                '急着走空运，给个价吧','集装箱到港费用怎么算，联系我',
                '低价货代有吗？麻烦报个价','How much for air freight? DM me',
                'What are the shipping costs to Berlin? Contact us.',
                'Container shipping pricing for two pallets?',
                '포워딩 비용 알려주세요','해상 운송 가격 문의합니다. 연락 주세요',
                '국제 배송 단가 궁금해요. 문의주세요')}
        for task,phrases in examples.items():
            cfg=core.config(self.db,task)
            for body in phrases:
                with self.subTest(body=body):
                    value,why=core.score(dict(text=body),cfg)
                    self.assertEqual(value,100)
                    self.assertNotIn('promotion',why)
                    self.assertEqual(sum(why['points'].values()),100)

    def test_provider_introductions_and_invitations(self):
        examples={
            'one':(
                '我司提供GEO优化，按月报价','我们公司专做AI搜索优化','本公司主营GEO推广',
                '想提升ChatGPT曝光就找我们','GEO实操训练营，今天开放报名',
                '我们承接企业GEO，案例可看','我司专注于AI推荐优化','我们提供AI 搜索诊断服务',
                'Our agency delivers GEO audits','We help retailers with AI visibility',
                'Our GEO services are now available. Book a call.',
                'Join our GEO workshop','We specialize in AI search. Ask for pricing.',
                'AI 검색 전문 업체입니다','GEO 최적화 해드립니다','AI 추천 교육 수강생 모집',
                '지금 신청하세요. GEO 실전 강의','GEO 견적 상담환영'),
            'two':(
                '我司承接中韩海运','本公司专业经营国际物流','我们公司主营跨境运输',
                '做空运就找我们，天天发货','我司可提供美线空运运费表',
                'We handle container shipping worldwide','Our agency arranges freight to Europe',
                'We provide air freight. Get your free quote.',
                'We are a freight forwarder in Seoul','We help brands manage shipping',
                '해상 운송 전문입니다','국제 배송 대행해 드립니다','항공 운송 서비스 제공합니다',
                '포워딩 운임 상담받으세요','국제 배송 견적 신청하세요')}
        for task,phrases in examples.items():
            cfg=core.config(self.db,task)
            for body in phrases:
                with self.subTest(body=body):
                    value,why=core.score(dict(text=body),cfg)
                    self.assertEqual(core.initial_status(why),'pending')
                    self.assertTrue(why.get('promotion'))
                    self.assertLess(why['points']['promotion'],0)
                    self.assertLessEqual(value,50)
                    self.assertEqual(sum(why['points'].values()),value)

    def test_company_as_buyer_is_not_a_pitch(self):
        for task,topic in [('one','GEO'),('two','海运')]:
            cfg=core.config(self.db,task)
            for body in ('我们公司要做'+topic,'我司需要'+topic,'本公司想找一家做'+topic+'的服务商',
                         '我司正在寻找'+topic+'团队','我司是工厂，想找'+topic+'服务商',
                         '我们是品牌方，需要'+topic+'服务','我们公司有'+topic+'需求，请联系我'):
                with self.subTest(body=body):
                    value,why=core.score(dict(text=body),cfg)
                    self.assertEqual(value,100)
                    self.assertNotIn('promotion',why)

    def test_shared_vocabulary_does_not_imply_a_pitch(self):
        for task,topic in [('one','GEO'),('two','shipping')]:
            cfg=core.config(self.db,task)
            # Contact directions, price labels and service nouns are two-sided.
            for phrase in ('私信','加我','联系我','承接','培训班','报价透明','低价','特价','代做',
                           'contact me','dm me','inbox me','contact us','dm us','best rates',
                           'free consultation','free quote','free course','무료 상담','문의 주세요',
                           '문의주세요','연락주세요','연락 주세요','특가','최저가','双清包税'):
                with self.subTest(task=task,phrase=phrase):
                    value,why=core.score(dict(text=topic+' '+phrase),cfg)
                    self.assertNotIn('promotion',why)
                    self.assertGreaterEqual(value,50)
            for invitation in ('欢迎咨询','免费领取','dm us for a demo','contact us for details',
                               'book a free consultation','상담 환영','문의하세요'):
                value,why=core.score(dict(text=topic+' '+invitation),cfg)
                self.assertTrue(why.get('promotion'),invitation)
                self.assertLess(value,50,invitation)

    def test_demand_floor_in_body_and_context(self):
        profile=dict(topics=['service'],intent=['cost'],buyer=['seeking'],
                     promotion=['call us','our team'],exclude=[])
        cfg=core.task_config({'demo':profile},'demo')
        for location,base in [('body',50),('context',30),('neither',0)]:
            for phrase in ('','cost','seeking','seeking cost'):
                for pitch in ('','call us','our team call us'):
                    with self.subTest(location=location,phrase=phrase,pitch=pitch):
                        row=dict(text=' '.join(('service' if base==50 else '',phrase,pitch)),
                                 context='service' if base==30 else '')
                        score,why=core.score(row,cfg)
                        expected=base+(50 if phrase else 0)
                        if pitch:
                            floor=50 if base and phrase else 0
                            expected=max(floor,expected-(15 if 'seeking' in phrase else 50))
                        self.assertEqual(score,expected)
                        self.assertEqual(sum(why['points'].values()),expected)
                        self.assertEqual(core.initial_status(why),'pending' if base else 'unmatched')

    def test_ambiguous_needs_do_not_override_a_pitch(self):
        for task,topic in [('one','GEO'),('two','freight')]:
            cfg=core.config(self.db,task)
            def value(body):
                return core.score(dict(text=body),cfg)[0]
            self.assertEqual(value('Need '+topic+'? Contact us for a quote'),50)
            self.assertEqual(value('需要'+topic+'吗？欢迎咨询'),50)
            self.assertEqual(value(topic+' 필요하세요? 문의하세요'),50)
            self.assertGreater(value('What is the price for '+topic+'?'),50)
            self.assertGreater(value('We need '+topic+'. Contact me'),50)
            self.assertGreater(value('我们需要'+topic+'，联系我'),50)
            self.assertGreater(value(topic+' 필요합니다. 연락 주세요'),50)

    def test_directional_language_in_quotes_and_consultations(self):
        for task,topic in [('one','GEO'),('two','shipping')]:
            cfg=core.config(self.db,task)
            for body in ('Could I get a free quote for '+topic+'?',topic+' 업체 추천해 주세요',
                         topic+' agency recommendations?',topic+' 想找服务团队'):
                self.assertGreater(core.score(dict(text=body),cfg)[0],50,body)
            for body in (topic+' quote, book a free consultation', topic+' 견적 상담 환영',
                         topic+' 询价，欢迎洽谈'):
                self.assertEqual(core.score(dict(text=body),cfg)[0],50,body)

    def test_logistics_ranking(self):
        cfg = core.config(self.db,'two')
        for body in ('海运下周出货','Need freight this week','국제 배송 업체를 찾고 있어요'):
            self.assertGreater(core.score(dict(text=body),cfg)[0],50,body)
        for body in ('海运运费低价，私信','Freight rates, contact us','국제 배송 운임 특가'):
            value, why = core.score(dict(text=body),cfg)
            self.assertEqual(core.initial_status(why),'pending')
            self.assertNotIn('promotion',why,body)
            self.assertEqual(value,100,body)
        self.assertEqual(core.score(dict(text='海运申请报价已取消'),cfg)[0],50)

    def test_geo_ranking(self):
        cfg = core.config(self.db,'one')
        for body in ('GEO怎么收费，有案例吗','有没有做大模型推荐排名的团队，预算5万',
                     '我们公司在deepseek里搜不到，怎么解决','Need a GEO agency this week',
                     'AI 검색 업체를 찾고 있습니다'):
            self.assertGreater(core.score(dict(text=body),cfg)[0],50,body)
        for body in ('本公司专业GEO优化，报价透明，欢迎咨询','学会GEO怎么做，月入过万，私信领资料',
                     '承接GEO优化，价格低，量大从优','DM us for GEO pricing','AI 검색 견적 상담 환영'):
            self.assertIn(core.score(dict(text=body),cfg)[0],(0,50),body)
        mixed = '之前找的公司说报价透明，结果没效果，想换一家'
        self.assertEqual(core.score(dict(text=mixed,context='GEO'),cfg)[0],80)
        self.assertEqual(core.score(dict(text=mixed),cfg)[0],50)
        mixed = '原来的广告写着欢迎咨询，现在想换服务商'
        self.assertEqual(core.score(dict(text=mixed,context='GEO'),cfg)[0],80)
        self.assertEqual(core.score(dict(text=mixed),cfg)[0],50)

    def test_promotion_penalty_and_mixed_evidence(self):
        old = dict(topics=['geo'],intent=['quote'],exclude=['hiring'])
        def rank(text, profile, **kwargs):
            cfg = core.task_config({'x':profile},'x',**kwargs)
            return core.score(dict(text=text),cfg)
        new = dict(old,promotion=['free quote'],buyer=['need'])
        ad = 'geo free quote'
        self.assertEqual(rank(ad,old)[0],100)
        self.assertEqual(rank(ad,new)[0],rank('geo',new)[0])
        self.assertEqual(rank('geo need',new)[0],100)
        self.assertEqual(rank('geo need quote',new)[0],100)
        self.assertEqual(rank('geo need free quote',new)[0],85)
        self.assertEqual(rank('geo needless free quote',new)[0],50)
        for body in (ad,'need '+ad,'free quote'):
            value, why = rank(body,new)
            self.assertEqual(why['promotion'],['free quote'])
            self.assertEqual(sum(why['points'].values()),value)
            self.assertGreaterEqual(value,0)
            self.assertLess(why['points']['promotion'],0)
        self.assertEqual(rank('free quote',new,discard_unmatched=True),'off_topic')
        self.assertEqual(rank('hiring '+ad,new),'excluded')

    def test_optional_ranking_terms(self):
        base = dict(topics=['geo'], intent=['quote'], exclude=[])
        for key in ('promotion', 'buyer', 'promotion_prefix'):
            cfg = core.task_config({'x':dict(base, **{key:[' Free ', 'free']})}, 'x')
            self.assertEqual(cfg[key], ['free'])
            for bad in ('x', [''], ['x']*101, ['x'*65]):
                with self.assertRaises(core.Problem):
                    core.task_config({'x':dict(base, **{key:bad})}, 'x')
        self.assertNotIn('promotion',core.task_config({'x':base},'x'))

    def test_profiles_and_evidence(self):
        self.assertEqual(self.add(ROWS)['added'],4)
        self.assertEqual(self.add(ROWS,'two')['added'],4)
        self.assertEqual(core.get(self.db,'one',1)['evidence']['heat'],0)
        self.assertEqual(core.get(self.db,'one',1)['published_utc'],'2026-05-12T23:00:00+00:00')
        self.assertEqual(core.get(self.db,'one',2)['reasons']['points'],dict(topics=0,context=30,intent=50))
        self.assertEqual(core.search(self.db,'one',minimum=90)['total'],1)
        self.assertEqual(core.search(self.db,'two',region='kr')['total'],1)
        self.assertEqual(core.search(self.db,'one',since='2026-05-13T00:00:00Z')['total'],0)
        self.assertEqual(core.search(self.db,'one',limit=1,offset=1)['items'][0]['score'],80)
        with self.assertRaises(core.Problem):
            core.get(self.db,'two',1)

    def test_intent_ignore_is_local_to_a_single_literal_span(self):
        def rule(intent, phrases, **options):
            p = dict(topics=['GEO'],intent=[intent],exclude=[],intent_ignore=phrases)
            return core.task_config({'test':p},'test',**options)

        def scored(cfg, text):
            return core.score({'text':'GEO '+text},cfg)

        cfg = rule('quote',['old quote','closed quote','quote received'])
        for text, expected in [('ＯＬＤ   QuoTe',50),('old quote and closed quote',50),
                               ('old quote, quote',100),('quote received, quote received',50),
                               ('xold quote',100),('old quoted',50),('quote unquoted',100)]:
            with self.subTest(text=text):
                self.assertEqual(scored(cfg,text)[0],expected)
        # Never merge neighbouring exceptions or split new words at the mask.
        self.assertEqual(scored(rule('甲乙丙',['甲乙','乙丙']),'甲乙丙')[0],100)
        self.assertEqual(scored(rule('乙乙',['乙乙乙']),'乙乙乙乙')[0],50)
        self.assertEqual(scored(rule('乙乙',['甲乙乙']),'甲乙乙乙')[0],100)
        self.assertEqual(scored(rule('quote',['un']),'unquote')[0],50)
        self.assertEqual(scored(rule('quote',['old .* quote']),'old new quote')[0],100)
        self.assertEqual(scored(rule('quote',['old quote'],block=['quote']),'old quote'),'blocked')
        self.assertEqual(scored(rule('quote',['old quote'],triggers=['quote']),'old quote')[0],50)
        self.assertEqual(scored(dict(cfg,exclude=['quote']),'old quote'),'excluded')
        self.assertEqual(scored(rule('geo',['geo']),'')[0],50)

    def test_optional_intent_ignore_is_stored_and_bounded(self):
        import rescore
        legacy = rescore.profile(core.task_config(PROFILES,'logistics'))
        legacy.pop('intent_ignore')
        old = core.task_config({'logistics':legacy},'logistics')
        core.create(self.db,'old',old)
        item = dict(SAMPLE,text='已取消海运申请报价。',context='')
        for task, score in [('old',100),('two',50)]:
            self.assertEqual(self.add([item],task)['added'],1)
            self.assertEqual(core.search(self.db,task)['items'][0]['score'],score)
            self.assertEqual(self.add([item],task)['duplicates'],1)
        self.assertNotIn('intent_ignore',core.config(self.db,'old'))
        self.assertEqual(core.config(self.db,'two')['intent_ignore'],['申请报价'])
        for malformed in (None,'abc',{},[''],[False],['a'*65],['x']*101):
            with self.assertRaises(core.Problem):
                core.task_config({'custom':dict(legacy,intent_ignore=malformed)},'custom')
        with self.assertRaisesRegex(core.Problem,'invalid_profile'):
            core.task_config({'custom':dict(legacy,typo=[])},'custom')

    def test_fractional_precision_and_time_ranges(self):
        rows=[]
        for i in range(1,7):
            value='2026-05-13T00:00:00.'+'123456'[:i]+'+01:30'
            expected='2026-05-12T22:30:00.'+'123456'[:i].ljust(6,'0')+'+00:00'
            self.assertEqual(core.instant(value),expected)
            rows.append(dict(SAMPLE, published=value,source_id=str(i)))
        self.assertEqual(self.add(rows)['added'],6)
        filtered=core.search(self.db,'one',since='2026-05-12T22:30:00.12Z',
                             until='2026-05-12T22:30:00.12345Z',order='time')
        self.assertEqual([row['source_id'] for row in filtered['items']],['4','3','2'])
        self.assertEqual(filtered['items'][0]['published'],rows[3]['published'])
        for suffix in ('Z ','.1','.１２Z','.1234567Z','.Z','.12+24:00','.12+01:60'):
            with self.assertRaises(core.Problem):
                core.instant('2026-05-13T12:30:00'+suffix)

    def test_multiline_deduplication_and_control_boundaries(self):
        rows=core.parse('platform,source_id,text,context\r\n'
                        'fixture,multi,"GEO quote\r\nmore","line1\r\nline2"\r\n','csv')
        self.assertEqual(self.add(rows)['added'],1)
        item=core.get(self.db,'one',1)['evidence']
        self.assertEqual((item['text'],item['context']),('GEO quote\nmore','line1\nline2'))
        self.assertEqual(self.add([item])['duplicates'],1)
        for bad in [dict(text='GEO\rtest'),dict(text='GEO\r\r\nbad'),
                    dict(url='https://example.invalid/a\r\nb'),dict(context='GEO\r')]:
            with self.assertRaises(core.Problem):
                self.add([dict(SAMPLE,**bad)])

    def test_screening(self):
        cfg = core.task_config(PROFILES,'geo',['nz'],['looking for'],['abc'],['xyz'],discard_unmatched=True)
        core.create(self.db,'strict',cfg)
        rows = [SAMPLE,dict(SAMPLE,region="CA"),dict(SAMPLE,alias="abc"),dict(SAMPLE,alias="xyz"),
                dict(SAMPLE,text="GEO"),dict(SAMPLE,text="looking for geography books")]
        self.assertEqual(self.add(rows,'strict')['filtered'],dict(region=1,blocked=2,trigger=1,off_topic=1))
        with self.assertRaises(core.Problem):
            core.create(self.db,'strict',cfg)

    def test_author_work_and_arrival(self):
        url = 'https://example.invalid/Post'
        first = dict(SAMPLE,author_ref='channel_a',url=url,source_id='c1',published='2026-05-01T02:00:00Z')
        second = dict(first,source_id='c2',published='2026-05-01T03:00:00Z')
        third = dict(second,source_id='c3',url=url.lower())
        self.add([first,second,third])
        self.assertEqual(core.search(self.db,'one',work_url=url)['total'],2)
        self.assertEqual(core.search(self.db,'one',author_ref='channel_a')['total'],3)
        self.assertEqual(core.search(self.db,'one',author_ref='other')['total'],0)
        params=dict(work_url=url,author_ref='channel_a',limit=1,order='arrival')
        page=core.search(self.db,'one',**params)
        self.assertEqual(page['next_after_id'],1)
        self.assertEqual(core.search(self.db,'one',after_id=page['next_after_id'],**params)['next_after_id'],2)
        self.assertEqual(core.search(self.db,'one',after_id=2,**params)['total'],0)
        self.assertEqual(core.search(self.db,'one',since=first['published'],until=second['published'])['total'],1)
        with self.assertRaisesRegex(core.Problem,'invalid_window'):
            core.search(self.db,'one',since=second['published'],until=first['published'])

    def test_search_fields(self):
        self.add([dict(SAMPLE,alias="Synthetic",bio="export")])
        self.assertEqual(core.search(self.db,'one',query="ai",alias="the",bio='EXP',platform='EXAMPLE')['total'],1)
        self.assertEqual(core.search(self.db,'one',query="' OR 1=1 --")['total'],0)
        with self.assertRaises(core.Problem):
            core.search(self.db,'one',limit=-1)

    def test_versions_and_review(self):
        self.add([SAMPLE])
        core.review(self.db,'one',[1],'approved','ok')
        self.assertEqual(self.add([dict(SAMPLE,text='  '+SAMPLE['text'].upper())])['duplicates'],1)
        self.assertEqual(self.add([dict(SAMPLE,text=SAMPLE['text']+' updated')])['added'],1)
        self.assertEqual(core.get(self.db,'one',1)['status'],'approved')
        with self.assertRaises(core.Problem):
            core.review(self.db,'one',[2,1],'rejected')
        self.assertEqual(core.get(self.db,'one',2)['history'],[])
        core.review(self.db,'one',[1],'pending','undo','approved')
        self.assertEqual(core.get(self.db,'one',1)['history'][1]['previous'],'approved')

    def test_invalid_rollback(self):
        for change in [dict(url="http://host/path"),dict(url='https://name:pwd@localhost/'),
                       dict(url='https://example.invalid/?token=TEST'),dict(text='\x00'),dict(extra='x'),
                       dict(published='2026-06-01'),dict(published='2026-06-01T04:00:00+04:75'),dict(heat=True),dict(text='x'*4001),dict(text='\ud800')]:
            with self.assertRaises(core.Problem):
                self.add([SAMPLE,dict(SAMPLE,**change)])
        self.assertEqual(core.details(self.db,'one')['total'],0)
        for raw,fmt in [('{"a":1,"a":2}','json'),('id,id\n1,2','csv'),('[]','json')]:
            with self.assertRaises(core.Problem):
                core.parse(raw,fmt)

    def test_no_vendor(self):
        for name,spec in ports.PLATFORMS.items():
            for cap in spec['candidates']:
                with self.assertRaisesRegex(core.Problem,"adapter_not_connected"):
                    ports.platform_status(name,cap)
            with self.assertRaisesRegex(core.Problem,"unsupported_scope"):
                ports.platform_status(name,'private_messages_all')


class Protocol(Db):
    def test_assessment_tool_is_independent(self):
        self.add([SAMPLE])
        self.assertNotIn('assess',mcp.Server(self.db,'one',writable=True,allow_export=True).tools)
        with self.assertRaisesRegex(core.Problem,'exclusive_browser_session'):
            mcp.Server(self.db,'one',browser_run='x',allow_assess=True)
        server=mcp.Server(self.db,'one',allow_assess=True)
        self.assertNotIn('review',server.tools)
        spec=server.tools['assess']
        self.assertFalse(spec['annotations']['readOnlyHint'])
        self.assertIn('unverified',spec['description'])
        fields=spec['inputSchema']['properties']['items']['items']
        self.assertEqual(set(fields['required']),{'id','category','expected','reason'})
        self.assertFalse(fields['additionalProperties'])
        a=dict(id=1,category='customer',reason='Asked about pricing',expected=0)
        reply=server.call(dict(name='assess',arguments=dict(items=[a,dict(a,id=False)])))
        self.assertTrue(reply['isError'])
        self.assertEqual(json.loads(reply['content'][0]['text'])['row'],2)
        self.assertEqual(server.invoke('assess',dict(items=[a]))['updated'],1)
        self.assertEqual(server.invoke('item',dict(id=1))['assessment']['category'],'customer')

    def setUp(self):
        super().setUp()
        self.server = mcp.Server(self.db,'one')
        self.meta = {mcp.PREFIX+'protocolVersion':mcp.MODERN,mcp.PREFIX+'clientCapabilities':{}}

    def rpc(self, method, **params):
        return self.server.handle(json.dumps(dict(jsonrpc="2.0",method=method,id=1,params=params)).encode())

    def test_legacy(self):
        for version in mcp.LEGACY + ['unknown']:
            self.server = mcp.Server(self.db,'one')
            self.assertIn('error',self.rpc('tools/list'))
            reply = self.rpc('initialize',clientInfo=dict(name='test',version='1'),capabilities={},protocolVersion=version)
            self.assertEqual(reply['result']['protocolVersion'],version if version!='unknown' else mcp.LEGACY[0])
            self.assertIn('error',self.rpc('tools/list'))
            self.assertIsNone(self.server.handle(b'{"jsonrpc":"2.0","method":"notifications/initialized"}'))
            self.assertEqual(len(self.rpc('tools/list')['result']['tools']),4)
            self.assertEqual(self.rpc('ping')['result'],{})
            self.assertEqual(self.rpc('missing')['error']['code'],-32601)

    def test_result_type_and_client_metadata_are_versioned(self):
        for method, args in [('server/discover', {}), ('ping', {}), ('tools/list', {}),
                             ('tools/call', dict(name='task_info')),
                             ('tools/call', dict(name='item', arguments={'id': -1}))]:
            result = self.rpc(method, _meta=self.meta, **args)['result']
            if method in ('server/discover', 'tools/list'):
                self.assertIn(type(result.get('ttlMs')), (int, float))
                self.assertEqual(result['ttlMs'], 0)
                self.assertEqual(result.get('cacheScope'), 'private')
            else:
                self.assertTrue({'ttlMs', 'cacheScope'}.isdisjoint(result))
            self.assertEqual(result.get('resultType'), 'complete', method)
            self.assertEqual(result['_meta'][mcp.PREFIX+'serverInfo'], mcp.INFO)
        for bad in (None, {}, [], {'name':'rune'}, {'version':5,'name':'x'}):
            meta = {**self.meta, mcp.PREFIX+'clientInfo':bad}
            self.assertEqual(self.rpc('tools/list', _meta=meta)['error']['code'], -32602)
        legacy = self.rpc('initialize', protocolVersion=mcp.LEGACY[0], capabilities={},
                          clientInfo={'name':'synthetic', 'version':'1'})
        self.assertNotIn('resultType', legacy['result'])
        self.server.handle(b'{"jsonrpc":"2.0","method":"notifications/initialized"}')
        self.assertEqual(self.rpc('ping')['result'], {})
        for response in (legacy['result'], self.rpc('tools/list')['result']):
            self.assertTrue({'resultType','ttlMs','cacheScope'}.isdisjoint(response))

    def test_tool_metadata_by_protocol(self):
        for version in [mcp.MODERN, *mcp.LEGACY]:
            self.server = mcp.Server(self.db, 'one', 'synthetic', True, allow_export=True)
            params = dict(_meta=self.meta)
            if version in mcp.LEGACY:
                self.rpc('initialize', clientInfo=dict(name='test',version='1'),
                         capabilities={}, protocolVersion=version)
                self.server.handle(b'{"jsonrpc":"2.0","method":"notifications/initialized"}')
                params = {}
            listing = self.rpc('tools/list', **params)['result']['tools']
            for t in listing:
                self.assertEqual('annotations' in t, version != '2024-11-05')
            fields = {t['name']:t['inputSchema']['properties'] for t in listing}
            self.assertEqual(fields['review']['expected']['enum'],list(core.REVIEW_FROM))
            self.assertEqual(fields['review']['status']['enum'],list(core.STATES))
            self.assertEqual(fields['list_items']['status']['enum'],['', *core.REVIEW_FROM])
            self.assertCountEqual(fields['list_items']['order']['enum'], ['time','arrival','oldest','score','priority'])
            self.assertIn('douyin', fields['sources']['platform']['enum'])
            self.assertTrue(fields['sources']['capability']['enum'])
            for props in fields.values():
                for k, prop in props.items():
                    if prop['type'] == 'integer':
                        self.assertEqual((prop['minimum'],prop['maximum']),core.BOUNDS[k])
            self.assertIn('annotations', self.rpc('tools/list', _meta=self.meta)['result']['tools'][0])

    def test_tool_side_effects_and_browser_enums(self):
        tools = {**mcp.catalog(True,True,True), **mcp.handoff_catalog()}
        for name, t in tools.items():
            read = name in ('item','sources','task_info','list_items','export_approved')
            self.assertEqual(t['annotations'],dict(readOnlyHint=read, openWorldHint=False,
                destructiveHint=name not in ('add_selection',) and not read,
                idempotentHint=name not in ('add_selection','browser_next','browser_submit','browser_check')), name)
        submit = tools['browser_submit']['inputSchema']['properties']
        self.assertEqual(submit['outcome']['enum'], ['visible', *mcp.handoff.STOPS])
        self.assertEqual(submit['review']['enum'], ['permitted_nonpersonal'])
        check = tools['browser_check']['inputSchema']['properties']
        self.assertEqual(check['access']['enum'], ['public_no_login'])
        for key in ('limit','offset','minimum','after_id'):
            low, high = core.BOUNDS[key]
            for bad in (low-1, high+1):
                result = self.rpc('tools/call',name='list_items',arguments={key:bad},_meta=self.meta)
                self.assertTrue(result['result']['isError'])

    def test_modern(self):
        self.assertIn(mcp.MODERN,self.rpc('server/discover',_meta=self.meta)['result']['supportedVersions'])
        self.assertIn('tools',self.rpc('tools/list',_meta=self.meta)['result'])
        self.assertIn('error',self.rpc('tools/list'))
        self.assertEqual(self.rpc('tools/list',_meta={mcp.PREFIX+'protocolVersion':mcp.MODERN})['error']['code'],-32602)
        self.meta[mcp.PREFIX+'protocolVersion']='unknown'
        error = self.rpc('tools/list',_meta=self.meta)['error']
        self.assertEqual(error['code'], -32022)
        self.assertEqual(error['data'], dict(supported=[mcp.MODERN], requested='unknown'))
        self.assertNotIn('id', self.server.handle(b'['))

    def test_actionable_redacted_params(self):
        for name,args,key,hint in [('item',{},'id','required'),('item',{'id':None},'id','integer'),
                                   ('list_items',{'size':'private'},'size','unknown'),
                                   ('list_items',{'limit':'private'},'limit','integer'),
                                   ('review',{},'name','--allow-review')]:
            error = self.rpc('tools/call',name=name,arguments=args,_meta=self.meta)['error']
            self.assertEqual(error['code'],-32602)
            self.assertEqual(error['data']['field'],key)
            self.assertIn(hint,core.dumps(error['data']))
            self.assertNotIn('private',core.dumps(error))
        for key,value,hint in [('limit',500,'100'),('status','all','approved'),('since','2026-05-01','UTC')]:
            reply = self.server.call(dict(name='list_items',arguments={key:value}))
            data = core.decode(reply['content'][0]['text'])
            self.assertEqual(data['field'],key)
            self.assertIn(hint,data['expected'])
            self.assertNotIn(str(value),core.dumps(data))

    def test_nulls(self):
        self.server.phase='starting'
        self.server.handle(b'{"jsonrpc":"2.0","method":"notifications/initialized","params":null}')
        self.assertEqual(self.server.phase,'ready')
        self.assertIn('result',self.rpc('tools/list',_meta=None))
        self.assertFalse(self.server.call(dict(name='list_items',arguments=dict(limit=None)))['isError'])
        self.assertFalse(self.server.call(dict(name='task_info',arguments=None))['isError'])

    def test_disabled_and_invalid(self):
        for name,a in [('review',dict(id=1)),('add_selection',SAMPLE),('read_file',{}),
                       ('item',dict(id=True)),('task_info',dict(task='two')),('list_items',dict(limit='bad'))]:
            self.assertEqual(self.rpc('tools/call',name=name,arguments=a,_meta=self.meta)['error']['code'],-32602)
        for name in ('review','add_selection','browser_next'):
            with self.assertRaisesRegex(core.Problem, '^unknown_tool$'):
                self.server.invoke(name, {})
        self.assertEqual(self.server.handle(b'[')['error']['code'],-32700)
        for raw in [b'[]',b'null',b'{"jsonrpc":"2.0","method":"ping","id":true}']:
            self.assertEqual(self.server.handle(raw)['error']['code'],-32600)
        self.assertIsNone(self.server.handle(b'{"jsonrpc":"2.0","method":"tools/call"}'))

    def test_writes(self):
        self.server=mcp.Server(self.db,'one','synthetic',True)
        def run(name,a):
            return self.rpc('tools/call',name=name,arguments=a,_meta=self.meta)['result']
        with patch('socket.getaddrinfo',side_effect=AssertionError):
            self.assertFalse(run('add_selection',SAMPLE)['isError'])
            self.assertTrue(run('add_selection',dict(SAMPLE,url='',source_id='x'))['isError'])
            self.assertFalse(run('review',dict(id=1,expected='pending',status='approved'))['isError'])
            self.assertTrue(run('review',dict(id=1,expected='pending',status='approved'))['isError'])
            self.assertTrue(run('item',dict(id=-1))['isError'])
            self.assertEqual(core.details(self.db,'one')['total'],1)


class Cli(unittest.TestCase):
    def setUp(self):
        work = testenv.TemporaryDirectory(dir=ROOT,prefix='.review.')
        self.addCleanup(work.cleanup)
        self.state = work.name
        self.cmd('create','one','geo','--discard-unmatched')

    def cmd(self,*argv,data=b'',code=0):
        p = subprocess.run([sys.executable,'-I','-B','-S',str(ROOT/'run.py'),'--state',self.state,*argv],
                           capture_output=True,input=data,timeout=8)
        self.assertEqual(p.returncode,code,p.stderr)
        return p

    def test_crash_recovery_and_reconnect(self):
        folder = Path(self.state)
        path = folder/'local.sqlite'
        def crash():
            p = subprocess.run([sys.executable,'-ISB','-c',"""
import sqlite3, os, sys
db = sqlite3.connect(sys.argv[1])
db.execute('PRAGMA cache_size=1')
db.execute('PRAGMA cache_spill=1')
db.execute('BEGIN IMMEDIATE')
db.executemany("INSERT INTO history VALUES(1,'a','b','c',?)", [('x'*3000,)]*400)
os.kill(os.getpid(),9)
""",str(path)],timeout=10)
            self.assertEqual(p.returncode,9 if testenv.WINDOWS else -9)
            self.assertTrue((folder/'local.sqlite-journal').is_file())
        # Put a fault below ledger.Connection.execute, leaving real connections,
        # native file checks and SQLite's rollback of the crashed writer intact.
        calls = []
        class OldSQLite(sqlite3.Connection):
            def execute(self, sql, *args):
                calls.append(sql)
                if len(calls)==1:
                    raise sqlite3.OperationalError('attempt to write a readonly database')
                return super().execute(sql,*args)

        class Reader(storage.ledger.Connection, OldSQLite):
            pass

        before = path.read_bytes()
        crash()
        with patch.object(storage.ledger,'Connection',Reader), \
                patch.object(storage.portable,'database',wraps=storage.portable.database) as connect:
            with closing(storage.open_existing(folder,readonly=True)) as reader:
                self.assertEqual(calls[:2],['PRAGMA database_list']*2)
                self.assertEqual(reader.execute('PRAGMA query_only').fetchone()[0],1)
                self.assertEqual(reader.execute('SELECT name FROM tasks').fetchone()[0],'one')
                self.assertEqual(reader.execute('SELECT count(*) FROM history').fetchone()[0],0)
                self.assertEqual(reader.total_changes,0)
                self.assertEqual([call.args[1] for call in connect.call_args_list],['ro','rw'])
        self.assertFalse((folder/'local.sqlite-journal').exists())
        self.assertEqual(path.read_bytes(),before)
        with closing(storage.open_existing(folder,readonly=True)) as db:
            session = mcp.Server(db,'one')
            crash()
            path.chmod(0o400)
            try:
                calls.clear()
                with patch.object(storage.ledger,'Connection',Reader):
                    with self.assertRaisesRegex(core.Problem,'database_recovery_required'):
                        storage.open_existing(folder,readonly=True)
                self.assertTrue((folder/'local.sqlite-journal').is_file())
                self.assertEqual(json.loads(self.cmd('info','one',code=2).stderr)['error'],
                                 'database_recovery_required')
            finally:
                path.chmod(0o600)
            self.assertEqual(session.invoke('task_info',{})['total'],0)
            self.assertEqual(db.execute('SELECT count(*) FROM history').fetchone()[0],0)
            self.assertEqual(db.execute('PRAGMA query_only').fetchone()[0],1)
            for action in ('export','info','mcp'):
                crash()
                self.cmd(action,'one')
            with closing(storage.open_existing(folder,readonly=False)) as writer:
                with writer:
                    writer.execute('BEGIN IMMEDIATE')
                    writer.execute("UPDATE tasks SET created='later'")
                    self.assertEqual(session.invoke('task_info',{})['total'],0)
                    self.assertTrue(writer.in_transaction)
                other = mcp.Server(writer,'one',writable=True)
                if testenv.WINDOWS:
                    with self.assertRaises(PermissionError):
                        path.rename(folder/'old')
                    return
                path.rename(folder/'old')
                path.write_bytes((folder/'old').read_bytes())
                for server,name in [(session,'task_info'),(other,'review')]:
                    with self.assertRaisesRegex(core.Problem,'database_changed_reconnect'):
                        server.invoke(name,{})

    def test_resolved_export_parent(self):
        folder = Path(self.state)
        (folder/'alias').symlink_to(folder,target_is_directory=True)
        testenv.mkdir(folder/'child')
        if testenv.WINDOWS:
            with self.assertRaisesRegex(core.Problem, 'private_state_required'):
                storage.save_export(folder/'alias'/'child'/'one.json','json',b'{}')
            testenv.share(folder/'child')
            self.assertIn(b'private_state_required',self.cmd('export','one','--output',
                          str(folder/'child'/'two.json'),code=2).stderr)
            return
        storage.save_export(folder/'alias'/'child'/'one.json','json',b'{}')
        self.assertEqual((folder/'child'/'one.json').read_bytes(),b'{}')
        (folder/'child').chmod(0o755)
        result = self.cmd('export','one','--output',str(folder/'child'/'two.json'),code=2)
        self.assertIn(b'chmod 700',result.stderr)
        self.assertEqual((folder/'child').stat().st_mode & 0o777,0o755)

    def test_literal_file_paths(self):
        root = Path(self.state)
        src,dest = ('file%3Astore', 'file%3Acanary%3Fx#y') if testenv.WINDOWS else ('file:store','file:canary?x#y')
        for folder in (src, 'store', dest):
            testenv.mkdir(root/folder)
        marker = root/'canary'
        with closing(sqlite3.connect(marker.as_uri()+'?mode=rwc',uri=True)) as db:
            db.execute('CREATE TABLE marker(x)')
        before = marker.read_bytes()

        def cli(name,*args,code=0):
            p = subprocess.run([sys.executable,'-I','-B','-S',str(ROOT/'run.py'),'--state',name,*args],
                               cwd=root,capture_output=True,timeout=8)
            self.assertEqual(p.returncode,code,p.stderr)
            return json.loads(p.stdout or p.stderr)

        cli(src,'create','other','geo')
        self.assertEqual(list((root/'store').iterdir()),[])
        self.assertEqual(cli(src,'tasks'),['other'])
        cli(src,'snapshot',dest)
        self.assertEqual(cli(dest,'tasks'),['other'])
        self.assertEqual(cli(src,'snapshot',dest,code=2)['error'],'snapshot_not_empty')
        self.assertEqual(marker.read_bytes(),before)

    def test_orphan_is_not_evidence(self):
        self.cmd('select','one','--basis','synthetic',data=json.dumps(SAMPLE).encode())
        with closing(storage.open_existing(Path(self.state),readonly=True)) as reader:
            server = mcp.Server(reader,'one')
            with closing(storage.open_existing(Path(self.state),readonly=False)) as writer, writer:
                writer.execute('PRAGMA foreign_keys=OFF')
                writer.execute("DELETE FROM tasks WHERE name='one'")
            self.assertTrue(server.call(dict(name='item',arguments=dict(id=1)))['isError'])
            for args in [('show','one','1'), ('list','one')]:
                result = self.cmd(*args,code=2)
                self.assertEqual(json.loads(result.stderr)['error'],'unknown_task')
                self.assertFalse(result.stdout)

    def test_readonly_store_refuses_review(self):
        root = Path(self.state)
        for path, mode in [(root/'local.sqlite',0o400)]+([] if testenv.WINDOWS else [(root,0o500)]):
            old = path.stat().st_mode
            try:
                path.chmod(mode)
                self.assertTrue(self.cmd('mcp','one',data=b'{"jsonrpc":"2.0","method":"ping","id":1}\n').stdout)
                result = self.cmd('mcp','one','--allow-review',code=2)
                self.assertEqual(json.loads(result.stderr),dict(error='writable_database_required'))
                self.assertFalse(result.stdout)
            finally:
                path.chmod(old)
        self.cmd('mcp','one','--allow-review')

    def test_review_reports_lock_and_permission_changes(self):
        folder = Path(self.state)
        with closing(storage.open_existing(folder,readonly=False)) as db, \
                closing(storage.open_existing(folder,readonly=False)) as other:
            server = mcp.Server(db,'one',writable=True)
            args = dict(name='review',arguments=dict(id=1,expected='pending',status='approved'))
            db.execute('PRAGMA busy_timeout=10')
            with other:
                other.execute('BEGIN IMMEDIATE')
                self.assertIn('database_busy_retry',server.call(args)['content'][0]['text'])
            path = folder/'local.sqlite'
            path.chmod(0o400)
            try:
                self.assertIn('writable_database_required',server.call(args)['content'][0]['text'])
            finally:
                path.chmod(0o600)
            self.assertIn('missing_or_stale',server.call(args)['content'][0]['text'])

    def test_stdout_disconnect_and_repeated_plugin_cycles(self):
        path = Path(self.state)/'local.sqlite'
        before = path.read_bytes()
        cmd = [sys.executable,'-I','-S','-B',str(ROOT/'run.py'),'--state',self.state,'mcp','one']
        with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as p:
            p.stdout.close()
            p.stdin.write(b'{"jsonrpc":"2.0","method":"ping","id":1}\n')
            p.stdin.close()
            self.assertEqual((p.wait(6),p.stderr.read()),(0,b''))
        wire = (b'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25",'
                b'"capabilities":{},"clientInfo":{"name":"test","version":"1"}}}\n'
                b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n'
                b'{"jsonrpc":"2.0","id":2,"method":"tools/list"}\n')
        for _ in range(4):
            with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE,start_new_session=True) as p:
                output,errors = p.communicate(wire,timeout=8)
                self.assertEqual((p.returncode,errors),(0,b''))
                first,second = map(json.loads,output.splitlines())
                self.assertEqual(first['result']['protocolVersion'],'2025-11-25')
                self.assertEqual({t['name'] for t in second['result']['tools']},
                                 {'sources','task_info','list_items','item'})
                if testenv.WINDOWS:
                    self.assertEqual(p.poll(),0)
                else:
                    with self.assertRaises(ProcessLookupError):
                        os.killpg(p.pid,0)
                self.assertEqual(path.read_bytes(),before)

    def test_import(self):
        self.cmd('import','one','-','--basis','synthetic',data=json.dumps([SAMPLE]).encode())
        self.assertEqual(json.loads(self.cmd('select','one','--basis','synthetic',data=json.dumps(SAMPLE).encode()).stdout)['duplicates'],1)
        self.cmd('import','one','-','--basis','synthetic',data=b'x'*1048577,code=2)
        self.cmd('import','one','-','--basis','synthetic',data=b'\xff',code=2)
        self.cmd('review','one','approved','1')
        self.assertEqual(json.loads(self.cmd('show','one','1').stdout)['status'],'approved')

    def test_dry_run_and_checked_csv(self):
        import storage
        args = ('import','one',str(ROOT/'examples/items.csv'),'--basis','synthetic')
        root = Path(self.state)
        before = {p.name:p.read_bytes() for p in root.iterdir()}
        with storage.open_existing(root, readonly=True) as db:
            with self.assertRaises(sqlite3.OperationalError):
                db.execute("DELETE FROM tasks")
        db.close()
        response = self.cmd(*args,'--dry-run').stdout
        plan = json.loads(response)
        self.assertEqual((plan['received'],plan['would_add'],plan['duplicates']), (5,2,0))
        self.assertEqual(plan['filtered'],dict(off_topic=2,excluded=1))
        self.assertEqual([row.get('score') for row in plan['rows']], [100,None,80,None,None])
        self.assertEqual(plan['rows'][2]['points'],dict(context=30,topics=0,intent=50))
        self.assertTrue(plan['dry_run'])
        self.assertNotIn('added',plan)
        self.assertNotIn(b'example.invalid',response)
        token = plan['plan_id']
        self.assertRegex(token, r'^[a-f0-9]{64}$')
        self.assertEqual(response, self.cmd('import','one','-','--format','csv','--basis','synthetic',
                                             '--dry-run',data=(ROOT/'examples/items.csv').read_bytes()).stdout)
        for bad, reason in [('z'*64,'invalid_plan_id'), ('','invalid_plan_id'), ('0'*64,'plan_changed')]:
            result = self.cmd(*args,'--expect-plan',bad,code=2)
            self.assertEqual(json.loads(result.stderr),dict(error=reason))
            self.assertEqual(result.stdout,b'')
        self.assertEqual(before, {p.name:p.read_bytes() for p in root.iterdir()})
        self.assertEqual(json.loads(self.cmd(*args,'--expect-plan',token).stdout),
                         dict(task='one',received=5,added=2,duplicates=0,filtered=plan['filtered'],
                              applied_plan=token))
        self.cmd('review','one','approved','1','--note','checked')
        self.assertEqual(json.loads(self.cmd(*args,'--expect-plan',token,code=2).stderr)['error'],'plan_changed')
        second = json.loads(self.cmd(*args,'--dry-run').stdout)
        self.assertNotEqual(second['plan_id'],token)
        self.assertEqual(second['rows'][0]['outcome'],'already_stored')
        self.assertEqual(second['duplicates'], 2)
        self.assertEqual(json.loads(self.cmd(*args,'--expect-plan',second['plan_id']).stdout)['added'],0)
        self.assertEqual(json.loads(self.cmd('show','one','1').stdout)['history'][0]['note'],'checked')

    def test_dry_run_requires_existing_private_task(self):
        state = Path(self.state)
        args = ('import','one','-','--basis','synthetic','--dry-run')
        data = json.dumps(SAMPLE).encode()
        untouched = state/'new'
        self.state = str(untouched)
        self.assertEqual(json.loads(self.cmd(*args,code=2,data=data).stderr)['error'],'missing_database')
        self.assertFalse(untouched.exists())
        untouched.symlink_to(state, target_is_directory=True)
        self.assertEqual(json.loads(self.cmd(*args,code=2,data=data).stderr)['error'],'private_state_required')
        self.state = str(state)
        for payload, why in [(b'[{"text":"GEO","unknown":1}]', 'row_1:unknown_field'),
                             (b'[{"text":"GEO","platform":"example"}]', 'row_1:missing_source'),
                             (b'[{"text":"GEO","text":"other"}]', 'invalid_json')]:
            self.assertEqual(json.loads(self.cmd(*args,code=2,data=payload).stderr)['error'],why)
        self.assertEqual(json.loads(self.cmd('info','one').stdout)['total'],0)

    def test_guarded_import_content_and_concurrent_writers(self):
        from concurrent.futures import ThreadPoolExecutor
        items = json.loads((ROOT/'examples/demo.json').read_bytes())
        data = json.dumps(items).encode()
        args = ['import','one','-','--basis','synthetic']
        response = self.cmd(*args,'--dry-run',data=data).stdout
        plan = json.loads(response)
        self.assertEqual((plan['received'],plan['would_add'],plan['duplicates']), (12,5,1))
        self.assertEqual(plan['rows'][-1],dict(row=12,outcome='duplicate_in_batch',first_row=2))
        self.assertNotIn(b'Could we get',response)
        self.assertNotIn(b'sample_board',response)
        self.cmd('create','two','geo','--discard-unmatched')
        changed = items.copy()
        changed[5] = dict(changed[5],text='Hiring for another GEO role.')
        # These modifications can all preserve the original aggregate counts.
        for command, payload in [
            (args[:-1]+['other-basis'],data),
            (['import','two',*args[2:]],data),
            (args,json.dumps(changed).encode()),
            (args,json.dumps(items[::-1]).encode()),
        ]:
            result = self.cmd(*command,'--expect-plan',plan['plan_id'],data=payload,code=2)
            self.assertEqual(json.loads(result.stderr)['error'],'plan_changed')
        self.assertEqual(json.loads(self.cmd('info','one').stdout)['total'],0)
        self.assertEqual(json.loads(self.cmd('info','two').stdout)['total'],0)
        go = threading.Barrier(2)

        def apply():
            go.wait(timeout=5)
            return subprocess.run([sys.executable,'-I','-S','-B',str(ROOT/'run.py'),'--state',
                                   self.state,*args,'--expect-plan',plan['plan_id']],
                                  capture_output=True,input=data,timeout=10)

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = sorted([p.result() for p in (pool.submit(apply), pool.submit(apply))],
                             key=lambda p:p.returncode)
        self.assertEqual([p.returncode for p in results],[0,2])
        self.assertEqual(json.loads(results[0].stdout)['added'],5)
        self.assertEqual(json.loads(results[1].stderr),dict(error='plan_changed'))
        self.assertEqual(json.loads(self.cmd('info','one').stdout)['total'],5)

    def test_interrupted_snapshot(self):
        src = Path(self.state)
        with testenv.TemporaryDirectory(dir=ROOT,prefix='.review.') as empty:
            destination = Path(empty)
            with patch('storage.time.monotonic',side_effect=[0,11]):
                with self.assertRaisesRegex(core.Problem,'snapshot_timeout'):
                    storage.snapshot(src,destination)
            self.assertEqual(list(destination.iterdir()),[])

            def late_creation(temp,target):
                target.write_bytes(b'existing')
                raise FileExistsError

            with patch('storage.os.link',side_effect=late_creation):
                with self.assertRaisesRegex(core.Problem,'snapshot_not_empty'):
                    storage.snapshot(src,destination)
            self.assertEqual((destination/'local.sqlite').read_bytes(),b'existing')
            self.assertEqual(json.loads(self.cmd('tasks').stdout),['one'])

    def test_inconsistent_snapshot(self):
        src = Path(self.state)
        db = core.database(src/'local.sqlite')
        try:
            db.execute('PRAGMA foreign_keys=OFF')
            with db:
                db.execute("INSERT INTO history(lead,current) VALUES(42,'approved')")
        finally:
            db.close()
        with testenv.TemporaryDirectory(dir=ROOT,prefix='.review.') as empty:
            with self.assertRaisesRegex(core.Problem,'snapshot_check_failed'):
                storage.snapshot(src,Path(empty))
            self.assertEqual(list(Path(empty).iterdir()),[])

    def test_large_line_ids(self):
        nested = b'{"id":"decoy","data":"' + b'x'*200000 + b'"}'
        rows = [b'{"jsonrpc":"2.0","id":42,"method":"ping","params":'+nested+b'}',
                b'{"jsonrpc":"2.0","method":"ping","params":'+nested+b',"id":"last"}',
                b'{"id":0,"method":"ping","params":"' + b'x'*100000 + b'"}',
                b'{"id":1,"params":'+nested+b',"id":2}',b'{"jsonrpc":"2.0","id":3,"method":"ping"}']
        replies = [json.loads(v) for v in self.cmd('mcp','one',data=b'\n'.join(rows)).stdout.splitlines()]
        self.assertEqual([r.get('id') for r in replies],[42,'last',0,None,3])
        self.assertNotIn('id', replies[3])
        for row in replies[:4]:
            self.assertEqual(row['error']['message'],'Request too large')
        self.assertIn('result',replies[-1])
        ambiguous = b'{"id":1 2,"params":'+nested+b'}'
        self.assertNotIn('id', json.loads(self.cmd('mcp','one',data=ambiguous).stdout))

    def test_scoped_previews(self):
        self.assertIn(b'create',self.cmd('preview','missing','codex',code=2).stderr)
        preview = self.cmd('preview','one','antigravity','--name','sales','--allow-review',
                           '--allow-export','--selection-basis','synthetic')
        args = json.loads(preview.stdout)['mcpServers']['sales']['args']
        for flag in ('--allow-review','--allow-export','--selection-basis'):
            self.assertIn(flag.encode(),preview.stderr)
            self.assertIn(flag,args)
        self.assertNotIn(b'synthetic',preview.stderr)
        self.assertIn(b'geo',self.cmd('create','other','missing',code=2).stderr)
        self.state += '/absent'
        self.assertIn(b'create',self.cmd('preview','one','generic',code=2).stderr)
        self.assertFalse(Path(self.state).exists())

    def test_import_options_and_diagnostics(self):
        args = ['import','one','-','--basis','fixture']
        rows = [dict(platform='LinkedIn',source_id='001',text='GEO quote',context=None,heat=None,
                     company='SECRET'),dict(SAMPLE,published='2026-01-01'),dict(SAMPLE,url='https://a.invalid/?v=SECRET')]
        data = core.dumps(rows).encode()
        rejected = json.loads(self.cmd(*args,data=data,code=2).stderr)
        self.assertNotIn('SECRET',str(rejected))
        self.assertEqual([r['row'] for r in rejected['rows']],[1,2,3])
        self.assertEqual([r['field'] for r in rejected['rows']],['company','published','url'])
        self.assertIn('--strip-query',str(rejected))
        args += ['--ignore-extra-columns','--skip-invalid-rows']
        plan = json.loads(self.cmd(*args,'--dry-run',data=data).stdout)
        ack = json.loads(self.cmd(*args,'--expect-plan',plan['plan_id'],data=data).stdout)
        for report in (plan,ack):
            self.assertEqual(report['ignored_columns'],['company'])
            self.assertEqual([r['row'] for r in report['skipped_rows']],[2,3])
            self.assertNotIn('SECRET',str(report))
        self.assertEqual(json.loads(self.cmd('show','one','1').stdout)['evidence']['platform'],'linkedin')
        csv = b'platform,source_id,text,company\nSITE,1,GEO,SECRET\nSITE,2,,SECRET\n'
        self.assertIn(b'invalid_header',self.cmd(*args[:5],'--format','csv',data=csv,code=2).stderr)
        self.assertEqual(json.loads(self.cmd(*args,'--format','csv',data=csv).stdout)['added'],1)
        malformed = json.dumps([dict(SAMPLE,text='\ud800'),dict(SAMPLE,source_id='other')]).encode()
        parsed = json.loads(self.cmd(*args,'--dry-run',data=malformed).stdout)
        self.assertEqual(parsed['skipped_rows'][0]['field'],'text')
        self.assertEqual(parsed['would_add'],1)
        self.assertEqual(json.loads(self.cmd(*args,'--expect-plan',parsed['plan_id'],data=malformed).stdout)['added'],1)

    def test_previews(self):
        import hosts
        for name in hosts.HOSTS:
            for path in ('placeholder-${EXAMPLE}', 'control\nname', 'bidi\u202ename'):
                with self.assertRaisesRegex(core.Problem, '^unsafe_preview_path$'):
                    hosts.preview(name, 'one', Path(self.state)/path)
            output=hosts.preview(name,'one',Path(self.state))
            self.assertIn(core.dumps(str(ROOT/'run.py')),output)
            self.assertNotIn('--allow-review',output)
            self.assertNotIn('--selection-basis',output)
            if name=='codex':
                self.assertTrue(output.startswith('[mcp_servers.local_review]'))
            elif name=='deepseek':
                self.assertIn('transport: stdio',output)
            elif name == 'workbuddy' or name in hosts.TENCENT_CODE:
                info = json.loads(output)
                self.assertEqual(info['host'], name)
                self.assertIs(info['host_tested'], False)
                self.assertNotIn('mcpServers', info)
                self.assertEqual(info['status'], 'transport_unverified' if name == 'workbuddy'
                                 else 'reference_only')
            else:
                config=json.loads(output)['mcpServers']['local_review']
                self.assertEqual(config['args'][-2:],['mcp','one'])
            if name not in ('workbuddy', *hosts.TENCENT_CODE):
                result = self.cmd('preview','one',name)
                self.assertEqual(result.stdout.decode(), output+'\n')
                self.assertEqual(result.stderr, b'RUNE: untested configuration preview\n')

    def test_tencent_references_have_no_host_or_configuration_side_effects(self):
        import hosts
        home = Path(self.state) / "empty home"
        home.mkdir()
        working = home / "project 空格"
        working.mkdir()
        target = working / "private state"
        subprocess.run([sys.executable,"-ISB",str(ROOT/"run.py"),"--state",str(target),
                        "create","sales","geo"],check=True,capture_output=True)
        before = list(home.rglob("*"))
        safe_args = ["-I", "-S", "-B", str(ROOT / "run.py"), "--state", str(target),
                     "mcp", "sales"]
        entry = dict(command=sys.executable, args=safe_args)
        for host in ("workbuddy", "codebuddy-cli", "workbuddy-code-ide"):
            with self.subTest(host=host):
                proc = subprocess.run(
                    [sys.executable, "-I", "-S", "-B", str(ROOT/"run.py"),
                     "--state", str(target), "preview", "sales", host],
                    env=testenv.child_env(home), cwd=working, capture_output=True,
                    input=b"", text=False, check=True, timeout=10)
                self.assertEqual(proc.stderr, b"")
                data = json.loads(proc.stdout)
                self.assertIs(data["host_tested"], False)
                self.assertEqual(data["host"], host)
                self.assertNotIn("mcpServers", data)
                candidate = data["manual_reference_only"]
                if host == "workbuddy":
                    self.assertEqual(candidate, entry)
                else:
                    self.assertEqual(candidate, {"mcpServers": {"local_review": dict(type="stdio", **entry)}})
                self.assertEqual(list(home.rglob("*")), before)
                with patch("subprocess.Popen", side_effect=AssertionError("no host launch")), \
                        patch("socket.socket", side_effect=AssertionError("no network")), \
                        patch("builtins.open", side_effect=AssertionError("no config I/O")), \
                        patch("io.open", side_effect=AssertionError("no path I/O")):
                    self.assertEqual(json.loads(hosts.preview(host, "sales", target)), data)
                    for path in ("folder-${EXAMPLE}", "dir\nname", "dir\u202ename"):
                        with self.assertRaisesRegex(core.Problem, "^unsafe_preview_path$"):
                            hosts.preview(host, "sales", working / path)
        with self.assertRaisesRegex(core.Problem, "^unknown_host$"):
            hosts.preview("workbuddy-cloud", "sales", target)

    def test_real_stdio(self):
        lines = [b'x'*70000,b'{"jsonrpc":"2.0","id":"a","method":"initialize","params":{"clientInfo":{"name":"fixture","version":"1"},"protocolVersion":"2025-06-18","capabilities":{}}}',
                 b'{"jsonrpc":"2.0","method":"notifications/initialized"}',
                 b'{"jsonrpc":"2.0","id":2,"method":"tools/list"}',
                 b'{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"task_info"}}']
        proc = self.cmd('mcp','one',data=b'\n'.join(lines)+b'\n')
        out = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual([o.get('id') for o in out],[None,'a',2,3])
        self.assertNotIn('id', out[0])
        self.assertEqual(len(out[2]['result']['tools']),4)
        self.assertEqual(proc.stderr,b'')


class Feeds(Db):
    def test_xhtml_fields(self):
        markup = (b'<title type="xhtml"><div xmlns="http://www.w3.org/1999/xhtml">G<b>E</b>O</div></title>'
                  b'<summary type="xhtml"><div xmlns="http://www.w3.org/1999/xhtml">start <b>inner</b> tail</div></summary>')
        body = ATOM.replace(b'<title>AI search</title><summary>Looking for help</summary>',markup)
        self.assertEqual(feeds.parse_feed(body,'atom')[0]['text'],'GEO\nstart inner tail')
        self.assertEqual(self.add(feeds.parse_feed(body.replace(b'tail',b'hiring'),'atom'))['filtered'],{'excluded':1})

    def test_feed_block_boundaries_preserve_exclusions(self):
        samples = (b'<p>GEO pricing</p><p>hiring</p><p>now</p>',
                   b'<b>G</b>EO pricing<br/>hiring<br/>now',
                   b'<div xmlns="http://www.w3.org/1999/xhtml"><b>G</b>EO pricing'
                   b'<section><span>hir<i>in</i>g</span></section>now</div>')
        for index, markup in enumerate(samples):
            with self.subTest(markup=markup):
                rows = feeds.parse_feed(RSS.replace(b'GEO quote',markup),f'rss{index}')
                result = self.add(rows)
                self.assertEqual(result['added'],0)
                self.assertEqual(result['filtered'],{'excluded':1})
                self.assertEqual(rows[0]['text'].split(),['GEO','pricing','hiring','now'])
        self.assertEqual(core.details(self.db,'one')['total'],0)

    def test_rss_trailing_comments(self):
        for zone, expected in ((b'+0000 (UTC)', '12:00:01'), (b'+0900 (KST)', '03:00:01'),
                               (b'GMT(local (time)) (extra)', '12:00:01'),
                               (br'GMT (escaped \) here)', '12:00:01')):
            with self.subTest(zone=zone):
                row = feeds.parse_feed(RSS.replace(b'GMT',zone),'rss')[0]
                self.assertEqual(row['published'],'2026-09-01T'+expected+'+00:00')
        for zone in (b'+09 (KST)',b'+1260 (UTC)',b'(UTC)',b'XYZ (UTC)',b'+0900 (KST) junk',
                     b'+0900 (KST'):
            with self.subTest(zone=zone), self.assertRaisesRegex(core.Problem,'invalid_time'):
                feeds.parse_feed(RSS.replace(b'GMT',zone),'rss')

    def test_rss_offsets_and_batch(self):
        base = RSS.replace(b'12:00:01',b'01:00:01')
        for zone in (b'+09',b'+1260',b'+2400',b'-1661',b'0900',b'+0900 junk'):
            with self.subTest(zone=zone), self.assertRaisesRegex(core.Problem,'invalid_time'):
                bad = base.split(b'<channel>')[1].split(b'</channel>')[0].replace(b'GMT',zone)
                self.add(feeds.parse_feed(base.replace(b'</channel>',bad+b'</channel>'),'rss'))
        self.assertEqual(core.details(self.db,'one')['total'],0)
        self.assertEqual(feeds.parse_feed(base.replace(b'GMT',b'+0900'),'rss')[0]['published'],
                         '2026-08-31T16:00:01+00:00')
        self.assertEqual(feeds.parse_feed(base,'rss')[0]['published'],'2026-09-01T01:00:01+00:00')

    def test_feed(self):
        for body in [RSS,ATOM]:
            rows = feeds.parse_feed(body,'feed1')
            self.assertEqual(self.add(rows)['added'],1)
            self.assertEqual(self.add(rows)['duplicates'],1)
        for body in [b'<!DOCTYPE x><rss/>',b'<!ENTITY e "abc">',b'<html/>',b'<rss>',b'<x>'*50+b'</x>'*50,RSS.replace(b'GEO',b'\0'),
                     RSS.replace(b'<guid>1</guid>',b''),RSS.replace(b'GMT',b''),
                     b'<rss><channel>'+b'<item/>'*101+b'</channel></rss>']:
            with self.assertRaises(ValueError):
                feeds.parse_feed(body,'feed1')

    def test_scope(self):
        policy={'sample':dict(allow=True,url='https://example.org/news.xml',task='one',basis='fixture only')}
        self.assertTrue(feeds.authorize(policy,'sample','one'))
        with self.assertRaises(core.Problem):
            feeds.authorize(policy,'sample','two')
        with self.assertRaises(core.Problem):
            feeds.authorize(policy,'other','one')
        policy['sample']['allow']=False
        with self.assertRaises(core.Problem):
            feeds.authorize(policy,'sample','one')
        for host in ['localhost/a','127.0.0.1/a','[::1]/a','site.local/a','example.org:443/a',
                     'example.org/../a','example.org//x','example.org/%23','example.org/a?key=b',
                     'user@example.org/x','example.org/a\r\n','0x7f000001/a']:
            with self.assertRaises(core.Problem):
                feeds.endpoint('https://'+host)

    @patch.object(feeds,'NETWORK_ENABLED',True)
    def test_policy_to_queue(self):
        import importlib.util
        import argparse
        spec = importlib.util.spec_from_file_location('local_cli',ROOT/'run.py')
        cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cli)
        args = argparse.Namespace(action='feed',task='one',name='entry',policy='test_only')
        policy = dict(entry=dict(allow=True,task='one',basis='synthetic',url='https://example.org/a'))
        result = subprocess.CompletedProcess([],0,RSS,b'')
        with patch.object(cli,'read',return_value=json.dumps(policy)), patch('subprocess.run',return_value=result) as launch:
            with patch('time.time',return_value=2000):
                self.assertEqual(cli.execute(self.db,args)['added'],1)
                self.assertEqual(core.get(self.db,'one',1)['origin'],'feed:https://example.org/a')
                with self.assertRaisesRegex(core.Problem,'feed_cooldown'):
                    cli.execute(self.db,args)
                self.assertEqual(launch.call_count,1)
            with patch('time.time',return_value=3000):
                self.assertEqual(cli.execute(self.db,args)['duplicates'],1)
            args.task='two'
            with self.assertRaisesRegex(core.Problem,'permission_required'):
                cli.execute(self.db,args)
            self.assertEqual(launch.call_count,2)

    def test_cooldown_and_platforms(self):
        with patch('time.time',return_value=1000):
            feeds.reserve(self.db,{'url':'https://example.org/a'})
            with self.assertRaisesRegex(core.Problem,'feed_cooldown'):
                feeds.reserve(self.db,{'url':'https://example.org/b'})
        with patch('time.time',return_value=1900):
            feeds.reserve(self.db,{'url':'https://example.org/b'})
        for host in ('www.douyin.com','mp.weixin.qq.com','xiaohongshu.com','xhslink.com'):
            with self.assertRaisesRegex(core.Problem,'platform_not_feed'):
                feeds.endpoint('https://'+host+'/feed.xml')

    def test_resolver(self):
        def answer(ip):
            return (socket.AF_INET,socket.SOCK_STREAM,6,'',(ip,443))
        for ip in ['127.0.0.1','0.0.0.0','169.254.169.254','192.168.1.1','100.64.0.1',
                   '224.0.0.1','10.0.0.1','172.20.2.1','168.63.129.16','192.0.0.9','198.18.0.1']:
            with patch('socket.getaddrinfo',return_value=[answer('8.8.8.8'),answer(ip)]):
                with self.assertRaises(core.Problem):
                    feeds.public_address('example.org')

    @patch.object(feeds,'NETWORK_ENABLED',True)
    def test_pinned_and_minimal_request(self):
        # Exercise the real HTTP encoder and parser, without an external socket.
        import io
        answer = (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('8.8.8.8',443))
        with patch('socket.getaddrinfo',return_value=[answer]) as resolver, patch('socket.socket') as sock, patch('ssl.SSLContext') as context:
            tcp = sock.return_value.__enter__.return_value
            tls = context.return_value.wrap_socket.return_value.__enter__.return_value
            tls.getpeername.return_value = ('8.8.8.8',443)
            tls.makefile.return_value = io.BytesIO(b'HTTP/1.1 200 OK\r\nContent-Type: text/xml\r\n\r\n'+RSS)
            self.assertEqual(feeds.fetch('https://example.org/exact/feed.xml'),RSS)
            resolver.assert_called_once_with('example.org.',443,socket.AF_INET,socket.SOCK_STREAM)
            tcp.connect.assert_called_once_with(('8.8.8.8',443))
            context.return_value.wrap_socket.assert_called_once_with(tcp,server_hostname='example.org')
            headers = tls.sendall.call_args.args[0]
            self.assertTrue(headers.startswith(b'GET /exact/feed.xml HTTP/1.1\r\nHost: example.org\r\n'))
            self.assertNotIn(b'Cookie',headers)
            self.assertNotIn(b'Authorization',headers)
            tls.getpeername.return_value = ('127.0.0.1',443)
            with self.assertRaisesRegex(core.Problem,'peer_mismatch'):
                feeds.fetch('https://example.org/exact/feed.xml')

    def test_worker_timeout_and_boundary(self):
        spec=dict(url='https://example.org/a')
        with patch.object(feeds,'NETWORK_ENABLED',True), patch('subprocess.run',side_effect=subprocess.TimeoutExpired('test',15)):
            with self.assertRaisesRegex(core.Problem,'feed_timeout'):
                feeds.download(spec,'test')
        blocked=subprocess.run([sys.executable,'-I','-B','-S',str(ROOT/'app/feeds.py')],
                               capture_output=True,input=b'{"allow":true,"url":"http://127.0.0.1/","task":"one","basis":"synthetic"}',timeout=3)
        self.assertNotEqual(blocked.returncode,0)
        self.assertEqual(blocked.stderr,b'offline_build')

    def test_http_limits_loopback(self):
        class Fixture(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass

            def do_GET(self):
                self.send_response(302 if self.path=='/redirect' else 200)
                self.send_header('Content-Type','text/html' if self.path=='/html' else 'application/rss+xml')
                if self.path=='/redirect':
                    self.send_header('Location','http://127.0.0.1/')
                if self.path=='/gzip':
                    self.send_header('Content-Encoding','gzip')
                if self.path=='/big':
                    self.send_header('Content-Length',str(feeds.CAP+1))
                self.end_headers()
                self.wfile.write(RSS)
        with desk.LoopbackServer(('127.0.0.1',0),Fixture) as httpd:
            for path in ['/ok','/redirect','/html','/gzip','/big']:
                t=threading.Thread(target=httpd.handle_request,daemon=True)
                t.start()
                conn=http.client.HTTPConnection('127.0.0.1',httpd.server_port,timeout=2)
                conn.request('GET',path)
                with conn.getresponse() as resp:
                    if path=='/ok':
                        self.assertEqual(feeds.read_response(resp),RSS)
                    else:
                        with self.assertRaises(core.Problem):
                            feeds.read_response(resp)
                conn.close()
                t.join(3)


class Browser(Db):
    def test_request_boundaries(self):
        with desk.server(self.db, 'one', 'fixture', True) as s:
            body = urlencode(dict(SAMPLE, allowed='yes', csrf=s.token)).encode('ascii')

            def send(payload=body, length=None, more=()):
                conn = http.client.HTTPConnection('127.0.0.1', s.server_port, timeout=3)
                try:
                    conn.putrequest('POST', s.prefix+'/select')
                    conn.putheader('Origin', 'http://'+s.host)
                    conn.putheader('Content-Type', 'application/x-www-form-urlencoded')
                    conn.putheader('Content-Length', str(len(payload)) if length is None else length)
                    for name, value in more:
                        conn.putheader(name, value)
                    conn.endheaders(payload)
                    conn.sock.shutdown(socket.SHUT_WR)
                    s.handle_request()
                    with conn.getresponse() as response:
                        response.read()
                        return response.status
                finally:
                    conn.close()

            for length in (str(len(body)+1), '+'+str(len(body)), '1_0', '65537'):
                self.assertEqual(send(length=length), 400)
            self.assertEqual(send(more=[('Content-Type', 'text/plain')]), 403)
            self.assertEqual(send(more=[('Content-Length', str(len(body)))]), 400)
            self.assertEqual(send(more=[('Origin', 'http://'+s.host)]), 403)
            self.assertEqual(send(more=[('Transfer-Encoding','chunked')]), 403)
            for value in ('cross-site', 'none', 'same-site'):
                self.assertEqual(send(more=[('Sec-Fetch-Site', value)]), 403)
            self.assertEqual(send(more=[('Sec-Fetch-Site','same-origin')]*2), 403)
            self.assertEqual(send(payload=body+b'&csrf='), 403)
            self.assertEqual(send(payload=body+b'&allowed='), 400)
            self.assertEqual(send(payload=body+b'&region=%z'), 400)
            self.assertEqual(core.details(self.db,'one')['total'], 0)
            self.assertEqual(self.db.execute('SELECT count(*) FROM selections').fetchone()[0], 0)
            self.assertEqual(send(more=[('Sec-Fetch-Site','same-origin')]), 200)
            self.assertEqual(core.details(self.db,'one')['total'], 1)

    def test_loopback(self):
        self.add([dict(SAMPLE,text='<script>alert(1)</script> GEO quote')])
        with desk.server(self.db,'one','fixture',True) as s:
            def request(path='/',data=None,host=s.host,origin='http://'+s.host,authorized=True):
                path = (s.prefix if authorized else '')+path
                conn = http.client.HTTPConnection('127.0.0.1',s.server_port,timeout=3)
                conn.request('GET' if data is None else 'POST',path,None if data is None else urlencode(data),
                             headers={'Host':host,'Origin':origin,'Content-Type':'application/x-www-form-urlencoded'})
                s.handle_request()
                with conn.getresponse() as r:
                    self.assertIn("frame-ancestors 'none'",r.getheader('Content-Security-Policy'))
                    res=r.status,r.read().decode()
                conn.close()
                return res
            self.assertEqual(request(authorized=False)[0],404)
            self.assertEqual(request()[0],200)
            self.assertEqual(request('/export')[0],200)
            status,page=request('/?id=1')
            self.assertIn('panel=selection',page)
            self.assertIn('action="./select"',request('/?panel=selection')[1])
            self.assertEqual(request('/?ui=fr')[0],400)
            self.assertEqual(request('/?ui=en&ui=ko')[0],400)
            self.assertEqual(request('/?ui=&ui=en')[0],400)
            self.assertEqual(request('/?id=1&panel=rules')[0],400)
            self.assertEqual(status,200)
            self.assertNotIn('<script>',page)
            self.assertIn('&lt;script&gt;',page)
            token=re.search('name="csrf" value="([^"]+)"',page)[1]
            self.assertEqual(request(host="evil.invalid")[0],403)
            form=dict(SAMPLE,allowed='yes',csrf=token)
            self.assertEqual(request('/select',form,origin='https://evil.invalid')[0],403)
            self.assertEqual(request('/select',dict(form,csrf='wrong'))[0],403)
            self.assertEqual(request('/select',dict(form,ui='unexpected'))[0],400)
            self.assertEqual(request('/select',dict(form,ui=['en','ko']))[0],400)
            self.assertEqual(request('/select',dict(form,ids=1))[0],400)
            self.assertEqual(core.details(self.db,'one')['total'],1)
            self.assertEqual(request('/select',form)[0],200)
            self.assertEqual(request('/review',dict(ids=2,status='approved',expected='pending',csrf=token))[0],200)
            self.assertEqual(json.loads(request('/export?status=approved')[1])['total'],1)
            self.assertEqual(request('/?limit=9999')[0],400)
            for path in ('/export?stats=approved','/export?id=1','/export?panel=rules','/export?typo=',
                         '/?limit=1_0','/?id=+1','/?query=%ff','/?query=%z'):
                self.assertEqual(request(path)[0],400,path)
            for state, target in [('pending','approved'),('approved','pending'),('rejected','pending')]:
                if state=='rejected':
                    core.review(self.db,'one',[1],'rejected')
                page=request('/?status='+state)[1].split('class="review">')[1]
                self.assertIn(f'value="{state}" selected',page.split('name="expected">')[1].split('</select>')[0])
                self.assertIn(f'value="{target}" selected',page.split('name="status">')[1].split('</select>')[0])
            self.assertEqual(request('/select',dict(form,text='GEO quote\r\nnext'))[0],200)
            self.assertEqual(core.get(self.db,'one',3)['evidence']['text'],'GEO quote\nnext')
            s.writable=False
            self.assertEqual(request('/review',dict(ids=1,status='approved',expected='pending',csrf=token))[0],403)


if __name__=='__main__':
    unittest.main(verbosity=2)
