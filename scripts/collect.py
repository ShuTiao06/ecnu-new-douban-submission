"""Collect from ordinary public pages, or parse user-saved HTML when direct access is unavailable.

Do not solve verification pages or automate around access restrictions.
"""
import argparse
import json
import re
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

SUBJECT = re.compile(r'https://movie\.douban\.com/subject/(\d+)/?')

def parse_html(html, url):
    match = SUBJECT.fullmatch(url)
    if not match:
        raise ValueError('仅接受豆瓣电影 subject 地址')
    soup = BeautifulSoup(html, 'html.parser')
    canonical = soup.select_one('link[rel~="canonical"]')
    if canonical and canonical.get('href'):
        source = SUBJECT.fullmatch(canonical['href'])
        if source and source.group(1) != match.group(1):
            raise ValueError('保存页面的作品 ID 与指定 URL 不一致')
    title = soup.select_one('span[property="v:itemreviewed"]')
    directors = soup.select('a[rel="v:directedBy"]')
    year = soup.select_one('span.year')
    rating = soup.select_one('strong[property="v:average"]')
    summary = soup.select_one('span[property="v:summary"]')
    if not title or not directors:
        raise ValueError('页面缺少必要字段，可能遇到验证或页面结构变化；停止采集')
    year_match = re.search(r'\d{4}', year.get_text()) if year else None
    rating_text = rating.get_text(strip=True) if rating else ''
    return {
        'source_url': f'https://movie.douban.com/subject/{match.group(1)}/',
        'title': title.get_text(' ', strip=True),
        'release_year': int(year_match.group()) if year_match else None,
        'creator': ' / '.join(x.get_text(' ', strip=True) for x in directors),
        'synopsis': summary.get_text(' ', strip=True) if summary else '',
        'source_rating': float(rating_text) if rating_text else None,
        'tags': list(dict.fromkeys(x.get_text(' ', strip=True) for x in soup.select('span[property="v:genre"]'))),
        'comments': [x.get_text(' ', strip=True) for x in soup.select('#hot-comments .short')[:3]],
    }

def fetch(url):
    if not SUBJECT.fullmatch(url):
        raise ValueError('仅接受豆瓣电影 subject 地址')
    response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; course-project/1.0)'}, timeout=15)
    response.raise_for_status()
    return parse_html(response.content, url)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('urls', nargs='+')
    parser.add_argument('--html-dir', type=Path, help='读取用户浏览器另存的 HTML，以豆瓣数字 ID 命名')
    parser.add_argument('--output', default='data/works.json')
    args = parser.parse_args()
    result = []
    for url in args.urls:
        match = SUBJECT.fullmatch(url)
        if not match:
            raise ValueError('仅接受豆瓣电影 subject 地址')
        if args.html_dir:
            html = (args.html_dir / (match.group(1) + '.html')).read_bytes()
            result.append(parse_html(html, url))
        else:
            result.append(fetch(url))
            time.sleep(2)
    # Only overwrite output after every page passes validation.
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('已采集', len(result), '条，保存至', args.output)

if __name__ == '__main__':
    main()
