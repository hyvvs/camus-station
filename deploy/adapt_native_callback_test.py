"""Adapt reviewed upstream product-copy assertions in a test-image copy only.

All original callback/state/redaction and plugin compatibility cases remain; host upstream source is never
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


def adapt_registry(text):
    expected = '20df5ecabfb23899180953e19d31a31b8ac8ade2eb213263e4ee82cf86278e3d'
    before = 'assert "requires DeepTutor" in records["org.author.future"].error'
    if hashlib.sha256(text.encode()).hexdigest() != expected or text.count(before) != 1:
        raise ValueError('Review changed original plugin test expectation')
    result = text.replace(before, 'assert "requires tutoring engine" in records["org.author.future"].error')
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
    text = source.read_text(encoding='utf-8')
    if source.name == 'test_registry.py':
        value = adapt_registry(text)
    elif source.name == 'test_codex_oauth_callback.py':
        value = adapt(text, json.loads(Path(args.brand).read_text(encoding='utf-8'))['name'])
    else:
        raise ValueError('No reviewed copy expectation for this test')
    out.write_text(value, encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
