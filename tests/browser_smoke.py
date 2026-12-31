"""Exercise the fixtures in a real browser; this is not an enumeration-coverage claim."""
from pathlib import Path
import os
import sys
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build import build
from server import LabServer


class RealBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = build()
        cls.server = LabServer(dynamic=not bool(os.environ.get('LAB_STATIC_PREFIX')),
                               prefix='/nested-site/' if os.environ.get('LAB_STATIC_PREFIX') else '/')
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.manager = None
        if os.environ.get('LAB_CAMOUFOX') == '1':
            from camoufox.sync_api import Camoufox
            cls.manager = Camoufox(headless=True, main_world_eval=True)
            cls.browser = cls.manager.__enter__()
        else:
            from playwright.sync_api import sync_playwright
            cls.playwright = sync_playwright().start()
            cls.browser = cls.playwright.chromium.launch(headless=True)
        cls.context = cls.browser.new_context()
        cls.page = cls.context.new_page()
        cls.errors = []
        cls.page.on('pageerror', lambda error: cls.errors.append(str(error)))

    @classmethod
    def tearDownClass(cls):
        cls.context.close()
        if cls.manager:
            cls.manager.__exit__(None, None, None)
        else:
            cls.browser.close()
            cls.playwright.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(3)

    def test_catalog_search_filters_actual_cases(self):
        self.page.goto(self.server.origin)
        self.page.locator('article').first.wait_for()
        self.assertEqual(self.page.locator('article').count(), len(self.catalog['cases']))
        self.page.locator('#filter').fill('shadow')
        self.assertGreater(self.page.locator('article:visible').count(), 0)
        self.assertLess(self.page.locator('article:visible').count(), len(self.catalog['cases']))

    @unittest.skipIf(os.environ.get('LAB_STATIC_PREFIX'), 'Static Pages mode has no dynamic HTTP fixtures')
    def test_dynamic_frames_finish_after_delayed_readiness(self):
        for kind in ('stream-document', 'parser-script'):
            with self.subTest(case=kind):
                self.page.goto(self.server.origin + 'cases/' + kind + '/')
                self.page.frame_locator('#fixture iframe').locator('a').wait_for(timeout=10000)
                self.assertTrue(self.page.frame_locator('#fixture iframe').locator('a').get_attribute('href').startswith('/targets/'))

    def test_delayed_dom_survives_disclosure_in_another_page(self):
        case = next(item for item in self.catalog['cases'] if item['id'] == 'late-render-control')
        expected = [self.server.origin + target for target in case['targets']]
        live = self.context.new_page()
        copy = self.context.new_page()
        try:
            live.goto(self.server.origin + case['path'])
            live.wait_for_function("document.documentElement.dataset.fixtureReady === 'true'")
            self.assertEqual(live.locator('#fixture a').count(), 0)
            copy.goto(self.server.origin + case['path'])
            copy.wait_for_function("document.documentElement.dataset.fixtureReady === 'true'")
            copy.locator('#fixture button').click()
            self.assertEqual(copy.locator('#fixture a').evaluate_all('(nodes) => nodes.map(n => n.href)'), expected[:1])
            copy.locator('#fixture button').click()
            self.assertEqual(copy.locator('#fixture a').count(), 1)
            # Natural timers run independently; no injected reveal or shortened delay.
            live.wait_for_function("document.querySelectorAll('#fixture a').length === 2", timeout=7000)
            self.assertEqual(live.locator('#fixture a').evaluate_all('(nodes) => nodes.map(n => n.href)'), expected[1:])
            copy.wait_for_function("document.querySelectorAll('#fixture a').length === 3", timeout=7000)
            self.assertEqual(copy.locator('#fixture a').evaluate_all('(nodes) => nodes.map(n => n.href)'), expected)
            # A first disclosure after the timer still reveals its distinct target once.
            live.locator('#fixture button').click()
            live.locator('#fixture button').click()
            self.assertCountEqual(live.locator('#fixture a').evaluate_all('(nodes) => nodes.map(n => n.href)'), expected)
            for destination in expected:
                response = self.context.request.get(destination)
                self.assertEqual(response.status, 200)
        finally:
            copy.close()
            live.close()

    def test_large_fanout_exposes_all_ordinary_destinations(self):
        case = next(item for item in self.catalog['cases'] if item['id'] == 'fanout-160')
        self.page.goto(self.server.origin + case['path'])
        self.page.wait_for_function("document.documentElement.dataset.fixtureReady === 'true'")
        self.assertEqual(self.page.locator('#fixture a').evaluate_all('(nodes) => nodes.map(n => n.href)'),
                         [self.server.origin + target for target in case['targets']])
        for index in (0, 79, 159):
            response = self.page.goto(self.server.origin + case['targets'][index])
            self.assertEqual(response.status, 200)
            self.assertEqual(self.page.locator('header a').count(), 1)
            self.assertEqual(self.page.locator('header span').count(), 1)
            self.assertEqual(self.page.locator('header a').get_attribute('href'), '../../../')
            self.assertEqual(self.page.locator('script').count(), 0)

    def test_all_cases_load_and_positive_disclosures_work(self):
        for case in self.catalog['cases']:
            with self.subTest(case=case['id']):
                page = self.page
                before = len(self.errors)
                page.goto(self.server.origin + case['path'])
                page.wait_for_function("document.documentElement.dataset.fixtureReady === 'true'", timeout=15000)
                kind = case['id']
                if case['group'] in {'intentions', 'forms', 'server'} or kind == 'closed-shadow':
                    self.assertEqual(self.errors[before:], [])
                    continue
                if case['group'] == 'frames':
                    found = False
                    for _ in range(30):
                        found = any(frame.locator('a').evaluate_all('(nodes) => nodes.some(node => node.href.includes("/targets/"))')
                                    for frame in page.frames if frame != page.main_frame)
                        if found:
                            break
                        page.wait_for_timeout(100)
                    self.assertTrue(found, kind)
                elif kind == 'inline-json':
                    routes = page.locator('#fixture script[type="application/json"]').evaluate('(node) => JSON.parse(node.textContent).routes')
                    self.assertEqual(len(routes), len(case['targets']))
                else:
                    if kind == 'hover':
                        page.locator('#fixture button').first.hover()
                    elif kind == 'select':
                        page.locator('#fixture select').select_option('details')
                    elif kind == 'search':
                        page.locator('#fixture input').fill('sample')
                    elif kind == 'double-click':
                        page.locator('#fixture button').dblclick()
                    elif kind == 'dialog':
                        page.locator('#fixture > button').click()
                    elif kind in {'infinite-scroll', 'intersection'}:
                        for _ in range(8):
                            page.evaluate('scrollTo(0, document.body.scrollHeight)')
                            page.wait_for_timeout(150)
                    elif page.locator('#fixture button').count():
                        page.locator('#fixture button').first.click()
                        if kind == 'nested-menu':
                            page.locator('#fixture button').nth(1).click()
                    page.locator('#fixture a[href*="/targets/"]').first.wait_for(state='attached', timeout=7000)
                self.assertEqual(self.errors[before:], [])


if __name__ == '__main__':
    unittest.main()
