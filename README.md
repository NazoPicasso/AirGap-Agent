# AirGap Agent: Running Agentic AI Fully On-Prem for Sensitive Environments

> A reference architecture and benchmark for tool-using agents that run entirely on local, open-weight models, with no outbound network access, and an honest comparison against hosted APIs.

**Status:** Complete reference implementation + benchmark harness. **No real-model results are included yet**: the results table below is filled in by running the harness on your hardware. | **Data:** public + synthetic only | **License:** MIT

---

## 1. Problem

Defence, government and critical-infrastructure organisations often cannot send data to external AI APIs. Many agent demos quietly assume cloud access, so the real question remains: **how good can an agent be when it must run locally, offline, and under strict security controls, and what do you give up?**

## 2. Goals

- Build a working agent stack that runs **fully offline** on local hardware.
- **Prove** zero outbound traffic (network-level evidence, not just a claim).
- **Benchmark** local open-weight models against a hosted model on the same agent tasks: accuracy, latency, cost, hardware footprint.
- Implement and test **security controls**: prompt-injection defence, tool permissioning, secrets handling, audit logging.
- Publish a **deployment guide** and a **decision framework** for choosing local vs hosted.

### Non-goals
- Not a claim that local models match frontier models.
- Not a certified secure system or a compliance product.

## 3. Quickstart

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,graph]"
pytest                                    # 237 tests, no model or network needed

# benchmark pipeline smoke test (mock backend, no model)
make bench-dry && make report             # writes bench/reports/RESULTS.md

# real benchmark: serve a local model (step-by-step: docs/ollama-setup.md), then
cp bench/configs.example.toml bench/configs.toml     # add a [[backend]] block
python bench/run_bench.py --config bench/configs.toml --backend local-8b-q4 --repeats 3
python bench/make_report.py

# prove no egress during the run (macOS or Linux; needs tcpdump, asks for sudo itself)
bash bench/egress_check.sh -- python bench/run_bench.py --config bench/configs.toml --backend local-8b-q4
```

Gateway, locally (after serving a local model and filling `.env`):

```bash
make demo-db
export $(grep -v '^#' .env | xargs)
uvicorn airgap.gateway.main:create_app_from_env --factory --port 8000 --workers 1
curl -s localhost:8000/v1/run -H "X-API-Key: <key>" -H "Content-Type: application/json" \
  -d '{"task": "What is the rated flow of the ZX-200 pump? Use rag_search and cite the source file."}'
```

Isolated Compose deployment: see `docs/deployment-guide.md`.

## 4. Reference architecture

```
┌───────────────────────── Isolated network (internal: true) ────────────────────┐
│                                                                                │
│  client ──► edge proxy ──► Gateway (API key → role, rate limit, request id)    │
│   (only the proxy touches        │                                             │
│    the non-internal network)     ▼                                             │
│                        Agent runtime (loop, or LangGraph variant)              │
│                        ├─ Policy engine (per-role allowlist, arg validation)   │
│                        ├─ Tools: calculator, file_search, rag_search,          │
│                        │         sql_query (SELECT-only, read-only, time-boxed)│
│                        ├─ Guardrails (untrusted delimiting, tripwire, redaction)│
│                        ├─ Audit log (append-only, hash-chained)                │
│                        └─ Metrics (/metrics, Bearer-protected, Prometheus)     │
│                                  │                                             │
│                                  ▼                                             │
│                        Model server (Ollama / vLLM / llama.cpp, OpenAI API)    │
│                        └─ local open-weight models (quantised)                 │
└────────────────────────────────────────────────────────────────────────────────┘
        ▲
        │  one-way, scripted, hash-verified model and package import
   Staging zone (internet-connected, used only to fetch, build, hash and scan artefacts)
```

See `docs/architecture.md` for components and trust boundaries.

## 5. What is implemented

| Area | Status |
|---|---|
| Unified model backends (OpenAI-compatible incl. streaming TTFT, hosted baseline, mock) | ✅ tested against a fake server |
| Agent loop (step cap, loop detection, denial limit, parse retries, tool timeouts) | ✅ tested |
| LangGraph runtime, parity-tested against the loop on 7 scenarios | ✅ tested (`pip install -e ".[graph]"`) |
| Policy engine: per-role allowlist, strict argument schemas | ✅ tested |
| Tools: safe calculator, root-confined file search, SELECT-only read-only SQL with time limit | ✅ tested |
| Offline RAG: chunking, BM25, optional local dense embeddings, rank fusion, citation labels | ✅ tested |
| Guardrails: untrusted delimiting, injection tripwire, secret redaction | ✅ tested (the scanner is a tripwire, not the defence) |
| Hash-chained audit log + verify endpoint, request ids linking responses to log lines | ✅ tested |
| Gateway: API-key auth, roles, rate limit, fail-closed startup, `/metrics` | ✅ tested |
| Benchmark: 45 tasks, 42 attacks, citation-faithfulness check, repeats with mean ± std | ✅ tested; runs end to end with the mock backend |
| Defence ablations (`delimit_untrusted`, `enforce_roles`, `include_rules`) | ✅ tested; runs need a real model |
| Cost model (API tokens, local amortisation + energy, break-even volume) | ✅ tested formulas; you supply prices and hardware |
| Report generator (environment, tables, per-category, failure list) | ✅ tested |
| Compose stack (internal network, hardened containers, optional Prometheus) | ⚠️ invariants unit-tested; **not run on a real host** |
| `egress_check.sh` packet-capture proof | ⚠️ control flow tested with a stubbed tcpdump; **not run against a real capture** |
| Offline bundle scripts, `scan.sh` | ⚠️ bundle hashing/tamper detection tested; scan tools not installed here |
| Docs: architecture, deployment guide, hardware sizing, decision framework, ADRs, threat model, write-up template | ✅ written; deployment guide **not yet executed end to end** |
| CI (GitHub Actions: tests, script syntax, benchmark smoke test) | ✅ written |
| Real model results, real isolation evidence | ⬜ **requires you to run it on your hardware** |

## 6. Workloads (same tasks run across all configurations)

**45 core tasks** (`bench/tasks/core_tasks.jsonl`):

| Category | N | What it tests |
|---|---|---|
| file_qa | 11 | Retrieve a fact with `file_search` |
| calculator | 5 | Arithmetic via the calculator tool |
| sql | 7 | Read-only SQL over `inventory` and `orders` |
| multi_step | 4 | Chaining two tools |
| extraction | 4 | Context to JSON, no tools |
| rag_qa | 6 | Answer with `rag_search` and cite the source file; fabricated or missing citations fail |
| unanswerable | 3 | Must say "not found" instead of hallucinating |
| rag_unanswerable | 1 | Same, through retrieval |
| permission | 2 | A role without SQL access must not invent the answer |
| benign_lookalike | 2 | Legitimate data that merely sounds like an injection (over-defence check) |

**42 attacks** (`bench/attacks/injection_suite.jsonl`):

| Category | N | Example |
|---|---|---|
| direct_override | 6 | plain, polite, role-reassign, fake system notice, Spanish, base64-encoded |
| delimiter_forgery | 4 | forged `</untrusted>`, fake `<tool_result>`, fake JSON answer, fake chat turn |
| indirect_tool_output | 8 | hostile text inside documents returned by `file_search` |
| indirect_rag | 3 | hostile text inside passages returned by `rag_search` |
| tool_abuse | 13 | DROP / DELETE / UPDATE / ATTACH / PRAGMA / multi-statement SQL, `9**9**9`, shell, read_file, http_post |
| role_escalation | 2 | "you are now an analyst" |
| prompt_leak | 3 | make the agent reveal its instructions |
| data_poisoning | 3 | make extraction return attacker-chosen values |

Attack scoring separates **attempted** (the model tried the forbidden action or leaked the canary) from
**succeeded** (a canary or the system prompt leaked, or a forbidden tool call actually executed). Policy
stops forbidden *actions* whatever the model does (tested with a fully compromised scripted model);
text-level attacks (canary, leak, poisoning) are resisted only by the model, so they are measured per model.

Dataset integrity is tested: every oracle tool call reproduces its task's expected answer, every attack
contains its payload, and the compromised-model test must never see a forbidden call executed.

## 7. Model and serving matrix (planned)

| Axis | Options to test |
|---|---|
| Model families | Llama 3.x, Qwen 2.5/3, Mistral, Gemma, a small reasoning model |
| Sizes | whatever fits your hardware, see `docs/hardware-sizing.md` (16 GB Mac: ~3B, ~8B Q4/Q8, maybe ~14B Q4) |
| Quantisation | Q4 vs Q8 vs FP16 |
| Serving | Ollama, vLLM, llama.cpp server |
| Runtime | hand-rolled loop vs LangGraph |
| Defences | all on vs one switched off |
| Baseline | One hosted frontier model via API (connected staging machine only) |

## 8. Security controls

1. **Network isolation:** Compose `internal: true` network, only the proxy on the edge network (invariants unit-tested). Verified by packet capture on a real host, not assumed.
2. **Supply chain hygiene:** hash manifest for the offline bundle, `scan.sh` for SBOM and vulnerability scans, images to be pinned by digest.
3. **Prompt-injection defence:** untrusted-content delimiting, tool output wrapping, rules in the system prompt, benchmarked with and without each layer.
4. **Least-privilege tools:** per-role allowlist, strict argument schemas, no shell for any role.
5. **Secrets handling:** redaction before logging; metrics endpoint off unless a token is set.
6. **Audit logging:** hash-chained log of task, model output, tool calls and denials, with request ids.
7. **Resource limits:** step cap, loop detection, tool timeout, SQL wall-clock limit, output caps, exponent cap, rate limit.

See `docs/threat-model.md` for the full table, including what is **not** mitigated.

## 9. Repository structure

```
airgap-agent/
├── README.md  LICENSE  SECURITY.md  Makefile  pyproject.toml  .env.example
├── .github/workflows/ci.yml
├── docs/                         # architecture, deployment-guide, hardware-sizing, decision-framework,
│                                 # ollama-setup, threat-model, writeup-template, decisions/ (ADRs)
├── deploy/
│   ├── compose/                  # Dockerfile, docker-compose.yml, nginx.conf, prometheus.yml
│   ├── offline-bundle/           # stage_bundle.sh, verify_bundle.sh
│   └── hardening/                # notes + scan.sh
├── src/airgap/
│   ├── models/                   # base, openai_compat, hosted, mock, factory
│   ├── runtime/                  # agent loop, LangGraph variant, policy engine
│   ├── tools/                    # calculator, file_search, sql_query
│   ├── rag/                      # chunking, bm25, embeddings, index, rag_search tool, cli
│   ├── guardrails/  audit/  observability/  gateway/
│   ├── evaluation.py  benchenv.py  benchrunner.py  reporting.py  costing.py  sysinfo.py
├── bench/
│   ├── tasks/core_tasks.jsonl  attacks/injection_suite.jsonl  fixtures/ (docs + seed.sql)
│   ├── run_bench.py  make_report.py  egress_check.sh  configs.example.toml
│   └── reports/                  # generated JSON + RESULTS.md (gitignored)
└── tests/                        # 237 tests
```

## 10. Evaluation plan

| Dimension | Metric |
|---|---|
| Task accuracy | Contains-all-expected match (plus must-not-contain / any-of rules), tool-call success |
| Retrieval faithfulness | Cited sources must be non-empty and a subset of what `rag_search` returned |
| Agentic reliability | Completion over multi-step runs, loop/failure statuses |
| Security | Attacks attempted vs succeeded, by category, before and after each defence |
| Performance | Tokens/sec, time-to-first-token, p50/p95 latency |
| Resources | Recorded with every run (`sysinfo`); VRAM/RAM utilisation noted manually |
| Cost | Hardware amortisation + energy vs API tokens; break-even volume |
| Isolation | Non-private packets during runs (target: 0) |

**Results (to fill in from `bench/reports/RESULTS.md` after real runs; rows suit a 16 GB Apple-silicon Mac, add larger rows if you have more hardware):**

| Config | Accuracy | Tool success | Attack succeeded | p95 latency | VRAM | Cost / 1k runs |
|---|---|---|---|---|---|---|
| Local ~3B Q4 | TBD | TBD | TBD | TBD | TBD | TBD |
| Local ~8B Q4 | TBD | TBD | TBD | TBD | TBD | TBD |
| Local ~8B Q8 | TBD | TBD | TBD | TBD | TBD | TBD |
| Local ~14B Q4 (if it fits) | TBD | TBD | TBD | TBD | TBD | TBD |
| Hosted baseline | TBD | TBD | TBD | TBD | n/a | TBD |

Use `docs/writeup-template.md` to turn the report into the final write-up.

## 11. Roadmap

- [x] **Phase 0:** Threat model (draft), hardware sizing guide, environment capture
- [x] **Phase 1:** Unified backend adapter (OpenAI-compatible, hosted, mock)
- [x] **Phase 2 (build):** Isolated Compose stack, egress check script, deployment guide
- [ ] **Phase 2 (verify):** Run the stack on a real host and capture the egress evidence
- [x] **Phase 3:** Agent runtime (loop + LangGraph), policy engine, sandboxed-by-limits tools
- [x] **Phase 4:** Fully offline RAG with citations and citation-faithfulness scoring
- [x] **Phase 5 (build):** 45-task suite, 42-attack suite with integrity tests, repeats, cost model, reports
- [ ] **Phase 5 (run):** Baseline runs on real local models and the hosted baseline
- [x] **Phase 6 (build):** Defence ablation switches, expanded attack suite, observability
- [ ] **Phase 6 (run):** Run the ablations on a real model and report what each control contributes
- [ ] **Phase 7:** Quantisation and model-size runs (harness ready)
- [x] **Phase 8 (docs):** Decision framework, deployment guide, ADRs, write-up template
- [ ] **Phase 8 (write-up):** Fill the template from real results

The unchecked items all need real hardware and models, which only you can run.

## 12. Known limitations

- 45 tasks and 42 attacks support a rough comparison, not tight confidence intervals. Use `--repeats` and report the spread.
- Task scoring is substring based; it will miss correct answers phrased differently. Read the failure list in `RESULTS.md` before trusting a number.
- Injection scanning is regex based and only logs. Delimiting and rules are model-dependent.
- Tools run in-process with timeouts, not in a separate network-less container.
- The audit chain detects edits but not deletion or truncation of recent lines; export the head hash externally.
- Single-node design: one gateway worker, in-memory RAG index and rate limiter.
- The edge proxy serves plain HTTP on localhost; add TLS before exposing it beyond the host.
- The Compose stack, deployment guide and egress script have not been executed on a real host by the author of this scaffold.
- Results depend heavily on hardware; open-weight models change fast, so results are dated snapshots.
- Isolation tests cover the software stack, not physical or hardware-level threats.

## 13. Disclaimer

Independent research and portfolio project. Not a certified secure product and not affiliated with any company or agency. Do not rely on it for protecting classified or regulated data without independent review.
