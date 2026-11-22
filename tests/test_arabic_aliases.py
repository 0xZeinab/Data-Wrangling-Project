import unittest

from src.arabic_aliases import extract_aliases, has_arabic_letters, normalize_arabic_name


class ArabicAliasTests(unittest.TestCase):
    def test_vowels_tatweel_alef_and_spacing(self):
        self.assertEqual(normalize_arabic_name("  الإِسْكَنْدَرِيَّـة  "), "الاسكندرية")
        self.assertEqual(normalize_arabic_name("تَمِي   الإمديد"), "تمي الامديد")

    def test_final_ya_and_idempotence(self):
        key = normalize_arabic_name("زفتى")
        self.assertEqual(key, "زفتي")
        self.assertEqual(normalize_arabic_name(key), key)

    def test_script_filter(self):
        self.assertFalse(has_arabic_letters("Cairo ١٢٣"))
        self.assertTrue(has_arabic_letters("القاهرة"))

    def test_real_geonames_snapshot(self):
        aliases = extract_aliases()
        alex = aliases[(aliases.geonameid == "361058") & (aliases.country_code == "EG")]
        self.assertIn(("الإسكندرية", "الاسكندرية"),
                      list(zip(alex.alias_raw, alex.alias_normalized)))
        self.assertFalse(aliases.duplicated(["geonameid", "alias_raw"]).any())
