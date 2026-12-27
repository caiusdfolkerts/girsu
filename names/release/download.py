"""Download the names release. Reuse verified files and resume interrupted transfers."""

import argparse
import hashlib
import shutil
import tempfile
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
URL = 'https://github.com/caiusdfolkerts/girsu/releases/download/names-v1.0.0/'
SEARCH = ('girsu-names.sqlite3.gz', 'girsu-name-sources.sqlite3.gz')


def checksums(file):
    entries = {}
    for line in (HERE / file).read_text(encoding='ascii').splitlines():
        digest, name = line.split()
        if Path(name).name != name or name in ('.', '..') or name in entries:
            raise ValueError(f'Unexpected file name {name}')
        entries[name] = digest
    return entries


def verify(path, expected):
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
            raise ValueError(f'Checksum mismatch for {path}. Move it aside and run again.')


def fetch(path, expected):
    if path.exists():
        verify(path, expected)
        return
    print('Downloading', path.name, flush=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        pending = Path(folder) / path.name
        with urlopen(URL + path.name, timeout=120) as response, pending.open('wb') as out:
            shutil.copyfileobj(response, out)
        verify(pending, expected)
        pending.rename(path)


def download(folder, name, expected, parts):
    path = folder / name
    pieces = [key for key in parts if key.startswith(name + '.part')]
    if path.exists() or not pieces:
        fetch(path, expected)
        return
    for part in pieces:
        fetch(folder / part, parts[part])
    print('Assembling', name, flush=True)
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        pending = Path(temp) / name
        with pending.open('wb') as out:
            for part in pieces:
                with (folder / part).open('rb') as stream:
                    shutil.copyfileobj(stream, out)
        verify(pending, expected)
        pending.rename(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--all', action='store_true', help='also download the optional rebuild inputs and exports')
    parser.add_argument('--output', type=Path, default=Path('..'))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    full = checksums('SHA256SUMS')
    parts = checksums('PARTS.sha256')
    for name in (full if args.all else SEARCH):
        download(args.output, name, full[name], parts)
        print('Verified', name)


if __name__ == '__main__':
    main()
