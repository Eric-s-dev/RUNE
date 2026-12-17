"""Single task, single process. No scripting, third-party assets or outbound calls."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import re
import secrets
import selectors
import sqlite3
import time
import sys
from urllib.parse import parse_qs, urlsplit
import core
import exports
import selection
import handoff

from labels import LANGUAGES
from views import render, receipt, check_query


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


class Page(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self, status, content, attachment=None):
        raw = content if isinstance(content, bytes) else content.encode()
        self.send_response(status)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        # no-referrer can suppress Origin even for same-origin form submissions.
        # Keep strict POST verification and never forward a referrer off origin.
        self.send_header('Referrer-Policy','same-origin')
        self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        mime = 'text/html'
        if attachment:
            core.require(attachment in ('page.json', 'approved.json', 'approved.csv'))
            self.send_header('Content-Disposition', f'attachment; filename="{attachment}"')
            mime = 'text/csv' if attachment.endswith('.csv') else 'application/json'
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def same_site(self, *, writing):
        sites = self.headers.get_all('Sec-Fetch-Site', [])
        return (self.headers.get_all('Host') == [self.server.host]
                and (not sites or sites == ['same-origin'] or (not writing and sites == ['none'])))

    def do_GET(self):
        s = self.server
        if not self.same_site(writing=False):
            return self.reply(403,'Forbidden')
        ui = 'zh'
        try:
            u = urlsplit(self.path)
            if u.netloc or u.path not in (s.prefix+'/', s.prefix+'/export'):
                return self.reply(404,'Not found')
            core.require(not u.fragment and not re.search(r'%(?![a-fA-F0-9]{2})', u.query))
            params = (parse_qs(u.query, max_num_fields=18, errors='strict',
                               strict_parsing=True, keep_blank_values=True) if u.query else {})
            core.require(all(len(values) == 1 for values in params.values()))
            check_query({k:v[0] for k,v in params.items()}, page_export=u.path == s.prefix+'/export')
            q = {k:v[0] for k,v in params.items() if v[0]}
            core.require(q.get('ui','zh') in LANGUAGES)
            ui = q.get('ui','zh')
            body, result = render(s.db,s.task,q,s.token,s.basis,s.writable,s.demo,s.allow_stop,s.allow_export,
                                  guided=s.guided)
            if u.path == s.prefix+'/export':
                return self.reply(200,core.dumps(result),'page.json')
            self.reply(200,body)
        except (ValueError,sqlite3.Error):
            self.reply(400,receipt(ui,error='invalid'))

    def do_POST(self):
        s = self.server
        if (not self.same_site(writing=True) or self.headers.get_all('Origin') != ['http://'+s.host]
                or len(self.headers.get_all('Content-Type', [])) != 1
                or self.headers.get_content_type() != 'application/x-www-form-urlencoded'
                or self.headers.get('Transfer-Encoding') is not None):
            return self.reply(403,'Forbidden')
        ui = 'zh'
        try:
            core.require(len(self.headers.get_all('Content-Length',[])) == 1)
            length = self.headers['Content-Length']
            core.require(re.fullmatch(r'[0-9]{1,5}', length))
            size = int(length)
            core.require(0 < size <= 65536)
            raw = self.rfile.read(size)
            core.require(len(raw) == size and not re.search(rb'%(?![a-fA-F0-9]{2})', raw))
            fields = parse_qs(raw.decode(), max_num_fields=110, errors='strict',
                              strict_parsing=True, keep_blank_values=True)
            if fields.pop('csrf',None) != [s.token]:
                return self.reply(403,'Forbidden')
            ids = fields.pop('ids',[])
            core.require(all(len(values) == 1 for values in fields.values()))
            data = {k:v[0] for k,v in fields.items()}
            core.require(data.get('ui','zh') in LANGUAGES)
            ui = data.pop('ui','zh')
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
            elif self.path == s.prefix+'/approved' and s.allow_export:
                core.require(not ids and set(data) == {'format','filters','expected'})
                fmt = data['format']
                core.require(fmt in ('csv','json'))
                try:
                    report = exports.approved(s.db, s.task, core.decode(data['filters']))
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
            elif self.path == s.prefix+'/review' and s.writable:
                core.require(set(data) <= {'expected','status','note'})
                core.require(all(re.fullmatch('[1-9][0-9]{0,18}', value) for value in ids))
                result = core.review(s.db,s.task,[int(x) for x in ids],data['status'],data.get('note',''),data['expected'])
            else:
                return self.reply(403,'Disabled')
            self.reply(200,receipt(ui,result,guided=s.guided is not None))
        except (KeyError,ValueError,sqlite3.Error):
            self.reply(400,receipt(ui,error='conflict'))


class Local(HTTPServer):
    # Browsers can open spare TCP connections without sending a request.
    # Keep those separate until readable. Serve SQLite on its original thread.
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
            self.shutdown_request(request)
            return
        self.waiting.register(request, selectors.EVENT_READ,
                              (client_address, time.monotonic() + request.gettimeout()))

    def service_actions(self):
        for key, _ in self.waiting.select(0):
            client = key.fileobj
            self.waiting.unregister(client)
            try:
                super().process_request(client, key.data[0])
            except Exception:
                self.handle_error(client, key.data[0])
                self.shutdown_request(client)
            except BaseException:
                self.shutdown_request(client)
                raise
        now = time.monotonic()
        for key in list(self.waiting.get_map().values()):
            if now >= key.data[1]:
                self.waiting.unregister(key.fileobj)
                self.shutdown_request(key.fileobj)

    def get_request(self):
        client, addr = super().get_request()
        client.settimeout(4)
        return client, addr

    def handle_error(self,request,client_address):
        pass


def server(db, task, basis, writable, demo=None, allow_stop=False, allow_export=False, *, guided=None):
    core.config(db,task)
    core.require(guided is None or (not basis and writable and not demo and not allow_stop and allow_export))
    trial = GuidedSample(db,task,guided) if guided is not None else None
    s = Local(('127.0.0.1',0),Page)
    s.demo = demo
    s.guided = trial
    s.allow_stop = allow_stop
    s.allow_export = allow_export
    s.host = '127.0.0.1:'+str(s.server_port)
    s.db,s.task,s.basis,s.writable = db,task,basis,writable
    s.prefix = '/'+secrets.token_urlsafe(24)
    s.token = secrets.token_urlsafe(32)
    return s


def serve(db,task,basis,writable,demo=None,allow_stop=False,allow_export=False,*,guided=None):
    with server(db,task,basis,writable,demo,allow_stop,allow_export,guided=guided) as s:
        print('http://'+s.host+s.prefix+'/',file=sys.stderr,flush=True)
        s.serve_forever()
