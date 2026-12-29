"""Rate-limited public metadata and scan requests with per-host policies."""
import time
from urllib.parse import urljoin, urlsplit

import requests

if __package__:
    from .robots import parse_robots
else:
    from robots import parse_robots

USER_AGENT = "GirsuCatalogue/1.0 (+https://github.com/caiusdfolkerts/girsu)"


class PublicAccess:
    """Check each URL, including its query and any scan storage redirects."""

    def __init__(self, delay, session=None):
        self.client = session or requests.Session()
        self.client.headers["User-Agent"] = USER_AGENT
        self.delay = delay
        self.policies = {}

    def policy(self, host):
        if host not in self.policies:
            response = self.client.get(f"https://{host}/robots.txt", timeout=40, allow_redirects=False)
            if response.status_code == 404:
                body = ""
            elif response.status_code == 200:
                body = response.content
            else:
                raise SystemExit(f"Could not check {host} policy (HTTP {response.status_code})")
            self.policies[host] = parse_robots(body)
        return self.policies[host]

    def get(self, url, *, params=None, timeout=40):
        url = requests.Request("GET", url, params=params).prepare().url
        origin = urlsplit(url).hostname
        for _ in range(6):
            address = urlsplit(url)
            host = address.hostname
            if (address.scheme != "https" or not host or address.netloc != host
                    or (host != origin and not (origin == "archive.org" and host.endswith(".archive.org")))):
                raise SystemExit(f"Unexpected destination for {origin}")
            policy = self.policy(host)
            if not policy.can_fetch(USER_AGENT, url):
                raise SystemExit(f"Disallowed path on {host}: {address.path}")
            time.sleep(max(self.delay, policy.crawl_delay(USER_AGENT) or 0))
            response = self.client.get(url, timeout=timeout, allow_redirects=False)
            if response.status_code in (401, 403, 429):
                raise SystemExit(f"Stopped {host} after HTTP {response.status_code}")
            if response.is_redirect:
                url = urljoin(url, response.headers["Location"])
                continue
            response.raise_for_status()
            return response
        raise SystemExit(f"Redirect limit reached for {origin}")
