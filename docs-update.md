# Plano de Implementação: Atualização da Documentação Técnica e Científica (`docs/`)

## Contexto e Objetivo
Recentemente, o sistema Dose2Risk passou por melhorias e alinhamentos críticos no pipeline de cálculo de risco, na auditoria sombra e na exportação de resultados. A documentação contida na pasta `docs/` precisa ser atualizada para refletir fielmente o comportamento atual do sistema, cobrindo as seguintes frentes:

1. **Formato de Saída CSV Legado (`docs/technical/4_arquivos_de_saida.md` e `docs/README.md`)**:
   - Esclarecer que o arquivo `3_calculated_risks_ERR...csv` mantém estritamente o cabeçalho e colunas padrão legados (`row_id;sex;age_at_exposure;attained_age;hotspot_organ;beir_VII_organ_equivalence;dose_Sv_...;model_...;ERR_...`).
   - Documentar que metadados estendidos (`model_type`, `endpoint_type`, `latency`, `minimum_attained_age`, `applicable`, `non_applicability_reason`) e os valores de CRI agregados são preservados exclusivamente no log de execução (`4_execution_log...log`) e nos relatórios em PDF.

2. **Isolamento de Metadados e Agregação do CRI por (Cenário, Sexo) (`docs/technical/1_fluxo_macro_do_sistema.md`)**:
   - Documentar a garantia de isolamento dos dicionários de metadados (`scenario_extra_params`) entre iterações de cenários, evitando a contaminação cruzada entre BEIR V e BEIR VII.
   - Detalhar a regra de agregação do CRI calculado separadamente para cada par `(cenário, sexo)`.

3. **Validação Estrita da Auditoria Sombra (`docs/technical/7_verificacao_e_validacao.md`)**:
   - Registrar a ordem de precedência da validação: checagem estrita dos 12 parâmetros obrigatórios antecede a verificação de aplicabilidade por sexo.
   - Detalhar o tratamento de não-aplicabilidade para sexos incompatíveis (ex: modelo de mama/útero/ovário para o sexo masculino) gerando mensagem explícita e `applicable = False`.

4. **Continuidade Matemática no Modelo BEIR V (`docs/technical/2_detalhamento_matematico.md` e `docs/scientific/analise_implementacao_beir.md`)**:
   - Documentar a fórmula de atenuação temporal do modelo `breast_incidence_temporal` e a garantia de continuidade matemática no ponto crítico $t = 15$ anos (onde o termo $\log(t/15)$ zera continuamente com tolerância $\le 10^{-12}$).

---

## Escopo das Modificações nos Arquivos

### 1. `docs/README.md`
- Atualizar a visão geral da estrutura da documentação.
- Adicionar notas explicativas sobre os arquivos de saída e os logs de auditoria.

### 2. `docs/technical/1_fluxo_macro_do_sistema.md`
- Atualizar a seção do pipeline de cálculo para destacar o isolamento de metadados por cenário.
- Descrever a agregação do CRI segregada por sexo e cenário.

### 3. `docs/technical/2_detalhamento_matematico.md`
- Adicionar o detalhamento da continuidade temporal no ponto $t = 15$ anos no modelo BEIR V de mama (`breast_incidence_temporal`).
- Documentar os critérios de precisão numérica ($10^{-12}$).

### 4. `docs/technical/4_arquivos_de_saida.md`
- Atualizar a especificação do arquivo `3_calculated_risks_ERR...csv` para o formato padrão legado.
- Detalhar a estrutura do arquivo `4_execution_log...log` com os metadados completos (`CALC_LOG`, `METADATA_footer`, razões de não-aplicabilidade e CRI).

### 5. `docs/technical/7_verificacao_e_validacao.md`
- Atualizar a seção de Auditoria Sombra destacando a ordem de validação (1. Validação de Parâmetros -> 2. Aplicabilidade por Sexo).
- Incluir a suíte de testes automatizados (`pytest`) com cobertura de 269+ testes.

### 6. `docs/scientific/analise_implementacao_beir.md`
- Refinar as especificações científicas da transição dinâmica BEIR V / BEIR VII no limiar de dose (4 Sv) e das fórmulas de atenuação de mama.

---

## Critérios de Aceite
1. Todos os 6 arquivos markdown especificados em `docs/` são atualizados e sincronizados com a versão mais recente do código fonte (`dose2risk/core/`).
2. A documentação descreve perfeitamente o cabeçalho e conteúdo do CSV `3_calculated_risks_ERR...csv` conforme o formato legado.
3. Não há inconsistências técnicas, científicas ou conceituais entre o código fonte (`risk_calculator.py`, `auditor.py`) e a documentação em `docs/`.
