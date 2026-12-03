"""Adapt one upstream test's product-copy assertion in a test-image copy only.

All original callback/state/redaction cases remain; host upstream source is never
written. A changed upstream test requires explicit re-review of this fingerprint.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path

SOURCE_SHA256 = '80f07a77dc0fcecca94d97ea404e193a0aef5b894610400ff42c8852ee81544b'
BEFORE = 'Authentication received. You can return to DeepTutor.'


def adapt(text, name):
    if hashlib.sha256(text.encode()).hexdigest() != SOURCE_SHA256 or text.count(BEFORE) != 1:
        raise ValueError('Review changed original callback test expectation')
    if not name or any(c in name for c in '\r\n\"\\'):
        raise ValueError('Unsafe canonical brand')
    result = text.replace(BEFORE, 'Authentication received. You can return to ' + name + '.')
    ast.parse(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--brand', required=True)
    args = parser.parse_args()
    source, out = Path(args.source).resolve(), Path(args.out).resolve()
    if source == out or out.exists():
        raise ValueError('Use a fresh separate test-copy destination')
    value = adapt(source.read_text(encoding='utf-8'), json.loads(Path(args.brand).read_text(encoding='utf-8'))['name'])
    out.write_text(value, encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
