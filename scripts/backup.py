import sqlite3, pathlib, datetime
root=pathlib.Path(__file__).resolve().parents[1]
path=root/'backend/studyforge.db'
if path.exists():
    backup=root/'backups'/('studyforge-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.db')
    backup.parent.mkdir(exist_ok=True)
    with sqlite3.connect(path) as src, sqlite3.connect(backup) as dest:
        src.backup(dest)
        # External metadata is disposable and subject to provider retention
        # limits. Keep study data in snapshots, never archive API caches.
        if dest.execute("select name from sqlite_master where type='table' and name='resource_cache'").fetchone():
            dest.execute('delete from resource_cache')
            dest.commit()
        print('Database backup:',backup)
        print('Documents:', src.execute('select id,title,demo from documents').fetchall())
        print('Quiz records:', src.execute('select id,document_id from quizzes').fetchall())
