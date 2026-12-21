"""启动本地 vLLM 服务并验证自动前缀缓存；仅使用 Python 标准库。

在 WSL 中从 operator_book_build 运行：python3 examples/vllm_service_lab.py
服务可执行文件使用 repos/vllm/.venv/bin/vllm，输出写入 results/。
"""
import json
import os
import re
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)
# 可用 VLLM_BIN 覆盖；默认使用 repos/vllm 中的官方发布环境。
VLLM = Path(os.environ.get(
    "VLLM_BIN", str(ROOT / "repos" / "vllm" / ".venv-release" / "bin" / "vllm")))
MODEL = str(ROOT / "models" / "Qwen2.5-0.5B-Instruct")
PORT = 18000
BASE = f"http://127.0.0.1:{PORT}"


def get_json(path, timeout=5):
    """读取 JSON GET 响应；健康检查与指标调用共用明确超时。"""
    with urllib.request.urlopen(BASE + path, timeout=timeout) as response:
        return json.load(response)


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
    pattern = rf"^{re.escape(name)}(?:_total)?(?:\{{[^}}]*\}})?\s+([0-9.eE+-]+)$"
    values = re.findall(pattern, text, re.M)
    return sum(float(value) for value in values) if values else None


def main():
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
    log_path = RESULTS / "vllm_service.log"
    with log_path.open("w", encoding="utf-8") as log:
        # 本机旧 CUDA 12.4 不支持 FlashInfer 采样 JIT 的压缩选项；
        # 关闭该采样器后使用原生采样，不影响 FlashAttention 后端。
        env = dict(os.environ, VLLM_USE_FLASHINFER_SAMPLER="0")
        process = subprocess.Popen(command, cwd=ROOT, env=env,
                                   stdout=log, stderr=subprocess.STDOUT)
        try:
            # 以 /health 为条件轮询；超时后读取日志定位模型下载或初始化失败。
            deadline = time.monotonic() + 900
            while True:
                if process.poll() is not None:
                    raise RuntimeError(f"vLLM exited with {process.returncode}; see {log_path}")
                try:
                    urllib.request.urlopen(BASE + "/health", timeout=2).read()
                    break
                except Exception:
                    if time.monotonic() > deadline:
                        raise TimeoutError("vLLM health check timed out")
                    time.sleep(1)

            # 长公共前缀用于产生完整块；两个请求只有末尾问题不同。
            prefix = ("You are reviewing an inference system. "
                      "Preserve units and report cache evidence. ") * 24
            first = completion(prefix + "\nQuestion: define TTFT.")
            second = completion(prefix + "\nQuestion: define TPOT.")
            with urllib.request.urlopen(BASE + "/metrics", timeout=10) as response:
                metrics = response.read().decode()
            # 保存原始指标，便于在标签或计数器命名变化时重新分析。
            (RESULTS / "vllm_metrics.txt").write_text(metrics, encoding="utf-8")
            result = {
                "model": MODEL,
                "first": first,
                "second": second,
                "prefix_cache_hits": metric_value(metrics, "vllm:prefix_cache_hits"),
                "prefix_cache_queries": metric_value(metrics, "vllm:prefix_cache_queries"),
                "server_log": str(log_path),
            }
            output = RESULTS / "vllm_service_results.json"
            output.write_text(json.dumps(result, indent=2), encoding="utf-8")
            print(json.dumps(result, indent=2))
        finally:
            # 无论断言或请求是否失败，都关闭本次启动的本地服务。
            process.terminate()
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)


if __name__ == "__main__":
    main()
