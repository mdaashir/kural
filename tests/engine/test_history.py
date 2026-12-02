"""Tests for kural.engine.history — JSONL logging, BM25 ranking, and stats calculation."""

import datetime
import json

from kural.engine.history import (
    HistoryEntry,
    append_history,
    compute_stats,
    load_history,
    search_history,
    tokenize_query,
)


class TestHistoryStorage:
    def test_load_history_skips_non_object_and_invalid_json_rows(self, tmp_path, caplog):
        rows = [
            "null",
            "[]",
            '"scalar"',
            "{invalid json}",
            json.dumps(
                {
                    "text": "valid dictation words",
                    "task": "transcribe",
                    "audio_s": 3,
                    "ts": "2026-01-01T10:00:00",
                }
            ),
            json.dumps(
                {
                    "text": "open chrome",
                    "task": "command",
                    "ts": "2026-01-01T11:00:00",
                }
            ),
        ]
        (tmp_path / "history.jsonl").write_text("\n".join(rows) + "\n", encoding="utf-8")

        entries = load_history(tmp_path)
        stats = compute_stats(today=datetime.date(2026, 1, 1), storage_dir=tmp_path)
        results = search_history("valid dictation", storage_dir=tmp_path)

        assert [entry["task"] for entry in entries] == ["transcribe", "command"]
        assert stats["dictations"] == 1
        assert stats["commands"] == 1
        assert stats["total_words"] == 3
        assert stats["audio_seconds"] == 3.0
        assert [entry["text"] for entry in results] == ["valid dictation words"]
        assert "Skipping non-object history entry" in caplog.text
        assert "Skipping malformed history JSON" in caplog.text

    def test_history_consumers_ignore_malformed_field_types(self, tmp_path):
        rows = [
            json.dumps(
                {
                    "text": ["not", "text"],
                    "task": [],
                    "audio_s": 5,
                    "app": {"name": "broken"},
                    "ts": [],
                }
            ),
            json.dumps(
                {
                    "text": "valid dictation words",
                    "task": "transcribe",
                    "audio_s": 3,
                    "app": "editor.exe",
                    "ts": "2026-01-01T10:00:00",
                }
            ),
        ]
        history_path = tmp_path / "history.jsonl"
        original = "\n".join(rows) + "\n"
        history_path.write_text(original, encoding="utf-8")

        entries = load_history(tmp_path)
        stats = compute_stats(today=datetime.date(2026, 1, 1), storage_dir=tmp_path)
        results = search_history("valid dictation", storage_dir=tmp_path)

        assert len(entries) == 2
        assert entries[0]["text"] == ""
        assert entries[0]["task"] == "transcribe"
        assert entries[0]["app"] == ""
        assert entries[0]["ts"] == ""
        assert stats["dictations"] == 2
        assert stats["commands"] == 0
        assert stats["total_words"] == 3
        assert stats["audio_seconds"] == 8.0
        assert stats["top_apps"] == [("editor.exe", 1)]
        assert [entry["text"] for entry in results] == ["valid dictation words"]
        assert history_path.read_text(encoding="utf-8") == original

    def test_append_and_load_history(self, tmp_path):
        assert load_history(tmp_path) == []

        e1 = HistoryEntry(
            text="First spoken dictation", task="transcribe", audio_s=2.5, app="code.exe"
        )
        e2 = HistoryEntry(text="open notepad", task="command", audio_s=1.0)

        assert append_history(e1, storage_dir=tmp_path) is True
        assert append_history(e2, storage_dir=tmp_path) is True

        loaded = load_history(tmp_path)
        assert len(loaded) == 2
        assert loaded[0]["text"] == "First spoken dictation"
        assert loaded[0]["app"] == "code.exe"
        assert loaded[1]["task"] == "command"


class TestBM25Search:
    def setup_method(self):
        self.entries = [
            {
                "text": "Python machine learning pipeline with PyTorch",
                "task": "transcribe",
                "app": "code.exe",
            },
            {
                "text": "Daily standup meeting notes and action items",
                "task": "transcribe",
                "app": "slack.exe",
            },
            {
                "text": "Python web scraper using beautifulsoup",
                "task": "transcribe",
                "app": "code.exe",
            },
            {"text": "open chrome", "task": "command"},
        ]

    def test_tokenize_query(self):
        assert tokenize_query("Hello, World! 123") == ["hello", "world", "123"]
        assert tokenize_query("") == []

    def test_bm25_search_ranks_relevant_first(self, tmp_path):
        for e in self.entries:
            append_history(
                HistoryEntry(
                    text=e["text"], task=e.get("task", "transcribe"), app=e.get("app", "")
                ),
                storage_dir=tmp_path,
            )

        results = search_history("machine learning", storage_dir=tmp_path)
        assert len(results) >= 1
        assert "machine learning" in results[0]["text"]

    def test_empty_query_returns_newest(self, tmp_path):
        for e in self.entries:
            append_history(
                HistoryEntry(text=e["text"], task=e.get("task", "transcribe")),
                storage_dir=tmp_path,
            )
        newest = search_history("", limit=2, storage_dir=tmp_path)
        assert len(newest) == 2
        assert newest[0]["text"] == "open chrome"


class TestStatsComputation:
    def test_compute_stats_ignores_invalid_audio_duration(self, tmp_path):
        today = datetime.date(2026, 1, 1)
        entries = [
            {
                "text": "one two",
                "task": "transcribe",
                "audio_s": "unknown",
                "ts": "2026-01-01T10:00:00",
            },
            {
                "text": "three four",
                "task": "transcribe",
                "audio_s": "nan",
                "ts": "2026-01-01T11:00:00",
            },
            {"text": "five six", "task": "transcribe", "audio_s": -5, "ts": "2026-01-01T12:00:00"},
            {"text": "seven eight", "task": "transcribe", "ts": "2026-01-01T13:00:00"},
            {
                "text": "open chrome",
                "task": "command",
                "audio_s": "broken",
                "ts": "2026-01-01T14:00:00",
            },
        ]
        (tmp_path / "history.jsonl").write_text(
            "".join(json.dumps(entry) + "\n" for entry in entries),
            encoding="utf-8",
        )

        stats = compute_stats(today=today, typing_wpm=40, storage_dir=tmp_path)

        assert stats["dictations"] == 4
        assert stats["commands"] == 1
        assert stats["total_words"] == 8
        assert stats["audio_seconds"] == 0.0
        assert stats["wpm"] == 0
        assert stats["minutes_saved"] == 0.2
        assert stats["streak_days"] == 1

    def test_compute_stats_keeps_valid_audio_durations_when_some_entries_are_invalid(
        self, tmp_path
    ):
        entries = [
            {"text": "one two", "task": "transcribe", "audio_s": 12, "ts": "2026-01-01T10:00:00"},
            {
                "text": "three four",
                "task": "transcribe",
                "audio_s": "unknown",
                "ts": "2026-01-01T11:00:00",
            },
            {
                "text": "five six",
                "task": "transcribe",
                "audio_s": "nan",
                "ts": "2026-01-01T12:00:00",
            },
            {
                "text": "seven eight",
                "task": "transcribe",
                "audio_s": -5,
                "ts": "2026-01-01T13:00:00",
            },
            {"text": "nine ten", "task": "transcribe", "ts": "2026-01-01T14:00:00"},
            {
                "text": "open chrome",
                "task": "command",
                "audio_s": "broken",
                "ts": "2026-01-01T15:00:00",
            },
        ]
        (tmp_path / "history.jsonl").write_text(
            "".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8"
        )

        stats = compute_stats(today=datetime.date(2026, 1, 1), storage_dir=tmp_path)

        assert stats["dictations"] == 5
        assert stats["commands"] == 1
        assert stats["total_words"] == 10
        assert stats["audio_seconds"] == 12.0
        assert stats["wpm"] == 50
        assert stats["streak_days"] == 1

    def test_compute_stats_metrics(self, tmp_path):
        today = datetime.date(2026, 11, 15)
        # Add 2 dictations of 10 words each over 6 seconds total
        append_history(
            HistoryEntry(
                text="one two three four five six seven eight nine ten",
                task="transcribe",
                audio_s=3.0,
                app="code.exe",
                ts="2026-11-15T10:00:00",
            ),
            storage_dir=tmp_path,
        )
        append_history(
            HistoryEntry(
                text="eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty",
                task="transcribe",
                audio_s=3.0,
                app="code.exe",
                ts="2026-11-15T10:05:00",
            ),
            storage_dir=tmp_path,
        )
        append_history(
            HistoryEntry(
                text="volume up",
                task="command",
                audio_s=1.0,
                ts="2026-11-15T10:10:00",
            ),
            storage_dir=tmp_path,
        )

        stats = compute_stats(today=today, typing_wpm=40, storage_dir=tmp_path)
        assert stats["dictations"] == 2
        assert stats["commands"] == 1
        assert stats["total_words"] == 20
        assert stats["audio_seconds"] == 6.0
        # 20 words in 6 seconds = 200 WPM
        assert stats["wpm"] == 200
        # Time saved > 0 vs 40 WPM manual typing
        assert stats["minutes_saved"] > 0
        assert stats["streak_days"] == 1
        assert stats["top_apps"][0] == ("code.exe", 2)
