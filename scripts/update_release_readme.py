"""Add the local release instructions without replacing the existing attribution."""
from pathlib import Path
import tempfile
ROOT=Path(__file__).resolve().parents[1]
MARKER='<!-- scoutiq-local-release-preparation -->'
BLOCK='''## Windows installation (full release candidate)

Extract the local release ZIP to a new writable folder. Install 64-bit Python 3.14 if needed, run `Setup.bat` once (internet required for pip), then double-click `Launch_ScoutIQ.bat`. The application runs locally in your browser. No PostgreSQL server, Ollama or model training is needed at runtime. See [installation and clean-install testing](docs/RELEASE_INSTALL.md).

The full local test archive includes the 25 audited runtime artifacts, including the matching deterministic report catalogue; it excludes private recruitment workspaces, raw inputs and unvalidated AI drafts. A plain Git checkout does not contain these ignored data files. Public redistribution rights remain subject to the limitations in [DATA_LICENSE.md](DATA_LICENSE.md).

<!-- scoutiq-local-release-preparation -->

'''

def main():
    path=ROOT/'README.md'; raw=path.read_bytes(); text=raw.decode('utf-8-sig'); normalized=text.replace('\r\n','\n')
    if MARKER in normalized: print('README already updated.'); return
    anchor='## Running locally (development checkout)'
    if normalized.count(anchor)!=1 or '## Data attribution' not in normalized or '## License' not in normalized:
        raise ValueError('Unexpected README; no changes made.')
    result=normalized.replace(anchor,BLOCK+anchor,1)
    if b'\r\n' in raw: result=result.replace('\n','\r\n')
    backup=Path(tempfile.mkdtemp(prefix='scoutiq_readme_backup_'))/'README.md'; backup.write_bytes(raw)
    temp=path.with_suffix('.md.tmp')
    try:
        temp.write_bytes(result.encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8')); temp.replace(path)
    finally: temp.unlink(missing_ok=True)
    print(f'Updated README; backup: {backup}')
if __name__=='__main__': main()
