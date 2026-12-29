"""Check robots policies locally, including wildcard paths missed by urllib."""
import unittest
import urllib.robotparser

from enrichment.acquire.robots import RobotFileParser, parse_robots


class RobotsTests(unittest.TestCase):
    def test_requires_a_policy(self):
        self.assertFalse(RobotFileParser().can_fetch('Catalog', 'https://example.test/'))
        self.assertTrue(parse_robots('').can_fetch('Catalog', 'https://example.test/'))

    def test_streamed_policy_buffer(self):
        body = bytearray(b'\xef\xbb\xbfUser-agent: *\nDisallow: /scan/*.pdf$\n')
        self.assertFalse(parse_robots(body).can_fetch('Catalog', '/scan/1.pdf'))

    def test_patterns_include_queries_and_drop_fragments(self):
        policy = parse_robots(b'\xef\xbb\xbfUser-agent: *\nDisallow: /*_pdf\n'
                              b'Disallow: /cache/*/page*.jpg$\nDisallow: /*?*detail=full*\n')
        for path in ('/journal/12/_pdf/issue', '/cache/9/page.jpg#page=1',
                     '/cache/9/page7.jpg', '/search?q=1&detail=full', '/?detail=full',
                     '/journal%2f12%2f%5Fpdf', '/cache//page.jpg'):
            with self.subTest(path=path):
                self.assertFalse(policy.can_fetch('Catalog', 'https://example.test' + path))
        for path in ('/journal/pdf', '/cache/9/page.jpg?thumb=1', '/cache/9/page0jpg',
                     '/cache/9/page.jpg2', '/cache/9/page.JPG', '/?detail=brief'):
            self.assertTrue(policy.can_fetch('Catalog', path))

    def test_retains_stdlib_denials_and_rates(self):
        policy = RobotFileParser()
        rules = ['User-agent: *', 'Disallow: /private', 'Allow: /private/grant',
                 'Crawl-delay: 6', 'Request-rate: 2/20']
        policy.parse(iter(rules))
        base = urllib.robotparser.RobotFileParser()
        base.parse(rules)
        self.assertFalse(policy.can_fetch('Catalog', '/private/other'))
        self.assertEqual(policy.can_fetch('Catalog', '/private/grant'),
                         base.can_fetch('Catalog', '/private/grant'))
        self.assertEqual(policy.crawl_delay('Catalog'), 6)
        self.assertEqual(policy.request_rate('Catalog').seconds, 20)
        self.assertTrue(policy.can_fetch('Catalog', '/elsewhere'))

    def test_multiple_groups_and_narrower_allow(self):
        policy = parse_robots('User-agent: *\nDisallow: /files/*.pdf$ # files only\n'
                              'Allow: /files/contents.pdf$\n\n'
                              'User-agent: other\nUser-agent: Catalog\nDisallow: /archive/*/full\n'
                              'User-agent: *\nDisallow: /only$\n')
        self.assertFalse(policy.can_fetch('Catalog/1.0', '/files/book.pdf'))
        self.assertTrue(policy.can_fetch('Catalog/1.0', '/files/contents.pdf'))
        self.assertFalse(policy.can_fetch('catalog', '/archive/123/full'))
        self.assertTrue(policy.can_fetch('researcher', '/archive/123/full'))
        self.assertFalse(policy.can_fetch('Catalog', '/only'))
        self.assertTrue(policy.can_fetch('Catalog', '/only/'))

    def test_escaped_wildcard_unicode_and_overlapping_literals(self):
        policy = parse_robots('User-agent: *\nDisallow: /a%2Ab$\n'
                              'Disallow: /é*/file$\nDisallow: /aba*aba$\n')
        self.assertFalse(policy.can_fetch('Catalog', '/a%2ab'))
        self.assertTrue(policy.can_fetch('Catalog', '/aZZb'))
        self.assertFalse(policy.can_fetch('Catalog', '/%c3%a9tude/file'))
        self.assertTrue(policy.can_fetch('Catalog', '/ababa'))
        self.assertFalse(policy.can_fetch('Catalog', '/abaaba'))
