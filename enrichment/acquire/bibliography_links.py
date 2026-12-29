"""Check selected secondary bibliography URLs without retrieving publication files."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import datetime
import json
from pathlib import Path
import time
import urllib.parse

from enrichment.common import ROOT, compact, read
from .bibliography import landing_link
from .bibliography_collect import AGENT
from .robots import parse_robots

# These services have a separate, rate-limited acquisition process.
EXTERNAL_QUEUES = {'cdli.earth', 'bdtns.cesga.es', 'www.ebl.lmu.de', 'theses.hal.science'}
STOP = {401, 403, 429}
# A secondary link is optional. Respect explicit AI client restrictions as
# well as the rules for the user agent sent by the catalogue.
LINK_AGENTS = (AGENT, 'ChatGPT-User', 'GPTBot', 'OAI-SearchBot')


def targets(path):
    return sorted({link['url'] for row in read(path) for link in row.get('links', [])
                   if landing_link(link['url'])})


def today():
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def probe_url(value):
    # Keep the actual source URL alongside any HTTPS variant we checked.
    address = urllib.parse.urlsplit(value)
    if not landing_link(value) or address.port is not None:
        raise ValueError(f'Outside publication link scope {value!r}')
    return address._replace(scheme='https', fragment='').geturl()


def robots(session, host):
    """Fail closed on unavailable, redirected or oversized rules."""
    with session.get('https://' + host + '/robots.txt', allow_redirects=False,
                     stream=True, timeout=25) as response:
        code = response.status_code
        if code in (404, 410):
            return None, code, 6
        if code != 200:
            return None, code, None
        body = bytearray()
        for chunk in response.iter_content(chunk_size=8192):
            body += chunk
            if len(body) > 512 * 1024:
                return None, code, None
        if b'<html' in body.lower():
            return None, code, None
        policy = parse_robots(body)
        rate = policy.request_rate(AGENT)
        delay = max(6, policy.crawl_delay(AGENT) or 0, rate.seconds / rate.requests if rate else 0)
        return policy, code, delay


def inspect(session, address, delay):
    """Observe the first HTTP response. Do not follow redirects or read the body."""
    for method in ('HEAD', 'GET'):
        time.sleep(delay)
        with session.request(method, address, allow_redirects=False, stream=True,
                             timeout=30) as response:
            code = response.status_code
            if method == 'HEAD' and code in (405, 501):
                continue
            location = response.headers.get('Location')
            # Keep only the destination domain. Some publishers insert sessions
            # and temporary access keys in Location paths and query strings.
            host = urllib.parse.urlsplit(urllib.parse.urljoin(address, location)).hostname if location else None
            if 200 <= code < 300:
                state = 'responded'
            elif 300 <= code < 400:
                state = 'redirect'
            elif code in STOP:
                state = 'restricted'
            else:
                state = 'http_error'
            return compact(dict(
                status=state, method=method, http_status=code, redirect_host=host,
                media_type=response.headers.get('Content-Type', '').split(';')[0].strip()))


def check_host(session, host, urls):
    import requests
    policy = code = delay = None
    if host in EXTERNAL_QUEUES:
        skip = 'separate_queue'
    elif host == 'www.jstor.org':
        skip = 'metadata_only'
    else:
        try:
            policy, code, delay = robots(session, host)
            skip = None if delay else 'robots_unavailable'
        except requests.RequestException:
            skip = 'robots_unavailable'
    for original in urls:
        target = probe_url(original)
        reason = skip
        if policy and any(not policy.can_fetch(agent, target) for agent in LINK_AGENTS):
            reason = 'robots_disallow'
        row = compact(dict(url=original, date=today(), robots_http_status=code))
        if reason:
            row.update(status='skipped', reason=reason)
        else:
            if target != original:
                row['checked_url'] = target
            try:
                row.update(inspect(session, target, delay))
                if row['http_status'] in STOP or row['http_status'] >= 500:
                    skip = 'stopped_after_http_error'
            except requests.RequestException as exc:
                row.update(status='request_failed', reason=type(exc).__name__)
                skip = 'stopped_after_request_failure'
        yield row


def save(path, rows):
    data = dict(
        summary=dict(Counter(r['status'] for r in rows)),
        observations=sorted(rows, key=lambda x: x['url']))
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = path.with_suffix('.tmp')
    scratch.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + '\n',
                       encoding='utf-8')
    scratch.replace(path)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', type=Path, default=ROOT / 'evidence/bibliography.jsonl.gz')
    p.add_argument('--cache', type=Path, required=True, help='resumable private .json file')
    p.add_argument('--output', type=Path)
    p.add_argument('--fetch', action='store_true')
    args = p.parse_args()
    urls = targets(args.input)
    cached = (json.loads(args.cache.read_text(encoding='utf-8'))['observations']
              if args.cache.exists() else [])
    entries = {item['url']: item for item in cached}
    todo = defaultdict(list)
    for u in urls:
        if u not in entries:
            todo[urllib.parse.urlsplit(probe_url(u)).hostname].append(u)
    print(len(urls), 'unique source links,', sum(map(len, todo.values())), 'new')
    if args.fetch:
        import requests
        for host, group in sorted(todo.items()):
            with requests.Session() as session:
                session.headers['User-Agent'] = AGENT
                for row in check_host(session, host, group):
                    entries[row['url']] = row
                    save(args.cache, list(entries.values()))
                print(host, dict(Counter(entries[u]['status'] for u in group)), flush=True)
    if args.output:
        if any(u not in entries for u in urls):
            p.error('incomplete status cache. Run with --fetch after checking the host queues')
        save(args.output, [entries[u] for u in urls])


if __name__ == '__main__':
    main()
