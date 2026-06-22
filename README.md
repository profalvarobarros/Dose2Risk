# Dose2Risk (v2.2): A Computational Pipeline for Cancer Risk Estimation from Ionizing Radiation

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/release/python-380/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT) 
[![Coverage Status](https://img.shields.io/badge/coverage-86%25-brightgreen.svg)](htmlcov/index.html)
[![Tests](https://img.shields.io/badge/tests-236%20passed-success.svg)](tests/)

**Read this document in other languages:** [Português (BR)](LEIAME.md)

---

## Overview

**Dose2Risk** is a scientific software tool designed to process radiation dose data from HotSpot simulations and estimate the cancer risk associated with ionizing radiation exposure. It implements a **Hybrid Model Selection** strategy, dynamically switching between **BEIR VII Phase 2** (for low doses) and **BEIR V** (for high doses) methodologies.

The system features a **Data-Driven Architecture**, where all biological and epidemiological parameters are externalized in JSON configuration files, ensuring scientific auditability and flexibility. It is designed for applications in radiation protection, nuclear emergency response, and risk analysis.

### New in v2.2
*   **Hybrid Algorithm**: Automatic switching between BEIR VII (< 100 mSv) and BEIR V (> 100 mSv).
*   **Scientific Visualization**: Automated generation of log-linear risk charts (Matplotlib).
*   **Audit Trail**: Generation of HTML validation reports and Markdown audit logs with shadow recalculations.
*   **Interactive Gallery**: Web interface with lightbox gallery for chart navigation.

---

## Features

- **Automated Data Extraction**: Seamlessly parses data from HotSpot `.txt` output files using Regex.
- **Hybrid Risk Engine**: Dynamically applies Linear-No-Threshold (LNT) or Linear-Quadratic models based on dose magnitude.
- **23 Supported Organs**: Full parametrization for 23 organs including Thyroid, Lung, Breast, and Leukemia.
- **Data-Driven Configuration**: All risk coefficients are stored in `config/beir_hotspot_parameters.json` and validated via JSON Schema.
- **Scientific Visualization**: Generates high-resolution PNG charts for ERR (Excess Relative Risk).
- **Audit & Validation**:
    - **HTML Reports**: Execution statistics and input integrity hashes.
    - **Markdown Audit Logs**: Independent shadow recalculations for compliance verification.
- **Web Interface**: Modern Flask UI with Internationalization (i18n), Dark Mode, and drag-and-drop upload.
- **Scientific Validation**: 236 automated tests achieving 86% global core coverage (Pytest-cov).

---

## Quality Assurance & Scientific Validation

To ensure the transparency and auditability required for clinical and doctoral research, **Dose2Risk** implements a rigorous validation suite.

| Indicator | Result | Target | Verification Method |
| :--- | :--- | :--- | :--- |
| **Global Line Coverage (Core)** | **86%** | ≥ 85% | `pytest --cov=dose2risk` |
| **Calculation Engine Coverage** | **87%** | 100% | Specific unit tests for BEIR model |
| **Calculation Branch Coverage** | **90%** | 100% | `pytest --cov-branch` |
| **Extractor Module Coverage** | **85%** | ≥ 90% | Regex & Versioning tests |
| **Test Success Rate** | **100%** | 100% | 236 stable test scenarios |

### Running Tests and Coverage

To reproduce the validation results:
```bash
# Run all core tests with coverage report
pytest --cov=dose2risk --cov-branch --cov-report=term-missing -m "not selenium"
```
Detailed HTML reports are generated in the `htmlcov/` directory.

## Documentation

Comprehensive technical documentation is available in the `docs/technical/` directory:

1.  [System Flow](docs/technical/1_fluxo_macro_do_sistema.md)
2.  [Mathematical Detail](docs/technical/2_detalhamento_matematico.md)
3.  [Parameterization (JSON)](docs/technical/3_arquivo_parametrizacao.md)
4.  [Output Files & Audit](docs/technical/4_arquivos_de_saida.md)
5.  [Data Collection Guide](docs/technical/5_guia_de_coleta_de_informacoes.md)
6.  [Installation & Environment](docs/technical/6_validacao_de_ambiente.md)
7.  [Verification & Validation](docs/technical/7_verificacao_e_validacao.md)

---

## Installation

To run this project, you need Python 3.8+ and the required libraries.

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/profalvarobarros/Dose2Risk.git
    cd Dose2Risk
    ```

2.  **Install dependencies:**
    It is recommended to use a virtual environment.
    ```bash
    # Create virtual environment
    python -m venv .venv
    
    # Activate (Windows)
    .venv\Scripts\activate
    
    # Activate (Linux/macOS)
    source .venv/bin/activate

    # Install packages
    pip install -r requirements.txt
    ```

---

## Usage

### Web Interface

1.  **Start the server:**
    ```bash
    python run.py
    ```

2.  **Access:** Open `http://127.0.0.1:5000` in your browser.

3.  **Workflow:**
    -   **Upload**: Select HotSpot `.txt` files.
    -   **Configure**: Set Age at Exposure, Attained Age, and Filters (Sex, Organ, Model).
    -   **Process**: The system runs the ETL pipeline, Risk Calculation, and Chart Generation.
    -   **Visualize**: Browse results in the interactive gallery.
    -   **Download**: Get a ZIP file containing CSVs, Logs, and PNG Charts.

### Docker Support

```bash
docker build -t dose2risk .
docker run -p 5000:5000 dose2risk
```

---

## Project Structure

```
Programa_Python_AR/
├── dose2risk/               # Main Application Package
│   ├── api/                 # Flask Web Interface
│   │   ├── routes.py        # Routes & Controllers
│   │   ├── templates/       # HTML Templates (Jinja2)
│   │   └── static/          # CSS/JS Assets
│   ├── core/                # Scientific Core
│   │   ├── pipeline.py      # Facade Orchestrator
│   │   ├── risk_calculator.py # Hybrid Risk Engine (BEIR V/VII)
│   │   ├── extractor.py     # HotSpot Parser
│   │   ├── transposer.py    # Matrix Transposer
│   │   ├── validator.py     # JSON Schema Validator
│   │   ├── auditor.py       # Compliance Auditor
│   │   └── reporter.py      # HTML Report Generator
│   └── vis/                 # Visualization
│       └── charts.py        # Matplotlib Chart Generator
├── config/                  # Configuration
│   └── beir_hotspot_parameters.json # Biological Parameters
├── docs/                    # Documentation
│   └── technical/           # Tech Specs (Markdown)
├── tests/                   # Test Suite
├── data/                    # I/O Directory
├── run.py                   # Entry Point
└── requirements.txt         # Dependencies
```

---

## Scientific References

-   **BEIR VII (2006):** Health Risks from Exposure to Low Levels of Ionizing Radiation (National Academy of Sciences).
-   **BEIR V (1990):** Health Effects of Exposure to Low Levels of Ionizing Radiation.
-   **HotSpot:** Health Physics Codes (Lawrence Livermore National Laboratory).

---

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

---

**Developed for applications in Radiation Protection, Nuclear Emergencies, and Scientific Research.**
