"""Only these two bundled data files may seed an optional real-client exercise."""
import hashlib

FIXED = {
    'profiles.json':'0e1c1fc0ecbcd2f4131167959a7524eaccbb1c0b507e9618e5467e71827ada85',
    'examples/demo.json':'1d9b0fa6bea2af8cc71f3f0d85b08148725d79df2f62fe28848a83f1783c64b3',
}


def pinned(root, name):
    source = root/name
    if (name not in FIXED or source.resolve(strict=True)!=source or not source.is_file()
            or source.stat().st_size>65536):
        raise ValueError('invalid_fixture')
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest()!=FIXED[name]:
        raise ValueError('invalid_fixture')
    return data
