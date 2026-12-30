"""Merge cleaned subject records into the project seed file without duplicate comments."""
import argparse
import json
from copy import deepcopy
from pathlib import Path


def merge(base, additions):
    result = deepcopy(base)
    by_url = {row['source_url']: row for row in result}
    if len(by_url) != len(result):
        raise ValueError('初始数据包含重复来源 URL')
    seen = set()
    for row in additions:
        url = row['source_url']
        if url in seen:
            raise ValueError('待合并数据包含重复来源 URL')
        seen.add(url)
        if url not in by_url:
            result.append(deepcopy(row))
            by_url[url] = result[-1]
            continue
        existing = by_url[url]
        comments = list(dict.fromkeys(existing.get('comments', []) + row.get('comments', [])))
        existing.update(deepcopy(row))
        existing['comments'] = comments
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('input', type=Path)
    parser.add_argument('--base', type=Path, default=Path('data/works.json'))
    parser.add_argument('--output', type=Path, default=Path('data/works.json'))
    args = parser.parse_args()
    result = merge(json.loads(args.base.read_text(encoding='utf-8-sig')), json.loads(args.input.read_text(encoding='utf-8-sig')))
    # Write atomically so a failure never leaves a partially written seed file.
    tmp = args.output.with_name(args.output.name + '.tmp')
    try:
        tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        tmp.replace(args.output)
    finally:
        if tmp.exists():
            tmp.unlink()
    print('合并完成:', len(result), '条作品')

if __name__ == '__main__':
    main()
