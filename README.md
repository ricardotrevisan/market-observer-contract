# Market Observer Contract (LLM)

**Strategy, Governance, and Operational Use**

---

## Why It Exists

The **Market Observer** is a **structured context-reading** module.
It **does not execute trades** and **does not generate entries**. Its role is to:

* classify the **market regime** (macro),
* identify the **dominant force** (current behavior),
* qualify **move efficiency** (effort × result),
* produce **setup permissions and blocks** (governance),
* define **contextual risk** (fragility),
* define **structural invalidations** (when the read no longer applies).

The trade does not happen *because of* the Observer.
It happens **with the Observer as a filter and decision stabilizer**.

---

## Final Architecture (Causal Chain)

### Source of truth

* **Micro (15s)** → `history:<ticker>`
* **Deterministic aggregation** → `MarketWindowEngine → agent_context:<ticker>`
* **LLM curation** → `temporal_observer_cli.py`
* **Observational read** → `llm_analyzer.py`

### Operational pipeline

```
history (15s frames) ----> window_engine ----> agent_context (stats + regime_context)
         |                                           |
         |-------------------------------------------|
                        temporal_observer_cli
                                  |
                              llm_input
                                  |
                             llm_analyzer
                                  |
                              observer_read (JSON)
```

**Rationale**

The LLM does not "see charts".
It receives **governed aggregates** for macro reading and **raw micro** only to detect inflection and loss of persistence.

---

## Temporal Hierarchy (Sovereign Rule)

Temporal interpretation is mandatory and non-negotiable.

### Context — 15 minutes

* Function: structural regime, stability, range vs trend
* Directly impacts:

  * `regime_read`
  * `risk_posture`

### Focus — 5 minutes

* Function: dominant force and current behavior
* Directly impacts:

  * `dominant_force`
  * `behavior_summary`

### Recent — 2 minutes (8 × 15s)

* Function: micro change, pre-inflection, loss of persistence
* Rule: **never defines regime alone**
* Only weakens, confirms, or invalidates higher-level reads

### Invariants

* `regime_read` can never be inferred only from `recent`
* `dominant_force` cannot be defined by 1–2 frames
* `recent` is an **alarm**, not a **steering wheel**

---

# Guide to Reading the LLM Output

**Regime, Dominant Force, Flow, and Trade Bias**

This document describes **how to interpret the LLM output** and **how to translate it into strategy**, without:

* order execution,
* prices,
* sizing.

The role of the LLM is to **govern context**:

> authorize, block, or prioritize trade types,
> never execute trades.

---

## Output Overview

The output describes the market in **causal layers**, not signals.

Logical reading flow:

* Regime
* Dominant force
* Behavior (flow × price)
* Bias
* Risk
* Invalidation

---

## Regime (`regime_read`)

Defines **the universe of possible trades**.

Possible values:

* `trending`
* `ranging`
* `transitioning`
* `unclear`

| Regime        | Structural meaning          | Favored strategy          |
| ------------- | --------------------------- | ------------------------- |
| trending      | Clear, persistent direction | Continuation              |
| ranging       | Balanced market / defense   | Reversion                 |
| transitioning | Change in progress          | Tactical reversion / wait |
| unclear       | Weak read                   | No-trade                  |

**Structural rule:**
Never trade against the regime.

---

## Dominant force (`dominant_force`)

Identifies **who is trying to move the market**.

Values:

* `buyers`
* `sellers`
* `balanced`

Strategic use:

* In `trending`: trade **with** the force
* In `ranging` or `transitioning`: watch for **force failure**

Dominant force indicates **effort**, not result.

---

## Behavior (`behavior_summary`)

This is the system's **causal core**.

### Flow × Price (`flow_vs_price`)

* `aligned` → flow produces displacement
* `divergent` → flow does not produce displacement
* `mixed` → unstable relationship

Strategic use:

* `aligned` → continuation is viable
* `divergent` → exhaustion / reversion alert

---

### Effort × Result (`effort_vs_result`)

* `efficient` → low effort, good result
* `inefficient` → high effort, low result
* `mixed`

Reading:

* `efficient` → healthy trend
* `inefficient` → absorption, structural defense, or exhaustion

---

### Persistence (`persistence`)

* `high`
* `medium`
* `low`

Persistence increases reliability, but also the risk of climax.

---

## Trade bias (`bias_assessment`)

Defines **which trade class is compatible with context**, not execution.

### Primary bias

* `continuation`
* `reversion`
* `no_trade`

| Regime   | Flow      | Effort     | Expected bias  |
| -------- | --------- | ---------- | -------------- |
| trending | aligned   | efficient  | continuation   |
| trending | divergent | inefficient| transitioning  |
| ranging  | divergent | inefficient| reversion      |
| unclear  | any       | any        | no_trade       |

---

### Confidence

* `low` → fragile read
* `medium`
* `high` → consistent read

High confidence **does not imply low risk**.

---

### Time horizon

Defines the **temporal scale of the bias**, not the setup.

* `micro` → very short-term
* `short` → tactical intraday
* `session` → read valid for the session

`time_horizon` **never authorizes a trade by itself**.
It only calibrates duration and expectation.

---

## Risk posture (`risk_posture`)

Fields:

* `risk_level`: low | medium | high
* `fragility`: none | potential | elevated

Interpretation:

* `potential` → market sensitive to breaks
* `elevated` → avoid directional insistence

Fragility **limits aggressiveness**, regardless of bias.

---

## Invalidation conditions

Define **when the read no longer applies**.

* qualitative
* structural
* persistent

They act as a **logical thesis stop**, not a price stop.

---

## Observer notes

Used for:

* auditing,
* learning,
* ex-post comparison.

Not used for entry, exit, or emotional justification.

---

## Strategic pipeline (summary)

```
Regime
 → Dominant force
   → Does flow work?
     → Is effort efficient?
       → Allowed bias
         → Compatible horizon
           → Acceptable risk
             → Possible trade (outside the LLM)
```

The LLM **delimits the decision space**.
Execution happens **outside** it.

---

## Final synthesis rule

> **Trade = Regime + Flow + Efficiency + Persistence − Fragility**
> calibrated by `time_horizon`

If any term fails → **block or reduce**.

---

## Operational Reference Material

For daily use and quick reading of the LLM output (regime, force, flow, bias, risk, and invalidation), see the **Master Operational Reading Table**:

👉 [`master_table.md`](./doc/master_table.md)

This material complements the contract described above and should be used as a
**practical reference**, not as a substitute for conceptual context.

