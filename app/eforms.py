"""Import one operator-supplied, cleared TED eForms procedure title. No lookup."""
from datetime import date
import re

from core import ingest, require, tag
from feeds import xml_root
from selection import barrier, excerpt

UBL = 'urn:oasis:names:specification:ubl:schema:xsd:'
EXT = 'http://data.europa.eu/p27/eforms-ubl-'
NS = {
    'ext': UBL + 'CommonExtensionComponents-2',
    'cac': UBL + 'CommonAggregateComponents-2',
    'cbc': UBL + 'CommonBasicComponents-2',
    'efext': EXT + 'extensions/1',
    'efbc': EXT + 'extension-basic-components/1',
    'efac': EXT + 'extension-aggregate-components/1',
}
PUBLICATION = ('ext:UBLExtensions/ext:UBLExtension/ext:ExtensionContent/'
               'efext:EformsExtension/efac:Publication')


def one(parent, path):
    nodes = parent.findall(path, NS)
    require(len(nodes) == 1, 'missing_or_ambiguous_notice_field')
    return nodes[0]


def scalar(node):
    require(not len(node) and (node.text or '').strip(), 'invalid_notice_text')
    return node.text.strip()


def publication_day(value):
    # The offset on an xs:date is not a time of publication.
    require(re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}(?:Z|[+-](?:0[0-9]|1[0-3]):[0-5][0-9]|[+-]14:00)?',
                         value), 'invalid_publication_date')
    try:
        date.fromisoformat(value[:10])
    except ValueError:
        require(False, 'invalid_publication_date')
    return value


def extract(raw, language, synthetic):
    """Allow only a narrow, non-personal projection. Never dereference XML URLs."""
    require(type(synthetic) is bool, 'permission_required')
    require(isinstance(language, str) and re.fullmatch('[A-Z]{3}', language), 'invalid_language')
    root = xml_root(raw)
    require(root.tag == '{' + UBL + 'ContractNotice-2}ContractNotice'
            and scalar(one(root, 'cbc:UBLVersionID')) == '2.3', 'unsupported_notice')
    mode = one(root, 'cbc:NoticeTypeCode')
    require(mode.get('listName') == 'competition' and scalar(mode) == 'cn-standard',
            'unsupported_notice')
    pub = one(root, PUBLICATION)
    ident = one(pub, 'efbc:NoticePublicationID')
    number = scalar(ident)
    require(ident.get('schemeName') == 'ojs-notice-id'
            and re.fullmatch(r'[0-9]{1,8}-[0-9]{4}', number), 'invalid_publication_id')
    require((int(number.split('-')[0]) == 0) == synthetic, 'synthetic_id_mismatch')
    day = publication_day(scalar(one(pub, 'efbc:PublicationDate')))
    require(day[:4] == number[-4:], 'publication_year_mismatch')
    project = one(root, 'cac:ProcurementProject')
    titles = [n for n in project.findall('cbc:Name', NS) if n.get('languageID') == language]
    require(len(titles) == 1, 'notice_language_unavailable_or_ambiguous')
    title = excerpt(scalar(titles[0]), 512)
    require(not barrier(title) and not re.search(r'(?i)https?://|www\.|[<>]', title),
            'unsafe_notice_title')
    context = ['TED', 'cn-standard', 'publication=' + day, 'language=' + language]
    classifications = project.findall('cac:MainCommodityClassification', NS)
    if classifications:
        code = one(one(project, 'cac:MainCommodityClassification'), 'cbc:ItemClassificationCode')
        require(code.get('listName') == 'cpv' and re.fullmatch(r'[0-9]{8}', scalar(code)),
                'invalid_main_cpv')
        context.append('cpv=' + scalar(code))
    if synthetic:
        context.append('synthetic')
    origin = 'https://fixture.example.invalid' if synthetic else 'https://ted.europa.eu'
    return dict(platform='ted', source_id=number + ':' + language, language=language,
                url=origin + '/en/notice/-/detail/' + number,
                context=' / '.join(context), text=title)


def receive(db, task, raw, language, synthetic=False, permission_ref=None):
    require(type(synthetic) is bool and synthetic != (permission_ref is not None),
            'permission_required')
    basis = 'synthetic' if synthetic else 'cleared-nonpersonal:' + tag(permission_ref)
    row = extract(raw, language, synthetic)
    return ingest(db, task, [row], 'ted-eforms', basis)
