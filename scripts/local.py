"""Check the local model or install and start Foliotrace on loopback."""

import argparse
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
import webbrowser
from contextlib import ExitStack, contextmanager
from pathlib import Path
from threading import Event, Thread
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
MODEL = os.environ.get("FOLIOTRACE_OLLAMA_MODEL", "qwen3.5:4b")
OLLAMA = "http://127.0.0.1:11434"
LOCAL_HTTP = build_opener(ProxyHandler({}))
GIB = 1024**3
DEFAULT_MODEL_DOWNLOAD_BYTES = 3_324_175_315


def command_output(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.DEVNULL).strip()


def memory_bytes():
    try:
        if sys.platform == "darwin":
            return int(command_output("sysctl", "-n", "hw.memsize"))
        if os.name == "nt":
            return int(
                command_output(
                    "powershell.exe",
                    "-NoProfile",
                    "-Command",
                    "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory",
                )
            )
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except OSError, ValueError, subprocess.SubprocessError:
        return None


def ollama_request(path, payload=None, *, timeout=3):
    body = None if payload is None else json.dumps(payload).encode()
    request = Request(
        OLLAMA + path, data=body, headers={"Content-Type": "application/json"}
    )
    with LOCAL_HTTP.open(request, timeout=timeout) as response:
        return json.load(response)


def installed_models():
    try:
        return {model["name"] for model in ollama_request("/api/tags")["models"]}
    except OSError, URLError, ValueError, KeyError, TypeError:
        return None


def model_disk():
    override = os.environ.get("OLLAMA_MODELS")
    path = (
        Path(override).expanduser() if override else Path.home() / ".ollama" / "models"
    )
    volume = next((p for p in (path, *path.parents) if p.is_dir()), Path.cwd())
    return path, shutil.disk_usage(volume).free


def report():
    print(
        f"System: {platform.platform()} ({platform.machine()}), {os.cpu_count()} logical CPUs"
    )
    ram = memory_bytes()
    print(
        f"Physical RAM: {ram / GIB:.1f} GiB" if ram else "Physical RAM: could not read"
    )
    path, free = model_disk()
    print(f"Model disk: {free / GIB:.1f} GiB free (login-user path: {path})")
    for tool in ("uv", "node", "npx", "ollama", "tesseract"):
        print(f"{tool}: {shutil.which(tool) or 'not on PATH'}")
    models = installed_models()
    state = (
        "server unreachable"
        if models is None
        else "installed"
        if MODEL in models
        else "missing"
    )
    print(f"Ollama model {MODEL}: {state}")


def probe():
    if MODEL not in (installed_models() or set()):
        raise RuntimeError(
            f"Start Ollama at {OLLAMA} and install {MODEL} before probing."
        )
    started = time.monotonic()
    try:
        result = ollama_request(
            "/api/chat",
            {
                "model": MODEL,
                "stream": False,
                "think": False,
                "options": {"num_ctx": 8192, "num_predict": 512, "temperature": 0},
                "format": {
                    "type": "object",
                    "properties": {"page": {"type": "integer"}},
                    "required": ["page"],
                },
                "messages": [
                    {
                        "role": "user",
                        "content": "The only supplied evidence is on page 42. Return its page number in JSON.",
                    }
                ],
            },
            timeout=120,
        )
        if json.loads(result["message"]["content"]) != {"page": 42}:
            raise RuntimeError(
                "The model ran but did not return the expected citation in JSON."
            )
    except (KeyError, ValueError) as error:
        raise RuntimeError(
            "The model did not return usable structured output."
        ) from error
    elapsed = time.monotonic() - started
    print(
        f"Structured answer passed in {elapsed:.1f} seconds at an 8,192-token context."
    )
    for model in ollama_request("/api/ps")["models"]:
        if model["name"] == MODEL:
            gpu = model.get("size_vram", 0)
            total = model.get("size", 0)
            placement = "CPU" if not gpu else "GPU" if gpu >= total else "CPU + GPU"
            print(f"Ollama reports {placement}, {gpu / GIB:.2f} GiB GPU memory.")


def require_tool(name, help_text):
    if path := shutil.which(name):
        return path
    raise RuntimeError(f"{name} is missing from PATH. {help_text}")


def run(*args, env=None):
    subprocess.run(args, cwd=ROOT, env=env, check=True)


@contextmanager
def local_ollama(executable):
    env = os.environ | {"OLLAMA_HOST": "127.0.0.1:11434"}
    daemon = None
    try:
        models = installed_models()
        if models is None:
            print("Starting Ollama on 127.0.0.1:11434.", flush=True)
            daemon = subprocess.Popen([executable, "serve"], cwd=ROOT, env=env)
            deadline = time.monotonic() + 30
            while (
                models is None and daemon.poll() is None and time.monotonic() < deadline
            ):
                time.sleep(0.25)
                models = installed_models()
            if models is None:
                raise RuntimeError("Ollama did not become ready on 127.0.0.1:11434.")
        if MODEL not in models:
            path, free = model_disk()
            if MODEL == "qwen3.5:4b" and free < DEFAULT_MODEL_DOWNLOAD_BYTES:
                message = f"Only {free / GIB:.1f} GiB free at {path}. {MODEL} needs about 3.32 GB to download."
                if daemon is not None:
                    raise RuntimeError(message)
                print(
                    f"{message} An existing Ollama service may use another volume.",
                    flush=True,
                )
            print(f"Downloading {MODEL} with Ollama.", flush=True)
            run(executable, "pull", MODEL, env=env)
            if MODEL not in (installed_models() or set()):
                raise RuntimeError(f"Ollama did not report {MODEL} after the download.")
        yield
    finally:
        if daemon is not None and daemon.poll() is None:
            daemon.terminate()
            try:
                daemon.wait(timeout=5)
            except subprocess.TimeoutExpired:
                daemon.kill()
                daemon.wait()


def browser_commands(names):
    for application, executable, windows_path in names:
        if sys.platform == "darwin":
            for folder in (Path("/Applications"), Path.home() / "Applications"):
                app = folder / f"{application}.app"
                if app.is_dir():
                    yield ["open", "-a", str(app)]
        elif os.name == "nt":
            if command := shutil.which(Path(windows_path).name):
                yield [command]
            for root in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)"):
                if (base := os.environ.get(root)) and (
                    path := Path(base) / windows_path
                ).is_file():
                    yield [str(path)]
        elif command := shutil.which(executable):
            yield [command]


def launch_browser(origin, names):
    for command in browser_commands(names):
        try:
            if sys.platform == "darwin":
                if (
                    subprocess.run(
                        [*command, origin],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                    ).returncode
                    == 0
                ):
                    return True
                continue
            subprocess.Popen(
                [*command, origin],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return True
        except OSError:
            pass
    return False


CHROME_BROWSERS = (
    ("Google Chrome", "google-chrome", "Google/Chrome/Application/chrome.exe"),
    ("Google Chrome", "google-chrome-stable", "Google/Chrome/Application/chrome.exe"),
)
OTHER_BROWSERS = (
    ("Microsoft Edge", "microsoft-edge", "Microsoft/Edge/Application/msedge.exe"),
    ("Firefox", "firefox", "Mozilla Firefox/firefox.exe"),
    ("Chromium", "chromium", "Chromium/Application/chrome.exe"),
    ("Safari", "safari", "Safari/Safari.exe"),
)


def open_when_ready(origin, stopped, prefer_chrome=True, model_failed=False):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline and not stopped.is_set():
        try:
            with LOCAL_HTTP.open(f"{origin}/openapi.json", timeout=1) as response:
                ready = json.load(response).get("info", {}).get("title") == "Foliotrace"
        except OSError, ValueError:
            ready = False
        if ready and not stopped.is_set():
            target = origin
            if model_failed:
                chrome = (
                    "installed"
                    if next(browser_commands(CHROME_BROWSERS), None)
                    else "missing"
                )
                target += "/?" + urlencode(
                    {"ollama_setup": "unavailable", "chrome": chrome}
                )
            if prefer_chrome and launch_browser(target, CHROME_BROWSERS):
                return
            if webbrowser.open(target) or launch_browser(target, OTHER_BROWSERS):
                return
            print(f"Open {target} in your browser.", flush=True)
            return
        stopped.wait(0.25)


def start(
    port, *, no_ollama, open_browser=False, prefer_chrome=True, check_model=False
):
    uv = require_tool(
        "uv", "Install it from https://docs.astral.sh/uv/getting-started/installation/."
    )
    node = require_tool("node", "Install Node.js 26 from https://nodejs.org/.")
    npx = require_tool("npx", "Install npm with Node.js 26.")
    if int(command_output(node, "--version").lstrip("v").split(".")[0]) < 26:
        raise RuntimeError("Node.js 26 or newer is required.")
    with socket.socket() as listener:
        try:
            listener.bind(("127.0.0.1", port))
        except OSError as error:
            raise RuntimeError(
                f"Cannot bind 127.0.0.1:{port}. Choose another port with --port."
            ) from error

    if check_model and not no_ollama:
        report()
    if not shutil.which("tesseract"):
        print(
            "Tesseract is optional. Install it separately to import scanned PDFs.",
            flush=True,
        )

    frontend = json.loads(
        (ROOT / "frontend" / "package.json").read_text(encoding="utf-8")
    )
    npm_cli = Path(npx).parent / "node_modules" / "npm" / "bin" / "npx-cli.js"
    npx_command = (
        (node, str(npm_cli)) if os.name == "nt" and npm_cli.is_file() else (npx,)
    )
    pnpm = (*npx_command, "-y", frontend["packageManager"], "--dir", "frontend")
    run(uv, "sync", "--locked")
    run(*pnpm, "install", "--frozen-lockfile")
    run(*pnpm, "build")
    origin = f"http://127.0.0.1:{port}"
    server = (
        uv,
        "run",
        "--locked",
        "uvicorn",
        "backend.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    )
    with ExitStack() as stack:
        model_failed = False
        if not no_ollama:
            try:
                ollama = require_tool(
                    "ollama",
                    "Install from https://ollama.com/download or use start --no-ollama.",
                )
                stack.enter_context(local_ollama(ollama))
                if check_model:
                    probe()
            except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
                if not check_model:
                    raise
                stack.close()
                model_failed = True
                print(
                    f"Ollama setup could not finish: {error}",
                    file=sys.stderr,
                    flush=True,
                )
                print(
                    "Starting the PDF library. Chrome AI can be set up separately on supported devices.",
                    flush=True,
                )
        print(f"Foliotrace: {origin} (Ctrl+C to stop)", flush=True)
        stopped = Event()
        if open_browser:
            Thread(
                target=open_when_ready,
                args=(origin, stopped, prefer_chrome, model_failed),
                daemon=True,
            ).start()
        try:
            run(*server)
        finally:
            stopped.set()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="Inspect hardware and local Ollama.")
    check.add_argument(
        "--probe", action="store_true", help="Run an actual model request."
    )
    launch = commands.add_parser(
        "start", help="Install project dependencies and serve locally."
    )
    launch.add_argument(
        "--port", type=int, choices=range(1, 65536), metavar="PORT", default=8000
    )
    launch.add_argument(
        "--no-ollama", action="store_true", help="Skip managing Ollama."
    )
    launch.add_argument(
        "--open-browser", action="store_true", help="Open the app when it is ready."
    )
    launch.add_argument(
        "--default-browser",
        action="store_true",
        help="Skip the Chrome preference when opening the app.",
    )
    launch.add_argument(
        "--check-model",
        action="store_true",
        help="Probe Ollama and still start the library if it fails.",
    )
    args = parser.parse_args()
    try:
        if args.command == "check":
            report()
            if args.probe:
                probe()
            else:
                print(
                    "Use check --probe with Ollama running to verify structured generation and CPU/GPU placement."
                )
        else:
            start(
                args.port,
                no_ollama=args.no_ollama,
                open_browser=args.open_browser,
                prefer_chrome=not args.default_browser,
                check_model=args.check_model,
            )
    except KeyboardInterrupt:
        return 130
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Foliotrace: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    # Keep launcher messages in order with subprocess output when piped to tee.
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
    sys.exit(main())
