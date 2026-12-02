"""Tests for the incremental Sherpa streaming recognizer."""

from unittest.mock import MagicMock

import numpy as np
import soxr

from kural.engine.streaming_manager import ContinuousStreamingRecognizer
from kural.engine.streaming_recognizer import SHERPA_SAMPLE_RATE, StreamingRecognizer


class TestStreamingRecognizer:
    def make_loaded(self, recording_rate: int) -> StreamingRecognizer:
        recognizer = StreamingRecognizer(recording_rate=recording_rate)
        recognizer.recognizer = MagicMock()
        recognizer.stream = MagicMock()
        recognizer.recognizer.is_ready.return_value = False
        return recognizer

    def accepted_audio(self, recognizer: StreamingRecognizer) -> np.ndarray:
        return np.concatenate(
            [call.args[1] for call in recognizer.stream.accept_waveform.call_args_list]
        )

    def test_streaming_resampler_preserves_uneven_chunk_boundaries_and_flushes(self):
        source_rate = 48000
        samples = np.random.default_rng(42).normal(size=48000).astype(np.float32)
        recognizer = self.make_loaded(source_rate)

        # Callback sizes deliberately do not align to the 3:1 source/target ratio.
        for start in range(0, len(samples), 127):
            recognizer.process_chunk(samples[start : start + 127])

        recognizer.flush_resampler()
        actual = self.accepted_audio(recognizer)
        expected = soxr.resample(samples, source_rate, SHERPA_SAMPLE_RATE).astype(np.float32)

        assert len(actual) == len(expected)
        np.testing.assert_allclose(actual, expected, rtol=1e-5, atol=1e-6)
        assert all(
            call.args[0] == SHERPA_SAMPLE_RATE
            for call in recognizer.stream.accept_waveform.call_args_list
        )

    def test_reset_discards_pending_resampler_samples_between_recordings(self):
        recognizer = self.make_loaded(48000)
        recognizer.process_chunk(np.ones(128, dtype=np.float32))
        recognizer.reset()
        recognizer.stream.accept_waveform.reset_mock()

        current = np.random.default_rng(5).normal(size=48000).astype(np.float32)
        for start in range(0, len(current), 127):
            recognizer.process_chunk(current[start : start + 127])
        recognizer.flush_resampler()

        actual = self.accepted_audio(recognizer)
        expected = soxr.resample(current, 48000, SHERPA_SAMPLE_RATE).astype(np.float32)
        np.testing.assert_allclose(actual, expected, rtol=1e-5, atol=1e-6)

    def test_changing_recording_rate_recreates_resampler_state(self):
        recognizer = self.make_loaded(48000)
        recognizer.process_chunk(np.ones(127, dtype=np.float32))
        recognizer.set_recording_rate(44100)
        recognizer.stream.accept_waveform.reset_mock()

        samples = np.random.default_rng(7).normal(size=44100).astype(np.float32)
        for start in range(0, len(samples), 113):
            recognizer.process_chunk(samples[start : start + 113])
        recognizer.flush_resampler()

        actual = self.accepted_audio(recognizer)
        expected = soxr.resample(samples, 44100, SHERPA_SAMPLE_RATE).astype(np.float32)
        np.testing.assert_allclose(actual, expected, rtol=1e-5, atol=1e-6)

    def test_same_rate_chunks_bypass_resampler(self):
        recognizer = self.make_loaded(SHERPA_SAMPLE_RATE)
        samples = np.arange(64, dtype=np.float32)
        recognizer.process_chunk(samples)
        recognizer.flush_resampler()
        np.testing.assert_array_equal(self.accepted_audio(recognizer), samples)

    def test_reset_without_loaded_model_is_safe(self):
        recognizer = StreamingRecognizer(recording_rate=48000)
        recognizer.reset()
        recognizer.flush_resampler()
        recognizer.set_recording_rate(44100)
        assert recognizer.recording_rate == 44100

    def test_flush_without_loaded_model_is_safe(self):
        recognizer = StreamingRecognizer(recording_rate=48000)
        assert recognizer.flush_resampler() == ""


def test_empty_last_chunk_flushes_soxr_stream():
    samples = np.random.default_rng(9).normal(size=1024).astype(np.float32)
    stream = soxr.ResampleStream(48000, SHERPA_SAMPLE_RATE, 1, dtype="float32")
    first = stream.resample_chunk(samples)
    tail = stream.resample_chunk(np.empty(0, dtype=np.float32), last=True)
    expected = soxr.resample(samples, 48000, SHERPA_SAMPLE_RATE).astype(np.float32)
    np.testing.assert_allclose(np.concatenate((first, tail)), expected, rtol=1e-5, atol=1e-6)
    assert len(first) + len(tail) == len(expected)


class TestStreamingResamplerBoundaries:
    def test_endpoint_flushes_resampler_before_final_result_and_reset(self):
        events: list[str] = []
        recognizer = MagicMock()
        recognizer.is_loaded.return_value = True
        recognizer.process_chunk.side_effect = lambda _chunk: events.append("process")
        recognizer.flush_resampler.side_effect = lambda: events.append("flush")
        recognizer.get_partial_result.side_effect = lambda: events.append("result") or "final words"
        recognizer.is_endpoint.side_effect = lambda: events.append("endpoint") or True
        recognizer.reset.side_effect = lambda: events.append("reset")
        emitted: list[tuple[str, bool]] = []
        manager = ContinuousStreamingRecognizer(
            recognizer, lambda text, final: emitted.append((text, final))
        )

        manager.process_chunk(np.zeros(128, dtype=np.float32))

        assert emitted == [("final words", True)]
        assert events == ["process", "result", "endpoint", "flush", "result", "reset"]

    def test_recording_reset_clears_resampler_with_decoder(self):
        events: list[str] = []
        recognizer = MagicMock()
        recognizer.is_loaded.return_value = True
        recognizer.reset.side_effect = lambda *_args: events.append("reset")
        manager = ContinuousStreamingRecognizer(recognizer)

        manager.reset()

        assert events == ["reset"]
        recognizer.reset.assert_called_once_with()

    def test_finalize_flushes_resampler_before_result_and_reset(self):
        events: list[str] = []
        recognizer = MagicMock()
        recognizer.is_loaded.return_value = True
        recognizer.flush_resampler.side_effect = lambda: events.append("flush")
        recognizer.get_partial_result.side_effect = lambda: (
            events.append("result") or "trailing words"
        )
        recognizer.reset.side_effect = lambda: events.append("reset")
        manager = ContinuousStreamingRecognizer(recognizer)

        result = manager.finalize()

        assert result == "trailing words"
        assert events == ["flush", "result", "reset"]
