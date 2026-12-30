import os
from functools import wraps
from flask import Flask, request, session, jsonify, render_template
from werkzeug.security import generate_password_hash, check_password_hash
import psycopg
from psycopg.rows import dict_row

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'local-development-only-change-me')
DSN = os.environ.get('DATABASE_URL', 'postgresql://postgres:postgres@localhost:5432/new_douban')

def db():
    return psycopg.connect(DSN, row_factory=dict_row)

def login_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if 'uid' not in session: return jsonify(error='请先登录'), 401
        return f(*a, **kw)
    return wrapper

def body():
    data = request.get_json(silent=True)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError('请求体必须是 JSON 对象')
    return data
def one(cur):
    row = cur.fetchone()
    if not row: return None
    return row

@app.errorhandler(psycopg.IntegrityError)
def integrity(e): return jsonify(error='数据冲突或违反数据库约束'), 409
@app.errorhandler(ValueError)
def invalid(e): return jsonify(error=str(e)), 400

@app.get('/')
def index(): return render_template('index.html')

@app.post('/api/register')
def register():
    b=body(); username=b.get('username'); password=b.get('password'); nickname=b.get('nickname')
    if not all(isinstance(x, str) for x in (username, password, nickname)):
        raise ValueError('用户名、密码和昵称必须为字符串')
    username=username.strip(); nickname=nickname.strip()
    if not 1 <= len(username) <= 50 or not 1 <= len(nickname) <= 100 or not 8 <= len(password) <= 128:
        raise ValueError('用户名需 1–50 字符，昵称需 1–100 字符，密码需 8–128 字符')
    with db() as c:
        row=c.execute('INSERT INTO app_user(username,password_hash,nickname) VALUES (%s,%s,%s) RETURNING id,username,nickname', (username,generate_password_hash(password),nickname)).fetchone()
    return jsonify(row),201

@app.post('/api/login')
def login():
    b=body()
    with db() as c: u=c.execute('SELECT * FROM app_user WHERE username=%s',(b.get('username'),)).fetchone()
    if not u or not check_password_hash(u['password_hash'],str(b.get('password',''))): return jsonify(error='用户名或密码错误'),401
    session.clear(); session['uid']=u['id']; return jsonify(id=u['id'],username=u['username'],nickname=u['nickname'])
@app.post('/api/logout')
def logout(): session.clear(); return jsonify(ok=True)

@app.get('/api/works')
def works():
    q=request.args.get('q',''); tag=request.args.get('tag','')
    with db() as c:
        rows=c.execute('''SELECT w.*,s.average_rating,s.rating_count FROM work w JOIN work_rating_stats s ON s.work_id=w.id
        WHERE w.title ILIKE %s AND (%s='' OR EXISTS (SELECT 1 FROM work_tag wt JOIN tag t ON t.id=wt.tag_id WHERE wt.work_id=w.id AND t.name=%s))
        ORDER BY w.id LIMIT 100''',('%'+q+'%',tag,tag)).fetchall()
    return jsonify(rows)
@app.get('/api/ranking')
def ranking():
    with db() as c: rows=c.execute('SELECT w.id,w.title,s.* FROM work w JOIN work_rating_stats s ON s.work_id=w.id WHERE s.rating_count>0 ORDER BY s.average_rating DESC,s.rating_count DESC,w.id').fetchall()
    return jsonify(rows)
@app.get('/api/works/<int:wid>')
def detail(wid):
    with db() as c:
        w=c.execute('SELECT w.*,s.average_rating,s.rating_count,s.stars_1,s.stars_2,s.stars_3,s.stars_4,s.stars_5 FROM work w JOIN work_rating_stats s ON s.work_id=w.id WHERE w.id=%s',(wid,)).fetchone()
        if not w: return jsonify(error='作品不存在'),404
        w['tags']=c.execute('SELECT t.name FROM tag t JOIN work_tag wt ON wt.tag_id=t.id WHERE wt.work_id=%s ORDER BY t.name',(wid,)).fetchall()
        w['source_comments']=c.execute('SELECT content FROM source_comment WHERE work_id=%s ORDER BY id',(wid,)).fetchall()
        w['reviews']=c.execute('SELECT r.id,r.user_id,u.nickname,r.rating,r.content,r.created_at,(SELECT count(*) FROM review_like l WHERE l.review_id=r.id) AS likes FROM review r JOIN app_user u ON u.id=r.user_id WHERE r.work_id=%s ORDER BY r.created_at DESC',(wid,)).fetchall()
    return jsonify(w)
@app.route('/api/works/<int:wid>/review',methods=['POST','PUT','DELETE'])
@login_required
def review(wid):
    uid=session['uid']; b=body()
    if request.method in ('POST', 'PUT') and (type(b.get('rating')) is not int or not 1 <= b['rating'] <= 5):
        raise ValueError('评分必须为 1 到 5 的整数')
    with db() as c:
        if request.method=='DELETE': row=c.execute('DELETE FROM review WHERE user_id=%s AND work_id=%s RETURNING id',(uid,wid)).fetchone()
        elif request.method=='POST': row=c.execute('INSERT INTO review(user_id,work_id,rating,content) VALUES (%s,%s,%s,%s) RETURNING id',(uid,wid,b.get('rating'),b.get('content',''))).fetchone()
        else: row=c.execute('UPDATE review SET rating=%s,content=%s,updated_at=now() WHERE user_id=%s AND work_id=%s RETURNING id',(b.get('rating'),b.get('content',''),uid,wid)).fetchone()
        if not row: return jsonify(error='评分不存在'),404
    return jsonify(row)
@app.put('/api/works/<int:wid>/status')
@login_required
def status(wid):
    with db() as c: c.execute('INSERT INTO work_status(user_id,work_id,status) VALUES (%s,%s,%s) ON CONFLICT(user_id,work_id) DO UPDATE SET status=excluded.status,updated_at=now()',(session['uid'],wid,body().get('status')))
    return jsonify(ok=True)
@app.route('/api/reviews/<int:rid>/like',methods=['POST','DELETE'])
@login_required
def likes(rid):
    with db() as c:
        if request.method=='POST':
            r=c.execute('SELECT user_id FROM review WHERE id=%s',(rid,)).fetchone()
            if not r: return jsonify(error='短评不存在'),404
            if r['user_id']==session['uid']: return jsonify(error='不能点赞自己的短评'),400
            c.execute('INSERT INTO review_like(user_id,review_id) VALUES (%s,%s)',(session['uid'],rid))
        else: c.execute('DELETE FROM review_like WHERE user_id=%s AND review_id=%s',(session['uid'],rid))
    return jsonify(ok=True)
@app.route('/api/users/<int:uid>/follow',methods=['POST','DELETE'])
@login_required
def follow(uid):
    with db() as c:
        if request.method=='POST': c.execute('INSERT INTO user_follow(follower_id,followed_id) VALUES (%s,%s)',(session['uid'],uid))
        else: c.execute('DELETE FROM user_follow WHERE follower_id=%s AND followed_id=%s',(session['uid'],uid))
    return jsonify(ok=True)
@app.get('/api/me')
@login_required
def me():
    uid=session['uid']
    with db() as c:
        user=c.execute('SELECT id,username,nickname,created_at FROM app_user WHERE id=%s',(uid,)).fetchone()
        user['statuses']=c.execute('SELECT s.*,w.title FROM work_status s JOIN work w ON w.id=s.work_id WHERE s.user_id=%s',(uid,)).fetchall()
        user['reviews']=c.execute('SELECT r.*,w.title FROM review r JOIN work w ON w.id=r.work_id WHERE r.user_id=%s',(uid,)).fetchall()
        user['collections']=c.execute('SELECT * FROM collection WHERE owner_id=%s',(uid,)).fetchall()
        user['following']=c.execute('SELECT u.id,u.nickname FROM user_follow f JOIN app_user u ON u.id=f.followed_id WHERE f.follower_id=%s',(uid,)).fetchall()
        user['followers']=c.execute('SELECT u.id,u.nickname FROM user_follow f JOIN app_user u ON u.id=f.follower_id WHERE f.followed_id=%s',(uid,)).fetchall()
        user['feed']=c.execute('SELECT r.id,r.user_id,u.nickname,w.title,r.rating,r.content,r.created_at FROM user_follow f JOIN review r ON r.user_id=f.followed_id JOIN app_user u ON u.id=r.user_id JOIN work w ON w.id=r.work_id WHERE f.follower_id=%s ORDER BY r.created_at DESC LIMIT 100',(uid,)).fetchall()
    return jsonify(user)
@app.route('/api/collections',methods=['GET','POST'])
def collections():
    with db() as c:
        if request.method=='GET': return jsonify(c.execute('SELECT c.*,u.nickname FROM collection c JOIN app_user u ON u.id=c.owner_id ORDER BY c.created_at DESC').fetchall())
        if 'uid' not in session: return jsonify(error='请先登录'),401
        b=body(); title=str(b.get('title','')).strip()
        if not title: raise ValueError('标题不能为空')
        row=c.execute('INSERT INTO collection(owner_id,title,description) VALUES (%s,%s,%s) RETURNING *',(session['uid'],title,b.get('description',''))).fetchone()
    return jsonify(row),201
@app.route('/api/collections/<int:cid>',methods=['GET','DELETE'])
def collection_detail(cid):
    with db() as c:
        if request.method=='GET':
            row=c.execute('SELECT * FROM collection WHERE id=%s',(cid,)).fetchone()
            if not row: return jsonify(error='片单不存在'),404
            row['items']=c.execute('SELECT w.*,i.recommendation FROM collection_item i JOIN work w ON w.id=i.work_id WHERE i.collection_id=%s',(cid,)).fetchall(); return jsonify(row)
        if 'uid' not in session: return jsonify(error='请先登录'),401
        row=c.execute('DELETE FROM collection WHERE id=%s AND owner_id=%s RETURNING id',(cid,session['uid'])).fetchone()
        if not row: return jsonify(error='片单不存在或无权操作'),404
    return jsonify(ok=True)
@app.route('/api/collections/<int:cid>/items/<int:wid>',methods=['POST','DELETE'])
@login_required
def collection_item(cid,wid):
    with db() as c:
        owner=c.execute('SELECT id FROM collection WHERE id=%s AND owner_id=%s',(cid,session['uid'])).fetchone()
        if not owner: return jsonify(error='片单不存在或无权操作'),404
        if request.method=='POST': c.execute('INSERT INTO collection_item(collection_id,work_id,recommendation) VALUES (%s,%s,%s)',(cid,wid,body().get('recommendation','')))
        else: c.execute('DELETE FROM collection_item WHERE collection_id=%s AND work_id=%s',(cid,wid))
    return jsonify(ok=True)
if __name__=='__main__': app.run(debug=False,host='127.0.0.1',port=int(os.environ.get('PORT','5000')))
