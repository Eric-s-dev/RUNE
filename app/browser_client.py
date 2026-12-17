"""A host-neutral, single-step consumer of the six browser MCP operations.

Trusted code runs this outside the page. The page never receives MCP access,
a ticket or a permission reference. There is no navigation or retry primitive.
"""
from dataclasses import dataclass
from typing import Protocol

from core import digest, Problem
import handoff
import selection


@dataclass(frozen=True)
class View:
    url: str
    document: str  # opaque navigation identity, kept in the host
    access: str  # public_no_login, or one of handoff.STOPS


class Page(Protocol):
    def permitted(self, policy_hash: str) -> bool:
        """Independently verify the approved scope and continued permission."""

    def observe(self) -> View:
        """Only metadata for an already open tab. Do not read its contents."""

    def read_visible(self, document: str, section: str, max_chars: int) -> str:
        """One bounded visible section. Refuse if identity, access or visibility changed."""


class Halt(Exception):
    """Host implementations can provide one approved reason, never page text."""


def _confirm(host, policy_hash, cancelled):
    if cancelled():
        raise Halt('cancelled')
    if host.permitted(policy_hash) is not True:
        raise Halt('revoked')


def _inspect(host, policy, original=None):
    view = host.observe()
    if not isinstance(view, View) or not isinstance(view.document, str) or not view.document:
        raise Halt('host_error')
    if view.access != 'public_no_login':
        raise Halt(view.access if view.access in handoff.STOPS else 'access_denied')
    if view.url != policy['url'] or (original and view.document != original.document):
        raise Halt('redirect')
    return view


def step(policy, call, host: Page, cancelled=lambda: False):
    """call(tool_name, arguments) must return the decoded MCP tool payload.

    Fail closed on malformed replies, cancelled work or any host exception.
    An unreachable transport cannot be forced to acknowledge a stop. In that
    case the caller must stop locally and the outstanding ticket expires.
    """
    slot = None
    try:
        fingerprint = digest(policy)
        _confirm(host, fingerprint, cancelled)
        status = call('browser_status', {})
        if status['policy_hash'] != fingerprint:
            raise Halt('scope_changed')
        if status['state'] != 'ready':
            return dict(status, action='hold' if status['state'] in handoff.ACTIVE else 'halt')
        slot = call('browser_next', {})
        if slot.get('action') != 'check_open_page':
            return slot
        if (slot['run'] != status['run'] or slot['policy_hash'] != fingerprint
                or slot['navigate'] is not False or slot['max_chars'] != handoff.MAX_CHARS
                or slot['url'] != policy['url'] or slot['processed'] != status['processed']
                or slot['section'] != policy['sections'][status['processed']]):
            raise Halt('scope_changed')
        _confirm(host, fingerprint, cancelled)
        initial = _inspect(host, policy)
        fields = dict(ticket=slot['ticket'], section=slot['section'], url=initial.url)
        check = call('browser_check', dict(fields, access=initial.access))
        if (check.get('action') != 'read_visible_text_once' or check.get('run') != slot['run']
                or check.get('policy_hash') != fingerprint or check.get('navigate') is not False
                or check.get('max_chars') != handoff.MAX_CHARS):
            raise Halt('access_denied')
        _confirm(host, fingerprint, cancelled)
        _inspect(host, policy, initial)
        status = call('browser_status', {})
        if (status.get('state') != 'reading' or status.get('run') != slot['run']
                or status.get('policy_hash') != fingerprint):
            raise Halt('cancelled')
        _confirm(host, fingerprint, cancelled)
        result = host.read_visible(initial.document, slot['section'], handoff.MAX_CHARS)
        _confirm(host, fingerprint, cancelled)
        _inspect(host, policy, initial)
        try:
            selection.excerpt(result, handoff.MAX_CHARS)
        except Problem:
            raise Halt('sensitive') from None
        barrier = selection.barrier(result)
        if barrier:
            raise Halt(barrier)
        _confirm(host, fingerprint, cancelled)
        return call('browser_submit', dict(fields, outcome='visible', review='permitted_nonpersonal',
                                           text=result))
    except KeyboardInterrupt:
        try:
            call('browser_stop', {})
        except Exception:
            pass
        raise
    except Exception as err:
        # Never expose host exceptions, source text, URLs or tickets in logs.
        reason = err.args[0] if isinstance(err, Halt) and err.args and err.args[0] in handoff.STOPS else 'host_error'
        if isinstance(slot, dict) and slot.get('ticket'):
            try:
                stopped = call('browser_submit', dict(ticket=slot['ticket'], outcome=reason))
                if stopped.get('state') in ('stopped', 'complete'):
                    return stopped
            except Exception:
                pass
        try:
            stopped = call('browser_stop', {})
            if stopped.get('state') in ('stopped', 'complete'):
                return stopped
        except Exception:
            pass
        return dict(action='halt', error='stop_unconfirmed')
