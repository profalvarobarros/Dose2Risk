# Relatório de Análise do Sistema - Dose2Risk

## 1. Estado Atual

### 1.1. Architect (Estrutura e Performance)
- **Monólito no Cálculo:** A classe `CalculadoraRisco` concentra responsabilidades excessivas, incluindo validação estrutural, leitura de dados I/O (Pandas), regras de negócio estritas (BEIR V e VII), formatação de dados e logs de auditoria (God Object). O arquivo possui quase 900 linhas, o que fere o Princípio de Responsabilidade Única (SRP).
- **Violação do Princípio Aberto/Fechado (OCP):** O método `beir_v_risk` utiliza uma longa e frágil cadeia condicional (`if/elif`) para selecionar o modelo matemático adequado (leucemia, mama, tireoide, digestivo). A inclusão de um novo modelo exigiria modificações diretas no código central.
- **Gargalo de Performance:** O uso de `df_doses.iterrows()` no método `calculate()` é considerado um *anti-pattern* grave no ecossistema de manipulação de dados em Python. Iterar por linhas em dataframes causa um *overhead* massivo, já que o Pandas e o Numpy são otimizados para cálculos vetorizados.
- **Acoplamento do Pipeline:** O orquestrador `HotspotPipeline` tem os nomes dos arquivos de saída e fluxos excessivamente acoplados, dificultando a implementação de testes em isolamento e extensões de funcionalidade.

### 1.2. Technical Writer (Semântica e Documentação)
- **Inconsistência de Idioma e Nomenclatura:** O código mistura o idioma inglês nas variáveis (`exposure_age`, `current_age`, `model_type`, `latency`) com a classe e funções parcialmente em português (`CalculadoraRisco`). As diretrizes do projeto ditam uso universal do português do Brasil.
- **Nomenclatura Obscura e Abreviada:** Variáveis matemáticas como `cen` (cenário), `eq_s` (equação), `e_star` ou `term_exp_inner` carecem de semântica clara e descritiva.
- **Lacunas na Documentação (README/LEIAME):** Funcionalidades cruciais que impactam a análise científica não estão explícitas. Exemplos notórios:
  - O corte rígido de transição entre modelos BEIR VII e V fixado em `100 mSv`.
  - A regra de supressão automática de dados ("corte de segurança") para exposições acima de `4000 mSv` (`4 Sv`), que são silenciosamente ignoradas ou catalogadas como `N/A`.

### 1.3. QA (Lógica, Fluxo de Dados e Validação)
- **Tratamento de Exceções Genérico:** O sistema abusa de blocos `except Exception as e`, omitindo a real origem de falhas (como problemas de tipagem, falha na conversão para `float` nos dados da linha ou problemas de I/O em arquivos inexistentes).
- **Fragilidade em Filtros na Interface:** Se a interface enviar o objeto `selected_organs` como uma lista vazia, a validação `if organ not in selected_organs: continue` vai descartar absolutamente todas as linhas, processando um relatório inútil em vez de validar a regra de negócio na própria submissão do formulário.
- **Decodificação Instável:** Em `routes.py`, no método `validar_arquivo_hotspot`, o uso de `.decode('utf-8', errors='ignore')` pode mascarar arquivos com a codificação do Windows ou truncar silenciosamente caracteres importantes, validando arquivos corrompidos.
- **Recuperação de Erro no Schema:** Se o arquivo de parâmetros JSON for malformado, o `validator.py` lança uma exceção `ValidationError` do jsonschema, porém o backend não lida graciosamente com isso ao avisar a interface de forma inteligível qual campo continha o erro.

---

## 2. Refatoração de Código

As seguintes ações devem ser priorizadas para alinhamento com as boas práticas:

### Sugestões Estruturais (Design Patterns)
1. **Padrão Strategy para Risco Radiológico:** Criar uma classe abstrata `EstrategiaDeModelo` e herdar as lógicas para `ModeloBeirV` e `ModeloBeirVII`. A seleção deve ser feita dinamicamente sem poluir a classe de cálculo.
2. **Vetorização Matemática:** Substituir completamente o `df_doses.iterrows()`. Utilizar os métodos `.apply(axis=1)` nativos do Pandas ou matrizes NumPy com `np.where(dose < 0.1, calc_vii, calc_v)` para computar todo o dataset de forma paralela.
3. **Injeção de Dependências:** O logger de auditoria e a função de hash (`_calculate_file_hash`) não pertencem ao motor de cálculo de risco. Devem ser movidos para módulos de utilidades (`utilitarios_auditoria.py`).

### Sugestões de Nomenclatura e Padronização
Aplicar o idioma português estrito seguindo as convenções visuais (*snake_case* e *PascalCase*):
- `CalculadoraRisco` -> `CalculadoraDeRisco`
- `exposure_age` e `current_age` -> `idade_exposicao` e `idade_atual`
- `beir_vii_risk` -> `calcular_excesso_risco_relativo_beir_vii`
- `dose_Sv` -> `dose_em_sieverts`
- `e_star` -> `idade_efetiva_ajustada`
- `cen` -> `cenario_avaliado`

### Sugestões de Qualidade (QA)
- **Validação Antecipada (Fail-Fast):** Validar os filtros assim que são obtidos no método `/processar`. Se o usuário não selecionar nenhum órgão, avisar no frontend ou definir o `fallback` padrão adequadamente.
- **Exceptions Tipadas:** Trocar os `Exception` gerais por `ValueError`, `FileNotFoundError` ou customizadas (`ValidacaoJsonInvalidaErro`), melhorando a capacidade de triagem dos logs.

---

## 3. Atualização de Documentação

Recomenda-se adicionar a seguinte seção explicativa ao documento `LEIAME.md` (e correlatos) para documentar explicitamente o fluxo de transição híbrida e a supressão de doses extremas:

```markdown
### Funcionamento do Algoritmo Híbrido (BEIR V / VII) e Limites de Dose

O sistema aplica uma estratégia adaptativa para o cálculo de risco oncológico (Excesso de Risco Relativo - ERR), avaliando dinamicamente cada cenário de exposição com base na dose absorvida registrada na matriz computacional:

* **Regime de Baixa Dose (Abaixo de 100 mSv):** O algoritmo utiliza o modelo do **BEIR VII Fase 2**, otimizado para predições estocásticas em doses ambientais. Aplica-se automaticamente o Fator de Eficácia de Dose e Taxa de Dose (DDREF).
* **Regime de Alta Dose (Igual ou acima de 100 mSv):** O sistema transita para as formulações (lineares-quadráticas ou lineares segmentadas) originárias do **BEIR V**, mitigando o risco de subestimação matemática frente a danos biológicos massivos.
* **Corte de Segurança Clínica (> 4 Sv):** Exposições que ultrapassam os 4000 mSv (4 Sieverts) ativam o regime agudo da radiação (efeitos determinísticos severos, frequentemente com letalidade). O sistema ignora intencionalmente o cálculo estocástico (risco futuro de câncer) nesses limites, categorizando a célula como não-aplicável (`N/A`) no log, visto que o limiar de sobrevivência dita o atendimento primário.

### Supressão de Dados e Filtros Visuais
Para garantir que os relatórios sejam fáceis de interpretar, a aplicação oferece recursos de filtro:
- Cenários em que 100% dos eventos excedem os 4 Sieverts podem ser ocultados caso a métrica visual de alta intensidade seja desabilitada.
- As análises podem ser fragmentadas dinamicamente entre sexos, minimizando matrizes nulas, especialmente em modelos hormônio-dependentes.
```
