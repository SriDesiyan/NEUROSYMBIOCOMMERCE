# Dependency Compatibility & Hardware Constraints

## 1. Verified Host Environment (Observed)
- **Operating System:** Windows (64-bit)
- **CPU:** 13th Gen Intel(R) Core(TM) i5-13420H (8 cores, 12 logical processors)
- **GPU:** NVIDIA GeForce RTX 2050 Laptop GPU (4,096 MiB VRAM, Driver 537.53, CUDA 12.2)
- **Python:** 3.10.11 (with `uv.exe` and `pip.exe` available)
- **Node.js / npm:** Node `v22.16.0`, npm `11.4.2`
- **Git:** `2.49.0.windows.1`

## 2. Two-Tier Runtime Architecture (Stdlib Portability + Full Stack)
1. **Core Official Seller Runtime (`competition/official_adapter/` & `backend/seller_agent.py`):**
   - Uses Python 3.10 standard library types and deterministic algorithms (`decimal`, `math`, `json`, `re`, `random`, `hashlib`, `dataclasses`, `time`) with **optional** `ortools` acceleration in `CartLoom`.
   - Guarantee: Can be executed directly inside the official `ps2-selling-to-machines` evaluation harness using either the project `.venv` OR plain Python 3.9+ stdlib without GPU, database, web server, or paid LLM APIs.
2. **Backend API & Optimization Virtual Environment (`NeuroSymbioCommerce/.venv`):**
   - `fastapi`, `uvicorn[standard]`, `pydantic>=2.7`
   - `numpy`, `scipy` (installed / pinned cleanly)
   - `ortools` (Apache-2.0 official PyPI CP-SAT binary wheel — replaces compiling `or-tools-main` C++)
   - `python-dotenv`, `httpx` (optional local/configured LLM adapter only when enabled)
   - `pytest`, `hypothesis` (property-based testing of financial invariants)
3. **Excluded Heavy Dependencies:**
   - Excluded from mandatory runtime: `torch`, `transformers`, `vllm`, `sglang`, `bitsandbytes`, `trl`, `peft`, `unsloth`, `pymongo`, `mongodb`. Reasons: 4 GB VRAM limit on RTX 2050, unnecessary latency/cost, and confidentiality/local-first design.
4. **Frontend Stack (`NeuroSymbioCommerce/frontend/`):**
   - Vite + React 18 + TypeScript 5
   - Tailwind CSS v3/v4 + PostCSS
   - `@xyflow/react` (interactive DealMirror Digital Twin tree graph)
   - `recharts` (profit vs. acceptance Pareto, MotiveMap trajectories, benchmark charts)
   - `lucide-react` (enterprise iconography)

## 3. Latency & Memory Budget
- Internal `Seller.respond()` decision latency target: `< 500 ms` per turn on CPU (expected `< 25 ms` with bounded MCTS budget of 64–120 rollouts and depth 3–4).
- Zero GPU memory required for mandatory pipeline.
