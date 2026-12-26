import os
import sys
import tempfile
from unittest.mock import MagicMock, patch
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from functions.audio.create_speech_function import create_speech


def test_create_speech_empty_text():
    with pytest.raises(ValueError, match="Cannot synthesize speech from empty"):
        create_speech("", "output.wav", "en-IE-ConnorNeural")
    with pytest.raises(ValueError, match="Cannot synthesize speech from empty"):
        create_speech("   ", "output.wav", "en-IE-ConnorNeural")


def test_create_speech_empty_path():
    with pytest.raises(ValueError, match="Audio output path must be specified"):
        create_speech("Hello", "", "en-IE-ConnorNeural")


def test_create_speech_real_synthesis():
    with tempfile.TemporaryDirectory() as tmp_dir:
        out_path = os.path.join(tmp_dir, "nested", "test_audio.wav")
        result = create_speech("This is a live unit test for speech generation.", out_path, "en-IE-ConnorNeural")
        
        assert result == out_path
        assert os.path.exists(out_path)
        assert os.path.getsize(out_path) > 1000


def test_create_speech_cli_failure_raises_runtime_error():
    with tempfile.TemporaryDirectory() as tmp_dir:
        out_path = os.path.join(tmp_dir, "test_fail.wav")
        mock_proc = MagicMock()
        mock_proc.returncode = 1
        mock_proc.stderr = "WSServerHandshakeError: 403"

        with patch("subprocess.run", return_value=mock_proc):
            with pytest.raises(RuntimeError, match="create_speech failed after 2 attempt"):
                create_speech("Hello world", out_path, "en-IE-ConnorNeural")
        
        assert not os.path.exists(out_path)


def test_create_speech_zero_byte_output_detected_and_cleaned():
    with tempfile.TemporaryDirectory() as tmp_dir:
        out_path = os.path.join(tmp_dir, "empty.wav")

        def fake_run(*args, **kwargs):
            # Create a 0-byte file mimicking failed edge-tts
            with open(out_path, "wb") as f:
                pass
            mock = MagicMock()
            mock.returncode = 0
            return mock

        with patch("subprocess.run", side_effect=fake_run):
            with pytest.raises(RuntimeError, match="create_speech failed"):
                create_speech("Hello world", out_path, "en-IE-ConnorNeural")

        # The zero-byte file must be cleaned up to protect downstream Wav2Lip
        assert not os.path.exists(out_path)
