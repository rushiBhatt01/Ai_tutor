"""Run existing pytest targets with external sockets blocked."""
import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
for flag in ("GROQ_FALLBACK_ENABLED", "SEMANTIC_SLIDES_ENABLED", "SEMANTIC_ANIMATION_ENABLED"):
    os.environ[flag] = "false"
for key in ("CEREBRAS_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY", "GOOGLE_API_KEY"):
    os.environ[key] = "offline-placeholder"

blocked = set()


def guard(event, args):
    if event == "socket.connect":
        address = args[1]
        allowed = isinstance(address, tuple) and address[0] in {"127.0.0.1", "::1"}
    elif event == "socket.getaddrinfo":
        allowed = args[0] in {"127.0.0.1", "::1", "localhost", None}
    else:
        return
    if not allowed:
        blocked.add(event)
        raise OSError("External sockets disabled for offline verification")


class OfflineTests:
    def pytest_collection_modifyitems(self, items):
        for item in items:
            if item.name == "test_create_speech_real_synthesis":
                item.add_marker(pytest.mark.skip(reason="Live Edge TTS CLI requires internet"))


sys.addaudithook(guard)
exit_code = pytest.main(sys.argv[1:], plugins=[OfflineTests()])
print("Blocked external socket audit events:", sorted(blocked))
raise SystemExit(exit_code or int(bool(blocked)))
