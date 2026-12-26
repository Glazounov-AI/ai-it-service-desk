import hashlib, json, zipfile, runpy
from pathlib import Path

def test_integration_delivery(tmp_path):
    root = Path(__file__).resolve().parents[1]
    build = runpy.run_path(str(root / 'scripts/build_rag_package.py'))['build']
    target = tmp_path / 'package.zip'
    build(target)
    with zipfile.ZipFile(target) as z:
        m = json.loads(z.read('manifest.json'))
        assert m['package_version'] == '1.3.0'
        assert set(z.namelist()) == set(m['files']) | {'manifest.json'}
        for name, digest in m['files'].items():
            assert hashlib.sha256(z.read(name)).hexdigest() == digest
        for name in ('generation/profiles/it_service_desk_semantic.json', 'generation/semantic-prompt.md', 'generation/semantic-schema.json'):
            assert z.read(name) == (root / name).read_bytes()
