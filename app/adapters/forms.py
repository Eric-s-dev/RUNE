"""Merchant-controlled fields. Never infer that a form submission allows outreach."""
import re

from core import require
from .common import Adapter, Item, Page, Plan, array, event, obj, text

RANGE = "Inbound!A1:B21"
COLUMNS = ["submission_ref", "service_request"]


def response(ref, request):
    # A merchant-defined, synthetic, non-personal reference. Not a platform user ID.
    require(isinstance(ref, str) and re.fullmatch("demo-[a-z0-9]{1,24}", ref), "invalid_form_ref")
    value = text(request)
    require(not value.lstrip().startswith(("=", "+", "-", "@")), "unsafe_cell")
    return Item(ref, value)


def kuaishou_form(resource, body):
    values = obj(obj(body.get("detail")).get("value"))
    require(set(values) == set(COLUMNS), "unexpected_form_fields")
    return Page((response(*(values[k] for k in COLUMNS)),))


def sheet_request(resource, cursor):
    require(cursor is None, "invalid_pagination")
    return Plan("GET", f"https://sheets.googleapis.com/v4/spreadsheets/{resource}/values/{RANGE}",
                dict(majorDimension="ROWS", valueRenderOption="FORMATTED_VALUE"))


def sheet(resource, body):
    # Only the documented Google response shape after TikTok Instant Form mapping.
    require(body.get("range") == RANGE and body.get("majorDimension") == "ROWS", "resource_mismatch")
    rows = array(body.get("values"), 21)
    require(rows and rows[0] == COLUMNS, "unexpected_form_fields")
    items = []
    for row in rows[1:]:
        require(isinstance(row, list) and len(row) == 2, "unexpected_form_fields")
        items.append(response(*row))
    return Page(tuple(items))


CONTRACTS = (
    Adapter("kuaishou", "miniapp_submit", "form", "fixture-form",
            ("merchant_miniapp", "approved_form", "voluntary_submit"),
            "merchant_miniapp_event", event("form/bindsubmit"), kuaishou_form, 1, method="EVENT", isolated=False,
            context=(("merchant_form", "fixture-form"),)),
    Adapter("tiktok", "mapped_form_sheet", "form", "fixture-sheet",
            ("ads_admin", "instant_form", "sheet_editor_for_mapping",
             "https://www.googleapis.com/auth/spreadsheets.readonly"),
            "google_oauth_after_mapping", sheet_request, sheet, 20, isolated=False),
)
