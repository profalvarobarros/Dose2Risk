# Plano de Implementação: Modelo Temporal de Incidência BEIR V para Câncer de Mama (`breast_incidence_temporal`)

## 📌 Visão Geral

Substituir o modelo simplificado dependente da idade (`breast_age_dependent`) pelo modelo temporal de incidência de câncer de mama da Tabela 4E-4 do BEIR V (1990).

### Nota Histórico-Metodológica sobre Latência e Ajuste

Os coeficientes da Tabela 4E-4 foram estimados originalmente em análises epidemiológicas que admitiram latência mínima de 5 anos. Contudo, esta implementação adota estritamente a **regra de projeção do BEIR V** (latência operacional de 10 anos e idade atingida mínima de 25 anos), fundamentada na observação empírica de que **não foi observado excesso de risco de câncer de mama nos primeiros dez anos após a exposição**. Embora a literatura histórica de origem expresse dados epidemiológicos originais em Gy, o sistema Dose2Risk opera de forma padronizada e exclusiva em sievert (Sv), sem realizar qualquer conversão para Gy ou aplicação de fatores de ponderação.

### Principais Inovações do Novo Modelo

1. **Nome explícito do endpoint**: `breast_incidence_temporal` (distinguindo incidência de mortalidade).
2. **Latência operacional de 10 anos** e **idade atingida mínima de 25 anos** ($a < 25 \implies ERR = 0$).
3. **Unidade Canônica Interna**: Padronizada estritamente em sievert (Sv) para toda entrada, cálculo e metadados (`dose_value=dose_Sv`, `dose_unit="Sv"`, `dose_quantity="equivalent_dose"`, `target_tissue="breast"`). O valor `dose_value` representa estritamente a dose equivalente no tecido mamário extraída do campo `breast` do relatório HotSpot. É proibido fornecer TEDE, dose efetiva de corpo inteiro ou dose de outro órgão a este modelo. Exibições em mSv aplicam estritamente $1\text{ Sv} = 1000\text{ mSv}$ apenas na camada de apresentação visual.
4. **Tratamento Metodológico do Sexo Masculino (Não Aplicabilidade)**: Em alinhamento com a Tabela 4F-1 do BEIR V (que apresenta traços `-` para homens), o sexo masculino não produz risco zero ($0.0$), mas sim **Não Aplicável** (`None`, `applicable=False`, `non_applicability_reason="BEIR V breast incidence model was developed for females"`). O motor de agregação ignora/filtra resultados com `applicable=False`, sem convertê-los silenciosamente em zero.
5. **Rastreabilidade Efetiva da Dose (`source_dose_field`)**: O método `beir_v_risk` exige a declaração explícita do parâmetro `source_dose_field`. Se `source_dose_field != "breast"`, o sistema lança `ValueError`, vedando o uso acidental de `tede_sv` ou de outros órgãos.
6. **Validação Estrita no Schema JSON**: Campo `"sex"` estritamente obrigatório com `enum: ["female", "male"]` no schema de entrada do cenário, e o atributo `endpoint_type` no schema do modelo `breast_incidence_temporal` é fixado como a constante `"incidence"`.
7. **Ordem Operacional Estrita**:
$$\text{Validar Entradas, Sexo e Origem da Dose} \longrightarrow \text{Extração Estrita} \longrightarrow \text{Validação Semântica} \longrightarrow \text{Construir Metadados} \longrightarrow \text{Filtro Masculino (Não Aplicável)} \longrightarrow \text{Trava de Latência/Idade} \longrightarrow \text{Cálculo} \, ERR$$
8. **Leitura estrita de parâmetros** no Python (sem fallbacks silenciosos `.get(..., default)`).
9. **Integridade Completa de Metadados de Saída**: Inclui `dose_value`, `dose_unit`, `dose_quantity`, `target_tissue`, `source_dose_field="breast"`, `applicable` (booleano) e `non_applicability_reason` (quando aplicável).
10. **Separação de Exceções**:
   - `jsonschema.ValidationError`: Propriedades obrigatórias ausentes (incluindo `sex` ou `endpoint_type`) ou tipos incompatíveis no JSON.
   - `RiskParameterValidationError`: Falhas semânticas nos parâmetros do modelo (valores não finitos, $t_{ref,early} \ne t_{threshold,early}$, `latency <= 0`, etc.).
   - `InvalidSexError`: Sexo inválido no motor.
   - `KeyError`: Calculadora isolada sem chaves.
   - `EndpointMismatchError`: Tentativa de agregação heterogênea no índice CRI.
   - `ValueError`: Erros de tipo, valores operacionais não finitos ou `source_dose_field != "breast"`.
11. **Interrupção Obrigatória na Agregação**: Lançamento de `EndpointMismatchError` para proibir a soma de incidência com mortalidade na agregação no CRI, conforme definição adotada na tese.

---

## 📐 Formulação Matemática

$$ERR(\text{dose\_Sv}, e, t) = \text{dose\_Sv} \cdot \exp[BZ(e, t)] \quad (\text{para sex} = \text{"female"})$$

### Regra de Bloqueio por Idade e Latência (Feminino)
Se $t = a - e < \text{latency}\ (10\text{a})$ **ou** $a < \text{minimum\_attained\_age}\ (25\text{a})$:
$$ERR = 0.0$$

### Regra para Sexo Masculino
Se $\text{sex} = \text{"male"}$:
$$\text{Resultado} = \text{None} \quad (\text{applicable} = \text{False})$$

### Equação do Exponente $BZ(e, t)$

Para $a \ge 25$ e $t \ge 10$:

$$BZ(e, t) = \text{constant} + \text{coef\_young} \cdot I(e < \text{threshold\_young}) + \text{coef\_old} \cdot I(e \ge \text{threshold\_old}) + \text{coef\_log\_t} \cdot \ln\left(\frac{t}{\text{t\_ref}}\right) + \text{coef\_log\_t\_early} \cdot \ln\left(\frac{t}{\text{t\_ref\_early}}\right) \cdot I(t < \text{t\_threshold\_early})$$

Substituindo os coeficientes da Tabela 4E-4 do BEIR V:

$$BZ(e, t) = -0{,}73 + 1{,}49 \cdot I(e < 20) - 0{,}90 \cdot I(e \ge 40) - 1{,}28 \cdot \ln\left(\frac{t}{30}\right) + 6{,}67 \cdot \ln\left(\frac{t}{15}\right) \cdot I(t < 15)$$

---

## 📁 Arquivos Afetados

| Arquivo | Papel na Alteração |
| :--- | :--- |
| `config/beir_hotspot_parameters.json` | Configuração com o modelo `breast_incidence_temporal`, `"endpoint_type": "incidence"` e seus 12 parâmetros estritos. |
| `dose2risk/core/risk_calculator.py` | Implementação do modelo `breast_incidence_temporal` aceitando `source_dose_field`, ordem operacional estrita, validações semânticas internas, retorno `None` com `applicable=False` para sexo masculino, trava de idade $a < 25$ e exceção `InvalidSexError`. |
| `dose2risk/core/auditor.py` | Atualização da Auditoria Sombra para espelhar rigorosamente o modelo, checagem de `source_dose_field`, não aplicabilidade para sexo masculino e metadados em Sv. |
| `dose2risk/core/validator.py` | Atualização do Schema JSON para exigir `sex` como obrigatório, `endpoint_type="incidence"` como constante, proibir parâmetros não finitos e validar $t_{ref,early} == t_{threshold,early}$ via `RiskParameterValidationError`. |
| `dose2risk/core/exceptions.py` | Adição das classes de exceção `InvalidSexError`, `RiskParameterValidationError` e `EndpointMismatchError`. |
| `dose2risk/core/risk_aggregator.py` | Implementação centralizada de `aggregate_results`, ignorando itens com `applicable=False` e lançando `EndpointMismatchError` para endpoints heterogêneos. |
| `tests/unit/test_risk_calculator.py` | Matriz de testes unitários expandida (testes parametrizados para os 11 pontos da Tabela 4F-1, validação de `sex="male"` retornando `None`, validação de `source_dose_field != "breast"`, metadados em Sv nos 3 caminhos e exceções). |
| `tests/unit/test_auditor.py` | Testes de conformidade e comparação de ultra-alta precisão ($\text{rel}=1e-12$, $\text{abs}=1e-15$) entre Calculadora e Auditor. |
| `tests/unit/test_risk_aggregator.py` | Testes do filtro de não aplicabilidade (`applicable=False`) e bloqueio de agregação entre `incidence` e `mortality`. |
| `tests/integration/test_breast_dose_traceability.py` | Teste de rastreabilidade do campo `breast` do relatório HotSpot via `source_dose_field="breast"`, impedindo o uso de TEDE ou dose de outro órgão. |
| `docs/` / Tese | Atualização formal da documentação do Capítulo 2 e reprocessamento controlado do Capítulo 4 (respeitando a separação de endpoints no CRI, não aplicabilidade masculina e padronização em Sv). |

---

## 📋 Detalhamento das Fases de Implementação

### Fase 1: Atualização dos Parâmetros Globais (`beir_hotspot_parameters.json`)

- [ ] Atualizar o nó `configurations.breast.beir_v`:
  ```json
  "breast": {
    "beir_v": {
      "model_type": "breast_incidence_temporal",
      "endpoint_type": "incidence",
      "params": {
        "latency": 10,
        "minimum_attained_age": 25,
        "constant": -0.73,
        "coef_young": 1.49,
        "threshold_young": 20,
        "coef_old": -0.90,
        "threshold_old": 40,
        "coef_log_t": -1.28,
        "t_ref": 30,
        "coef_log_t_early": 6.67,
        "t_ref_early": 15,
        "t_threshold_early": 15
      }
    }
  }
  ```
- [ ] Remover totalmente as propriedades obsoletas `age_brackets` e `default_coef`.

### Fase 2: Ajuste no Motor de Cálculo e Metadados (`risk_calculator.py`)

- [ ] Criar/Importar exceções em `dose2risk/core/exceptions.py`:
  - `InvalidSexError`
  - `RiskParameterValidationError`
  - `EndpointMismatchError`
- [ ] Atualizar assinatura do método `beir_v_risk`:
  ```python
  def beir_v_risk(
      self,
      dose_Sv: float,
      age_exp: float,
      age_att: float,
      sex: str,
      beir_v_config: dict,
      source_dose_field: str,
  ):
  ```
- [ ] Implementar a **Ordem Operacional Estrita**:

  1. **Validar Entradas Operacionais, Sexo e Campo da Dose**:
     ```python
     operational_values = {
         "dose_Sv": dose_Sv,
         "age_exp": age_exp,
         "age_att": age_att,
     }

     for name, value in operational_values.items():
         if isinstance(value, bool) or not isinstance(value, (int, float)):
             raise ValueError(f"{name} deve ser numérico")
         if not math.isfinite(value):
             raise ValueError(f"{name} deve ser finito")

     if dose_Sv < 0:
         raise ValueError(f"Dose não pode ser negativa: {dose_Sv}")
     if age_exp < 0 or age_att < age_exp:
         raise ValueError(f"Idades inválidas: exposição={age_exp}, atingida={age_att}")
     if sex not in {"female", "male"}:
         raise InvalidSexError(f"Valor de sexo inválido: '{sex}'. Esperado 'female' ou 'male'.")
     if source_dose_field != "breast":
         raise ValueError(f"breast_incidence_temporal exige dose proveniente do campo 'breast', recebido: '{source_dose_field}'")
     ```

  2. **Extrair Estritamente os 12 Parâmetros** (lançar `KeyError` se algum parâmetro faltar na calculadora isolada):
     ```python
     latency = params["latency"]
     min_att_age = params["minimum_attained_age"]
     constant = params["constant"]
     coef_young = params["coef_young"]
     threshold_young = params["threshold_young"]
     coef_old = params["coef_old"]
     threshold_old = params["threshold_old"]
     coef_log_t = params["coef_log_t"]
     t_ref = params["t_ref"]
     coef_log_t_early = params["coef_log_t_early"]
     t_ref_early = params["t_ref_early"]
     t_threshold_early = params["t_threshold_early"]
     ```

  3. **Executar Validação Semântica dos Parâmetros** (lançar `RiskParameterValidationError` se houver inconsistência):
     - Validar que todos os 12 parâmetros são numéricos e finitos (`math.isfinite`), rejeitando explicitamente valores booleanos.
     - Validar `latency > 0`, `min_att_age > 0`, `t_ref > 0`, `t_ref_early > 0`, `threshold_young < threshold_old`.
     - Validar a **Regra de Continuidade do Nó**: `t_ref_early == t_threshold_early`.

  4. **Construir Metadados Completos da Execução**:
     ```python
     metadata = {
         "model_type": "breast_incidence_temporal",
         "endpoint_type": "incidence",
         "latency": latency,
         "minimum_attained_age": min_att_age,
         "dose_value": dose_Sv,
         "dose_unit": "Sv",
         "dose_quantity": "equivalent_dose",
         "target_tissue": "breast",
         "source_dose_field": source_dose_field,
         "applicable": True,
     }
     ```

  5. **Filtro Metodológico para Sexo Masculino (Não Aplicável)**:
     - Se `sex == 'male'`:
       - `metadata["applicable"] = False`
       - `metadata["non_applicability_reason"] = "BEIR V breast incidence model was developed for females"`
       - `eq_symbolic = "Modelo não aplicável ao sexo masculino"`
       - Retornar `(None, eq_symbolic, metadata)`

  6. **Trava de Latência e Idade Atingida Mínima (Feminino)**:
     - Se $t < \text{latency}$ ou $\text{age\_att} < \text{min\_att\_age}$:
       - `result = 0.0`
       - `eq_symbolic = f"ERR = 0 (t={t:.1f}a < latência={latency}a ou idade_att={age_att:.1f}a < min={min_att_age}a)"`
       - Retornar `(0.0, eq_symbolic, metadata)`

  7. **Cálculo de $BZ$ e $ERR$**:
     - $BZ = \text{constant}$
     - $+ \text{coef\_young}$ se $\text{age\_exp} < \text{threshold\_young}$
     - $+ \text{coef\_old}$ se $\text{age\_exp} \ge \text{threshold\_old}$
     - $+ \text{coef\_log\_t} \cdot \ln(t / \text{t\_ref})$
     - $+ \text{coef\_log\_t\_early} \cdot \ln(t / \text{t\_ref\_early})$ se $t < \text{t\_threshold\_early}$
     - $\text{result} = \text{dose\_Sv} \cdot \exp(BZ)$
     - Preencher `metadata['BZ'] = round(BZ, 6)` e `metadata['exp_BZ'] = round(math.exp(BZ), 6)`.

### Fase 3: Atualização da Auditoria Sombra (`auditor.py`)

- [ ] No método `_recalculo_sombra_v`:
  - Implementar a mesma assinatura aceitando `source_dose_field` e a validação `source_dose_field == "breast"`.
  - Replicar o retorno `None` com `applicable=False` para sexo masculino.
  - Registrar os metadados canônicos e o trace detalhado linha a linha.

### Fase 4: Validação Estrita e Semântica de Schema JSON (`validator.py`)

- [ ] Atualizar o Schema do Cenário de Entrada para tornar `sex` **obrigatório**:
  ```json
  "required": ["sex"],
  "properties": {
    "sex": {
      "type": "string",
      "enum": ["female", "male"]
    }
  }
  ```
- [ ] Atualizar o objeto `beir_v` especificamente para `breast_incidence_temporal`, tornando `model_type`, `endpoint_type` e `params` obrigatórios com `additionalProperties: false`.
- [ ] Na função `validate_risk_parameters`:
  - Se houver propriedades obrigatórias ausentes ou tipos incompatíveis $\to$ lança `jsonschema.ValidationError`.
  - Executar as validações semânticas em Python lançando `RiskParameterValidationError`.

### Fase 5: Atualização da Suíte de Testes Unitários

- [ ] Criar a constante de teste `CONFIG_MAMA_INCIDENCE_TEMPORAL` em `tests/unit/test_risk_calculator.py`.
- [ ] **Teste Parametrizado da Tabela 4F-1 do BEIR V (11 Pontos de Incidência em 0.1 Sv / 100 mSv)**:
  ```python
  @pytest.mark.parametrize("age_exp, t, expected_full, expected_published", [
      (10, 15, 0.5192568096701625, 0.52),
      (10, 25, 0.2700323532534538, 0.27),
      (10, 35, 0.17553831107550844, 0.18),
      (10, 45, 0.1272526967333536, 0.13),
      (25, 15, 0.11702628610230144, 0.12),
      (25, 25, 0.06085790853429468, 0.06),
      (25, 35, 0.039561535315995405, 0.04),
      (25, 45, 0.028679278187350762, 0.03),
      (45, 15, 0.0475793373213187, 0.05),
      (45, 25, 0.024742979165312696, 0.02),
      (45, 35, 0.016084519952239945, 0.02),
  ])
  def test_tabela_4f1_beir_v(calculadora, age_exp, t, expected_full, expected_published):
      dose_Sv = 0.1  # 0.1 Sv (equivalente a 100 mSv)
      err, _, metadata = calculadora.beir_v_risk(
          dose_Sv=dose_Sv, age_exp=age_exp, age_att=age_exp + t, sex='female',
          beir_v_config=CONFIG_MAMA_INCIDENCE_TEMPORAL, source_dose_field='breast'
      )
      assert err == pytest.approx(expected_full, rel=1e-9)
      assert round(err, 2) == expected_published
      assert metadata["dose_value"] == pytest.approx(0.1)
      assert metadata["dose_unit"] == "Sv"
      assert metadata["dose_quantity"] == "equivalent_dose"
      assert metadata["target_tissue"] == "breast"
      assert metadata["source_dose_field"] == "breast"
      assert metadata["applicable"] is True
  ```
- [ ] **Testes de Validação de Sexo e Não Aplicabilidade**:
  - Schema com sexo ausente $\to$ lança `jsonschema.ValidationError`.
  - Schema com `sex="femlae"` $\to$ lança `jsonschema.ValidationError`.
  - Chamada direta com `sex="femlae"` $\to$ lança `InvalidSexError`.
  - Chamada com `sex="male"` $\to$ retorna `(None, "Modelo não aplicável ao sexo masculino", metadata)` com `metadata["applicable"] is False`.
- [ ] **Teste de Validação da Origem da Dose (`source_dose_field`)**:
  - Chamada com `source_dose_field="tede_sv"` $\to$ lança `ValueError`.
  - Chamada com `source_dose_field="lung"` $\to$ lança `ValueError`.
  - Chamada com `source_dose_field="breast"` $\to$ executa com sucesso.
- [ ] **Testes de Metadados nos 3 Caminhos**:
  - Caso 1 (cálculo positivo): `applicable is True`, `source_dose_field == "breast"`.
  - Caso 2 (não aplicável para sexo masculino): `applicable is False`, `non_applicability_reason` preenchido.
  - Caso 3 (zero por latência/idade atingida): `applicable is True`, `ERR == 0.0`.
- [ ] **Testes Específicos Adicionais**:
  - Extrapolação `e=45, t=45, dose_Sv=0.1` $\implies ERR = 0.0116601$.
  - Início da validade `e=15, a=25, t=10, dose_Sv=0.1` $\implies ERR \approx 0.0583781$.
  - Continuidade temporal em $t=15$ ($t = 15 - 1e-9$ vs $t = 15.0 \implies \text{rel}=1e-8$).

### Fase 6: Validação Completa de Suíte e Regressão

- [ ] Executar a suíte de testes com `pytest`.
- [ ] Confirmar $100\%$ de aprovação sem regressões.

### Fase 7: Compatibilidade e Bloqueio de Agregação no CRI (`incidence` vs `mortality`)

- [ ] Na função `aggregate_results` (`dose2risk/core/risk_aggregator.py`):
  - **Filtrar itens não aplicáveis**: Ignorar silenciosamente itens com `applicable is False` para não somá-los nem tratá-los como zero.
  - **Bloqueio de endpoints heterogêneos**: Lançar `EndpointMismatchError` se houver tentativa de somar diretamente endpoints de incidência (`"incidence"`) e mortalidade (`"mortality"`) no índice CRI.
- [ ] Adicionar testes de agregação:
  ```python
  def test_risk_aggregator_ignores_non_applicable():
      results = [
          {"endpoint_type": "incidence", "value": 0.05, "applicable": True},
          {"endpoint_type": "incidence", "value": None, "applicable": False},
      ]
      assert aggregate_results(results) == pytest.approx(0.05)

  def test_risk_aggregator_raises_on_endpoint_mismatch():
      results = [
          {"endpoint_type": "incidence", "value": 0.05, "applicable": True},
          {"endpoint_type": "mortality", "value": 0.02, "applicable": True},
      ]
      with pytest.raises(EndpointMismatchError):
          aggregate_results(results)
  ```
- [ ] Registrar na documentação da tese a separação metodológica do risco de incidência de mama em relação à mortalidade dos demais órgãos na agregação no CRI.
- [ ] Reprocessar as Tabelas do Capítulo 4 aplicando formalmente essa diretriz metodológica.

---

## 🎯 Critérios de Aceite Finais

1. O campo `breast.beir_v.model_type` no JSON de parâmetros é `"breast_incidence_temporal"` e o `endpoint_type` é estritamente fixado como a constante `"incidence"`.
2. O schema do cenário exige o campo `"sex"` como obrigatório (`required: ["sex"]`) com `enum: ["female", "male"]`.
3. O objeto `beir_v` exige `model_type`, `endpoint_type` e `params`; todos os 12 parâmetros do modelo constam em `required`, rejeitam propriedades adicionais, valores não finitos e booleanos e são validados semanticamente.
4. A unidade canônica de entrada, cálculo e metadados é padronizada estritamente em sievert (Sv), gravando `dose_value=dose_Sv`, `dose_unit="Sv"`, `dose_quantity="equivalent_dose"`, `target_tissue="breast"` e `source_dose_field="breast"`. `dose_value` representa estritamente a dose equivalente no tecido mamário proveniente do campo `breast` do relatório HotSpot.
5. Chamadas com `source_dose_field != "breast"` lançam `ValueError`.
6. Chamadas com sexo fora de `{"female", "male"}` lançam `jsonschema.ValidationError` no schema e `InvalidSexError` na calculadora.
7. Chamadas com sexo masculino (`sex="male"`) retornam `(None, "Modelo não aplicável ao sexo masculino", metadata)` com `metadata["applicable"] = False` e `metadata["non_applicability_reason"] = "BEIR V breast incidence model was developed for females"`, desde que a configuração do modelo seja válida.
8. O motor de agregação (`risk_aggregator.py`) ignora itens com `applicable=False`, sem somá-los nem tratá-los como zero.
9. A ordem operacional de execução respeita rigorosamente: validação de sexo/entradas/origem da dose $\to$ extração estrita dos 12 parâmetros $\to$ validação semântica (`RiskParameterValidationError`) $\to$ gravação de metadados $\to$ filtro masculino (`applicable=False`) $\to$ trava de latência/idade mínima $\to$ cálculo $ERR = \text{dose\_Sv} \cdot \exp(BZ)$.
10. Os 11 pontos de incidência da Tabela 4F-1 do BEIR V para dose de $0{,}1\text{ Sv}$ ($100\text{ mSv}$) em mulheres são reproduzidos (precisão $\text{rel}=1e-9$ para a equação contínua e concordância após arredondamento para 2 casas decimais).
11. O ponto adicional de extrapolação ($e=45, t=45, \text{dose\_Sv}=0{,}1$) para mulheres retorna $ERR = 0{,}0116601$.
12. Avaliações femininas com tempo decorrido $t < 10$ anos retornam exatamente zero ($ERR = 0.0$).
13. Avaliações femininas com idade atingida $a < 25$ anos retornam exatamente zero ($ERR = 0.0$) mesmo com $t \ge 10$ anos.
14. O caso feminino de início da validade ($e=15, a=25, t=10, \text{dose\_Sv}=0{,}1$) retorna aproximadamente $ERR \approx 0{,}0583781$.
15. A transição no nó temporal $t=15$ é contínua ($\lim_{t \to 15^-} BZ(t) = BZ(15)$).
16. Os metadados gravados na saída nos 3 caminhos (cálculo positivo, sexo masculino não aplicável, zero por latência/idade mínima) refletem exclusivamente o modelo executado e o status de aplicabilidade.
17. Calculadora e Auditor Sombra concordam com tolerância de ponto flutuante (`rel=1e-12` e `abs=1e-15`).
18. Falhas estruturais no JSON lançam `jsonschema.ValidationError`; entradas operacionais inválidas lançam `ValueError`; falhas semânticas nos parâmetros lançam `RiskParameterValidationError`; e chaves ausentes na calculadora isolada lançam `KeyError`.
19. A agregação entre modelos de incidência e mortalidade na agregação no CRI lança obrigatoriamente `EndpointMismatchError`.
20. O teste de integração comprova que `dose_Sv` provém do campo `breast` via `source_dose_field="breast"`.
21. Toda a suíte de testes unitários e de integração (`pytest`) passa sem regressão.
