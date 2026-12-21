#!/usr/bin/env python3
"""Write executable finding sources solely from the case manifest."""
import argparse
import json
from pathlib import Path
from validate_manifest import validate, within


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest', type=Path)
    a = p.parse_args()
    case = a.manifest.resolve().parent
    data = json.loads(a.manifest.read_text(encoding='utf-8'))
    errors = validate(data, case)
    if errors:
        p.error('; '.join(errors))
    for finding in data['findings']:
        for entry in finding['reproduction']['files']:
            target = within(case / 'repro' / finding['id'], entry['path'])
            if target is None or target.is_symlink():
                p.error('unsafe reproduction path')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(entry['content'], encoding='utf-8')
            print(target)


if __name__ == '__main__':
    main()
