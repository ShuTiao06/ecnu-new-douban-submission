"""Integration tests: TEST_DATABASE_URL must point to a disposable, initialized DB."""
import os, unittest, uuid
from unittest import skipUnless

DSN=os.environ.get('TEST_DATABASE_URL')
@skipUnless(DSN,'set TEST_DATABASE_URL to an initialized disposable PostgreSQL database')
class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import psycopg
        import app
        cls.psycopg=psycopg; app.DSN=DSN; app.app.config.update(TESTING=True,SECRET_KEY='test')
        cls.app=app.app; cls.client=app.app.test_client(); cls.prefix='test_'+uuid.uuid4().hex
        with psycopg.connect(DSN) as c:
            cls.wid=c.execute('INSERT INTO work(title,creator) VALUES (%s,%s) RETURNING id',(cls.prefix,'test')).fetchone()[0]
            tid=c.execute('INSERT INTO tag(name) VALUES (%s) RETURNING id',(cls.prefix,)).fetchone()[0]
            c.execute('INSERT INTO work_tag VALUES (%s,%s)',(cls.wid,tid))
    def setUp(self):
        self.client.post('/api/logout')
        with self.psycopg.connect(DSN) as c:
            c.execute('DELETE FROM app_user WHERE username LIKE %s',(self.prefix+'%',))

    @classmethod
    def tearDownClass(cls):
        with cls.psycopg.connect(DSN) as c:
            c.execute('DELETE FROM work WHERE id=%s',(cls.wid,)); c.execute('DELETE FROM app_user WHERE username LIKE %s',(cls.prefix+'%',)); c.execute('DELETE FROM tag WHERE name=%s',(cls.prefix,))
    def test_full_workflow(self):
        c=self.client; p=self.prefix; w=self.wid
        def req(method,url,data=None): return c.open(url,method=method,json=data)
        self.assertEqual(req('POST','/api/register',{'username':p+'a','nickname':'A','password':'abcdefgh'}).status_code,201)
        self.assertEqual(req('POST','/api/login',{'username':p+'a','password':'abcdefgh'}).status_code,200)
        self.assertTrue(any(x['id']==w for x in c.get('/api/works',query_string={'q':p,'tag':p}).json))
        self.assertEqual(req('PUT',f'/api/works/{w}/status',{'status':'want'}).status_code,200)
        self.assertEqual(req('POST',f'/api/works/{w}/review',{'rating':5,'content':'good'}).status_code,200)
        self.assertEqual(req('POST',f'/api/works/{w}/review',{'rating':4}).status_code,409)
        self.assertEqual(req('PUT',f'/api/works/{w}/review',{'rating':6}).status_code,400)
        self.assertEqual(req('PUT',f'/api/works/{w}/review',{'rating':3.5}).status_code,400)
        self.assertEqual(req('PUT',f'/api/works/{w}/review',{'rating':True}).status_code,400)
        self.assertEqual(req('PUT',f'/api/works/{w}/review',{'rating':3,'content':'updated'}).status_code,200)
        d=c.get(f'/api/works/{w}').json; self.assertEqual((d['rating_count'],d['stars_3']),(1,1)); self.assertEqual(float(d['average_rating']),3)
        review=d['reviews'][0]; a=review['user_id']
        col=req('POST','/api/collections',{'title':'test'}).json['id']
        self.assertEqual(req('POST',f'/api/collections/{col}/items/{w}',{'recommendation':'yes'}).status_code,200)
        self.assertEqual(len(c.get(f'/api/collections/{col}').json['items']),1)
        self.assertEqual(req('DELETE',f'/api/collections/{col}/items/{w}').status_code,200)
        self.assertEqual(req('DELETE',f'/api/collections/{col}').status_code,200)
        self.assertEqual(req('POST',f'/api/users/{a}/follow').status_code,409)
        req('POST','/api/logout')
        self.assertEqual(req('POST','/api/register',{'username':p+'b','nickname':'B','password':'abcdefgh'}).status_code,201)
        req('POST','/api/login',{'username':p+'b','password':'abcdefgh'})
        self.assertEqual(req('POST',f"/api/reviews/{review['id']}/like").status_code,200)
        self.assertEqual(req('POST',f"/api/reviews/{review['id']}/like").status_code,409)
        self.assertEqual(req('POST',f'/api/users/{a}/follow').status_code,200)
        self.assertEqual(req('POST',f'/api/users/{a}/follow').status_code,409)
        self.assertEqual(len(c.get('/api/me').json['feed']),1)
        self.assertEqual(req('DELETE',f"/api/reviews/{review['id']}/like").status_code,200)
        self.assertEqual(req('DELETE',f'/api/users/{a}/follow').status_code,200)
        req('POST','/api/logout'); req('POST','/api/login',{'username':p+'a','password':'abcdefgh'})
        self.assertEqual(req('DELETE',f'/api/works/{w}/review').status_code,200)
        self.assertEqual(c.get(f'/api/works/{w}').json['rating_count'],0)

    def test_statistics_and_permissions(self):
        c=self.client; p=self.prefix; w=self.wid
        c.post('/api/logout')
        self.assertEqual(c.post(f'/api/works/{w}/review',json={'rating':5}).status_code,401)
        for suffix,rating in [('c',1),('d',5)]:
            self.assertEqual(c.post('/api/register',json={'username':p+suffix,'nickname':suffix,'password':'abcdefgh'}).status_code,201)
            self.assertEqual(c.post('/api/login',json={'username':p+suffix,'password':'abcdefgh'}).status_code,200)
            self.assertEqual(c.post(f'/api/works/{w}/review',json={'rating':rating,'content':suffix}).status_code,200)
            c.post('/api/logout')
        detail=c.get(f'/api/works/{w}').json
        self.assertEqual(detail['rating_count'],2)
        self.assertEqual(float(detail['average_rating']),3.0)
        self.assertEqual([detail[f'stars_{i}'] for i in range(1,6)],[1,0,0,0,1])
        self.assertTrue(any(row['id']==w for row in c.get('/api/ranking').json))
        c.post('/api/login',json={'username':p+'c','password':'abcdefgh'})
        self.assertEqual(c.delete(f'/api/works/{w}/review').status_code,200)
        detail=c.get(f'/api/works/{w}').json
        self.assertEqual((detail['rating_count'],float(detail['average_rating']),detail['stars_5']),(1,5.0,1))
        c.post('/api/logout')

    def test_database_constraints_directly(self):
        with self.psycopg.connect(DSN) as conn:
            uid=conn.execute('INSERT INTO app_user(username,password_hash,nickname) VALUES (%s,%s,%s) RETURNING id',(self.prefix+'db','hash','DB')).fetchone()[0]
        with self.assertRaises(self.psycopg.errors.CheckViolation):
            with self.psycopg.connect(DSN) as conn:
                conn.execute('INSERT INTO review(user_id,work_id,rating) VALUES (%s,%s,%s)',(uid,self.wid,6))
        with self.assertRaises(self.psycopg.errors.CheckViolation):
            with self.psycopg.connect(DSN) as conn:
                conn.execute('INSERT INTO user_follow(follower_id,followed_id) VALUES (%s,%s)',(uid,uid))
        with self.psycopg.connect(DSN) as conn:
            conn.execute('INSERT INTO review(user_id,work_id,rating) VALUES (%s,%s,%s)',(uid,self.wid,3))
        with self.assertRaises(self.psycopg.errors.UniqueViolation):
            with self.psycopg.connect(DSN) as conn:
                conn.execute('INSERT INTO review(user_id,work_id,rating) VALUES (%s,%s,%s)',(uid,self.wid,4))

    def test_access_controls_and_relationship_views(self):
        c=self.client; p=self.prefix; w=self.wid
        registration={'username':p+'owner','nickname':'Owner','password':'abcdefgh'}
        self.assertEqual(c.post('/api/register',json={'username':'a'*51,'nickname':'X','password':'abcdefgh'}).status_code,400)
        self.assertEqual(c.post('/api/register',json={'username':None,'nickname':'X','password':'abcdefgh'}).status_code,400)
        self.assertEqual(c.post('/api/register',json=['bad']).status_code,400)
        self.assertEqual(c.post('/api/register',json=registration).status_code,201)
        self.assertEqual(c.post('/api/register',json=registration).status_code,409)
        self.assertEqual(c.post('/api/login',json={'username':p+'owner','password':'wrongpass'}).status_code,401)
        self.assertEqual(c.post('/api/login',json={'username':p+'owner','password':'abcdefgh'}).status_code,200)
        owner=c.get('/api/me').json['id']
        collection=c.post('/api/collections',json={'title':'权限测试'}).json['id']
        self.assertEqual(c.post(f'/api/works/{w}/review',json={'rating':4,'content':'测试'}).status_code,200)
        rid=c.get(f'/api/works/{w}').json['reviews'][0]['id']
        self.assertEqual(c.post(f'/api/reviews/{rid}/like').status_code,400)
        c.post('/api/logout')
        self.assertEqual(c.get('/api/me').status_code,401)
        self.assertEqual(c.post('/api/register',json={'username':p+'viewer','nickname':'Viewer','password':'abcdefgh'}).status_code,201)
        c.post('/api/login',json={'username':p+'viewer','password':'abcdefgh'})
        self.assertEqual(c.delete(f'/api/collections/{collection}').status_code,404)
        self.assertEqual(c.post(f'/api/collections/{collection}/items/{w}',json={}).status_code,404)
        self.assertEqual(c.post(f'/api/users/{owner}/follow').status_code,200)
        self.assertEqual(c.post(f'/api/reviews/{rid}/like').status_code,200)
        self.assertEqual(c.get(f'/api/works/{w}').json['reviews'][0]['likes'],1)
        self.assertEqual(len(c.get('/api/me').json['following']),1)
        self.assertEqual(c.delete(f'/api/works/{w}/review').status_code,404)
        c.post('/api/logout'); c.post('/api/login',json={'username':p+'owner','password':'abcdefgh'})
        self.assertEqual(len(c.get('/api/me').json['followers']),1)
