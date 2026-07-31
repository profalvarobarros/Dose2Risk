# Plano de Implementação: Correções Finais do Modelo BEIR V e Integração do Sistema (`beir-v-final-fixes`)

## 📌 Visão Geral

Este plano detalha as seis correções necessárias para garantir a integridade dos dados, a precisão da auditoria sombra, a rastreabilidade completa no CSV de saída e a efetiva execução da agregação de riscos no sistema **Dose2Risk**.

### Correção Metodológica / Textual
A Tabela 4F-1 do BEIR V (1990) apresenta originalmente **11 pontos numéricos publicados**. O 12º ponto ($e=45, t=45$) refere-se a uma extrapolação baseada na equação e foi incorporado nos testes como validação de borda.

---

## 🎯 Critérios de Aceite e Sucesso

1. **Precisão Numérica do CSV**: O valor de `ERR` deve ser gravado como `float` com precisão total no DataFrame e no CSV, sem formatação abreviada (`.2e`). Arredondamento apenas para relatórios visuais.
2. **Log Rastreável para Auditoria**: O arquivo de log de execução deve armazenar `Dose_Sv` e `Result_ERR` como números `float` não truncados, viabilizando a auditoria sombra com `rel_tol=1e-12`.
3. **Robustez no Tratamento de Resultados Masculinos**: Resultados `None` (homens no modelo de mama) devem ser serializados como `null` no JSON de log e tratados preventivamente em `auditor.py` sem lançar `ValueError`.
4. **Metadados Completos no CSV**: O CSV de saída deve conter todas as colunas de metadados: `model_type`, `endpoint_type`, `latency`, `minimum_attained_age`, `dose_unit`, `dose_quantity`, `target_tissue`, `source_dose_field`, `applicable`, `non_applicability_reason`.
5. **Comprovação de Procedência da Dose**: `source_dose_field` deve ser um parâmetro obrigatório sem valor padrão na função `beir_v_risk`.
6. **Agregação Ativa de Riscos**: A função `aggregate_results` de `risk_aggregator.py` deve ser integrada ao pipeline principal (`pipeline.py` / `risk_calculator.py`), bloqueando a mistura de incidência e mortalidade e tratando duplicidades.

---

## 🛠️ Detalhamento das Tarefas

### Tarefa 1: Preservação de Precisão Numérica no CSV de Saída
- **Objetivo**: Evitar truncamento numérico do `ERR` no arquivo de resultados.
- **Arquivo Alvo**: `dose2risk/core/risk_calculator.py`
- **Ação**:
  - Na linha 759 (e correlatas), substituir a formatação `f"{err_val:.2e}"` pela inclusão direta do valor numérico `float` no dicionário de resultados/DataFrame.
- **INPUT**: Resultado numérico do cálculo (`float`).
- **OUTPUT**: Colunas de `ERR` no DataFrame contendo valores numéricos completos.
- **VERIFY**: Verificar via `pandas` se os valores em `df['ERR_...']` mantêm tipo `float64` e mantêm casas decimais completas ao salvar em CSV.

---

### Tarefa 2: Ajuste no Log de Execução para Tolerância do Auditor Sombra ($10^{-12}$)
- **Objetivo**: Permitir que a auditoria sombra valide o cálculo sem erros provocados por arredondamento no log.
- **Arquivo Alvo**: `dose2risk/core/risk_calculator.py`
- **Ação**:
  - No registro de log de execução (ex: `CALC_LOG`), gravar `"Dose_Sv": dose_Sv` e `"Result_ERR": err_val` diretamente como tipo `float` não formatado em string.
- **INPUT**: Dicionário de log contendo dados do cálculo.
- **OUTPUT**: JSON de log contendo numéricos flutuantes nativos.
- **VERIFY**: Executar `auditor.py` com `rel_tol=1e-12` e validar ausência de divergências sintéticas decorrentes da leitura de log.

---

### Tarefa 3: Tratamento de Resultados Nulos/Masculinos no Log e Auditor Sombra
- **Objetivo**: Impedir que `auditor.py` lance `ValueError: float("None")`.
- **Arquivos Alvos**: `dose2risk/core/risk_calculator.py` e `dose2risk/core/auditor.py`
- **Ação**:
  - Em `risk_calculator.py`, garantir que se o resultado for `None`, o valor no dicionário de log seja `None` (que serializa como `null` em JSON).
  - Em `auditor.py` (linha 148 e adjacentes), implementar verificação prévia: se o valor lido do log for `None`, `null` ou `"None"`, definir o valor numérico como `None` e verificar a flag `applicable == False` sem tentar converter para `float`.
- **INPUT**: Registro de log para indivíduo masculino.
- **OUTPUT**: Auditoria concluída com sucesso e metadado `applicable=False` confirmado.
- **VERIFY**: Teste unitário em `test_auditor.py` simulando entrada masculina no log.

---

### Tarefa 4: Exportação Completa de Metadados no CSV
- **Objetivo**: Assegurar que o CSV reflita todos os metadados de rastreabilidade do cálculo.
- **Arquivos Alvos**: `dose2risk/core/risk_calculator.py` e `dose2risk/core/reporter.py`
- **Ação**:
  - Expandir a lista de colunas no DataFrame de saída para incluir:
    - `dose_unit`
    - `dose_quantity`
    - `target_tissue`
    - `source_dose_field`
    - `applicable`
    - `non_applicability_reason`
- **INPUT**: Dicionário de metadados retornado por `beir_v_risk`.
- **OUTPUT**: CSV final com todas as colunas de metadados preenchidas.
- **VERIFY**: Inspecionar o cabeçalho e as linhas do CSV gerado em `test_pipeline.py`.

---

### Tarefa 5: Tornar `source_dose_field` Parâmetro Obrigatório
- **Objetivo**: Garantir que a procedência da dose no órgão seja sempre declarada explicitamente.
- **Arquivo Alvo**: `dose2risk/core/risk_calculator.py`
- **Ação**:
  - Remover a atribuição padrão `source_dose_field="breast"` na assinatura do método `beir_v_risk`.
  - Atualizar todas as chamadas internas para passar explicitamente o nome da coluna de dose do órgão.
- **INPUT**: Chamada à função `beir_v_risk`.
- **OUTPUT**: Assinatura `def beir_v_risk(self, dose_Sv: float, age_exp: float, age_att: float, sex: str, beir_v_config: dict, source_dose_field: str)`.
- **VERIFY**: Tentar chamar `beir_v_risk` sem `source_dose_field` deve resultar em `TypeError` por argumento faltante.

---

### Tarefa 6: Conectar `aggregate_results` ao Pipeline Principal
- **Objetivo**: Efetivar os bloqueios de agregação heterogênea (incidência vs mortalidade) e tratamento de duplicidade de tecidos.
- **Arquivos Alvos**: `dose2risk/core/pipeline.py` e `dose2risk/core/risk_calculator.py`
- **Ação**:
  - Importar `aggregate_results` de `dose2risk.core.risk_aggregator`.
  - Executar a agregação nos resultados intermediários antes da geração do relatório final em CSV/JSON.
- **INPUT**: Dicionário/Lista de resultados brutos por órgão.
- **OUTPUT**: Lista de resultados agregados e validados contra incompatibilidade de endpoints.
- **VERIFY**: Teste de integração enviando conjuntamente incidência e mortalidade para confirmar bloqueio.

---

## 📑 FASE X: Checklist de Verificação Final

- [ ] `ERR` no CSV gravado como `float` nativo.
- [ ] Valoração do log com `Dose_Sv` e `Result_ERR` em precisão total.
- [ ] Leitura de `None`/`null` no auditor sem `ValueError`.
- [ ] Presença de todas as 10 colunas de metadados no CSV.
- [ ] Argumento `source_dose_field` estritamente obrigatório em `beir_v_risk`.
- [ ] Chamada e atuação de `aggregate_results` no pipeline.
- [ ] Execução com sucesso de `python -m pytest tests/unit tests/integration`.
