import unittest
from scripts.merge_cleaned import merge

class TestMerge(unittest.TestCase):
    def test_merge_is_idempotent_and_preserves_comments(self):
        base=[{'source_url':'u','title':'old','comments':['old']}]
        added=[{'source_url':'u','title':'new','comments':['new']}]
        once=merge(base,added)
        self.assertEqual(once,[{'source_url':'u','title':'new','comments':['old','new']}])
        self.assertEqual(merge(once,added),once)
        self.assertEqual(base[0]['title'],'old')
    def test_duplicate_addition_rejected(self):
        with self.assertRaises(ValueError): merge([], [{'source_url':'u'},{'source_url':'u'}])
