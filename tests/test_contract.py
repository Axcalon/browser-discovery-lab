from pathlib import Path
from html.parser import HTMLParser
import json
import sys
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build import OUT, build
from server import LabServer


class Header(HTMLParser):
    """Project the actual generated header without depending on serialization."""
    def __init__(self, markup):
        super().__init__()
        self.inside = False
        self.nodes = []
        self.scripts = 0
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        if tag == 'header':
            self.inside = True
        elif self.inside:
            self.nodes.append((tag, dict(attrs)))
        if tag == 'script':
            self.scripts += 1

    def handle_endtag(self, tag):
        if tag == 'header':
            self.inside = False


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = build()
        cls.server = LabServer()
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(3)

    def get(self, path):
        return urlopen(self.server.origin + path, timeout=8)

    def test_every_case_and_declared_destination_is_served(self):
        for case in self.catalog['cases']:
            with self.subTest(case=case['id']):
                with self.get(case['path']) as response:
                    self.assertEqual(response.status, 200)
                for target in case['targets']:
                    with self.get(target) as response:
                        self.assertEqual(response.status, 200)

    def test_static_and_dynamic_capabilities_are_distinct(self):
        with self.get('capabilities.json') as response:
            self.assertTrue(json.load(response)['dynamic_server'])
        self.assertFalse(json.loads((OUT / 'capabilities.json').read_text())['dynamic_server'])

    def test_browser_cannot_fetch_the_expectation_oracle(self):
        with self.assertRaises(HTTPError) as error:
            self.get('expectations.json')
        self.assertEqual(error.exception.code, 404)
        with self.get('catalog.json') as response:
            public = json.load(response)
        self.assertTrue(public['cases'])
        self.assertTrue(all('expected' not in case and 'targets' not in case for case in public['cases']))

    def test_dom_only_case_contracts_and_repeated_headers(self):
        cases = {case['id']: case for case in self.catalog['cases']}
        public = json.loads((OUT / 'catalog.json').read_text())
        for kind, count in [('late-render-control', 3), ('fanout-160', 160)]:
            case = cases[kind]
            with self.subTest(case=kind):
                self.assertFalse(case['requires_server'])
                self.assertEqual(len(set(case['targets'])), count)
                self.assertEqual(case['expected']['navigation'], case['targets'])
                self.assertEqual(case['expected']['advertised'], [])
                self.assertEqual(case['expected']['unavailable'], [])
                metadata = next(item for item in public['cases'] if item['id'] == kind)
                self.assertEqual(metadata['target_count'], count)
                # No alternate target-list endpoint bypasses DOM disclosure.
                for path in [f'data/{kind}.json', f'data/{kind}.xml',
                             f'chunks/{kind}.js', f'chunks/{kind}.mjs']:
                    with self.assertRaises(HTTPError) as error:
                        self.get(path)
                    self.assertEqual(error.exception.code, 404)
        ordinary = Header((OUT / cases['fanout-64']['targets'][0] / 'index.html').read_text())
        self.assertEqual(ordinary.nodes, [('a', {'href': '../../../'}), ('span', {})])
        for target in cases['fanout-160']['targets']:
            markup = Header((OUT / target / 'index.html').read_text())
            self.assertEqual(markup.nodes, ordinary.nodes)
            self.assertEqual(markup.scripts, 0)
        self.assertEqual(public['counts']['cases'], len(public['cases']))
        self.assertEqual(public['counts']['destinations'], sum(case['target_count'] for case in public['cases']))
        self.assertEqual(public['limits']['largest_fanout'], max(case['target_count'] for case in public['cases']))

    def test_changing_response_versions_are_bounded(self):
        for path in ('dynamic/data', 'dynamic/bundle.js', 'dynamic/metadata.js'):
            self.server.versions = {'script': 0, 'data': 0, 'metadata': 0}
            answers = [self.get(path) for _ in range(3)]
            bodies = [answer.read() for answer in answers]
            if path.endswith('metadata.js'):
                self.assertEqual(bodies[0], bodies[1])
                self.assertIsNone(answers[0].headers.get('Link'))
                self.assertIn('openapi.json', answers[1].headers['Link'])
            else:
                self.assertNotEqual(bodies[0], bodies[1])
            self.assertEqual(bodies[1], bodies[2])
            for answer in answers:
                answer.close()

    def test_real_post_is_bounded_and_only_echoes_synthetic_shape(self):
        request = Request(self.server.origin + 'dynamic/echo', data=b'{"phase":"read"}', headers={'Content-Type': 'application/json'})
        with urlopen(request, timeout=5) as response:
            payload = json.load(response)
        self.assertTrue(payload['ok'])
        self.assertEqual(payload['field_names'], ['phase'])
        with self.assertRaises(HTTPError) as error:
            urlopen(Request(self.server.origin + 'dynamic/echo', data=b'x' * 16385), timeout=5)
        self.assertEqual(error.exception.code, 413)

    def test_http_statuses_and_redirect_have_real_semantics(self):
        with self.get('dynamic/redirect') as response:
            self.assertTrue(response.url.endswith('/targets/redirect/1/'))
        with self.get('dynamic/no-content') as response:
            self.assertEqual(response.status, 204)
            self.assertEqual(response.read(), b'')
        for path, code in [('dynamic/forbidden', 403), ('dynamic/rate-limit', 429)]:
            with self.assertRaises(HTTPError) as error:
                self.get(path)
            self.assertEqual(error.exception.code, code)

    def test_derived_output_is_reproducible(self):
        first = {str(path.relative_to(OUT)): path.read_bytes() for path in OUT.rglob('*') if path.is_file()}
        build()
        second = {str(path.relative_to(OUT)): path.read_bytes() for path in OUT.rglob('*') if path.is_file()}
        self.assertEqual(first, second)


if __name__ == '__main__':
    unittest.main()
