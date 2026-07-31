# Plano de Implementação: Agregação do CRI e Auditoria Sombra (Dose2Risk)

## 🤖 Visão Geral

Este documento apresenta o planejamento detalhado para a correção das pendências de agregação do CRI, isolamento de metadados por cenário, preservação de colunas no exportador CSV e reordenação das validações no Auditor Sombra no sistema **Dose2Risk**.

---

## 1. Diagnóstico do Comportamento Atual

### 1.1 Isolamento de Metadados entre Cenários (`dose2risk/core/risk_calculator.py`)
- **Problema:** A variável `row_extra_params` é inicializada uma única vez no início do processamento da linha do indivíduo (antes da iteração `for cen in scenarios:`).
- **Impacto:** Quando um cenário anterior (ex: BEIR V) insere metadados em `row_extra_params` (como `model_type`, `endpoint_type`, `latency`, `minimum_attained_age`, `applicable`), o cenário posterior (ex: BEIR VII) herda indevidamente esses metadados, distorcendo as colunas `model_type_{cenario}`, `endpoint_type_{cenario}` e `applicable_{cenario}`. O resultado do cálculo e dos metadados passa a depender da ordem em que os cenários aparecem no arquivo de entrada.

### 1.2 Agregação do CRI por Cenário e Sexo (`dose2risk/core/risk_calculator.py` & `risk_aggregator.py`)
- **Problema:** O loop de agregação do CRI compõe a lista `scenario_eval_list` agrupando indistintamente todas as linhas acumuladas em `final_rows` (que contêm tanto registros masculinos quanto femininos) para cada cenário.
- **Impacto:**
  1. Registros de tecidos comuns a ambos os sexos (ex: `lung` masculino e `lung` feminino) são inseridos no mesmo grupo de agregação, acionando incorretamente a trava de duplicidade de tecidos do `aggregate_results` e retornando `None` para o CRI.
  2. Resultados masculinos não aplicáveis (ex: modelo temporal de mama) entram na lista geral de avaliação do cenário.
  3. Não há separação rigorosa do CRI por combinação de `(scenario, sex)`.

### 1.3 Preservação do CRI e Metadados no CSV (`dose2risk/core/risk_calculator.py`)
- **Problema:** As colunas dinâmicas calculadas por cenário — tais como `aggregated_CRI_{cenario}`, `model_type_{cenario}`, `endpoint_type_{cenario}`, `applicable_{cenario}`, `latency_{cenario}`, `minimum_attained_age_{cenario}` e `non_applicability_reason_{cenario}` — não eram adicionadas à lista `cols`.
- **Impacto:** Durante a etapa de seleção final do DataFrame `df_final = df_final[[c for c in cols if c in df_final.columns]]`, todas essas colunas dinâmicas eram descartadas, não ficando registradas no arquivo CSV de saída.

### 1.4 Ordem de Validação no Auditor Sombra (`dose2risk/core/auditor.py`)
- **Problema:** No método `_recalculo_sombra_v`, especificamente na ramificação `breast_incidence_temporal`, a verificação de sexo (`if sexo == 'male': return None, trace`) é executada antes da validação da integridade da configuração.
- **Impacto:** Se um arquivo de parâmetros contiver uma configuração corrompida ou incompleta (ex: parâmetro ausente, tipo booleano ou `NaN`), a requisição para um indivíduo do sexo masculino retorna `None` silenciosamente sem acusar o erro de configuração. Isso gera assimetria com a Calculadora, que valida os 12 parâmetros obrigatoriamente antes da checagem de sexo.

---

## 2. Lista de Arquivos Afetados

| Arquivo | Função / Método | Tipo de Modificação |
| :--- | :--- | :--- |
| `dose2risk/core/risk_calculator.py` | `CalculadoraRisco.calculate()` | Lógica de Isolamento, Agregação e Exportação CSV |
| `dose2risk/core/auditor.py` | `AuditorConformidadeBeir._recalculo_sombra_v()` | Reordenação de Validações Semânticas |
| `tests/unit/test_risk_calculator.py` | `TestBeirVMamaTemporal`, Novos Testes | Novas suítes unitárias e ajustes de cobertura |
| `tests/unit/test_auditor.py` | `TestAuditor` | Novos testes de paridade e ordem de validação |
| `tests/integration/test_pipeline.py` | `TestRiskIntegration` | Testes de integração fim-a-fim para CSV e CRI |

---

## 3. Alterações Propostas por Arquivo e Função

### 3.1 Arquivo `dose2risk/core/risk_calculator.py`

#### Método `calculate()`:

1. **Isolamento de Metadados por Cenário:**
   - Reinicializar `scenario_extra_params` no início de CADA iteração de `for cen in scenarios:`.
   - Garantir que `scenario_extra_params` seja um novo dicionário por cenário e que nenhum metadado persista entre a iteração do cenário $N$ e o cenário $N+1$.

2. **Agregação Isolada pela Chave Composta `(scenario, sex)`:**
   - Substituir a iteração global de agregação por um agrupamento duplo:
     ```python
     for cen in scenarios:
         for sex_code in ['M', 'F']:
             sex_name = 'male' if sex_code == 'M' else 'female'
             linhas_do_sexo = [r for r in final_rows if r['sex'] == sex_name]
             
             lista_avaliacao = []
             for r in linhas_do_sexo:
                 is_app = r.get(f"applicable_{cen}", True)
                 val_err = r.get(f"ERR_{cen}")
                 
                 # Incluir apenas resultados aplicáveis com valor numérico válido
                 if is_app is True and isinstance(val_err, (int, float)) and not math.isnan(val_err):
                     lista_avaliacao.append({
                         "endpoint_type": r.get(f"endpoint_type_{cen}", "incidence"),
                         "value": val_err,
                         "applicable": True,
                         "target_tissue": r.get("target_tissue") or r.get("hotspot_organ")
                     })
             
             cri_calculado = aggregate_results(lista_avaliacao) if lista_avaliacao else 0.0
             for r in linhas_do_sexo:
                 r[f"aggregated_CRI_{cen}"] = cri_calculado
     ```

3. **Preservação Explicitada das Colunas no CSV Final:**
   - Atualizar a montagem da lista `cols` no loop de cenários:
     ```python
     for cen in scenarios:
         if cen in scenarios_to_suppress:
             continue
         cols.append(f"dose_Sv_{cen}")
         cols.append(f"model_{cen}")
         if 'ERR' in selected_models:
             cols.append(f"ERR_{cen}")
         
         # Inclusão explícita dos campos dinâmicos e CRI por cenário
         cols.append(f"aggregated_CRI_{cen}")
         cols.append(f"model_type_{cen}")
         cols.append(f"endpoint_type_{cen}")
         cols.append(f"applicable_{cen}")
         cols.append(f"latency_{cen}")
         cols.append(f"minimum_attained_age_{cen}")
         cols.append(f"non_applicability_reason_{cen}")
     ```

---

### 3.2 Arquivo `dose2risk/core/auditor.py`

#### Método `_recalculo_sombra_v()`:

1. **Reordenação do Fluxo em `breast_incidence_temporal`:**
   - Reestruturar o bloco `elif tipo_modelo == 'breast_incidence_temporal':`:
     1. **Passo 1 (Leitura dos 12 Parâmetros):** Tentar extrair `latency`, `minimum_attained_age`, `constant`, `coef_young`, `threshold_young`, `coef_old`, `threshold_old`, `coef_log_t`, `t_ref`, `coef_log_t_early`, `t_ref_early`, `t_threshold_early`. Retornar `math.nan` se algum estiver ausente.
     2. **Passo 2 (Validação de Tipos):** Rejeitar tipos não numéricos ou booleanos (`isinstance(p_val, bool)`).
     3. **Passo 3 (Validação de Finitude):** Rejeitar valores `NaN` ou `Inf` (`math.isfinite(p_val)`).
     4. **Passo 4 (Validação Semântica):** Confirmar $latency > 0$, $minimum\_attained\_age > 0$, $t\_ref > 0$, $t\_ref\_early > 0$, $threshold\_young < threshold\_old$ e a regra de continuidade $t\_ref\_early == t\_threshold\_early$.
     5. **Passo 5 (Verificação de Aplicabilidade por Sexo):** Apenas DEPOIS que a configuração for 100% validada, verificar `if sexo == 'male': trace.append(...); return None, trace`.

---

## 4. Ordem de Implementação

```mermaid
graph TD
    A[Passo 1: Reordenar Validações no Auditor auditor.py] --> B[Passo 2: Isolar Metadados e Agregação por Sexo em risk_calculator.py]
    B --> C[Passo 3: Preservar Colunas Dinâmicas e CRI no CSV em risk_calculator.py]
    C --> D[Passo 4: Criar Suíte de Testes de Regressão]
    D --> E[Passo 5: Executar Validação Completa com Pytest]
```

---

## 5. Testes a Criar / Modificar

### 5.1 Arquivo `tests/unit/test_risk_calculator.py`
- `test_isolamento_metadados_entre_cenarios_e_ordem()`: Executa uma linha contendo um cenário BEIR V e um BEIR VII na ordem $(V, VII)$ e na ordem $(VII, V)$, verificando que a ordem não altera os metadados e que nenhum metadado vaza de um cenário para outro.
- `test_agregacao_cri_separada_por_sexo()`: Processa dados de homens e mulheres simultaneamente e valida que o valor de `aggregated_CRI_{cenario}` difere por sexo quando apropriado e é calculado sem mistura.
- `test_agregacao_cri_ignora_nao_aplicaveis()`: Garante que um resultado não aplicável (`applicable=False`) é desconsiderado na soma sem virar zero.
- `test_agregacao_cri_ausencia_falsos_duplicados()`: Confirma que o mesmo órgão em sexos diferentes não aciona o bloqueio de duplicidade.
- `test_continuidade_matematica_t15_tolerancias()`: Avalia o limite lateral das expressões de mama em $t=15$ com `rel_tol=1e-12` e `abs_tol=1e-15`.

### 5.2 Arquivo `tests/unit/test_auditor.py`
- `test_auditor_validacao_configuracao_antes_de_sexo_masculino()`: Submete uma configuração inválida para `breast_incidence_temporal` em sujeito masculino e confirma que o Auditor aponta falha de parâmetro antes da regra de sexo.
- `test_auditor_calculadora_equivalencia_validacao()`: Valida que a Calculadora e o Auditor rejeitam configurações inválidas de forma idêntica.

### 5.3 Arquivo `tests/integration/test_pipeline.py`
- `test_pipeline_exportacao_csv_metadados_e_cri()`: Executa o pipeline de cálculo, lê o CSV gerado do disco e valida a existência e preenchimento correto das colunas `aggregated_CRI_{cen}`, `model_type_{cen}`, `endpoint_type_{cen}`, `applicable_{cen}`.

---

## 6. Critérios de Aceite Verificáveis

1. **Isolamento de Metadados:** Cada cenário gera seus metadados de forma puramente independente, sem vazamento do BEIR V para o BEIR VII.
2. **Imutabilidade da Ordem:** A ordem dos cenários no CSV de entrada não altera os valores calculados ou metadados de saída.
3. **Agregação Isolada por Sexo:** O CRI é agrupado estritamente pela chave composta `(scenario, sex)`.
4. **Respeito a Não Aplicáveis:** Resultados não aplicáveis (`applicable=False`) são ignorados na agregação sem conversão em zero.
5. **Preservação de Endpoints:** Incidência e mortalidade nunca são combinados no mesmo CRI.
6. **Rejeição de Duplicatas Internas:** Múltiplas ocorrências do mesmo tecido dentro do mesmo grupo de sexo/cenário resultam em `None` no CRI.
7. **Saída CSV Completa:** As colunas `aggregated_CRI_{cen}`, `model_type_{cen}`, `endpoint_type_{cen}`, `applicable_{cen}` e demais metadados por cenário aparecem obrigatoriamente no CSV final.
8. **Validação Antecipada no Auditor:** O Auditor Sombra valida a integridade dos 12 parâmetros da configuração antes de verificar a aplicabilidade ao sexo masculino.
9. **Paridade de Validação:** Calculadora e Auditor aplicam rigorosamente as mesmas regras de validação.
10. **Continuidade $t=15$:** A continuidade matemática no ponto de transição $t=15$ é confirmada com `rel_tol=1e-12` e `abs_tol=1e-15`.
11. **Não Regressão Numérica:** Os 11 pontos da Tabela 4F-1 e o 12º ponto de extrapolação permanecem aprovados com tolerância `1e-12`.
12. **Aprovação Global:** Suíte completa de testes passa sem qualquer falha ou regressão.

---

## 7. Comandos para Executar os Testes

```powershell
# Execução dos testes unitários e de integração das correções
pytest tests/unit/test_risk_calculator.py tests/unit/test_auditor.py tests/unit/test_risk_aggregator.py tests/integration/test_pipeline.py

# Execução da suíte completa de testes
pytest tests/unit tests/integration
```

---

## 8. Riscos de Regressão Diretamente Relacionados

- **Adição de Novas Colunas no CSV:** Alterações na estrutura das colunas de saída podem impactar parsers legados que contam posições de colunas fixas.
  - *Mitigação:* Manter a ordem dos campos de identificação fixos no início do CSV e adicionar as novas colunas dinâmicas ordenadas por cenário no final.
- **Tratamento de Lista Vazia na Agregação:** Se para um sexo específico todos os tecidos forem `applicable=False`, a lista de avaliação fica vazia.
  - *Mitigação:* Tratar explicitamente o caso de lista vazia no agrupador para retornar `0.0` (ou valor neutro adequado).
- **Compatibilidade dos Testes do Auditor:** Testes anteriores do Auditor que forneciam JSONs simplificados sem os 12 parâmetros para sujeitos masculinos podem falhar ao antecipar a validação.
  - *Mitigação:* Atualizar as fixtures dos testes unitários do Auditor para fornecer estruturas parametrizadas completas e válidas.
