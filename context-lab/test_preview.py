import unittest
from preview import evaluate, HISTORY, PROJECT, LIMIT


class TestPreview(unittest.TestCase):
    def setUp(self):
        self.lead = "A few steps to date in the WWW project history are as follows:"
        self.source = {"url": HISTORY, "html": "<title>History</title><h1>History</h1>",
                       "markdown": "# History\n\n" + self.lead}

    def test_suggest_text_only(self):
        self.assertEqual(evaluate(self.source, HISTORY),
                         {"title": "History", "decision": "offer excerpt for review", "excerpt": self.lead})

    def test_keep_paragraph(self):
        self.source.update(url=PROJECT, html="<title>Project</title><p>" + "x" * 40 + "</p>")
        self.assertEqual(evaluate(self.source, PROJECT)["decision"], "keep existing paragraph")

    def test_unexpected_domains_paths_and_credentials(self):
        for url in (PROJECT, "http://localhost", HISTORY + "?token=value", HISTORY + "#fragment",
                    "https://user@info.cern.ch/hypertext/WWW/History.html"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                evaluate(self.source, url)
        with self.assertRaises(ValueError):
            evaluate(dict(self.source, url="https://localhost"), "https://localhost")

    def test_invalid_shape(self):
        for bad in (None, {}, dict(self.source, markdown=[]), dict(self.source, html="a" * (LIMIT + 1)),
                    dict(self.source, html="<meta property='og:description'>")):
            with self.assertRaises(ValueError):
                evaluate(bad, HISTORY)

    def test_skip_unsafe_or_ambiguous_excerpts(self):
        for value in ("short", "a"*301, self.lead+"\u202e", self.lead+"<b>", self.lead+"\x00",
                      self.lead+"[link](https://localhost)", self.lead+"![image](test)"):
            result = evaluate(dict(self.source, markdown="# History\n\n"+value), HISTORY)
            self.assertEqual(result["decision"], "keep title only")
