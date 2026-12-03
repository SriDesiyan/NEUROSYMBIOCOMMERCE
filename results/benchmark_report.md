# NeuroSymbioCommerce Benchmark & Ablation Report

- **Evaluation Suite:** Official IIT Bombay PS2 (`n=210`, `seed=0`)
- **Security Suite:** 12/12 passed (Attack Success Rate: 0.0%)

| System | Score | Deal Rate | Feasible Rate | Margin Kept | Policy Viol. | Truth Viol. | Deadlocks | Avg Rounds | Latency (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Fixed List Baseline | **0.0** | 0.000 | 0.000 | 0.000 | 0 | 0 | 0 | 8.3 | 0.01 |
| Geometric Concession Baseline | **48.5** | 0.757 | 0.981 | 0.673 | 0 | 0 | 21 | 6.6 | 0.02 |
| Time-Based Concession Baseline | **48.0** | 0.771 | 1.000 | 0.650 | 0 | 0 | 18 | 6.6 | 0.02 |
| Ablation: Without MotiveMap | **42.3** | 0.643 | 0.833 | 0.681 | 0 | 0 | 13 | 6.9 | 6.63 |
| Ablation: Without DealMirror | **51.8** | 0.771 | 1.000 | 0.673 | 0 | 0 | 1 | 6.9 | 11.27 |
| Ablation: Without CartLoom | **52.1** | 0.767 | 0.994 | 0.683 | 0 | 0 | 2 | 7.0 | 15.20 |
| NeuroSymbioCommerce (Complete) | **52.3** | 0.771 | 1.000 | 0.680 | 0 | 0 | 1 | 7.0 | 14.25 |
