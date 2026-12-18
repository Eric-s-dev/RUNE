"""Documented gates for fixed contracts. Nothing in this module grants access."""
from core import require
from . import wire

# Each entry binds one route to its scope and concrete production blockers.
# The existing Adapter.requirements describe additional provider prerequisites.
ROUTES = {
    ('kuaishou', 'miniapp_submit'): ('form', 'merchant_backend', 'form_review'),
    ('tiktok', 'mapped_form_sheet'): ('form', 'mapping_provenance', 'dedicated_sheet', 'window_completeness'),
    ('facebook', 'form_leads'): ('form', 'lead_access_manager', 'question_mapping', 'contact_field_minimization'),
    ('xiaohongshu', 'inbound_consultation'): ('support', 'server_verification', 'encrypted_push_validation'),
    ('wechat', 'wechat_customer_service'): ('support', 'tccc_admin_grant', 'verified_callback_transport'),
    ('wechat', 'official_account_inbox'): ('support', 'official_account_admin', 'verified_callback_transport'),
    ('wechat', 'mini_program_inbox'): ('support', 'mini_program_admin', 'verified_callback_transport'),
    ('douyin', 'authorized_video_comments'): ('contract_only', 'endpoint_discrepancy', 'interaction_context_only'),
    ('instagram', 'owned_media_comments'): ('contract_only', 'professional_media_ownership', 'interaction_context_only'),
    ('threads', 'owned_post_replies'): ('contract_only', 'post_ownership', 'interaction_context_only'),
    ('tiktok', 'authorized_videos'): ('contract_only', 'catalog_only'),
    ('kuaishou', 'authorized_videos'): ('contract_only', 'catalog_only'),
    ('youtube', 'comment_view'): ('contract_only', 'no_cross_platform_profiling'),
    ('x', 'own_mentions'): ('contract_only', 'usage_budget', 'no_identity_matching'),
    ('reddit', 'community_comment_event'): ('contract_only', 'written_commercial_permission', 'community_installation'),
}


def preparation(adapter):
    entry = ROUTES.get((adapter.platform, adapter.capability))
    require(entry, 'unreviewed_route')
    kind, *missing = entry
    if kind != 'contract_only':
        require(not adapter.isolated and ((kind == 'form' and adapter.kind == 'form')
                or (kind == 'support' and adapter.kind == 'inquiry')), 'isolated_contract')
        missing.append('separate_permission_per_record')
    return dict(offline_path=kind, required_checks=missing, live_ready=False,
                authorization_verified=False,
                production_checks=['provider_approval', 'owner_binding', 'region', 'permitted_purpose',
                                   'field_scope', 'quota_and_cost', 'expiry', 'withdrawal_and_erasure'],
                fallback='stop', live_transport=False, guide='docs/roadmap.md#'+adapter.platform)


_TCCC = (('SdkAppid', '90005'), ('CallbackCommand', 'Desk.SessionEventNotify'))
EVENTS = {
    ('kuaishou', 'miniapp_submit'): ('fixture-form', 'form/bindsubmit', (('merchant_form','fixture-form'),)),
    ('xiaohongshu', 'inbound_consultation'): ('fixture-shop', 'miniapp/customer-service/text', ()),
    ('wechat', 'wechat_customer_service'): ('WeChat Customer Service', 'Desk.SessionEventNotify', _TCCC),
    ('wechat', 'official_account_inbox'): ('WeChat Official Account', 'Desk.SessionEventNotify', _TCCC),
    ('wechat', 'mini_program_inbox'): ('WeChat Mini Program', 'Desk.SessionEventNotify', _TCCC),
    ('reddit', 'community_comment_event'): ('t3_fixture', 'onCommentCreate',
                                            (('subredditName','fixture_community'),)),
}


def checked_plan(adapter):
    if not adapter.event:
        return wire.checked_plan(adapter)
    key = (adapter.platform, adapter.capability)
    require(key in EVENTS, 'unreviewed_route')
    resource, route, context = EVENTS[key]
    require(adapter.resource == resource and adapter.context == context
            and type(adapter.page_size) is int and adapter.page_size == 1, 'event_scope_changed')
    plan = adapter.build(resource, None)
    require(plan.method == 'EVENT' and plan.route == route and plan.query == {} and plan.body == {}
            and plan.json_content is False, 'event_scope_changed')
    return plan
