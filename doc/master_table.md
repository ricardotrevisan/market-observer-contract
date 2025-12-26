
## Master Table — LLM Reading → Trade Strategy

### 1. Regime × Strategy

| Regime (`regime_read`) | Market state              | What the market allows     | Favored strategy          | Forbidden strategy |
| ---------------------- | ------------------------- | -------------------------- | ------------------------- | ------------------ |
| trending               | Clear dominant direction  | Directional continuation   | Continuation              | Reversion          |
| ranging                | Balance / defense         | Controlled oscillation     | Reversion                 | Continuation       |
| transitioning          | Change in progress        | Short-lived asymmetries    | Tactical reversion / Wait | Aggressive momentum|
| unclear                | Weak read                 | Nothing reliable           | No-trade                  | Any                |

---

### 2. Dominant Force × Strategic Use

| Dominant force (`dominant_force`) | Meaning                | Use in trending | Use in ranging / transitioning |
| --------------------------------- | ---------------------- | --------------- | ------------------------------ |
| buyers                            | Buyers are pressing    | Trade with it   | Evaluate failure for reversion |
| sellers                           | Sellers are pressing   | Trade with it   | Evaluate exhaustion            |
| balanced                          | Forces are balanced    | Caution         | Short reversion environment    |

---

### 3. Flow × Price (causal core)

| `flow_vs_price` | Causal read                   | Implication            |
| --------------- | ----------------------------- | ---------------------- |
| aligned         | Flow produces displacement     | Healthy continuation   |
| divergent       | Flow does not produce movement | Exhaustion / absorption|
| mixed           | Unstable relationship          | Reduce confidence      |

---

### 4. Effort × Result

| `effort_vs_result` | Read                           | Strategic interpretation |
| ------------------ | ------------------------------ | ------------------------ |
| efficient          | Low effort, good displacement  | Strong trend             |
| inefficient        | High effort, low result        | Latent reversion         |
| mixed              | Alternation                    | Indecisive market        |

---

### 5. Persistence × Risk

| `persistence` | What it indicates         | Practical use                                      |
| ------------- | ------------------------- | -------------------------------------------------- |
| high          | Consistent behavior        | Raises confidence, but increases climax risk        |
| medium        | Move forming               | Trade with caution                                 |
| low           | Noise                      | Avoid directional insistence                        |

---

### 6. Key combinations (the ones that matter)

| Regime        | Flow vs Price     | Effort vs Result | Bias (`primary_bias`)        |
| ------------- | ----------------- | ---------------- | ---------------------------- |
| trending      | aligned           | efficient        | continuation                 |
| trending      | divergent         | inefficient      | transitioning / caution      |
| transitioning | divergent         | inefficient      | reversion                    |
| ranging       | mixed / divergent | inefficient      | reversion                    |
| any           | mixed             | mixed            | no_trade                     |

---

### 7. Bias × Horizon

| `primary_bias` | `time_horizon` | Trade type                       |
| -------------- | -------------- | -------------------------------- |
| continuation   | micro          | Pullback / short continuation    |
| continuation   | short          | Intraday directional             |
| reversion      | micro          | Counter-excess scalps            |
| reversion      | short          | Mean reversion                   |
| no_trade       | any            | Stay out                         |

---

### 8. Confidence × Aggressiveness

| `confidence` | Read                 | Posture            |
| ------------ | -------------------- | ------------------ |
| high         | Consistent context   | Trade allowed      |
| medium       | Reasonable context   | Reduce frequency   |
| low          | Weak read            | Avoid trading      |

---

### 9. Risk × Posture

| `risk_level` | `fragility` | Interpretation        | Action                 |
| ------------ | ----------- | --------------------- | ---------------------- |
| low          | none        | Stable environment    | Normal trading         |
| medium       | potential   | Sensitive to change   | Reduce aggressiveness  |
| high         | elevated    | Unstable              | No-trade / defense     |

---

### 10. Invalidation × Governance

| Invalidation type                    | What it means         | Action           |
| ------------------------------------ | --------------------- | ---------------- |
| Flow flips sides and persists         | Control changed       | Kill the thesis  |
| Price starts following opposite flow  | Structure broke       | End the bias     |
| Volatility spikes against the thesis  | Risk increased        | Exit / block     |

---

### 11. Observer Notes × Correct Use

| Content                 | Used for                 | Not used for      |
| ----------------------- | ------------------------ | ----------------- |
| Causal description      | Auditing / learning      | Entry / exit      |
| Behavior change         | Bias adjustment          | Justify mistakes  |
| Qualitative context     | Ex-post comparison       | Signal            |

---

## Final rule (synthesis)

> **Trade = Regime + Flow + Efficiency + Persistence − Fragility**

If any term fails → **block or reduce**.

