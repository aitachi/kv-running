"""在 Linux/WSL 中启动独占的本地 vLLM 实例，验证冷、热请求与累计指标。"""
import json
import os
import re
import signal
import socket
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = Path(os.environ.get("KV_RESULTS", ROOT / "results")).resolve()
# 可用 VLLM_BIN 覆盖；默认使用 repos/vllm 中的官方发布环境。
VLLM = Path(os.environ.get(
    "VLLM_BIN", str(ROOT / "repos" / "vllm" / ".venv-release" / "bin" / "vllm")))
MODEL = os.environ.get("VLLM_MODEL", str(ROOT / "models" / "Qwen2.5-0.5B-Instruct"))
PORT = int(os.environ.get("VLLM_PORT", "18000"))
BASE = f"http://127.0.0.1:{PORT}"


def completion(prompt, max_tokens=16):
    """发送固定温度的非流式请求，记录主机总时间和 usage。"""
    body = json.dumps({
        "model": MODEL,
        "prompt": prompt,
        "max_tokens": max_tokens,
        "temperature": 0.0,  # 固定贪心输出，降低采样随机性。
    }).encode()
    request = urllib.request.Request(
        BASE + "/v1/completions", data=body,
        headers={"Content-Type": "application/json"})
    start = time.perf_counter()
    with urllib.request.urlopen(request, timeout=180) as response:
        payload = json.load(response)
    elapsed_ms = (time.perf_counter() - start) * 1000
    return {
        "elapsed_ms": elapsed_ms,
        "usage": payload.get("usage"),
        "text": payload["choices"][0]["text"],
    }


def metric_value(text, name):
    """汇总带任意标签的 Prometheus 计数器，同时兼容 _total 后缀。"""
    pattern = rf"^{re.escape(name)}(?:_total)?(?:\{{[^}}]*\}})?[ \t]+([0-9.eE+-]+)(?:[ \t]+\d+)?[ \t]*\r?$"
    values = re.findall(pattern, text, re.M)
    return sum(float(value) for value in values) if values else None


def verify(first, second, hits, queries):
    """要求独占测试服务，两个计数器须与两条 HTTP 响应一致。"""
    counts = []
    prompts = []
    for response in (first, second):
        usage = response.get("usage") or {}
        cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
        tokens = usage.get("prompt_tokens")
        if type(cached) is not int or type(tokens) is not int or not 0 <= cached < tokens:
            raise ValueError("missing or invalid token counts")
        counts.append(cached)
        prompts.append(tokens)
    if counts[0] or not counts[1]:
        raise ValueError("expected a cold first request and a prefix hit on the second")
    if hits != sum(counts) or queries != sum(prompts):
        raise ValueError("metrics missing, delayed or inconsistent with usage")


def ordering_trial(send=completion, documents=12):
    """离线批处理：有限 KV 预算，比较两种请求顺序，逐请求校验输出。"""
    if documents not in (8, 12):
        raise ValueError('KV_DOCUMENTS must be 8 or 12')
    jobs = [(doc, question) for question in range(3) for doc in range(documents)]
    prompts = {
        job: (f"Document {job[0]}. " + "Preserve units and report cache evidence. " * 42
              + f"Question {job[1]}: define TTFT.")
        for job in jobs
    }
    # 每轮先用不同首块的长输入覆盖小池，且验证各文档的首次访问确实为冷。
    trials = []
    reference = {}
    mismatches = []
    for policy in ("interleaved", "grouped", "grouped", "interleaved"):
        for i in range(3):
            send(f"Flush {len(trials)}-{i}. " + "test " * 1200, max_tokens=1)
        rows = []
        for job in (jobs if policy == "interleaved" else sorted(jobs)):
            response = send(prompts[job], max_tokens=4)
            usage = response["usage"]
            cached = usage["prompt_tokens_details"]["cached_tokens"]
            if not 0 <= cached < usage["prompt_tokens"] or (job[1] == 0 and cached):
                raise ValueError("invalid counts or warm start")
            if reference.setdefault(job, response["text"]) != response["text"]:
                mismatches.append(dict(trial=len(trials), job=job, expected=reference[job],
                                       actual=response["text"]))
            rows.append(dict(job=job, cached=cached, tokens=usage["prompt_tokens"],
                             output=usage["completion_tokens"], elapsed_ms=response["elapsed_ms"]))
        trials.append(dict(policy=policy, rows=rows,
                           cached=sum(r["cached"] for r in rows),
                           tokens=sum(r["tokens"] for r in rows),
                           elapsed_ms=sum(r["elapsed_ms"] for r in rows)))
    return dict(trials=trials, equal_text=not mismatches, mismatches=mismatches, blocks=36, block_tokens=64)


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", PORT))

    command = [
        str(VLLM), "serve", MODEL,
        "--host", "127.0.0.1", "--port", str(PORT),
        "--dtype", "float16",          # 小模型 FP16 推理。
        "--max-model-len", "2048",    # 控制本机 KV 容量。
        "--gpu-memory-utilization", "0.70",  # 给其他缓冲保留显存。
        "--max-num-seqs", "4",         # 教学服务限制并发。
        "--enforce-eager",            # 本组使用 eager 明确口径。
        "--enable-prefix-caching",    # 开启自动前缀缓存。
        "--enable-prompt-tokens-details",  # 响应返回 cached_tokens。
    ]
    ordering = os.environ.get("KV_ORDERING") == "1"
    if ordering:
        command.extend(["--block-size", "64", "--num-gpu-blocks-override", "36"])
    log_path = RESULTS / "vllm_service.log"
    with log_path.open("w", encoding="utf-8") as log:
        # 本机旧 CUDA 12.4 不支持 FlashInfer 采样 JIT 的压缩选项；
        # 关闭该采样器后使用原生采样，不影响 FlashAttention 后端。
        env = dict(os.environ, VLLM_USE_FLASHINFER_SAMPLER="0")
        for key in ("VLLM_BIN", "VLLM_MODEL", "VLLM_PORT"):
            env.pop(key, None)
        process = subprocess.Popen(command, cwd=ROOT, env=env,
                                   stdout=log, stderr=subprocess.STDOUT)
        try:
            # 以 /health 为条件轮询；超时后读取日志定位模型下载或初始化失败。
            deadline = time.monotonic() + 900
            while True:
                if process.poll() is not None:
                    raise RuntimeError(f"vLLM exited with {process.returncode}; see {log_path}")
                try:
                    with urllib.request.urlopen(BASE + "/health", timeout=2) as health:
                        health.read()
                    break
                except OSError:
                    if time.monotonic() > deadline:
                        raise TimeoutError("vLLM health check timed out")
                    time.sleep(1)

            # 长公共前缀用于产生完整块；两个请求只有末尾问题不同。
            prefix = ("You are reviewing an inference system. "
                      "Preserve units and report cache evidence. ") * 24
            first = completion(prefix + "\nQuestion: define TTFT.")
            second = completion(prefix + "\nQuestion: define TPOT.")
            # 指标可能在后台批量刷新。逾期仍保留最后一次采样供排查。
            deadline = time.monotonic() + 30
            while True:
                with urllib.request.urlopen(BASE + "/metrics", timeout=10) as response:
                    metrics = response.read().decode()
                hits = metric_value(metrics, "vllm:prefix_cache_hits")
                queries = metric_value(metrics, "vllm:prefix_cache_queries")
                try:
                    verify(first, second, hits, queries)
                    error = None
                    break
                except ValueError as exc:
                    if time.monotonic() >= deadline:
                        error = str(exc)
                        break
                    time.sleep(1)
            # 保存原始指标，便于在标签或计数器命名变化时重新分析。
            (RESULTS / "vllm_metrics.txt").write_text(metrics, encoding="utf-8")
            result = {
                "model": MODEL,
                "first": first,
                "second": second,
                "prefix_cache_hits": hits,
                "validation_error": error,
                "prefix_cache_queries": queries,
                "server_log": str(log_path),
            }
            output = RESULTS / "vllm_service_results.json"
            output.write_text(json.dumps(result, indent=2), encoding="utf-8")
            print(json.dumps(result, indent=2))
            if error:
                raise RuntimeError(error)
            if ordering:
                trial = ordering_trial(documents=int(os.environ.get('KV_DOCUMENTS', '12')))
                trial["model"] = Path(MODEL).name
                (RESULTS / "ordering.json").write_text(json.dumps(trial, indent=2), encoding="utf-8")
                if not trial["equal_text"]:
                    raise ValueError(f"output mismatch: see {RESULTS / 'ordering.json'}")
        finally:
            # 无论断言或请求是否失败，都关闭本次启动的本地服务。
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=60)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)


if __name__ == "__main__":
    main()
