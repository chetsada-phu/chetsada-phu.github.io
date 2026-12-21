"""Dependency-free checks for the GitHub Pages portfolio."""
import unittest
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.links = []
        self.resources = []
        self.images = []
        self.linked_images = []
        self.current_link = None
        self.gallery_disclosures = []
        self.menu = None
        self.feed((ROOT / 'index.html').read_text())

    def handle_starttag(self, tag, attributes):
        attributes = dict(attributes)
        if 'id' in attributes:
            self.ids.append(attributes['id'])
        if tag == 'a':
            self.links.append(attributes)
            self.current_link = attributes
        if tag in ('img', 'script'):
            self.resources.append(attributes.get('src', ''))
        if tag == 'link' and attributes.get('rel') in ('stylesheet', 'icon'):
            self.resources.append(attributes.get('href', ''))
        if tag == 'img':
            self.images.append(attributes)
            self.linked_images.append((attributes, self.current_link))
        if tag == 'details' and 'gallery-details' in attributes.get('class', '').split():
            self.gallery_disclosures.append(attributes)
        if tag == 'button' and attributes.get('class') == 'menu-toggle':
            self.menu = attributes

    def handle_endtag(self, tag):
        if tag == 'a':
            self.current_link = None


class PortfolioTests(unittest.TestCase):
    def setUp(self):
        self.page = Page()

    def test_unique_ids(self):
        self.assertEqual(len(self.page.ids), len(set(self.page.ids)))

    def test_all_navigation_targets_exist(self):
        for link in self.page.links:
            href = link.get('href', '')
            if href.startswith('#'):
                self.assertIn(href[1:], self.page.ids)

    def test_local_resources_and_evidence_exist(self):
        paths = self.page.resources + [link.get('href', '') for link in self.page.links]
        for href in paths:
            url = urlsplit(href)
            if url.scheme or url.netloc or not url.path:
                continue
            with self.subTest(path=url.path):
                self.assertTrue((ROOT / unquote(url.path)).is_file())

    def test_images_have_alternative_text(self):
        for image in self.page.images:
            self.assertTrue(image.get('alt', '').strip())

    def test_external_tabs_are_protected(self):
        for link in self.page.links:
            if link.get('target') == '_blank':
                self.assertIn('noopener', link.get('rel', ''))

    def test_mobile_menu_accessibility_contract(self):
        self.assertIsNotNone(self.page.menu)
        self.assertEqual(self.page.menu['aria-expanded'], 'false')
        self.assertIn(self.page.menu['aria-controls'], self.page.ids)

    def test_all_portfolio_sections_remain(self):
        for section in ('main', 'personal', 'research', 'wins', 'experience', 'about', 'technologies', 'contact'):
            self.assertIn(section, self.page.ids)

    def test_internship_precedes_hackathons_and_projects(self):
        sections = ('experience', 'wins', 'research', 'personal', 'about', 'technologies', 'contact')
        positions = [self.page.ids.index(section) for section in sections]
        self.assertEqual(positions, sorted(positions))

    def test_introduction_matches_requested_wording(self):
        text = ' '.join(unescape((ROOT / 'index.html').read_text()).split())
        introduction = (
            "I'm an Economics student working across Data Science, Machine Learning Engineering and Applied AI. "
            'I analyze data, build and evaluate models, and develop AI applications '
            'that support practical decisions.'
        )
        self.assertIn(introduction, text)

    def test_languages_are_text_only(self):
        html = (ROOT / 'index.html').read_text()
        languages = html.split('<ul class="technology-list languages">', 1)[1].split('</ul>', 1)[0]
        self.assertNotIn('<img', languages)
        for name in ('Python', 'SQL', 'R'):
            self.assertIn(f'<li>{name}</li>', languages)

    def test_about_has_original_skill_rows(self):
        html = (ROOT / 'index.html').read_text()
        about = html.split('id="about">', 1)[1].split('</section>', 1)[0]
        self.assertEqual(about.count('class="skillrow"'), 4)
        self.assertNotIn('class="education"', about)
        for label in ('Analysis and modeling', 'Evaluation', 'Data and reporting', 'Supporting engineering'):
            self.assertIn(f'<strong>{label}</strong>', about)

    def test_requested_version_two_sections_remain(self):
        html = (ROOT / 'index.html').read_text()
        self.assertIn('<h1>Chetsada Phummee<span>.</span></h1>', html)
        self.assertIn('<div class="eyebrow">My toolkit</div>', html)
        self.assertIn('<h2>Languages & technologies</h2>', html)
        self.assertIn('<h2>Let’s connect<span>.</span></h2>', html)
        self.assertNotIn('hero-panel', html)

    def test_doh_certificate_is_linked_alongside_award_photo(self):
        html = (ROOT / 'index.html').read_text()
        card = html.split('<h3>CMISSION</h3>', 1)[1].split('</article>', 1)[0]
        self.assertIn('assets/hackathon/CMISSION/doh-winner-certificate.jpg', card)
        self.assertIn('Winner certificate', card)
        self.assertIn('Award photo', card)
        certificate = next(link for link in self.page.links
                           if link.get('href', '').endswith('doh-winner-certificate.jpg'))
        self.assertEqual(certificate.get('target'), '_blank')
        self.assertIn('noopener', certificate.get('rel', ''))

    def test_galleries_are_collapsed_by_default(self):
        self.assertEqual(len(self.page.gallery_disclosures), 2)
        for disclosure in self.page.gallery_disclosures:
            self.assertNotIn('open', disclosure)

    def test_gallery_thumbnails_open_the_full_image(self):
        thumbnails = [
            (image, link) for image, link in self.page.linked_images
            if 'gallery-photo' in image.get('class', '').split()
        ]
        self.assertTrue(thumbnails, 'Hackathon gallery images must be present')
        for image, link in thumbnails:
            with self.subTest(image=image['src']):
                self.assertIsNotNone(link)
                self.assertEqual(link.get('href'), image['src'])
                self.assertEqual(link.get('target'), '_blank')
                self.assertEqual(image.get('loading'), 'lazy')
                self.assertGreater(int(image.get('width', 0)), 0)
                self.assertGreater(int(image.get('height', 0)), 0)

    def test_retail_project_is_restored_below_usd_thb(self):
        html = (ROOT / 'index.html').read_text()
        self.assertIn('<h3>Retail sales forecasting</h3>', html)
        self.assertIn('https://github.com/chetsada-phu/retail-sales-forecasting', html)
        self.assertLess(html.index('<h3>USD/THB forecasting</h3>'), html.index('<h3>Retail sales forecasting</h3>'))
        self.assertIn('5.939', html)
        self.assertIn('6.152', html)

    def test_store_sales_project_precedes_usd_thb(self):
        html = (ROOT / 'index.html').read_text()
        self.assertIn('https://github.com/chetsada-phu/store-sales-time-series-forecasting', html)
        store = html.split('id="store-sales-forecasting">', 1)[1].split('</article>', 1)[0]
        visible = store.split('<details>', 1)[0]
        self.assertLess(html.index('<h3>Store sales forecasting (Favorita)</h3>'), html.index('<h3>USD/THB forecasting</h3>'))
        self.assertLess(html.index('<h3>USD/THB forecasting</h3>'), html.index('<h3>Retail sales forecasting</h3>'))
        for method, folds, holdout in (
            ('Seasonal-naive baseline', '0.4623', '0.4281'),
            ('Ridge, one model per series', '0.4094', '0.3929'),
            ('LightGBM, lags ≥ 16', '0.3954', '0.3851'),
            ('LightGBM, recursive', '0.3847', '0.3806'),
        ):
            with self.subTest(method=method):
                self.assertIn(method, visible)
                self.assertIn(folds, visible)
                self.assertIn(holdout, visible)
        self.assertIn('1,782', visible)
        self.assertIn('28,512', store)
        self.assertIn('0.39653', visible)
        self.assertIn('0.3845', visible)
        self.assertIn('0.3811', visible)
        self.assertIn('school-supplies', store)

    def test_sales_comparison_is_visible_without_expanding(self):
        html = (ROOT / 'index.html').read_text()
        retail = html.split('id="retail-forecasting">', 1)[1].split('</article>', 1)[0]
        visible = retail.split('<details>', 1)[0]
        for model, mae in (
            ('Weekly naive', '10.915'), ('Annual 364-day', '8.485'),
            ('Seasonal multiplicative', '6.307'), ('Ridge calendar', '6.247'),
            ('LightGBM', '6.152'), ('50:50 LightGBM + seasonal', '5.939'),
        ):
            with self.subTest(model=model):
                self.assertIn(model, visible)
                self.assertIn(mae, visible)
        self.assertIn('Evaluation design:', retail)
        self.assertIn('Deliverable:', retail)
        self.assertIn('45,000', retail)
        self.assertIn('not Kaggle leaderboard scores', retail)

    def test_forecasting_models_are_visible_without_expanding(self):
        html = (ROOT / 'index.html').read_text()
        research = html.split('id="research">', 1)[1].split('</section>', 1)[0]
        visible = research.split('id="retail-forecasting"', 1)[0]
        visible = visible.split('<h3>USD/THB forecasting</h3>', 1)[1].split('<details>', 1)[0]
        for model in ('Random Walk', 'Drift', 'ARIMA', 'Ridge', 'XGBoost', 'RNN', 'LSTM', 'Transformer'):
            self.assertIn(model, visible)
        self.assertIn('Open the holdout once', research)
        self.assertIn('No model beat Random Walk', visible)
        for value in ('+0.2%', '+19.7%', '438 holdout days'):
            self.assertIn(value, visible)
        self.assertNotIn('Two different settings', research)

    def test_project_disclosures_remain(self):
        html = (ROOT / 'index.html').read_text()
        self.assertEqual(html.count('<details>'), 9)


if __name__ == '__main__':
    unittest.main()
