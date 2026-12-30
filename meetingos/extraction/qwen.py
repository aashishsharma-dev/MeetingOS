"""Private, CPU-only llama.cpp process. No inherited proxy, TCP port or hosted fallback."""

import hashlib
import os
import subprocess
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

import httpx
from pydantic import ValidationError

from meetingos import ROOT

from .contracts import Draft, Mention, Transcript

MODEL = "Qwen2.5-1.5B-Instruct-Q4_K_M"
WEIGHTS_SHA = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
PROMPT = Path(__file__).with_name("prompts").joinpath("v1.txt").read_text()
CONFIG = {"temperature": 0, "seed": 42, "max_tokens": 768, "stream": False}
SLOT = Lock()
Provider = Callable[[Transcript], tuple[Draft, int | None]]


class LocalError(RuntimeError):
    """Messages may be displayed without leaking model output or filesystem paths."""


def locations() -> tuple[Path, Path]:
    server = Path(os.getenv("MEETINGOS_LLAMA_SERVER", ROOT / ".local/llama-server")).expanduser()
    model = Path(os.getenv("MEETINGOS_QWEN_MODEL", ROOT / ".local/qwen.gguf")).expanduser()
    return server.resolve(), model.resolve()


def available() -> bool:
    server, model = locations()
    return server.is_file() and os.access(server, os.X_OK) and model.is_file()


@lru_cache(maxsize=2)
def _check_weights(path: Path, modified: int, size: int) -> None:
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != WEIGHTS_SHA:
            raise LocalError("Unexpected weights. Select the evaluated Qwen 1.5B Q4_K_M file.")


def payload(transcript: Transcript) -> dict:
    import json

    data = {
        "date": transcript.date,
        "timezone": transcript.timezone,
        "lines": [turn.model_dump() for turn in transcript.turns],
    }
    # Inline the small item schema for the local grammar compiler.
    schema = {
        "type": "object",
        "properties": {"items": {"type": "array", "items": Mention.model_json_schema()}},
        "required": ["items"],
        "additionalProperties": False,
    }
    return {
        **CONFIG,
        "model": MODEL,
        "messages": [
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "mentions", "strict": True, "schema": schema},
        },
    }


def complete(client: httpx.Client, transcript: Transcript) -> tuple[Draft, int | None]:
    try:
        response = client.post("/v1/chat/completions", json=payload(transcript))
        response.raise_for_status()
        body = response.json()
        choice = body["choices"][0]
        if choice["finish_reason"] != "stop":
            raise LocalError("Qwen returned an incomplete response.")
        draft = Draft.model_validate_json(choice["message"]["content"])
        return draft, body.get("usage", {}).get("total_tokens")
    except httpx.TimeoutException:
        raise LocalError("Local inference timed out.") from None
    except httpx.HTTPError:
        raise LocalError("Local model request failed. Check context size and runtime.") from None
    except (KeyError, TypeError, IndexError, ValueError, ValidationError, AttributeError):
        raise LocalError("Qwen returned an invalid structured response.") from None


@contextmanager
def session() -> Iterator[Provider]:
    if not available():
        raise LocalError("Local Qwen files are unavailable. Rules can run independently.")
    if not SLOT.acquire(blocking=False):
        raise LocalError("Local Qwen is busy. Try again shortly.")
    try:
        server, model = locations()
        stat = model.stat()
        _check_weights(model, stat.st_mtime_ns, stat.st_size)
        with TemporaryDirectory(prefix="mos-", dir="/tmp") as folder:
            socket = str(Path(folder) / "inference.sock")
            command = [
                str(server),
                "-m",
                str(model),
                "--host",
                socket,
                "--alias",
                MODEL,
                "--no-webui",
                "--no-slots",
                "--no-warmup",
                "--log-disable",
                "-ngl",
                "0",
                "-c",
                "4096",
                "-t",
                "5",
                "-np",
                "1",
            ]
            process = subprocess.Popen(
                command,
                cwd=folder,
                env={},
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            try:
                with httpx.Client(
                    transport=httpx.HTTPTransport(uds=socket),
                    trust_env=False,
                    base_url="http://localhost",
                    timeout=65,
                ) as client:
                    deadline = time.monotonic() + 30
                    while time.monotonic() < deadline and process.poll() is None:
                        try:
                            if client.get("/health", timeout=1).status_code == 200:
                                break
                        except httpx.TransportError:
                            pass
                        time.sleep(0.15)
                    else:
                        raise LocalError("Local Qwen could not start its private socket.")
                    yield lambda transcript: complete(client, transcript)
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=4)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
    except OSError:
        raise LocalError("Unable to open the configured local runtime.") from None
    finally:
        SLOT.release()
