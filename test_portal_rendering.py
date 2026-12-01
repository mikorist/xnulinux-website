import unittest
from html.parser import HTMLParser
from portal import markdown, check_visible_markup, DONATION_SUPPORT, DONATION_PAYPAL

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

    def test_unbalanced_disclosure_rejected(self):
        body=self.render("<details>\n<summary>Expand diagram</summary>\n")
        with self.assertRaises(ValueError):check_visible_markup(body,"fixture")

if __name__=="__main__":unittest.main()

