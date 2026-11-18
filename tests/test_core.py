"""Vuno Çeviri — çevrimdışı temel birim testleri."""

import copy
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import config
import paths
import updater
from ocr_engine import OCREngine
from translator import TranslationManager, install_manga_ocr
from tts_engine import TTSEngine


class TestCoreModules(unittest.TestCase):
    def test_config_deepcopy_isolation(self):
        orig = copy.deepcopy(config.DEFAULT_CONFIG)
        cfg = config.load_config()
        cfg["game_profiles"]["__unit_test__"] = {"title": "Test"}
        self.assertNotIn("__unit_test__", config.DEFAULT_CONFIG["game_profiles"])
        self.assertEqual(orig, config.DEFAULT_CONFIG)

    def test_paths_append_log_rotation(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(paths, "USER_DATA_DIR", tmp):
                paths.append_log("A" * 60, filename="test.log", max_bytes=50)
                paths.append_log("B" * 10, filename="test.log", max_bytes=50)
                self.assertTrue(os.path.exists(os.path.join(tmp, "test.log")))
                self.assertTrue(os.path.exists(os.path.join(tmp, "test.log.old")))

    def test_ocr_clean_dialogue_and_player_noise(self):
        ocr = OCREngine()
        self.assertTrue(ocr.is_player_control_line("01:23 / 12:45"))
        self.assertFalse(ocr.is_player_control_line("誰要便當"))
        self.assertEqual(ocr.clean_dialogue_text("Mia: Mia: Hello there!"), "Mia: Hello there!")
        self.assertEqual(ocr.clean_dialogue_text("Play"), "")

    def test_tts_parse_speaker_and_clean(self):
        tts = TTSEngine()
        tts.set_character_mode(True)
        speaker, dlg = tts.parse_speaker_and_text("Mia: Merhaba, nasılsın?")
        self.assertEqual(speaker, "Mia")
        self.assertEqual(dlg, "Merhaba, nasılsın?")
        cleaned = tts.clean_text_for_speech("Merhaba *gülümser* dünya!")
        self.assertEqual(cleaned, "Merhaba gülümser dünya!")

    def test_translator_lru_cache_and_frozen_guard(self):
        tm = TranslationManager(default_engine="none")
        for i in range(410):
            tm._remember_translation((f"k{i}", "tr", "none", True, ""), f"v{i}")
        self.assertEqual(len(tm.translation_cache), 400)
        self.assertNotIn(("k0", "tr", "none", True, ""), tm.translation_cache)

        tm.set_glossary({"Guild": "Lonca", "Silverfall": "Silverfall"})
        self.assertEqual(
            tm._apply_glossary_post("Welcome to the guild in silverfall!"),
            "Welcome to the Lonca in Silverfall!"
        )
        self.assertEqual(tm._detect_mymemory_source("誰要便當"), "zh-CN")
        self.assertEqual(tm._detect_mymemory_source("おはようございます"), "ja-JP")
        self.assertEqual(tm._detect_mymemory_source("안녕하세요"), "ko-KR")
        self.assertEqual(tm._detect_mymemory_source("Привет мир"), "ru-RU")

        with patch.object(sys, "frozen", True, create=True):
            ok, msg = install_manga_ocr()
            self.assertFalse(ok)
            self.assertIn("kaynak koddan", msg)

    def test_updater_version_comparison(self):
        self.assertTrue(updater.is_newer("1.0.9", "1.0.8"))
        self.assertFalse(updater.is_newer("1.0.8", "1.0.8"))
        self.assertTrue(updater.is_newer("v1.1.0", "1.0.9"))

    def test_unicode_dialogue_comparison(self):
        import main
        self.assertEqual(main.VunoApp._clean_for_comparison("誰要便當!"), "誰要便當")
        self.assertFalse(main.VunoApp._is_same_text("誰要便當", "我老公是不紅的搞笑藝人"))
        self.assertTrue(main.VunoApp._is_same_text("誰要便當", "誰要便當。"))
        self.assertFalse(main.VunoApp._is_same_text("Привет мир", "Добрый день"))


if __name__ == "__main__":
    unittest.main()
