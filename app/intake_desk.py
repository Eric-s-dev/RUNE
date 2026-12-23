"""Strict browser upload framing and a single short-lived, in-memory import preview."""
import re
import secrets
import sqlite3
import time

import core
import portable
import intake
import leads
import ledger
import selection
import support
from core import require

MAX_BODY = leads.sheets.LIMIT + 98304
LIFETIME = 300
FIELDS = {'csrf', 'ui', 'allowed', 'fmt', 'mapping', 'upload', 'pasted'}
SHEET_FIELDS = FIELDS-{'allowed'} | {'offset'}
MAP_FIELDS = {'mapid':'source_id','maptext':'text','mapcontext':'context','mapregion':'region',
              'maplang':'language','maptime':'published','mappermit':'permission',
              'mapplan':'campaign','mapcreative':'creative','mapremark':'remark','maptag':'tag'}
DECISIONS = {f'decision{i}' for i in range(128)}
EXTRAS = set(MAP_FIELDS) | DECISIONS | {'mode','sheet','output','allrows','account','scopekey','verified'}
BOUNDARY = re.compile(r'multipart/form-data;[ \t]*boundary=(?:"([a-zA-Z0-9._+-]{1,70})"|([a-zA-Z0-9._+-]{1,70}))', re.I)
PART = re.compile(rb'Content-Disposition: form-data; name="([a-z0-9]{2,12})"'
                  rb'(?:; filename="([^"\x00-\x1f\x7f]{0,1024})")?', re.I)
FILE_MIME = re.compile(rb'Content-Type: [a-z0-9_.+-]+/[a-z0-9_.+-]+(?:; charset=utf-8)?', re.I)


def form(raw, content_type, *, company=False):
    """Accept the exact flat form emitted by this desk. No filename, path or MIME dispatch."""
    boundary = BOUNDARY.fullmatch(content_type)
    require(boundary and 0 < len(raw) <= MAX_BODY, 'invalid_upload')
    sep = b'--' + (boundary[1] or boundary[2]).encode('ascii')
    require(raw.startswith(sep+b'\r\n'), 'invalid_upload')
    parts = raw[len(sep):].split(b'\r\n'+sep, len(FIELDS)+len(EXTRAS)+1)
    require(len(parts) >= (4 if company else len(FIELDS)+1) and parts[-1] in (b'--',b'--\r\n'), 'invalid_upload')
    allowed = {'csrf','ui','upload','source','basis','plan','confirm'} if company else FIELDS | SHEET_FIELDS | EXTRAS
    fields = {}
    suffix = ''
    for part in parts[:-1]:
        require(part.startswith(b'\r\n'), 'invalid_upload')
        headings, blank, payload = part[2:].partition(b'\r\n\r\n')
        require(blank and len(headings) <= 2048, 'invalid_upload')
        headers = headings.split(b'\r\n')
        disp = PART.fullmatch(headers[0])
        require(disp, 'invalid_upload')
        key = disp[1].decode('ascii')
        require(key in allowed and key not in fields, 'invalid_upload')
        if key == 'upload':
            require(disp[2] is not None and (disp[2] or not payload)
                    and (len(headers)==1 or (len(headers)==2 and FILE_MIME.fullmatch(headers[1]))),
                    'invalid_upload')
            extensions = ('.xlsx','.csv','.tsv') if company else ('.xls','.xlsm','.xlsx')
            suffix = next((s for s in extensions if disp[2].lower().endswith(s.encode())), '')
        else:
            require(disp[2] is None and len(headers)==1, 'invalid_upload')
        require(len(payload) <= (leads.sheets.LIMIT if key in ('upload','pasted') else 4096), 'size_limit')
        fields[key] = [payload if key == 'upload' else payload.decode('utf-8')]
    if company:
        require('upload' in fields and suffix,'invalid_company_format')
        fields['suffix'] = [suffix]
    elif fields.get('fmt')==['leads']:
        require(set(fields)-EXTRAS==SHEET_FIELDS,'invalid_upload')
        if suffix:
            fields['suffix'] = [suffix]
    else:
        require(len(fields.get('upload',[b''])[0])<=intake.LIMIT and
                len(fields.get('pasted',[''])[0].encode())<=intake.LIMIT,'size_limit')
        require(set(fields)==FIELDS,'invalid_upload')
        if suffix=='.xlsx':
            fields['suffix'] = [suffix]
    return fields


def sheet_choices(fields,mapping):
    # The re-upload is fresh input. Match names against that file again in
    # leads.columns, including private fields and the full permission gate.
    selected = dict(mapping or {})
    excluded = []
    def use(field,name):
        require(field not in selected or selected[field]==name,'invalid_mapping')
        selected[field] = name
    for key in (set(MAP_FIELDS)|DECISIONS).intersection(fields):
        value = fields[key]
        if key in MAP_FIELDS:
            if value:
                use(MAP_FIELDS[key],value)
            continue
        action,_,header = value.partition(':')
        require(header and action in ('use','ignore'),'invalid_mapping')
        if action=='use':
            use('permission',header)
        else:
            excluded.append(header)
    return selected or mapping,excluded


class Session:
    """Scope changes invalidate existing previews and open upload forms."""
    def __init__(self, db, task, source, basis, *, synthetic=False, kind='form', lead_sheet=False):
        self.daily = False
        self.lead_sheet = lead_sheet
        self.can_return = False
        require(kind in ('form','support'),'invalid_intake_kind')
        self.kind = kind
        intake.source_name(source)
        selection.excerpt(basis,240)
        task = core.SessionTask(db,task)
        if synthetic:
            require(db.execute('PRAGMA database_list').fetchone()[2] == ''
                    and source == 'web' and basis == 'synthetic', 'invalid_sample')
        self.db, self.task, self.source, self.basis = db,task,source,basis
        self.synthetic = synthetic
        self.pending = None
        self.scopekey = secrets.token_hex(16)
        self.accounts = {source:basis}
        if lead_sheet and ledger.exists(db,'ad_sources'):
            self.accounts.update(db.execute('SELECT source,basis FROM ad_sources WHERE task=?',(task,)))
            self.accounts[source] = basis
        if lead_sheet and ledger.exists(db,'intake_log'):
            for name,summary in db.execute('SELECT source,summary FROM intake_log WHERE task=?',(task,)):
                if core.decode(summary).get('kind')=='leads':
                    self.accounts.setdefault(name,'')

    def switch(self,source,basis):
        require(self.lead_sheet and not self.synthetic,'local_operator_required')
        intake.source_name(source)
        basis = basis.strip() or self.accounts.get(source,'')
        selection.excerpt(basis,240)
        import assessment
        assessment.validate_reason(basis)
        self.source,self.basis = source,basis
        self.accounts[source] = basis
        self.scopekey = secrets.token_hex(16)
        self.pending = None

    def remember(self):
        self.db.execute("""CREATE TABLE IF NOT EXISTS ad_sources(
            task TEXT REFERENCES tasks(name) ON DELETE CASCADE,source TEXT,basis TEXT,
            PRIMARY KEY(task,source))""")
        self.db.execute('INSERT OR REPLACE INTO ad_sources VALUES(?,?,?)',(self.task,self.source,self.basis))

    def other_source(self,batch):
        if len(self.accounts)<2 or not ledger.exists(self.db,'intake_keys'):
            return
        from collections import Counter
        refs = {item['source_id'] for _,item in batch.rows}
        counts = Counter()
        scope,params = ledger.visible(self.db,self.task)
        for name,raw in self.db.execute("""SELECT origin,evidence FROM leads WHERE task=?
                AND origin GLOB 'intake:*' AND status!='withheld'"""+scope,[self.task]+params):
            if name[7:] in self.accounts and core.decode(raw)['source_id'] in refs:
                counts[name[7:]] += 1
        if counts:
            best,n = counts.most_common(1)[0]
            if n>len(refs)/2 and n>counts[self.source]:
                return best

    def check_scope(self,fields):
        require(fields.pop('account',self.source)==self.source and
                fields.pop('scopekey',self.scopekey)==self.scopekey,'plan_changed')

    def preview_return(self,fields):
        import outcomes
        self.pending = None
        require(fields.get('fmt')=='leads' and fields.get('upload') and not fields['pasted'],'choose_one_input')
        batch = outcomes.Batch(self.db,self.task,self.source,fields['upload'])
        plan = batch.run(self.db,self.task,self.source)
        self.pending = dict(version=self._version(True),ticket=secrets.token_urlsafe(32),
                            expiry=time.monotonic()+LIFETIME,batch=batch,plan=plan,returning=True)

    def _version(self,advertising=False):
        # A source commit, deletion or review (including an ABA transition)
        # invalidates cached excerpts. Recompute the full plan under lock on apply.
        scope = 'support:'+self.source if self.kind=='support' else self.source
        with core.read_snapshot(self.db):
            core.config(self.db,self.task)
            if not intake._initialized(self.db):
                return None,0,None,None,None
            last = self.db.execute('SELECT max(id) FROM intake_log WHERE task=? AND source=?',
                                   (self.task,scope)).fetchone()[0]
            version = self.db.execute("""SELECT count(DISTINCT l.id),max(l.id),max(h.rowid)
                FROM leads l LEFT JOIN history h ON h.lead=l.id WHERE l.task=? AND l.origin=?""",
                (self.task,'intake:'+scope)).fetchone()
            audit = self.db.execute('SELECT max(id) FROM audit_events WHERE task=?',(self.task,)).fetchone()[0] if (
                advertising and core.ledger.exists(self.db,'audit_events')) else None
            return (last,*version,audit)

    def expire(self, *, check_changes=False):
        if self.pending is None:
            return
        if time.monotonic() >= self.pending['expiry']:
            self.pending = None
        elif check_changes:
            try:
                if self.pending['version'] != self._version('sheet' in self.pending['plan'] or self.pending.get('returning')):
                    self.pending = None
            except sqlite3.Error:
                self.pending = None
                raise

    def writeback(self,fields,ui='zh'):
        import writeback
        require(fields.get('fmt')=='leads' and fields.get('upload') and not fields['pasted'],'choose_one_input')
        from pathlib import Path
        require(portable.output_location(Path(fields.get('output',''))),'output_required')
        mapping,excluded = sheet_choices(fields,core.decode(fields['mapping']) if fields['mapping'].strip() else None)
        result = writeback.run(self.db,self.task,self.source,fields['upload'],fields['output'],
                             check_source=self.other_source if self.lead_sheet and fields.get('verified')!='yes' else None,
                             all_rows=fields.get('allrows')=='yes',lang=ui,
                             waiting_only=fields.get('allrows')=='waiting',sheet_name=fields.get('sheet') or None,
                             suffix=fields.get('suffix',''),mapping=mapping,not_permission=excluded)

        if result['written']:
            result['output'] = str(Path(fields['output']).expanduser())
        return result

    def preview(self, fields):
        self.pending = None
        provider = support if self.kind=='support' else intake
        if self.synthetic:
            require(set(fields) == {'sample'}, 'invalid_sample')
            batch = provider.Batch(provider.sample(fields['sample']), 'csv')
        else:
            if fields.get('fmt')!='leads' and fields.get('suffix')=='.xlsx':
                fields = dict(fields)
                fields.pop('suffix')
                require(self.kind!='form','use_lead_sheet')
            sheet = fields.get('fmt')=='leads' and self.kind=='form'
            base = set(fields)-EXTRAS-{'suffix'} if sheet else set(fields)
            require(base == (SHEET_FIELDS if sheet else FIELDS)-{'ui','csrf'}, 'invalid_upload')
            require(sheet or fields['allowed']=='yes', 'permission_required')
            require(bool(fields['upload']) != bool(fields['pasted']), 'choose_one_input')
            mapping = None
            if fields['mapping'].strip():
                mapping = core.decode(fields['mapping'])
                require(isinstance(mapping,dict), 'invalid_mapping')
            payload = fields['upload'] or fields['pasted']
            if sheet:
                data = payload if isinstance(payload,bytes) else payload.encode('utf-8-sig')
                mapping,excluded = sheet_choices(fields,mapping)
                mode = fields.get('mode','own_ad')
                require(mode in ('own_ad','keywords'),'invalid_mapping')
                batch = leads.Batch(data,mapping=mapping,db=self.db,offset=fields['offset'] or None,
                                    not_permission=excluded,owned=mode=='own_ad',
                                    suffix=fields.get('suffix',''),sheet_name=fields.get('sheet') or None)
            else:
                if isinstance(payload,bytes):
                    try:
                        payload = payload.decode('utf-8')
                    except UnicodeDecodeError:
                        raise core.Problem('invalid_encoding') from None
                batch = provider.Batch(payload, fields['fmt'], mapping)
        snippets = []
        advertising = isinstance(batch,leads.Batch)
        version = self._version(advertising)
        plan = batch.run(self.db,self.task,self.source,self.basis,preview_rows=snippets)
        if advertising and self.lead_sheet:
            plan['other_source'] = self.other_source(batch)
        require(self._version(advertising) == version, 'plan_changed')
        self.pending = dict(version=version, ticket=secrets.token_urlsafe(32), expiry=time.monotonic()+LIFETIME,
                            batch=batch, plan=plan, rows=snippets)

    def finish(self, action, fields, ids=()):
        self.expire(check_changes=True)
        returning = self.pending and self.pending.get('returning')
        require(not ids or returning and action=='apply','invalid_form')
        choices = {}
        if returning and action=='apply':
            for key in list(fields):
                if re.fullmatch('group[1-9][0-9]{0,4}',key):
                    selected = fields.pop(key)
                    if selected:
                        choices[int(key[5:])] = selected
        permitted = {'ticket'}
        if action == 'apply':
            permitted.add('confirm_holds')
            if self.pending and self.pending['plan'].get('sheet',{}).get('statement'):
                permitted.add('confirm_batch')
            if self.kind == 'support' or (self.pending and self.pending['plan'].get('sheet')):
                permitted.add('confirm_updates')
        require(action in ('apply','cancel') and 'ticket' in fields and set(fields) <= permitted
                and all(v=='yes' for k,v in fields.items() if k!='ticket'), 'invalid_form')
        pending = self.pending
        require(pending and secrets.compare_digest(pending['ticket'].encode(),fields['ticket'].encode()),
                'plan_changed')
        self.pending = None
        if action == 'cancel':
            return None
        if returning:
            require(set(fields)=={'ticket'} and all(re.fullmatch('[0-9]{1,5}',x) for x in ids),'invalid_form')
            result = pending['batch'].run(self.db,self.task,self.source,expected=pending['plan']['plan_id'],
                                          accept=[int(x) for x in ids],choices=choices)
            return dict(result,returned=True)

        def check_ticket():
            require(pending['version'] == self._version('sheet' in pending['plan']) and time.monotonic() < pending['expiry'],
                    'plan_changed')
            if self.lead_sheet and pending['plan'].get('sheet'):
                if self.daily:
                    import workbench
                    workbench.remember(self)
                else:
                    self.remember()

        options = {}
        if pending['plan'].get('sheet'):
            options['confirm_batch'] = fields.get('confirm_batch')=='yes'
        if self.kind == 'support' or pending['plan'].get('sheet'):
            options['confirm_updates'] = fields.get('confirm_updates')=='yes'
        return pending['batch'].run(self.db,self.task,self.source,self.basis,
                                    expected=pending['plan']['plan_id'], before_write=check_ticket,
                                    confirm_holds=fields.get('confirm_holds')=='yes', **options)
