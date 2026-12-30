import unittest
from scripts.clean_data import clean

class CleanDataTests(unittest.TestCase):
    def setUp(self):
        self.url='https://movie.douban.com/subject/123/'
        self.row=dict(source_url=self.url,title='作品',release_year=2001,creator='导演',source_rating=8.2,tags=['剧情','剧情'],comments=['一个短评','更短'])
        self.summaries=[dict(source_url=self.url,synopsis='自行撰写的简介')]
    def test_clean_preserves_source_and_deduplicates(self):
        row=clean([self.row],self.summaries)[0]
        self.assertEqual(row['tags'],['剧情'])
        self.assertEqual(row['comments'],['更短'])
        self.assertEqual(row['synopsis'],'自行撰写的简介')
    def test_missing_summary_or_rating_rejected(self):
        with self.assertRaises(ValueError): clean([self.row],[])
        self.row['source_rating']=None
        with self.assertRaises(ValueError): clean([self.row],self.summaries)
    def test_duplicate_url_rejected(self):
        with self.assertRaises(ValueError): clean([self.row,self.row],self.summaries)
