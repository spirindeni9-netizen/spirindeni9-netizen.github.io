import hashlib, json, os, pathlib, time, urllib.request, urllib.error, sys

TOKEN = [l.split('=',1)[1].strip() for l in open(os.path.expanduser('~/.dsh/.env')) if l.startswith('VERCEL_TOKEN=')][0]
TEAM = ''
BASE = 'https://api.vercel.com'
ROOT = pathlib.Path('.').resolve()

SKIP_DIRS = {'.vercel', '.taste-skill', 'data'}
SKIP_FILES = {'fonts.html', 'fonts2.html', 'AUDIT.md', 'COPY.md', 'package.json', 'AUDIT_SECURITY.md'}
SKIP_EXT = {'.ttf', '.otf'}
KEEP = {'assets/fonts/Caveat-700.ttf'}

def api(path, data=None, method='GET', raw=False, headers=None):
    h = {'Authorization': 'Bearer '+TOKEN}
    if headers: h.update(headers)
    body = data
    if data is not None and not raw and not isinstance(data,(bytes,bytearray)):
        body = json.dumps(data).encode(); h['Content-Type']='application/json'
    req = urllib.request.Request(BASE+path, data=body, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()

files=[]
for p in ROOT.rglob('*'):
    if not p.is_file(): continue
    rel = p.relative_to(ROOT).as_posix()
    if any(rel.startswith(d+'/') or rel==d for d in SKIP_DIRS): continue
    if rel in SKIP_FILES: continue
    if rel.endswith(('.ttf','.otf')) and rel not in KEEP: continue
    files.append((rel,p))

print('файлов к деплою:', len(files), 'вес:', round(sum(p.stat().st_size for _,p in files)/1024), 'КБ')
manifest=[]
for rel,p in files:
    data=p.read_bytes(); sha=hashlib.sha1(data).hexdigest()
    st,resp=api('/v2/files', data=data, method='POST', raw=True, headers={'x-vercel-digest':sha,'Content-Type':'application/octet-stream'})
    if st not in (200,201):
        print('upload fail', rel, st, resp[:120]); sys.exit(1)
    manifest.append({'file':rel,'sha':sha,'size':len(data)})

body={'name':'hellodoc-checkup','files':manifest,'target':'production','projectSettings':{'framework':None,'buildCommand':None,'outputDirectory':None,'installCommand':None}}
st,resp=api('/v13/deployments', data=body, method='POST')
print('deploy:', st, resp[:200])
if st not in (200,201):
    sys.exit(1)
d=json.loads(resp); did=d.get('id'); url=d.get('url')
print('id',did,'url',url)
for _ in range(60):
    st,r=api(f'/v13/deployments/{did}')
    j=json.loads(r); state=j.get('readyState') or j.get('status')
    if state in ('READY','ERROR','CANCELED'):
        print('state',state,'url',j.get('url')); break
    time.sleep(3)
