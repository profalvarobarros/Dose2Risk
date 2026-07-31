# Arquivos de Saída e Auditoria

O sistema Dose2Risk é determinístico na organização de seus outputs, garantindo que cada execução seja única, verificável e auditável.

O sistema implementa um **Mecanismo de Rastreabilidade Cruzada** de nível científico, baseado em:
1. **Integridade de Entrada:** Hash SHA-256 de todos os arquivos de input
2. **Rastreabilidade Granular:** Uso de `row_id` global para ligar CSV de resultado e Log de Auditoria
3. **Logs Estruturados:** Formato JSON estrito para ingestão por ferramentas de análise
4. **Relatórios de Validação:** HTML e Markdown para auditoria humana

---

## Estrutura de Pastas e Nomenclatura

Os resultados são salvos em: `data/outputs/<id_execucao>/` (via Web) ou no diretório especificado via CLI.

A nomenclatura dos arquivos segue o padrão:
`[Etapa]_[Descrição]_ee<IdadeExp>_ea<IdadeAtual>_<Timestamp>.<ext>`

Onde:
* **ee**: *Age at Exposure* (Idade na Exposição)
* **ea**: *Attained Age* (Idade Atingida/Atual)
* **Timestamp**: `YYYYMMDDHHMMSS`

**Estrutura típica de uma execução:**
```
data/outputs/<uuid>/
├── 1_hotspot_extract_ee30_ea40_20260120143000.csv
├── 2_hotspot_transpose_ee30_ea40_20260120143000.csv
├── 3_calculated_risks_ERR_ee30_ea40_20260120143000.csv
├── 4_execution_log_ee30_ea40_20260120143000.log
├── 5_validation_report_20260120143000.html
└── charts/
    ├── ERR_lung_male_30y.png
    ├── ERR_lung_female_30y.png
    └── ...
```

---

## Detalhamento dos Arquivos

### 1. `1_hotspot_extract_... .csv` (Etapa 1: Extração)
| Campo | Descrição |
|-------|-----------|
| **O que é** | Dado bruto extraído e "higienizado" do HotSpot |
| **Formato** | CSV separado por `;` |
| **Colunas** | `row_id`, metadados meteorológicos, colunas de dose por órgão |
| **Uso** | Auditoria primária dosimétrica |

### 2. `2_hotspot_transpose_... .csv` (Etapa 2: Transposição)
| Campo | Descrição |
|-------|-----------|
| **O que é** | Matriz de doses no formato Órgão x Cenário |
| **Estrutura** | `row_id`, `organ/...`, colunas de cenário (ex: `A_0.03`, `F_10.0`) |
| **Uso** | Verificação manual de doses agregadas por órgão |

### 3. `3_calculated_risks_ERR_... .csv` (Etapa 3: Cálculo de Risco)
Este é o arquivo principal de resultados em **formato legado padrão limpo**.

| Aspecto | Descrição |
|---------|-----------|
| **Conteúdo** | Cálculos de dose e risco relativo (ERR) |
| **Formato** | CSV separado por ponto e vírgula (`;`) |
| **Colunas Base** | `row_id`, `sex`, `age_at_exposure`, `attained_age`, `hotspot_organ`, `beir_VII_organ_equivalence` |
| **Colunas de Cenário** | Para cada cenário de dose (ex: `A_0.03`), inclui exatamente: `dose_Sv_{cen}`, `model_{cen}`, `ERR_{cen}` |
| **Isolamento de Metadados** | Metadados estendidos (`model_type`, `endpoint_type`, `applicable`, `latency`, `minimum_attained_age`, `non_applicability_reason`) e o valor de `aggregated_CRI` são omitidos deste CSV para manter a compatibilidade legada com ferramentas de visualização e scripts externos. |
| **Supressão** | Cenários com 100% dos dados filtrados por dose alta (> 4 Sv) podem ser omitidos se a trava de segurança estiver ativa. |

**Exemplo de Colunas:**
| row_id | sex | age_at_exposure | attained_age | hotspot_organ | beir_VII_organ_equivalence | dose_Sv_A_0.03 | model_A_0.03 | ERR_A_0.03 |
|--------|-----|-----------------|--------------|---------------|----------------------------|----------------|--------------|------------|
| 1 | male | 10 | 70 | adrenals | other_solid | 0.39 | BEIR_V | 0.078 |

### 4. `charts/` (Visualização Gráfica)
| Campo | Descrição |
|-------|-----------|
| **Localização** | Subpasta `charts/` dentro do diretório de saída |
| **Formato** | PNG de alta resolução (300 DPI) |
| **Nomenclatura** | `{Tipo}_{Órgão}_{Sexo}_{Idade}y.png` |
| **Conteúdo** | Curvas dose-resposta, Eixo Y log, Eixo X distância (km) |
| **Estilos** | Marcadores distintos para Classes A-F |

---

## 5. `4_execution_log_... .log` (Auditoria e Rastreabilidade)

Este é o "cérebro" da auditoria. Como o CSV foi otimizado para leitura, todos os detalhes matemáticos estão aqui.

### Mecanismo de Rastreabilidade
Para descobrir **exatamente** como um valor foi calculado:
1. Olhe o **`row_id`** e o **Cenário** no arquivo CSV (ex: Linha 10, Cenário A_0.03)
2. Abra o arquivo de Log (`.log`)
3. Busque por `"Row_ID": 10` e verifique o contexto

### Estrutura do CALC_LOG
Cada cálculo gera um registro JSON no log contendo:
* **Context:** Gênero, Órgão e Cenário
* **Inputs:** Dose exata (Sv e mSv), Idades
* **Decisão:** Qual modelo foi escolhido e por quê
* **Equation:** A fórmula simbólica utilizada
* **Params:** Todos os coeficientes usados

**Exemplo Real:**
```json
CALC_LOG: {
    "Row_ID": 10,
    "Context": "male|leukemia|A_0.03",
    "Dose_Sv": "5.0000e-01",
    "Model": "BEIR_V",
    "Equation": "ERR = (0.243 * dose_Sv + 0.271 * dose_Sv^2) * exp(4.885)",
    "Params": {
        "alpha2": 0.243,
        "alpha3": 0.271,
        "time_windows": [...],
        "Internal_Beta_V": 4.885
    },
    "Result_ERR": "1.2000e-01"
}
```

**Exemplo de Cálculo Ignorado:**
```json
CALC_LOG: {
    "Context": "male|thyroid|F_0.5",
    "Status": "SKIPPED",
    "Reason": "dose acima de 4000 mSv",
    "Dose_Sv": "5.20"
}
```

### Cabeçalho e Rodapé de Segurança
Todo arquivo de log inicia e termina com metadados críticos:

**HEADER:**
```json
METADATA_HEADER: {
    "Event": "EXECUTION_START",
    "Inputs_Integrity": {
        "Dose_Matrix_Hash_SHA256": "a3f5...", 
        "Params_JSON_Hash_SHA256": "b7c9..."
    },
    "System_Info": {
        "Python_Version": "3.11.x",
        "Platform": "Windows-10-...",
        "User": "username"
    }
}
```

**FOOTER:**
```json
METADATA_FOOTER: {
    "Event": "EXECUTION_END",
    "Status": "SUCCESS",
    "Total_Rows": 500,
    "BEIR_VII_Count": 350,
    "BEIR_V_Count": 150
}
```

A ausência do FOOTER indica execução abortada ou corrompida.

---

## 6. `5_validation_report_... .html` (Relatório de Validação)

**Novo na v2.2:** Relatório HTML gerado pelo módulo `ValidationReporter`.

| Seção | Conteúdo |
|-------|----------|
| **Hashes de Integridade** | SHA-256 dos arquivos de entrada |
| **Resumo da Execução** | Total processado, ignorados, modelos usados |
| **Itens Ignorados** | Tabela com motivos de exclusão |

**Módulo:** `dose2risk/core/reporter.py`

---

## 7. `6_audit_report_... .md` (Relatório de Auditoria)

**Novo na v2.2:** Relatório Markdown gerado pelo módulo `AuditorConformidadeBeir`.

| Seção | Conteúdo |
|-------|----------|
| **Parâmetros de Referência** | Carga do JSON oficial |
| **Recálculos Sombra** | Verificação independente de valores |
| **Discrepâncias** | Lista de diferenças (se houver) |
| **Conformidade** | Status PASS/FAIL por linha auditada |

**Módulo:** `dose2risk/core/auditor.py`

---

## Download via Interface Web

A interface web empacota todos os artefatos em um arquivo **ZIP**:
* Rota: `/download_todos/<id_saida>`
* Conteúdo: Todos os arquivos CSV, LOG, HTML e gráficos PNG
* Formato: `dose2risk_results_<timestamp>.zip`
