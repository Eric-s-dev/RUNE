"""Pass unpacked dca31e1, 4fe2c56 and 9726200 roots to test real upgrades."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


if sys.argv[1:2]!=['--stage']:
    if len(sys.argv)<2:
        raise SystemExit('Supply one or more archived source directories')
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
    import portable
    with tempfile.TemporaryDirectory() as tmp:
        for i,directory in enumerate(sys.argv[1:]):
            for stage,root in [('before',Path(directory)),('after',Path(__file__).resolve().parents[1])]:
                subprocess.run([sys.executable,'-ISB',__file__,'--stage',str(root.resolve()),
                                str(Path(tmp)/str(i)),stage,Path(directory).name],check=True,
                               env=portable.child_env(tmp))
    sys.exit()

root,folder,stage,ref=sys.argv[2:]
sys.path.insert(0,str(Path(root)/'app'))
import core,leads
Path(folder).mkdir(exist_ok=True)
db=core.database(Path(folder)/'local.sqlite')
before=stage=='before'
if before:core.create(db,'t',core.task_config(core.decode((Path(root)/'profiles.json').read_text()),'geo'))
else:import writeback
cases=[('用户编号,手机号','red1,13810000001'),('座机,微信号','02155550188,wx1'),('手机号1,手机号','13800000002,13810000002'),('小红书号,手机号','无,13810000003'),('小红书号,手机号','-,13810000004'),('平台用户编号,微信号','p101,wx2'),('固话,微信','02155550189,wx3'),('휴대폰번호,위챗','01012349876,wx4'),('uid,微信号','0,wx5'),('landline,phone','01055550123,13810000008')]
errors=[]
for i,(header,values) in enumerate(cases):
    source='ads'+str(i)
    args=db,'t',source,'synthetic'
    raw=(header+',创建时间,留言,许可\n'+values+',2026-10-01 12:07:49,hi,allowed\n'+('9,holdwx5' if i==8 else values.translate(str.maketrans('0123456789','9876543210')).replace('wx','holdwx'))+',2026-10-01 13:07:49,hi,declined').encode('utf-8-sig')
    def add(data):
        batch=leads.Batch(data,db=db)
        plan=batch.run(*args)
        return batch.run(*args,expected=plan['plan_id'],confirm_holds=True,**({} if before else dict(confirm_updates=True)))
    if before:
        assert add(raw)['added']==1
        core.review(db,'t',[i+1],'approved')
        continue
    try:
        for data in (raw,raw.replace(b':49',b'')):
            path=Path(folder)/'copy.xlsx'
            report=writeback.run(*args[:3],data,path)
            assert report['written']==1,'copy'
            if data==raw:
                assert not report['rows'].get('contact_changed'),'same contacts'
                assert not leads.Batch(raw,db=db).run(*args).get('contact_changed_rows'),'same import'
            path.unlink()
            assert add(data)['added']==0,'add'
            assert add(data.replace(b'declined',b'allowed'))['filtered']['withheld']==1,'hold'
        assert add(data.replace(b'hi',b'GEO budget'))['updated']==1
        assert add(data.replace(b'allowed',b'declined'))['approved_hidden']==1
    except Exception as e:
        path.unlink(missing_ok=True)
        errors.append((i,header,str(e)))
print(ref,stage,len(cases),errors,flush=True)
assert not errors

if ref=='9726200':
    raw='id,备注\ncustom,以前说过别联系，这周自己又来咨询GEO'.encode('utf-8-sig')
    batch=leads.Batch(raw,db=db)
    args=db,'t','corrected','synthetic'
    if before:
        plan=batch.run(*args)
        batch.run(*args,expected=plan['plan_id'],confirm_batch=True)
        assert core.get(db,'t',11)['status']=='rejected'
    else:
        core.review(db,'t',[11],'approved',expected='rejected')
        plan=batch.run(*args)
        assert not plan['rows'][0].get('possible_refusal')
        assert not plan.get('staff_refusal_rows')
        assert writeback.run(*args[:3],raw,Path(folder)/'corrected.xlsx')['written']==1
        print('Pre-upgrade correction retained')

if ref in ('9726200','f6ec141'):
    import writeback,follow
    raw = ('id,手机号,微信号,用户编号,线索标签\n'
           'a,13900000009,同手机,甲方,\nb,13900000008,同手机,甲方,\n'
           'c,13900000007,微信同号,乙方,\nd,13900000006,微信同号,乙方,\n'
           'e,13900000009,微信：test_123,,\nf,13900000005,test_123,,').encode('utf-8-sig')
    args=db,'t','roles','synthetic'
    def load(data):
        b=leads.Batch(data,db=db)
        p=b.run(*args)
        b.run(*args,expected=p['plan_id'],confirm_batch=True,confirm_holds=True)
        return p
    denied=raw.replace('甲方,'.encode(),'甲方,拒绝联系'.encode(),1)
    start=db.execute('select max(id) from leads').fetchone()[0]
    if before:
        load(raw)
        core.review(db,'t',list(range(start+1,start+7)),'approved')
        follow.save(db,'t',[dict(id=start+3,status='contacted',expected=0)])
        load(denied)
        assert 'refusal_source' in core.get(db,'t',start+2)
    else:
        p=load(denied)
        assert not p['rows'][1].get('refusal_source')
        assert 'refusal_source' not in core.get(db,'t',start-4)
        assert 'refusal_source' in core.get(db,'t',start-1)
        assert 'refusal_source' in core.get(db,'t',start)
        assert not core.get(db,'t',start-2).get('related')
        assert writeback.run(*args[:3],raw,Path(folder)/'waiting.xlsx',waiting_only=True)['written']==2
        assert writeback.run(*args[:3],raw,Path(folder)/'all.xlsx')['written']==3
        print('Reimport repaired historic graph and retained phone holds')
