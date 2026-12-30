import unittest
from scripts.collect import parse_html

class TestParsing(unittest.TestCase):
    def test_valid_subject(self):
        html='''<span property="v:itemreviewed"> 电影 </span><span class="year">(1999)</span><a rel="v:directedBy">导演</a><span property="v:genre">剧情</span><span property="v:genre">剧情</span><strong property="v:average">8.2</strong><span property="v:summary"> 简介 </span><div id="hot-comments"><span class="short">短评</span></div>'''
        item=parse_html(html,'https://movie.douban.com/subject/123/')
        self.assertEqual((item['title'],item['release_year'],item['source_rating']),('电影',1999,8.2))
        self.assertEqual(item['tags'],['剧情'])
        self.assertEqual(item['comments'],['短评'])
    def test_verification_page_rejected(self):
        with self.assertRaises(ValueError): parse_html('<title>验证</title>','https://movie.douban.com/subject/123/')
    def test_untrusted_url_rejected(self):
        with self.assertRaises(ValueError): parse_html('', 'https://example.com/subject/123/')

    def test_saved_page_id_mismatch_rejected(self):
        html = b'<link rel="canonical" href="https://movie.douban.com/subject/999/">'
        with self.assertRaisesRegex(ValueError, 'ID'):
            parse_html(html, 'https://movie.douban.com/subject/123/')

    def test_utf8_saved_html_bytes(self):
        html = ('<meta charset="utf-8"><span property="v:itemreviewed">中文</span>'
                '<a rel="v:directedBy">导演</a>').encode('utf-8')
        self.assertEqual(parse_html(html, 'https://movie.douban.com/subject/123/')['title'], '中文')
