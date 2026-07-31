import math
import logging
import os
import json
from typing import Tuple, Dict, Any, Optional, Union
import pandas as pd
from datetime import datetime
import hashlib
import platform
import getpass
import sys
from dose2risk.core.validator import validate_risk_parameters
from dose2risk.core.reporter import ValidationReporter
from dose2risk.core.risk_aggregator import aggregate_results
from dose2risk.core.exceptions import (
    InvalidSexError,
    RiskParameterValidationError,
    EndpointMismatchError
)


class CalculadoraRisco:
    """
    Motor computacional para estimativa de Risco Radiológico Biológico.

    Esta classe implementa os algoritmos de cálculo de Excesso de Risco Relativo (ERR),
    baseando-se nos relatórios científicos BEIR.

    Arquitetura Híbrida:
    --------------------
    O sistema decide dinamicamente qual modelo matemático aplicar para cada célula de cálculo
    (combinação de Órgão Específico vs. Cenário de Exposição), baseado na dose absorvida:
    
    1. **Modelo BEIR VII (Fase 2):** Aplicado para doses baixas (< 100 mSv). Ideal para exposições ambientais.
       Incorpora o fator de redução DDREF e dependências complexas de idade.
    2. **Modelo BEIR V (1990):** Aplicado para doses altas (>= 100 mSv) ou acidentais.
       Utiliza modelos lineares-quadráticos robustos para regimes de alta taxa de dose.

    Outras Responsabilidades:
    -------------------------
    - Leitura e fusão de dados de entrada (Doses) com parâmetros biológicos (Coeficientes de Risco).
    - Mapeamento de anatomia do HotSpot para órgãos epidemiológicos do BEIR.
    - Geração de Logs de Auditoria detalhados para rastreabilidade matemática.
    - Formatação de saída em CSV científico.
    """
    def __init__(self, input_csv: str, params_file: str, output_folder: str, exposure_age: float, current_age: float, model: str = 'auto', timestamp: Optional[str] = None, filters: Dict[str, Any] = None) -> None:
        """
        Inicializa a Calculadora de Risco.

        Args:
            input_csv (str): Caminho para o CSV transposto contendo as doses.
            params_file (str): Caminho para o arquivo JSON de configurações dos modelos BEIR.
            output_folder (str): Diretório para salvar os arquivos de resultado.
            exposure_age (float): Idade na exposição.
            current_age (float): Idade atual (na avaliação).
            model (str, optional): 'auto', 'vii' (BEIR VII), ou 'v' (BEIR V). Padrão é 'auto'.
            timestamp (str, optional): String de data/hora personalizada para nomeação de arquivos.
            filters (dict, optional): Filtros de processamento (sexo, órgãos, colunas, limite 4Sv).
        """
        self.input_csv = input_csv
        self.params_file = params_file
        self.output_folder = output_folder
        self.exposure_age = exposure_age
        self.current_age = current_age
        self.model = model
        self.timestamp = timestamp
        self.filters = filters if filters else {}

    def beir_vii_risk(self, beta: float, gamma: float, eta: float, dose_Sv: float, age_exp: float, age_att: float, model_type: str, latency: float, ddref: float, beta_M: Any, beta_F: Any, theta: Any, delta: Any, phi: Any, e_star: float, organ: Optional[str] = None, scenario: Optional[str] = None, sex: Optional[str] = None) -> Tuple[float, str]:
        """
        Calcula o Excesso de Risco Relativo (ERR) utilizando o formalismo matemático do relatório BEIR VII (Fase 2).

        Este método resolve as equações diferenciais parametrizadas para estimar o risco estocástico de indução
        de câncer em regimes de baixa transferência linear de energia (LET) e baixas doses.

        O modelo distingue fundamentalmente entre cânceres sólidos e leucemia devido às diferenças na
        cinética biológica e dependência temporal da indução.

        Parâmetros Matemáticos:
        -----------------------
        beta (float): Coeficiente angular primário de risco (slope factor), dependente do sexo e do tipo de câncer.
        gamma (float): Coeficiente de modificação exponencial pela idade na exposição (sensibilidade etária).
        eta (float): Expoente de decaimento ou incremento do risco em função da idade atingida (efeito temporal).
        dose_Sv (float): Dose absorvida equivalente em Sieverts (Sv).
        age_exp (float): Idade do indivíduo no momento da exposição à radiação.
        age_att (float): Idade atual (attained age) para a qual o risco está sendo projetado.
        model_type (str): Tipo do modelo a ser aplicado ('solid' para tumores sólidos ou 'leukemia' para leucemias).
        latency (float): Período de latência biológica mínima (anos) antes que o risco se manifeste.
        ddref (float): Fator de Eficácia de Dose e Taxa de Dose (Dose and Dose-Rate Effectiveness Factor).
                       Utilizado para reduzir o risco estimado linearmente em casos de baixas doses/taxas.
        e_star (float): Variável auxiliar de idade efetiva na exposição, ajustada para modelar a penalidade
                        de risco aumentada em exposições durante a infância e adolescência (geralmente (age_exp - 30)/10).
        theta, delta, phi (Any): Parâmetros específicos para a equação complexa de Leucemia (modelo linear-quadratico modificado).

        Retorna:
        --------
        Tuple[float, str]
            - excess (float): O valor calculado do Excesso de Risco Relativo (ERR) adimensional.
            - eq_symbolic (str): A representação simbólica da equação utilizada, essencial para auditoria e validação.
        """
        try:
            # ---------------------------------------------------------
            # Variáveis Auxiliares de Cálculo
            # a: Idade atingida (attained age)
            # D: Dose absorvida (Sieverts)
            # t: Tempo decorrido desde a exposição (anos)
            # ---------------------------------------------------------
            a = age_att
            D = dose_Sv
            t = age_att - age_exp
            
            # Validação do Período de Latência
            # Se o tempo decorrido for menor que a latência biológica do câncer, o risco é nulo.
            if t < latency:
                 return 0.0, f"ERR = 0 (Tempo decorrido {t:.1f} < Latência {latency})"

            # ---------------------------------------------------------
            # Ramo 1: Modelo para Cânceres Sólidos
            # Utiliza uma dependência exponencial da idade de exposição e 
            # uma dependência de potência da idade atingida.
            # ---------------------------------------------------------
            if model_type == 'solid':
                # Representação simbólica para auditoria matemática
                eq_symbolic = "ERR = beta * dose_Sv * exp(gamma * e_star) * (age_after / 60)^eta / ddref"
                
                # Cálculo termo a termo para precisão numérica
                term_exp = math.exp(gamma * e_star)       # Fator de sensibilidade à idade de exposição
                term_age = pow(a / 60, eta)               # Fator de evolução com a idade atingida
                
                # O ERR bruto é calculado linearmente com a dose e ajustado pelos termos temporais
                err_calc = beta * D * term_exp * term_age
                
                # Aplicação do DDREF para correção de baixa dose/taxa de dose
                excess = err_calc / ddref 

            # ---------------------------------------------------------
            # Ramo 2: Modelo para Leucemia
            # Utiliza um modelo linear-quadrático (D + theta*D^2) com 
            # dependência temporal complexa (log do tempo desde exposição).
            # ---------------------------------------------------------
            else:
                # Representação simbólica da equação complexa de Leucemia
                eq_symbolic = "ERR = beta * dose_Sv * (1 + theta * dose_Sv) * exp(gamma * e_star + delta * log(time_since_exposure/25) + phi * e_star * log(time_since_exposure/25))"
                
                if t <= 0:
                     excess = 0.0
                else:
                    # Termos de ajuste temporal logarítmico
                    log_t_25 = math.log(t / 25)
                    
                    # Expoente composto que combina idade na exposição e tempo decorrido
                    term_exp_inner = gamma * e_star + delta * log_t_25 + phi * e_star * log_t_25
                    term_exp = math.exp(term_exp_inner)
                    
                    # Cálculo final combinando componente linear-quadrática da dose com o termo temporal
                    # Nota: Leucemias geralmente não aplicam DDREF da mesma forma que sólidos no BEIR VII,
                    # pois a curvatura já é tratada pelo termo quadrático (theta).
                    excess = beta * D * (1 + theta * D) * term_exp

            return excess, eq_symbolic

        except Exception as error:
            logging.error(f"Erro crítico no cálculo BEIR VII: {error}")
            return float('nan'), f"Erro de Execução: {error}"

    def beir_v_risk(
        self,
        dose_Sv: float,
        age_exp: float,
        age_att: float,
        sex: str,
        beir_v_config: Dict[str, Any],
        source_dose_field: str,
    ) -> Tuple[Optional[float], str, Dict[str, Any]]:
        """
        Calcula o Excesso de Risco Relativo (ERR) utilizando os modelos do Relatório BEIR V (1990).

        Suporta o modelo temporal de incidência de mama (breast_incidence_temporal) da Tabela 4E-4 do BEIR V,
        com validação operacional estrita, 12 parâmetros semânticos, não aplicabilidade para homens (None)
        e metadados padronizados em Sievert (Sv).
        """
        try:
            model_type = beir_v_config.get('model_type', 'linear_other')
            params = beir_v_config.get('params', {})
            extra_params = {}

            # -------------------------------------------------------------------------
            # 1. MODELO TEMPORAL DE INCIDÊNCIA DE MAMA (BEIR V, Tabela 4E-4)
            # -------------------------------------------------------------------------
            if model_type == 'breast_incidence_temporal':
                # 1. Validar Entradas Operacionais, Sexo e Origem da Dose
                operational_values = {
                    "dose_Sv": dose_Sv,
                    "age_exp": age_exp,
                    "age_att": age_att,
                }
                for name, val in operational_values.items():
                    if isinstance(val, bool) or not isinstance(val, (int, float)):
                        raise ValueError(f"{name} deve ser numérico")
                    if not math.isfinite(val):
                        raise ValueError(f"{name} deve ser finito")

                if dose_Sv < 0:
                    raise ValueError(f"Dose não pode ser negativa: {dose_Sv}")
                if age_exp < 0 or age_att < age_exp:
                    raise ValueError(f"Idades inválidas: exposição={age_exp}, atingida={age_att}")
                if sex not in {"female", "male"}:
                    raise InvalidSexError(f"Valor de sexo inválido: '{sex}'. Esperado 'female' ou 'male'.")
                if source_dose_field != "breast":
                    raise ValueError(f"breast_incidence_temporal exige dose proveniente do campo 'breast', recebido: '{source_dose_field}'")

                # 2. Extração Estrita dos 12 Parâmetros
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

                # 3. Executar Validação Semântica dos Parâmetros
                param_dict = {
                    "latency": latency, "minimum_attained_age": min_att_age, "constant": constant,
                    "coef_young": coef_young, "threshold_young": threshold_young, "coef_old": coef_old,
                    "threshold_old": threshold_old, "coef_log_t": coef_log_t, "t_ref": t_ref,
                    "coef_log_t_early": coef_log_t_early, "t_ref_early": t_ref_early, "t_threshold_early": t_threshold_early
                }
                for p_name, p_val in param_dict.items():
                    if isinstance(p_val, bool) or not isinstance(p_val, (int, float)):
                        raise RiskParameterValidationError(f"Parâmetro '{p_name}' deve ser numérico e não booleano.")
                    if not math.isfinite(p_val):
                        raise RiskParameterValidationError(f"Parâmetro '{p_name}' deve ser finito.")

                if latency <= 0 or min_att_age <= 0 or t_ref <= 0 or t_ref_early <= 0:
                    raise RiskParameterValidationError("Parâmetros de latência, idade mínima e referência devem ser maiores que zero.")
                if threshold_young >= threshold_old:
                    raise RiskParameterValidationError("threshold_young deve ser menor que threshold_old.")
                if t_ref_early != t_threshold_early:
                    raise RiskParameterValidationError(f"Regra de continuidade violada: t_ref_early ({t_ref_early}) != t_threshold_early ({t_threshold_early}).")

                # 4. Construir Metadados Completos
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

                # 5. Restrição por sexo masculino (Não Aplicável)
                if sex == "male":
                    metadata["applicable"] = False
                    metadata["non_applicability_reason"] = "BEIR V breast incidence model was developed for females"
                    return None, "Modelo não aplicável ao sexo masculino", metadata

                # 6. Trava de Latência e Idade Atingida Mínima (Feminino)
                t = age_att - age_exp
                if t < latency or age_att < min_att_age:
                    eq_symbolic = f"ERR = 0 (t={t:.1f}a < latência={latency}a ou idade_att={age_att:.1f}a < min={min_att_age}a)"
                    return 0.0, eq_symbolic, metadata

                # 7. Cálculo de BZ e ERR
                BZ = constant
                if age_exp < threshold_young:
                    BZ += coef_young
                if age_exp >= threshold_old:
                    BZ += coef_old
                BZ += coef_log_t * math.log(t / t_ref)
                if t < t_threshold_early:
                    BZ += coef_log_t_early * math.log(t / t_ref_early)

                result = dose_Sv * math.exp(BZ)
                metadata["BZ"] = round(BZ, 6)
                metadata["exp_BZ"] = round(math.exp(BZ), 6)
                eq_symbolic = f"ERR = {dose_Sv:.6f} * exp({BZ:.6f})"
                return result, eq_symbolic, metadata

            D = dose_Sv
            t = age_att - age_exp
            
            # Verificação de segurança temporal
            if t < 0: 
                return 0.0, "ERR = 0 (Tempo de projeção negativo)", {}

            eq_symbolic = ""
            result = 0.0

            # -------------------------------------------------------------------------
            # 2. LEUCEMIA (Modelo Linear-Quadrático com Janelas Temporais)
            # -------------------------------------------------------------------------
            if model_type == 'leukemia_lq':
                ALPHA2 = params.get('alpha2', 0.243)
                ALPHA3 = params.get('alpha3', 0.271)
                extra_params['ALPHA2'] = ALPHA2
                extra_params['ALPHA3'] = ALPHA3
                
                time_windows = params.get('time_windows', [])
                beta = -999.0

                selected_block = None
                for block in time_windows:
                    if age_exp <= block.get('max_age_exposure', 999):
                        selected_block = block
                        break
                
                if selected_block:
                    beta = selected_block.get('fallback_beta', -999.0)
                    for interval in selected_block.get('intervals', []):
                        if t <= interval['max_years_since']:
                            beta = interval['beta']
                            break
                
                if not time_windows:
                   if age_exp <= 20:
                        if t <= 15: beta = 4.885
                        elif t <= 25: beta = 2.380
                        else: beta = -999.0
                   else: 
                        if t <= 25: beta = 2.367
                        elif t <= 30: beta = 1.638
                        else: beta = -999.0
                
                extra_params['Internal_Beta_V'] = beta
                
                if beta == -999.0:
                    result = 0.0
                    eq_symbolic = "ERR = 0 (Janela de tempo de risco para Leucemia excedida)"
                else:
                    eq_symbolic = f"ERR = ({ALPHA2:.3f} * dose_Sv + {ALPHA3:.3f} * dose_Sv^2) * exp({beta:.3f})"
                    term_quad = (ALPHA2 * D + ALPHA3 * D**2)
                    term_exp = math.exp(beta)
                    result = term_quad * term_exp

            # -------------------------------------------------------------------------
            # 3. MAMA (Modelo Legado Dependente da Idade)
            # -------------------------------------------------------------------------
            elif model_type == 'breast_age_dependent':
                if sex != 'female': 
                    result = 0.0
                    eq_symbolic = "ERR = 0 (Risco de Câncer de Mama aplicável apenas para sexo feminino neste modelo)"
                else:
                    brackets = params.get('age_brackets', [])
                    coef = params.get('default_coef', 0.1)
                    
                    for b in brackets:
                        if age_exp < b['max_age']:
                            coef = b['coef']
                            break
                    
                    extra_params['Internal_Coef_V'] = coef
                    eq_symbolic = f"ERR = {coef} * dose_Sv" 
                    result = coef * D

            # -------------------------------------------------------------------------
            # 4. TIREOIDE (Alta Sensibilidade Infantil)
            # -------------------------------------------------------------------------
            elif model_type == 'thyroid_age_dependent':
                threshold = params.get('threshold_age', 18)
                c_young = params.get('coef_young', 7.5)
                c_adult = params.get('coef_adult', 0.5)
                
                coef = c_young if age_exp < threshold else c_adult
                extra_params['Internal_Coef_V'] = coef
                
                eq_symbolic = f"ERR = {coef} * dose_Sv"
                result = coef * D

            # -------------------------------------------------------------------------
            # 5. MODELOS LINEARES GERAIS (Digestivo, Respiratório, Outros)
            # -------------------------------------------------------------------------
            elif model_type in ['linear', 'linear_digestive', 'linear_other']:
                raw_coef = params.get('coef')
                
                if isinstance(raw_coef, dict):
                    sex_key = 'M' if sex == 'male' else 'F'
                    coef = raw_coef.get(sex_key, 0.0)
                else:
                    coef = float(raw_coef)
                
                extra_params['Internal_Coef_V'] = coef

                eq_symbolic = f"ERR = {coef} * dose_Sv"
                result = coef * D

            else:
                 result = 0.0
                 eq_symbolic = f"Modelo Desconhecido ou Não Implementado ({model_type})"

            return result, eq_symbolic, extra_params

        except (InvalidSexError, RiskParameterValidationError, ValueError, KeyError):
            raise
        except Exception as e:
            logging.error(f"Exceção no cálculo BEIR V para o modelo {model_type}: {e}")
            return float('nan'), f"Erro Interno: {e}", {}

    def _calculate_file_hash(self, filepath: str) -> str:
        """
        Calcula o hash SHA-256 de um arquivo para garantir integridade e não-repúdio.
        
        Args:
            filepath (str): Caminho absoluto do arquivo.
            
        Returns:
            str: Hash SHA-256 hexadecimal.
        """
        sha256_hash = hashlib.sha256()
        try:
            with open(filepath, "rb") as f:
                # Leitura em blocos de 4K para eficiência de memória
                for byte_block in iter(lambda: f.read(4096), b""):
                    sha256_hash.update(byte_block)
            return sha256_hash.hexdigest()
        except Exception:
            return "HASH_ERROR_OR_FILE_NOT_FOUND"

    def calculate(self):
        """
        Método Orquestrador (Mestre) do fluxo de cálculo de risco.

        Este método gerencia todo o pipeline de processamento, desde a ingestão de dados
        até a exportação dos resultados finais e auditoria.

        Fluxo de Execução:
        ------------------
        1. **Inicialização**: Prepara diretórios de saída e configura o sistema de logging dedicado.
        2. **Ingestão**: Carrega a matriz de doses (CSV) e os parâmetros biológicos (JSON).
        3. **Iteração Matricial**: Percorre cada Célula de Cálculo (Combinação única de Orgão x Cenário x Sexo).
        4. **Tomada de Decisão (Switch de Modelo)**:
           - Analisa a dose absorvida na célula.
           - Se Dose < 100 mSv: Seleciona Modelo BEIR VII (Baixa Dose).
           - Se Dose >= 100 mSv: Seleciona Modelo BEIR V (Alta Dose).
        5. **Computação**: Executa o cálculo de ERR (Excesso de Risco Relativo).
        6. **Auditoria**: Registra um LOG granular detalhando qual equação e parâmetros foram usados para CADA ponto de dado.
        7. **Exportação**: Consolida os resultados em um DataFrame Pandas e exporta para CSV formatado.

        Exceções:
        ---------
        Erros durante o processamento de uma linha específica são logados, mas tentam não interromper
        o processo global a menos que sejam críticos (ex: falha de I/O).
        """
        try:
            os.makedirs(self.output_folder, exist_ok=True)
            ts = self.timestamp if self.timestamp else datetime.now().strftime("%Y%m%d%H%M%S")
            base_filename = f"3_calculated_risks_ERR_ee{int(self.exposure_age)}_ea{int(self.current_age)}_{ts}"
            base_log = f"4_execution_log_ee{int(self.exposure_age)}_ea{int(self.current_age)}_{ts}"
            
            out_csv = os.path.join(self.output_folder, base_filename + ".csv")
            out_log = os.path.join(self.output_folder, base_log + ".log")

            # Configuração de Log
            logger = logging.getLogger()
            for handler in logger.handlers[:]:
                handler.close()
                logger.removeHandler(handler)
            
            file_handler = logging.FileHandler(out_log, mode='w', encoding='utf-8')
            file_handler.setLevel(logging.INFO)
            # Removemos a formatação de mensagem padrão para permitir payload JSON puro no campo 'message'
            # O timestamp e levelname ainda são úteis fora do JSON para grep rápido
            formatter = logging.Formatter('%(asctime)s | %(levelname)s | %(message)s')
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
            logger.setLevel(logging.INFO)
            
            # ---------------------------------------------------------------------
            # HEADER DE AUDITORIA (Integridade e Ambiente)
            # ---------------------------------------------------------------------
            input_hash = self._calculate_file_hash(self.input_csv)
            params_hash = self._calculate_file_hash(self.params_file)
            
            audit_header = {
                "Event": "EXECUTION_START",
                "Timestamp_ISO": datetime.now().isoformat(),
                "Environment": {
                    "User": getpass.getuser(),
                    "Host": platform.node(),
                    "OS": platform.system(),
                    "Python_Version": sys.version.split()[0]
                },
                "Inputs_Integrity": {
                    "Dose_Matrix_CSV": self.input_csv,
                    "Dose_Matrix_Hash_SHA256": input_hash,
                    "Params_JSON": self.params_file,
                    "Params_JSON_Hash_SHA256": params_hash
                },
                "Configuration": {
                    "Exposure_Age": self.exposure_age,
                    "Attained_Age": self.current_age,
                    "Model_Override": self.model
                }
            }
            logging.info(f"METADATA_HEADER: {json.dumps(audit_header, ensure_ascii=False)}")
            
            try:
                if not os.path.exists(self.input_csv):
                   logging.error(f"Arquivo de entrada não encontrado: {self.input_csv}")
                   return
    
                df_doses = pd.read_csv(self.input_csv, sep=';', decimal='.')
                
                # Carregar Parâmetros JSON
                with open(self.params_file, 'r') as f:
                    config_data = json.load(f)
                
                # Validação de Schema (Audit REC-01) - Fail Fast
                validate_risk_parameters(config_data)
                
                risk_configs = config_data.get('configurations', {})

                # Tratamento e Renomeação
                if 'organ/stabiliy_class_dose_class_distance_km' in df_doses.columns:
                    df_doses = df_doses.rename(columns={'organ/stabiliy_class_dose_class_distance_km': 'organ'})
                else:
                    logging.error("Coluna 'organ/stabiliy_class_dose_class_distance_km' não encontrada.")
                    return

                scenarios = [c for c in df_doses.columns if c not in ['organ', 'row_id']]
                final_rows = []
                
                # Não fazemos mais merge com CSV. Iteramos e buscamos no dict.

                # Extração de Filtros
                selected_organs = self.filters.get('organs') # Se None, processa todos?
                selected_sexes = self.filters.get('sexes', ['M', 'F'])
                selected_models = self.filters.get('models', ['ERR'])
                show_4sv = self.filters.get('show_4sv', True)

                # Tracking para Supressão de Colunas (>4Sv)
                # Dicionário: { 'cenario_X': {'total': 0, 'high_dose': 0} }
                scenario_stats = {c: {'total': 0, 'high_dose': 0} for c in scenarios}

                for sex_code in ['M', 'F']:
                    sex = 'male' if sex_code == 'M' else 'female'
                    
                    # Filtro de Sexo
                    if sex_code not in selected_sexes:
                        continue

                    for idx, row in df_doses.iterrows():
                        organ = row['organ']
                        
                        # Filtro de Órgão
                        # Se selected_organs for None ou vazio E filters foi passado como dict vazio (default init), 
                        # assumimos processar tudo?
                        # Se filters foi populado via UI, 'organs' será uma lista.
                        # Lógica: Se self.filters não estiver vazio, respeitar estritamente a lista.
                        if self.filters and selected_organs is not None:
                             if organ not in selected_organs:
                                 continue
                        
                        # Extração antecipada do ID para logs de erro
                        row_id_val = row.get('row_id')
                        if pd.isna(row_id_val):
                            row_id_val = idx + 1
                        row_id_safe = int(row_id_val)

                        # Busca Configuração do Órgão
                        if organ not in risk_configs:
                            warn_payload = {
                                "Row_ID": row_id_safe,
                                "Context": f"{sex}|{organ}",
                                "Status": "SKIPPED",
                                "Reason": "Órgão não encontrado no JSON de parâmetros (risk_parameters.json).",
                                "Action": "Ignorando linha de cálculo."
                            }
                            logging.warning(f"CONFIG_WARNING: {json.dumps(warn_payload, ensure_ascii=False)}")
                            continue
                            
                        org_config = risk_configs[organ]
                        
                        # Extração BEIR VII Params do JSON
                        vii_conf = org_config.get('beir_vii', {})
                        v_conf = org_config.get('beir_v', {})
                        
                        vii_params = vii_conf.get('params', {})
                        model_type = vii_conf.get('model_type', 'solid')
                        latency = vii_conf.get('latency', 5)
                        ddref = vii_conf.get('ddref', 1.0)
                        
                        organ_beir = org_config.get('beir_VII_equivalence', organ)
                        
                        # Parâmetros Específicos VII
                        # Helper local para conversão segura
                        def safe_cast(v: Any) -> float:
                            try:
                                if v == "N/A" or v is None:
                                    return float('nan')
                                return float(v)
                            except (ValueError, TypeError):
                                return float('nan')

                        # Parâmetros Específicos VII
                        gamma = safe_cast(vii_params.get('gamma', 0.0))
                        eta = safe_cast(vii_params.get('eta', 0.0))
                        theta = safe_cast(vii_params.get('theta', "N/A"))
                        delta = safe_cast(vii_params.get('delta', "N/A"))
                        phi = safe_cast(vii_params.get('phi', "N/A"))
                        
                        # Beta pode ser dict ou valor (ex testes/uterus só tem 1 sexo)
                        raw_beta = vii_params.get('beta')
                        beta_val = 0.0
                        if isinstance(raw_beta, dict):
                             beta_val = raw_beta.get(sex_code, "N/A")
                        else:
                             beta_val = raw_beta
                        
                        beta = safe_cast(beta_val)
                        
                        # Mapeamento para log/CSV legado (apenas visualização)
                        beta_M = raw_beta.get('M', "N/A") if isinstance(raw_beta, dict) else raw_beta
                        beta_F = raw_beta.get('F', "N/A") if isinstance(raw_beta, dict) else raw_beta

                        res_row = {
                            'sex': sex,
                            'age_at_exposure': int(self.exposure_age),
                            'attained_age': int(self.current_age)
                        }
                        
                        # ID Linkage (Agora validado pelo valor antecipado)
                        res_row['row_id'] = row_id_safe


                        row_extra_params = {'ALPHA2': "N/A", 'ALPHA3': "N/A"}

                        if self.exposure_age < 30:
                            e_star = (self.exposure_age - 30)/10
                        else:
                            e_star = 0

                        # Variáveis para coleta de metadados da linha
                        used_models_set = set() # Modelos únicos usados (ex: {'BEIR_VII'} ou {'BEIR_VII', 'BEIR_V'})
                        used_err_eqs_set = set() # Equações simbólicas únicas usadas
                        logged_combinations = set()

                        # Cálculo por Cenário
                        for cen in scenarios:
                            # Reinicialização estrita de metadados por cenário
                            scenario_extra_params = {'ALPHA2': "N/A", 'ALPHA3': "N/A"}

                            dose_Sv = float(row.get(cen, 0.0))
                            if pd.isna(dose_Sv): dose_Sv = 0.0
                            
                            scenario_stats[cen]['total'] += 1

                            dose_mSv_check = dose_Sv * 1000.0

                            if dose_mSv_check > 4000:
                                result_skipped_high_dose = True
                                scenario_stats[cen]['high_dose'] += 1 # Contabiliza falha por dose alta
                                
                                err_val = "N/A"
                                model_name = "N/A"

                                log_details = {
                                    "Row_ID": row_id_safe,
                                    "Context": f"{sex}|{organ}|{cen}",
                                    "Status": "SKIPPED",
                                    "Reason": "dose acima de 4000 mSv",
                                    "Dose_Measured_mSv": f"{dose_mSv_check:.2f}",
                                    "Result_ERR": "N/A"
                                }
                                logging.warning(f"CALC_LOG: {json.dumps(log_details, ensure_ascii=False)}")

                            else:
                                # ---------------------------------------------------------------------
                                # Lógica de Seleção Híbrida de Modelo (High Dose vs Low Dose)
                                # ---------------------------------------------------------------------
                                if self.model == 'auto':
                                    limit_mSv = 100
                                    dose_mSv = dose_Sv * 1000
                                    modelo = 'vii' if dose_mSv < limit_mSv else 'v'
                                else:
                                    modelo = self.model
                                
                                # Define o nome do modelo usado
                                if modelo == 'vii':
                                    if math.isnan(beta):
                                        err_val = None
                                        model_name = "BEIR_VII"
                                        eq_s = "Modelo biológico não aplicável para este sexo"
                                        log_details = {
                                            "Row_ID": row_id_safe,
                                            "Context": f"{sex}|{organ}|{cen}",
                                            "Status": "SKIPPED",
                                            "Reason": "Modelo biológico não aplicável para este sexo (Coeficiente Beta = NaN)",
                                            "Result_ERR": None
                                        }
                                        logging.warning(f"CALC_LOG: {json.dumps(log_details, ensure_ascii=False)}")
                                    else:
                                        model_name = "BEIR_VII"
                                        err_val, eq_s = self.beir_vii_risk(
                                            beta=beta, gamma=gamma, eta=eta, dose_Sv=dose_Sv, 
                                            age_exp=self.exposure_age, age_att=self.current_age, 
                                            model_type=model_type, latency=latency, ddref=ddref, 
                                            beta_M=beta_M, beta_F=beta_F, theta=theta, delta=delta, 
                                            phi=phi, e_star=e_star, organ=organ,
                                            scenario=cen, sex=sex
                                        )
                                        scenario_extra_params['ALPHA2'] = "N/A"
                                        scenario_extra_params['ALPHA3'] = "N/A"
                                else:
                                    model_name = "BEIR_V"
                                    # Passamos o config do BEIR V direto
                                    err_val, eq_s, extras = self.beir_v_risk(
                                        dose_Sv=dose_Sv, age_exp=self.exposure_age, 
                                        age_att=self.current_age, sex=sex,
                                        beir_v_config=v_conf,
                                        source_dose_field=organ
                                    )
                                    if extras:
                                        scenario_extra_params.update(extras)
                                
                                used_models_set.add(model_name)
                                used_err_eqs_set.add(eq_s)

                                log_details = {
                                    "Row_ID": row_id_safe,
                                    "Context": f"{sex}|{organ}|{cen}",
                                    "Dose_Sv": dose_Sv,
                                    "Dose_mSv": dose_Sv * 1000.0,
                                    "Model": model_name,
                                    "Result_ERR": err_val,
                                    "Equation": eq_s,
                                    "Params": {}
                                }
                                
                                if model_name == "BEIR_VII":
                                    log_details["Params"] = {
                                        "Model_Type": model_type,
                                        "Latency": latency,
                                        "DDREF": ddref,
                                        "Gamma": gamma,
                                        "Eta": eta,
                                        "Beta": beta,
                                        "Theta": theta,
                                        "Delta": delta,
                                        "Phi": phi,
                                        "E_Start": f"{e_star:.2f}"
                                    }
                                else: # Modelo BEIR V
                                    log_details["Params"] = scenario_extra_params

                                logging.info(f"CALC_LOG: {json.dumps(log_details, ensure_ascii=False)}")

                            # Atribuição final para o dicionário de resultados que irá para o CSV
                            res_row[f"dose_Sv_{cen}"] = dose_Sv
                            res_row[f"model_{cen}"] = model_name
                            
                            if err_val is None or (isinstance(err_val, str) and err_val in ("N/A", "None")):
                                res_row[f'ERR_{cen}'] = None
                            else:
                                res_row[f'ERR_{cen}'] = err_val

                            # Isolamento de metadados por cenário
                            if model_name == "BEIR_V" or (scenario_extra_params.get('model_type') and scenario_extra_params.get('model_type') != model_type):
                                res_row[f'model_type_{cen}'] = scenario_extra_params.get('model_type', v_conf.get('model_type', 'BEIR_V'))
                                res_row[f'latency_{cen}'] = scenario_extra_params.get('latency', v_conf.get('params', {}).get('latency', 'N/A'))
                                res_row[f'endpoint_type_{cen}'] = scenario_extra_params.get('endpoint_type', v_conf.get('endpoint_type', 'incidence'))
                                res_row[f'minimum_attained_age_{cen}'] = scenario_extra_params.get('minimum_attained_age', v_conf.get('params', {}).get('minimum_attained_age', 'N/A'))
                            else:
                                res_row[f'model_type_{cen}'] = model_type
                                res_row[f'latency_{cen}'] = latency
                                res_row[f'endpoint_type_{cen}'] = "incidence"
                                res_row[f'minimum_attained_age_{cen}'] = "N/A"

                            is_app_cen = scenario_extra_params.get('applicable', True if err_val is not None else False)
                            res_row[f'applicable_{cen}'] = is_app_cen
                            res_row[f'non_applicability_reason_{cen}'] = scenario_extra_params.get(
                                'non_applicability_reason',
                                "N/A" if is_app_cen else "Modelo não aplicável para este cenário"
                            )

                            row_extra_params.update(scenario_extra_params)

                        # Consolidação das Equações Usadas
                        res_row['used_ERR_eq'] = " | ".join(sorted(list(used_err_eqs_set))) if used_err_eqs_set else "N/A"
                        
                        # Lógica de N/A para parâmetros
                        is_leukemia_vii = (model_type == 'leukemia')
                        
                        res_row['hotspot_organ'] = organ
                        res_row['beir_VII_organ_equivalence'] = organ_beir
                        
                        first_cen = scenarios[0]
                        res_row['model_type'] = res_row.get(f'model_type_{first_cen}', model_type)
                        res_row['latency'] = res_row.get(f'latency_{first_cen}', latency)
                        res_row['endpoint_type'] = res_row.get(f'endpoint_type_{first_cen}', "incidence")
                        res_row['minimum_attained_age'] = res_row.get(f'minimum_attained_age_{first_cen}', "N/A")
                        
                        res_row['dose_unit'] = row_extra_params.get('dose_unit', 'Sv')
                        res_row['dose_quantity'] = row_extra_params.get('dose_quantity', 'equivalent_dose')
                        res_row['target_tissue'] = organ
                        res_row['source_dose_field'] = organ
                        is_app = res_row.get(f'applicable_{first_cen}', True)
                        res_row['applicable'] = is_app
                        res_row['non_applicability_reason'] = res_row.get(
                            f'non_applicability_reason_{first_cen}',
                            "N/A" if is_app else "Modelo não aplicável para este cenário"
                        )
                        
                        res_row['ddref'] = ddref if not is_leukemia_vii else "N/A"
                        res_row['gamma'] = gamma
                        res_row['eta'] = eta if not is_leukemia_vii else "N/A"
                        
                        res_row['beta_M'] = beta_M
                        res_row['beta_F'] = beta_F
                        
                        res_row['theta'] = theta if is_leukemia_vii else "N/A"
                        res_row['delta'] = delta if is_leukemia_vii else "N/A"
                        res_row['phi'] = phi if is_leukemia_vii else "N/A"
                        
                        res_row['ALPHA2'] = row_extra_params.get('ALPHA2', "N/A")
                        res_row['ALPHA3'] = row_extra_params.get('ALPHA3', "N/A")

                        final_rows.append(res_row)

                # Executar Validação e Agregação de Riscos separada por (Cenário, Sexo)
                for cen in scenarios:
                    for sex_code in ['M', 'F']:
                        sex_name = 'male' if sex_code == 'M' else 'female'
                        linhas_sexo = [r for r in final_rows if r.get('sex') == sex_name]
                        scenario_eval_list = []
                        for r in linhas_sexo:
                            is_app = r.get(f"applicable_{cen}", True)
                            val = r.get(f"ERR_{cen}")
                            if is_app is True and isinstance(val, (int, float)) and not math.isnan(val):
                                scenario_eval_list.append({
                                    "endpoint_type": r.get(f"endpoint_type_{cen}", r.get("endpoint_type", "incidence")),
                                    "value": val,
                                    "applicable": True,
                                    "target_tissue": r.get("target_tissue") or r.get("hotspot_organ")
                                })
                        cri_val = aggregate_results(scenario_eval_list) if scenario_eval_list else 0.0
                        for r in linhas_sexo:
                            r[f"aggregated_CRI_{cen}"] = cri_val

                # Criar DataFrame final e guardar final_rows para auditoria/inspeção
                self.final_rows = final_rows
                df_final = pd.DataFrame(final_rows)

                # Definição Dinâmica de Colunas baseada nos Filtros (Estrutura Legada)
                cols = [
                    'row_id', 'sex', 'age_at_exposure', 'attained_age',
                    'hotspot_organ', 'beir_VII_organ_equivalence'
                ]
                
                # Lista de cenários a serem removidos (Supressão 4Sv)
                scenarios_to_suppress = []
                if not show_4sv:
                    for cen, stats in scenario_stats.items():
                        # Se total > 0 (evita div por zero) E total == high_dose (100% dos dados filtrados por dose alta)
                        if stats['total'] > 0 and stats['total'] == stats['high_dose']:
                            scenarios_to_suppress.append(cen)
                
                for cen in scenarios:
                    # Se cenário marcado para supressão, pula todas as colunas dele
                    if cen in scenarios_to_suppress:
                        continue
                        
                    # Suprimir grupo de colunas (dose_Sv_..., model_..., ERR_...)
                    cols.append(f"dose_Sv_{cen}")
                    cols.append(f"model_{cen}")
                    
                    if 'ERR' in selected_models:
                        cols.append(f"ERR_{cen}")
                
                if df_final.empty:
                     df_final = pd.DataFrame(columns=cols)
                
                df_final = df_final[[c for c in cols if c in df_final.columns]]

                df_final.to_csv(out_csv, sep=';', index=False, decimal='.')
                
                # ---------------------------------------------------------------------
                # GERAÇÃO DE GRÁFICOS (Vis)
                # ---------------------------------------------------------------------
                try:
                    from dose2risk.vis.charts import RiskChartGenerator
                    chart_gen = RiskChartGenerator(self.output_folder)
                    chart_gen.generate_plots(df_final)
                except Exception as chart_err:
                    error_log = {
                        "Event": "CHART_GENERATION_FAILURE",
                        "Timestamp_ISO": datetime.now().isoformat(),
                        "Error": str(chart_err)
                    }
                    logging.error(f"VIS_FAILURE: {json.dumps(error_log, ensure_ascii=False)}")
                
                # ---------------------------------------------------------------------
                # FOOTER DE ENCERRAMENTO (Confirmação de Sucesso)
                audit_footer = {
                    "Event": "EXECUTION_END",
                    "Timestamp_ISO": datetime.now().isoformat(),
                    "Status": "SUCCESS",
                    "Output_Generated": out_csv,
                    "Total_Rows_Processed": len(df_final)
                }
                
                logging.info(f"METADATA_footer: {json.dumps(audit_footer, ensure_ascii=False)}")
                
                # Geração do Relatório de Validação HTML (REC-03)
                try:
                    reporter = ValidationReporter(out_log, self.output_folder)
                    reporter.generate_report()
                except Exception as report_err:
                    logging.error(f"Failed to generate HTML report: {report_err}")
            
            except Exception as inner_e:
                # Loga o erro em formato JSON estruturado antes de subir a exceção
                error_log = {
                    "Event": "EXECUTION_FAILURE",
                    "Timestamp_ISO": datetime.now().isoformat(),
                    "Error_Type": type(inner_e).__name__,
                    "Error_Message": str(inner_e)
                }
                logging.error(f"CRITICAL_FAILURE: {json.dumps(error_log, ensure_ascii=False)}")
                raise inner_e
                
            finally:
                file_handler.close()
                logger.removeHandler(file_handler)
            
        except Exception as e:
             print(f"Erro ao calcular riscos: {e}")
