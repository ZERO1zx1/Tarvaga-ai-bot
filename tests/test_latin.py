import unittest

from src.latin import to_cyrillic


class LatinSpellingTests(unittest.TestCase):
    def test_spells_real_chat_messages(self):
        for latin, cyrillic in {
            "yg xvn shig setgex xeregtei": "яг хүн шиг сэтгэх хэрэгтэй",
            "haana boloh ve?": "хаана болох вэ?",
            "bi say xeden ym asuusan": "би сая хэдэн юм асуусан",
            "bvgdiin unshix bolomjtoi": "бүгдийн унших боломжтой",
            "onoo yaj ogoh ve": "оноо яаж өгөх вэ",
        }.items():
            self.assertEqual(to_cyrillic(latin), cyrillic)

    def test_leaves_cyrillic_and_english_alone(self):
        for text in ["Хакатон хэзээ вэ?", "What should I bring to the hackathon?", "😄 123", ""]:
            self.assertEqual(to_cyrillic(text), "")

    def test_skips_code_and_links(self):
        self.assertEqual(to_cyrillic("ene `print(x)` https://example.com/abc yu ve"), "энэ юу вэ")


if __name__ == "__main__":
    unittest.main()
