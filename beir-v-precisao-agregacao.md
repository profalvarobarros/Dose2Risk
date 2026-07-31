# Plano de Implementação: Ajustes de Precisão, Rastreabilidade e Agregação do BEIR V

## 📌 Visão Geral

Este plano estabelece os quatro ajustes finais necessários para concluir a implementação do modelo temporal de incidência de câncer de mama (**BEIR V**) e a infraestrutura de auditoria e agregação do **Dose2Risk**:

1. **Ajuste de Precisão Numérica nos Testes Unitários (`1e-12`)**: Substituição dos valores esperados de 6 casas decimais pelos valores de precisão completa de 64 bits (`float64`) no `test_risk_calculator.py`, aplicando `rel_tol=1e-12` e `abs_tol=1e-15` e separando os 11 pontos publicados na Tabela 4F-1 do 12º ponto extrapolado ($e=45, t=45$).
2. **Formatação Segura no Relatório do Auditor (`auditor.py`)**: Eliminação da formatação estrita `:.4e` em `reg['valor_sistema']` na geração do relatório Markdown, garantindo suporte seguro para `None`, `NaN` e `"N/A"` para sujeitos masculinos e exibição de alta precisão sem truncamento.
3. **Acesso Estrito a Parâmetros no Auditor Sombra (`auditor.py`)**: Remoção de falbacks com `.get(..., default)` silenciosos na extração de parâmetros do BEIR V no recálculo sombra, adicionando as mesmas validações de finitude, tipo numérico e continuidade operacional.
4. **Isolamento de Metadados por Cenário e Agregação (`risk_calculator.py`)**: Atribuição individual de metadados por cenário (`model_type_<cenario>`, `endpoint_type_<cenario>`, `applicable_<cenario>`) para evitar contaminação cruzada na avaliação de homogeneidade da agregação, e armazenamento/encaminhamento do retorno de `aggregate_results`.

---

## 📐 Detalhamento dos Componentes

### 1. Valores Teóricos Exatos da Tabela 4F-1 (BEIR V - Mama)

O modelo temporal de incidência de mama ($D = 0.1\text{ Sv}$) segue a equação:
$$\text{ERR}(D, e, t) = D \cdot \exp(BZ)$$
$$BZ = \text{constant} + \text{coef\_young} \cdot \mathbb{I}(e < 15) + \text{coef\_old} \cdot \mathbb{I}(e \ge 45) + \text{coef\_log\_t} \cdot \ln(t / 20) + \text{coef\_log\_t\_early} \cdot \ln(t / 15) \cdot \mathbb{I}(t < 15)$$

Com os coeficientes padrão do BEIR V:
- `constant` = $-0.7303$
- `coef_young` = $0.5401$
- `coef_old` = $-1.0267$
- `coef_log_t` = $-1.6441$
- `coef_log_t_early` = $1.0270$
- `t_ref` = $20.0$, `t_ref_early` = $15.0$, `t_threshold_early` = $15.0$

#### 11 Pontos Publicados na Tabela 4F-1 ($D = 0.1\text{ Sv}$):
- $(e=10, t=15) \implies 0.5192552697858605$
- $(e=10, t=25) \implies 0.2700293674694498$
- $(e=10, t=35) \implies 0.17553744654923485$
- $(e=10, t=45) \implies 0.12724803923447937$
- $(e=25, t=15) \implies 0.11702521743781295$
- $(e=25, t=25) \implies 0.060858189689408544$
- $(e=25, t=35) \implies 0.039561021481518174$
- $(e=25, t=45) \implies 0.02867852378905333$
- $(e=45, t=15) \implies 0.04757876100585642$
- $(e=45, t=25) \implies 0.024742598375836855$
- $(e=45, t=35) \implies 0.016084478330761234$

#### 12º Ponto Extrapolado:
- $(e=45, t=45) \implies 0.01165961622359527$

---

## 🎯 Tarefas de Implementação

### Tarefa 1: Refatoração da Suíte de Testes Numéricos (`tests/unit/test_risk_calculator.py`)
- Atualizar o teste parametrizado `test_beir_v_table_4f1_precision` com a tabela dos 11 pontos exatos em `float64`.
- Separar o 12º ponto ($e=45, t=45$) em um método isolado `test_beir_v_table_4f1_extrapolation_e45_t45`.
- Aplicar asserções estritas:
  ```python
  assert math.isclose(
      err,
      esperado_exato,
      rel_tol=1e-12,
      abs_tol=1e-15
  )
  ```
- Atualizar o teste do caso $D = 1.0\text{ Sv}$ ($e=10, t=15$) para usar o valor exato $5.192552697858605$.
- Atualizar o teste do início da validade ($e=15, a=25, t=10$) para usar $0.058378128038933095$ com `rel_tol=1e-12`.

---

### Tarefa 2: Robustez no Relatório de Auditoria e Acesso Estrito (`dose2risk/core/auditor.py`)
- **Tratamento de `None`/`NaN` no Relatório Markdown**:
  - Na linha ~452 (`_gerar_relatorio_markdown`), criar uma função formatadora que trata `None`, `"N/A"`, `NaN` retornando `"N/A"`, e para floats retorna a representação `str(val)` completa sem o modificador `:.4e`.
- **Acesso Estrito a Parâmetros no Recálculo Sombra (`_recalculo_sombra_v`)**:
  - Substituir todas as ocorrências de `params_v.get("latency", 10)` por `params_v["latency"]`, `params_v["constant"]`, etc.
  - Se algum parâmetro estiver ausente no arquivo de configuração do modelo `breast_incidence_temporal`, o auditor deve registrar uma falha explícita no log em vez de utilizar valores assumidos silenciosamente.
- **Validações Pré-Cálculo Sombra**:
  - Replicar a verificação de finitude, tipo numérico (não-booleano) e verificação de continuidade ($t_{\text{ref\_early}} == t_{\text{threshold\_early}}$) antes de executar a fórmula no auditor sombra.

---

### Tarefa 3: Isolamento de Metadados por Cenário e Agregação (`dose2risk/core/risk_calculator.py`)
- **Armazenamento de Metadados por Cenário no Dicionário `res_row`**:
  - Em vez de definir colunas globais genéricas como `endpoint_type`, `applicable` e `model_type` por linha, armazenar os atributos com sufixos por cenário:
    - `model_type_{cenario}`
    - `endpoint_type_{cenario}`
    - `applicable_{cenario}`
    - `non_applicability_reason_{cenario}`
- **Avaliação de Agregação por Cenário**:
  - Atualizar o loop de agregação para construir a lista `scenario_eval_list` acessando as chaves específicas do cenário atual (`endpoint_type_{cen}`, `applicable_{cen}`).
  - Capturar o retorno de `aggregate_results(scenario_eval_list)` (o risco acumulado/CRI) e armazená-lo nos resultados computados da simulação (`res_row[f'aggregated_CRI_{cen}']`).

---

## 🧪 Plano de Verificação

1. **Execução de Testes Unitários de Alta Precisão**:
   - Rodar `python -m pytest tests/unit/test_risk_calculator.py -v` e validar que todos os 11 pontos e a extrapolação passam com `rel_tol=1e-12`.
2. **Teste do Auditor com Sujeitos Masculinos e Femininos**:
   - Executar o teste do auditor para garantir que a geração de relatórios Markdown funciona sem exceções (`TypeError`) em saídas contendo `None`.
3. **Validação do Bloqueio por Falta de Parâmetros**:
   - Testar o recálculo sombra com configurações incompletas para confirmar a falha explícita em vez de uso de valores padrão silenciosos.
4. **Verificação de Agregação Heterogênea por Cenário**:
   - Verificar que cenários distintos na mesma linha mantêm seus metadados de aplicabilidade e tipo de endpoint isolados.
