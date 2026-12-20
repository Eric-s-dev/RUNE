"""Run the local demo acceptance tests with no IDE, login or third-party package."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'app'))
import portable
# Fixed test selectors. Never execute commands taken from docs or input files.
QUICK = {
    'ads': ('Ads.test_workbook',),
    'follow': ('Follow.test_separate_review',),
    'workspace': ('Numbers.test_import_warnings','Numbers.test_strict_channels','Numbers.test_readable_status',
                  'Workspace.test_roundtrip','Workspace.test_unmatched_decisions'),
    'check': ('Review.test_profiles_and_evidence', 'Review.test_versions_and_review',
              'Review.test_intent_ignore_is_local_to_a_single_literal_span',
              'Protocol.test_modern', 'Cli.test_real_stdio', 'Feeds.test_feed'),
    'offline': ('Acceptance.test_geo', 'Acceptance.test_logistics',
                'HostCheck.test_five_sessions_and_three_paired_calls_per_session',
                'HostCheck.test_one_pair_rejects_mixed_sessions_missing_fields_and_extra_logs',
                'IsolatedFixture.test_no_host_in_sandbox_and_only_exact_fixture_commands',
                'IsolatedFixture.test_signature_and_isolation_stops_are_final',
                'Doctor.test_real_subprocess_both_protocols_and_clean_state',
                'Acceptance.test_read_only_host_session_observes_calls_without_trusting_client_identity'),
    'contracts': ('Contracts.test_registry_is_offline_and_all_samples_are_executable',
                  'Rehearsal.test_all_routes_end_to_end_and_separate_permissions',
                  'Rehearsal.test_checkpoint_rolls_back_with_storage_and_audit_failures',
                  'Rehearsal.test_expiry_and_revocation_are_rechecked_under_write_lock',
                  'Rehearsal.test_distinct_wechat_routes_and_local_hold_after_revocation',
                  'ProcessBoundary.test_stdio_contract_discovery_no_import'),
    'browser': ('Selections.test_manual_permission_and_local_json_form',
                'Handoff.test_all_guard_signals_terminate_and_do_not_store'),
    'sources': ('Procurement.test_projection_replay_and_review',
                'ChannelPaths.test_independent_first_page_scope_and_continuations',
                'ChannelPaths.test_each_fixed_event_has_an_independent_binding',
                'ChannelPaths.test_challenge_vector_is_not_an_encrypted_message',
                'ChannelPaths.test_tccc_time_window_delivery_and_body_binding',
                'LocalHTTP.test_loopback_for_every_page_of_all_http_contracts'),
    'exports': ('Workflow.test_cli_mcp_desk_roundtrip', 'Workflow.test_desk_selection_and_bulk_review',
                'Workflow.test_guided_from_empty', 'Workflow.test_native_form_submissions',
                'Workflow.test_preconnect_cannot_stall_the_desk'),
    'intake': ('Intake.test_profile_replay_and_summary', 'Intake.test_hold_scope_versions_and_all_readers',
               'Intake.test_stale_approval_and_single_use_plan',
               'Intake.test_old_generic_platform_name_cannot_impersonate_tracked_form',
               'Web.test_ticket_rechecked_after_obtaining_sqlite_write_lock',
               'Web.test_withdrawal_covers_queue_evidence_approval_and_download',
               'Cli.test_two_live_read_only_sessions_observe_a_later_withdrawal'),
    'support': ('Tickets.test_both_industries_and_evidence',
                'Tickets.test_approved_update_retires_old_version_and_requires_new_review',
                'Tickets.test_rollback_and_stale_review_even_after_aba',
                'Cli.test_full_flow_and_snapshot',
                'Tickets.test_mislinked_reference_prevents_false_withdrawal_and_export',
                'Tickets.test_logistics_quote_questions_keep_context_and_permission_separate',
                'Tickets.test_ignored_phrase_is_explained_but_never_listed_as_a_positive_match',
                'ReadConsistency.test_review_history_matches_status',
                'Cli.test_logistics_revision_and_snapshot'),
    'lifecycle': ('Lifecycle.test_audit_is_transactional_minimal_and_task_bound',
                  'Lifecycle.test_withdrawal_purges_all_versions_without_erasing_the_hold',
                  'Lifecycle.test_retention_gates_all_readers_and_reviews_before_explicit_cleanup',
                  'Lifecycle.test_manual_case_erase_covers_retired_revisions_and_stops_restore',
                  'Lifecycle.test_minimal_evidence_surfaces_and_private_operator_notes',
                  'Lifecycle.test_unknown_regions_are_explicit_and_opt_in_without_guessing',
                  'Lifecycle.test_query_cleanup_is_opt_in_bounded_and_plan_bound',
                  'Lifecycle.test_ephemeral_mcp_session_never_opens_user_state'),
    'titlehost': ('TitleScope.test_no_default_network_or_scope_expansion',
                  'TitleScope.test_operator_replay_success_interval_and_stop_cooldown',
                  'TitleScope.test_selection_crosses_real_stdio_with_no_echo_or_state'),
    'ted': ('Search.test_preview_is_offline_and_narrow',
            'Search.test_wire_sends_only_the_fixed_public_request',
            'Search.test_projection_unique_review_and_approved_export'),
    'connectors': ('Live.test_offline_and_interactive_gates',
                   'Live.test_retention_plan_review_export_withdraw_erase'),
    'guides': ('Documentation.test_local_links', 'Documentation.test_language_parity',
               'Walkthrough.test_quick_start'),
    'windows': ('Policy.test_acl','Policy.test_names','Policy.test_quote'),
}


def windows_test_env(home):
    # PowerShell must discover modules using the actual Windows profile.
    # Keep the test store disposable even when the runner has a real one.
    env = os.environ.copy()
    env.pop('PSMODULEPATH', None)
    env['LOCALAPPDATA'] = str(home)
    return env


def suite_env(name, home):
    if portable.WINDOWS and name == 'windows':
        return windows_test_env(home)
    return portable.child_env(home)


def run_suite(name, selected, env):
    result = dict(suite=name, ok=False, tests=0, skipped=0)
    path = ROOT/'tests'/(name+'.py')
    if path.resolve() != path or not path.is_file():
        return dict(result, reason='missing_or_symlinked_suite')
    cmd = [sys.executable, '-I', '-S', '-B', str(path), *selected]
    if portable.WINDOWS:
        cmd[4:4] = ['-X','utf8']
    try:
        p = subprocess.run(cmd, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=540 if portable.WINDOWS else 180)
    except (OSError, subprocess.TimeoutExpired):
        return dict(result, reason='launch_or_timeout')
    # Do not publish raw stderr, stack traces, loopback URLs or local paths.
    log = p.stderr.decode('utf-8', 'replace')
    count = re.search(r'^Ran (\d+) tests? in ', log, re.M)
    last = log.rstrip().split('\n')[-1]
    outcome = re.fullmatch(r'OK(?: \(skipped=(\d+)\))?', last)
    if count:
        result['tests'] = int(count[1])
    if outcome:
        result['skipped'] = int(outcome[1] or 0)
    if (p.returncode or not outcome or not count or not result['tests']
            or (selected and len(selected) != result['tests'])):
        failed = re.findall(r'^(?:ERROR|FAIL): (test_[a-z0-9_]+) ', log, re.M)
        # Only fixed exception classes, never messages or arbitrary identifiers.
        kinds = re.findall(r'^(?:[a-z_]+\.)?(AssertionError|TimeoutError|TimeoutExpired|'
                           r'CalledProcessError|ConnectionRefusedError|ConnectionResetError|'
                           r'KeyError|IndexError|ValueError|TypeError|OSError|Problem|'
                           r'OperationalError|JSONDecodeError)(?::|$)', log, re.M)
        return dict(result, reason='suite_failed', failed=sorted(set(failed)),
                    failure_types=sorted(set(kinds)))
    return dict(result, ok=True)


def verify(full=False, progress=None):
    result = dict(mode='full' if full else 'quick', suites=[], tests=0, skipped=0,
                  ok=False, synthetic=True, live_connections=0, external_hosts_tested=False)
    if (not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode):
        return dict(result, reason='use_python_isolation_flags')
    if sys.version_info < (3, 9) or os.name not in ('nt','posix'):
        return dict(result, reason='python_3_9_or_newer_required')
    state = ROOT/'.state'
    try:
        if state.exists() or state.is_symlink():
            portable.private_directory(state)
    except (OSError,ValueError):
        return dict(result, reason='untrusted_state_directory')
    workspace = tempfile.TemporaryDirectory(dir=ROOT, prefix='.review.')
    try:
        folder = workspace.name
        def run(name):
            home = Path(folder)/name
            home.mkdir(mode=0o700)
            return run_suite(name, [] if full else QUICK[name], suite_env(name, home))

        def record(row):
            result['suites'].append(row)
            if progress:
                progress(row)
            result['tests'] += row['tests']
            result['skipped'] += row['skipped']
        if full:
            # Keep the Swift build and Windows shell cold starts clear of pool load.
            serial = {'titlehost': run('titlehost')}
            if portable.WINDOWS:
                serial['windows'] = run('windows')
            cores = getattr(os, 'process_cpu_count', os.cpu_count)()
            workers = max(1, min(5, cores or 1))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                # The walkthrough and WebKit suites start many subprocesses. Run
                # them alongside each other while retaining manifest output order.
                order = sorted((name for name in QUICK if name not in serial),
                               key=lambda name: name not in ('guides', 'browser', 'exports'))
                rows = {name: pool.submit(run, name) for name in order}
                for name in QUICK:
                    record(serial[name] if name in serial else rows[name].result())
        else:
            for name in QUICK:
                row = run(name)
                record(row)
                if not row['ok']:
                    break
    finally:
        try:
            workspace.cleanup()
        except OSError:
            result['cleanup_error'] = 'workspace_cleanup_failed'
    result['ok'] = 'cleanup_error' not in result and all(row['ok'] for row in result['suites'])
    return result


def main():
    flags = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    flags.add_argument('--full', action='store_true', help='Run every suite, including native checks where available')
    flags.add_argument('--json', action='store_true', help='Emit a single machine-readable summary')
    args = flags.parse_args()

    def progress(row):
        label = 'OK' if row['ok'] else 'FAIL'
        print(f"{label:4}  tests/{row['suite']}.py   {row['tests']} tests   {row['skipped']} skipped",
              flush=True)

    os.umask(0o077)
    try:
        report = verify(args.full, None if args.json else progress)
    except OSError:
        report = dict(ok=False, reason='workspace_unavailable')
    if args.json or not report['ok']:
        print(json.dumps(report, sort_keys=True))
    else:
        print(f"OK  {report['tests']} tests, {report['skipped']} skipped. "
              "Synthetic inputs only. No coding host or live platform tested.")
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    portable.stdio()
    sys.exit(main())
