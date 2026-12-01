"""SQLite schema and access helper for local StudyFlow. Every private record has owner_id."""
import os, sqlite3, contextlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DB_PATH=Path(os.environ.get('STUDYFLOW_DB',ROOT/'data'/'studyflow.sqlite3'))
DB_PATH.parent.mkdir(parents=True,exist_ok=True)

SCHEMA='''
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE COLLATE NOCASE, password_hash TEXT NOT NULL, timezone TEXT NOT NULL DEFAULT 'America/Los_Angeles', created_at TEXT NOT NULL, is_demo INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS auth_tokens(token_hash TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS subjects(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,name TEXT NOT NULL,code TEXT NOT NULL,created_at TEXT NOT NULL, UNIQUE(owner_id,code));
CREATE TABLE IF NOT EXISTS topics(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,subject_id TEXT NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,name TEXT NOT NULL,description TEXT NOT NULL DEFAULT '',sort_order INTEGER NOT NULL DEFAULT 0, UNIQUE(subject_id,name));
CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,subject_id TEXT NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,title TEXT NOT NULL,document_type TEXT NOT NULL,version INTEGER NOT NULL,stored_path TEXT NOT NULL,render_path TEXT,processing_status TEXT NOT NULL,created_at TEXT NOT NULL,provenance TEXT NOT NULL, UNIQUE(owner_id,subject_id,title,version));
CREATE TABLE IF NOT EXISTS sections(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,topic_id TEXT REFERENCES topics(id) ON DELETE SET NULL,section_no INTEGER NOT NULL,title TEXT NOT NULL,content TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_sections_doc ON sections(document_id);
CREATE VIRTUAL TABLE IF NOT EXISTS sections_fts USING fts5(content,section_id UNINDEXED,owner_id UNINDEXED);
CREATE TRIGGER IF NOT EXISTS sections_fts_insert AFTER INSERT ON sections BEGIN
 INSERT INTO sections_fts(content,section_id,owner_id) VALUES(new.content,new.id,new.owner_id);
END;
CREATE TRIGGER IF NOT EXISTS sections_fts_delete AFTER DELETE ON sections BEGIN
 DELETE FROM sections_fts WHERE section_id=old.id;
END;
CREATE TRIGGER IF NOT EXISTS sections_fts_update AFTER UPDATE ON sections BEGIN
 DELETE FROM sections_fts WHERE section_id=old.id;
 INSERT INTO sections_fts(content,section_id,owner_id) VALUES(new.content,new.id,new.owner_id);
END;
CREATE TABLE IF NOT EXISTS topic_suggestions(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,title TEXT NOT NULL,selected INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS questions(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,subject_id TEXT NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,topic_id TEXT REFERENCES topics(id) ON DELETE SET NULL,kind TEXT NOT NULL,question TEXT NOT NULL,options_json TEXT NOT NULL,correct_json TEXT NOT NULL,explanation TEXT NOT NULL,difficulty TEXT NOT NULL,section_id TEXT REFERENCES sections(id) ON DELETE SET NULL,provenance TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS quiz_attempts(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,subject_id TEXT NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,mode TEXT NOT NULL,status TEXT NOT NULL,started_at TEXT NOT NULL,submitted_at TEXT, question_ids TEXT NOT NULL,score REAL,points REAL,possible REAL);
CREATE TABLE IF NOT EXISTS quiz_answers(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,attempt_id TEXT NOT NULL REFERENCES quiz_attempts(id) ON DELETE CASCADE,question_id TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,answer_json TEXT NOT NULL,correct INTEGER,points REAL NOT NULL,review_status TEXT NOT NULL,feedback TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS quiz_drafts(attempt_id TEXT PRIMARY KEY REFERENCES quiz_attempts(id) ON DELETE CASCADE,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,answers_json TEXT NOT NULL,updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,subject_id TEXT NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,topic_id TEXT REFERENCES topics(id) ON DELETE SET NULL,title TEXT NOT NULL,task_type TEXT NOT NULL DEFAULT 'revision',due_date TEXT,planned_minutes INTEGER NOT NULL,estimated_minutes INTEGER,status TEXT NOT NULL DEFAULT 'not_started',priority INTEGER NOT NULL DEFAULT 3,completed_at TEXT,created_at TEXT NOT NULL,provenance TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS time_entries(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,entry_type TEXT NOT NULL,minutes INTEGER NOT NULL,occurred_at TEXT NOT NULL,updated_at TEXT);
CREATE TABLE IF NOT EXISTS guided_revision_sessions(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,subject_id TEXT NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,topic_id TEXT NOT NULL REFERENCES topics(id) ON DELETE CASCADE,status TEXT NOT NULL,planned_minutes INTEGER NOT NULL,actual_minutes INTEGER,started_at TEXT NOT NULL,completed_at TEXT,linked_time_entry_id TEXT);
CREATE TABLE IF NOT EXISTS request_idempotency(owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,operation TEXT NOT NULL,idempotency_key TEXT NOT NULL,payload_hash TEXT NOT NULL,response_json TEXT NOT NULL,PRIMARY KEY(owner_id,operation,idempotency_key));
CREATE TABLE IF NOT EXISTS audit_log(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL,entity TEXT NOT NULL,entity_id TEXT NOT NULL,field TEXT NOT NULL,old_value TEXT,new_value TEXT,changed_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS availability(owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,weekday INTEGER NOT NULL,available_minutes INTEGER NOT NULL,PRIMARY KEY(owner_id,weekday));
CREATE TABLE IF NOT EXISTS resources(id TEXT PRIMARY KEY,code TEXT NOT NULL,topic_name TEXT NOT NULL,title TEXT NOT NULL,description TEXT NOT NULL,kind TEXT NOT NULL,level TEXT NOT NULL,relative_path TEXT,provenance TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS interactions(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,resource_id TEXT NOT NULL REFERENCES resources(id),action TEXT NOT NULL,at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings(owner_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,email_opt_in INTEGER NOT NULL DEFAULT 0,frequency TEXT NOT NULL DEFAULT 'daily',send_time TEXT NOT NULL DEFAULT '08:00',quiet_start TEXT NOT NULL DEFAULT '22:00',quiet_end TEXT NOT NULL DEFAULT '07:00',daily_goal INTEGER NOT NULL DEFAULT 90,revision_minutes INTEGER NOT NULL DEFAULT 20,quiz_difficulty TEXT NOT NULL DEFAULT 'mixed',learning_style TEXT NOT NULL DEFAULT 'step_by_step');
CREATE TABLE IF NOT EXISTS chats(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,subject_id TEXT NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,role TEXT NOT NULL,content TEXT NOT NULL,citations_json TEXT NOT NULL,created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS notes(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,subject_id TEXT NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,title TEXT NOT NULL,content TEXT NOT NULL,created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS short_links(token_hash TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,expires_at TEXT NOT NULL,auth_token_hash TEXT);
CREATE TABLE IF NOT EXISTS deliveries(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,kind TEXT NOT NULL,send_date TEXT NOT NULL,status TEXT NOT NULL,created_at TEXT NOT NULL,UNIQUE(owner_id,kind,send_date));
'''

@contextlib.contextmanager
def connection():
    conn=sqlite3.connect(DB_PATH,timeout=20)
    conn.row_factory=sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    conn.execute('PRAGMA busy_timeout=10000')
    try:
        yield conn
        conn.commit()
    except:
        conn.rollback()
        raise
    finally:
        conn.close()

def init():
    with connection() as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.executescript(SCHEMA)
        time_cols={x[1] for x in c.execute('PRAGMA table_info(time_entries)').fetchall()}
        for key,typ in [('started_at','TEXT'),('ended_at','TEXT'),('occurred_on','TEXT'),('source_revision_id','TEXT')]:
            if key not in time_cols:c.execute(f'ALTER TABLE time_entries ADD COLUMN {key} {typ}')
        c.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_time_revision ON time_entries(source_revision_id) WHERE source_revision_id IS NOT NULL')
        cols=[x[1] for x in c.execute('PRAGMA table_info(short_links)').fetchall()]
        if 'auth_token_hash' not in cols:c.execute('ALTER TABLE short_links ADD COLUMN auth_token_hash TEXT')
        # v1.3 additive migrations: existing student data, attempts and paths remain intact.
        for table, additions in {
            'topics':[('archived_at','TEXT'),('chapter',"TEXT NOT NULL DEFAULT ''")],
            'documents':[('document_group_id','TEXT'),('upload_kind',"TEXT NOT NULL DEFAULT 'lecture'")],
        }.items():
            existing={x[1] for x in c.execute(f'PRAGMA table_info({table})')}
            for name, typ in additions:
                if name not in existing:c.execute(f'ALTER TABLE {table} ADD COLUMN {name} {typ}')
        families={}
        for d in c.execute('SELECT id,owner_id,subject_id,title,document_group_id FROM documents ORDER BY created_at,version,id').fetchall():
            key=(d['owner_id'],d['subject_id'],d['title'].casefold())
            family=families.setdefault(key,d['document_group_id'] or d['id'])
            if not d['document_group_id']:
                c.execute('UPDATE documents SET document_group_id=? WHERE id=?',(family,d['id']))
        c.execute('CREATE INDEX IF NOT EXISTS idx_docs_group ON documents(owner_id,document_group_id,version)')
        c.execute('CREATE TABLE IF NOT EXISTS assignment_document_tasks(document_group_id TEXT PRIMARY KEY,owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,subject_id TEXT NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,task_id TEXT NOT NULL UNIQUE REFERENCES tasks(id) ON DELETE CASCADE,created_at TEXT NOT NULL)')
        c.execute('CREATE INDEX IF NOT EXISTS idx_assignment_task_owner ON assignment_document_tasks(owner_id,subject_id)')
        c.execute("""CREATE TABLE IF NOT EXISTS recommendation_exposures(
          id TEXT PRIMARY KEY, owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          resource_id TEXT NOT NULL REFERENCES resources(id),surface TEXT NOT NULL,
          request_id TEXT NOT NULL,shown_at TEXT NOT NULL,
          UNIQUE(owner_id,request_id,resource_id))""")
        c.execute('CREATE INDEX IF NOT EXISTS idx_exposures_owner ON recommendation_exposures(owner_id,shown_at)')
        # In-place index backfill for databases created before FTS5 was enabled.
        c.execute('INSERT INTO sections_fts(content,section_id,owner_id) SELECT s.content,s.id,s.owner_id FROM sections s WHERE NOT EXISTS (SELECT 1 FROM sections_fts f WHERE f.section_id=s.id)')

def row(c,sql,args=()):
    found=c.execute(sql,args).fetchone()
    return dict(found) if found else None

def rows(c,sql,args=()):
    return [dict(r) for r in c.execute(sql,args).fetchall()]
