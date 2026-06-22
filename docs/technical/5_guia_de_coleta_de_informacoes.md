# Guia de Coleta de Informações para Uso do Sistema

Para utilizar o Dose2Risk com rigor científico, o pesquisador/usuário deve reunir informações específicas antes da execução. Este guia orienta onde obter cada dado.

---

## 1. Dados Dosimétricos (Obrigatório)

| Item | Descrição |
|------|-----------|
| **Dado Necessário** | Arquivos `.txt` de saída do HotSpot |
| **Software Fonte** | *HotSpot Health Physics Codes* (Lawrence Livermore National Laboratory) |
| **Versão Recomendada** | HotSpot 3.1.2 ou superior |

**Procedimento:**
1. Realize a simulação de dispersão no HotSpot ("General Plume")
2. Vá em `Output` > `Text Output`
3. Salve o arquivo como `.txt` (ex: `Output_Cenario_1.txt`)
4. **Atenção:** Garanta que a opção de incluir todos os órgãos ("Organ Dose") esteja marcada

**Upload:**
* **Via Web:** Formulário em `/upload` aceita múltiplos arquivos simultaneamente
* **Via CLI:** Passe o diretório com os arquivos via argumento `--input_dir`

---

## 2. Dados do Indivíduo (Obrigatório)

Estas informações definem os coeficientes epidemiológicos a serem selecionados.

| Parâmetro | Descrição | Restrição |
|-----------|-----------|-----------|
| **Idade na Exposição (`exp_age`)** | Idade (anos) no momento do acidente | ≥ 0 |
| **Idade Atingida (`att_age`)** | Idade atual do indivíduo | ≥ `exp_age` |
| **Sexo** | Para filtragem de resultados | M/F |

**Entrada via Interface Web:**
* Campos no formulário `form_idades.html`
* Seleção de sexo com checkboxes (pode processar ambos)

**Entrada via CLI:**
```bash
python run.py --exp_age 30 --att_age 40
```

---

## 3. Parâmetros do Modelo BEIR (Avançado)

Para alterar a metodologia (ex: usar coeficientes de um novo estudo):

| Fonte | Descrição |
|-------|-----------|
| BEIR Series | National Academy of Sciences |
| UNSCEAR | United Nations Scientific Committee |
| ICRP | International Commission on Radiological Protection |

**Procedimento de Atualização:**
1. Abra `config/beir_hotspot_parameters.json`
2. Localize o órgão e o modelo (`beir_vii` ou `beir_v`)
3. Altere os valores em `params` (ex: `beta`, `gamma`, `eta`)
4. Atualize `_metadata.last_update` com a data

> **Cuidado:** Alterar esses números muda a "física" do cálculo. Faça apenas com embasamento bibliográfico e documente a fonte.

---

## 4. Filtros de Processamento (Interface Web)

A interface web oferece filtros avançados que podem ser configurados:

| Filtro | Descrição | Padrão |
|--------|-----------|--------|
| **Sexo** | Processar apenas M, F ou ambos | Ambos |
| **Modelos** | Calcular ERR | ERR |
| **Órgãos** | Selecionar órgãos específicos | Todos |
| **Trava de Segurança** | Ignorar doses > 4 Sv | Ativado |
| **Mostrar suprimidos** | Incluir colunas de alta dose | Desativado |

**Localização:** Seção "Filtros Avançados" no formulário `form_idades.html`

---

## 5. Configurações de Ambiente (Opcional)

Para personalizar o comportamento do sistema:

| Variável | Descrição | Padrão |
|----------|-----------|--------|
| `FLASK_ENV` | Modo de execução | `production` |
| `PORT` | Porta do servidor web | `5000` |
| `SECRET_KEY` | Chave para sessões Flask | (gerada) |

**Arquivo:** `.env` (copiar de `.env.example`)

---

## Checklist Pré-Execução

- [ ] Arquivos HotSpot (.txt) preparados
- [ ] Idade na exposição conhecida
- [ ] Idade atual conhecida
- [ ] Filtros de processamento definidos
