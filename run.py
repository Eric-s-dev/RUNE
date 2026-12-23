"""Standard-library entry point. Use python3 -I -S -B run.py ..."""
import argparse
import csv
import os
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'app'))
import core
import ledger
import lifecycle
import browser_demo
import handoff
import selection
import feeds
import eforms
import mcp
import ports
import adapters
import hosts
import desk
import storage
import exports
import follow
import rescore
import performance
import industry
import notice
import permissions
import portable


def read_bytes(path,limit=2**20):
    if path == '-':
        data = sys.stdin.buffer.read(limit + 1)
    else:
        target = Path(path)
        try:
            with portable.input_file(target) as f:
                data = f.read(limit + 1)
        except OSError as error:
            sheet = target.suffix.lower() in ('.csv','.tsv','.xlsx')
            if portable.failure(error, sheet=sheet) == 'sheet_busy':
                raise core.Problem('sheet_busy') from None
            raise
    core.require(len(data) <= limit, 'size_limit')
    return data


def read(path):
    return read_bytes(path).decode('utf-8-sig')


def parser():
    p = argparse.ArgumentParser(
        allow_abbrev=False, description=f"{notice.PRODUCT}. Local evidence review. All dates require time and UTC offset.",
        epilog=f"{notice.SPDX} · No warranty. Use the license command for terms and redistribution rights.")
    p.add_argument('--version', action='version',
                   version=f'RUNE {notice.VERSION} · {notice.SPDX}')
    state = p.add_mutually_exclusive_group()
    state.add_argument('--user-state', dest='state', action='store_const', const='user',
                       help='Use the shared RUNE user data directory')
    state.add_argument('--state', type=Path,
                   help='Private state directory for persistent tasks (default: '+
                        ('LOCALAPPDATA/rune' if portable.WINDOWS else '.state beside run.py')+')')
    p.add_argument('--operator',help='Local operator code, never a name, credential or contact detail')
    commands = p.add_subparsers(dest='action', required=True)
    commands.add_parser('plugin', help='Serve the plugin workspace with per-user grants')
    access = commands.add_parser('grant', help='Manage plugin permissions in user storage', allow_abbrev=False)
    operations = access.add_subparsers(dest='operation', required=True)
    operations.add_parser('show')
    operations.add_parser('revoke')
    replace = operations.add_parser('set', help='Replace all optional permissions', allow_abbrev=False)
    for key in permissions.FLAGS:
        replace.add_argument('--'+key.replace('_','-'), action='store_true')
    for key in permissions.BASES:
        replace.add_argument('--'+key.replace('_','-'), default='')
    replace.add_argument('--operator', default=argparse.SUPPRESS)
    doctor = commands.add_parser('doctor', help='Test our CLI and read-only MCP locally with synthetic data')
    doctor.add_argument('--host', choices=hosts.HOSTS, help='Check one generated preview only. No external host starts')
    probe = commands.add_parser('host-check', allow_abbrev=False,
                                help='Exercise the synthetic stdio target. No host, account or settings access')
    mode = probe.add_mutually_exclusive_group()
    mode.add_argument('--preview', choices=hosts.HOSTS, help='Print a private, inert fixture-only launch fragment')
    mode.add_argument('--pair', choices=[mcp.MODERN, *mcp.LEGACY],
                      help='Emit one synthetic client observation and server receipt')
    mode.add_argument('--verify-pair', action='store_true', help='Compare a redacted pair from stdin (4 KiB)')
    commands.add_parser('license', help='Print local copyright and GPLv3 terms without creating a database')

    def command(name, help):
        sub = commands.add_parser(name, help=help, allow_abbrev=False)
        sub.add_argument('task',nargs='?' if name in ('mcp','preview') else None)
        return sub
    demo = commands.add_parser('demo',help='Offline, temporary synthetic review workspace', allow_abbrev=False)
    demo.add_argument('--open-browser',action='store_true',help='Open the demo in the default browser')
    demo.add_argument('--guided',action='store_true',
                      help='Start empty and confirm the built-in sample twice before review and export')
    demo.add_argument('business',choices=['geo','logistics'],nargs='?',default='geo')
    demo.add_argument('--channel', choices=['all', *adapters.DEMO_NAMES],
                      help='Use bundled, decoded synthetic responses for the review desk')
    demo.add_argument('--capability', help='Select one channel variant')
    batch = commands.add_parser('intake-demo',allow_abbrev=False,help='Try fixed synthetic form or support batches in memory')
    batch.add_argument('--kind',choices=('form','support'),default='form')
    batch.add_argument('business',choices=['geo','logistics'],nargs='?',default='geo')
    daily = commands.add_parser('workbench',allow_abbrev=False,help='Open or resume the private sales desk')
    daily.add_argument('--task',help='Choose another local task')
    lane = daily.add_mutually_exclusive_group()
    lane.add_argument('--companies',action='store_true',help='Open company prospecting directly')
    lane.add_argument('--ads',action='store_true',help='Open ad lead intake directly')
    daily.add_argument('--manual',action='store_true',help='Show the link on an interactive terminal only')
    leads = command('leads','Open the shared lead sheet desk with local review, follow-up and export')
    leads.add_argument('--source',default='ads',help='Use a stable distinct name per ad account')
    leads.add_argument('--basis',help='Permission reference without personal information')
    leads.add_argument('--allow-delete',action='store_true',help='Enable confirmed task deletion in this desk')
    leads.add_argument('--business',choices=('geo','logistics','other'),help='Choose other for a custom profile in the desk')
    trial = command('profile','Try synthetic samples or confirm an empty task with --apply PLAN_ID')
    trial.add_argument('business')
    trial.add_argument('--from-task')
    trial.add_argument('--no-common',dest='use_common',action='store_false',default=None)
    trial.add_argument('--discard-unmatched',action='store_true')
    for key in industry.KEYS:
        trial.add_argument('--'+('topic' if key=='topics' else key.replace('_','-')),dest=key,action='append')
    trial.add_argument('--sample',action='append')
    trial.add_argument('--apply',metavar='PLAN_ID')
    c = command('create','Freeze a new task from a business profile')
    c.add_argument('business')
    c.add_argument('--discard-unmatched',action='store_true',help='Drop off-topic input instead of saving it for separate review')
    c.add_argument('--include-unknown-region',action='store_true',
                   help='Keep missing and unknown regions alongside explicit --region filters')
    c.add_argument('--profiles', default=str(ROOT/'profiles.json'))
    for name in ('region','trigger','block','alias-block'):
        c.add_argument('--'+name, action='append', default=[])
    preview = command('preview','Print host configuration, read-only by default. No installation')
    preview.add_argument('host',choices=hosts.HOSTS)
    preview.add_argument('--name',default='local_review')
    report = command('summary','Compare current form outcomes by source and campaign')
    report.add_argument('--group-by',choices=('source','campaign'),default='campaign')
    report.add_argument('--since',default='',help='Creation time inclusive, fallback to intake time')
    report.add_argument('--until',default='',help='Exclusive end')
    report.add_argument('--format',choices=('json','csv'),default='json')
    report.add_argument('--output',type=Path,help='New file in an existing private folder')
    command('info','Show rules and review counts')
    refresh = command('rescore','Preview new industry terms. Take a snapshot before applying')
    replacement = refresh.add_mutually_exclusive_group()
    replacement.add_argument('--profiles')
    for action in ('add','remove'):
        for key in industry.KEYS:
            suffix = 'topic' if key=='topics' else key.replace('_','-')
            refresh.add_argument('--'+action+'-'+suffix,dest=action+'_'+key,action='append',default=[],
                                 metavar='TERM',help=action.title()+' a '+suffix+' term (repeatable)')
    replacement.add_argument('--from-task',help='Copy industry terms only from a task in the same business')
    refresh.add_argument('--apply',metavar='PLAN_ID')
    audit = command('audit','Page through local operation receipts without excerpts or notes')
    audit.add_argument('--after',type=int,default=0)
    audit.add_argument('--limit',type=int,default=100)
    retention = command('retention','Show a policy or preview a shorter ingestion-based retention period')
    retention.add_argument('--days',type=int,help='1–3650 days. Requires --operator before the command')
    retention.add_argument('--apply',metavar='PLAN_ID',help='Activate the reviewed period. Does not delete rows')
    deletion = command('delete-task','Preview permanent local deletion. Requires --operator before the command')
    deletion.add_argument('--apply',metavar='PLAN_ID')
    deletion.add_argument('--confirm-erase',action='store_true')
    deletion.add_argument('--confirm-holds',action='store_true',help='Accept loss of all re-import restrictions')
    purge = command('purge','Preview erasure of local records. Requires --operator before the command')
    scope = purge.add_mutually_exclusive_group(required=True)
    scope.add_argument('--id',type=int,help='One id, including every version of the same form or ticket')
    scope.add_argument('--expired',action='store_true',help='Up to 500 expired records')
    scope.add_argument('--withdrawn',action='store_true',help='Up to 500 records with permission holds')
    purge.add_argument('--apply',metavar='PLAN_ID',help='Bind to an unchanged preview')
    purge.add_argument('--confirm-erase',action='store_true',help='Confirm permanent local record deletion')
    commands.add_parser('tasks',help="List tasks")
    snap = commands.add_parser('snapshot', help='Back up all tasks, evidence and review history locally')
    snap.add_argument('destination', type=Path, help='Existing empty private directory for the copy')
    imp = command('import','Load authorized CSV or JSON. Use - for stdin')
    imp.add_argument('file')
    imp.add_argument('--format', choices=['csv','json'])
    imp.add_argument('--basis',required=True)
    imp.add_argument('--ignore-extra-columns',action='store_true')
    imp.add_argument('--skip-invalid-rows',action='store_true')
    imp.add_argument('--strip-query',action='store_true',
                     help='Drop reviewed tracking or matching ID parameters. Requires dry run and plan')
    approval = imp.add_mutually_exclusive_group()
    approval.add_argument('--dry-run', action='store_true',
                          help='Preview row outcomes in an existing task without storing inputs')
    approval.add_argument('--expect-plan', metavar='PLAN_ID',
                          help='Write only if the input, basis, task and preview still match')
    intake = command('intake', 'Preview permitted forms or support tickets. Write only with --apply PLAN_ID')
    intake.add_argument('--kind',choices=('form','support'),default='form',help='Input schema, default form')
    intake.add_argument('file', help='UTF-8 CSV, TSV or JSON file, or - for stdin')
    intake.add_argument('--source', required=True, help='Local source name, up to 30 characters')
    intake.add_argument('--basis', required=True, help='Permission reference, no personal information')
    intake.add_argument('--format', choices=('csv','tsv','json','xlsx'))
    intake.add_argument('--sheet',help='Exact XLSX worksheet name')
    intake.add_argument('--mapping', help='Optional local JSON mapping of field names to headers')
    intake.add_argument('--not-permission',action='append',default=[],metavar='HEADER',
                        help='Explicitly exclude a possible permission header. Repeat for each non-permission column.')
    intake.add_argument('--keywords',action='store_true',help='Apply topic filters to third-party lead sheets')
    intake.add_argument('--lead-sheet',action='store_true',help='Form only. Detect XLSX or CSV/TSV, headers and encoding')
    intake.add_argument('--utc-offset',help='Lead sheet local time, e.g. --utc-offset=+09:00')
    intake.add_argument('--confirm-batch',action='store_true',
                        help='With --apply only. I verified local review permission for every row without a permission column')
    intake.add_argument('--apply', metavar='PLAN_ID')
    intake.add_argument('--confirm-holds', action='store_true', help='Accept the previewed reference holds')
    intake.add_argument('--confirm-updates', action='store_true',
                        help='Apply previewed ad changes or replace older ticket versions')
    companies = command('business-list','Search local company dossiers')
    companies.add_argument('--query',default='')
    companies.add_argument('--order',choices=('recent','match'),default='recent')
    companies.add_argument('--minimum',type=int)
    companies.add_argument('--eligibility',choices=('eligible','excluded'),default='')
    companies.add_argument('--status',choices=core.STATES,default='')
    company = command('business-show','Read a company dossier and page through its sources')
    company.add_argument('id',type=int)
    for cmd in (companies,company):
        cmd.add_argument('--limit',type=int,default=20)
        cmd.add_argument('--offset',type=int,default=0)
    sheet = command('business-import','Preview a company XLSX, CSV or TSV; apply only with confirmation')
    sheet.add_argument('file')
    sheet.add_argument('--source',required=True)
    sheet.add_argument('--basis',required=True)
    sheet.add_argument('--format',choices=('xlsx','csv','tsv'))
    withdraw = command('business-withdraw','Preview withdrawing a company and all its source evidence')
    withdraw.add_argument('id',type=int)
    target = command('business-target','Show a task target or preview and confirm a replacement from JSON')
    target.add_argument('file',nargs='?')
    target.add_argument('--as-of',help='Scoring date YYYY-MM-DD (defaults to the local date)')
    for cmd in (sheet,withdraw,target):
        cmd.add_argument('--apply',metavar='PLAN_ID')
        cmd.add_argument('--confirm',action='store_true')
    adopt = command('adopt-ads','Preview moving older unmatched leads from an ad-only source to owned ad scoring')
    adopt.add_argument('--source',required=True)
    adopt.add_argument('--apply',metavar='PLAN_ID')
    results = command('return-calls','Preview outcomes edited in a RUNE call sheet')
    results.add_argument('file')
    results.add_argument('--source',required=True)
    results.add_argument('--apply',metavar='PLAN_ID')
    results.add_argument('--set-group',nargs=2,action='append',default=[],metavar=('NUMBER','STATUS'),
                         help='With --apply, assign this preview group a follow status for this import only')
    results.add_argument('--accept-rows',nargs='+',type=int,default=[],help='Explicitly choose sheet values for these conflict rows')
    output = command('writeback','Join an original lead sheet with reviews and create a private XLSX copy')
    output.add_argument('file')
    output.add_argument('--source',required=True)
    output.add_argument('--output',required=True,type=Path)
    output.add_argument('--lang','--language',choices=('zh','en','ko'),default='zh')
    scope = output.add_mutually_exclusive_group()
    scope.add_argument('--waiting-only',action='store_true',help='Only approved leads still waiting for contact')
    scope.add_argument('--all',action='store_true',help='Also include pending and unmatched leads')
    output.add_argument('--include-possible-refusals',action='store_true',
                        help='Include unresolved possible refusals with a warning, without confirming them')
    decision = command('note-decision','Confirm a possible refusal after checking the original sheet')
    decision.add_argument('id',type=int)
    decision.add_argument('decision',choices=('allow','stop'))
    decision.add_argument('--expected',required=True,help='Use note_version from show TASK ID')
    output.add_argument('--sheet')
    output.add_argument('--mapping')
    output.add_argument('--not-permission',action='append',default=[])
    command('intake-log', 'Show the last 100 local intake summaries without excerpts')
    notice_file = command('notice-file', 'Import one cleared, non-personal TED eForms procedure title')
    notice_file.add_argument('file')
    notice_file.add_argument('--language', required=True, help='Exact three-letter eForms language, e.g. ENG')
    rights = notice_file.add_mutually_exclusive_group(required=True)
    rights.add_argument('--synthetic', action='store_true', help='Synthetic zero-ID fixture only')
    rights.add_argument('--permission-ref', help='Attest rights and non-personal review via a short local reference')
    sel = command('select','Read a single permitted browser selection as JSON on stdin')
    sel.add_argument('--basis',required=True)
    command('selection-log','List the last 100 local selection receipts without their text')
    sample = commands.add_parser('browser-demo',help='Rehearse one handoff in memory on bundled HTML')
    sample.add_argument('business',choices=['geo','logistics'],nargs='?',default='geo')
    sample.add_argument('--webkit',action='store_true', help='Render only the pinned fixture in macOS WebKit')
    sample.add_argument('--desk',action='store_true', help='Open the local review queue with one remaining slot to cancel')
    grant = command('browser-start','Authorize one exact page locally. Does not open a browser')
    grant.add_argument('--policy', required=True)
    grant.add_argument('--confirm-permission', action='store_true',
                       help='Confirm scope, nonpersonal review and host permission')
    command('browser-runs','List the last 100 grants for a task without their URLs')
    for action, help_text in [
        ('next','Reserve one check on the already open, permitted page'),
        ('check','Check page identity immediately before reading. JSON on stdin'),
        ('submit','Submit a single receipt or stop signal. JSON on stdin'),
        ('stop','Invalidate this run, including its open ticket'),
        ('status','Inspect a run without issuing a ticket'),
        ('audit','Read the redacted event history'),
        ('fixture','Simulate one handoff against the bundled HTML only'),
    ]:
        command('browser-'+action,help_text).add_argument('run')
    local = command('feed-file','Import one permitted RSS/Atom file locally')
    local.add_argument('name')
    local.add_argument('file')
    local.add_argument('--basis', required=True)
    feed = command('feed','Disabled in this offline build')
    feed.add_argument('name')
    feed.add_argument('--policy', required=True)
    ls = command('list','Filter a page and export JSON on stdout')
    for k in ('region','platform','query','alias','bio','since','until','status','author-ref','work-url'):
        ls.add_argument('--'+k,default='')
    for k, n in [('after-id',0),('limit',20),('offset',0),('minimum',0)]:
        ls.add_argument('--'+k, type=int, default=n)
    ls.add_argument('--source-id',help='Whole original ID, ignoring case and queue status')
    ls.add_argument('--possible-refusal',action='store_const',const='yes',default='',help='Check ambiguous contact language')
    ls.add_argument('--updated',action='store_const',const='yes',default='',help='Changed after human review')
    ls.add_argument('--due',action='store_const',const='yes',default='',help='Due through today, oldest first')
    ls.add_argument('--follow',choices=core.FOLLOW,default='')
    ls.add_argument('--assessment',choices=core.ASSESSMENT_FILTERS,default='')
    ls.add_argument('--order',choices=list(core.SORTS),default='score')
    download = command('export', 'Export all approved summaries matching the filters, in arrival order')
    batches = command('batches','List the latest 20 approval batches for replay')
    batches.add_argument('--before',type=int,help='List older batches before this number')
    batches.add_argument('--platform',choices=('company',),help='List only company approval batches')
    mode = download.add_mutually_exclusive_group()
    mode.add_argument('--new',action='store_true',help='Claim new approvals in review order, without filters')
    mode.add_argument('--batch',type=int,help='Replay a batch, omitting ineligible records')
    download.add_argument('--limit',type=int,help='Page size 1..2000. Continue with --after-id')
    download.add_argument('--include-context',action='store_true')
    download.add_argument('--include-notes',action='store_true',help='Include the approval note locally')
    download.add_argument('--format', choices=('json','csv'),default='json')
    download.add_argument('--output', type=Path, help='New file in an existing private folder. Default: stdout')
    for field in exports.TEXT_FILTERS:
        download.add_argument('--'+field.replace('_','-'), default='')
    for field in exports.NUMBER_FILTERS:
        download.add_argument('--'+field.replace('_','-'), type=int, default=0)
    command('show','Inspect a record including audit history').add_argument('id',type=int)
    outcome = command('follow','Record explicit outcomes for approved records only')
    outcome.add_argument('status',choices=core.FOLLOW)
    outcome.add_argument('ids',nargs='+',type=int)
    outcome.add_argument('--expected',type=int,nargs='+',required=True,
                         help='One shared version or one per ID in the same order')
    outcome.add_argument('--next-contact',help='Local YYYY-MM-DD, empty string to clear')
    notes = outcome.add_mutually_exclusive_group()
    notes.add_argument('--note',help='Replace each note without contact data. Omit to keep existing notes')
    notes.add_argument('--clear-note',action='store_true',help='Erase each selected follow-up note')
    rev = command('review','Review records atomically. This never contacts anyone')
    rev.add_argument('status',choices=core.STATES)
    rev.add_argument('ids',nargs='+',type=int)
    rev.add_argument('--expected',default='pending',choices=core.REVIEW_FROM)
    rev.add_argument('--note',default='')
    for mode in ('mcp','desk','preview'):
        s = preview if mode=='preview' else command(mode, 'Start '+mode+' read-only by default. Omit TASK for MCP workspace mode')
        s.add_argument('--selection-basis',default='', help='Enable permitted selections for this session')
        s.add_argument('--allow-review',action='store_true')
        s.add_argument('--allow-export',action='store_true',
                       help='Allow filtered approved summaries, without server-side file paths')
        if mode in ('mcp','preview'):
            s.add_argument('--allow-follow',action='store_true',help='Record only user-specified follow-up outcomes')
            s.add_argument('--allow-assess',action='store_true',help='Save unverified host agent suggestions only')
            s.add_argument('--allow-create',action='store_true',help='Workspace only. Enable profile trials and empty task creation')
            s.add_argument('--import-basis',default='',help='Workspace only. Enable two-step inline imports on this operator basis')
            s.add_argument('--allow-export-context',action='store_true',help='Permit include_context with --allow-export')
        if mode == 'mcp':
            s.add_argument('--discard-unmatched',action='store_true',help='Only for --ephemeral. Drop keyword misses')
            s.add_argument('--ephemeral',choices=('geo','logistics'),
                           help='Start one empty in-memory task. Ignore --state. Discard on exit')
            s.add_argument('--browser-run',help='Expose only a single authorized browser handoff')
        elif mode=='desk':
            s.add_argument('--allow-delete',action='store_true',help='Enable confirmed task deletion')
            s.add_argument('--allow-company',action='store_true',help='Open confirmed local company prospecting')
            s.add_argument('--intake-kind',choices=('form','support'),help='Schema for this session, default form')
            s.add_argument('--intake-source',help='Enable confirmed intake for one local source name')
            s.add_argument('--intake-basis',help='Operator permission for that source, no personal information')
            s.add_argument('--allow-browser-stop',action='store_true',
                           help='Allow stopping an existing local browser grant, never creating one')
    source = commands.add_parser('sources',help='Show free project access, offline contracts and unavailable live adapters')
    source.add_argument('platform', nargs='?')
    source.add_argument('--capability')
    lab = commands.add_parser('rehearse', allow_abbrev=False,
                              help='Check fixed channel fixtures and rehearse inbound review in memory')
    lab.add_argument('platform', nargs='?', default='all')
    lab.add_argument('--capability')
    lab.add_argument('--business',choices=('both','geo','logistics'),default='both')
    contract = commands.add_parser('contract',help='Replay synthetic protocol fixtures without storage or network')
    contract.add_argument('platform', nargs='?', default='all')
    contract.add_argument('--capability')
    mode = contract.add_mutually_exclusive_group()
    mode.add_argument('--trace', action='store_true',
                      help='Print fixed unsigned requests or event names for the bundled fixture only')
    mode.add_argument('--example', action='store_true', help='Print one bundled input fixture')
    mode.add_argument('--synthetic-json', metavar='FILE', help='Validate a synthetic fixture. Use - for stdin')
    check = commands.add_parser('check',help='Fail closed for unsupported platform operations')
    check.add_argument('platform')
    check.add_argument('capability')
    return p


def execute(db, args):
    op = args.action
    if op == 'tasks':
        return [r[0] for r in db.execute("SELECT name FROM tasks ORDER BY name")]
    t = args.task
    if op == 'create':
        profiles = core.decode(read(args.profiles))
        cfg = core.task_config(profiles, args.business, args.region, args.trigger, args.block, args.alias_block,
                               include_unknown_region=args.include_unknown_region,discard_unmatched=args.discard_unmatched)
        return core.create(db, t, cfg)
    if op == 'audit':
        return ledger.events(db,t,after=args.after,limit=args.limit)
    if op == 'retention':
        if args.days is None:
            core.require(args.apply is None,'days_required')
            return lifecycle.policy(db,t)
        return lifecycle.retention(db,t,days=args.days,expected=args.apply)
    if op == 'delete-task':
        return lifecycle.delete_task(db,t,expected=args.apply,confirm=args.confirm_erase,confirm_holds=args.confirm_holds)
    if op == 'purge':
        mode = 'id' if args.id is not None else 'expired' if args.expired else 'withdrawn'
        return lifecycle.purge(db,t,mode,ident=args.id,expected=args.apply,confirm=args.confirm_erase)
    if op == 'summary':
        report = performance.summary(db,t,group_by=args.group_by,since=args.since,until=args.until)
        data = performance.csv_bytes(report) if args.format=='csv' else exports.json_bytes(report)
        if args.output is None:
            sys.stdout.buffer.write(data)
            return
        storage.save_export(args.output,args.format,data)
        return dict(groups=report['groups'],total=report['total'])
    if op == 'info':
        return rescore.info(db,t)
    if op == 'rescore':
        edits = {}
        for key in industry.KEYS:
            add,remove = getattr(args,'add_'+key),getattr(args,'remove_'+key)
            if add or remove:
                edits[key] = add,remove
        core.require(not edits or (args.from_task is None and args.profiles is None),'conflicting_edits')
        profiles = core.decode(read(args.profiles if args.profiles is not None else ROOT/'profiles.json'))
        return rescore.run(db,t,profiles,args.apply,from_task=args.from_task,edits=edits)
    if op == 'import':
        fmt = args.format or ('csv' if args.file.lower().endswith('.csv') else 'json')
        items = core.parse(read(args.file), fmt,ignore_extra_columns=args.ignore_extra_columns)
        return core.checked_import(db,t,items,fmt,args.basis,args.expect_plan,strip_query=args.strip_query,
                                   ignore_extra_columns=args.ignore_extra_columns,
                                   skip_invalid_rows=args.skip_invalid_rows,
                                   direct=not args.dry_run and args.expect_plan is None)
    if op.startswith('business-'):
        import business
        if op=='business-list':
            return business.list_companies(db,t,query=args.query,status=args.status,limit=args.limit,offset=args.offset,
                                           order=args.order,minimum=args.minimum,eligibility=args.eligibility)
        if op=='business-show':
            return business.show(db,t,args.id,limit=args.limit,offset=args.offset)
        if op=='business-target':
            import business_target
            if args.file is None:
                core.require(args.apply is None and args.as_of is None and not args.confirm,'preview_required')
                return dict(task=t,target=business_target.show(db,t))
            return business_target.change(db,t,core.decode(read(args.file)),as_of=args.as_of,
                                          expected=args.apply,confirm=args.confirm)
        if op=='business-withdraw':
            return business.withdraw(db,t,args.id,expected=args.apply,confirm=args.confirm)
        import sheets
        fmt = args.format or Path(args.file).suffix.lower().lstrip('.')
        return business.process(db,t,args.source,args.basis,read_bytes(args.file,sheets.LIMIT),fmt,
                                expected=args.apply,confirm=args.confirm)
    if op=='adopt-ads':
        import leads
        return leads.adopt(db,t,args.source,args.apply)
    if op=='note-decision':
        import calls
        core.require(core.in_range('id',args.id),'invalid_id')
        return calls.decide(db,t,args.id,args.expected,args.decision)
    if op=='return-calls':
        import outcomes
        batch = outcomes.Batch(db,t,args.source,read_bytes(args.file,outcomes.sheets.LIMIT))
        choices = {}
        for number,status in args.set_group:
            core.require(number.isascii() and number.isdigit() and len(number)<=5
                         and int(number) not in choices and status in core.FOLLOW,'invalid_group')
            choices[int(number)] = status
        return batch.run(db,t,args.source,expected=args.apply,accept=args.accept_rows,choices=choices)
    if op=='writeback':
        import writeback
        return writeback.run(db,t,args.source,read_bytes(args.file,writeback.sheets.LIMIT),args.output,all_rows=args.all,
                             waiting_only=args.waiting_only,include_possible=args.include_possible_refusals,lang=args.lang,
                             suffix=Path(args.file).suffix,sheet_name=args.sheet,
                             mapping=core.decode(read(args.mapping)) if args.mapping else None,
                             not_permission=args.not_permission)
    if op in ('intake','intake-log'):
        import intake
        if op == 'intake-log':
            return intake.log(db,t)
        fmt = args.format or Path(args.file).suffix.lower().lstrip('.')
        mapping = None
        if args.mapping is not None:
            core.require(args.mapping != '-', 'invalid_mapping')
            mapping = core.decode(read(args.mapping))
            core.require(isinstance(mapping,dict), 'invalid_mapping')
        if args.lead_sheet:
            import leads
            core.require(args.kind=='form','form_only')
            core.require(Path(args.file).suffix.lower() not in ('.html','.htm'),'save_csv_utf8')
            batch = leads.Batch(read_bytes(args.file,leads.sheets.LIMIT),args.format,mapping,db=db,offset=args.utc_offset,
                                not_permission=args.not_permission,owned=not args.keywords,
                                suffix=Path(args.file).suffix,sheet_name=args.sheet)
            return batch.run(db,t,args.source,args.basis,expected=args.apply,
                             confirm_batch=args.confirm_batch,confirm_holds=args.confirm_holds,
                             confirm_updates=args.confirm_updates)
        core.require(not args.sheet and not args.keywords and args.utc_offset is None and not args.confirm_batch and not args.not_permission,'lead_sheet_required')
        if args.kind=='support':
            import support
            batch = support.Batch(read(args.file),fmt,mapping)
            return batch.run(db,t,args.source,args.basis,expected=args.apply,
                             confirm_holds=args.confirm_holds,confirm_updates=args.confirm_updates)
        core.require(not args.confirm_updates,'support_only')
        return intake.process(db,t,args.source,args.basis,read(args.file),fmt,mapping,
                              expected=args.apply,confirm_holds=args.confirm_holds)
    if op == 'notice-file':
        return eforms.receive(db, t, read(args.file).encode('utf-8'), args.language,
                              args.synthetic, args.permission_ref)
    if op == 'select':
        return selection.receive(db, t, core.decode(read('-')), args.basis)
    if op == 'selection-log':
        return selection.log(db, t)
    if op == 'browser-start':
        core.require(args.confirm_permission, 'permission_required')
        return handoff.start(db, t, core.decode(read(args.policy)), args.confirm_permission)
    if op == 'browser-runs':
        return handoff.recent(db, t)
    if op == 'browser-fixture':
        return browser_demo.fixture(db, t, args.run)
    if op.startswith('browser-'):
        action = op[8:]
        data = None
        if action in ('submit', 'check'):
            try:
                data = core.decode(read('-'))
            except (OSError, ValueError):
                pass  # Missing or malformed receipts must invalidate the run.
        return handoff.operate(db, t, args.run, action, data)
    if op == 'feed-file':
        items = feeds.parse_feed(read(args.file).encode('utf-8'),core.tag(args.name))
        core.config(db,t)
        core.clean(args.basis,240)
        if not items:
            return dict(received=0,added=0,duplicates=0,filtered={},task=t)
        return core.ingest(db,t,items,'local-feed:'+args.name,args.basis)
    if op == 'feed':
        core.require(feeds.NETWORK_ENABLED,'offline_build')
        core.config(db,t)
        spec = feeds.authorize(core.decode(read(args.policy)),args.name,t)
        feeds.reserve(db,spec)
        items = feeds.download(spec,args.name)
        if not items:
            return dict(received=0,added=0,duplicates=0,filtered={},task=t)
        return core.ingest(db,t,items,'feed:'+spec['url'],spec['basis'])
    if op == 'batches':
        return dict(task=t,items=exports.batches(db,t,before=args.before,company=args.platform=='company'))
    if op == 'export':
        filters = {key:getattr(args,key) for key in exports.FILTERS}
        if args.new or args.batch is not None:
            company = filters.get('platform')=='company'
            if company:
                filters.pop('platform')
            core.require(not any(filters.values()) and not args.include_context and not args.include_notes
                         and (args.new or args.limit is None),'invalid_filter')
            report = (exports.new_batch(db,t,limit=args.limit,company=company) if args.new else
                      exports.replay(db,t,args.batch,company=company))
            if report is None:
                return dict(task=t,total=0,message='没有新通过的线索')
        else:
            report = exports.approved(db,t,filters,limit=args.limit,
                                      include_context=args.include_context,include_notes=args.include_notes)
        data = exports.serialize(report, args.format)
        if args.output is None:
            sys.stdout.buffer.write(data)
            if (args.limit is not None or 'batch' in report) and args.format=='csv':
                print(core.dumps(exports.receipt(report,args.format,data)),file=sys.stderr)
            return
        try:
            storage.save_export(args.output, args.format, data)
        except (OSError,core.Problem) as exc:
            if 'batch' not in report:
                raise
            code = str(exc) if isinstance(exc,core.Problem) else portable.failure(exc)
            raise core.Problem(code,batch=report['batch'],remaining=report['remaining'],
                               retry='export TASK --batch '+str(report['batch'])) from None
        return exports.receipt(report, args.format, data)
    if op == 'show':
        import calls
        with core.read_snapshot(db):
            item = core.get(db,t,args.id)
            if item.get('possible_refusal'):
                item['note_version'] = calls.note_version(db,t,args.id)
            return item
    if op == 'list':
        return core.search(db,t,**{k:v for k,v in vars(args).items() if k not in ('state','action','task','operator')})
    if op == 'follow':
        versions = args.expected if len(args.expected)>1 else args.expected*len(args.ids)
        core.require(len(versions)==len(args.ids),'invalid_version')
        note = dict(note='') if args.clear_note else dict(note=args.note) if args.note else {}
        if args.next_contact is not None:
            note['next_contact'] = args.next_contact
        return follow.save(db,t,[dict(id=i,status=args.status,expected=v,**note)
                                 for i,v in zip(args.ids,versions)])
    if op == 'review':
        return core.review(db,t,args.ids,args.status,args.note,args.expected)
    if args.selection_basis:
        core.clean(args.selection_basis,240)
    if op == 'mcp':
        return mcp.Server(db,t,args.selection_basis,args.allow_review,args.browser_run,
                          allow_follow=args.allow_follow,allow_assess=args.allow_assess,allow_export=args.allow_export,
                          allow_export_context=args.allow_export_context).serve()
    if op == 'desk':
        intake_session = None
        if any(x is not None for x in (args.intake_source,args.intake_basis,args.intake_kind)):
            from intake_desk import Session
            core.require(args.intake_source and args.intake_basis,'intake_scope_required')
            intake_session = Session(db,t,args.intake_source,args.intake_basis,kind=args.intake_kind or 'form')
        return desk.serve(db,t,args.selection_basis,args.allow_review,
                          allow_stop=args.allow_browser_stop,allow_export=args.allow_export,
                          intake=intake_session,allow_delete=args.allow_delete,company=args.allow_company,company_first=args.allow_company)


def task_connection(args):
    """Only create may bootstrap a store. Default agent and desk sessions are read-only."""
    if args.action == 'create':
        return core.database(storage.database_path(args.state))
    readonly = args.action in ('summary', 'info', 'tasks', 'list', 'show', 'selection-log', 'export', 'audit')
    if args.action in ('export','batches'):
        readonly = not getattr(args,'new',False)
    if args.action == 'import':
        readonly = args.dry_run
    if args.action in ('delete-task','purge','retention','rescore','adopt-ads','return-calls'):
        readonly = args.apply is None
    if args.action in ('business-list','business-show'):
        readonly = True
    if args.action in ('business-import','business-withdraw','business-target'):
        readonly = args.apply is None
    if args.action in ('intake','intake-log'):
        readonly = args.action == 'intake-log' or args.apply is None
    if args.action in ('desk', 'mcp'):
        readonly = not (args.selection_basis or args.allow_review
                        or getattr(args, 'allow_assess', False) or getattr(args, 'allow_follow', False)
                        or getattr(args, 'browser_run', None) is not None
                        or getattr(args, 'allow_company', False) or getattr(args, 'allow_delete', False) or getattr(args, 'allow_browser_stop', False)
                        or getattr(args, 'intake_source', None))
    # Grant operations can expire or revoke tickets, even during a status check.
    return storage.open_existing(args.state, readonly=readonly)


def profile_command(args):
    from contextlib import closing
    task = core.tag(args.task)
    options = {k:v for k,v in vars(args).items()
               if k in (*industry.KEYS,'business','discard_unmatched','use_common') and v is not None}
    source = None
    if args.from_task is not None:
        with closing(storage.open_existing(args.state,readonly=True)) as db:
            source = core.config(db,args.from_task)
    profiles = core.decode(read(ROOT/'profiles.json'))
    additions = {k:(v,[]) for k,v in options.items() if k in industry.KEYS}
    if args.business in ('geo','logistics') and additions and source is None and args.use_common is None:
        base = core.task_config(profiles,args.business)
        cfg = industry.edit(profiles,base,additions)
        if args.discard_unmatched:
            cfg.pop('keep_unmatched',None)
        removed = {}
    else:
        cfg,removed = industry.prepare(profiles,options,source)
    if args.apply is None:
        return industry.preview(cfg,args.sample,removed)
    core.require(args.apply==core.digest(cfg),'plan_changed')
    if args.sample:
        industry.preview(cfg,args.sample,removed)
    with closing(core.database(storage.database_path(args.state))) as db:
        ledger.bind(db,args.operator,'cli')
        return core.create(db,task,cfg)


def ask_industry():
    aliases = dict.fromkeys(('物流','国际物流','국제 물류','물류','logistics','shipping','freight'),'logistics')
    aliases.update(dict.fromkeys(('geo','生成式引擎优化','ai 搜索','ai搜索','ai search','ai 검색','ai검색','생성형 엔진 최적화'),'geo'))
    aliases.update(dict.fromkeys(('other','custom','其他行业','其他','自定义','기타','기타 업종'),'other'))
    while True:
        print('Industry / 行业 / 업종 (geo, logistics, other / 其他行业 / 기타) > ',file=sys.stderr,end='',flush=True)
        raw = sys.stdin.readline()
        core.require(raw,'missing_business')
        business = aliases.get(core.norm(raw))
        if business:
            return business
        print('没有内置这个行业。输入“其他行业”可以自己填词。\n'
              'No built-in match. Enter other to supply your own terms.\n'
              '내장 업종에 없습니다. 기타를 입력하면 키워드를 직접 지정할 수 있습니다.',file=sys.stderr)


def lead_desk(args):
    from contextlib import closing
    import intake
    from intake_desk import Session
    folder = args.state or permissions.user_state()
    import workbench
    daily = args.action=='workbench'
    companies = daily and args.companies
    def session_for(db,name):
        if companies:
            workbench.remember_companies(db,name)
            return None
        session = Session(db,name,args.source,args.basis,lead_sheet=True)
        return workbench.attach(session) if daily else session
    launch = ('manual' if args.manual else 'auto') if daily else None
    task = core.tag(args.task)
    if not companies:
        intake.source_name(args.source)
    try:
        with closing(storage.open_existing(folder,readonly=True)) as db:
            existing = core.SessionTask(db,task)
    except core.Problem as error:
        if str(error) not in ('missing_database','unknown_task'):
            raise
        existing = None
    prompts = {}
    if not existing and not args.business:
        prompts['business'] = None
    if not companies and not args.basis:
        prompts['basis'] = 'Permission reference / 许可依据 / 허가 근거 (no personal data)'
    missing = ['--'+key for key in prompts]
    if missing and not portable.console(sys.stdin):
        command = ['python3','-I','-S','-B',str(ROOT/'run.py'),'--state',str(folder),'leads',task]
        if not existing:
            command.extend(['--business',args.business or 'geo'])
        command.extend(['--basis','YOUR_PERMISSION_REFERENCE','--source',args.source])
        raise core.Problem('missing_options',missing=missing,
                           hint='Replace example industry and permission reference: '+portable.command(command))
    for key,prompt in prompts.items():
        if key=='business':
            args.business = ask_industry()
            continue
        print(prompt+' > ',file=sys.stderr,end='',flush=True)
        value = sys.stdin.readline().strip()
        core.require(value,'missing_'+key)
        setattr(args,key,value)
    if not companies:
        selection.excerpt(args.basis,240)
    if not existing and args.business=='other':
        def create(cfg):
            db = core.database(storage.database_path(folder))
            try:
                ledger.bind(db,args.operator,'desk')
                new = core.create(db,task,cfg,pin=True)['task']
                session = session_for(db,new)
                return db,new,session
            except BaseException:
                db.close()
                raise
        return desk.setup_industry(task,core.decode(read(ROOT/'profiles.json')),create,allow_delete=args.allow_delete,launch=launch,company=daily)
    if existing:
        connection = storage.open_existing(folder,readonly=False)
    else:
        cfg = core.task_config(core.decode(read(ROOT/'profiles.json')),args.business)
        connection = core.database(storage.database_path(folder))
    with closing(connection) as db:
        ledger.bind(db,args.operator,'desk')
        if existing:
            cfg = core.config(db,existing)
            core.require(not args.business or args.business==cfg['business'],'business_mismatch')
        else:
            existing = core.create(db,task,cfg,pin=True)['task']
        session = session_for(db,existing)
        return desk.serve(db,existing,'',True,allow_export=True,intake=session,allow_delete=args.allow_delete,
                          launch=launch,company=daily,company_first=companies)


def main():
    os.umask(0o077)
    args = parser().parse_args()
    ledger.operator(args.operator)
    if args.action in ('grant','plugin'):
        core.require(args.state in (None,'user'), 'user_state_required')
        folder = permissions.user_state()
        if args.action == 'grant':
            return permissions.configure(folder,args)
        core.require(args.operator is None, 'use_grant_set')
        options = permissions.plugin_options(folder)
        operator = options.pop('operator', None)
        profiles = core.decode(read(ROOT/'profiles.json')) if options['allow_create'] else None
        session = mcp.PluginWorkspace(folder,operator,profiles,**options)
        try:
            return session.serve()
        finally:
            session.close()
    if args.action=='workbench':
        import workbench
        core.require(args.state in (None,'user'),'user_state_required')
        return workbench.launch(args,lead_desk,ask_industry)
    stateless = args.action in ('doctor','host-check','demo','intake-demo','browser-demo','license',
                               'sources','check','contract','rehearse') or getattr(args,'ephemeral',False)
    if args.state is None and (args.action=='leads' or portable.WINDOWS and not stateless):
        args.state = 'user'
    args.state = permissions.user_state() if args.state == 'user' else args.state or ROOT/'.state'
    if args.action=='profile':
        return profile_command(args)
    if args.action=='leads':
        return lead_desk(args)
    if args.action in ('mcp','preview'):
        core.require(args.task is None or not (args.allow_create or args.import_basis),'workspace_only')
        if args.import_basis:
            selection.excerpt(args.import_basis,240)
            core.require(not args.import_basis.startswith('-'),'invalid_import_basis')
        if args.task is None and args.selection_basis:
            selection.excerpt(args.selection_basis,240)
    if args.action=='mcp' and args.discard_unmatched:
        core.require(args.ephemeral,'ephemeral_required')
    if args.action=='mcp' and args.task is None:
        core.require(not args.ephemeral and args.browser_run is None,'task_required')
        profiles = core.decode(read(ROOT/'profiles.json')) if args.allow_create else None
        session = mcp.Workspace(args.state,args.operator,profiles,allow_create=args.allow_create,
                                import_basis=args.import_basis,selection_basis=args.selection_basis,
                                allow_follow=args.allow_follow,allow_assess=args.allow_assess,allow_review=args.allow_review,allow_export=args.allow_export,
                                allow_export_context=args.allow_export_context)
        try:
            return session.serve()
        finally:
            session.close()
    if args.action=='mcp' and args.ephemeral:
        core.require(args.browser_run is None,'ephemeral_grant_conflict')
        db = core.database(':memory:')
        try:
            ledger.bind(db,args.operator,'mcp')
            profiles = core.decode(read(ROOT/'profiles.json'))
            core.create(db,args.task,core.task_config(profiles,args.ephemeral,discard_unmatched=args.discard_unmatched))
            return execute(db,args)
        finally:
            db.close()
    if args.action == 'doctor':
        import doctor
        return doctor.check(args.host)
    if args.action == 'host-check':
        if args.preview:
            hosts.print_preview(args.preview, hosts.fixture_preview(args.preview))
            return
        import hostcheck
        if args.verify_pair:
            return hostcheck.inspect_pair(sys.stdin.buffer.read(4097))
        return hostcheck.check(args.pair)
    if args.action == 'license':
        sys.stdout.buffer.write(notice.terms().encode("utf-8"))
        return
    if args.action == 'browser-demo':
        return browser_demo.demo(args.business, args.webkit, args.desk)
    if args.action == 'intake-demo':
        from intake_desk import Session
        db = core.database(':memory:')
        try:
            ledger.bind(db,args.operator,'desk')
            task = ('cases-' if args.kind=='support' else 'forms-')+args.business
            core.create(db,task,core.task_config(core.decode(read(ROOT/'profiles.json')),args.business,discard_unmatched=True))
            intake_session = Session(db,task,'web','synthetic',synthetic=True,kind=args.kind)
            return desk.serve(db,task,'',True,allow_export=True,intake=intake_session)
        finally:
            db.close()
    if args.action == 'demo':
        core.require(not args.guided or args.channel is None and args.capability is None,
                     'guided_sample_only')
        db = core.database(':memory:')
        try:
            ledger.bind(db,args.operator,'desk')
            t = 'demo-'+args.business
            core.create(db,t,core.task_config(core.decode(read(ROOT/'profiles.json')),args.business,discard_unmatched=True))
            if not args.channel:
                core.require(args.capability is None, 'missing_platform')
                rows = core.parse(read(ROOT/'examples/demo.json'),'json')
            else:
                if args.channel == 'all':
                    core.require(args.capability is None, 'choose_one_platform')
                    active = [adapters.lookup(name) for name in adapters.DEMO_NAMES]
                else:
                    active = [adapters.lookup(args.channel, args.capability)]
                rows = [r for a in active for r in adapters.demo_rows(a.platform, a.capability)]
            if args.guided:
                return desk.serve(db,t,'',True,allow_export=True,guided=rows,
                                  launch='auto' if args.open_browser else None)
            counts = core.ingest(db,t,rows,'fixture','synthetic')
            if args.channel:
                selected = {(a.platform, a.capability) for a in active}
                counts['channels'] = [dict(item, active=(item['platform'], item['capability']) in selected)
                                      for item in adapters.reports()]
            return desk.serve(db,t,'仅限合成示例',True,counts,allow_export=True,
                              launch='auto' if args.open_browser else None)
        finally:
            db.close()
    if args.action == 'feed':
        raise core.Problem('offline_build')
    if args.action == 'preview':
        options = []
        if args.allow_follow:
            options.append('--allow-follow')
        if args.allow_assess:
            options.append('--allow-assess')
        if args.allow_review:
            options.append('--allow-review')
        if args.allow_export:
            options.append('--allow-export')
        if args.allow_export_context:
            core.require(args.allow_export,'allow_export_required')
            options.append('--allow-export-context')
        if args.selection_basis:
            selection.excerpt(args.selection_basis,240)
            core.require(not args.selection_basis.startswith('-'),'invalid_selection_basis')
            options.extend(['--selection-basis',args.selection_basis])
        if args.allow_create:
            options.append('--allow-create')
        if args.import_basis:
            options.extend(['--import-basis',args.import_basis])
        try:
            db = storage.open_existing(args.state,readonly=True)
        except core.Problem as exc:
            if args.task is not None or str(exc)!='missing_database':
                raise
        else:
            try:
                if args.task is not None:
                    core.details(db,args.task)
                if args.allow_follow or args.allow_assess or args.allow_review or args.selection_basis or args.allow_create or args.import_basis:
                    storage.require_writable(Path(db.path))
            finally:
                db.close()
        fragment = hosts.preview(args.host,args.task,args.state,name=args.name,options=options)
        if options:
            print('RUNE: extra permissions enabled: '+' '.join(x for x in options if x.startswith('--')),file=sys.stderr)
        hosts.print_preview(args.host,fragment)
        return
    if args.action == 'sources':
        return ports.sources(args.platform, args.capability)
    if args.action == 'rehearse':
        import rehearsal
        return rehearsal.rehearse(args.platform, args.capability, args.business)
    if args.action == 'contract':
        if args.platform == 'all':
            core.require(not args.example and not args.trace and args.synthetic_json is None
                         and args.capability is None, 'choose_one_platform')
            return adapters.reports()
        spec = adapters.lookup(args.platform, args.capability)
        if args.trace:
            return adapters.builtin_trace(args.platform, args.capability)
        if args.example:
            return adapters.example(spec)
        fixture = None
        if args.synthetic_json is not None:
            fixture = core.decode(read(args.synthetic_json))
            core.require(isinstance(fixture, dict), 'unexpected_envelope')
        return adapters.report(args.platform, args.capability, fixture)
    if args.action == 'check':
        return ports.platform_status(args.platform,args.capability)
    if args.action == 'snapshot':
        return storage.snapshot(args.state, args.destination)
    db = task_connection(args)
    try:
        ledger.bind(db,args.operator,args.action if args.action in ('desk','mcp') else 'cli')
        return execute(db,args)
    finally:
        db.close()


if __name__=='__main__':
    import portable
    portable.stdio()
    try:
        result = main()
        if isinstance(result, dict) and result.get('error'):
            print(core.dumps(result), file=sys.stderr)
            sys.exit(2)
        if result is not None:
            print(core.dumps(result))
    except KeyboardInterrupt:
        sys.exit(130)
    except (ValueError,OSError,sqlite3.Error,csv.Error,TypeError,OverflowError) as err:
        print(core.dumps(core.error_detail(err if isinstance(err,core.Problem) else portable.failure(err))),file=sys.stderr)
        sys.exit(2)
