"""Import cleaned works into PostgreSQL; caller controls the transaction."""
import json
import os
import sys
from pathlib import Path

import psycopg


def import_works(conn, works):
    for work in works:
        row = conn.execute('''INSERT INTO work(source_url,title,release_year,creator,synopsis,source_rating) VALUES (%s,%s,%s,%s,%s,%s)
        ON CONFLICT(source_url) DO UPDATE SET title=excluded.title,release_year=excluded.release_year,creator=excluded.creator,synopsis=excluded.synopsis,source_rating=excluded.source_rating RETURNING id''',
            (work['source_url'], work['title'], work.get('release_year'), work['creator'], work.get('synopsis', ''), work.get('source_rating'))).fetchone()
        wid = row[0]
        for comment in set(work.get('comments', [])):
            conn.execute('INSERT INTO source_comment(work_id,content) VALUES (%s,%s) ON CONFLICT DO NOTHING', (wid, comment))
        for name in sorted(set(work.get('tags', []))):
            tag = conn.execute('INSERT INTO tag(name) VALUES (%s) ON CONFLICT(name) DO UPDATE SET name=excluded.name RETURNING id', (name,)).fetchone()[0]
            conn.execute('INSERT INTO work_tag(work_id,tag_id) VALUES (%s,%s) ON CONFLICT DO NOTHING', (wid, tag))


def main():
    path = Path(sys.argv[1] if len(sys.argv) > 1 else 'data/works.json')
    works = json.loads(path.read_text(encoding='utf-8-sig'))
    with psycopg.connect(os.environ['DATABASE_URL']) as conn:
        import_works(conn, works)
    print('导入完成:', len(works))

if __name__ == '__main__':
    main()
