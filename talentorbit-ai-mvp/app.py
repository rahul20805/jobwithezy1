"""TalentOrbit AI local MVP. Run: python app.py"""
from __future__ import annotations
import csv, hashlib, hmac, html, io, json, os, re, secrets, sqlite3, sys, tempfile
from datetime import datetime, timezone
from http import HTTPStatus
from urllib.parse import parse_qs
from wsgiref.simple_server import make_server

ROOT = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("TALENTORBIT_DB", os.path.join(ROOT, "talentorbit.db"))
SESSION_SECRET = os.environ.get("TALENTORBIT_SECRET", "change-this-before-public-deployment")

SCHEMA = '''
CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS profiles (user_id INTEGER PRIMARY KEY, name TEXT DEFAULT '', residence TEXT DEFAULT 'India', target_roles TEXT DEFAULT '', skills TEXT DEFAULT '', work_preference TEXT DEFAULT 'remote', resume_text TEXT DEFAULT '', FOREIGN KEY(user_id) REFERENCES users(id));
CREATE TABLE IF NOT EXISTS companies (id INTEGER PRIMARY KEY, name TEXT NOT NULL, country TEXT, domain TEXT, website TEXT, careers_url TEXT, source_url TEXT, provenance TEXT, verification_status TEXT DEFAULT 'lead', verified_at TEXT, UNIQUE(name, website));
CREATE TABLE IF NOT EXISTS opportunities (id INTEGER PRIMARY KEY, company_id INTEGER, title TEXT NOT NULL, category TEXT, remote TEXT DEFAULT 'unknown', india_eligible TEXT DEFAULT 'unknown', application_url TEXT, stipend TEXT, deadline TEXT, status TEXT DEFAULT 'lead', source_url TEXT, evidence TEXT, required_skills TEXT DEFAULT '', created_at TEXT NOT NULL, FOREIGN KEY(company_id) REFERENCES companies(id));
CREATE TABLE IF NOT EXISTS applications (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, opportunity_id INTEGER, company_name TEXT, role_title TEXT, status TEXT DEFAULT 'saved', notes TEXT DEFAULT '', applied_at TEXT, updated_at TEXT NOT NULL, FOREIGN KEY(user_id) REFERENCES users(id), FOREIGN KEY(opportunity_id) REFERENCES opportunities(id));
CREATE TABLE IF NOT EXISTS imports (id INTEGER PRIMARY KEY, filename TEXT, imported_at TEXT NOT NULL, rows_imported INTEGER, notes TEXT);
'''

def db():
    con = sqlite3.connect(DB_PATH); con.row_factory = sqlite3.Row; return con
def now(): return datetime.now(timezone.utc).isoformat()
def init_db():
    with db() as con: con.executescript(SCHEMA)
def pbkdf(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 180000)
    return salt.hex() + '$' + digest.hex()
def valid_password(password, stored):
    salt, digest = stored.split('$'); return hmac.compare_digest(pbkdf(password, bytes.fromhex(salt)).split('$')[1], digest)
def token(uid):
    data = str(uid); sig = hmac.new(SESSION_SECRET.encode(), data.encode(), hashlib.sha256).hexdigest(); return data + '.' + sig
def user_from(environ):
    cookies = dict(x.strip().split('=',1) for x in environ.get('HTTP_COOKIE','').split(';') if '=' in x)
    try:
        uid, sig = cookies.get('to_session','').split('.',1)
        if hmac.compare_digest(sig, hmac.new(SESSION_SECRET.encode(),uid.encode(),hashlib.sha256).hexdigest()): return int(uid)
    except ValueError: pass
    return None
def esc(x): return html.escape(str(x or ''))
def qs(environ): return {k:v[-1] for k,v in parse_qs(environ.get('QUERY_STRING','')).items()}
def form(environ):
    length=int(environ.get('CONTENT_LENGTH','0') or 0); raw=environ['wsgi.input'].read(length)
    return {k:v[-1] for k,v in parse_qs(raw.decode('utf-8'), keep_blank_values=True).items()}
def layout(title, body, uid=None):
    nav = '<a href="/">Home</a> <a href="/opportunities">Opportunities</a>'
    nav += ' <a href="/dashboard">Dashboard</a> <a href="/profile">Profile</a> <a href="/import">Import</a> <a href="/logout">Log out</a>' if uid else ' <a href="/login">Log in</a> <a href="/register">Create account</a>'
    return f'''<!doctype html><html><head><meta charset="utf-8"><title>{esc(title)} · TalentOrbit</title><style>body{{font-family:system-ui;max-width:1050px;margin:auto;padding:24px;background:#f6f8fb;color:#18212f}}nav{{display:flex;gap:16px;padding:12px 0;border-bottom:1px solid #d8dfeb}}a{{color:#1557b0}}.card,form{{background:#fff;padding:18px;margin:16px 0;border-radius:10px;box-shadow:0 1px 4px #dbe2ef}}input,textarea,select{{width:100%;box-sizing:border-box;padding:8px;margin:4px 0 12px}}button{{background:#1557b0;color:#fff;border:0;padding:9px 14px;border-radius:5px}}table{{border-collapse:collapse;width:100%;background:#fff}}th,td{{border:1px solid #dce3ee;padding:8px;text-align:left;vertical-align:top}}.badge{{padding:2px 7px;border-radius:8px;background:#e4edf9}}.warn{{background:#fff4d9;padding:10px;border-radius:6px}}</style></head><body><h1>TalentOrbit AI</h1><nav>{nav}</nav>{body}</body></html>'''
def response(start, body, status='200 OK', headers=()):
    data=body.encode(); start(status, [('Content-Type','text/html; charset=utf-8'),('Content-Length',str(len(data))),*headers]); return [data]
def redirect(start, where, headers=()): return response(start,'', '303 See Other',[('Location',where),*headers])
def require(environ,start):
    uid=user_from(environ)
    return uid or redirect(start,'/login')
def parse_resume(text):
    skills=['python','java','javascript','typescript','sql','machine learning','deep learning','pytorch','tensorflow','pandas','numpy','react','docker','aws','git','linux','data analysis','statistics']
    found=[s for s in skills if re.search(r'(?<!\w)'+re.escape(s)+r'(?!\w)',text,re.I)]
    return sorted(found)
def rank(profile, row):
    skills=set(x.strip().lower() for x in (profile['skills'] or '').split(',') if x.strip()) | set(parse_resume(profile['resume_text'] or ''))
    required=set(x.strip().lower() for x in (row['required_skills'] or '').split(',') if x.strip())
    overlap=len(skills & required); base=35+(55*overlap//max(1,len(required)))
    if (row['remote'] or '').lower()=='yes': base+=5
    return min(100,base), sorted(required-skills)
def app(environ,start):
    init_db(); path=environ.get('PATH_INFO','/'); method=environ['REQUEST_METHOD']; uid=user_from(environ)
    if path=='/logout': return redirect(start,'/', [('Set-Cookie','to_session=; Max-Age=0; Path=/; HttpOnly; SameSite=Lax')])
    if path=='/register':
        if method=='POST':
            f=form(environ); email=f.get('email','').strip().lower(); password=f.get('password','')
            if not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$',email) or len(password)<10: return response(start,layout('Register','<p class="warn">Use a valid email and a password of at least 10 characters.</p>'+register_form()))
            try:
                with db() as con:
                    cur=con.execute('INSERT INTO users(email,password_hash,created_at) VALUES(?,?,?)',(email,pbkdf(password),now())); con.execute('INSERT INTO profiles(user_id) VALUES(?)',(cur.lastrowid,)); new_id=cur.lastrowid
                return redirect(start,'/profile',[('Set-Cookie',f'to_session={token(new_id)}; Path=/; HttpOnly; SameSite=Lax')])
            except sqlite3.IntegrityError: return response(start,layout('Register','<p class="warn">That email already has an account.</p>'+register_form()))
        return response(start,layout('Register',register_form()))
    if path=='/login':
        if method=='POST':
            f=form(environ); row=db().execute('SELECT * FROM users WHERE email=?',(f.get('email','').strip().lower(),)).fetchone()
            if row and valid_password(f.get('password',''),row['password_hash']): return redirect(start,'/dashboard',[('Set-Cookie',f'to_session={token(row["id"])}; Path=/; HttpOnly; SameSite=Lax')])
            return response(start,layout('Log in','<p class="warn">Invalid email or password.</p>'+login_form()))
        return response(start,layout('Log in',login_form()))
    if path=='/':
        count=db().execute('SELECT count(*) FROM opportunities').fetchone()[0]
        return response(start,layout('Home',f'''<div class="card"><h2>Your global opportunity co-pilot</h2><p>Search evidence-backed leads, assess eligibility, track applications and prepare truthful outreach.</p><p><b>{count}</b> imported opportunities. Statuses and source links are shown on every listing.</p><p class="warn">This local MVP never claims a lead is active unless its imported status says verified_active.</p></div>''',uid))
    if path=='/profile':
        if not uid: return redirect(start,'/login')
        if method=='POST':
            f=form(environ)
            with db() as con: con.execute('UPDATE profiles SET name=?,residence=?,target_roles=?,skills=?,work_preference=?,resume_text=? WHERE user_id=?',(f.get('name',''),f.get('residence',''),f.get('target_roles',''),f.get('skills',''),f.get('work_preference','remote'),f.get('resume_text',''),uid))
            return redirect(start,'/dashboard')
        p=db().execute('SELECT * FROM profiles WHERE user_id=?',(uid,)).fetchone()
        return response(start,layout('Profile',profile_form(p),uid))
    if path=='/dashboard':
        if not uid: return redirect(start,'/login')
        con=db(); p=con.execute('SELECT * FROM profiles WHERE user_id=?',(uid,)).fetchone(); rows=con.execute('SELECT o.*,c.name company FROM opportunities o LEFT JOIN companies c ON c.id=o.company_id').fetchall(); ranked=sorted(((rank(p,r),r) for r in rows),key=lambda x:x[0][0],reverse=True)[:8]
        cards=''.join(f'<tr><td>{esc(r["company"] or "Unknown")}</td><td><a href="/opportunity?id={r["id"]}">{esc(r["title"])}</a></td><td>{score}%</td><td>{esc(", ".join(gaps) or "No recorded gaps")}</td></tr>' for ((score,gaps),r) in ranked) or '<tr><td colspan="4">Import the verified workbook or CSV to see recommendations.</td></tr>'
        apps=con.execute('SELECT status,count(*) n FROM applications WHERE user_id=? GROUP BY status',(uid,)).fetchall(); summary=', '.join(f'{esc(x["status"])}: {x["n"]}' for x in apps) or 'No saved applications yet.'
        return response(start,layout('Dashboard',f'<div class="card"><h2>Welcome, {esc(p["name"] or "there")}</h2><p>Skills found in résumé: {esc(", ".join(parse_resume(p["resume_text"] or "")) or "none yet")}</p><p>Application tracker: {summary}</p></div><h2>Eligibility-aware recommendations</h2><table><tr><th>Company</th><th>Opportunity</th><th>Match</th><th>Skill gaps</th></tr>{cards}</table>',uid))
    if path=='/opportunities':
        q=qs(environ); term=q.get('q',''); india=q.get('india',''); sql='SELECT o.*,c.name company FROM opportunities o LEFT JOIN companies c ON c.id=o.company_id WHERE 1=1'; vals=[]
        if term: sql+=' AND (o.title LIKE ? OR c.name LIKE ? OR o.required_skills LIKE ?)'; vals += ['%'+term+'%']*3
        if india: sql+=' AND o.india_eligible=?'; vals.append(india)
        rows=db().execute(sql+' ORDER BY o.id DESC LIMIT 250',vals).fetchall(); table=''.join(f'<tr><td>{esc(r["company"])}</td><td><a href="/opportunity?id={r["id"]}">{esc(r["title"])}</a></td><td>{esc(r["remote"])}</td><td>{esc(r["india_eligible"])}</td><td><span class="badge">{esc(r["status"])}</span></td></tr>' for r in rows) or '<tr><td colspan="5">No matching records.</td></tr>'
        return response(start,layout('Opportunities',f'<form method="get"><input name="q" placeholder="Role, company or skill" value="{esc(term)}"><select name="india"><option value="">Any India eligibility</option><option value="yes" {"selected" if india=="yes" else ""}>Explicitly eligible</option><option value="unknown" {"selected" if india=="unknown" else ""}>Unknown</option></select><button>Search</button></form><table><tr><th>Company</th><th>Role</th><th>Remote</th><th>India eligible</th><th>Status</th></tr>{table}</table>',uid))
    if path=='/opportunity':
        oid=qs(environ).get('id','0'); r=db().execute('SELECT o.*,c.name company,c.website,c.careers_url,c.provenance FROM opportunities o LEFT JOIN companies c ON c.id=o.company_id WHERE o.id=?',(oid,)).fetchone()
        if not r: return response(start,layout('Not found','<p>Opportunity not found.</p>',uid),'404 Not Found')
        p=db().execute('SELECT * FROM profiles WHERE user_id=?',(uid,)).fetchone() if uid else None; score,gaps=rank(p,r) if p else (None,[])
        apply=f'<form method="post" action="/track"><input type="hidden" name="opportunity_id" value="{r["id"]}"><input name="status" value="saved"><textarea name="notes" placeholder="Private notes"></textarea><button>Save to tracker</button></form>' if uid else '<p><a href="/login">Log in</a> to track this opportunity.</p>'
        outreach=make_outreach(p,r) if p else ''
        return response(start,layout(r['title'],f'<div class="card"><h2>{esc(r["title"])}</h2><p><b>{esc(r["company"] or "Unknown company")}</b> · {esc(r["category"])} · Status: <span class="badge">{esc(r["status"])}</span></p><p>Remote: {esc(r["remote"])} · Explicit India eligibility: {esc(r["india_eligible"])}</p><p>Required skills: {esc(r["required_skills"])}</p><p>Evidence: {esc(r["evidence"])}<br>Provenance: {esc(r["provenance"])}<br>{link('Application',r['application_url'])} {link('Source',r['source_url'])}</p>{('<p><b>Match: '+str(score)+'%</b>; gaps: '+esc(', '.join(gaps) or 'none recorded')+'</p>') if p else ''}</div>{apply}{outreach}',uid))
    if path=='/track' and method=='POST':
        if not uid: return redirect(start,'/login')
        f=form(environ); r=db().execute('SELECT o.title,c.name company FROM opportunities o LEFT JOIN companies c ON c.id=o.company_id WHERE o.id=?',(f.get('opportunity_id'),)).fetchone()
        with db() as con: con.execute('INSERT INTO applications(user_id,opportunity_id,company_name,role_title,status,notes,updated_at) VALUES(?,?,?,?,?,?,?)',(uid,f.get('opportunity_id'),r['company'],r['title'],f.get('status','saved'),f.get('notes',''),now()))
        return redirect(start,'/dashboard')
    if path=='/import':
        if not uid: return redirect(start,'/login')
        if method=='POST':
            f=form(environ); payload=f.get('csv',''); name=f.get('filename','manual.csv')
            try: n=import_csv(payload,name); message=f'<p>Imported {n} rows. Existing company URLs/names are de-duplicated.</p>'
            except Exception as e: message=f'<p class="warn">Import failed: {esc(e)}</p>'
            return response(start,layout('Import',message+import_form(),uid))
        return response(start,layout('Import',import_form(),uid))
    return response(start,layout('Not found','<p>Not found.</p>',uid),'404 Not Found')
def link(label,url): return f'<a href="{esc(url)}" rel="noreferrer">{label}</a>' if url else ''
def register_form(): return '<form method="post"><h2>Create account</h2><label>Email<input name="email" type="email" required></label><label>Password<input name="password" type="password" minlength="10" required></label><button>Create account</button></form>'
def login_form(): return '<form method="post"><h2>Log in</h2><label>Email<input name="email" type="email" required></label><label>Password<input name="password" type="password" required></label><button>Log in</button></form>'
def profile_form(p): return f'<form method="post"><h2>Your career profile</h2><label>Name<input name="name" value="{esc(p["name"])}"></label><label>Residence<input name="residence" value="{esc(p["residence"])}"></label><label>Target roles (comma separated)<input name="target_roles" value="{esc(p["target_roles"])}"></label><label>Skills (comma separated)<input name="skills" value="{esc(p["skills"])}"></label><label>Work preference<select name="work_preference"><option value="remote">Remote</option><option value="hybrid">Hybrid</option><option value="onsite">On-site</option></select></label><label>Résumé text (paste extracted text; factual content only)<textarea name="resume_text" rows="10">{esc(p["resume_text"])}</textarea></label><button>Save profile</button></form>'
def import_form(): return '''<div class="card"><h2>Import workbook export</h2><p>Paste CSV exported from the existing Excel workbook. Required: <code>company,title</code>. Supported optional columns: country, domain, website, careers_url, source_url, provenance, verification_status, verified_at, category, remote, india_eligible, application_url, stipend, deadline, status, evidence, required_skills.</p><p class="warn">Use only source-backed records. “lead” and “unknown” are retained; no record is upgraded automatically.</p></div><form method="post"><label>Filename<input name="filename" value="batch4-export.csv"></label><label>CSV content<textarea name="csv" rows="16" required></textarea></label><button>Import CSV</button></form>'''
def import_csv(payload, filename):
    rows=list(csv.DictReader(io.StringIO(payload))); needed={'company','title'}
    if not rows or not needed.issubset(set(rows[0])): raise ValueError('CSV must have company and title headers.')
    n=0
    with db() as con:
        for r in rows:
            if not r.get('company','').strip() or not r.get('title','').strip(): continue
            website=r.get('website','').strip(); existing=con.execute('SELECT id FROM companies WHERE name=? AND website=?',(r['company'].strip(),website)).fetchone()
            if existing: cid=existing[0]
            else:
                cur=con.execute('INSERT INTO companies(name,country,domain,website,careers_url,source_url,provenance,verification_status,verified_at) VALUES(?,?,?,?,?,?,?,?,?)',(r['company'].strip(),r.get('country',''),r.get('domain',''),website,r.get('careers_url',''),r.get('source_url',''),r.get('provenance','Imported workbook'),r.get('verification_status','lead'),r.get('verified_at',''))); cid=cur.lastrowid
            con.execute('INSERT INTO opportunities(company_id,title,category,remote,india_eligible,application_url,stipend,deadline,status,source_url,evidence,required_skills,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(cid,r['title'].strip(),r.get('category',''),r.get('remote','unknown'),r.get('india_eligible','unknown'),r.get('application_url',''),r.get('stipend',''),r.get('deadline',''),r.get('status','lead'),r.get('source_url',''),r.get('evidence',''),r.get('required_skills',''),now())); n+=1
        con.execute('INSERT INTO imports(filename,imported_at,rows_imported,notes) VALUES(?,?,?,?)',(filename,now(),n,'CSV import'))
    return n
def make_outreach(p,r):
    if not p: return ''
    skills=', '.join(parse_resume(p['resume_text'] or '') or [x.strip() for x in (p['skills'] or '').split(',') if x.strip()][:4]) or 'relevant technical skills'
    body=f'''<div class="card"><h3>Truthful outreach draft</h3><textarea rows="9" readonly>Subject: Interest in {r['title']} at {r['company'] or 'your team'}

Hello,

I’m {p['name'] or '[your name]'}, based in {p['residence'] or '[location]'}. I’m interested in the {r['title']} opportunity. My relevant skills include {skills}.

I reviewed the public opportunity information and would value the chance to discuss whether my background fits the team’s needs. I can share my résumé and relevant project links.

Best regards,
{p['name'] or '[your name]'}</textarea><p>This is a draft only—verify recipient, role status, and application instructions before sending.</p></div>'''
    return body
if __name__=='__main__':
    init_db(); port=int(os.environ.get('PORT','8000')); print(f'TalentOrbit running at http://127.0.0.1:{port}'); make_server('127.0.0.1',port,app).serve_forever()
