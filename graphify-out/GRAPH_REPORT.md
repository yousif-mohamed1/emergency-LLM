# Graph Report - najda-triage  (2026-11-20)

## Corpus Check
- 80 files · ~66,280 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 28 file(s) not represented in the graph (top: .jsonl 14, .zip 7, .cmd 2)
- WARNING: 28 of 108 files seen (26%) have no supported extractor and are missing from this graph entirely. It may look complete while representing only part of the codebase.

## Summary
- 489 nodes · 925 edges · 18 communities (13 shown, 5 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 36 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Core Modules & Imports
- Project Docs & Design Notes
- Observation Flag Schema
- Rule Scoring Engine
- Extraction Prompts v3-v10
- Source Workbook Scenarios
- Flag Extraction & Evidence
- Evaluation Harness
- Rule Tests
- Service Recommendations Config
- Workbook Data Loader
- Rules YAML Config
- Web Server Tests
- Web UI Frontend
- HTTP Request Handler
- Early Prompts v1-v2
- Observation Model Validation
- Project Root

## God Nodes (most connected - your core abstractions)
1. `all` - 55 edges
2. `extract_flags()` - 30 edges
3. `score_flags()` - 27 edges
4. `RuleTests` - 24 edges
5. `load_config()` - 19 edges
6. `WebTests` - 17 edges
7. `ExtractionTests` - 16 edges
8. `Unvalidated three-service rubric` - 13 edges
9. `run()` - 11 edges
10. `verify_evidence()` - 11 edges

## Surprising Connections (you probably didn't know these)
- `Historical schema failure log` --semantically_similar_to--> `Evidence backed tri state flags`  [INFERRED] [semantically similar]
  najda-extraction-results.txt → docs/build-plan.md
- `Completion is not semantic accuracy` --semantically_similar_to--> `CNC semantic conflation`  [INFERRED] [semantically similar]
  CHANGELOG.md → docs/digit-injury-fix-2026-11-19.md
- `Historical v1 cleanup log` --semantically_similar_to--> `Exact evidence validator`  [INFERRED] [semantically similar]
  najda-extraction-results-cleanup.txt → docs/verification-2026-11-17.md
- `EvidenceTests` --uses--> `ExtractionError`  [INFERRED]
  tests/test_evidence.py → src/najda/extract.py
- `ExtractionTests` --uses--> `ExtractionError`  [INFERRED]
  tests/test_extract.py → src/najda/extract.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Explainable local triage pipeline** — docs_build_plan_fact_extraction_and_rule_scoring, docs_build_plan_local_advisory_inference, docs_build_plan_evidence_backed_tri_state_flags, docs_build_plan_planned_shared_output_contract [EXTRACTED 1.00]
- **Versioned evaluation audit trail** — eval_readme_frozen_bilingual_evaluation_batch, eval_readme_auditable_local_evaluation_runner, eval_readme_no_repeat_scenario_registry, docs_evaluation_2026_11_18_prompt_selection_and_encoding_repair, docs_evaluation_2026_11_18_historical_v6_partial_metrics [EXTRACTED 1.00]
- **Separate ambulance fire and police scoring** — graphify_out_converted_final_v_1_94548bc3_ambulance, graphify_out_converted_final_v_1_94548bc3_fire, graphify_out_converted_final_v_1_94548bc3_police, graphify_out_converted_final_v_1_94548bc3_overall_maximum [EXTRACTED 1.00]
- **Bilingual source-derived scenario groups** — graphify_out_converted_final_v_1_94548bc3_review_corpus, graphify_out_converted_final_v_1_94548bc3_simsamu, graphify_out_converted_final_v_1_94548bc3_road_corpus, graphify_out_converted_final_v_1_94548bc3_home_corpus [EXTRACTED 1.00]

## Communities (18 total, 5 thin omitted)

### Community 0 - "Core Modules & Imports"
Cohesion: 0.07
Nodes (9): check_workbook(), ExtractedFlag, main(), check_model(), main(), request(), main(), ollama_status() (+1 more)

### Community 1 - "Project Docs & Design Notes"
Cohesion: 0.06
Nodes (42): Completion is not semantic accuracy, Observation list and evidence retry, Shortened retry diagnostics fix, Evidence backed tri state flags, Fact extraction and rule scoring, Historical classifier baseline, Local advisory inference, M0 through M9 roadmap (+34 more)

### Community 2 - "Observation Flag Schema"
Cohesion: 0.04
Nodes (55): age_group, arson_attempt, breathing_absent, breathing_difficulty, burn_or_scald, caustic_or_battery_swallowed, chemical_exposure, chemical_spill (+47 more)

### Community 3 - "Rule Scoring Engine"
Cohesion: 0.07
Nodes (17): Level, Clause, ConfigModel, load_config(), main(), RecommendationConfig, ReviewAlert, Rule (+9 more)

### Community 4 - "Extraction Prompts v3-v10"
Cohesion: 0.09
Nodes (9): Extraction prompt v10, Extraction prompt v3, Extraction prompt v4, Extraction prompt v5, Extraction prompt v6, Extraction prompt v7, Extraction prompt v8, Extraction prompt v9 (+1 more)

### Community 5 - "Source Workbook Scenarios"
Cohesion: 0.14
Nodes (25): Arabic 911 dataset v1, SIM-023 accidental knife cut, Draft ambulance urgency levels, ASAPS records excluded, Unvalidated three-service rubric, Draft fire urgency levels, Non-emergency and vague drafts, 30 home source cases (+17 more)

### Community 6 - "Flag Extraction & Evidence"
Cohesion: 0.09
Nodes (10): DuplicateObservation, EvidenceMismatch, extract_flags(), parse_flags(), system_prompt(), validation_details(), verify_evidence(), EvidenceTests (+2 more)

### Community 7 - "Evaluation Harness"
Cohesion: 0.16
Nodes (11): audit_novelty(), strings(), compare(), digest(), load_cases(), main(), normalized(), read_saved_text() (+3 more)

### Community 9 - "Service Recommendations Config"
Cohesion: 0.10
Nodes (20): ambulance_below_threshold, CRITICAL, HIGH, LOW, MEDIUM, NONE, CRITICAL, HIGH (+12 more)

### Community 10 - "Workbook Data Loader"
Cohesion: 0.14
Nodes (7): load_workbook_reports(), main(), parse_scenario(), read_sheet(), Scenario, WorkbookReports, WorkbookTests

### Community 11 - "Rules YAML Config"
Cohesion: 0.11
Nodes (18): ambulance_send_threshold, ar-EG, en, review_alerts, flag, question, reason, rules (+10 more)

### Community 12 - "Web Server Tests"
Cohesion: 0.17
Nodes (3): ExtractionError, LocalServer, WebTests

### Community 13 - "Web UI Frontend"
Cohesion: 0.31
Nodes (5): edited(), element(), examples, humanize(), render()

## Knowledge Gaps
- **1 isolated node(s):** `najda-triage`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 143 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **5 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `all` connect `Observation Flag Schema` to `Rules YAML Config`?**
  _High betweenness centrality (0.167) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `RuleTests` (e.g. with `Clause` and `RuleConfig`) actually correct?**
  _`RuleTests` has 2 INFERRED edges - model-reasoned connections that need verification._
- **What connects `najda-triage` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Core Modules & Imports` be split into smaller, more focused modules?**
  _Cohesion score 0.07364114552893045 - nodes in this community are weakly interconnected._
- **Why does `when` connect `Rules YAML Config` to `Observation Flag Schema`?**
  _High betweenness centrality (0.160) - this node is a cross-community bridge._
- **Should `Project Docs & Design Notes` be split into smaller, more focused modules?**
  _Cohesion score 0.06103896103896104 - nodes in this community are weakly interconnected._
- **Should `Observation Flag Schema` be split into smaller, more focused modules?**
  _Cohesion score 0.03636363636363636 - nodes in this community are weakly interconnected._
## Build audit

Semantic token usage and monetary cost are unavailable from the session agent tools; zero values in the generated cost section are placeholders, not measured usage or a claim of free extraction. No separate model API was used.

All 26 semantic files were read completely. The two UTF-16 logs were checked using their actual encoding. Workbook coverage uses the converted Markdown sidecar. See coverage.json and graph-health.json.

The default undirected graph merges relationships between the same pair of nodes. Full relationship evidence is retained in extraction-audit.json. Historical results and draft dispatch policies are documentation, not clinical validation.

Graph health: 129 dangling endpoints; 1 self-loop (recursive novelty traversal); 434 same-endpoint relationships merged in the default undirected view. The raw audit preserves them.

Raw JSONL traces, CSV/TSV copies, ZIP snapshots, CSS, launcher batch files, and runtime logs are outside the default extraction; coverage-exclusions.json lists these files. No archive contents were expanded.
