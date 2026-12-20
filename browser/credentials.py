"""Local TTY only. No environment, argument, clipboard or file credential sources."""
import getpass
import re
import subprocess
import sys
import warnings

import core
import portable
from core import require


def terminal():
    require(all(portable.console(stream) for stream in (sys.stdin,sys.stdout,sys.stderr)), 'tty_required')


def keychain(platform, action):
    terminal()
    require(sys.platform=='darwin','macos_required')
    require(platform in ('instagram','youtube'),'invalid_platform')
    require(platform!='instagram' or action in ('status','delete'),'keychain_disabled')
    verb={'save':'add','delete':'delete','read':'find','status':'find'}[action]
    cmd=['/usr/bin/security',verb+'-generic-password','-s','RUNE.read.'+platform,'-a','local']
    if action=='save':
        # security itself prompts without echo when -w is last. No -U, no trusted app.
        cmd.extend(['-T','','-w'])
    elif action=='read':
        cmd.append('-w')
    result=subprocess.run(cmd,stdout=subprocess.PIPE if action=='read' else subprocess.DEVNULL,
                          stderr=None if action=='save' else subprocess.DEVNULL,
                          env={'PATH':'/usr/bin:/bin'},timeout=120)
    if action=='status' and result.returncode==44:
        return dict(configured=False)
    require(result.returncode==0,'keychain_failed')
    if action=='read':
        return result.stdout.decode('ascii').removesuffix('\n')
    return dict(configured=action!='delete')


def obtain(platform, saved):
    terminal()
    if saved:
        value=keychain(platform,'read')
    else:
        with warnings.catch_warnings():
            warnings.simplefilter('error',getpass.GetPassWarning)
            value=getpass.getpass(platform+' credential (hidden): ')
    require(re.fullmatch(r'[A-Za-z0-9._~+/=-]{16,4096}',value),'invalid_credential')
    return value
