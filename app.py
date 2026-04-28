import os
from flask import Flask, request, session, redirect, url_for, render_template_string, abort
import sqlite3, hashlib, secrets
from functools import wraps

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY')
if not app.secret_key:
    raise RuntimeError('SECRET_KEY environment variable is required')
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=os.environ.get('SESSION_COOKIE_SECURE', '1') != '0',
)
DB_PATH = os.environ.get('PMAIL_DB_PATH', '/opt/pmail/data/pmail.db')
MAIL_DOMAIN = os.environ.get('MAIL_DOMAIN', 'ifrr.de')

CSRF_SESSION_KEY = '_csrf_token'

def get_db():
    return sqlite3.connect(DB_PATH)

def csrf_token():
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token

app.jinja_env.globals['csrf_token'] = csrf_token

def validate_csrf():
    token = session.get(CSRF_SESSION_KEY)
    if not token or not secrets.compare_digest(token, request.form.get('csrf_token', '')):
        abort(400)

def verify_admin(account, password):
    conn = get_db()
    cur = conn.cursor()
    cur.execute('SELECT password FROM user WHERE account=? AND is_admin=1', (account,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return False
    step1 = hashlib.md5((password + 'pmail').encode()).hexdigest()
    encoded = hashlib.md5((step1 + 'pmail2023').encode()).hexdigest()
    return encoded == row[0]

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('admin'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

LOGIN_HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>PMail Admin</title>
<style>
body{font-family:Arial;display:flex;justify-content:center;align-items:center;height:100vh;margin:0;background:#f0f2f5}
.card{background:#fff;padding:40px;border-radius:12px;box-shadow:0 2px 12px rgba(0,0,0,.1);width:320px}
h2{text-align:center;color:#333;margin:0 0 24px}
input{width:100%;padding:12px;margin:8px 0;border:1px solid #ddd;border-radius:6px;box-sizing:border-box;font-size:14px}
button{width:100%;padding:12px;background:#1a73e8;color:#fff;border:none;border-radius:6px;cursor:pointer;font-size:16px;margin-top:8px}
button:hover{background:#1557b0}
.err{color:#e53;font-size:14px;text-align:center;margin-top:8px}
</style></head><body>
<div class="card">
<h2>PMail 管理登录</h2>
<form method="post">
<input type="hidden" name="csrf_token" value="{{csrf_token()}}">
<input name="account" placeholder="管理员账号" required>
<input name="password" type="password" placeholder="密码" required>
<button type="submit">登录</button>
</form>
{% if error %}<div class="err">{{error}}</div>{% endif %}
</div></body></html>"""

DASHBOARD_HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>PMail Admin</title>
<style>
*{box-sizing:border-box}
body{font-family:Arial;margin:0;background:#f0f2f5}
.header{background:#1a73e8;color:#fff;padding:16px 24px;display:flex;justify-content:space-between;align-items:center}
.header h2{margin:0;font-size:20px}
.header a{color:#fff;text-decoration:none;font-size:14px}
.main{padding:24px;max-width:1200px;margin:0 auto}
.card{background:#fff;border-radius:8px;padding:24px;margin-bottom:20px;box-shadow:0 1px 4px rgba(0,0,0,.1)}
h3{margin:0 0 16px;color:#333}
.flex{display:flex;gap:12px;flex-wrap:wrap;align-items:center}
input,select{width:100%;padding:10px;border:1px solid #ddd;border-radius:6px}
button{background:#1a73e8;color:#fff;border:none;padding:10px 20px;border-radius:6px;cursor:pointer;white-space:nowrap}
button:hover{background:#1557b0}
table{width:100%;border-collapse:collapse}
th,td{padding:10px 12px;border-bottom:1px solid #eee;text-align:left;font-size:14px}
th{background:#f8f9fa;color:#555;font-weight:600}
tr:hover{background:#f8f9fa}
.tab{display:flex;gap:8px;margin-bottom:16px}
.tab button{padding:8px 16px;background:#e8eaed;color:#333;border-radius:6px;border:none;cursor:pointer}
.tab button.active{background:#1a73e8;color:#fff}
.msg{padding:10px 14px;border-radius:6px;margin-bottom:12px;font-size:14px;white-space:pre-line}
.msg.ok{background:#e6f4ea;color:#1e7e34}
.msg.err{background:#fce8e6;color:#c22}
.acc-badge{display:inline-block;padding:2px 8px;background:#e8f0fe;color:#1a73e8;border-radius:12px;font-size:12px}
.search{margin-bottom:12px}
</style></head><body>
<div class="header">
<h2>PMail 管理后台</h2>
<a href="/logout">退出</a>
</div>
<div class="main">
<div class="tab">
<button class="active" onclick="showTab('accounts')">账号管理</button>
<button onclick="showTab('emails')">邮件查看</button>
</div>
<div id="tab-accounts">
<div class="card">
<h3>批量创建账号</h3>
<form method="post" action="/admin/create">
<input type="hidden" name="csrf_token" value="{{csrf_token()}}">
<div class="flex">
<input name="prefix" placeholder="账号前缀（如: user）" required>
<input name="count" type="number" placeholder="数量" min="1" max="100" value="1" style="max-width:100px">
<input name="password" placeholder="密码（留空自动生成）">
<button type="submit">创建</button>
</div>
</form>
{% if msg %}<div class="msg {% if '成功' in msg %}ok{% else %}err{% endif %}">{{msg}}</div>{% endif %}
</div>
<div class="card">
<h3>账号列表 ({{accounts|length}})</h3>
<input type="text" class="search" id="searchAcc" placeholder="搜索账号..." oninput="filterTable('acc')">
<table id="accTable">
<tr><th>账号</th><th>名称</th><th>邮件数</th><th>状态</th><th>操作</th></tr>
{% for acc in accounts %}
<tr>
<td><span class="acc-badge">{{acc[1]}}@DOMAIN</span></td>
<td>{{acc[2]}}</td>
<td>{{acc[5] or 0}}</td>
<td>{{'正常' if acc[4]==0 else '禁用'}}</td>
<td><a href="/admin/emails/{{acc[0]}}">查看邮件</a></td>
</tr>
{% endfor %}
</table>
</div>
</div>
<div id="tab-emails" style="display:none">
<div class="card">
<h3>选择账号查看邮件</h3>
<select onchange="location.href='/admin/emails/'+this.value">
<option value="">-- 选择账号 --</option>
{% for acc in accounts %}
<option value="{{acc[0]}}">{{acc[1]}} ({{acc[5] or 0}} 封)</option>
{% endfor %}
</select>
</div>
</div>
</div>
<script>
function showTab(name){
document.querySelectorAll('.tab-content,.tab ~ div').forEach(e=>e.style.display='none');
document.querySelectorAll('.tab button').forEach(e=>e.classList.remove('active'));
document.getElementById('tab-'+name).style.display='block';
if(event.target)event.target.classList.add('active');
}
function filterTable(id){
var v=document.getElementById('search'+id).value.toLowerCase();
document.querySelectorAll('#'+id+'Table tr').forEach(function(r,i){if(i>0)r.style.display=r.textContent.toLowerCase().includes(v)?'':'none'});
}
</script></body></html>""".replace('DOMAIN', MAIL_DOMAIN)

EMAIL_LIST_HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>邮件</title>
<style>
*{box-sizing:border-box}
body{font-family:Arial;margin:0;background:#f0f2f5}
.header{background:#1a73e8;color:#fff;padding:16px 24px;display:flex;justify-content:space-between;align-items:center}
.header h2{margin:0;font-size:20px}
.header a{color:#fff;text-decoration:none}
.main{padding:24px;max-width:1100px;margin:0 auto}
.card{background:#fff;border-radius:8px;padding:24px;margin-bottom:16px;box-shadow:0 1px 4px rgba(0,0,0,.1)}
.search{width:100%;padding:10px;border:1px solid #ddd;border-radius:6px;margin-bottom:12px}
.email-item{padding:14px 16px;border-radius:6px;border:1px solid #eee;margin-bottom:10px;cursor:pointer;transition:.15s}
.email-item:hover{background:#f8f9fa;border-color:#1a73e8}
.email-item h4{margin:0 0 6px;font-size:15px;color:#333}
.email-item p{margin:0 8px 0 0;font-size:13px;color:#666;display:inline}
.unread{border-left:3px solid #1a73e8}
</style></head><body>
<div class="header">
<h2>{{account}}@DOMAIN ({{emails|length}} 封)</h2>
<a href="/admin">返回</a>
</div>
<div class="main">
<div class="card">
<input type="text" class="search" placeholder="搜索..." oninput="filterEmails(this.value)">
</div>
{% for email in emails %}
<div class="email-item {% if email[7]==0 %}unread{% endif %}" onclick="location.href='/admin/email/{{email[0]}}'">
<h4>{{email[1] or '(无主题)'}} {% if email[7]==0 %}New{% endif %}</h4>
<p>发件人: {{email[2]}}</p>
<p>日期: {{email[4]}}</p>
</div>
{% else %}
<div style="padding:40px;text-align:center;color:#999">暂无邮件</div>
{% endfor %}
</div>
<script>
function filterEmails(v){
v=v.toLowerCase();
document.querySelectorAll('.email-item').forEach(function(el){el.style.display=el.textContent.toLowerCase().includes(v)?'':'none'});
}
</script></body></html>""".replace('DOMAIN', MAIL_DOMAIN)

EMAIL_DETAIL_HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>邮件详情</title>
<style>
body{font-family:Arial;margin:0;background:#f0f2f5}
.header{background:#1a73e8;color:#fff;padding:16px 24px;display:flex;justify-content:space-between;align-items:center}
.header h2{margin:0;font-size:20px}
.header a{color:#fff;text-decoration:none}
.main{padding:24px;max-width:900px;margin:0 auto}
.card{background:#fff;border-radius:8px;padding:24px;box-shadow:0 1px 4px rgba(0,0,0,.1)}
.meta{display:flex;flex-wrap:wrap;gap:12px;margin-bottom:16px;padding-bottom:16px;border-bottom:1px solid #eee;font-size:14px}
.content{font-size:14px;line-height:1.7;white-space:pre-wrap;word-break:break-word;background:#f8f9fa;padding:16px;border-radius:6px;min-height:200px}
</style></head><body>
<div class="header">
<h2>{{email[1] or '(无主题)'}}</h2>
<a href="/admin/emails/{{uid}}">返回</a>
</div>
<div class="main">
<div class="card">
<div class="meta">
<div><span style="font-weight:600;color:#555">发件人:</span> {{email[2]}}</div>
<div><span style="font-weight:600;color:#555">收件人:</span> {{email[3]}}</div>
<div><span style="font-weight:600;color:#555">日期:</span> {{email[4]}}</div>
</div>
<div class="content">{{email[5] or '(无正文)'}}</div>
</div>
</div></body></html>"""

@app.route('/')
def root():
    if session.get('admin'):
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET','POST'])
def login():
    error = ''
    if request.method == 'POST':
        validate_csrf()
        if verify_admin(request.form['account'], request.form['password']):
            session['admin'] = request.form['account']
            return redirect(url_for('dashboard'))
        else:
            error = '账号或密码错误'
    return render_template_string(LOGIN_HTML, error=error)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/admin')
@app.route('/admin/')
@login_required
def dashboard():
    conn = get_db()
    cur = conn.cursor()
    cur.execute('SELECT id, account, name, is_admin, disabled, (SELECT COUNT(*) FROM user_email ue WHERE ue.user_id=user.id) FROM user ORDER BY id')
    accounts = cur.fetchall()
    conn.close()
    msg = request.args.get('msg', '')
    return render_template_string(DASHBOARD_HTML, accounts=accounts, msg=msg)

@app.route('/admin/create', methods=['POST'])
@login_required
def create_account():
    validate_csrf()
    prefix = request.form['prefix'].strip()
    count = min(int(request.form['count']), 100)
    password = request.form['password'].strip()
    conn = get_db()
    cur = conn.cursor()
    created = []
    errors = []
    for i in range(1, count+1):
        account = f'{prefix}{i}' if count > 1 else prefix
        pwd = password if password else secrets.token_hex(8)
        step1 = hashlib.md5((pwd + 'pmail').encode()).hexdigest()
        pw_hash = hashlib.md5((step1 + 'pmail2023').encode()).hexdigest()
        try:
            cur.execute('INSERT INTO user (account,name,password,is_admin,disabled) VALUES (?,?,?,0,0)',
                (account, account, pw_hash))
            created.append((account, pwd))
        except Exception as e:
            errors.append(f'{account}({str(e)[:40]})')
    conn.commit()
    conn.close()
    msg = f'成功创建 {len(created)} 个账号'
    if password == '' and created:
        pwd_list = '\n'.join([f'{a}: {p}' for a,p in created])
        msg += f'\n\n自动生成密码:\n{pwd_list}'
    if errors:
        msg += f'\n失败: {", ".join(errors)}'
    return redirect(url_for('dashboard', msg=msg))

@app.route('/admin/emails/<int:uid>')
@login_required
def view_emails(uid):
    conn = get_db()
    cur = conn.cursor()
    cur.execute('SELECT account FROM user WHERE id=?', (uid,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return 'User not found', 404
    account = row[0]
    cur.execute('''SELECT e.id, e.subject, e.from_address, e."to", e.send_date, e.text, e.html, ue.is_read
        FROM email e JOIN user_email ue ON e.id=ue.email_id
        WHERE ue.user_id=? ORDER BY e.create_time DESC LIMIT 200''', (uid,))
    emails = cur.fetchall()
    conn.close()
    return render_template_string(EMAIL_LIST_HTML, emails=emails, account=account, uid=uid)

@app.route('/admin/email/<int:eid>')
@login_required
def view_email(eid):
    conn = get_db()
    cur = conn.cursor()
    cur.execute('''SELECT e.id, e.subject, e.from_address, e."to", e.send_date, e.text, e.html, ue.is_read, ue.user_id
        FROM email e JOIN user_email ue ON e.id=ue.email_id WHERE e.id=? LIMIT 1''', (eid,))
    email = cur.fetchone()
    if not email:
        conn.close()
        return 'Email not found', 404
    cur.execute('UPDATE user_email SET is_read=1 WHERE user_id=? AND email_id=?', (email[8], email[0]))
    conn.commit()
    conn.close()
    return render_template_string(EMAIL_DETAIL_HTML, email=email, uid=email[8])

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8080))
    app.run(host='0.0.0.0', port=port, debug=False)
