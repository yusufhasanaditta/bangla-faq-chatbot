import http.client
import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

from app import MAX_BODY_BYTES, make_handler
from faqbot.engine import FaqBot, load_faqs
from faqbot.text import normalize, sound_key, tokenize

FAQ_FILE = Path(__file__).parent.parent / "data" / "faq.json"


class TextTests(unittest.TestCase):
    def test_same_looking_bangla_becomes_equal(self):
        self.assertEqual(normalize("ক\u09c7\u09be"), normalize("কো"))
        self.assertEqual(normalize("\u09df"), normalize("\u09af\u09bc"))

    def test_digits_punctuation_and_zero_width_are_cleaned(self):
        self.assertEqual(normalize("  ১২০\u200b টাকা।  OK?"), "120 টাকা ok")

    def test_bangla_and_banglish_share_a_sound_key(self):
        keys = {sound_key(normalize(w)) for w in ("ডেলিভারি", "delivery", "delibhari")}
        self.assertEqual(keys, {"dlbr"})
        self.assertEqual(sound_key("বিকাশ"), sound_key("bkash"))

    def test_negators_are_not_removed(self):
        self.assertIn("না", tokenize("আমি চাই না"))


class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bot = FaqBot.from_file(FAQ_FILE)

    def test_every_listed_question_finds_its_own_answer(self):
        _, faqs = load_faqs(FAQ_FILE)
        for faq in faqs:
            for question in faq.questions:
                with self.subTest(question=question):
                    self.assertEqual(self.bot.ask(question).faq_id, faq.id)

    def test_unknown_question_gets_fallback_and_suggestions(self):
        reply = self.bot.ask("আজকের আবহাওয়া কেমন?")
        self.assertIsNone(reply.faq_id)
        self.assertEqual(len(reply.suggestions), 3)

    def test_lookalike_words_do_not_trigger_a_keyword(self):
        for question in ("fruit ache?", "I feel sad", "কার্ডিগান আছে?", "আপনাদের ছাড়া চলে না"):
            with self.subTest(question=question):
                self.assertIsNone(self.bot.ask(question).faq_id)

    def test_symbols_only_do_not_crash(self):
        self.assertIsNone(self.bot.ask("😀 ???").faq_id)

    def test_bad_faq_files_are_rejected(self):
        good = {"id": "a", "questions": ["q"], "answer": "a"}
        string_questions = {**good, "questions": "abc"}
        bad_lists = (["x"], [string_questions], [], [{"id": "a"}], [good, good], [{**good, "keywords": ["।"]}])
        for faqs in bad_lists:
            with self.subTest(faqs=faqs), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "faq.json"
                path.write_text(json.dumps({"faqs": faqs}), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_faqs(path)


class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        handler = make_handler(FaqBot.from_file(FAQ_FILE), b"<h1>page</h1>")
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        try:
            connection.request(method, path, body, headers or {})
            response = connection.getresponse()
            return response.status, response.read()
        finally:
            connection.close()

    def test_page_and_missing_path(self):
        self.assertEqual(self.request("GET", "/")[0], 200)
        self.assertEqual(self.request("GET", "/../app.py")[0], 404)
        self.assertEqual(self.request("POST", "/other", "{}")[0], 404)

    def test_question_is_answered(self):
        status, body = self.request("POST", "/ask", json.dumps({"question": "bkash ache?"}))
        self.assertEqual((status, json.loads(body)["faq_id"]), (200, "payment"))

    def test_bad_input_is_refused(self):
        for body in ("not json", "[]", "{}", '{"question": 5}', '{"question": " "}',
                     json.dumps({"question": "a" * 501})):
            with self.subTest(body=body[:20]):
                self.assertEqual(self.request("POST", "/ask", body)[0], 400)

    def test_oversized_body_is_refused_before_reading(self):
        headers = {"Content-Length": str(MAX_BODY_BYTES + 1)}
        self.assertEqual(self.request("POST", "/ask", None, headers)[0], 413)


if __name__ == "__main__":
    unittest.main()
