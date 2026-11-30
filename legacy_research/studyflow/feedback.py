"""Local explicit feedback. Saved preferences do not magically retrain the offline model."""
import sqlite3
from pathlib import Path
from .demo import ROOT
DB = ROOT/'artifacts'/'feedback.sqlite3'

def initialize(path=DB):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(path) as c:
        c.execute('''CREATE TABLE IF NOT EXISTS feedback
           (student_id TEXT NOT NULL, resource_id TEXT NOT NULL, preference INTEGER NOT NULL,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY (student_id,resource_id))''')
    return path

def save(student_id,resource_id,preference,path=DB):
    if int(preference) not in (-1,1):raise ValueError('Feedback must be -1 or 1')
    initialize(path)
    with sqlite3.connect(path) as c:
        c.execute('INSERT OR REPLACE INTO feedback(student_id,resource_id,preference) VALUES (?,?,?)',
                  (str(student_id),str(resource_id),int(preference)))

def get(student_id,path=DB):
    initialize(path)
    with sqlite3.connect(path) as c:
        data=c.execute('SELECT resource_id,preference FROM feedback WHERE student_id=?',(str(student_id),)).fetchall()
    return dict(data)

def summary(path=DB):
    initialize(path)
    with sqlite3.connect(path) as c:
        rows=c.execute('SELECT preference,COUNT(*) FROM feedback GROUP BY preference').fetchall()
    return {int(k):int(v) for k,v in rows}
