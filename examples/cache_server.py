"""Isolated vLLM experiments for Linux/WSL. Run modes sequentially."""
import argparse
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def launch(mode, port):
    model = os.environ["VLLM_MODEL"]
    blocks = 64 if mode in ("large", "adaptive", "adaptive_inv") else 36
    cmd = [os.environ.get("VLLM_BIN", "vllm"), "serve", model, "--served-model-name", "kv-probe",
           "--host", "127.0.0.1", "--port", str(port), "--enforce-eager",
           "--dtype", "float16",
           "--max-model-len", "2048", "--max-num-seqs", "4", "--gpu-memory-utilization", "0.70",
           "--block-size", "64", "--num-gpu-blocks-override", str(blocks),
           "--no-enable-prefix-caching" if mode in ("off", "chunked", "invariant_off") else "--enable-prefix-caching",
           "--enable-prompt-tokens-details", "--shutdown-timeout", "10"]
    if mode == "chunked":
        cmd.extend(["--enable-chunked-prefill", "--max-num-batched-tokens", "256"])
    env = dict(os.environ, VLLM_USE_FLASHINFER_SAMPLER="0",
               VLLM_BATCH_INVARIANT=str(int(mode in ("invariant", "invariant_off", "adaptive_inv"))))
    env.pop("VLLM_MODEL")
    env.pop("VLLM_BIN", None)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", port))
    logs = ROOT / "build" / "cache_probe"
    logs.mkdir(parents=True, exist_ok=True)
    base = f"http://127.0.0.1:{port}"
    with (logs / f"{mode}.log").open("w") as log:
        server = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env)
        try:
            deadline = time.monotonic() + 900
            while time.monotonic() < deadline:
                if server.poll() is not None:
                    raise RuntimeError(f"vLLM exited, see {log.name}")
                try:
                    with urllib.request.urlopen(base + "/health", timeout=2):
                        break
                except OSError:
                    time.sleep(1)
            else:
                raise TimeoutError("health check")
            script = "stability_live.py" if mode.startswith("adaptive") else "cache_probe.py"
            subprocess.run([sys.executable, str(ROOT / "examples" / script), base,
                            mode, Path(model).name], check=True)
        finally:
            server.send_signal(signal.SIGINT)
            try:
                server.wait(60)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("modes", nargs="+", choices=["small", "large", "off", "invariant", "invariant_off", "chunked", "adaptive", "adaptive_inv"])
    parser.add_argument("--port", type=int, default=18142)
    args = parser.parse_args()
    for i, mode in enumerate(args.modes):
        launch(mode, args.port + i)
