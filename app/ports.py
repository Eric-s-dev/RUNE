"""Describe executable offline contracts separately from live access."""
import adapters
import intake
import support
from notice import SPDX
from core import Problem, require

# Documentary candidates without enough detail for a response decoder.
PENDING = {
    "xiaohongshu": ["inbound_form"],
    "douyin": ["inbound_form"],
    "kuaishou": ["inbound_form"],
    "tiktok": ["business_lead_export"],
}

# Browser access evidence is independent of the API or event contract.
CHANNELS = {
    'xiaohongshu': ('miniapp_terms_only', 'merchant_miniapp_inbox'),
    'douyin': ('prior_permission_required', 'authorized_miniapp_video'),
    'wechat': ('no_personal_account_automation', 'tccc_admin_authorized_inbox'),
    'kuaishou': ('developer_terms_only', 'merchant_submit_or_video_catalog'),
    'tiktok': ('us_terms_other_regions_unverified', 'mapped_sheet_or_video_catalog'),
    'facebook': ('prior_permission_required', 'page_lead_form'),
    'instagram': ('enforcement_notice_only', 'professional_account_media'),
    'threads': ('browser_terms_unverified', 'owned_post_direct_replies'),
    'youtube': ('prior_permission_required', 'top_level_thread_shape_only'),
    'x': ('prior_permission_required', 'own_mention_shape_only'),
    'reddit': ('written_permission_required', 'approved_community_event_shape_only'),
}


def channel_paths(platform):
    restriction, scope = CHANNELS[platform]
    return dict(order=['check_rights', 'user_selection', 'review_contract'],
                user_selection='only_cleared_nonpersonal_excerpts',
                browser_automation=False, browser_evidence=restriction,
                browser_reference='docs/browser-access.md',
                fallback_scope=scope, reference='docs/roadmap.md#' + platform,
                live_authorization=False, online_transport=False,
                live_region='unverified', live_quota='unverified',
                account_access=False, outreach=False, on_access_barrier='stop')


PLATFORMS = {}
for name in adapters.NAMES:
    matches = [a for a in adapters.CONTRACTS if a.platform == name]
    PLATFORMS[name] = dict(candidates=[a.capability for a in matches] + PENDING.get(name, []),
                           evidence="docs/roadmap.md", pending=PENDING.get(name, []),
                           paths=channel_paths(name),
                           offline_contracts={a.capability: a.kind for a in matches})


def sources(platform=None, capability=None):
    data = dict(connected=[], network=False,
                inputs=["csv", "json", "selection", "rss_file", "atom_file", "ted_eforms_file",
                        "form_file", "support_file"])
    # A capability marker also distinguishes development snapshots with the
    # same version number. Only a local operator can commit intake batches.
    data['local_intake'] = dict(
        schema='rune.intake.v1', formats=['csv','tsv','json'], max_rows=intake.MAX_ROWS,
        max_bytes=intake.LIMIT, write_interfaces=['cli','desk'], mcp_intake=False,
        preview_required=True, holds=sorted(intake.HOLD), hold_confirmation='--confirm-holds',
        scope=['store','task','kind','source','reference'],
        kinds=dict(
            form=dict(headers=[intake.DEFAULT[key] for key in intake.FIELDS],
                      reference='submission_ref', guide='docs/intake.md'),
            support=dict(headers=list(support.FIELDS),reference='ticket_ref',
                         roles=['customer','staff','system'], scored_roles=['customer'],
                         full_revision=True, update_confirmation='--confirm-updates',
                         guide='docs/support.md')))
    data['local_lifecycle'] = dict(schema='rune.lifecycle.v1',write_interfaces=['cli'],
            retention_days=[1,3650],automatic_purge=False,preview_required=True,
            scopes=['id','withdrawn','expired'],mcp_purge=False,guide='docs/lifecycle.md')
    # Local diagnostics are discoverable without letting a tool launch programs,
    # set credentials or perform even synthetic review writes.
    data['local_checks'] = dict(synthetic_only=True, mcp_callable=False, external_hosts_tested=False,
            commands={'host-check':dict(schema='rune.host-call.v1',guide='docs/host-tests.md#pair'),
                      'rehearse':dict(schema='rune.rehearsal.v1',guide='docs/channels.md#rehearse')})
    # One policy for the entire distribution, independent of vendor entitlements.
    data['access'] = dict(license=SPDX, project_fee=0, platform_paywall=False,
                          project_registration_required=False, offline_api_key_required=False,
                          offline_model_required=False, hosting_required=False,
                          third_party_costs='provider_dependent',
                          guides={'zh': 'docs/costs.md', 'en': 'docs/costs.en.md', 'ko': 'docs/costs.ko.md'})
    # These separate operator programs are not tools. This server never calls them.
    data['standalone_reads'] = dict(
        instagram=dict(guide='docs/connect-instagram.md',scope='owned_media_interaction_review',
                       live_verified=False,mcp_callable=False),
        youtube=dict(guide='docs/connect-youtube.md',scope='public_video_check_only',
                     live_verified=False,mcp_callable=False))
    data['optional_public_readers'] = dict(
        eu_title=dict(guide='docs/title-bridge.md',live_verified=False,
                      last_public_attempt='access_denied',mcp_callable=False),
        ted_search=dict(guide='docs/ted-search.md',live_verified=False,
                        last_public_attempt='classification_mismatch',mcp_callable=False,
                        fields=['publication-number','publication-date','notice-type','classification-cpv']))
    data['browser'] = dict(manual='selection', handoff='local_attestation_only',
                           automatic_collection=False, social_sites='excluded_from_handoff',
                           guide='docs/browser.md')
    if platform is None:
        require(capability is None, "missing_platform")
        return dict(data, unavailable=PLATFORMS)
    contract = adapters.report(platform, capability)
    return dict(data, contract=contract, paths=channel_paths(platform))


def platform_status(platform, capability):
    require(isinstance(platform, str) and platform in PLATFORMS, "unknown_platform")
    require(capability in PLATFORMS[platform]["candidates"], "unsupported_scope")
    raise Problem("adapter_not_connected")
