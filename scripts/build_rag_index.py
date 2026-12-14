"""Validate the curated source index (does not overwrite verified citations)."""
import json
from pathlib import Path
p=Path('backend/knowledge/index.json')
rows=json.loads(p.read_text(encoding='utf-8'))
assert all(r.get('source') and r.get('url') and r.get('text') and (r.get('page') or r.get('article')) for r in rows)
print(f'Validated {len(rows)} cited passages: {p}')
