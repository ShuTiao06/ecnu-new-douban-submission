"""Clean locally parsed subject pages using project-authored summaries.

Short comments are source quotations; no guessed source ratings or user identities are made up.
"""
import argparse
import json
import re
from pathlib import Path

URL = re.compile(r'https://movie\.douban\.com/subject/\d+/')

def clean(records, summaries):
    descriptions = {item['source_url']: item['synopsis'].strip() for item in summaries if item.get('source_url') and item.get('synopsis', '').strip()}
    result = []
    seen = set()
    for row in records:
        url = row.get('source_url', '')
        if not URL.fullmatch(url) or url in seen:
            raise ValueError('来源地址无效或重复')
        seen.add(url)
        title, creator = str(row.get('title') or '').strip(), str(row.get('creator') or '').strip()
        year, rating = row.get('release_year'), row.get('source_rating')
        tags = list(dict.fromkeys(str(t).strip() for t in row.get('tags', []) if str(t).strip()))
        if not title or not creator or type(year) is not int or not 1800 <= year <= 2100 or not tags:
            raise ValueError('作品名称、导演、有效年份或标签缺失')
        if type(rating) not in (int, float) or not 0 <= rating <= 10:
            raise ValueError('来源评分缺失或无效')
        if url not in descriptions:
            raise ValueError('请先为该作品提供自行撰写的简介')
        comments = list(dict.fromkeys(str(c).strip() for c in row.get('comments', []) if str(c).strip()))
        short_comments = [c for c in comments if len(c) <= 50]
        if not short_comments:
            raise ValueError('缺少可用的简短来源短评')
        result.append(dict(source_url=url, title=title, release_year=year, creator=creator, synopsis=descriptions[url], source_rating=rating, tags=tags, comments=[min(short_comments, key=len)]))
    return result

def main():
    parser = argparse.ArgumentParser(description='清洗真实采集结果；使用项目已有的自行撰写简介')
    parser.add_argument('input', type=Path)
    parser.add_argument('--summaries', type=Path, default=Path('data/works.json'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    data = clean(json.loads(args.input.read_text(encoding='utf-8-sig')), json.loads(args.summaries.read_text(encoding='utf-8-sig')))
    args.output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('已清洗:', len(data), '条')

if __name__ == '__main__':
    main()
