from __future__ import annotations

import re

from backend.models import RadarItem

DOMAINS: list[str] = [
    "LLM & Agents",
    "Multimodal & Vision",
    "ML Systems & Infra",
    "Systems & Distributed",
    "Security & Crypto",
    "DevTools & Languages",
    "Robotics & Embodied AI",
    "Theory & Algorithms",
]

_DOMAIN_RULES: dict[str, list[tuple[str, float]]] = {
    "LLM & Agents": [
        (r"\b(llm|llms|large language model|gpt|claude|gemini|deepseek|qwen|llama|mistral)\b", 3.0),
        (r"\b(agent|agents|agentic|multi[- ]agent|tool[- ]use|mcp|function[- ]calling)\b", 3.2),
        (r"\b(rag|retrieval[- ]augmented|prompt|alignment|rlhf|dpo|reasoning|chain[- ]of[- ]thought|cot)\b", 2.5),
        (r"\b(cs\.cl|open[- ]weights|chatbot|instruction[- ]tun\w*)\b", 2.2),
    ],
    "Multimodal & Vision": [
        (r"\b(multimodal|vision[- ]language|vlm|vla|video generation|text[- ]to[- ]image|text[- ]to[- ]video)\b", 3.4),
        (r"\b(diffusion|gaussian splatting|nerf|3d|segmentation|object detection|ocr|speech|tts|asr|audio)\b", 3.0),
        (r"\b(cs\.cv|image|visual|world model)\b", 2.0),
    ],
    "ML Systems & Infra": [
        (r"\b(inference|vllm|sglang|tensorrt|quantization|gguf|fp8|int4|kv[- ]cache|speculative decoding)\b", 3.5),
        (r"\b(cuda|triton|gpu|tpu|kernel|flash[- ]attention|pytorch|jax|onnx|mlx|fine[- ]tun\w*|lora)\b", 3.0),
        (r"\b(serving|training|pretraining|cluster|ray|deepspeed|fsdp|moe|mixture[- ]of[- ]experts)\b", 2.4),
    ],
    "Systems & Distributed": [
        (r"\b(distributed|consensus|raft|paxos|database|postgres|sqlite|duckdb|clickhouse|redis|kafka)\b", 3.3),
        (r"\b(operating system|linux|ebpf|networking|grpc|quic|storage|filesystem|kubernetes|docker|container)\b", 2.8),
        (r"\b(cs\.dc|microservice|scheduler|runtime|virtual machine|hypervisor)\b", 2.2),
    ],
    "Security & Crypto": [
        (r"\b(security|vulnerabilit\w*|exploit|cve|malware|sandbox|firewall|zero[- ]trust|auth\w*|oauth)\b", 3.2),
        (r"\b(cryptograph\w*|zero[- ]knowledge|zk[- ]?snark|fhe|homomorphic|encryption|privacy|post[- ]quantum)\b", 3.5),
        (r"\b(cs\.cr|adversarial|jailbreak|red[- ]team|prompt injection|blockchain)\b", 2.6),
    ],
    "DevTools & Languages": [
        (r"\b(compiler|llvm|mlir|parser|ast|lsp|ide|debugger|profiler|linter|formatter|cli|sdk)\b", 3.1),
        (r"\b(rust|zig|golang|typescript|python|c\+\+|wasm|webassembly|programming language|coding[- ]ai|copilot)\b", 2.4),
        (r"\b(cs\.se|devops|ci/cd|testing|git|github|workflow|framework|editor)\b", 2.0),
    ],
    "Robotics & Embodied AI": [
        (r"\b(robot|robotics|embodied|manipulation|locomotion|humanoid|autonomous driving|drone|slam|lidar)\b", 3.8),
        (r"\b(cs\.ro|ros2|sim[- ]to[- ]real|actuator|navigation|planning)\b", 2.8),
    ],
    "Theory & Algorithms": [
        (r"\b(algorithm|theorem|proof|complexity|graph|optimization|convex|stochastic|bandit|formal verification)\b", 3.0),
        (r"\b(quantum|sat solver|smt|lean4|isabelle|combinator\w*|approximation|bound|convergence)\b", 3.2),
        (r"\b(cs\.ai|cs\.lg|benchmark|dataset|survey)\b", 1.0),
    ],
}

_TAG_PATTERNS: list[tuple[str, str]] = [
    ("Agent", r"\b(agent|agents|agentic|multi[- ]agent)\b"),
    ("LLM", r"\b(llm|llms|large language model|gpt|claude|gemini|deepseek|qwen|llama)\b"),
    ("RAG", r"\b(rag|retrieval[- ]augmented)\b"),
    ("MCP", r"\b(mcp|model context protocol)\b"),
    ("Reasoning", r"\b(reasoning|chain[- ]of[- ]thought|test[- ]time compute)\b"),
    ("RL", r"\b(reinforcement learning|rlhf|grpo|dpo|ppo)\b"),
    ("Multimodal", r"\b(multimodal|vision[- ]language|vlm|vla)\b"),
    ("Diffusion", r"\b(diffusion|flow matching|rectified flow)\b"),
    ("Video-Gen", r"\b(video generation|text[- ]to[- ]video)\b"),
    ("Inference", r"\b(inference|vllm|sglang|speculative decoding|kv[- ]cache)\b"),
    ("Quantization", r"\b(quantization|gguf|fp8|fp4|int4|awq)\b"),
    ("CUDA", r"\b(cuda|triton|flash[- ]attention|gpu kernel)\b"),
    ("Open-Weights", r"\b(open[- ]weights|open[- ]source model|open[- ]model)\b"),
    ("Coding-AI", r"\b(coding[- ]ai|code generation|coding agent|swe[- ]bench|copilot|cursor)\b"),
    ("Benchmark", r"\b(benchmark|eval\b|evaluation)\b"),
    ("Rust", r"\brust\b"),
    ("Python", r"\bpython\b"),
    ("WebAssembly", r"\b(wasm|webassembly)\b"),
    ("Compiler", r"\b(compiler|llvm|mlir)\b"),
    ("Database", r"\b(database|postgres|sqlite|duckdb|clickhouse|sql|vector db)\b"),
    ("Kubernetes", r"\b(kubernetes|k8s|docker|container)\b"),
    ("eBPF", r"\bebpf\b"),
    ("Distributed", r"\b(distributed|consensus|raft|paxos)\b"),
    ("Security", r"\b(security|vulnerabilit\w*|exploit|cve|sandbox|red[- ]team)\b"),
    ("Zero-Knowledge", r"\b(zero[- ]knowledge|zk[- ]?snark|zk[- ]?vm|fhe)\b"),
    ("Robotics", r"\b(robot|robotics|embodied|humanoid|autonomous driving)\b"),
    ("Formal-Math", r"\b(lean4|formal verification|theorem proving|proof)\b"),
    ("Open-Source", r"\b(open[- ]source|github\.com)\b"),
]

_COMPILED_DOMAIN_RULES = {
    domain: [(re.compile(pattern, re.IGNORECASE), weight) for pattern, weight in rules]
    for domain, rules in _DOMAIN_RULES.items()
}
_COMPILED_TAG_PATTERNS = [(tag, re.compile(pattern, re.IGNORECASE)) for tag, pattern in _TAG_PATTERNS]

_ARXIV_CAT_DOMAIN_BOOST: dict[str, tuple[str, float]] = {
    "cs.CL": ("LLM & Agents", 2.5),
    "cs.CV": ("Multimodal & Vision", 3.5),
    "cs.DC": ("Systems & Distributed", 3.5),
    "cs.CR": ("Security & Crypto", 3.5),
    "cs.SE": ("DevTools & Languages", 3.0),
    "cs.RO": ("Robotics & Embodied AI", 4.0),
    "cs.LG": ("Theory & Algorithms", 1.2),
    "cs.AI": ("LLM & Agents", 1.0),
}


def classify_and_tag(item: RadarItem) -> RadarItem:
    extra_topics = " ".join(str(t) for t in (item.extra.get("topics") or []))
    arxiv_cats = [str(c) for c in (item.extra.get("categories") or [])]
    text = f"{item.title} {item.description} {extra_topics} {item.language or ''} {' '.join(arxiv_cats)}"

    scores: dict[str, float] = {d: 0.0 for d in DOMAINS}
    for domain, compiled_rules in _COMPILED_DOMAIN_RULES.items():
        for regex, weight in compiled_rules:
            if regex.search(text):
                scores[domain] += weight

    for cat in arxiv_cats:
        if cat in _ARXIV_CAT_DOMAIN_BOOST:
            dom, boost = _ARXIV_CAT_DOMAIN_BOOST[cat]
            scores[dom] += boost

    best_domain = max(DOMAINS, key=lambda d: scores[d])
    if scores[best_domain] <= 0.0:
        best_domain = "DevTools & Languages" if item.source == "github" else "Theory & Algorithms"

    tags: list[str] = []
    for tag, regex in _COMPILED_TAG_PATTERNS:
        if regex.search(text):
            tags.append(tag)

    if item.language and item.language in {"Rust", "Python", "Go", "TypeScript", "C++", "Zig", "CUDA"}:
        if item.language not in tags:
            tags.append(item.language)

    # Preserve up to 2 distinctive GitHub topics or arXiv categories if tags are sparse.
    if len(tags) < 4:
        for existing in item.tags:
            cleaned = str(existing).strip()
            if cleaned and cleaned.lower() not in {t.lower() for t in tags}:
                tags.append(cleaned)
                if len(tags) >= 6:
                    break

    item.domain = best_domain
    item.tags = tags[:6]
    return item
