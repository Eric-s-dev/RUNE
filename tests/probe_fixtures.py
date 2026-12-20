"""Only these two bundled data files may seed an optional real-client exercise."""
import hashlib

FIXED = {
    'profiles.json':'d524c15f7215a2cd94966c4a666af4f072df07adf08122bf12f266011fe48efb',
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
