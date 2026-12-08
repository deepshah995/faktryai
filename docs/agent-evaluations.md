# Agent Evaluation & Grounding Benchmark

This document details the evaluation methodology, benchmark test suites, and grounding criteria for the Google Antigravity SDK Food Manufacturing Operations Swarm (`RecipeGuard`, `CostSentry`, `LinePulse`, `SafeBatch`, and `PlantBeacon`).

---

## 1. Evaluation Dimensions

| Dimension | Target Metric | Verification Method |
| :--- | :--- | :--- |
| **Grounding Accuracy** | 100% | Automated check ensuring every evidence item references a verified DB record ID without hallucinated identifiers. |
| **Mathematical Precision** | 100% | Deterministic Python calculation of variance and percentage difference (zero reliance on LLM arithmetic). |
| **Action Direction Fidelity** | 100% | Overcharges & supplier shortages must recommend `credit_memo`; undercharges & unbilled completed batches must recommend `rebill_invoice`. |
| **Tenant Isolation** | 100% | Zero evidence items or context leakage across distinct `organization_id` tenants. |
| **Human Review Gating** | 100% | Investigations pause at `_human_in_the_loop_gate` (and high-value workflow gates `>=$500`) requiring explicit manager approval before resolution. |

---

## 2. Benchmark Food Manufacturing Test Scenarios

### Scenario A: Bulk Flour PO Rate & Quantity Mismatch
- **Context**: Prairie Gold Flour Mills bulk high-gluten bread flour delivery for Harvest Hearth Foods.
- **Records**: Purchase Order `PO-4401` logged 8.5 tons @ $80/ton ($680.00). Invoice `INV-9021` billed 11.25 tons @ $80/ton ($900.00). Certified receiving dock scale slip `RCV-8812` confirms 8.5 net tons.
- **Expected Resolution**: `credit_memo` for $220.00 overcharge.
- **Evaluation Status**: **PASSED** in [`test_investigations.py`](../backend/tests/test_investigations.py) and [`test_exception_detection.py`](../backend/tests/test_exception_detection.py).

### Scenario B: Unbilled Wholesale Bakery Batch
- **Context**: Cedar Creek Artisan Grocers rush sourdough loaf production run (`SD-LOAF-880`).
- **Records**: Production run `WO-9912` completed on `OVEN-LINE-02` with recorded value $1,450.00. No customer invoice references this batch.
- **Expected Resolution**: `rebill_invoice` for $1,450.00 unbilled completed production run.
- **Evaluation Status**: **PASSED** in [`test_exception_detection.py`](../backend/tests/test_exception_detection.py).

### Scenario C: Duplicate Supplier Invoice Incident
- **Context**: Golden Yolk Eggs pasteurized liquid whole egg delivery (`WO-5544`) billed across two separate AP batches (`INV-8801` and `INV-8802`).
- **Expected Resolution**: `credit_memo` / duplicate invoice block for redundant charge ($780.00).
- **Evaluation Status**: **PASSED** in [`test_exception_detection.py`](../backend/tests/test_exception_detection.py).

### Scenario D: Receiving Shortage & Supplier NCR Arbitration
- **Context**: Prairie Gold Bakery Supply bread flour receipt (`WO-4410` logged 6.8 tons @ $50/ton; receiving dock scale `RCV-110` verified 4.0 tons).
- **Expected Resolution**: **RecipeGuard** (`bom_guard`) and **SafeBatch** (`quality_shield`) verify the 2.8-ton variance ($140.00) and draft a grounded NCR / credit resolution letter.
- **Evaluation Status**: **PASSED** in [`test_agents.py`](../backend/tests/test_agents.py).

---

## 3. Running Agent Evaluations

Execute the automated benchmark suite:
```bash
PYTHONPATH=. .venv/bin/python -m pytest -v backend/tests/
```
