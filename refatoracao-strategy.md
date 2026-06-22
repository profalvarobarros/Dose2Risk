# Plano de Refatoração: Calculadora de Risco (SOLID & Strategy)

## 1. Visão Geral
**Objetivo:** Refatorar a classe monolítica `CalculadoraRisco` (arquivo `risk_calculator.py`), aplicando o padrão de projeto *Strategy* e princípios SOLID (notadamente SRP e OCP), além de traduzir a nomenclatura de variáveis do inglês para o português de acordo com as regras do projeto.
**Arquivo Alvo:** `dose2risk/core/risk_calculator.py`
**Arquivos Adicionais Potenciais:** Criação de `dose2risk/core/estrategias_risco.py` e `dose2risk/core/utilitarios_auditoria.py`

## 2. Divisão de Tarefas e Agentes Recomendados

| Tarefa | Descrição | Agente Recomendado |
| :--- | :--- | :--- |
| **Arquitetura (Strategy)** | Criação da interface base e das classes de estratégia concreta (`ModeloBeirV`, `ModeloBeirVII`). | `backend-specialist` |
| **Desacoplamento** | Extração do gerador de Hash e Auditoria (`_calculate_file_hash`) para módulos utilitários separados. | `backend-specialist` |
| **Refatoração Principal** | Adequação da `CalculadoraDeRisco` (novo nome) para utilizar injeção das estratégias e remover o aninhamento excessivo. | `backend-specialist` |
| **Tradução e Nomenclatura** | Renomeação global de parâmetros (ex: `exposure_age` -> `idade_exposicao`, `cen` -> `cenario_exposicao`). | `clean-code` |
| **Testes e Verificação** | Assegurar que os refactors não quebram os 236 cenários de teste documentados no sistema. | `QA` / `test_runner` |

## 3. Fases da Implementação

### Fase 1: Padronização de Idioma e Separação de Utilitários
- Mover as dependências isoladas: Extrair funções puramente estruturais (ex: manipulação de hashes e validações indiretas) de dentro do motor de risco.
- Renomear a classe principal de `CalculadoraRisco` para `CalculadoraDeRisco`.
- Atualizar a nomenclatura dos parâmetros nas chamadas do orquestrador (`pipeline.py`) para os equivalentes em português (`idade_exposicao`, `idade_atual`).

### Fase 2: Implementação do Padrão Strategy
- Criar a interface abstrata/classe base `EstrategiaModeloDeRisco` com a assinatura de contrato obrigatório para o método `calcular_excesso_risco_relativo()`.
- Criar a classe concreta `EstrategiaModeloBeirVII` (baixas doses) encapsulando a atual lógica matemática de `beir_vii_risk`.
- Criar a classe concreta `EstrategiaModeloBeirV` (altas doses) encapsulando a atual lógica matemática de `beir_v_risk`.

### Fase 3: Refatoração do Motor Principal (Contexto)
- Ajustar a `CalculadoraDeRisco` para agir como o *Context* do padrão Strategy. O método de cálculo delegará a responsabilidade instanciando ou invocando a estratégia correta com base no limite estipulado (ex: 100 mSv).
- Eliminar as estruturas procedurais massivas de `if/else` relacionadas à biologia dentro do laço principal.
- **Otimização de Performance:** Substituir o uso do `df_doses.iterrows()` por operações mais eficientes nativas do Pandas, como `apply()` ou iteração sobre dicionários otimizados, diminuindo a carga de memória e I/O da iteração das células de dados.

### Fase 4: Validação
- Executar os testes unitários (`pytest`).
- Garantir a compatibilidade do sistema de geração de *logs* auditáveis (as strings simbólicas das equações devem continuar sendo emitidas pelas novas classes base).

## 4. Checklist de Verificação
- [ ] A classe principal perdeu responsabilidades irrelevantes ao cálculo puramente radiológico?
- [ ] O Princípio do Aberto/Fechado (OCP) foi cumprido, tornando fácil adicionar um possível `ModeloBeirVI` ou customizado futuramente através da injeção de novas estratégias?
- [ ] Todo o código de lógica matemática agora contém variáveis em `pt-br` no formato padrão (`snake_case`)?
- [ ] A *suite* de testes original atesta 100% de sucesso mesmo com a drástica mudança de arquitetura?
