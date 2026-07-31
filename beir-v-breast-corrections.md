# Plano de Correção e Blindagem de Confiabilidade: Modelo BEIR V de Mama e Pipeline Dose2Risk

## 📌 Visão Geral

Este plano estabelece os 7 ajustes obrigatórios para eliminar falhas de confiabilidade, rastreabilidade e integridade no cálculo e auditoria do modelo de incidência temporal de câncer de mama (`breast_incidence_temporal`) no Dose2Risk.

---

## 🏛️ Diagnóstico e Objetivos

| ID | Item de Falha | Impacto no Sistema | Ação Corretiva Planejada |
| :--- | :--- | :--- | :--- |
| **P1** | **Metadados Incorretos no CSV** | CSV grava `model_type` e `latency` do BEIR VII (ex: `solid`, `5`), e omite `endpoint_type`. | Propagar metadados reais do modelo executado e incluir a coluna `endpoint_type` obrigatoriamente no CSV. |
| **P2** | **Tratamento Incorreto do Sexo Masculino** | Dependência indevida do `beta` do BEIR VII para filtrar homens e erro `TypeError` se `err` for `None`. | Desacoplar o BEIR V do BEIR VII. Registrar `"N/A"`, `applicable=False` e justificativa metodológica nos metadados e relatórios. |
| **P3** | **Default em `source_dose_field`** | Assinatura com `source_dose_field="breast"` aceita chamadas omissas que registram falsamente dose de mama. | Remover o valor padrão. Tornar `source_dose_field` um argumento posicional/nomeado estritamente obrigatório. |
| **P4** | **Desconexão do Agregador** | `risk_aggregator.py` não é chamado no pipeline principal; aceita itens sem `endpoint_type` e soma órgãos heterogêneos/duplicados. | Integrar `aggregate_results` ao loop final do pipeline. Exigir `endpoint_type` e bloquear duplicidade/mistura indevida. |
| **P5** | **Permissividade do Schema JSON** | `validator.py` sem `additionalProperties: false`, aceita `model_type` inválido (ex: `breast_incidence_temporall`) e não executa `SCENARIO_INPUT_SCHEMA`. | Endurecer schema JSON, exigir enum estrito de `model_type`, rejeitar propriedades adicionais e executar `SCENARIO_INPUT_SCHEMA` no pipeline. |
| **P6** | **Rigor e Precisão da Auditoria Sombra** | `auditor.py` com fallbacks, sem validação semântica, sem verificação de `source_dose_field`, tolerância frouxa e log truncado (.4e). | Refatorar auditor para usar validação estrita sem fallbacks, alinhar retorno `None`, aplicar `rel_tol=1e-12` e logar `.16e`. |
| **P7** | **Suíte de Testes e Integração Incompleta** | Ausência de testes dedicados de ponta a ponta e de auditoria de precisão estrita. | Criar suíte completa de testes de unidade e integração end-to-end + checklist formal de aceitação. |

---

## 🛠️ Faseamento da Implementação

### Fase 1: Endurecimento do Schema e Validações (`validator.py` & `exceptions.py`)
1. Atualizar `BEIR_V_PARAMS_SCHEMA` em `validator.py`:
   - Adicionar `"additionalProperties": false` a todos os objetos de modelo.
   - Tornar `"endpoint_type"` um campo obrigatório no schema (`"enum": ["incidence", "mortality"]`).
   - Restringir `"model_type"` a um `enum` fechado: `["breast_incidence_temporal", "leukemia_lq", "thyroid_age_dependent", "linear", "linear_other"]`.
2. Garantir que `model_type` desconhecido lance `RiskParameterValidationError` em vez de cair silenciosamente em `else` com retorno 0.0.
3. Integrar a execução do `SCENARIO_INPUT_SCHEMA` no momento do carregamento da configuração.

### Fase 2: Rastreabilidade de Dose e Metadados do Pipeline (`risk_calculator.py` & `reporter.py`)
1. Remover o valor padrão de `source_dose_field` em `beir_v_risk`:
   ```python
   def beir_v_risk(self, dose_Sv: float, age_exp: float, age_att: float, sex: str, beir_v_config: dict, source_dose_field: str) -> Tuple[Optional[float], str, Dict[str, Any]]:
   ```
2. Refatorar o loop de processamento em `risk_calculator.py`:
   - Desacoplar a decisão do BEIR V de qualquer chave do BEIR VII (`beta == "N/A"`).
   - Se `err_val is None` e `extras.get("applicable") is False`:
     - Armazenar o valor numérico como `"N/A"` no dicionário final.
     - Formatar a string da equação e do relatório com `"Modelo não aplicável ao sexo masculino (BEIR V Breast Incidence)"`.
   - Propagar `model_type`, `latency`, `minimum_attained_age` e `endpoint_type` do dicionário `extras` gerado pelo modelo selecionado, substituindo qualquer sobreposição legada do BEIR VII.
3. Atualizar `reporter.py` para incluir a coluna `endpoint_type` na exportação final de relatórios e CSVs.

### Fase 3: Conexão e Fortalecimento do Agregador (`risk_aggregator.py`)
1. Exigir que cada item passado a `aggregate_results` contenha a chave `"endpoint_type"`. Se ausente, lançar `RiskParameterValidationError`.
2. Implementar trava contra duplicidade de órgãos: se houver mais de um resultado aplicável para a mesma combinação de `(target_tissue, endpoint_type)`, lançar `ValueError`.
3. Conectar a chamada de `aggregate_results` ao final do processamento por paciente/linha em `risk_calculator.py` e `pipeline.py`.

### Fase 4: Rigor Numérico na Auditoria Sombra (`auditor.py`)
1. Refatorar `_recalculo_sombra_v` em `auditor.py`:
   - Remover todos os fallbacks com `.get(param, default)`. Se um parâmetro exigido não existir no JSON, registrar erro de auditoria.
   - Verificar explicitamente se `source_dose_field == "breast"` para o modelo de mama.
   - Retornar `(None, trace)` para sexo masculino quando `model_type == "breast_incidence_temporal"`, acompanhando o comportamento da calculadora.
2. Ajustar a tolerância de comparação para `rel_tol=1e-12` e `abs_tol=1e-15`.
3. Ajustar os logs de rastreabilidade para gravar `Result_ERR` com notação científica de 16 casas decimais (`.16e`).

### Fase 5: Suíte de Testes Unitários e de Integração
1. `tests/unit/test_beir_v_breast_precision.py`:
   - Teste dos 11 pontos com `rel_tol=1e-12`.
   - Teste de continuidade em $t=15$.
   - Teste de não aplicabilidade masculina (retorno `None`, `applicable=False`).
2. `tests/unit/test_validator_strict.py`:
   - Teste de rejeição de erros de digitação em `model_type`.
   - Teste de rejeição de propriedades adicionais.
   - Execução completa do `SCENARIO_INPUT_SCHEMA`.
3. `tests/unit/test_risk_aggregator_pipeline.py`:
   - Bloqueio de endpoints heterogêneos.
   - Bloqueio de órgãos duplicados.
   - Rejeição de itens sem `endpoint_type`.
4. `tests/unit/test_auditor_precision.py`:
   - Auditoria sombra com tolerância 1e-12 e log com 16 casas decimais.
5. `tests/integration/test_pipeline_breast_end2end.py`:
   - Processamento completo de arquivo CSV de entrada até o CSV de saída, validando colunas `endpoint_type`, `model_type`, `latency` e valores de homens como `"N/A"`.

---

## 📋 Checklist Final de Aceitação (Pós-Implementação)

- [ ] **Checklist 1 (Metadados CSV)**: O CSV final gerado contém a coluna `endpoint_type` e registra `model_type="breast_incidence_temporal"` e `latency=10` para cálculos de mama BEIR V.
- [ ] **Checklist 2 (Sexo Masculino)**: Pacientes do sexo masculino expostos a doses na mama possuem valor `"N/A"`, `applicable=False` e justificativa metodológica nos relatórios sem dependência do BEIR VII ou erros `TypeError`.
- [ ] **Checklist 3 (Rastreabilidade de Dose)**: O parâmetro `source_dose_field` não possui valor padrão e chamadas omissas resultam em erro de assinatura.
- [ ] **Checklist 4 (Agregação de Risco)**: O `risk_aggregator.py` está integrado ao pipeline principal, exige `endpoint_type`, e bloqueia misturas de `incidence`/`mortality` ou duplicidades de órgãos.
- [ ] **Checklist 5 (Validação Estrita do Schema)**: O `validator.py` aplica `additionalProperties: false`, rejeita nomes inválidos de `model_type` e executa o `SCENARIO_INPUT_SCHEMA`.
- [ ] **Checklist 6 (Auditoria Sombra)**: O `auditor.py` valida rigorosamente sem fallbacks, utiliza tolerância `1e-12`/`1e-15` e grava a saída dos logs com 16 casas decimais.
- [ ] **Checklist 7 (Suíte de Testes)**: Todos os testes unitários e de integração de ponta a ponta passam com 100% de sucesso.
