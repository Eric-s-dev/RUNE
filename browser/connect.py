"""Operator-only read preview. --run requires a second, interactive confirmation."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import re
import secrets
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'browser'),str(ROOT/'app')]
import core
from core import require
import credentials
import ledger
import lifecycle
import owned_comments as ig
import platform_read
import public_guard
import provider_errors
import storage

AUTH=('save','status','delete')
GUARD=Path.home()/'.rune-reads' if os.name!='nt' else None
SAFE=public_guard.PLATFORM_END | {
    'unexpected_fields','keychain_disabled',
    'invalid_arguments','tty_required','macos_required','keychain_failed','invalid_credential',
    'isolated_posix_python_required','missing_database','unknown_task','private_state_required',
    'set_retention_first','invalid_media','invalid_video','invalid_guard','busy','cooldown',
    'guard_full','already_attempted','interrupted_read','network_policy_required',
    'permission_denied','authorization_required','application_disabled','upstream_error',
    'owner_mismatch','missing_owner_or_fields','media_not_owned_or_out_of_window',
    'invalid_account','unsafe_response','plan_changed','invalid_pagination','request_limit',
    'not_public','unexpected_comment_fields','invalid_json','invalid_framing','invalid_time'}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # In particular, never repeat an unknown flag or positional argument.
        raise core.Problem('invalid_arguments')


def options(argv):
    parser=Parser(description=__doc__,allow_abbrev=False)
    parser.add_argument('platform',choices=tuple(platform_read.HOSTS))
    parser.add_argument('action',choices=AUTH+('media','comments','check','retention'))
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--keychain',action='store_true')
    parser.add_argument('--media',help='Opaque selection from the media list')
    parser.add_argument('--task')
    parser.add_argument('--video',help='One public video ID')
    args=parser.parse_args(argv)
    if args.platform=='instagram':
        require(not args.keychain and args.action!='save','keychain_disabled')
    if args.action in AUTH:
        require(not args.run and not args.keychain,'invalid_arguments')
    elif args.action=='retention':
        require(args.platform=='instagram' and not args.keychain and args.media is None,'invalid_arguments')
    elif args.platform=='instagram':
        require(args.action in ('media','comments'),'invalid_arguments')
    else:
        require(args.action=='check','invalid_arguments')
    if args.action=='retention':
        core.tag(args.task)
    elif args.action=='comments':
        require(args.media and re.fullmatch('[0-9a-f]{64}',args.media),'invalid_media')
        core.tag(args.task)
    else:
        require(args.task is None and args.media is None,'invalid_arguments')
    if args.action=='check':
        require(args.video and re.fullmatch('[-_A-Za-z0-9]{11}',args.video),'invalid_video')
    else:
        require(args.video is None,'invalid_arguments')
    return args


def preview(args):
    plan=dict(platform=args.platform,action=args.action,host=platform_read.HOSTS[args.platform],
              method='GET',keychain=args.keychain,network=False,max_requests=1)
    if args.platform=='instagram':
        plan.update(version=ig.VERSION,account='me?fields=user_id',media_fields=ig.MEDIA_FIELDS,
                    max_requests=1+ig.PAGES,page_size=ig.PAGE_SIZE)
        if args.action=='comments':
            with closing(storage.open_existing(ROOT/'.state',readonly=True)) as db:
                days=ig.retention(db,args.task)
            plan.update(task=args.task,media=args.media,retention_days=days,
                        comment_fields=ig.COMMENT_FIELDS,purpose=ig.BASIS,
                        max_requests=1+2*ig.PAGES)
    else:
        plan.update(video=args.video,operation='videos.list',fields='items(status/privacyStatus)')
    return dict(plan,scope_digest=core.digest(['rune-read-v1',secrets.token_hex(16),plan]))


def confirm(plan):
    print(core.dumps(plan),flush=True)
    return input('Paste plan_id to import for interaction review only, or Enter to cancel: ')==plan['plan_id']


def execute(args, plan):
    report=dict(scope_digest=plan['scope_digest'],status='started')
    def prepare():
        secret=credentials.obtain(args.platform,args.keychain)
        return platform_read.reader(args.platform,secret,plan['max_requests'])

    import portable
    portable.mkdir(GUARD)
    with public_guard.journal(GUARD,'local',report,args.platform,prepare=prepare) as get:
        try:
            if args.platform=='instagram':
                result=ig.read(get,args.media)
            else:
                payload=get('/youtube/v3/videos',part='status',id=args.video,fields=plan['fields'])
                require(payload=={'items':[{'status':{'privacyStatus':'public'}}]},'not_public')
                result=dict(youtube='public_video_check_passed')
            report['status']='verified'
        except core.Problem as error:
            code=str(error)
            report['status']=code if code in public_guard.PLATFORM_END else 'validation_failed'
            raise
    print(core.dumps(dict(next_allowed_at=report['next_allowed_at'])),file=sys.stderr)
    return result


def main(argv):
    os.umask(0o077)
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and os.name in ('nt','posix'),
            'isolated_posix_python_required')
    args=options(argv)
    if GUARD is None and (args.action in AUTH or args.run and args.action!='retention'):
        raise core.Problem('macos_required')
    if args.platform=='youtube':
        print('RUNE uses YouTube API Services. Use binds you to https://www.youtube.com/t/terms\n'
              'Privacy policy: docs/connect-youtube.en.md | https://policies.google.com/privacy\n'
              'Google receives the video ID, project key, headers and IP. No OAuth, ads, '
              'cookies or API responses stored. Local audit stores operator, time, scope digest and '
              'outcome. Optional keychain storage until delete.',file=sys.stderr)
        if args.run or args.action=='save':
            credentials.terminal()
            require(input('Accept the privacy policy and terms? Type YES: ')=='YES','access_denied')
    if args.action in AUTH:
        return credentials.keychain(args.platform,args.action)
    if args.action=='retention':
        with closing(storage.open_existing(ROOT/'.state',readonly=not args.run)) as db:
            ledger.bind(db,'local','cli')
            policy=lifecycle.retention(db,args.task,days=30)
            if not args.run:
                return policy
            credentials.terminal()
            print(core.dumps(policy),flush=True)
            if input('Paste plan_id for 30-day retention or Enter to cancel: ')!=policy['plan_id']:
                return dict(cancelled=True)
            return lifecycle.retention(db,args.task,days=30,expected=policy['plan_id'])
    plan=preview(args)
    if not args.run:
        return plan
    credentials.terminal()
    print(core.dumps(plan),flush=True)
    if input('Confirm permission for this read and purpose. Paste scope_digest or Enter to cancel: ')!=plan['scope_digest']:
        return dict(cancelled=True,network=False)
    result=execute(args,plan)
    if args.action!='comments':
        return result
    with closing(storage.open_existing(ROOT/'.state',readonly=False)) as db:
        ledger.bind(db,'local','cli')
        return ig.review(db,args.task,result,confirm)


def cli(argv):
    try:
        print(core.dumps(main(argv)))
        return 0
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        code=str(exc) if isinstance(exc,core.Problem) and str(exc) in SAFE else 'local_error'
        receipt=dict(error=code)
        if code=='macos_required':
            receipt['hint']='Account connections and Keychain access require macOS.'
        if isinstance(exc,ig.ShapeError):
            receipt['diagnostic']=exc.diagnostic
        if isinstance(exc,provider_errors.Failure):
            receipt.update(exc.details)
        if isinstance(exc,core.Problem) and hasattr(exc,'next_allowed_at'):
            receipt['next_allowed_at']=exc.next_allowed_at
        print(core.dumps(receipt),file=sys.stderr)
        return 2


if __name__=='__main__':
    import portable
    portable.stdio()
    sys.exit(cli(sys.argv[1:]))
