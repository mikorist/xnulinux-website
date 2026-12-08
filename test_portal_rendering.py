import unittest
from html.parser import HTMLParser
from portal import markdown, check_visible_markup, DONATION_SUPPORT, DONATION_PAYPAL, research_archive_links

class RenderingTests(unittest.TestCase):
    def render(self, text):
        return markdown(text, "a"*40, {}, "docs/example.md")[0]

    def test_donations(self):
        def split(s):
            return s.replace('> <','>\n<',1).replace('> </p>','>\n</p>')
        for separator in ("\n", "\n\n"):
            body=self.render(split(DONATION_SUPPORT)+separator+split(DONATION_PAYPAL))
            check_visible_markup(body,"fixture")
            self.assertIn('href="https://diyaudio.rs/"',body)
            self.assertIn('>Donate via PayPal</a>',body)
            self.assertNotIn('img.shields.io',body)

    def test_diagram(self):
        body=self.render("<details>\n<summary>Expand diagram</summary>\n\n"+chr(96)*3+"mermaid\nA --> B\n"+chr(96)*3+"\n\n</details>\n\nAfter.")
        check_visible_markup(body,"fixture")
        self.assertIn("<details><summary>Expand diagram source</summary>",body)
        self.assertIn("A --&gt; B",body)
        self.assertIn("</details><p>After.</p>",body)

    def test_code_is_not_presentation_markup(self):
        body=self.render(chr(96)*3+"html\n<p>literal</p>\n"+chr(96)*3+"\n\n"+chr(96)+"<summary>"+chr(96))
        check_visible_markup(body,"fixture")
        self.assertIn("&lt;p&gt;literal&lt;/p&gt;",body)

    def test_unrecognized_markup_is_never_executed(self):
        body=self.render('<div class="unknown">Example</div>')
        self.assertIn("&lt;div",body)
        self.assertNotIn('<div class="unknown">',body)
        with self.assertRaises(ValueError):check_visible_markup(body,"fixture")

    def test_historical_anchor(self):
        body=self.render('<a id="research-update-dp117-to-dp136"></a>\n\n## Research update: DP177 to DP196')
        check_visible_markup(body,"fixture")
        self.assertIn('<a id="research-update-dp117-to-dp136"></a>',body)
        self.assertIn('id="research-update-dp177-to-dp196"',body)

    def test_anchor_attributes_rejected(self):
        for markup in ('<a id="ok" onclick="alert(1)"></a>','<a id="bad space"></a>','<a href="https://example.com"></a>','<a id="ok">text</a>'):
            body=self.render(markup)
            with self.assertRaises(ValueError):check_visible_markup(body,"fixture")

    def test_anchor_heading_collision(self):
        body=self.render('<a id="example"></a>\n\n## Example')
        self.assertEqual(body.count('id="example"'),1)
        self.assertIn('id="example-1"',body)
        with self.assertRaises(ValueError):self.render('<a id="example"></a>\n<a id="example"></a>')

    def test_unbalanced_disclosure_rejected(self):
        body=self.render("<details>\n<summary>Expand diagram</summary>\n")
        with self.assertRaises(ValueError):check_visible_markup(body,"fixture")


    def test_research_archive_excludes_current_and_deduplicates(self):
        journal="[older](2026-11/updates-1016-1035/README.md) [same](2026-11/updates-1016-1035/README.md) [CP](2026-11/updates-976-995/README.md) [bad](https://example.test/updates-1036-1055/README.md)"
        index="research/2026-12/dp361-interim/README.md"
        dated="- [Old report](reports/2026-12-06-old.md).\n- [Old again](reports/2026-12-06-old.md).\n- [Current](reports/2026-12-08-current.md).\n- [Bad path](reports/../outside.md)."
        current="research/2026-12/dp361-interim/reports/2026-12-08-current.md"
        self.assertEqual(research_archive_links(journal,dated,index,current),[
            ("research/2026-12/dp361-interim/reports/2026-12-06-old.md","Old report"),
            ("research/2026-11/updates-1016-1035/README.md","DP017 to DP036"),
            ("research/2026-11/updates-976-995/README.md","CP976 to CP995")])

    def test_research_archive_invalid_index(self):
        self.assertEqual(research_archive_links("","- [Report](reports/2026-12-06-old.md).","../private/README.md",""),[])

if __name__=="__main__":unittest.main()

