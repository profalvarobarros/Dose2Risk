# Arquivo de Parametrização: Estrutura JSON e Flexibilidade (v2.2)

O "cérebro" biológico do Dose2Risk reside no arquivo de configuração **JSON**: `config/beir_hotspot_parameters.json`.

A arquitetura **Data-Driven** significa que **toda** a matemática dos modelos BEIR V e BEIR VII é controlada por este arquivo, permitindo atualizações científicas (ex: novos dados do INCA, revisão dos coeficientes do BEIR) sem necessidade de alterar código Python.

---

## Localização do Arquivo

```
Programa_Python_AR/
└── config/
    └── beir_hotspot_parameters.json    ← Arquivo principal (v2.0)
```

---

## Estrutura do JSON

O arquivo segue o padrão JSON Schema, com uma chave raiz `configurations` que contém um dicionário de órgãos.

```json
{
  "_metadata": {
    "version": "2.0",
    "description": "Biological Risk Parameters for BEIR V and BEIR VII models.",
    "last_update": "YYYY-MM-DD"
  },
  "configurations": {
    "NOME_DO_ORGAO_HOTSPOT": {
      "hotspot_organ": "...",
      "beir_VII_equivalence": "...",
      "beir_vii": { ... },
      "beir_v": { ... }
    }
  }
}
```

---

## Validação de Schema

Antes de iniciar qualquer cálculo, o sistema valida o arquivo JSON contra um **JSON Schema** estrito.

**Módulo responsável:** `dose2risk/core/validator.py`

**Validações realizadas:**
- Tipagem correta (números onde se espera números)
- Campos obrigatórios presentes (`hotspot_organ`)
- Estrutura aninhada correta para `beir_vii` e `beir_v`
- Parâmetros M/F para coeficientes sexo-dependentes

**Em caso de falha:**
```
AUDIT_FAILURE: FALHA DE VALIDAÇÃO DE SCHEMA: 'beta' is not of type 'number' (Caminho: ['lung', 'beir_vii', 'params'])
```

---

## Detalhamento dos Campos

### 1. Identificação e Mapeamento
| Campo | Descrição | Exemplo |
|-------|-----------|---------|
| Chave do Objeto | Nome do órgão conforme saída do HotSpot | `lung`, `thyroid`, `red_marrow` |
| `hotspot_organ` | Confirmação do nome para log | `"lung"` |
| `beir_VII_equivalence` | Categoria epidemiológica BEIR VII | `"stomach"` para `stomach_wall` |

### 2. Bloco `beir_vii` (Baixas Doses)
Controla os parâmetros da equação do BEIR VII (Fase 2).

| Campo | Descrição | Valores Possíveis |
|-------|-----------|-------------------|
| `model_type` | Tipo de modelo | `"solid"` ou `"leukemia"` |
| `latency` | Anos de latência | 5 (sólidos), 2 (leucemia) |
| `ddref` | Fator DDREF | 1.0 ou 1.5 |
| `params.beta` | Coeficiente linear | Número ou `{ "M": ..., "F": ... }` |
| `params.gamma` | Modificador idade exposição | -0.3 (típico) |
| `params.eta` | Decaimento etário | -1.4 (típico) |
| `params.theta` | Componente quadrático (leucemia) | 0.87 |
| `params.delta` | Modificador temporal (leucemia) | -0.48 |
| `params.phi` | Interação idade-tempo (leucemia) | 0.42 |

### 3. Bloco `beir_v` (Altas Doses)

| Campo | Descrição |
|-------|-----------|
| `model_type` | Algoritmo a usar |
| `params` | Parâmetros específicos do algoritmo |

**Tipos de Modelo Suportados:**

| model_type | Parâmetros Necessários | Aplicação |
|------------|------------------------|-----------|
| `leukemia_lq` | `alpha2`, `alpha3`, `time_windows` | Leucemia |
| `breast_age_dependent` | `age_brackets`, `default_coef` | Mama |
| `thyroid_age_dependent` | `threshold_age`, `coef_young`, `coef_adult` | Tireoide |
| `linear` | `coef` (pode ser M/F) | Pulmão |
| `linear_digestive` | `coef` | Estômago, intestinos, fígado |
| `linear_other` | `coef` | Bexiga, ovários, rins, etc. |

---

## Exemplo Real: Tireoide

```json
"thyroid": {
  "hotspot_organ": "thyroid",
  "beir_VII_equivalence": "thyroid",
  
  "beir_vii": {
    "model_type": "solid",
    "latency": 5,
    "ddref": 1.0, 
    "params": {
      "gamma": -0.083,
      "eta": 0.0,
      "beta": { "M": 0.53, "F": 1.05 }
    }
  },
  
  "beir_v": {
    "model_type": "thyroid_age_dependent",
    "params": {
      "threshold_age": 18,
      "coef_young": 7.5,
      "coef_adult": 0.5
    }
  }
}
```

**Interpretação:**
* Em baixas doses (**BEIR VII**): DDREF=1, coeficiente $\beta$ diferenciado por sexo
* Em altas doses (**BEIR V**): Se idade < 18 anos → risco = 7.5×D; se adulto → risco = 0.5×D

---

## Exemplo Real: Leucemia (red_marrow)

```json
"red_marrow": {
  "hotspot_organ": "red_marrow",
  "beir_VII_equivalence": "leukemia",
  
  "beir_vii": {
    "model_type": "leukemia",
    "latency": 2,
    "ddref": 1.0,
    "params": {
      "gamma": -0.4,
      "theta": 0.87,
      "delta": -0.48,
      "phi": 0.42,
      "beta": { "M": 1.1, "F": 1.2 }
    }
  },
  
  "beir_v": {
    "model_type": "leukemia_lq",
    "params": {
      "alpha2": 0.243,
      "alpha3": 0.271,
      "time_windows": [
        {
          "max_age_exposure": 20,
          "intervals": [
            { "max_years_since": 120, "beta": 4.885 }
          ],
          "fallback_beta": -999.0
        },
        {
          "max_age_exposure": 120,
          "intervals": [
            { "max_years_since": 25, "beta": 2.367 },
            { "max_years_since": 30, "beta": 1.638 }
          ],
          "fallback_beta": -999.0
        }
      ]
    }
  }
}
```

---

## Lista Completa de Órgãos Configurados

O arquivo JSON v2.0 contém **24 órgãos**:

| # | Chave JSON | Modelo BEIR VII | Modelo BEIR V |
|---|------------|-----------------|---------------|
| 1 | `red_marrow` | leukemia | leukemia_lq |
| 2 | `lung` | solid | linear |
| 3 | `breast` | solid | breast_age_dependent |
| 4 | `thyroid` | solid | thyroid_age_dependent |
| 5 | `stomach_wall` | solid | linear_digestive |
| 6 | `lli_wall` | solid | linear_digestive |
| 7 | `uli_wall` | solid | linear_digestive |
| 8 | `si_wall` | solid | linear_digestive |
| 9 | `liver` | solid | linear_digestive |
| 10 | `esophagus` | solid | linear_digestive |
| 11 | `bladder_wall` | solid | linear_other |
| 12 | `ovaries` | solid | linear_other |
| 13 | `uterus` | solid | linear_other |
| 14 | `testes` | solid | linear_other |
| 15 | `kidneys` | solid | linear_other |
| 16 | `pancreas` | solid | linear_other |
| 17 | `spleen` | solid | linear_other |
| 18 | `skin` | solid | linear_other |
| 19 | `muscle` | solid | linear_other |
| 20 | `adrenals` | solid | linear_other |
| 21 | `brain` | solid | linear_other |
| 22 | `surface_bone` | solid | linear_other |
| 23 | `thymus` | solid | linear_other |

---

## Procedimento de Atualização Científica

Para atualizar os parâmetros (ex: publicação do BEIR VIII):

1. Abra o arquivo `config/beir_hotspot_parameters.json` em um editor
2. Localize o órgão desejado
3. Altere os valores numéricos em `params`
4. Atualize o campo `_metadata.last_update` com a data atual
5. Reinicie a aplicação (o JSON é carregado a cada execução)

**Não é necessário** recompilar ou editar arquivos `.py`.

> **Atenção:** Alterar esses números muda a "física" do cálculo. Faça apenas com embasamento bibliográfico e documente a fonte no campo `_metadata.description`.
