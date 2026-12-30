"""Optional integration check against a locally saved, real public subject page.

The raw page remains local and is not committed. Save it first as described in README.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / 'data' / 'saved_pages' / '1291546.html'
URL = 'https://movie.douban.com/subject/1291546/'

@unittest.skipUnless(PAGE.is_file(), 'save the public subject page locally before running')
class SavedPageIntegration(unittest.TestCase):
    def test_real_page_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'output.json'
            result = subprocess.run(
                [sys.executable, str(ROOT / 'scripts' / 'collect.py'), '--html-dir', str(PAGE.parent), URL, '--output', str(output)],
                cwd=ROOT, text=True, capture_output=True, encoding='utf-8', env={**os.environ, 'PYTHONIOENCODING': 'utf-8'},
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(output.read_text(encoding='utf-8'))
            self.assertEqual(len(data), 1)
            work = data[0]
            self.assertEqual((work['title'], work['release_year'], work['creator']), ('霸王别姬', 1993, '陈凯歌'))
            self.assertEqual(work['source_url'], URL)
            self.assertGreaterEqual(work['source_rating'], 0)
            self.assertLessEqual(work['source_rating'], 10)
            self.assertTrue({'剧情', '爱情', '同性'}.issubset(set(work['tags'])))
            self.assertGreater(len(work['synopsis']), 0)
            self.assertGreater(len(work['comments']), 0)

    @unittest.skipUnless(os.environ.get('TEST_DATABASE_URL'), 'set TEST_DATABASE_URL for database import verification')
    def test_real_page_database_import_and_rollback(self):
        import psycopg
        from scripts.collect import parse_html
        from scripts.import_data import import_works
        work = parse_html(PAGE.read_bytes(), URL)
        with psycopg.connect(os.environ['TEST_DATABASE_URL']) as conn:
            try:
                import_works(conn, [work])
                import_works(conn, [work])
                row = conn.execute('''SELECT w.title,w.release_year,w.creator,w.source_rating,
                    (SELECT count(*) FROM work_tag wt WHERE wt.work_id=w.id),
                    (SELECT count(*) FROM source_comment sc WHERE sc.work_id=w.id)
                    FROM work w WHERE w.source_url=%s''', (URL,)).fetchone()
                self.assertEqual(row[:3], ('霸王别姬', 1993, '陈凯歌'))
                self.assertEqual(float(row[3]), float(work['source_rating']))
                self.assertGreaterEqual(row[4], len(work['tags']))
                self.assertGreaterEqual(row[5], len(set(work['comments'])))
                self.assertEqual(conn.execute('SELECT count(*) FROM work WHERE source_url=%s', (URL,)).fetchone()[0], 1)
            finally:
                conn.rollback()

PAGES = {
    '1292722': ('泰坦尼克号', 1997, '詹姆斯·卡梅隆'),
    '1291561': ('千与千寻', 2001, '宫崎骏'),
    '1889243': ('星际穿越', 2014, '克里斯托弗·诺兰'),
}
AVAILABLE_PAGES = {sid: expected for sid, expected in PAGES.items() if (PAGE.parent / (sid + '.html')).is_file()}

@unittest.skipUnless(len(AVAILABLE_PAGES) >= 2, 'save at least two additional public subject pages locally before running')
class MultipleSavedPages(unittest.TestCase):
    def collect_and_clean(self):
        from scripts.collect import parse_html
        from scripts.clean_data import clean
        records=[]
        for sid,(title,year,creator) in AVAILABLE_PAGES.items():
            url=f'https://movie.douban.com/subject/{sid}/'
            work=parse_html((PAGE.parent / (sid+'.html')).read_bytes(),url)
            self.assertTrue(work['title'].startswith(title))
            self.assertEqual((work['release_year'],work['creator']),(year,creator))
            self.assertTrue(work['synopsis'])
            self.assertTrue(work['comments'])
            records.append(work)
        summaries=json.loads((ROOT / 'data' / 'works.json').read_text(encoding='utf-8-sig'))
        return clean(records,summaries)

    def test_available_real_pages_collect_and_clean(self):
        works=self.collect_and_clean()
        self.assertEqual(len(works),len(AVAILABLE_PAGES))
        self.assertEqual(len({w['source_url'] for w in works}),len(AVAILABLE_PAGES))
        self.assertTrue(all(w['tags'] and len(w['comments'])==1 for w in works))

    @unittest.skipUnless(os.environ.get('TEST_DATABASE_URL'), 'set TEST_DATABASE_URL for database import verification')
    def test_available_real_pages_idempotent_import(self):
        import psycopg
        from scripts.import_data import import_works
        works=self.collect_and_clean()
        with psycopg.connect(os.environ['TEST_DATABASE_URL']) as conn:
            try:
                def snapshot():
                    result=[]
                    for work in works:
                        result.append(conn.execute('''SELECT w.title,w.release_year,w.creator,
                          (SELECT count(*) FROM work_tag t WHERE t.work_id=w.id),
                          (SELECT count(*) FROM source_comment c WHERE c.work_id=w.id)
                          FROM work w WHERE w.source_url=%s''',(work['source_url'],)).fetchone())
                    return result
                import_works(conn,works)
                first=snapshot()
                import_works(conn,works)
                self.assertEqual(first,snapshot())
                self.assertEqual(len(first),len(AVAILABLE_PAGES))
                for row, work in zip(first,works):
                    self.assertEqual(row[:3],(work['title'],work['release_year'],work['creator']))
                    self.assertGreaterEqual(row[3],len(work['tags']))
                    self.assertGreaterEqual(row[4],1)
            finally:
                conn.rollback()
