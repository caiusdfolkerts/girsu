"""Checked access to CDLI's pinned August 2022 Git LFS objects."""

from __future__ import annotations

import bz2
from dataclasses import dataclass
import gzip
import hashlib
from pathlib import Path
import ssl
import tempfile
from urllib.request import Request, urlopen

REVISION = 'd66b12b065af39a57d640576b4c7e098db5dac7f'
MEDIA = f'https://media.githubusercontent.com/media/cdli-gh/data/{REVISION}/'
AGENT = 'GirsuCatalogue/1.0 (+https://github.com/caiusdfolkerts/girsu)'


def open_source(path):
    """The local representation is arbitrary. Verify the decompressed bytes."""
    path = Path(path)
    return {'.gz': gzip.open, '.bz2': bz2.open}.get(path.suffix, open)(path, 'rb')


@dataclass(frozen=True)
class Source:
    name: str
    size: int
    sha256: str

    @property
    def url(self):
        return MEDIA + self.name

    def check(self, stream, destination=None):
        """Refuse mutable revisions, truncated downloads, HTML and LFS pointers."""
        digest = hashlib.sha256()
        size = 0
        while chunk := stream.read(1024 * 512):
            size += len(chunk)
            if size > self.size:
                raise ValueError(f'Unexpected file size for {self.name}')
            digest.update(chunk)
            if destination is not None:
                destination.write(chunk)
        if size != self.size or digest.hexdigest() != self.sha256:
            raise ValueError(f'Git LFS checksum failed for {self.name}')

    def obtain(self, path, *, fetch=False):
        """Use a verified file or stream one download into the external cache."""
        path = Path(path)
        if path.exists() or not fetch:
            with open_source(path) as local:
                self.check(local)
            return path
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            partial = Path(tmp.name)
        try:
            request = Request(self.url, headers={'User-Agent': AGENT, 'Accept-Encoding': 'identity'})
            context = ssl.create_default_context()
            if not context.get_ca_certs():
                # Some Python distributions ship without a populated CA store.
                import certifi
                context.load_verify_locations(certifi.where())
            with urlopen(request, timeout=180, context=context) as stream, partial.open('wb') as raw:
                if path.suffix == '.bz2':
                    with bz2.BZ2File(raw, 'wb') as out:
                        self.check(stream, out)
                elif path.suffix == '.gz':
                    with gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as out:
                        self.check(stream, out)
                else:
                    self.check(stream, raw)
            partial.replace(path)
        finally:
            partial.unlink(missing_ok=True)
        return path


CATALOGUE = Source('cdli_cat.csv', 154768722,
                   '2e3232f75325b61c4d1e788d4d8c074c6230a947aed422110f9f35a6e353d09c')
ATF = Source('cdliatf_unblocked.atf', 86897831,
             '2896ec253767fa07fcaa5424af6fc25d6a047dc30b99c95f99d57ce75384d836')
