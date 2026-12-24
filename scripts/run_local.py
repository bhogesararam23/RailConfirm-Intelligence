#!/usr/bin/env python3
"""Set up and run RailConfirm on this machine with one command.

    python scripts/run_local.py --demo     # working predictions from generated data
    python scripts/run_local.py            # the real product: abstains, no approved model

The first run creates ``backend/.venv``, installs both dependency sets and, with
``--demo``, builds the synthetic demonstration (ADR-0053). That needs network access to
PyPI and npm. Later runs reuse all of it and need no network. Both servers bind to
127.0.0.1 only. Press Ctrl-C to stop them.

``--demo`` answers from computer-generated bookings. Every such answer is labelled
synthetic, and it says nothing about real tickets.

Standard library only, so it runs before anything is installed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
FRONTEND_DIR = REPO_ROOT / "frontend"
VENV_DIR = BACKEND_DIR / ".venv"
DEMO_DIR = REPO_ROOT / "data" / "demo"

MIN_PYTHON = (3, 11)
MIN_NODE_MAJOR = 20
START_TIMEOUT = 120.0

# Must match DEMO_VERSIONS in backend/railconfirm/demo/build.py; a test holds them together.
DEMO_VERSION = "demo_v1"
DEMO_VERSION_CNF_OR_RAC = "demo_v1_cnf_or_rac"


class SetupError(RuntimeError):
    """Something the person running this has to fix, in words they can act on."""


def venv_python() -> Path:
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def run(command: list[str], *, cwd: Path, what: str) -> None:
    print(f"==> {what}", flush=True)
    if subprocess.run(command, cwd=cwd, check=False).returncode != 0:
        raise SetupError(f"{what} failed; the output above says why.")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def installed_for(marker: Path, source: Path) -> bool:
    return marker.is_file() and marker.read_text(encoding="utf-8").strip() == digest(source)


# ── Setup ──────────────────────────────────────────────────────────────────────


def ensure_backend() -> None:
    """Create the virtual environment and install, once per version of pyproject.toml."""
    source = BACKEND_DIR / "pyproject.toml"
    marker = VENV_DIR / ".railconfirm-installed"
    if not venv_python().is_file():
        if sys.version_info < MIN_PYTHON:
            raise SetupError(
                f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer is needed; this is "
                f"{sys.version_info.major}.{sys.version_info.minor}."
            )
        run(
            [sys.executable, "-m", "venv", str(VENV_DIR)],
            cwd=BACKEND_DIR,
            what="Creating backend/.venv",
        )
    if installed_for(marker, source):
        return
    python = str(venv_python())
    has_pip = (
        subprocess.run([python, "-m", "pip", "--version"], capture_output=True, check=False)
        .returncode
        == 0
    )
    if not has_pip:
        # An environment created by uv has no pip. If it already has the package, use it.
        probe = subprocess.run(
            [python, "-c", "import railconfirm, uvicorn, sklearn"],
            cwd=REPO_ROOT,
            capture_output=True,
            check=False,
        )
        if probe.returncode != 0:
            raise SetupError(
                "backend/.venv has no pip and is missing dependencies. Install them with "
                "`uv pip install -e .` in backend/, or delete backend/.venv and run this again."
            )
        return
    run(
        [python, "-m", "pip", "install", "--quiet", "-e", "."],
        cwd=BACKEND_DIR,
        what="Installing backend dependencies",
    )
    marker.write_text(digest(source), encoding="utf-8")


def node_tools() -> tuple[str, str]:
    node = shutil.which("node")
    npm = shutil.which("npm") or shutil.which("npm.cmd")
    if node is None or npm is None:
        raise SetupError(
            f"Node.js {MIN_NODE_MAJOR} or newer with npm is needed for the web page. Install "
            "it from https://nodejs.org, or pass --api-only to run the backend alone."
        )
    version = subprocess.run([node, "--version"], capture_output=True, text=True, check=False)
    major = version.stdout.strip().lstrip("v").split(".")[0]
    if not major.isdigit() or int(major) < MIN_NODE_MAJOR:
        raise SetupError(f"Node.js {MIN_NODE_MAJOR} or newer is needed; found {version.stdout.strip()}.")
    return node, npm


def ensure_frontend(npm: str) -> None:
    source = FRONTEND_DIR / "package-lock.json"
    marker = FRONTEND_DIR / "node_modules" / ".railconfirm-installed"
    if installed_for(marker, source):
        return
    run(
        [npm, "ci", "--no-audit", "--no-fund"],
        cwd=FRONTEND_DIR,
        what="Installing frontend dependencies",
    )
    marker.write_text(digest(source), encoding="utf-8")


def ensure_demo() -> None:
    run(
        [
            str(venv_python()), "-m", "railconfirm.demo", "build",
            "--out", str(DEMO_DIR), "--if-stale",
        ],
        cwd=BACKEND_DIR,
        what="Preparing the synthetic demonstration (about 15 seconds the first time)",
    )


# ── Servers ────────────────────────────────────────────────────────────────────


def require_free_port(port: int, flag: str) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if os.name != "nt":
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(("127.0.0.1", port))
        except OSError as exc:
            raise SetupError(
                f"Port {port} is already in use. Stop what is using it, or pass {flag} <port>."
            ) from exc


def backend_environment(
    *, demo: bool, frontend_port: int, journal: bool = False
) -> dict[str, str]:
    """The settings this run needs, on top of whatever the person configured.

    Demonstration state lives entirely under ``data/demo``, so its reports, batches and
    artifacts can never be mixed with the ones a normal run uses.
    """
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["RAILCONFIRM_CORS_ALLOWED_ORIGINS"] = json.dumps(
        [f"http://127.0.0.1:{frontend_port}", f"http://localhost:{frontend_port}"]
    )
    if demo or journal:
        # Not set to false otherwise: the person may have enabled it in .env.
        env["RAILCONFIRM_OUTCOME_JOURNAL"] = "true"
    if demo:
        env.update(
            {
                "RAILCONFIRM_DEMO_MODE": "true",
                "RAILCONFIRM_MODELS_DIR": str(DEMO_DIR / "models"),
                "RAILCONFIRM_ACTIVE_MODEL_VERSION": DEMO_VERSION,
                "RAILCONFIRM_ACTIVE_MODEL_VERSION_CNF_OR_RAC": DEMO_VERSION_CNF_OR_RAC,
                "RAILCONFIRM_DATA_VERSION": "synthetic-demonstration-v1",
                # History still needs the per-request checkbox (ADR-0012).
                "RAILCONFIRM_PERSIST_PREDICTIONS": "true",
                "RAILCONFIRM_STORAGE_DIR": str(DEMO_DIR / "storage"),
                "RAILCONFIRM_OPERATOR_ENABLED": "true",
                "RAILCONFIRM_OPERATOR_DIR": str(DEMO_DIR / "operator"),
            }
        )
    return env


def start(command: list[str], *, cwd: Path, env: dict[str, str]) -> subprocess.Popen[bytes]:
    if os.name == "nt":
        return subprocess.Popen(
            command, cwd=cwd, env=env, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
        )
    # Its own process group, so stopping it also stops the workers it started.
    return subprocess.Popen(command, cwd=cwd, env=env, start_new_session=True)


def stop(process: subprocess.Popen[bytes]) -> None:
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True, check=False
        )
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)


def wait_for(url: str, process: subprocess.Popen[bytes], name: str) -> None:
    # Loopback must never go through a configured HTTP proxy.
    opener = build_opener(ProxyHandler({}))
    deadline = time.monotonic() + START_TIMEOUT
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise SetupError(f"The {name} stopped with code {process.returncode} while starting.")
        try:
            with opener.open(url, timeout=START_TIMEOUT) as response:
                if response.status == 200:
                    return
        except (URLError, OSError):
            time.sleep(0.3)
    raise SetupError(f"The {name} did not answer {url} within {START_TIMEOUT:.0f} seconds.")


def read_health(api: str) -> dict[str, object]:
    opener = build_opener(ProxyHandler({}))
    with opener.open(f"{api}/v1/health", timeout=10) as response:
        body: dict[str, object] = json.load(response)
    return body


def describe_mode(health: dict[str, object]) -> list[str]:
    """Say what the server reports, not what was asked for.

    The backend also reads the shell and ``.env``, so a run without ``--demo`` may still
    be a demonstration, or may have an approved model.
    """
    if health.get("demonstration_mode"):
        return ["SYNTHETIC DEMONSTRATION. Any number comes from generated bookings."]
    if health.get("model_available"):
        return [f"normal, using approved model {health.get('model_version')}."]
    return [
        f"normal. Predictions abstain: no usable model ({health.get('registry_status')}).",
        "Add --demo to see working predictions from generated data.",
    ]


def interrupt(_signum: int, _frame: object) -> None:
    raise KeyboardInterrupt


def stop_signals() -> list[signal.Signals]:
    """Ctrl-C, a supervisor's stop request, and the terminal being closed."""
    names = ("SIGINT", "SIGTERM", "SIGHUP")
    return [getattr(signal, name) for name in names if hasattr(signal, name)]


def stop_all(processes: list[subprocess.Popen[bytes]]) -> None:
    """Stop every server, even if the person presses Ctrl-C again while waiting.

    The servers are in their own sessions, so one that is skipped here keeps its port
    after this script has gone.
    """
    for signum in stop_signals():
        signal.signal(signum, signal.SIG_IGN)
    for process in reversed(processes):
        stop(process)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Set up and run RailConfirm on this machine.",
        epilog="Without --demo every prediction abstains, because no dataset is approved.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="answer from the labelled synthetic demonstration instead of abstaining",
    )
    parser.add_argument(
        "--journal",
        action="store_true",
        help="let bookings be tracked on this machine until their chart is known",
    )
    parser.add_argument("--api-only", action="store_true", help="do not start the web page")
    parser.add_argument("--backend-port", type=int, default=8000)
    parser.add_argument("--frontend-port", type=int, default=3000)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    api = f"http://127.0.0.1:{args.backend_port}"
    web = f"http://127.0.0.1:{args.frontend_port}"
    processes: list[subprocess.Popen[bytes]] = []
    for signum in stop_signals():
        # Under nohup a hangup is already ignored, and should stay that way.
        if signal.getsignal(signum) is not signal.SIG_IGN:
            signal.signal(signum, interrupt)
    try:
        node = npm = ""
        if not args.api_only:
            node, npm = node_tools()
            require_free_port(args.frontend_port, "--frontend-port")
        require_free_port(args.backend_port, "--backend-port")
        ensure_backend()
        if args.demo:
            ensure_demo()
        if not args.api_only:
            ensure_frontend(npm)

        print("==> Starting", flush=True)
        backend = start(
            [
                str(venv_python()), "-m", "uvicorn", "railconfirm.api.app:app",
                "--host", "127.0.0.1", "--port", str(args.backend_port),
            ],
            cwd=BACKEND_DIR,
            env=backend_environment(
                demo=args.demo, frontend_port=args.frontend_port, journal=args.journal
            ),
        )
        processes.append(backend)
        wait_for(f"{api}/v1/health", backend, "backend")
        health = read_health(api)
        if not args.api_only:
            env = os.environ.copy()
            env.update({"NEXT_PUBLIC_API_URL": api, "NEXT_TELEMETRY_DISABLED": "1"})
            next_bin = FRONTEND_DIR / "node_modules" / "next" / "dist" / "bin" / "next"
            frontend = start(
                [node, str(next_bin), "dev", "-H", "127.0.0.1", "-p", str(args.frontend_port)],
                cwd=FRONTEND_DIR,
                env=env,
            )
            processes.append(frontend)
            wait_for(web, frontend, "web page")

        print("\nRailConfirm is running.")
        if not args.api_only:
            print(f"  Web page : {web}")
        print(f"  API docs : {api}/docs")
        first, *rest = describe_mode(health)
        print(f"  Mode     : {first}")
        for line in rest:
            print(f"             {line}")
        print("Press Ctrl-C to stop.", flush=True)
        while all(process.poll() is None for process in processes):
            time.sleep(0.5)
        raise SetupError("A server stopped unexpectedly; its output is above.")
    except KeyboardInterrupt:
        print("\nStopping.")
        return 0
    except SetupError as exc:
        print(f"\nCannot run: {exc}", file=sys.stderr)
        return 1
    finally:
        stop_all(processes)


if __name__ == "__main__":
    sys.exit(main())
