# Plano de Implementação: Restauração da Estrutura Padrão do CSV de Riscos Calculados

## Contexto e Objetivo
A alteração recente expandiu o arquivo CSV final `3_calculated_risks_ERR...csv` adicionando colunas adicionais de metadados (`model_type`, `endpoint_type`, `applicable`, `latency`, `minimum_attained_age`, `non_applicability_reason` e `aggregated_CRI_...`).

Conforme orientação do usuário e alinhamento com a estruturaLegada de referência (`data/examples/OutputDose2RiskExamples/3_calculated_risks_ERR_ee10_ea70_20260416133800.csv`), o arquivo `3_calculated_risks_ERR...csv` **deve manter estritamente a estrutura padrão original**:
1. **Colunas Base**: `row_id`, `sex`, `age_at_exposure`, `attained_age`, `hotspot_organ`, `beir_VII_organ_equivalence`.
2. **Colunas por Cenário**: Para cada cenário de dose (ex: `A_0.03`), conter exatamente:
   - `dose_Sv_{cenario}`
   - `model_{cenario}`
   - `ERR_{cenario}` (ou metrica correspondente como `EAR_{cenario}`)

Todas as informações estendidas de metadados (`model_type`, `endpoint_type`, `applicable`, `latency`, `minimum_attained_age`, `non_applicability_reason` e o cálculo de `aggregated_CRI`) continuarão sendo processadas internamente, mas serão registradas **exclusivamente no arquivo de log de execução** (`4_execution_log...log`) e nos relatórios de auditoria, preservando a retrocompatibilidade do CSV.

---

## Escopo das Modificações

### 1. `dose2risk/core/risk_calculator.py`
* **Ajuste no vetor de colunas (`cols`) do CSV final**:
  - Remover a inclusão de metadados extras (`model_type`, `endpoint_type`, `latency`, `minimum_attained_age`, `dose_unit`, `dose_quantity`, `target_tissue`, `source_dose_field`, `applicable`, `non_applicability_reason`) nas colunas principais do DataFrame.
  - Manter apenas as colunas base de identificação: `row_id`, `sex`, `age_at_exposure`, `attained_age`, `hotspot_organ`, `beir_VII_organ_equivalence`.
  - No loop de cenários, manter apenas `dose_Sv_{cen}`, `model_{cen}` e `ERR_{cen}` (ou metrica selecionada), removendo as colunas dinâmicas extras por cenário como `aggregated_CRI_{cen}`, `model_type_{cen}`, etc., do arquivo CSV.

* **Preservação de Registros no Arquivo de Log (`4_execution_log...log`)**:
  - Garantir que a gravação no log de execução continue registrando todos os metadados do cálculo (modelo, parâmetros, aplicabilidade, razões de não-aplicabilidade e valor do CRI agregado por cenário/sexo).

---

### 2. Suíte de Testes

#### A. `tests/integration/test_pipeline.py`
* Atualizar as asserções de verificação do CSV exportado:
  - Validar que as colunas do CSV seguem o schema exato do exemplo original (`row_id;sex;age_at_exposure;attained_age;hotspot_organ;beir_VII_organ_equivalence;dose_Sv_...;model_...;ERR_...`).
  - Verificar que colunas de metadados como `aggregated_CRI_...` **não** estão presentes no CSV.
  - Verificar que o arquivo de log gerado em disco (`4_execution_log...log`) contém os registros completos dos metadados e do CRI.

#### B. `tests/unit/test_risk_calculator.py`
* Atualizar o teste `test_isolamento_metadados_entre_cenarios_e_ordem` para checar os metadados diretamente nas estruturas internas / logs e no arquivo CSV com o cabeçalho original.

---

## Critérios de Aceite
1. O arquivo `3_calculated_risks_ERR...csv` gerado possui exatamente o mesmo cabeçalho e formato de colunas do arquivo de exemplo `3_calculated_risks_ERR_ee10_ea70_20260416133800.csv`.
2. As informações estendidas de auditoria e o valor do CRI aparecem corretamente no log de execução `4_execution_log...log`.
3. Todos os 269+ testes de unidade e integração passam com 100% de sucesso via `pytest`.
