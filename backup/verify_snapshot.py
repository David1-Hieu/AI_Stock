"""Verify this clone without loading a pickle checkpoint or contacting a provider."""
import hashlib,json,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
manifest=json.loads((root/'backup/included-manifest.json').read_text(encoding='utf-8'))
errors=[]
for row in manifest:
 p=root/row['path']
 if not p.is_file():errors.append(row['path']+': missing');continue
 with p.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
 if actual!=row['sha256']:errors.append(row['path']+': checksum mismatch (run git lfs pull for large assets)')
print('Checked',len(manifest),'files;',len(errors),'errors')
for error in errors:print(error)
sys.exit(bool(errors))
