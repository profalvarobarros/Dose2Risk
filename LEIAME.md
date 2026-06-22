# Dose2Risk (v2.2): Pipeline Computacional para Estimativa de Risco de Câncer por Radiação

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/release/python-380/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT) 
[![Coverage Status](https://img.shields.io/badge/cobertura-86%25-brightgreen.svg)](htmlcov/index.html)
[![Tests](https://img.shields.io/badge/testes-236%20passando-success.svg)](tests/)

**Read this document in other languages:** [English](README.md)

---

## Visão Geral

O **Dose2Risk** é uma ferramenta científica desenvolvida para processar dados de dose de simulações do HotSpot e estimar o risco de câncer associado à exposição à radiação ionizante. O sistema implementa uma estratégia de **Seleção de Modelo Híbrido**, alternando dinamicamente entre as metodologias **BEIR VII Fase 2** (baixas doses) e **BEIR V** (altas doses).

O sistema possui uma **Arquitetura Orientada a Dados** (*Data-Driven*), onde todos os parâmetros biológicos e epidemiológicos são externalizados em arquivos de configuração JSON, garantindo auditabilidade científica e flexibilidade. É projetado para aplicações em proteção radiológica, resposta a emergências nucleares e análise de risco.

### Novidades na v2.2
*   **Algoritmo Híbrido**: Alternância automática entre BEIR VII (< 100 mSv) e BEIR V (> 100 mSv).
*   **Visualização Científica**: Geração automatizada de gráficos log-lineares de risco (Matplotlib).
*   **Trilha de Auditoria**: Geração de relatórios de validação HTML e logs de auditoria Markdown com recálculos sombra.
*   **Galeria Interativa**: Interface web com galeria lightbox para navegação entre gráficos.

---

## Funcionalidades

-   **Extração Automatizada**: Analisa dados de arquivos de saída `.txt` do HotSpot usando Regex.
-   **Motor de Risco Híbrido**: Aplica dinamicamente modelos Linear-No-Threshold (LNT) ou Linear-Quadrático com base na magnitude da dose.
-   **Suporte a 23 Órgãos**: Parametrização completa para 23 órgãos, incluindo Tireoide, Pulmão, Mama e Leucemia.
-   **Configuração Data-Driven**: Todos os coeficientes de risco são armazenados em `config/beir_hotspot_parameters.json` e validados via JSON Schema.
-   **Visualização Científica**: Gera gráficos PNG de alta resolução para ERR (*Excess Relative Risk*).
-   **Auditoria e Validação**:
    -   **Relatórios HTML**: Estatísticas de execução e hashes de integridade de entrada.
    -   **Logs de Auditoria Markdown**: Recálculos sombra independentes para verificação de conformidade.
-   **Interface Web**: UI moderna em Flask com Internacionalização (i18n), Modo Escuro e upload "arrastar e soltar".
-   **Validação Científica**: 236 testes automatizados atingindo 86% de cobertura global core (Pytest-cov).

---

## Garantia de Qualidade e Validação Científica

Para assegurar a transparência e auditabilidade exigidas em pesquisas clínicas e de doutorado, o **Dose2Risk** implementa uma suíte rigorosa de validação.

| Indicador | Resultado | Meta | Método de Verificação |
| :--- | :--- | :--- | :--- |
| **Cobertura de Linhas (Global Core)** | **86%** | ≥ 85% | `pytest --cov=dose2risk` |
| **Cobertura do Motor de Cálculo** | **87%** | 100% | Testes unitários para modelos BEIR |
| **Cobertura de Ramos (Calculadora)** | **90%** | 100% | `pytest --cov-branch` |
| **Cobertura do Módulo Extrator** | **85%** | ≥ 90% | Testes de Regex e Versões |
| **Taxa de Sucesso dos Testes** | **100%** | 100% | 236 cenários de teste estáveis |

### Executando Testes e Cobertura

Para reproduzir os resultados de validação:
```bash
# Executar todos os testes core com relatório de cobertura
pytest --cov=dose2risk --cov-branch --cov-report=term-missing -m "not selenium"
```
Relatórios HTML detalhados são gerados no diretório `htmlcov/`.

## Documentação Técnica

A documentação técnica completa está disponível no diretório `docs/technical/`:

1.  [Fluxo do Sistema](docs/technical/1_fluxo_macro_do_sistema.md)
2.  [Detalhamento Matemático](docs/technical/2_detalhamento_matematico.md)
3.  [Parametrização (JSON)](docs/technical/3_arquivo_parametrizacao.md)
4.  [Arquivos de Saída e Auditoria](docs/technical/4_arquivos_de_saida.md)
5.  [Guia de Coleta de Dados](docs/technical/5_guia_de_coleta_de_informacoes.md)
6.  [Instalação e Ambiente](docs/technical/6_validacao_de_ambiente.md)
7.  [Verificação e Validação](docs/technical/7_verificacao_e_validacao.md)

---

## Instalação

Para executar este projeto, você precisa do Python 3.8+ e das bibliotecas necessárias.

1.  **Clone o repositório:**
    ```bash
    git clone https://github.com/profalvarobarros/Dose2Risk.git
    cd Dose2Risk
    ```

2.  **Instale as dependências:**
    Recomenda-se usar um ambiente virtual.
    ```bash
    # Criar ambiente virtual
    python -m venv .venv
    
    # Ativar (Windows)
    .venv\Scripts\activate
    
    # Ativar (Linux/macOS)
    source .venv/bin/activate

    # Instalar pacotes
    pip install -r requirements.txt
    ```

---

## Como Usar

### Interface Web

1.  **Inicie o servidor:**
    ```bash
    python run.py
    ```

2.  **Acesse:** Abra `http://127.0.0.1:5000` no seu navegador.

3.  **Fluxo de Trabalho:**
    -   **Upload**: Selecione arquivos `.txt` do HotSpot.
    -   **Configurar**: Defina Idade na Exposição, Idade Atual e Filtros (Sexo, Órgão, Modelo).
    -   **Processar**: O sistema executa o pipeline ETL, Cálculo de Risco e Geração de Gráficos.
    -   **Visualizar**: Navegue pelos resultados na galeria interativa.
    -   **Download**: Obtenha um arquivo ZIP contendo CSVs, Logs e Gráficos PNG.

### Suporte Docker

```bash
docker build -t dose2risk .
docker run -p 5000:5000 dose2risk
```

---

## Estrutura do Projeto

```
Programa_Python_AR/
├── dose2risk/               # Pacote Principal da Aplicação
│   ├── api/                 # Interface Web Flask
│   │   ├── routes.py        # Rotas e Controladores
│   │   ├── templates/       # Templates HTML (Jinja2)
│   │   └── static/          # Ativos CSS/JS
│   ├── core/                # Núcleo Científico
│   │   ├── pipeline.py      # Orquestrador Facade
│   │   ├── risk_calculator.py # Motor de Risco Híbrido (BEIR V/VII)
│   │   ├── extractor.py     # Parser HotSpot
│   │   ├── transposer.py    # Transpositor de Matriz
│   │   ├── validator.py     # Validador JSON Schema
│   │   ├── auditor.py       # Auditor de Conformidade
│   │   └── reporter.py      # Gerador de Relatório HTML
│   └── vis/                 # Visualização
│       └── charts.py        # Gerador de Gráficos Matplotlib
├── config/                  # Configuração
│   └── beir_hotspot_parameters.json # Parâmetros Biológicos
├── docs/                    # Documentação
│   └── technical/           # Especificações Técnicas (Markdown)
├── tests/                   # Suíte de Testes
├── data/                    # Diretório de E/S
├── run.py                   # Ponto de Entrada
└── requirements.txt         # Dependências
```

---

## Referências Científicas

-   **BEIR VII (2006):** Health Risks from Exposure to Low Levels of Ionizing Radiation (National Academy of Sciences).
-   **BEIR V (1990):** Health Effects of Exposure to Low Levels of Ionizing Radiation.
-   **HotSpot:** Health Physics Codes (Lawrence Livermore National Laboratory).

---

## Licença

Este projeto está licenciado sob a Licença MIT. Veja o arquivo [LICENSE](LICENSE) para detalhes.

---

**Desenvolvido para aplicações em Proteção Radiológica, Emergências Nucleares e Pesquisa Científica.**
