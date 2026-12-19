"""Build-only overlay of reviewed product-copy assertions in original tests.

Source and behavior branches remain intact. Each exact original fingerprint and
literal count is reviewed; no host test source or application data is written.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path


class EraseCopy(ast.NodeTransformer):
    def visit_Constant(self, node):
        if isinstance(node.value, str):
            return ast.copy_location(ast.Constant(value='<copy>'), node)
        return node


def prepare(source, manifest, brand):
    source = Path(source).resolve()
    name = brand['name']
    if not name or any(c in name for c in '\r\n\"\'{}\\'):
        raise ValueError('Unsafe canonical brand')
    if manifest.get('schema') != 1:
        raise ValueError('Unknown test-copy manifest')
    result = {}
    for row in manifest['files']:
        relative = Path(row['file']); origin = (source / relative).resolve()
        if relative.is_absolute() or not origin.is_relative_to(source) or relative.parts[0] != 'tests' or relative.suffix != '.py':
            raise ValueError('Test copy must remain inside original tests')
        if relative.as_posix() in result:
            raise ValueError('Duplicate test copy')
        before = origin.read_text(encoding='utf-8')
        if hashlib.sha256(before.encode()).hexdigest() != row['sha256']:
            raise ValueError('Review changed original test expectation: ' + row['file'])
        text = before
        for edit in row['edits']:
            if edit['count'] < 1 or text.count(edit['before']) != edit['count']:
                raise ValueError('Review changed original test wording: ' + row['file'])
            text = text.replace(edit['before'], edit['after'].replace('{brand}', name))
        if ast.dump(EraseCopy().visit(ast.parse(before))) != ast.dump(EraseCopy().visit(ast.parse(text))):
            raise ValueError('Test copy changes original behavior/branches: ' + row['file'])
        result[relative.as_posix()] = text
    return result


def overlay(source, destination, manifest, brand):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if source == destination or source.is_relative_to(destination) or destination.is_relative_to(source):
        raise ValueError('Use a fresh separate test-copy overlay')
    prepared = prepare(source, manifest, brand)
    destination.mkdir(parents=True, exist_ok=False)
    for name, text in prepared.items():
        path = destination / name; path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8', newline='\n')
    return len(prepared)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--brand', required=True)
    args = parser.parse_args()
    count = overlay(args.source, args.out,
        json.loads(Path(args.manifest).read_text(encoding='utf-8')),
        json.loads(Path(args.brand).read_text(encoding='utf-8')))
    print('Prepared ' + str(count) + ' reviewed original test-copy files')


if __name__ == '__main__':
    main()