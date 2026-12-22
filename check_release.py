"""Verify the encrypted hand-off on a clean install without printing credentials."""

import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

os.umask(0o077)
archive = Path(sys.argv[1])
code = Path(".private/owner-access.txt").read_text().strip()
check = """
import sys,json,sqlite3
from launcher import unpack
password=sys.stdin.read().strip()
unpack(password)
import app
with sqlite3.connect(app.DB) as db:
    email=db.execute('select email from users where owner=1').fetchone()[0]
    assert db.execute('select count(*) from users').fetchone()[0]==1
    for t in ('attempts','sessions','drafts','prefs'):
        assert not db.execute('select 1 from '+t).fetchone()
c=app.app.test_client()
def post(route,**body):
    return c.post('/api/'+route,json=body,headers={'X-Orbit':'1'})
assert c.get('/api/home').status_code==401
assert post('login',email=email,password=password).status_code==200
h=c.get('/api/home').json
assert len(h['papers'])==len(h['history'])==22
assert len(app.BANK)==1413
assert len(list((app.DATA/'bank').glob('*.png')))==2810
assert c.get('/static/vendor/ui.js').status_code==200
d=post('prepare',paper=h['papers'][0]['id'],subject='Physics').json['draft']
id=post('start',draft=d,ack=True).json['id']
a=c.get('/api/attempt/'+id).json
qid=a['ids'][0]
s=dict(current=qid,answers={qid:app.BANK[qid]['key']},pending={},review=[],visits=[])
assert c.get('/api/media/'+id+'/'+qid+'/q').status_code==200
assert len(c.get('/api/media/'+id+'/'+qid+'/views').json)==5
assert post('attempt/'+id,revision=0,state=s,submit=True).json['report']['score']==4
print('Verified package, owner login, full inventory, images and scoring')
"""
with tempfile.TemporaryDirectory(dir=Path("test-results").resolve()) as td:
    with zipfile.ZipFile(archive) as z:
        assert "Lakshya/.private/owner-access.txt" not in z.namelist()
        z.extractall(td)
    root = Path(td) / "Lakshya"
    exe = sys.executable
    if "--clean" in sys.argv:
        subprocess.run([exe, "-m", "venv", ".orbit-venv"], check=True, cwd=root)
        exe = root / ".orbit-venv/bin/python"
        subprocess.run(
            [exe, "-m", "pip", "install", "-q", "-r", "runtime.txt"],
            check=True,
            cwd=root,
        )
    subprocess.run([exe, "-c", check], check=True, cwd=root, text=True, input=code)
