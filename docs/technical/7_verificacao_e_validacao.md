# Verificação e Validação (V&V)

Como software de aplicação científica crítica, o Dose2Risk implementa rotinas estritas de verificação de integridade e permite validação matemática detalhada.

---

## 1. Verificação de Integridade e Instalação

Antes da execução ou implantação, recomenda-se verificar a integridade dos arquivos de configuração e a correta importação dos módulos de cálculo.

### Script de Verificação Rápida

```bash
# Verificar carregamento de módulos
python -c "
from dose2risk.core.extractor import ExtratorHotspot
from dose2risk.core.transposer import TranspositorHotspot
from dose2risk.core.risk_calculator import CalculadoraRisco
from dose2risk.core.validator import validate_risk_parameters
from dose2risk.core.auditor import AuditorConformidadeBeir
from dose2risk.core.reporter import ValidationReporter
from dose2risk.vis.charts import RiskChartGenerator
print('VERIFICAÇÃO CONCLUÍDA: Todos os módulos carregados com sucesso.')
"
```

### Validação do JSON de Parâmetros

```bash
python -c "
import json
from dose2risk.core.validator import validate_risk_parameters
with open('config/beir_hotspot_parameters.json') as f:
    data = json.load(f)
validate_risk_parameters(data)
print('VERIFICAÇÃO CONCLUÍDA: JSON de parâmetros válido.')
"
```

*Saída Esperada:* Mensagem de sucesso sem erros de validação.

---

## 2. Validação Matemática ("Caixa Branca")

A validação dos resultados calculados pode ser auditada manualmente, célula a célula, utilizando o **Log de Execução Auditorável**.

### Procedimento de Auditoria Manual

**Passo a Passo:**
1. Abra o arquivo de Log (`4_execution_log_...log`)
2. Localize uma entrada de interesse (ex: `Context: male|lung|A_1.0`)
3. Observe os campos:
   * `Dose_Sv`: A dose de entrada
   * `Model`: O modelo selecionado (`BEIR_VII` ou `BEIR_V`)
   * `Equation`: A fórmula exata aplicada
   * `Params`: Os valores numéricos dos coeficientes
4. Substitua os valores na equação e calcule manualmente
5. Compare com o campo `Result_ERR`

### Exemplo de Validação

**Entrada do Log:**
```json
{
    "Row_ID": 15,
    "Context": "female|thyroid|A_0.5",
    "Model": "BEIR_V",
    "Dose_Sv": "1.2000e-01",
    "Result_ERR": "9.0000e-01",
    "Equation": "ERR = 7.5 * dose_Sv",
    "Params": { "threshold": 18, "coef_young": 7.5 }
}
```

**Cálculo Manual:**
$$1.2 \times 10^{-1} \times 7.5 = 0.9$$

*O resultado confere com `Result_ERR`.*

---

## 3. Auditoria Automatizada (Auditoria Sombra)

### Módulo `AuditorConformidadeBeir`

O sistema inclui um auditor sombra independente que realiza recálculos automatizados e verifica a conformidade estrita de cada estimativa de risco.

**Localização:** `dose2risk/core/auditor.py`

**Ordem de Precedência de Validação:**
1. **Integridade de Parâmetros**: O Auditor valida primeiramente a presença e correção dos **12 parâmetros biológicos e epidemiológicos obrigatórios** de cada modelo (ex: `beta`, `gamma`, `eta`, `latency`, `minimum_attained_age`, `ddref`, etc.). Se algum parâmetro estiver ausente ou malformado, é reportado erro imediato de parâmetro.
2. **Checagem de Aplicabilidade por Sexo**: Somente após confirmar a integridade dos parâmetros, o Auditor avalia se o órgão é biologicamente aplicável ao sexo do indivíduo. Para sexos incompatíveis (ex: modelo de mama, útero ou ovário para homens), o Auditor atribui `applicable = False` com a justificativa explicativa `"Modelo biológico não aplicável para este sexo"`.

**Funcionalidades:**
| Função | Descrição |
|--------|-----------|
| `carregar_referencias()` | Carrega parâmetros do JSON oficial |
| `auditar_execucao()` | Processa o log e valida cada cálculo |
| `_recalculo_sombra_vii()` | Recalcula usando BEIR VII |
| `_recalculo_sombra_v()` | Recalcula usando BEIR V |
| `_gerar_relatorio_markdown()` | Gera relatório de conformidade |

**Uso Programático:**
```python
from dose2risk.core.auditor import AuditorConformidadeBeir

auditor = AuditorConformidadeBeir(
    caminho_log_execucao="data/outputs/xyz/4_execution_log.log",
    caminho_params_json="config/beir_hotspot_parameters.json",
    pasta_saida="data/outputs/xyz/"
)
relatorio = auditor.auditar_execucao()
print(f"Relatório gerado: {relatorio}")
```

**Artefato Gerado:** `6_audit_report_<timestamp>.md`

---

## 4. Verificação Visual (Gráficos e UI)

### Script de Verificação de Gráficos

**Localização:** `tests/verify_charts.py`

**Processo:**
1. Carrega um CSV de riscos calculados
2. Invoca `RiskChartGenerator`
3. Gera gráficos em pasta temporária
4. Verifica se arquivos PNG foram criados

**Execução:**
```bash
python tests/verify_charts.py
```

**Critério de Sucesso:** Arquivos PNG não-vazios gerados para cada órgão.

### Verificação na Interface Web

1. **Acesso:** Botão "Visualizar Gráficos" na tela de resultados
2. **Validação:**
   - Verificar se o modal de galeria abre corretamente (overlay escuro)
   - Confirmar se a imagem principal corresponde à miniatura selecionada
   - Testar navegação via setas (tela e teclado) e clique nas miniaturas
   - Garantir que os valores plotados sejam coerentes com o CSV de risco

---

## 5. Estrutura de Testes Automatizados

O projeto inclui uma suíte de testes organizados em:

```
tests/
├── conftest.py              ← Fixtures compartilhadas (pytest)
├── unit/                     ← Testes unitários de funções isoladas
├── integration/              ← Testes de integração entre módulos
├── regression/               ← Testes de regressão para bugs conhecidos
├── verify_charts.py          ← Verificação de geração de gráficos
└── README.md                 ← Documentação dos testes
```

### Executar Todos os Testes

```bash
pytest tests/ -v
```

### Executar Categoria Específica

```bash
pytest tests/unit/ -v
pytest tests/regression/ -v
```

---

## 6. Relatório HTML de Validação

**Módulo:** `dose2risk/core/reporter.py`

**Classe:** `ValidationReporter`

Gera um relatório HTML com:
- Hashes SHA-256 dos arquivos de entrada
- Estatísticas da execução (total, ignorados, modelos)
- Tabela de itens ignorados com motivos

**Artefato Gerado:** `5_validation_report_<timestamp>.html`

---

## 7. Histórico de Verificações

| Data | Versão | Descrição |
|------|--------|-----------|
| 2025-12-11 | v1.x | Auditoria inicial. Identificou uso genérico de Leucemia para altas doses |
| 2025-12-17 | v2.0 | Correção dos modelos de alta dose (Implementação Híbrida). Migração para JSON |
| 2026-01-06 | v2.1 | Filtros Avançados de Interface. Trava de Segurança (4Sv). Internacionalização (i18n) |
| 2026-01-12 | v2.2 | Módulo `vis.charts` (Matplotlib). Interface de Galeria (Modal/Lightbox). Gráficos no ZIP |
| 2026-01-20 | v2.2 | Documentação técnica completamente atualizada. Módulos `auditor.py` e `reporter.py` documentados |

---

## 8. Checklist de Validação Pré-Produção

Antes de usar em ambiente de produção ou pesquisa:

- [ ] Módulos Python carregam sem erro
- [ ] JSON de parâmetros passa na validação de schema
- [ ] Servidor web inicia corretamente
- [ ] Upload de arquivo HotSpot funciona
- [ ] Processamento gera todos os artefatos esperados
- [ ] Gráficos são gerados na pasta `charts/`
- [ ] Download ZIP contém todos os arquivos
- [ ] Valores de ERR/LAR são plausíveis (verificação manual de amostra)
- [ ] Log contém entradas CALC_LOG para cada célula processada
