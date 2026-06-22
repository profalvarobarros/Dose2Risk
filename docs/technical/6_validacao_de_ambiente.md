# Documentação Adicional: Validação de Instalação e Ambiente

## Requisitos de Sistema

| Requisito | Especificação |
|-----------|---------------|
| **Sistema Operacional** | Windows 10/11, Linux ou macOS |
| **Python** | 3.8 ou superior (recomendado: 3.11+) |
| **RAM** | Mínimo 4 GB (recomendado: 8 GB para datasets grandes) |
| **Disco** | ~100 MB para instalação + espaço para outputs |

---

## Dependências Python

Listadas em `requirements.txt`:

| Pacote | Versão Mínima | Função |
|--------|---------------|--------|
| `pandas` | ≥1.5.0 | Manipulação de dados |
| `numpy` | ≥1.20.0 | Cálculos numéricos |
| `flask` | ≥3.0.0 | Framework web |
| `Flask-Babel` | ≥4.0.0 | Internacionalização (i18n) |
| `python-dotenv` | 1.0.0 | Variáveis de ambiente |
| `jsonschema` | ≥4.0.0 | Validação de JSON |
| `matplotlib` | ≥3.7.0 | Geração de gráficos |
| `gunicorn` | 21.2.0 | Servidor WSGI (Linux/macOS) |

**Instalação:**
```bash
pip install -r requirements.txt
```

---

## Variáveis de Ambiente

Configuradas via arquivo `.env` (copiar de `.env.example`):

| Variável | Descrição | Padrão |
|----------|-----------|--------|
| `FLASK_ENV` | Modo de execução (`development` ou `production`) | `production` |
| `PORT` | Porta do servidor web | `5000` |
| `SECRET_KEY` | Chave secreta para sessões Flask | (deve ser definida) |
| `BABEL_DEFAULT_LOCALE` | Idioma padrão | `pt_BR` |

---

## Procedimento de Instalação

### 1. Clonar/Baixar o Repositório
```bash
git clone <url_repositorio>
cd Programa_Python_AR
```

### 2. Criar Ambiente Virtual (Recomendado)
```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux/macOS
source .venv/bin/activate
```

### 3. Instalar Dependências
```bash
pip install -r requirements.txt
```

### 4. Configurar Variáveis de Ambiente
```bash
copy .env.example .env
# Editar .env conforme necessário
```

### 5. Verificar Instalação
```bash
python -c "from dose2risk.core import CalculadoraRisco; print('OK')"
```

---

## Procedimento de Teste de Instalação

### Teste 1: Validação de Módulos
```bash
python -c "
from dose2risk.core.extractor import ExtratorHotspot
from dose2risk.core.transposer import TranspositorHotspot
from dose2risk.core.risk_calculator import CalculadoraRisco
from dose2risk.core.validator import validate_risk_parameters
from dose2risk.vis.charts import RiskChartGenerator
print('Todos os módulos carregados com sucesso!')
"
```

### Teste 2: Validação do JSON de Parâmetros
```bash
python -c "
import json
from dose2risk.core.validator import validate_risk_parameters
with open('config/beir_hotspot_parameters.json') as f:
    data = json.load(f)
validate_risk_parameters(data)
print('JSON de parâmetros válido!')
"
```

### Teste 3: Iniciar Servidor Web
```bash
python run.py
```
Acesse `http://localhost:5000` no navegador.

### Teste 4: Processamento de Exemplo
1. Coloque arquivos HotSpot de teste em `data/inputs/`
2. Acesse `/upload` no navegador
3. Faça upload dos arquivos
4. Configure idades e inicie processamento
5. Verifique se os arquivos foram gerados em `data/outputs/`

---

## Execução via Docker

### Construir Imagem
```bash
docker build -t dose2risk .
```

### Executar Container
```bash
docker run -p 5000:5000 -v $(pwd)/data:/app/data dose2risk
```

### Via Docker Compose
```bash
docker-compose up
```

**Portas expostas:**
* `5000`: Servidor Flask

---

## Estrutura de Diretórios

```
Programa_Python_AR/
├── config/
│   └── beir_hotspot_parameters.json  ← Parâmetros biológicos
├── data/
│   ├── inputs/                       ← Arquivos HotSpot para teste
│   └── outputs/                      ← Resultados gerados
├── dose2risk/
│   ├── api/                          ← Interface web Flask
│   ├── core/                         ← Módulos de processamento
│   └── vis/                          ← Geração de gráficos
├── docs/
│   └── technical/                    ← Esta documentação
├── tests/                            ← Testes automatizados
├── .env.example                      ← Template de variáveis
├── Dockerfile                        ← Build Docker
├── docker-compose.yml                ← Orquestração Docker
├── requirements.txt                  ← Dependências Python
└── run.py                            ← Ponto de entrada
```

---

## Solução de Problemas

| Problema | Solução |
|----------|---------|
| `ModuleNotFoundError` | Verifique se o venv está ativado e dependências instaladas |
| Erro de validação JSON | Verifique a sintaxe do `beir_hotspot_parameters.json` |
| Porta 5000 em uso | Altere `PORT` no `.env` ou use `--port` via CLI |
| Gráficos não gerados | Verifique se `matplotlib` está instalado |
| Erro de encoding | Garanta que arquivos HotSpot estão em UTF-8 ou Latin-1 |
| `WORKER TIMEOUT` | Aumente o timeout do Gunicorn (ex: `--timeout 300`) para arquivos grandes |
