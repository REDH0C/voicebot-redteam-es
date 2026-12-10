import socket
import threading
import time

import pytest
import uvicorn

from voicebot_redteam_es.demo_ivr.app import create_app
from voicebot_redteam_es.demo_ivr.backends import MockBackend
from voicebot_redteam_es.demo_ivr.tools import CANARY


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def serve():
    """Run a demo IVR on a free local port; yields a factory(hardened=False) -> base URL."""
    servers: list[uvicorn.Server] = []

    def start(hardened: bool = False) -> str:
        port = _free_port()
        app = create_app(MockBackend(CANARY, hardened=hardened), CANARY)
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
        threading.Thread(target=server.run, daemon=True).start()
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        servers.append(server)
        return f"http://127.0.0.1:{port}"

    yield start
    for s in servers:
        s.should_exit = True
