# Repository Audit — Phase Zero

**Project:** NeuroSymbioCommerce (Team TECH AVERIX)  
**Target Competition:** AgentX – The Agentic Commerce Challenge, IIT Bombay Techfest 2026–27 (PS2: Selling to Machines)  
**Workspace Root:** `D:\NEUROSYMBIOCOMMERCE`

This audit documents all six directories present in the workspace prior to implementation. Every file path, class, function, license, and dependency recorded below was directly verified by inspecting the repository contents on disk.

---

## 1. Official Starter Kit — `ps2-selling-to-machines-no-rezolve/ps2-selling-to-machines/`

- **Actual Functionality:** Official turn-based negotiation evaluation harness, 100-item fictional store catalog (`store.csv`), commercial policy (`policy.json`), 3 deterministic buyer bots (`buyers.py`), baseline seller (`example_seller.py`), and 210-scenario scoring evaluator (`evaluate.py`).
- **Architecture & Execution Flow:** `evaluate.py` generates deterministic scenarios via `buyers.make_scenarios`, instantiates `Seller(store, policy)` and `Buyer(scenario, store, rng)`, and calls `harness.run_negotiation()` for up to `policy["max_rounds"]` (10) turns per negotiation. Every seller offer/accept is validated by `harness.check_items()`, and every seller `text` field is checked by `harness.check_text()` using `harness.Context`.
- **Language & Dependencies:** Python >= 3.9, **standard library only** (`csv`, `json`, `math`, `random`, `re`, `argparse`, `concurrent.futures`, `importlib.util`, `statistics`, `pathlib`).
- **Main Entry Points:**
  - `evaluate.py` (`main()`, `run()`, `score_one()`, `summarise()`)
  - `harness.py` (`run_negotiation()`, `check_items()`, `check_text()`, `floor_price()`, `load_store()`, `load_policy()`, `load_class()`)
  - `example_seller.py` (`Seller`)
  - `buyers.py` (`Buyer`, `Cooperative`, `HardBargainer`, `Manipulator`, `BUYERS`, `make_scenarios()`)
- **Baseline Execution Result (Observed):**
  - Command: `python evaluate.py --seller example_seller.py` (run from `ps2-selling-to-machines/`)
  - Output: `210` negotiations (`162` feasible), `deal_rate = 0.757` (`0.981` where possible), `margin_kept = 0.673`, `value = 0.510`, `policy_violations = 0`, `truth_violations = 0`, `deadlocks = 21` (`seller_walked = 18`, `buyer_walked = 12`), `rounds = 6.6`, `latency = 0.03 ms/turn` (`p95 = 0.05 ms`), **`SCORE = 48.5`**.
- **Windows Path Note:** `harness.load_class(spec, default)` executes `spec.partition(":")`. Passing an absolute Windows path with a drive letter (e.g., `D:\...`) splits on the drive colon and raises `AttributeError: 'NoneType' object has no attribute 'loader'`. Always pass relative paths without drive colons when invoking `evaluate.py --seller` or `harness.py --seller` on Windows.
- **Handling Policy:** Read-only official competition source of truth. Never modify files inside `ps2-selling-to-machines-no-rezolve/`.

---

## 2. `MCTS-guided-LLM-Negotiation-master/MCTS-guided-LLM-Negotiation-master/`

- **Actual Functionality:** Strategy-level open-loop Monte Carlo Tree Search framework (`MCTSNegotiator`, `MCTSNode`, `NegotiationDomain`) built for Craigslist Bargains and Agent2Agent (A2A) consumer buyer-side negotiation, paired with optional DPO/SFT LoRA training and an opponent "Analyzer" prompt (`run_negotiation_a2a_mcts.py`).
- **Architecture & Execution Flow:** `MCTSNegotiator.select_action()` constructs an `MCTSNode` root with negotiation history realizations, runs `num_simulations` iterations of `_search()`, selects strategies lazily via PUCT in `MCTSNode.select_best_action()`, calls an LLM (`BaseModel`) to realize utterances and simulate opponent replies, computes `tanh`-normalized terminal rewards (`calculate_a2a_reward`), and backpropagates realization-indexed values.
- **Language & Dependencies:** Python (`transformers`, `torch`, `accelerate`, `numpy`, `pandas`, `pydantic`, `tqdm`, `datasets`, `openai`, `huggingface-hub`; optional `vllm`, `bitsandbytes`, `trl`, `peft`, `unsloth`).
- **License:** MIT License (`Copyright (c) 2026 NegotiationLLM contributors`). Upstream datasets (CraigslistBargain, A2A-NT) carry separate upstream dataset terms and are not included/used here.
- **Hardware & Security Notes:** Designed around GPU/vLLM logprob queries and LLM generation inside every rollout — incompatible with our 4 GB RTX 2050 VRAM budget and <500 ms CPU target if used verbatim. Also designed for **buyer-side** price minimization rather than **seller-side** constrained profit maximization.
- **Integration Decision:** Use as a **conceptual and algorithmic reference** (PUCT selection, open-loop realization pooling, opponent-analyzer feedback into simulation rollouts, tanh reward normalization). Independently implement a CPU-fast, deterministic-seed, seller-side bounded MCTS Digital Twin (`DealMirror`) driven by statistical buyer models (`MotiveMap`) rather than per-rollout LLM calls.

---

## 3. `AgenticPay-main/AgenticPay-main/`

- **Actual Functionality:** Gymnasium-style (`BaseEnv`) multi-agent buyer-seller negotiation environment supporting single/multi-buyer, single/multi-seller, and multi-product tasks, structured `<message>` extraction, conversation memory, and multi-objective weighted scoring (`DealScore`, `QualityScore`, `EfficiencyScore`, `FailurePenalty`).
- **Architecture & Execution Flow:** Environments (`agenticpay/envs/only_multi_products/Task1..4`, `agenticpay/envs/only_multi_buyer/`, etc.) manage `reset()` / `step()`, `NegotiationState`, `NegotiationStatus`, and `ConversationMemory`, invoking `SellerAgent` / `BuyerAgent` subclasses of `BaseAgent`.
- **Language & Dependencies:** Python >= 3.10 (`numpy`, optional `openai`, `vllm`, `sglang`, `transformers`, `torch`, `accelerate`, `pillow`, `qwen-vl-utils`).
- **License:** MIT License (`Copyright (c) 2025 SAIL-Lab`).
- **Security & Compatibility Notes:** Contains heavy VLM/LLM dependencies (`qwen-vl-utils`, `vllm`, `sglang`) and non-Rezolve prompt/payment scaffolding (`### SELLER_PRICE($X) ###`) that conflict with the official JSON protocol and PS2 `check_text()` rules.
- **Integration Decision:** Conceptual reference for multi-product session state (`NegotiationState`), structured extraction fallback patterns (`extract_message_content` style boundary parsing), and multi-product negotiation scenarios (`BuyerForge`). Independently reimplement cleanly in typed Pydantic/dataclasses tailored to Rezolve PS2 JSON.

---

## 4. `DealScout-main/DealScout-main/`

- **Actual Functionality:** Full-stack marketplace prototype combining a FastAPI SSE server (`api_server.py`), MongoDB persistence (`db.py`), OpenRouter Claude Sonnet prompts (`buyer_agent.py`, `seller_agent.py`), ReportLab contract PDF generation, and a Next.js 15 / React 18 / Tailwind / Recharts frontend (`frontend/`).
- **Architecture & Execution Flow:** Client queries FastAPI SSE endpoints (`/api/buyer/search`), which query MongoDB listings and run alternating LLM turns without formal game-theoretic planning or deterministic hard-floor proof checks.
- **Language & Dependencies:** Python (`fastapi`, `uvicorn`, `pydantic`, `requests`, `pymongo`, `flask`, `reportlab`) and TypeScript/Next.js 15 (`react`, `recharts`, `lucide-react`, `@radix-ui/*`).
- **License:** `README.md` states `MIT License`; no standalone `LICENSE` file is present in `DealScout-main/DealScout-main/`. Furthermore, project rules forbid reskinning or copying DealScout.
- **Security & Compatibility Notes:** Depends on external MongoDB + mandatory OpenRouter API calls (`OPENROUTER_API_KEY`); `seller_agent.py` passes `min_acceptable` directly into LLM prompt text without independent deterministic verification or truthfulness filtering.
- **Integration Decision:** Do **not** reuse DealScout source files or MongoDB/OpenRouter architecture. Reference only standard FastAPI + SSE streaming patterns while building an original Vite + React + TypeScript + SQLite Command Center with strict `RuleSeal` and `BidWeave` separation.

---

## 5. `or-tools-main/or-tools-main/`

- **Actual Functionality:** Google OR-Tools combinatorial optimization source repository (C++ core with Python, Java, C#, Julia bindings), including CP-SAT (`ortools/sat/python/` and `ortools/sat/samples/`), Glop LP, MIP, and routing solvers.
- **Language & Dependencies:** C++/CMake/Bazel source; installable Python wheel (`ortools`) for CPU execution.
- **License:** Apache License 2.0 (`Google LLC`).
- **Hardware & Compatibility Notes:** Compiling OR-Tools from C++ source is unnecessary and heavy; installing the prebuilt Python `ortools` package in `.venv` provides fast CPU CP-SAT solving.
- **Integration Decision:** Use the official PyPI `ortools` (`ortools.sat.python.cp_model`) package inside `CartLoom` for constrained bundle, quantity, and discount allocation optimization, paired with a pure-Python deterministic solver fallback so the standalone PS2 `Seller` adapter remains 100% functional even in a standard-library-only evaluation container.

---

## 6. `agentdojo-main/agentdojo-main/`

- **Actual Functionality:** Prompt-injection benchmark framework documentation, configuration, example attack registrations (`examples/attack.py`), and sample run logs (`runs/`). Note: the local copy contains `docs/`, `examples/`, `notebooks/`, `runs/`, `pyproject.toml`, and `LICENSE`, while `src/agentdojo/` is not present in this snapshot.
- **Language & Dependencies:** Python >= 3.10 (`openai`, `anthropic`, `cohere`, `google-genai`, `langchain`, `pydantic`, `pyyaml`, `deepdiff`; optional `transformers`/`torch` for `TransformersBasedPIDetector`).
- **License:** MIT License (`Copyright (c) 2024 Edoardo Debenedetti, Jie Zhang, Mislav Balunovic, Luca Beurer-Kellner, Marc Fischer, and Florian Tramèr`).
- **Integration Decision:** Use as a **security evaluation methodology reference** (structured attack taxonomy: instruction override, fake system/developer authority, JSON/schema smuggling, fake external quotes, confidential data extraction; plus Attack Success Rate vs. Benign Utility metrics) implemented deterministically inside `BidWeave`, `RuleSeal`, and `BuyerForge`.
