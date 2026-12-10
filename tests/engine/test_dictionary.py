"""Tests for kural.engine.dictionary — adding, removing, and listing hotwords in user_settings.yaml."""

import pytest

from kural.engine.dictionary import (
    InvalidUserSettingsError,
    add_hotword,
    list_hotwords,
    remove_hotword,
)


class TestDictionaryHotwords:
    def test_list_hotwords_empty_when_file_absent(self, tmp_path):
        dummy_file = tmp_path / "user_settings.yaml"
        assert list_hotwords(settings_path=dummy_file) == []

    def test_add_and_list_hotwords(self, tmp_path):
        dummy_file = tmp_path / "user_settings.yaml"
        assert add_hotword("Aashir", settings_path=dummy_file) is True
        assert add_hotword("குரல்", settings_path=dummy_file) is True

        words = list_hotwords(settings_path=dummy_file)
        assert "Aashir" in words
        assert "குரல்" in words

    def test_add_hotword_preserves_malformed_settings_without_rewriting(self, tmp_path):
        settings = tmp_path / "user_settings.yaml"
        malformed = "whisper:\n  device: cuda\n  language: en\nunrelated: [\n"
        settings.write_text(malformed, encoding="utf-8")

        with pytest.raises(InvalidUserSettingsError, match="Existing user settings are invalid"):
            add_hotword("Kural", settings_path=settings)
        assert settings.read_text(encoding="utf-8") == malformed

    def test_add_hotword_preserves_valid_unrelated_settings(self, tmp_path):
        settings = tmp_path / "user_settings.yaml"
        settings.write_text(
            "whisper:\n  device: cuda\n  language: en\ncustom: keep\n",
            encoding="utf-8",
        )

        assert add_hotword("Kural", settings_path=settings) is True
        written = settings.read_text(encoding="utf-8")
        assert "device: cuda" in written
        assert "language: en" in written
        assert "custom: keep" in written
        assert "- Kural" in written

    def test_add_duplicate_returns_false(self, tmp_path):
        dummy_file = tmp_path / "user_settings.yaml"
        assert add_hotword("PyTorch", settings_path=dummy_file) is True
        assert add_hotword("PyTorch", settings_path=dummy_file) is False

    def test_remove_hotword(self, tmp_path):
        dummy_file = tmp_path / "user_settings.yaml"
        add_hotword("Whisper", settings_path=dummy_file)
        assert "Whisper" in list_hotwords(settings_path=dummy_file)

        assert remove_hotword("Whisper", settings_path=dummy_file) is True
        assert "Whisper" not in list_hotwords(settings_path=dummy_file)

    def test_remove_nonexistent_returns_false(self, tmp_path):
        dummy_file = tmp_path / "user_settings.yaml"
        assert remove_hotword("Nonexistent", settings_path=dummy_file) is False
