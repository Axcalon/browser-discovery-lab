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
