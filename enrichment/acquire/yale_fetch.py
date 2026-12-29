"""Replay public Yale IIIF and Sketchfab JSON. Only --fetch may use the network."""
from __future__ import annotations

import gzip
import json
from pathlib import Path
import time
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

MANIFESTS = 'https://manifests.collections.yale.edu/ypm/nat/'
SKETCHFAB = 'https://api.sketchfab.com/v3/'
AGENT = 'GirsuCatalog/1.0 (academic metadata research)'


class Metadata:
    def __init__(self, path, fetch=False):
        self.path = Path(path)
        self.fetch = fetch
        self.rules = {}
        self.next_request = 0

    def _remote(self, url):
        import requests

        headers = {'User-Agent': AGENT}
        domain = urlsplit(url).netloc
        if domain not in self.rules:
            rules = RobotFileParser()
            policy = requests.get(f'https://{domain}/robots.txt', headers=headers,
                                  timeout=30, allow_redirects=False)
            if policy.is_redirect and policy.headers['Location'] == 'https://sketchfab.com/robots.txt':
                policy = requests.get(policy.headers['Location'], headers=headers,
                                      timeout=30, allow_redirects=False)
            if policy.status_code == 200 and '<html' not in policy.text[:100].lower():
                rules.parse(policy.text.splitlines())
            elif policy.status_code in {404, 410}:
                rules.parse([])
            else:
                raise PermissionError(f'Check robots.txt for {domain} ({policy.status_code})')
            self.rules[domain] = rules
            self.next_request = time.monotonic() + max(5, rules.crawl_delay(AGENT) or 0)
        rules = self.rules[domain]
        if not rules.can_fetch(AGENT, url):
            raise PermissionError(url)
        time.sleep(max(0, self.next_request - time.monotonic()))
        response = requests.get(url, headers=headers, timeout=45, allow_redirects=False)
        if response.status_code != 200:
            raise RuntimeError(f'Stopped at {url} ({response.status_code})')
        self.next_request = time.monotonic() + max(5, rules.crawl_delay(AGENT) or 0)
        return response

    def load(self, name, url):
        if not name.isalnum() or not url.startswith((MANIFESTS, SKETCHFAB)):
            raise ValueError(f'Unexpected metadata key or URL: {name} {url}')
        data = self.path / (name + '.gz')
        meta = self.path / (name + '.meta')
        if not data.exists() and self.fetch:
            response = self._remote(url)
            json.loads(response.content)
            self.path.mkdir(exist_ok=True, parents=True)
            data.write_bytes(gzip.compress(response.content, mtime=0))
            meta.write_text('\n'.join((url, '200', '-', response.headers.get('Content-Type', ''),
                                       response.headers.get('Date', ''))), encoding='utf-8')
        if meta.read_text(encoding='utf-8').splitlines()[:2] != [url, '200']:
            raise ValueError(f'Cache does not match {url}')
        with gzip.open(data) as f:
            return json.load(f)
