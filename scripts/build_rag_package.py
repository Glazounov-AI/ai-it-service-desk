"""Export only approved integration materials, never secrets or databases."""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def build(output):
    manifest = json.loads((ROOT / 'integration-manifest.json').read_text(encoding='utf-8'))
    paths = [*ROOT.glob('profiles/*.json'), *ROOT.glob('knowledge-base/documents/*.md'), ROOT / 'prompts/system-prompt.md', ROOT / 'generation/profiles/it_service_desk_classifier.json', ROOT / 'generation/prompt.md', ROOT / 'generation/schema.json', ROOT / 'generation/profiles/it_service_desk_semantic.json', ROOT / 'generation/semantic-prompt.md', ROOT / 'generation/semantic-schema.json']
    files = {p.relative_to(ROOT).as_posix(): p.read_bytes() for p in paths}
    manifest['files'] = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED) as z:
        for name, data in sorted(files.items()):
            z.writestr(name, data)
        z.writestr('manifest.json', json.dumps(manifest, indent=2))

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    build(parser.parse_args().output)
