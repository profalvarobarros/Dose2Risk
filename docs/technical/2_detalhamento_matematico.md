# Detalhamento Matemático: Modelos de Risco e Algoritmo Híbrido

Este documento detalha o formalismo matemático e a lógica de seleção de modelos implementada no **Dose2Risk (v2.2)**. O sistema adota uma abordagem **Data-Driven**, onde todas as equações descritas abaixo são parametrizadas via configuração JSON (`config/beir_hotspot_parameters.json`), garantindo flexibilidade e rastreabilidade.

---

## 1. Lógica de Seleção Híbrida (BEIR V vs BEIR VII)

O Dose2Risk opera em modo **híbrido dinâmico** célula a célula, baseado na dose absorvida ($D$). Se o usuário não forçar um modelo específico, o sistema aplica um *Threshold de Decisão*:

$$
\text{Modelo}(D) =
\begin{cases}
\text{BEIR VII (Fase 2)} & \text{se } D < 100 \text{ mSv} \\
\text{BEIR V (1990)} & \text{se } D \ge 100 \text{ mSv}
\end{cases}
$$

*   **Justificativa:** O modelo BEIR VII é otimizado para baixas doses (< 100 mSv), incorporando o fator de redução DDREF ("Dose and Dose-Rate Effectiveness Factor"). Para altas doses, onde a linearidade com redução pode subestimar o risco agudo, ou onde o regime Linear-Quadrático do BEIR V é mais empiricamente validado (ex: Leucemia em sobreviventes de bombas atômicas), utilizamos o BEIR V.

---

## 2. Modelo BEIR VII (Baixas Doses)

Utilizado quando $D < 0.1 \text{ Sv}$. Baseia-se no relatório *BEIR VII Phase 2* (2006).

### 2.1 Forma Geral (Cânceres Sólidos)

$$ ERR = \beta_s \cdot D \cdot \exp(\gamma \cdot e^*) \cdot \left(\frac{a}{60}\right)^\eta \cdot \frac{1}{\text{DDREF}} $$

**Parâmetros Configuráveis (via JSON):**
| Parâmetro | Símbolo | Descrição | Valor Padrão |
|-----------|---------|-----------|--------------|
| Coeficiente de risco | $\beta_s$ | Sexo-dependente (M/F) | Varia por órgão |
| Idade efetiva na exposição | $e^*$ | $(e-30)/10$ se $e<30$, senão 0 | Calculado |
| Modificador de idade | $\gamma$ | Penaliza idades jovens | -0.3 (típico) |
| Decaimento etário | $\eta$ | Risco diminui com envelhecimento | -1.4 (típico) |
| Fator DDREF | DDREF | Ajuste dose-taxa | 1.0 ou 1.5 |
| Latência | - | Anos mínimos pós-exposição | 5 (sólidos), 2 (leucemia) |

### 2.2 Forma Leucemia (Linear-Quadrática)

Modelo LQ com modulação temporal complexa:

$$ ERR = \beta_s \cdot D \cdot (1 + \theta \cdot D) \cdot \exp\left(\gamma \cdot e^* + \delta \cdot \ln\left(\frac{t}{25}\right) + \phi \cdot e^* \cdot \ln\left(\frac{t}{25}\right)\right) $$

**Parâmetros Adicionais Leucemia:**
| Parâmetro | Símbolo | Descrição |
|-----------|---------|-----------|
| Componente quadrático | $\theta$ | 0.87 |
| Modificador temporal | $\delta$ | -0.48 |
| Interação idade-tempo | $\phi$ | 0.42 |
| Tempo desde exposição | $t$ | `age_att - age_exp` (anos) |

---

## 3. Modelo BEIR V (Altas Doses)

Utilizado quando $D \ge 0.1 \text{ Sv}$. Baseado no relatório *BEIR V* (1990).
Este modelo é totalmente parametrizável via JSON. Abaixo as famílias de algoritmos suportadas:

### 3.1 Modelos Lineares (Geral)

Aplicado a Cânceres Respiratórios, Digestivos e Outros.

$$ ERR = C_{\text{sexo}} \cdot D $$

*   O coeficiente $C$ é lido do JSON (`beir_v` -> `params` -> `coef`).
*   Tipos de modelo: `linear`, `linear_digestive`, `linear_other`

**Valores no JSON Atual:**
| Órgão/Categoria | Coef. Masculino | Coef. Feminino | model_type |
|-----------------|-----------------|----------------|------------|
| Pulmão | 0.3 | 0.6 | `linear` |
| Digestivo (estômago, intestinos, fígado, esôfago) | 0.8 | 0.8 | `linear_digestive` |
| Outros (bexiga, rins, pâncreas, etc.) | 0.2 | 0.2 | `linear_other` |

### 3.2 Modelo Dependente da Idade e Tempo (Mama)

O sistema suporta duas formulações para o câncer de mama no BEIR V:

#### A. Modelo Etário Discreto (`breast_age_dependent`)
$$ ERR = C(e) \cdot 2.0 \cdot D $$

*   $C(e)$ varia conforme faixas etárias definidas no JSON (`age_brackets`).

#### B. Modelo Temporal Contínuo de Alta Precisão (`breast_incidence_temporal`)
$$ ERR = \exp\left( \text{constante} + f(e) + g(t) \right) \cdot D $$

Onde a atenuação temporal $g(t)$ é contínua e bifurcada no limiar crítico $t_{\text{threshold}} = 15$ anos:
$$
g(t) =
\begin{cases}
\text{coef\_log\_t} \cdot \ln\left(\frac{t}{t_{\text{ref}}}\right) + \text{coef\_log\_t\_early} \cdot \ln\left(\frac{t}{t_{\text{ref\_early}}}\right) & \text{se } t < 15 \text{ anos} \\
\text{coef\_log\_t} \cdot \ln\left(\frac{t}{t_{\text{ref}}}\right) & \text{se } t \ge 15 \text{ anos}
\end{cases}
$$

*   **Continuidade Matemática em $t = 15$ anos**: Como $t_{\text{ref\_early}} = 15.0$, no limite $t \to 15^-$, o termo $\ln(15.0 / 15.0) = 0$. Isso garante a transição analítica perfeita (sem saltos de descontinuidade), com precisão relativa mantida em $\le 10^{-12}$.

**Faixas Etárias Configuradas (Modelo Discreto):**
| Idade Máxima | Coeficiente |
|--------------|-------------|
| 15 anos | 1.2 |
| 25 anos | 1.1 |
| 35 anos | 0.6 |
| 45 anos | 0.3 |
| > 45 anos | 0.1 (default) |

### 3.3 Modelo Dependente da Idade (Tireoide)

$$ ERR = C(e) \cdot D $$

*   model_type: `thyroid_age_dependent`
*   Modelo de "Threshold": Se $e < 18$, usa-se um coeficiente alto; senão, baixo.

**Configuração:**
| Parâmetro | Valor |
|-----------|-------|
| `threshold_age` | 18 |
| `coef_young` | 7.5 |
| `coef_adult` | 0.5 |

### 3.4 Leucemia (Regime de Alta Dose)

Modelo LQ puro com modificadores temporais discretos (Tabelas do BEIR V):

$$ ERR = (\alpha_2 \cdot D + \alpha_3 \cdot D^2) \cdot \exp(\beta_{\text{tempo}}) $$

*   model_type: `leukemia_lq`
*   Os parâmetros $\alpha_2$ (0.243) e $\alpha_3$ (0.271) são configuráveis no JSON.
*   Os fatores temporais ($\beta_{\text{tempo}}$) são selecionados via `time_windows`.

**Time Windows Configurados:**
| Faixa Idade Exp. | Anos Desde Exp. | Beta |
|------------------|-----------------|------|
| ≤ 20 | qualquer | 4.885 |
| > 20 | ≤ 25 | 2.367 |
| > 20 | ≤ 30 | 1.638 |

---

## 4. Lista de Órgãos Suportados

O sistema suporta **22 órgãos** configurados no JSON:

| # | Órgão HotSpot | Equivalência BEIR VII | Modelo BEIR V |
|---|---------------|----------------------|---------------|
| 1 | `red_marrow` | leukemia | leukemia_lq |
| 2 | `lung` | lung | linear |
| 3 | `breast` | breast | breast_age_dependent |
| 4 | `thyroid` | thyroid | thyroid_age_dependent |
| 5 | `stomach_wall` | stomach | linear_digestive |
| 6 | `lli_wall` | colon | linear_digestive |
| 7 | `uli_wall` | colon | linear_digestive |
| 8 | `si_wall` | colon | linear_digestive |
| 9 | `liver` | liver | linear_digestive |
| 10 | `esophagus` | other_solid | linear_digestive |
| 11 | `bladder_wall` | bladder | linear_other |
| 12 | `ovaries` | ovary | linear_other |
| 13 | `uterus` | uterus | linear_other |
| 14 | `testes` | prostate | linear_other |
| 15 | `kidneys` | other_solid | linear_other |
| 16 | `pancreas` | other_solid | linear_other |
| 17 | `spleen` | other_solid | linear_other |
| 18 | `skin` | other_solid | linear_other |
| 19 | `muscle` | other_solid | linear_other |
| 20 | `adrenals` | other_solid | linear_other |
| 21 | `brain` | other_solid | linear_other |
| 22 | `surface_bone` | other_solid | linear_other |
| 23 | `thymus` | other_solid | linear_other |

---

## 5. Rastreabilidade Matemática no Log

Devido à natureza dinâmica do algoritmo, o arquivo `4_execution_log_...log` exibe a fórmula simbólica exata e os coeficientes usados para **cada célula**, permitindo auditoria "Caixa Branca":

```json
"Computed": {
    "Model": "BEIR_V",
    "Equation": "ERR = 7.5 * dose_Sv",
    "Params": { "coef_young": 7.5, "threshold_age": 18 }
}
```

### Auditoria Independente

O módulo `AuditorConformidadeBeir` realiza recálculos sombra para verificar conformidade:
1. Carrega os parâmetros de referência do JSON
2. Lê o log de execução linha a linha
3. Recalcula cada valor usando os mesmos inputs
4. Compara com o resultado do sistema
5. Gera relatório de discrepâncias (se houver)
