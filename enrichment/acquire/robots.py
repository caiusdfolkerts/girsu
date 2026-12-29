"""Use the stdlib robots policy and also check wildcard and end-anchored paths.

The caller supplies the policy for the correct host and the complete request
URL. Check redirect destinations separately. This module makes no requests.
"""
from __future__ import annotations

import re
from urllib.parse import quote, unquote, urlsplit
import urllib.robotparser


def _encoded(value):
    """Compare UTF-8 bytes consistently while preserving escaped delimiters."""
    def escape(match):
        octet = chr(int(match[1], 16))
        if octet.isascii() and (octet.isalnum() or octet in '-._~'):
            return octet
        return '%' + match[1].upper()

    encoded = quote(value, safe="/%*:?&=;+$,@!()'[]")
    return re.sub(r'%([0-9a-fA-F]{2})', escape, encoded)


def _matches(pattern, target):
    """Anchored prefix with arbitrary-length '*' and optional final '$'.

    Search for segments in order. Never run a site's rules as regular
    expressions or backtrack through repeated wildcard matches.
    """
    exact = pattern.endswith('$')
    if exact:
        pattern = pattern[:-1]
    head, *rest = pattern.split('*')
    if not rest:
        return target == head if exact else target.startswith(head)
    if not target.startswith(head):
        return False
    start, stop = len(head), len(target)
    if exact:
        tail = rest.pop()
        stop -= len(tail)
        if stop < start or not target.endswith(tail):
            return False
    for literal in rest:
        position = target.find(literal, start, stop)
        if position < 0:
            return False
        start = position + len(literal)
    return True


class RobotFileParser(urllib.robotparser.RobotFileParser):
    """Drop-in parser. A denial by either check blocks a request."""

    def parse(self, lines):
        lines = list(lines)
        if lines:
            lines[0] = lines[0].lstrip('\ufeff')
        super().parse(lines)
        self._paths = []
        agents, has_rules = [], False
        for line in lines:
            field, _, value = line.partition('#')[0].partition(':')
            field, value = field.strip().lower(), value.strip()
            if field == 'user-agent':
                if has_rules:
                    agents, has_rules = [], False
                if value:
                    agents.append(value.lower())
            elif field in ('allow', 'disallow', 'crawl-delay', 'request-rate'):
                has_rules = True
                if agents and value and field in ('allow', 'disallow'):
                    self._paths.append((tuple(agents), _encoded(value), field == 'allow'))

    def can_fetch(self, useragent, url):
        address = urlsplit(url)
        if not super().can_fetch(useragent, address._replace(fragment='').geturl()):
            return False
        name = useragent.split('/')[0].lower()
        path = (address.path or '/') + ('?' + address.query if address.query else '')
        # Also check decoded forms so encoded delimiters cannot hide a match.
        for target in {_encoded(path), _encoded(unquote(path))}:
            best = {}
            for agents, pattern, allow in getattr(self, '_paths', ()):
                if not _matches(pattern, target):
                    continue
                # Apply the most specific rule per agent, including '*'.
                # An equally specific Allow wins only in this second check.
                length = len(pattern.rstrip('$').replace('*', ''))
                for agent in agents:
                    if agent == '*' or agent in name:
                        best[agent] = max(best.get(agent, (-1, False)), (length, allow))
            if any(not allow for _, allow in best.values()):
                return False
        return True


def parse_robots(body):
    """Parse supplied robots.txt bytes or text without any network access."""
    parser = RobotFileParser()
    if isinstance(body, (bytes, bytearray)):
        body = body.decode('utf-8-sig', 'replace')
    parser.parse(body.splitlines())
    return parser
