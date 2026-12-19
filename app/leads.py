"""Explicit local lead sheets. Only projected, permitted fields survive planning."""
import codecs
import re

import core
import intake
from core import Problem, require


def decode(data):
    require(isinstance(data,bytes) and 0 < len(data) <= intake.LIMIT,'size_limit')
    require(not data.startswith((b'PK\x03\x04',b'\xd0\xcf\x11\xe0')),'save_csv_utf8')
    for bom,codec,label in [(codecs.BOM_UTF8,'utf-8-sig','UTF-8 BOM'),
                            (codecs.BOM_UTF16_LE,'utf-16','UTF-16 LE'),
                            (codecs.BOM_UTF16_BE,'utf-16','UTF-16 BE')]:
        if data.startswith(bom):
            choices = [(codec,label)]
            break
    else:
        choices = [('utf-8','UTF-8'),('gb18030','GB18030')]
    for codec,label in choices:
        try:
            raw = data.decode(codec)
        except UnicodeDecodeError:
            continue
        require(not re.search(r'[\x00\ufffd]|^\s*<',raw),'save_csv_utf8')
        return raw,label
    raise Problem('save_csv_utf8')
