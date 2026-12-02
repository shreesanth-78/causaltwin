# Evaluation

How CausalTwin is evaluated against the ground-truth simulator. Definitions are in
`methodology.md`; this page collects the measured results.

| Phase | What is measured | Where |
|---|---|---|
| 2 | Causal graph recovery (directed F1, SHD, confounder) | methodology §2.6 |
| 3 | Learned `do()` predictions vs. true intervention response | methodology §3.6 |
| 4 | Recommendations judged in the true simulator (Intervention Court) | below |

## Intervention Court (Phase 4)

Design: `methodology.md` §4.4. Both recommenders see the same incident context and propose
one intervention, applied over the incident window. The ground-truth simulator then decides
what actually happens. Regenerate with `make eval` (writes `evaluation/court_report.json`).

**Setup**

- **Incidents:** 4 scenarios × N = 10 seeds (42–51) = 40, each a jittered copy of its
  template (magnitudes × U(0.8, 1), shifted ±60 min).
- **Target:** true `P(outage)` ≤ 0.05 over the incident window.
- **Judging:** 30 true-simulator runs per arm. 4 incidents (mild bad deploys) never breached
  the target and are excluded as `no_incident`, so **n = 36**.

### Overall (n = 36)

| Method | Prevented | Mitigated (≥ 50 %) | Trap | Mean true reduction | Root-cause lever | Mean cost |
|---|---|---|---|---|---|---|
| **Causal optimizer** | **100 %** | **100 %** | **0 %** | **0.505** | 61 % | 2.46 |
| Naive XGBoost + SHAP | 44 % | 44 % | 56 % | 0.268 | 0 % | 2.04 |

### By scenario

| Scenario | n | Causal: prevented / trap | Causal levers | Naive: prevented / trap | Naive levers |
|---|---|---|---|---|---|
| bad_deploy | 6 | 100 % / 0 % | `deploy` ×6 | 0 % / 100 % | `cache_hit_rate` ×6 |
| config_push | 10 | 100 % / 0 % | `config_push` ×10 | 0 % / 100 % | `cpu_util` ×10 |
| traffic_spike | 10 | 100 % / 0 % | `traffic_spike` ×6, `cache_hit_rate` ×4 | 100 % / 0 % | `cache_hit_rate` ×10 |
| compound | 10 | 100 % / 0 % | `db_connections` ×10 | 60 % / 40 % | `cache_hit_rate` ×6, `cpu_util` ×4 |

Mean true risk before action: 0.13 (bad deploy), 0.62 (config push), 0.73 (traffic spike),
0.39 (compound).

### Why the naive baseline falls into the trap

The SHAP ranking (mean |SHAP| on the incident window) has nearly the same shape whatever the
cause. For example, at seed 47:

| Incident | Top features (mean \|SHAP\|) | Chosen lever |
|---|---|---|
| bad_deploy | error_rate 5.7, cache_hit_rate 1.05, cpu_util 0.86, gc_pause_ms 0.56 | cache_hit_rate |
| config_push | error_rate 8.2, db_latency_ms 0.81, cpu_util 0.76, api_latency_ms 0.60 | cpu_util |
| traffic_spike | error_rate 8.3, cache_hit_rate 1.16, db_latency_ms 0.78, api_latency_ms 0.63 | cache_hit_rate |
| compound | error_rate 7.0, api_latency_ms 0.70, db_latency_ms 0.63, cache_hit_rate 0.59 | cache_hit_rate |

The classifier learns what *accompanies* outages, symptoms first. Moving the
highest-ranked actionable feature back to "normal" helps only when that feature also happens
to lie on the incident's causal path. In the bad deploy the cache is already healthy, so the
change does nothing. In the config push, CPU is merely correlated with outages through
traffic.

