"""Only these two bundled data files may seed an optional real-client exercise."""
import hashlib

FIXED = {
    'profiles.json':'054898356d946bdd5d7c60ef17df99a054301e9529a1b0acdca11c20a7b8b5c9',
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
