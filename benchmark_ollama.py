#!/usr/bin/env python3
"""
Ollama Model Benchmark
- Measures: prompt processing speed, generation speed (tokens/sec)
- Tests: short/medium/long prompts, first-token latency
- Output: terminal summary + markdown report
"""

import json
import time
import urllib.request
import urllib.error
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

OLLAMA_BASE = "http://localhost:11434"

# Models to skip (embedding-only)
SKIP_MODELS = {"mxbai-embed-large:latest", "nomic-embed-text:latest"}

# Models that are very large — skip by default unless --include-large is passed
LARGE_MODELS = {"qwen3-coder-next:latest", "qwen3-next:latest"}

PROMPTS = {
    "short": "What is 2 + 2? Answer in one sentence.",
    "medium": (
        "Explain the difference between supervised and unsupervised machine learning. "
        "Give two concrete examples of each. Keep your answer under 200 words."
    ),
    "long": (
        "You are an expert software architect. Design a scalable microservices architecture "
        "for an e-commerce platform that handles 1 million daily active users. "
        "Include: (1) key services and their responsibilities, (2) inter-service communication patterns, "
        "(3) database choices for each service, (4) caching strategy, (5) how you handle eventual consistency. "
        "Be specific and practical."
    ),
}

# How many tokens to generate max (to keep benchmarks fast)
MAX_TOKENS = 256


@dataclass
class BenchmarkResult:
    model: str
    prompt_key: str
    prompt_tokens: int
    gen_tokens: int
    prompt_tps: float        # tokens/sec for prompt processing
    gen_tps: float           # tokens/sec for generation
    ttft_ms: float           # time to first token (ms)
    total_ms: float          # total request time (ms)
    error: Optional[str] = None


@dataclass
class ModelSummary:
    model: str
    size_gb: float
    results: list[BenchmarkResult] = field(default_factory=list)


def ollama_request(path: str, payload: dict) -> dict:
    url = f"{OLLAMA_BASE}{path}"
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read())


def list_models() -> list[dict]:
    req = urllib.request.Request(f"{OLLAMA_BASE}/api/tags")
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())["models"]


def warmup_model(model: str) -> bool:
    """Send a tiny request to load the model into memory."""
    print(f"    [warmup] loading {model}...", end="", flush=True)
    try:
        ollama_request("/api/generate", {
            "model": model,
            "prompt": "Hi",
            "options": {"num_predict": 1},
            "stream": False,
        })
        print(" done")
        return True
    except Exception as e:
        print(f" FAILED: {e}")
        return False


def unload_model(model: str):
    """Unload model from memory to free VRAM between tests."""
    try:
        ollama_request("/api/generate", {
            "model": model,
            "prompt": "",
            "keep_alive": 0,
            "stream": False,
        })
    except Exception:
        pass


def run_single(model: str, prompt_key: str, prompt: str) -> BenchmarkResult:
    t0 = time.perf_counter()
    try:
        resp = ollama_request("/api/generate", {
            "model": model,
            "prompt": prompt,
            "options": {"num_predict": MAX_TOKENS},
            "stream": False,
        })
        total_ms = (time.perf_counter() - t0) * 1000

        prompt_tokens = resp.get("prompt_eval_count", 0)
        gen_tokens = resp.get("eval_count", 0)
        prompt_dur_ns = resp.get("prompt_eval_duration", 0)
        gen_dur_ns = resp.get("eval_duration", 0)
        load_dur_ns = resp.get("load_duration", 0)

        # TTFT ≈ load + prompt processing time
        ttft_ms = (load_dur_ns + prompt_dur_ns) / 1e6

        prompt_tps = (prompt_tokens / (prompt_dur_ns / 1e9)) if prompt_dur_ns > 0 else 0
        gen_tps = (gen_tokens / (gen_dur_ns / 1e9)) if gen_dur_ns > 0 else 0

        return BenchmarkResult(
            model=model,
            prompt_key=prompt_key,
            prompt_tokens=prompt_tokens,
            gen_tokens=gen_tokens,
            prompt_tps=round(prompt_tps, 1),
            gen_tps=round(gen_tps, 1),
            ttft_ms=round(ttft_ms, 1),
            total_ms=round(total_ms, 1),
        )
    except Exception as e:
        return BenchmarkResult(
            model=model,
            prompt_key=prompt_key,
            prompt_tokens=0,
            gen_tokens=0,
            prompt_tps=0,
            gen_tps=0,
            ttft_ms=0,
            total_ms=0,
            error=str(e),
        )


def benchmark_model(model: str, size_gb: float, runs: int = 2) -> ModelSummary:
    summary = ModelSummary(model=model, size_gb=size_gb)

    if not warmup_model(model):
        return summary

    for prompt_key, prompt in PROMPTS.items():
        best: Optional[BenchmarkResult] = None
        for run in range(runs):
            print(f"    [{prompt_key}] run {run+1}/{runs}...", end="", flush=True)
            r = run_single(model, prompt_key, prompt)
            if r.error:
                print(f" ERROR: {r.error}")
                best = r
                break
            print(f" {r.gen_tps:.1f} tok/s gen, {r.ttft_ms:.0f}ms TTFT")
            # Keep the best generation speed (warmer cache = more representative)
            if best is None or r.gen_tps > best.gen_tps:
                best = r
        if best:
            summary.results.append(best)

    unload_model(model)
    return summary


def format_size(gb: float) -> str:
    return f"{gb:.1f} GB"


def avg(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0


def print_table(summaries: list[ModelSummary]):
    print("\n" + "=" * 90)
    print(f"{'Model':<28} {'Size':>6}  {'Prompt(tok/s)':>14} {'Gen(tok/s)':>11} {'TTFT(ms)':>9}")
    print("-" * 90)
    for s in summaries:
        ok = [r for r in s.results if not r.error]
        if not ok:
            print(f"{s.model:<28} {format_size(s.size_gb):>6}  {'ERROR':>14}")
            continue
        avg_prompt = avg([r.prompt_tps for r in ok])
        avg_gen = avg([r.gen_tps for r in ok])
        avg_ttft = avg([r.ttft_ms for r in ok])
        print(f"{s.model:<28} {format_size(s.size_gb):>6}  {avg_prompt:>14.1f} {avg_gen:>11.1f} {avg_ttft:>9.0f}")
    print("=" * 90)


def write_markdown(summaries: list[ModelSummary], path: str, hw_info: dict):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        "# Ollama Benchmark Report",
        f"\n**Date:** {now}  ",
        f"**Hardware:** {hw_info.get('chip', 'Apple Silicon')} / {hw_info.get('memory', '?')} RAM  ",
        f"**Max tokens generated per run:** {MAX_TOKENS}  ",
        f"**Runs per prompt:** 2 (best taken)  \n",
        "## Summary\n",
        "| Model | Size | Avg Prompt (tok/s) | Avg Gen (tok/s) | Avg TTFT (ms) |",
        "|-------|------|-------------------:|----------------:|--------------:|",
    ]

    for s in summaries:
        ok = [r for r in s.results if not r.error]
        if not ok:
            lines.append(f"| `{s.model}` | {format_size(s.size_gb)} | ERROR | — | — |")
            continue
        avg_prompt = avg([r.prompt_tps for r in ok])
        avg_gen = avg([r.gen_tps for r in ok])
        avg_ttft = avg([r.ttft_ms for r in ok])
        lines.append(f"| `{s.model}` | {format_size(s.size_gb)} | {avg_prompt:.1f} | {avg_gen:.1f} | {avg_ttft:.0f} |")

    lines += [
        "\n## Per-Prompt Breakdown\n",
        "| Model | Prompt | Prompt tok | Gen tok | Prompt (tok/s) | Gen (tok/s) | TTFT (ms) |",
        "|-------|--------|----------:|--------:|---------------:|------------:|----------:|",
    ]

    for s in summaries:
        for r in s.results:
            if r.error:
                lines.append(f"| `{s.model}` | {r.prompt_key} | — | — | ERROR | — | — |")
            else:
                lines.append(
                    f"| `{s.model}` | {r.prompt_key} | {r.prompt_tokens} | {r.gen_tokens}"
                    f" | {r.prompt_tps:.1f} | {r.gen_tps:.1f} | {r.ttft_ms:.0f} |"
                )

    lines += [
        "\n## Definitions\n",
        "- **Prompt tok/s**: Speed of processing your input tokens (prefill phase)",
        "- **Gen tok/s**: Speed of generating output tokens (decode phase) — higher = faster responses",
        "- **TTFT**: Time To First Token — how long before the model starts responding",
        "\n---",
        f"*Generated by benchmark_ollama.py on {now}*",
    ]

    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"\nReport saved to: {path}")


def get_hw_info() -> dict:
    import subprocess
    try:
        out = subprocess.check_output(
            ["system_profiler", "SPHardwareDataType"], text=True, stderr=subprocess.DEVNULL
        )
        chip = memory = ""
        for line in out.splitlines():
            if "Chip" in line:
                chip = line.split(":")[-1].strip()
            if "Memory" in line:
                memory = line.split(":")[-1].strip()
        return {"chip": chip, "memory": memory}
    except Exception:
        return {}


def main():
    import sys
    include_large = "--include-large" in sys.argv

    print("Ollama Benchmark")
    print("=" * 50)

    try:
        models_raw = list_models()
    except Exception as e:
        print(f"Cannot reach Ollama at {OLLAMA_BASE}: {e}")
        print("Make sure `ollama serve` is running.")
        return

    # Filter models
    models_to_test = []
    for m in models_raw:
        name = m["name"]
        size_gb = m.get("size", 0) / 1e9
        if name in SKIP_MODELS:
            print(f"Skipping (embedding): {name}")
            continue
        if name in LARGE_MODELS and not include_large:
            print(f"Skipping (large, use --include-large to include): {name}")
            continue
        models_to_test.append((name, size_gb))

    print(f"\nWill benchmark {len(models_to_test)} models:\n")
    for name, gb in models_to_test:
        print(f"  {name:<30} {gb:.1f} GB")
    print()

    hw_info = get_hw_info()
    summaries: list[ModelSummary] = []

    for i, (model, size_gb) in enumerate(models_to_test, 1):
        print(f"\n[{i}/{len(models_to_test)}] {model} ({size_gb:.1f} GB)")
        s = benchmark_model(model, size_gb)
        summaries.append(s)

    print_table(summaries)

    report_path = "benchmark_report.md"
    write_markdown(summaries, report_path, hw_info)


if __name__ == "__main__":
    main()
