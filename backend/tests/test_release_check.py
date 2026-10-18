import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('release_check',Path(__file__).resolve().parents[2]/'scripts'/'release_check.py')
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


def test_release_paths_exclude_private_material_and_keep_templates():
    for path in ('backend/.env.production','uploads/lecture.PDF','.audit/private.png','backend/notes.sqlite3','backups/studyforge.db'):
        assert release.private_path(path)
    assert not release.private_path('backend/.env.example')
    assert not release.private_path('backend/app/services/demo.py')


def test_credential_detection_reports_only_lines():
    fake = ('ghp_' + 'Z'*36).encode()
    assert release.secret_lines(b'first line\n'+fake) == [2]
    assert release.secret_lines(b'NEBIUS_API_KEY=\nYOUTUBE_API_KEY=') == []
