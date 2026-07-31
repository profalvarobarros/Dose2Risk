# Fluxo Macro do Sistema Dose2Risk

## Visão Geral
O pipeline computacional Dose2Risk opera como uma cadeia sequencial de processamento de dados (ETL - Extract, Transform, Load/Calculate), projetada para garantir integridade, rastreabilidade e validade científica na conversão de dosimetria em risco radiológico.

O sistema é composto por uma **interface web Flask** para interação com usuários e um **núcleo de processamento Python** que executa os cálculos científicos.

---

## Diagrama Funcional
```mermaid
graph TD
    subgraph "Camada de Interface (Web)"
        U[Usuário] -->|Upload| W[Interface Flask]
        W -->|Download ZIP| U
    end
    
    subgraph "Camada de Processamento (Core)"
        A[Arquivos HotSpot .txt] -->|Extração de Texto| B(ExtratorHotspot)
        B -->|Normalização| C[CSV Tabular Intermediário]
        C -->|Transposição| D(TranspositorHotspot)
        D -->|Matriz Órgão x Cenário| E[CSV Transposto]
        
        V{Validator} -->|Schema Check| G
        G[Parâmetros BEIR JSON] --> F{CalculadoraRisco}
        E --> F
        
        F -->|Decisão 100 mSv| H{Switch de Modelo}
        H -->|< 100 mSv| I[BEIR VII]
        H -->|>= 100 mSv| J[BEIR V]
        I --> K[Cálculo de ERR]
        J --> K
        K -->|Baseline INCA| L[Cálculo de LAR]
    end
    
    subgraph "Camada de Saída"
        K --> M[CSV _ERR.csv]
        L --> N[CSV _LAR.csv]
        M --> O(RiskChartGenerator)
        N --> O
        O --> P[Gráficos PNG]
        
        Q[Log de Execução .log] --> R(ValidationReporter)
        R --> S[Relatório HTML]
        
        Q --> T(AuditorConformidadeBeir)
        G --> T
        T --> X[Relatório de Auditoria .md]
    end
    
    W -->|Inicia Pipeline| A
    P --> W
    S --> W
```

## Arquitetura de Módulos

O sistema é organizado nos seguintes módulos Python:

| Módulo | Classe Principal | Responsabilidade |
|--------|------------------|------------------|
| `extractor.py` | `ExtratorHotspot` | Parsing de arquivos HotSpot (.txt) para CSV tabular |
| `transposer.py` | `TranspositorHotspot` | Pivotagem de dados para formato matriz (Órgão x Cenário) |
| `risk_calculator.py` | `CalculadoraRisco` | Motor de cálculo BEIR V/VII, geração de ERR e LAR |
| `pipeline.py` | `HotspotPipeline` | Orquestrador (Facade) do fluxo completo |
| `validator.py` | `validate_risk_parameters()` | Validação de schema JSON para parâmetros |
| `auditor.py` | `AuditorConformidadeBeir` | Auditoria independente de conformidade BEIR |
| `reporter.py` | `ValidationReporter` | Geração de relatórios HTML de validação |
| `charts.py` | `RiskChartGenerator` | Geração de gráficos de risco (Matplotlib) |

---

## Etapas Detalhadas

### 1. Entrada de Dados (Input Layer)
*   **Fonte:** Arquivos de saída "General Plume" do software HotSpot 3.1.2.
*   **Conteúdo:** Dados de descargas atmosféricas, incluindo variáveis meteorológicas (classe de estabilidade, velocidade do vento) e dosimétricas (CDE - Committed Dose Equivalent por órgão e distância).
*   **Validação:** O sistema verifica a integridade do cabeçalho e a presença de palavras-chave ("HotSpot", "Wind Speed") antes de aceitar o arquivo.
*   **Interface Web:** Formulário de upload em `form_idades.html` aceita múltiplos arquivos `.txt` simultaneamente.

### 2. Estágio de Extração (Extraction Layer)
*   **Processo:** O módulo `ExtratorHotspot` utiliza Expressões Regulares (Regex) para varrer os arquivos de texto não estruturados.
*   **Normalização:** Converte unidades, trata notação científica (ex: '1,2E+02' -> 120.0) e unifica nomes de órgãos para um padrão interno (snake_case).
*   **Produto:** Um DataFrame "Longo" contendo todas as variáveis brutas.
*   **Artefato Gerado:** `1_hotspot_extract_ee<idade>_ea<idade>_<timestamp>.csv`

### 3. Estágio de Transposição (Transformation Layer)
*   **Processo:** O módulo `TranspositorHotspot` reorienta os dados.
*   **Lógica:** Converte a lista vertical de doses em uma matriz onde:
    *   **Linhas:** Órgãos alvo (Tireoide, Pulmão, etc.)
    *   **Colunas:** Cenários (Combinação de Classe de Estabilidade de Pasquill + Distância)
*   **Objetivo:** Preparar a estrutura de dados para o cálculo matricial de risco.
*   **Artefato Gerado:** `2_hotspot_transpose_ee<idade>_ea<idade>_<timestamp>.csv`

### 4. Validação de Parâmetros (Validation Layer)
*   **Processo:** Antes do cálculo, o módulo `validator.py` valida o arquivo JSON de parâmetros.
*   **Método:** Utiliza JSON Schema para garantir tipagem e estrutura corretas.
*   **Arquivo Validado:** `config/beir_hotspot_parameters.json`
*   **Falha:** Interrompe o pipeline com mensagem de erro detalhada.

### 5. Motor de Cálculo (Calculation Layer)
*   **Inputs:**
    *   Matriz de Doses (do estágio anterior)
    *   Parâmetros Epidemiológicos (Arquivo JSON de configuração)
    *   **Filtros de Seleção (Interface Web):**
        *   Filtro de Sexo (Masculino/Feminino)
        *   Filtro de Modelos (ERR/LAR)
        *   Filtro de Órgãos (Seleção granular)
        *   Trava de Segurança (> 4 Sv)
    *   Inputs do Usuário: Idade na Exposição, Idade Atual
*   **Lógica de Decisão Híbrida (BEIR V / BEIR VII):** Para cada célula da matriz (Órgão, Cenário), o sistema verifica a dose absorvida ($D$).
    *   Se $D < 0.1$ Sv: Aplica equações do BEIR VII (LNT/Linear)
    *   Se $D \ge 0.1$ Sv: Aplica equações do BEIR V (Linear-Quadrático/Outros)
*   **Isolamento de Metadados por Cenário:** Cada iteração de cenário inicializa seu próprio dicionário de parâmetros (`scenario_extra_params`), impedindo vazamento de parâmetros (ex: coeficientes do BEIR V de mama/leucemia não poluem metadados do BEIR VII).
*   **Agregação de CRI por (Cenário, Sexo):** O Índice de Risco Cumprido (CRI) é avaliado e agregado de forma completamente independente para o sexo masculino e para o sexo feminino em cada cenário de exposição.
*   **Artefato Gerado:** `3_calculated_risks_ERR_ee<idade>_ea<idade>_<timestamp>.csv`

### 6. Estágio de Visualização (Visualization Layer)
*   **Processo:** O módulo `RiskChartGenerator` consome o DataFrame final de riscos.
*   **Lógica:**
    *   Para cada combinação de Gênero, Órgão e Cenário, gera um gráfico log-linear
    *   Eixo Y: Risco (ERR e LAR) em escala logarítmica
    *   Eixo X: Distância (km)
    *   Diferenciação Visual: Marcadores distintos para cada Classe de Estabilidade (A-F)
*   **Produto:** Imagens PNG de alta resolução salvas na pasta `charts/`
*   **Interface Web:** Galeria interativa com modal (Lightbox) para navegação entre gráficos

### 7. Estágio de Auditoria (Auditing Layer)
*   **Processo:** Módulos que atuam na verificação e rastreabilidade:
    1.  **ValidationReporter:** Gera relatório HTML com estatísticas da execução.
    2.  **AuditorConformidadeBeir (Auditoria Sombra):** Valida a integridade estrita dos 12 parâmetros obrigatórios do modelo antes de verificar a aplicabilidade por sexo.
*   **Artefatos Gerados:**
    *   `5_validation_report_<timestamp>.html`
    *   `6_audit_report_<timestamp>.md`

### 8. Saída de Dados (Output Layer)
*   **Arquivos Gerados:**
    *   `1_hotspot_extract_...csv`: Dados brutos extraídos
    *   `2_hotspot_transpose_...csv`: Matriz transposta
    *   `3_calculated_risks_ERR_...csv`: Resultados de risco no **formato padrão legado limpo** (`row_id;sex;age_at_exposure;attained_age;hotspot_organ;beir_VII_organ_equivalence;dose_Sv_...;model_...;ERR_...`).
    *   `4_execution_log_...log`: Log de auditoria JSON estruturado contendo a rastreabilidade total de parâmetros (`CALC_LOG`), metadados de encerramento (`METADATA_footer`), causas de não-aplicabilidade e valor do CRI.
    *   `5_validation_report_...html`: Relatório visual HTML
    *   `charts/*.png`: Coleção de gráficos de risco por órgão
*   **Rastreabilidade:** O arquivo de Log registra cada passo da execução, modelo escolhido para cada célula e eventuais exceções matemáticas.
*   **Download:** Interface web empacota todos os artefatos em um arquivo ZIP.

---

## Interface Web

O sistema disponibiliza uma interface web Flask com as seguintes funcionalidades:

| Rota | Template | Funcionalidade |
|------|----------|----------------|
| `/` | `index.html` | Página inicial |
| `/upload` | `form_idades.html` | Upload de arquivos e configuração |
| `/processar` | `resultado.html` | Exibição de resultados e download |
| `/tutorial` | `tutorial.html` | Tutorial de uso do sistema |
| `/documentacao` | `documentacao.html` | Documentação técnica inline |

**Recursos Adicionais:**
*   Internacionalização (i18n) via Flask-Babel (pt-BR, en, es, fr)
*   Suporte a temas (Dark/Light Mode)
*   Validação client-side de arquivos
