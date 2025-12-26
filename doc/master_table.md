
## Tabela Mestre — Leitura LLM → Estratégia de Trade

### 1. Regime × Estratégia

| Regime (`regime_read`) | Estado de mercado       | O que o mercado permite | Estratégia favorecida   | Estratégia proibida |
| ---------------------- | ----------------------- | ----------------------- | ----------------------- | ------------------- |
| trending               | Direção dominante clara | Continuidade direcional | Continuation            | Reversion           |
| ranging                | Equilíbrio / defesa     | Oscilação controlada    | Reversion               | Continuation        |
| transitioning          | Mudança em curso        | Assimetrias curtas      | Reversion tática / Wait | Momentum agressivo  |
| unclear                | Leitura fraca           | Nada confiável          | No-trade                | Qualquer            |

---

### 2. Força Dominante × Uso Estratégico

| Força dominante (`dominant_force`) | Significado            | Uso em trending | Uso em ranging / transitioning |
| ---------------------------------- | ---------------------- | --------------- | ------------------------------ |
| buyers                             | Compradores pressionam | Operar a favor  | Avaliar falha para reversão    |
| sellers                            | Vendedores pressionam  | Operar a favor  | Avaliar exaustão               |
| balanced                           | Forças equilibradas    | Cuidado         | Ambiente de reversão curta     |

---

### 3. Fluxo × Preço (núcleo causal)

| `flow_vs_price` | Leitura causal              | Implicação           |
| --------------- | --------------------------- | -------------------- |
| aligned         | Fluxo gera deslocamento     | Continuação saudável |
| divergent       | Fluxo não gera deslocamento | Exaustão / absorção  |
| mixed           | Relação instável            | Reduzir confiança    |

---

### 4. Esforço × Resultado

| `effort_vs_result` | Leitura                         | Interpretação estratégica |
| ------------------ | ------------------------------- | ------------------------- |
| efficient          | Pouco esforço, bom deslocamento | Tendência forte           |
| inefficient        | Muito esforço, pouco resultado  | Reversão latente          |
| mixed              | Alternância                     | Mercado indeciso          |

---

### 5. Persistência × Risco

| `persistence` | O que indica              | Uso prático                                  |
| ------------- | ------------------------- | -------------------------------------------- |
| high          | Comportamento consistente | Aumenta confiança, mas eleva risco de clímax |
| medium        | Movimento em formação     | Operar com cautela                           |
| low           | Ruído                     | Evitar insistência                           |

---

### 6. Combinações-chave (as que realmente importam)

| Regime        | Flow vs Price     | Effort vs Result | Viés (`primary_bias`)   |
| ------------- | ----------------- | ---------------- | ----------------------- |
| trending      | aligned           | efficient        | continuation            |
| trending      | divergent         | inefficient      | transitioning / caution |
| transitioning | divergent         | inefficient      | reversion               |
| ranging       | mixed / divergent | inefficient      | reversion               |
| qualquer      | mixed             | mixed            | no_trade                |

---

### 7. Viés × Horizonte

| `primary_bias` | `time_horizon` | Tipo de trade                |
| -------------- | -------------- | ---------------------------- |
| continuation   | micro          | Pullback / continuação curta |
| continuation   | short          | Direcional intraday          |
| reversion      | micro          | Scalps contra excesso        |
| reversion      | short          | Retorno à média              |
| no_trade       | qualquer       | Ficar fora                   |

---

### 8. Confiança × Agressividade

| `confidence` | Leitura              | Postura            |
| ------------ | -------------------- | ------------------ |
| high         | Contexto consistente | Trade permitido    |
| medium       | Contexto razoável    | Reduzir frequência |
| low          | Leitura fraca        | Evitar trade       |

---

### 9. Risco × Postura

| `risk_level` | `fragility` | Interpretação      | Ação                  |
| ------------ | ----------- | ------------------ | --------------------- |
| low          | none        | Ambiente estável   | Trade normal          |
| medium       | potential   | Sensível a mudança | Reduzir agressividade |
| high         | elevated    | Instável           | No-trade / defesa     |

---

### 10. Invalidação × Governança

| Tipo de invalidação               | O que significa   | Ação            |
| --------------------------------- | ----------------- | --------------- |
| Fluxo muda de lado e persiste     | Controle mudou    | Matar tese      |
| Preço passa a seguir fluxo oposto | Estrutura quebrou | Encerrar viés   |
| Volatilidade explode contra tese  | Risco aumentou    | Sair / bloquear |

---

### 11. Observer Notes × Uso correto

| Conteúdo                 | Serve para              | Não serve para  |
| ------------------------ | ----------------------- | --------------- |
| Descrição causal         | Auditoria / aprendizado | Entrada / saída |
| Mudança de comportamento | Ajuste de viés          | Justificar erro |
| Contexto qualitativo     | Comparação ex-post      | Sinal           |

---

## Regra final (síntese)

> **Trade = Regime + Fluxo + Eficiência + Persistência − Fragilidade**

Se qualquer termo falha → **bloqueio ou redução**.

