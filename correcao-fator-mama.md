# Plano de Implementação — Correção do Fator do Modelo de Câncer de Mama no BEIR V

## 🎯 Objetivo
Corrigir a parametrização e implementação do modelo de Excesso de Risco Relativo (ERR) para Câncer de Mama no regime BEIR V (`breast_age_dependent`), ajustando o coeficiente da faixa etária $<15$ anos no arquivo de parâmetros JSON e removendo a multiplicação redundante por $2,0$ no motor de cálculo.

---

## 🔍 Contexto do Diagnóstico
1. **Incoerência Identificada**:
   - No arquivo `config/beir_hotspot_parameters.json`, a faixa etária $e < 15$ estava parametrizada com coeficiente `1.2` (metade do valor de referência BEIR V Table 4-2 / EPA FGR-13, que é `2.4`).
   - No código `dose2risk/core/risk_calculator.py`, existia um fator de compensação global `× 2.0` no método `beir_v_risk`, acompanhado de um comentário justificativo matematicamente inconsistente (`"100 rad = 1 Gy"`).
   - O fator `× 2.0` corrigia acidentalmente a faixa $<15$ anos ($1.2 \times 2.0 = 2.4$), porém dobrava indevidamente os riscos para as demais faixas etárias ($15\text{--}44$ e $\ge 45$ anos).

2. **Ação Corretiva**:
   - Ajustar o coeficiente $e < 15$ no JSON para `2.4`.
   - Remover a multiplicação `* 2.0` do algoritmo no Python.
   - Atualizar testes unitários e documentação para refletir a relação linear direta $ERR = c_{\text{faixa}}(e) \cdot D$.

---

## 📂 Arquivos Afetados

| Arquivo | Alteração |
|---|---|
| `config/beir_hotspot_parameters.json` | Alterar o `coef` da faixa `max_age: 15` do órgão `breast` de `1.2` para `2.4`. |
| `dose2risk/core/risk_calculator.py` | Remover o fator `* 2.0` e a justificativa obsoleta na equação de `breast_age_dependent`. |
| `tests/unit/test_risk_calculator.py` | Atualizar as fixtures mock e asserções do `TestBeirVMama` conforme o novo coeficiente e fórmula. |
| `docs/` (revisão de tese/documentação) | Registrar a simplificação da Equação 2.11 para $ERR(D, e) = c_{\text{faixa}}(e) \cdot D$. |

---

## 📋 Detalhamento das Tarefas

### Fase 1: Atualização da Configuração (JSON)
- [x] Editar `config/beir_hotspot_parameters.json`:
  - Na seção `configurations.breast.beir_v.params.age_brackets`, alterar o coeficiente da faixa `max_age: 15` de `1.2` para `2.4`.
  - Manter as demais faixas inalteradas (`1.1`, `0.6`, `0.3`, e `default_coef: 0.1`).

### Fase 2: Ajuste no Motor Computacional (Python)
- [x] Editar `dose2risk/core/risk_calculator.py`:
  - No método `beir_v_risk` (bloco `elif model_type == 'breast_age_dependent':`):
    - Atualizar a equação simbólica: `eq_symbolic = f"ERR = {coef} * dose_Sv"`
    - Atualizar a fórmula de cálculo: `result = coef * D`
    - Atualizar a docstring/comentários inline explicando a alocação direta dos coeficientes BEIR V Table 4-2 / EPA FGR-13.

### Fase 3: Atualização e Execução da Suíte de Testes
- [x] Editar `tests/unit/test_risk_calculator.py`:
  - Atualizar a constante `CONFIG_MAMA`: alterar `coef` da faixa `max_age: 15` para `2.4`.
  - Atualizar os testes da classe `TestBeirVMama`:
    - `test_mama_feminino_jovem`: verificar se `esperado = 2.4 * dose`.
    - `test_mama_feminino_adulta`: verificar se `esperado = 0.1 * dose`.
- [x] Executar a suíte de testes completa via `pytest`.

### Fase 4: Validação de Regressão e Integridade
- [x] Executar os testes de integração e regressão para garantir que não haja quebras colaterais em outros órgãos ou relatórios.
- [x] Verificar a rastreabilidade nos logs de auditoria gerados.

---

## 🛡️ Critérios de Aceite
1. Para $e = 10$ anos (faixa $<15$), o cálculo de risco no BEIR V resulta em $ERR = 2,4 \cdot D$ sem multiplicadores empíricos.
2. Para faixas etárias adultas (ex: $e = 25$ ou $e = 35$), os coeficientes mantêm-se fiéis ao BEIR V / EPA FGR-13 sem serem dobrados.
3. Todos os testes unitários em `pytest` passam com $100\%$ de sucesso.
