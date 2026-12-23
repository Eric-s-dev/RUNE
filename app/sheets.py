"""Bounded, in-memory SpreadsheetML values. Never evaluate formulas or follow links."""
import csv
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
import io
import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
import zipfile
import zlib

from core import Problem, require

LIMIT = 12 * 1024 * 1024
EXPANDED = 32 * 1024 * 1024
CELLS = 240000
MAIN = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PKG = 'http://schemas.openxmlformats.org/package/2006/relationships'
MIME = 'application/vnd.openxmlformats-officedocument.spreadsheetml'


def _xml(raw):
    require(not re.search(br'<!\s*(?:DOCTYPE|ENTITY)',raw.replace(b'\0',b''),re.I),'xlsx_unsafe')
    root = ET.fromstring(raw)
    for node in root.iter():
        node.tag = node.tag.rsplit('}',1)[-1]
    return root


def _archive(data):
    require(0<len(data)<=LIMIT,'size_limit')
    files = {}
    size = 0
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        require(len(z.infolist())<=256,'xlsx_limit')
        for info in z.infolist():
            name = info.filename
            require(info.orig_filename==name and name not in files and not re.search(r'[\\:%]',name)
                    and all(p not in ('','.','..') for p in name.rstrip('/').split('/')),'xlsx_unsafe')
            require(not info.flag_bits & 1,'xlsx_encrypted')
            require(info.compress_type in (0,8),'xlsx_invalid')
            size += info.file_size
            require(size<=EXPANDED,'xlsx_limit')
            require(not name.lower().endswith('vbaproject.bin'),'xlsx_macro')
            raw = z.read(info)
            if name.lower().endswith(('.xml','.rels')):
                require(not re.search(br'<!\s*(?:DOCTYPE|ENTITY)',raw.replace(b'\0',b''),re.I),'xlsx_unsafe')
            files[name] = raw
    require(b'macroenabled' not in files.get('[Content_Types].xml',b'').lower(),'xlsx_macro')
    return files


def _rich(node):
    return ''.join((child.text or '') if child.tag=='t' else (child.findtext('t') or '')
                   for child in node if child.tag in ('r','t'))


def _dates(files):
    if 'xl/styles.xml' not in files:
        return set()
    styles = _xml(files['xl/styles.xml'])
    dates = set(range(14,23)) | set(range(27,37)) | set(range(45,48)) | set(range(50,59))
    for fmt in styles.findall('numFmts/numFmt'):
        code = re.sub(r'"[^"]*"|\\.|\[[^]]*\]','',fmt.get('formatCode',''))
        if re.search('[ymdhs]',code,re.I):
            dates.add(int(fmt.attrib['numFmtId']))
    return {i for i,xf in enumerate(styles.findall('cellXfs/xf')) if int(xf.get('numFmtId','0')) in dates}


def _serial(number,epoch1904):
    days = int(number)
    require(0<=number<3000000 and (epoch1904 or days!=60),'xlsx_date')
    start = datetime(1904,1,1) if epoch1904 else datetime(1899,12,31 if days<60 else 30)
    dt = start + timedelta(days=days,milliseconds=round((number-days)*86400000))
    raw = dt.isoformat(' ',timespec='milliseconds').rstrip('0').rstrip('.')
    return raw if days else raw.split(' ')[1]


def _cell(cell,strings,dates,epoch):
    typ = cell.get('t','n')
    value = cell.findtext('v')
    if typ=='inlineStr':
        inline = cell.find('is')
        return (_rich(inline) if inline is not None else ''),False
    if value is None:
        require(cell.find('f') is None,'xlsx_cache')
        return '',False
    if typ=='s':
        idx = int(value)
        require(0<=idx<len(strings),'xlsx_invalid')
        return strings[idx],False
    if typ=='b':
        require(value in ('0','1','true','false'),'xlsx_invalid')
        return ('true' if value in ('1','true') else 'false'),False
    if typ=='d':
        return value.replace('T',' '),False
    if typ in ('str','e') or not value:
        return value,False
    require(typ=='n' and len(value)<100,'xlsx_invalid')
    n = Decimal(value)
    require(n.is_finite() and abs(n.as_tuple().exponent)<400,'xlsx_invalid')
    if int(cell.get('s','0')) in dates:
        return _serial(n,epoch),True
    return format(n,'f').split('.')[0] if n==int(n) else format(n,'f'), abs(n)>=10**15 or n!=int(n)


def _table(raw,strings,dates,epoch,budget,*,values_only=False):
    root = _xml(raw)
    require(root.tag=='worksheet','xlsx_invalid')
    rows, unsafe = [],set()
    hidden = width = 0
    for row in root.findall('sheetData/row'):
        index = int(row.get('r',len(rows)+1))
        require(len(rows)<index<=10000,'xlsx_limit')
        hidden += row.get('hidden') in ('true','1')
        values = []
        for cell in row.findall('c'):
            budget[0] -= 1
            require(budget[0]>=0,'xlsx_limit')
            col = len(values)+1
            if 'r' in cell.attrib:
                ref = re.fullmatch(r'([A-Z]{1,3})(\d+)',cell.attrib['r'])
                require(ref and int(ref[2])==index,'xlsx_invalid')
                col = 0
                for ch in ref[1]:
                    col = 26*col+ord(ch)-64
            require(len(values)<col<=128,'xlsx_limit')
            if values_only:
                require(cell.find('f') is None, 'xlsx_formula')
                require(cell.get('t')!='e', 'xlsx_invalid')
            value,risky = _cell(cell,strings,dates,epoch)
            budget[1] -= len(value)
            require(budget[1]>=0,'xlsx_limit')
            if risky:
                unsafe.add((index,col))
            values.extend(['']*(col-len(values)-1))
            values.append(value)
        width = max(width,len(values))
        rows.extend([[]]*(index-len(rows)-1))
        rows.append(values)
    if not any(v.strip() for row in rows for v in row):
        return None
    require(len(rows)*width<=CELLS,'xlsx_limit')
    stream = io.StringIO(newline='')
    writer = csv.writer(stream)
    for row in rows:
        writer.writerow(row+['']*(width-len(row)))
    return stream.getvalue(),hidden,unsafe


def read(data,sheet_name=None,*,call_sheet=False,values_only=False):
    try:
        files = _archive(data)
        book = _xml(files['xl/workbook.xml'])
        props = book.find('workbookPr')
        epoch = props is not None and props.get('date1904') in ('true','1')
        rels = _xml(files['xl/_rels/workbook.xml.rels'])
        paths = {}
        for rel in rels:
            target = rel.attrib['Target']
            require(rel.attrib['Id'] not in paths,'xlsx_invalid')
            paths[rel.attrib['Id']] = target[1:] if target.startswith('/') else 'xl/'+target
        strings = []
        if 'xl/sharedStrings.xml' in files:
            strings = [_rich(si) for si in _xml(files['xl/sharedStrings.xml']).findall('si')]
        dates = _dates(files)
        tables = {}
        budget = [CELLS,EXPANDED]
        seen = set()
        for sheet in book.findall('sheets/sheet'):
            name = sheet.attrib['name']
            rid = next(k for k in sheet.attrib if k.endswith('}id'))
            path = paths[sheet.attrib[rid]]
            require(name and len(name)<=128 and name not in seen and path.startswith('xl/worksheets/')
                    and '..' not in path.split('/'),'xlsx_unsafe')
            seen.add(name)
            table = _table(files[path],strings,dates,epoch,budget,values_only=values_only)
            if table:
                tables[name] = table
        require(tables,'xlsx_empty')
        if call_sheet:
            marked = [name for name,(raw,_,_) in tables.items()
                      if any(c.startswith('RUNE v2.') for c in next(csv.reader(io.StringIO(raw,newline=''))))]
            require(marked,'missing_marker')
            require(len(marked)==1,'mixed_copies')
            sheet_name = marked[0]
        if sheet_name is None and len(tables)==1:
            sheet_name = next(iter(tables))
        if sheet_name not in tables:
            raise Problem('choose_sheet',sheets=list(tables))
        raw,hidden,unsafe = tables[sheet_name]
        return raw,dict(worksheet=sheet_name,hidden_rows=hidden),unsafe
    except Problem:
        raise
    except (ET.ParseError,zipfile.BadZipFile,KeyError,StopIteration,ValueError,IndexError,
            OverflowError,InvalidOperation,RuntimeError,OSError,LookupError,zlib.error,EOFError):
        raise Problem('xlsx_invalid') from None


def _column(n):
    result = ''
    while n:
        n,letter = divmod(n-1,26)
        result = chr(65+letter)+result
    return result


def write(rows, *, dropdown=None):
    """Values only, including the original headers. No external references or formulas."""
    stream = io.BytesIO()
    with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml',f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   f'<Override PartName="/xl/workbook.xml" ContentType="{MIME}.sheet.main+xml"/>'
                   f'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{MIME}.worksheet+xml"/></Types>')
        for name,kind,target in [('_rels/.rels','officeDocument','xl/workbook.xml'),
                                 ('xl/_rels/workbook.xml.rels','worksheet','worksheets/sheet1.xml')]:
            z.writestr(name,f'<Relationships xmlns="{PKG}"><Relationship Id="rId1" Type="{REL}/{kind}" '
                            f'Target="{target}"/></Relationships>')
        z.writestr('xl/workbook.xml',f'<workbook xmlns="{MAIN}" xmlns:r="{REL}"><sheets>'
                   '<sheet name="RUNE" sheetId="1" r:id="rId1"/></sheets></workbook>')
        xml = [f'<worksheet xmlns="{MAIN}">']
        if dropdown:
            last = len(rows[0])
            xml.append(f'<cols><col min="{last}" max="{last}" hidden="1" width="0" customWidth="1"/></cols>')
        xml.append('<sheetData>')
        for i,row in enumerate(rows,1):
            xml.append(f'<row r="{i}">')
            for j,cell in enumerate(row,1):
                value = str(cell)
                require(len(value)<=32767 and not re.search('[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]',value),
                        'xlsx_value')
                text = escape(value).replace('\r','&#13;')
                xml.append(f'<c r="{_column(j)}{i}" t="inlineStr"><is><t xml:space="preserve">{text}</t></is></c>')
            xml.append('</row>')
        xml.append('</sheetData>')
        if dropdown:
            index,options = dropdown
            col = _column(index)
            choices = escape(','.join(options))
            xml.append(f'<dataValidations count="1"><dataValidation type="list" '
                       f'sqref="{col}2:{col}{len(rows)}"><formula1>"{choices}"</formula1>'
                       '</dataValidation></dataValidations>')
        xml.append('</worksheet>')
        z.writestr('xl/worksheets/sheet1.xml',''.join(xml))
    return stream.getvalue()
