
# Market Observer Contract (LLM)

**Estratégia, Governança e Uso Operacional**

---

## Por que existe

O **Market Observer** é um módulo de **leitura estruturada de contexto**.
Ele **não executa trades** e **não gera entradas**. Seu papel é:

* classificar o **regime de mercado** (macro),
* identificar **força dominante** (comportamento atual),
* qualificar a **eficiência do movimento** (esforço × resultado),
* produzir **permissões e bloqueios de setups** (governança),
* definir **risco contextual** (fragilidade),
* definir **invalidações estruturais** (quando a leitura deixa de valer).

O trade não acontece *pelo* Observer.
Ele acontece **com o Observer como filtro e estabilizador de decisão**.

---

## Arquitetura final (cadeia de causalidade)

### Fonte de verdade

* **Micro (15s)** → `history:<ticker>`
* **Agregação determinística** → `MarketWindowEngine → agent_context:<ticker>`
* **Curadoria para LLM** → `temporal_observer_cli.py`
* **Leitura observacional** → `llm_analyzer.py`

### Pipeline operacional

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

**Justificativa**

O LLM não “vê gráfico”.
Ele recebe **agregados governados** para leitura macro e **micro cru** apenas para detectar inflexão e perda de persistência.

---

## Hierarquia temporal (regra soberana)

A interpretação temporal é mandatória e não negociável.

### Context — 15 minutos

* Função: regime estrutural, estabilidade, range vs tendência
* Impacta diretamente:

  * `regime_read`
  * `risk_posture`

### Focus — 5 minutos

* Função: força dominante e comportamento atual
* Impacta diretamente:

  * `dominant_force`
  * `behavior_summary`

### Recent — 2 minutos (8 × 15s)

* Função: micro mudança, pré-inflexão, perda de persistência
* Regra: **nunca define regime sozinho**
* Atua apenas enfraquecendo, confirmando ou invalidando leituras maiores

### Invariantes

* `regime_read` nunca pode ser inferido apenas de `recent`
* `dominant_force` não pode ser definido por 1–2 frames
* `recent` é **alarme**, não **volante**

---

# Guia de Leitura do Retorno da LLM

**Regime, Força Dominante, Fluxo e Viés de Trade**

Este documento descreve **como interpretar o output da LLM** e **como traduzi-lo em estratégia**, sem:

* execução de ordens,
* preços,
* sizing.

O papel da LLM é **governar o contexto**:

> autorizar, bloquear ou priorizar tipos de trade,
> nunca executar trades.

---

## Visão geral do output

O retorno descreve o mercado em **camadas causais**, não em sinais.

Fluxo lógico de leitura:

* Regime
* Força dominante
* Comportamento (fluxo × preço)
* Viés
* Risco
* Invalidação

---

## Regime (`regime_read`)

Define **o universo de trades possíveis**.

Valores possíveis:

* `trending`
* `ranging`
* `transitioning`
* `unclear`

| Regime        | Significado estrutural      | Estratégia favorecida     |
| ------------- | --------------------------- | ------------------------- |
| trending      | Direção clara e persistente | Continuação               |
| ranging       | Mercado balanceado / defesa | Reversão                  |
| transitioning | Mudança em curso            | Reversão tática ou espera |
| unclear       | Leitura fraca               | No-trade                  |

**Regra estrutural:**
Nunca operar contra o regime.

---

## Força dominante (`dominant_force`)

Identifica **quem está tentando mover o mercado**.

Valores:

* `buyers`
* `sellers`
* `balanced`

Uso estratégico:

* Em `trending`: operar **a favor** da força
* Em `ranging` ou `transitioning`: observar **falha da força**

Força dominante indica **esforço**, não resultado.

---

## Comportamento (`behavior_summary`)

Este é o **núcleo causal** do sistema.

### Fluxo × Preço (`flow_vs_price`)

* `aligned` → fluxo gera deslocamento
* `divergent` → fluxo não gera deslocamento
* `mixed` → relação instável

Uso estratégico:

* `aligned` → continuação viável
* `divergent` → alerta de exaustão / reversão

---

### Esforço × Resultado (`effort_vs_result`)

* `efficient` → pouco esforço, bom resultado
* `inefficient` → muito esforço, pouco resultado
* `mixed`

Leitura:

* `efficient` → tendência saudável
* `inefficient` → absorção, defesa estrutural ou exaustão

---

### Persistência (`persistence`)

* `high`
* `medium`
* `low`

Persistência aumenta confiabilidade, mas também risco de clímax.

---

## Viés de trade (`bias_assessment`)

Define **qual classe de trade é compatível com o contexto**, não a execução.

### Primary bias

* `continuation`
* `reversion`
* `no_trade`

| Regime   | Fluxo     | Esforço     | Viés esperado |
| -------- | --------- | ----------- | ------------- |
| trending | aligned   | efficient   | continuation  |
| trending | divergent | inefficient | transitioning |
| ranging  | divergent | inefficient | reversion     |
| unclear  | qualquer  | qualquer    | no_trade      |

---

### Confidence

* `low` → leitura frágil
* `medium`
* `high` → leitura consistente

Confiança alta **não implica risco baixo**.

---

### Time horizon

Define **escala temporal do viés**, não o setup.

* `micro` → curtíssimo prazo
* `short` → intraday tático
* `session` → leitura válida para a sessão

`time_horizon` **nunca autoriza trade sozinho**.
Ele apenas calibra duração e expectativa.

---

## Postura de risco (`risk_posture`)

Campos:

* `risk_level`: low | medium | high
* `fragility`: none | potential | elevated

Interpretação:

* `potential` → mercado sensível a ruptura
* `elevated` → evitar insistência direcional

Fragilidade **limita agressividade**, independentemente do viés.

---

## Invalidation conditions

Definem **quando a leitura deixa de valer**.

* qualitativas
* estruturais
* persistentes

Funcionam como **stop lógico de tese**, não como stop de preço.

---

## Observer notes

Servem para:

* auditoria,
* aprendizado,
* comparação ex-post.

Não servem para entrada, saída ou justificativa emocional.

---

## Pipeline estratégico (síntese)

```
Regime
 → Força dominante
   → Fluxo funciona?
     → Esforço eficiente?
       → Viés permitido
         → Horizonte compatível
           → Risco aceitável
             → Trade possível (fora da LLM)
```

A LLM **delimita o espaço de decisão**.
A execução ocorre **fora** dela.

---

## Regra final de síntese

> **Trade = Regime + Fluxo + Eficiência + Persistência − Fragilidade**
> calibrado por `time_horizon`

Se qualquer termo falhar → **bloqueio ou redução**.

---


## Material de Referência Operacional

Para uso diário e leitura rápida do retorno da LLM (regime, força, fluxo, viés, risco e invalidação), consulte a **Tabela Mestre de Leitura Operacional**:

👉 [`master_table.md`](./doc/master_table.md)

Este material complementa o contrato descrito acima e deve ser utilizado como
**referência prática**, não como substituto do contexto conceitual.


---
