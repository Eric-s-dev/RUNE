"""Single task, single process. No third-party assets or outbound calls."""
import base64
import hashlib
import io
from pathlib import Path
from http.client import parse_headers, HTTPException
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import TCPServer
import re
import secrets
import selectors
import socket
import portable
import sqlite3
import time
import sys
from urllib.parse import parse_qs, urlsplit
import core
import business_desk
import exports
import follow
import selection
import handoff
import intake_desk
import intake_views
import industry_desk
import lifecycle
import queue_review
import views

from labels import LANGUAGES
from views import batch_receipt, render, receipt, check_query, review_return, EXPORT_OPTIONS, export_options


FILES = Path(__file__).with_name('files.js').read_text(encoding='utf-8')
SCRIPT_HASH = base64.b64encode(hashlib.sha256(FILES.encode()).digest()).decode()


class GuidedSample:
    """Server-owned input for the temporary demo. No file or text comes from a POST."""
    FIXTURE = '8be14324d18f24761f92e01cc4e2f997627f0b4c036b781b35e1621cc16fb062'

    def __init__(self, db, task, rows):
        core.require(db.execute('PRAGMA database_list').fetchone()[2] == ''
                     and core.digest(rows) == self.FIXTURE and core.details(db,task)['total'] == 0,
                     'guided_sample_only')
        self.db, self.task, self.rows = db, task, rows
        self.replayed = False
        core.require(self.preview()['would_add'] > 0, 'guided_profile_mismatch')

    def preview(self):
        return core.checked_import(self.db,self.task,self.rows,'json','synthetic')

    def apply(self, expected):
        result = core.checked_import(self.db,self.task,self.rows,'json','synthetic',expected)
        self.replayed = result['added'] == 0
        return result


def finish_rejection(client, wait):
    # A close with unread input can reset the peer on Windows. Send FIN after
    # the response and discard pending bytes without parsing another request.
    deadline = time.monotonic() + .05
    left = intake_desk.MAX_BODY
    try:
        client.shutdown(socket.SHUT_WR)
        while left:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            client.settimeout(min(wait,remaining))
            data = client.recv(min(left,65536))
            if not data:
                break
            left -= len(data)
    except OSError:
        pass  # No more data, disconnected, or the drain deadline expired.


class Page(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        if self.server.buffered is not None:
            self.rfile.close()
            self.rfile = io.BytesIO(self.server.buffered)

    def log_message(self,*args):
        pass

    def reply(self, status, content, attachment=None):
        policy = "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
        if not attachment and isinstance(content,str) and '<form data-files ' in content:
            policy += f"; script-src 'sha256-{SCRIPT_HASH}'; connect-src 'self'"
            content = content.replace('</body>',f'<script>{FILES}</script></body>')
        raw = content if isinstance(content, bytes) else content.encode()
        self.send_response(status)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        # no-referrer can suppress Origin even for same-origin form submissions.
        # Keep strict POST verification and never forward a referrer off origin.
        self.send_header('Referrer-Policy','same-origin')
        self.send_header('Content-Security-Policy',policy)
        mime = 'text/html'
        if attachment:
            core.require(attachment in ('page.json', 'approved.json', 'approved.csv')
                         or re.fullmatch(r'batch-[0-9]+-skipped-[0-9]+\.(json|csv)',attachment))
            self.send_header('Content-Disposition', f'attachment; filename="{attachment}"')
            mime = 'text/csv' if attachment.endswith('.csv') else 'application/json'
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
        if status >= 400 and self.command == 'POST':
            # serve_forever has already buffered bounded requests. Never wait
            # for more input on the shared selector thread.
            self.wfile.flush()
            finish_rejection(self.connection, 0 if self.server.buffered is not None else .05)

    def same_site(self, *, writing):
        sites = self.headers.get_all('Sec-Fetch-Site', [])
        if self.headers.get_all('Host') != [self.server.host]:
            return False
        if not sites or sites == ['same-origin']:
            return True
        if writing:
            return False
        if sites == ['none']:
            return True
        # Only a top-level navigation to a desk landing page, never a download.
        entry = self.path.partition('?')[0]
        return (sites == ['cross-site'] and self.command=='GET'
                and self.headers.get_all('Sec-Fetch-Mode') == ['navigate']
                and self.headers.get_all('Sec-Fetch-Dest') == ['document']
                and (entry == self.server.prefix+'/' or
                     (self.server.company_enabled and entry == self.server.prefix+'/business') or
                     ((self.server.intake is not None or self.server.setup_profile) and entry == self.server.prefix+'/intake')))

    def do_GET(self):
        s = self.server
        if not self.same_site(writing=False):
            return self.reply(403,'Forbidden')
        ui = 'zh'
        try:
            u = urlsplit(self.path)
            if s.setup_profile and u.path != s.prefix+'/intake':
                return self.reply(403,'Disabled')
            intake_page = u.path == s.prefix+'/intake' and (s.intake is not None or s.setup_profile)
            company_page = s.company_enabled and u.path==s.prefix+'/business'
            if u.scheme or u.netloc or (not (intake_page or company_page) and u.path not in (s.prefix+'/', s.prefix+'/export')):
                return self.reply(404,'Not found')
            core.require(not u.fragment and not re.search(r'%(?![a-fA-F0-9]{2})', u.query))
            params = (parse_qs(u.query, max_num_fields=22, errors='strict',
                               strict_parsing=True, keep_blank_values=True) if u.query else {})
            core.require(all(len(values) == 1 for values in params.values()))
            q = {k:v[0] for k,v in params.items() if v[0]}
            core.require(q.get('ui','zh') in LANGUAGES)
            ui = q.get('ui','zh')
            if company_page:
                core.require(set(params)<={'ui','query','status','id','offset','panel','sample','order','minimum','eligibility'})
                return self.reply(200,business_desk.render(s,ui,q))
            check_query({k:v[0] for k,v in params.items()}, page_export=u.path == s.prefix+'/export')
            if intake_page:
                copy = q.get('panel')=='writeback'
                core.require(set(params) <= ({'ui','panel'} if copy else {'ui'}))
                if copy and not (s.intake and s.intake.can_return and s.writable and s.allow_export
                                 and s.intake.kind=='form'):
                    return self.reply(403,'Disabled')
                if s.setup_profile:
                    return self.reply(200,industry_desk.render(s.task,ui,s.token))
                return self.reply(200, intake_views.render(s.intake,ui,s.token,copy=copy,company=s.company_enabled))
            body, result = render(s.db,s.task,q,s.token,s.basis,s.writable,s.demo,s.allow_stop,s.allow_export,
                                  undo=s.undo,allow_delete=s.allow_delete,page_export=u.path == s.prefix+'/export',
                                  guided=s.guided,intake_enabled=s.intake.kind if s.intake else None,
                                  intake_demo=s.intake is not None and s.intake.synthetic,company_enabled=s.company_enabled)
            if u.path == s.prefix+'/export':
                # The existing page download has no agent fields.
                result.pop('unmatched_customers')
                for item in result['items']:
                    item.pop('assessment')
                    if item.get('record_type')=='company':
                        item['purchase_intent_score'] = item.pop('score')
                    item.pop('follow',None)
                    for signal in ('promotion','buyer'):
                        item['matches'].pop(signal,None)

                return self.reply(200,core.dumps(result),'page.json')
            self.reply(200,body)
        except (ValueError,sqlite3.Error) as exc:
            if str(exc) in ('task_changed_reconnect','database_changed_reconnect'):
                return self.reply(409,receipt(ui,error='reconnect'))
            if str(exc)=='database_recovery_required':
                return self.reply(503,core.HINTS[str(exc)])
            self.reply(400,receipt(ui,error='invalid'))

    def review_page(self,ui,ids,data):
        s = self.server
        db,task = s.db,s.task
        action = self.path[len(s.prefix)+1:]
        if action=='review-page':
            core.require(not ids and set(data)=={'queue','version','status'})
            args = views.queue_args(data['queue'])
            with core.read_snapshot(db):
                rows = queue_review.targets(db,task,args,data['version'],data['status'])
            token = secrets.token_hex(20)
            s.review_plan = token,args,data['version'],data['status'],()
            return self.reply(200,views.page_confirmation(ui,s.token,rows,data['status'],args,token))
        if action=='review-confirm':
            core.require(not ids and set(data)=={'plan'} and s.review_plan and
                         data['plan']==s.review_plan[0],'stale_page')
            _,args,version,status,selection = s.review_plan
            s.undo = queue_review.change(db,task,args,version,status,*selection)
        elif action=='review-undo':
            core.require(not ids and set(data)=={'undo'} and s.undo and
                         data['undo']==s.undo['token'],'stale_page')
            args = s.undo['args']
            queue_review.restore(db,task,s.undo)
            s.undo = None
        else:
            core.require(set(data)-{'note'}=={'queue','version','status','expected'})
            core.require(all(re.fullmatch('[1-9][0-9]{0,18}',v) for v in ids))
            args = views.queue_args(data['queue'])
            selected = list(map(int,ids))
            status,version = data['status'],data['version']
            selection = selected,data['expected'],data.get('note','')
            if action=='review' and status=='approved':
                with core.read_snapshot(db):
                    rows = queue_review.targets(db,task,args,version,status,selected,data['expected'])
                if any(r.get('possible_refusal') for r in rows):
                    core.clean(selection[2],300,True)
                    token = secrets.token_hex(20)
                    s.review_plan = token,args,version,status,selection
                    return self.reply(200,views.page_confirmation(ui,s.token,rows,status,args,token))
            s.undo = queue_review.change(db,task,args,version,status,*selection,advance=action=='review-next')
        s.review_plan = None
        q = dict(args,ui=ui)
        with core.read_snapshot(db):
            page = core.search(db,task,desk_search=True,**args)
            if not page['items'] and args['offset']:
                q['offset'] = max(0,args['offset']-args['limit'])
            if s.undo and s.undo['next_id']:
                target = s.undo['next_id']
                if not any(r['id']==target for r in page['items']):
                    following = dict(args,offset=args['offset']+args['limit'])
                    page = core.search(db,task,desk_search=True,**following)
                    if any(r['id']==target for r in page['items']):
                        q.update(following)
                if any(r['id']==target for r in page['items']):
                    q['id'] = target
            body,_ = render(db,task,q,s.token,s.basis,s.writable,s.demo,s.allow_stop,s.allow_export,
                            undo=s.undo,allow_delete=s.allow_delete,intake_enabled=s.intake.kind if s.intake else None,
                            intake_demo=s.intake is not None and s.intake.synthetic,company_enabled=s.company_enabled)
        return self.reply(200,body)

    def do_POST(self):
        s = self.server
        action = {s.prefix+'/intake-'+key:key for key in ('preview','apply','cancel','writeback','return','source')}.get(self.path)
        company = {s.prefix+'/business-'+key:key for key in ('import','apply','withdraw','target-preview','target-apply')}.get(self.path)
        if company and (s.setup_profile or not s.company_enabled):
            return self.reply(403,'Disabled')
        company_upload = company in ('import','apply')
        multipart = (self.headers.get_content_type()=='multipart/form-data' and action in ('preview','writeback','return')
                     and s.intake is not None and not s.intake.synthetic) or (
                         company_upload and self.headers.get_content_type()=='multipart/form-data')
        if (not self.same_site(writing=True) or self.headers.get_all('Origin') != ['http://'+s.host]
                or len(self.headers.get_all('Content-Type', [])) != 1
                or (company_upload and not multipart)
                or (action in ('preview','writeback','return') and s.intake is not None and not s.intake.synthetic and not multipart)
                or (not multipart and self.headers.get_content_type() != 'application/x-www-form-urlencoded')
                or self.headers.get('Transfer-Encoding') is not None):
            return self.reply(403,'Forbidden')
        ui = 'zh'
        authenticated = False
        queue = None
        try:
            core.require(len(self.headers.get_all('Content-Length',[])) == 1)
            length = self.headers['Content-Length']
            large_form = action=='apply' or company=='target-preview'
            core.require(re.fullmatch(r'[0-9]{1,8}' if multipart or large_form else r'[0-9]{1,5}',length))
            size = int(length)
            if multipart and size > intake_desk.MAX_BODY:
                return self.reply(413, 'Upload too large')
            core.require(0 < size <= (intake_desk.MAX_BODY if multipart else 262144 if large_form else 65536))
            raw = self.rfile.read(size)
            core.require(len(raw) == size)
            if multipart:
                fields = intake_desk.form(raw, self.headers['Content-Type'],company=company_upload)
            else:
                core.require(not re.search(rb'%(?![a-fA-F0-9]{2})',raw))
                fields = parse_qs(raw.decode(), max_num_fields=10010 if action=="apply" else 110, errors='strict',
                                  strict_parsing=True, keep_blank_values=True)
            if fields.pop('csrf',None) != [s.token]:
                return self.reply(403,'Forbidden')
            authenticated = True
            ids = fields.pop('ids',[])
            core.require(all(len(values) == 1 for values in fields.values()))
            data = {k:v[0] for k,v in fields.items()}
            core.require(data.get('ui','zh') in LANGUAGES)
            ui = data.pop('ui','zh')
            if s.setup_profile:
                if ids or self.path not in (s.prefix+'/profile-preview',s.prefix+'/profile-create',s.prefix+'/profile-language'):
                    return self.reply(403,'Disabled')
                profiles,create = s.setup_profile
                expected = data.pop('plan_id',None)
                if self.path.endswith('/profile-language'):
                    language = data.pop('language',None)
                    core.require(language in LANGUAGES)
                    return self.reply(200,industry_desk.render(s.task,language,s.token,data))
                try:
                    cfg,report = industry_desk.parse(profiles,data)
                    if self.path.endswith('/profile-preview'):
                        return self.reply(200,industry_desk.render(s.task,ui,s.token,data,report))
                    if expected!=report['plan_id']:
                        return self.reply(200,industry_desk.render(s.task,ui,s.token,data,report,
                                                                   error=core.Problem('plan_changed')))
                    s.db,s.task,s.intake = create(cfg)
                    if s.intake:
                        s.intake.can_return = True
                except core.Problem as exc:
                    return self.reply(400,industry_desk.render(s.task,ui,s.token,data,error=exc))
                except (OSError,sqlite3.Error):
                    return self.reply(503,industry_desk.render(s.task,ui,s.token,data,
                                                               error=core.Problem('storage_error')))
                s.setup_profile = None
                if s.intake:
                    return self.reply(200,intake_views.render(s.intake,ui,s.token,company=s.company_enabled))
                return self.reply(200,business_desk.render(s,ui))
            if company:
                core.require(not ids)
                return self.reply(200,business_desk.post(s,ui,company,data))
            if s.writable and s.guided is None and (
                    self.path in {s.prefix+'/review-'+key for key in ('page','confirm','undo','next')}
                    or (self.path==s.prefix+'/review' and 'version' in data)):
                return self.review_page(ui,ids,data)
            if self.path == s.prefix+'/delete-task' and s.allow_delete:
                core.require(not ids)
                if not data:
                    plan = lifecycle.delete_task(s.db,s.task)
                    return self.reply(200,views.delete_preview(ui,s.token,plan))
                core.require(set(data)-{'holds'}=={'confirm','plan_id'})
                lifecycle.delete_task(s.db,s.task,expected=data['plan_id'],confirm=data['confirm']=='yes',
                                      confirm_holds=data.get('holds')=='yes')
                if s.intake:
                    s.intake.pending = None
                s.company_pending = None
                return self.reply(200,views.page(ui,'RUNE','<main class="receipt">'+views.labels(ui)['deleted']+'</main>'))
            if action:
                if s.intake is None:
                    return self.reply(403,'Disabled')
                core.require(not ids or action=='apply')
                if multipart and data.get('fmt')=='leads':
                    s.intake.check_scope(data)
                if action=='source':
                    if not s.intake.lead_sheet or not s.writable:
                        return self.reply(403,'Disabled')
                    s.intake.switch(data['source'],data.get('basis',''))
                    return self.reply(200,intake_views.render(s.intake,ui,s.token,copy=data.get('copy')=='yes',company=s.company_enabled))
                if action=='return':
                    if not (s.allow_export and s.writable and s.intake.kind=='form' and multipart):
                        return self.reply(403,'Disabled')
                    s.intake.preview_return(data)
                    result = None
                elif action=='writeback':
                    if not (s.allow_export and s.writable and s.intake.kind=='form' and multipart):
                        return self.reply(403,'Disabled')
                    try:
                        result = s.intake.writeback(data,ui)
                    except OSError:
                        raise core.Problem('output_failed') from None
                elif action == 'preview':
                    s.intake.preview(data)
                    result = None
                else:
                    result = s.intake.finish(action,data,ids)
                return self.reply(200,intake_views.render(s.intake,ui,s.token,result=result,
                                                         cancelled=action=='cancel',company=s.company_enabled))
            if self.path in (s.prefix+'/select', s.prefix+'/selection-json') and s.basis:
                core.require(not ids and data.pop('allowed',None)=='yes')
                if self.path == s.prefix+'/selection-json':
                    core.require(set(data) == {'payload'})
                    data = core.decode(data['payload'])
                result = selection.receive(s.db, s.task, data, s.basis)
            elif self.path == s.prefix+'/sample' and s.guided is not None:
                core.require(not ids and set(data) == {'expected'})
                try:
                    result = s.guided.apply(data['expected'])
                except core.Problem as err:
                    if str(err) == 'plan_changed':
                        return self.reply(409, receipt(ui,error='stale_plan'))
                    raise
            elif self.path == s.prefix+'/new' and s.allow_export and s.writable:
                core.require(not ids and (not data or data=={'platform':'company'}))
                company_batch = bool(data)
                report = exports.new_batch(s.db,s.task,company=company_batch)
                return self.reply(200,batch_receipt(ui,s.token,report,company_batch))
            elif self.path == s.prefix+'/batch' and s.allow_export:
                company_batch = data.pop('platform',None)
                core.require(not ids and set(data)=={'batch','format'} and company_batch in (None,'company'))
                core.require(re.fullmatch('[1-9][0-9]{0,18}',data['batch']))
                report = exports.replay(s.db,s.task,int(data['batch']),company=company_batch=='company')
                raw = exports.serialize(report,data['format'])
                name = f"batch-{report['batch']}-skipped-{report['skipped']}.{data['format']}"
                return self.reply(200,raw,name)
            elif self.path == s.prefix+'/approved' and s.allow_export:
                core.require(not ids and set(data)-EXPORT_OPTIONS.keys() == {'format','filters','expected'})
                fmt = data['format']
                core.require(fmt in ('csv','json'))
                try:
                    report = exports.approved(s.db, s.task, core.decode(data['filters']), **export_options(data))
                    if not report['total'] or report['items_sha256'] != data['expected']:
                        return self.reply(409, receipt(ui, error='export_changed'))
                    raw = exports.serialize(report, fmt)
                except core.Problem as err:
                    if str(err) == 'export_too_large':
                        return self.reply(413, receipt(ui, error='export_large'))
                    raise
                return self.reply(200, raw, 'approved.'+fmt)
            elif self.path == s.prefix+'/browser-stop' and s.allow_stop:
                core.require(not ids and set(data) == {'run'})
                result = handoff.operate(s.db, s.task, data['run'], 'stop')
            elif self.path == s.prefix+'/follow' and s.writable:
                core.require(set(data)-{'clear_note','note','day','shortcut'}=={'status','queue'})
                clear = 'clear_note' in data
                value = data.get('note','')
                core.require(not clear or (data['clear_note']=='yes' and not value))
                note = dict(note=value) if clear or value else {}
                shortcut = data.get('shortcut')
                core.require(not (shortcut and data.get('day')))
                if shortcut or data.get('day'):
                    note['next_contact'] = ('' if shortcut=='clear_date' else
                                            follow.shortcut(shortcut) if shortcut else data['day'])
                items = []
                for value in ids:
                    core.require(re.fullmatch(r'[1-9][0-9]{0,18}:[0-9]{1,19}',value))
                    ident,version = map(int,value.split(':'))
                    items.append(dict(id=ident,expected=version,status=data['status'],**note))
                queue = review_return(s.db,s.task,data['queue'],[],None)
                result = follow.save(s.db,s.task,items)
            elif self.path == s.prefix+'/note-decision' and s.writable and s.guided is None:
                import calls
                core.require(set(data)=={'decision','version'} and len(ids)==1 and
                             re.fullmatch('[1-9][0-9]{0,18}',ids[0]) and core.in_range('id',int(ids[0])))
                result = calls.decide(s.db,s.task,int(ids[0]),data['version'],data['decision'])
                queue = dict(id=ids[0])
            elif self.path == s.prefix+'/review' and s.writable:
                core.require(set(data) <= {'expected','status','note','queue'})
                core.require(all(re.fullmatch('[1-9][0-9]{0,18}', value) for value in ids))
                ids = [int(x) for x in ids]
                queue = review_return(s.db,s.task,data.get('queue'),ids,data['expected'])
                result = core.review(s.db,s.task,ids,data['status'],data.get('note',''),data['expected'])
            else:
                return self.reply(403,'Disabled')
            self.reply(200,receipt(ui,result,guided=s.guided is not None,queue=queue))
        except (KeyError,ValueError,sqlite3.Error) as exc:
            if str(exc) in ('task_changed_reconnect','database_changed_reconnect'):
                return self.reply(409,receipt(ui,error='reconnect'))
            if authenticated and str(exc) in ('stale_page','close_readers','deleted_close_readers_checkpoint_required'):
                return self.reply(409,receipt(ui,error=str(exc)))
            if company:
                code = str(exc) if isinstance(exc,core.Problem) else 'invalid_company_input'
                status = 409 if code=='plan_changed' else 413 if code=='size_limit' else 400
                return self.reply(status,business_desk.render(s,ui,error=code))
            if authenticated and action and s.intake is not None:
                code = str(exc) if isinstance(exc,core.Problem) else 'invalid_input_or_storage'
                status = 409 if code=='plan_changed' else 413 if code=='size_limit' else 400
                try:
                    page = intake_views.render(s.intake,ui,s.token,copy=action=='writeback',error=exc if isinstance(exc,core.Problem) else code,company=s.company_enabled)
                except (ValueError,sqlite3.Error):
                    return self.reply(503,'Could not read local state. Check intake-log before retrying.')
                return self.reply(status, page)
            self.reply(400,receipt(ui,error='invalid' if action else 'conflict'))


class LoopbackServer(HTTPServer):
    def server_bind(self):
        # HTTPServer asks DNS for a display name before printing our ready URL.
        # The numeric loopback endpoint is the only authority we serve.
        core.require(self.server_address[0]=='127.0.0.1','loopback_required')
        portable.bind(self)
        TCPServer.server_bind(self)
        self.server_name,self.server_port=self.server_address


class Incoming:
    """Buffer one bounded HTTP request. Never pass a live reader to the desk."""
    def __init__(self, timeout):
        self.timeout = timeout
        self.deadline = time.monotonic()+30
        self.data = bytearray()
        self.size = None

    def ready(self, client):
        chunk = client.recv(65536)
        if not chunk:
            return True
        if not self.data:
            self.deadline = time.monotonic()+self.timeout
        self.data.extend(chunk)
        if self.size is None:
            end = re.search(rb'\r?\n\r?\n',self.data)
            if not end:
                return len(self.data) >= 131072
            stream = io.BytesIO(self.data[:end.end()])
            stream.readline()
            try:
                headers = parse_headers(stream)
            except HTTPException:
                return True
            length = headers.get('Content-Length','0')
            # Page validates framing, authorization and endpoint-specific limits.
            if not re.fullmatch('[0-9]{1,8}',length) or int(length)>intake_desk.MAX_BODY:
                return True
            self.size = end.end()+int(length)
        return len(self.data)>=self.size


class Local(LoopbackServer):
    # Read partial requests independently. SQLite stays on the serving thread.
    setup_profile = None
    buffered = None
    waiting = None
    max_waiting = 16

    def serve_forever(self, poll_interval=0.05):
        with selectors.DefaultSelector() as waiting:
            self.waiting = waiting
            try:
                super().serve_forever(poll_interval=poll_interval)
            finally:
                self.waiting = None
                for key in list(waiting.get_map().values()):
                    self.shutdown_request(key.fileobj)

    def process_request(self, request, client_address):
        if self.waiting is None:  # handle_request() processes one known client.
            return super().process_request(request, client_address)
        if len(self.waiting.get_map()) >= self.max_waiting:
            idle = [key for key in self.waiting.get_map().values() if not key.data[1].data]
            if not idle:
                self.shutdown_request(request)
                return
            oldest = min(idle,key=lambda key:key.data[1].deadline).fileobj
            self.waiting.unregister(oldest)
            self.shutdown_request(oldest)
        self.waiting.register(request, selectors.EVENT_READ,
                              (client_address, Incoming(request.gettimeout())))
        request.setblocking(False)

    def service_actions(self):
        if self.intake is not None:
            self.intake.expire()
        if self.company_pending and self.company_pending[0]<=time.monotonic():
            self.company_pending = None
        for key, _ in self.waiting.select(0) if self.waiting.get_map() else ():
            client = key.fileobj
            address, incoming = key.data
            try:
                if time.monotonic() < incoming.deadline and not incoming.ready(client):
                    continue
            except (OSError,ValueError):
                self.waiting.unregister(client)
                self.shutdown_request(client)
                continue
            self.waiting.unregister(client)
            remaining = incoming.deadline-time.monotonic()
            if remaining <= 0:
                self.shutdown_request(client)
                continue
            try:
                client.settimeout(remaining)
                self.buffered = incoming.data
                super().process_request(client, address)
            except Exception:
                self.handle_error(client, address)
                self.shutdown_request(client)
            except BaseException:
                self.shutdown_request(client)
                raise
            finally:
                self.buffered = None
        now = time.monotonic()
        for key in list(self.waiting.get_map().values()):
            if now >= key.data[1].deadline:
                self.waiting.unregister(key.fileobj)
                self.shutdown_request(key.fileobj)

    def get_request(self):
        client, addr = super().get_request()
        client.settimeout(4)
        return client, addr

    def handle_error(self,request,client_address):
        pass


def server(db, task, basis, writable, demo=None, allow_stop=False, allow_export=False, *, guided=None,
           intake=None,company=False,company_first=False):
    task = core.SessionTask(db,task)
    core.require(guided is None or (not basis and writable and not demo and not allow_stop and allow_export))
    core.require(intake is None or (isinstance(intake, intake_desk.Session)
                 and intake.db is db and intake.task == task and guided is None and not demo),
                 'invalid_intake_session')
    if intake is not None:
        core.require(task.identity == intake.task.identity,'task_changed_reconnect')
    trial = GuidedSample(db,task,guided) if guided is not None else None
    return _listener(db,task,basis,writable,demo,trial,intake,allow_stop,allow_export,company,company_first)


def _listener(db,task,basis,writable,demo,trial,intake,allow_stop,allow_export,company,company_first):
    s = Local(('127.0.0.1',0),Page)
    s.undo = s.review_plan = s.company_pending = None
    s.company_enabled,s.company_first = company,company_first
    s.allow_delete = False
    s.demo = demo
    s.guided = trial
    s.intake = intake
    if intake:
        intake.can_return = writable and allow_export and not intake.synthetic
    s.allow_stop = allow_stop
    s.allow_export = allow_export
    s.host = '127.0.0.1:'+str(s.server_port)
    s.db,s.task,s.basis,s.writable = db,task,basis,writable
    s.prefix = '/'+secrets.token_urlsafe(24)
    s.token = secrets.token_urlsafe(32)
    return s


def serve(db,task,basis,writable,demo=None,allow_stop=False,allow_export=False,*,guided=None,intake=None,allow_delete=False,launch=None,company=False,company_first=False):
    with server(db,task,basis,writable,demo,allow_stop,allow_export,guided=guided,intake=intake,company=company,company_first=company_first) as s:
        s.allow_delete = allow_delete
        _start(s,launch)


def setup_industry(task,profiles,create,*,allow_delete=False,launch=None,company=False):
    with _listener(None,task,'',True,None,None,None,False,True,company,False) as s:
        s.allow_delete = allow_delete
        s.setup_profile = profiles,create
        try:
            _start(s,launch)
        finally:
            if s.db is not None:
                s.db.close()


def _start(s,launch):
    intake = s.intake
    entry = '/business' if s.company_first else '/intake' if intake is not None or s.setup_profile else '/'
    address = 'http://'+s.host+s.prefix+entry
    interactive = s.setup_profile or (intake and intake.lead_sheet)
    if launch=='auto' or (launch is None and interactive and portable.console(sys.stdin)):
        if not portable.open_browser(address):
            if not portable.console(sys.stderr):
                raise core.Problem('browser_unavailable')
            print(address,file=sys.stderr,flush=True)
    else:
        core.require(not launch or portable.console(sys.stderr),'interactive_terminal_required')
        print(address,file=sys.stderr,flush=True)
    s.serve_forever()
