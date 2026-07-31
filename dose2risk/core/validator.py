
import json
import logging
import math
import jsonschema
from jsonschema import validate
from .exceptions import RiskParameterValidationError

# -----------------------------------------------------------------------------
# Definição do Esquema JSON (JSON Schema) para Validação Estrita
# -----------------------------------------------------------------------------
# Este esquema define as regras estruturais e de tipagem para o arquivo
# beir_hotspot_parameters.json. Qualquer desvio (ex: string onde se espera float)
# causará uma falha imediata na validação.
# -----------------------------------------------------------------------------

BREAST_INCIDENCE_TEMPORAL_PARAMS_SCHEMA = {
    "type": "object",
    "required": [
        "latency",
        "minimum_attained_age",
        "constant",
        "coef_young",
        "threshold_young",
        "coef_old",
        "threshold_old",
        "coef_log_t",
        "t_ref",
        "coef_log_t_early",
        "t_ref_early",
        "t_threshold_early"
    ],
    "properties": {
        "latency": {"type": "number"},
        "minimum_attained_age": {"type": "number"},
        "constant": {"type": "number"},
        "coef_young": {"type": "number"},
        "threshold_young": {"type": "number"},
        "coef_old": {"type": "number"},
        "threshold_old": {"type": "number"},
        "coef_log_t": {"type": "number"},
        "t_ref": {"type": "number"},
        "coef_log_t_early": {"type": "number"},
        "t_ref_early": {"type": "number"},
        "t_threshold_early": {"type": "number"}
    },
    "additionalProperties": False
}

RISK_PARAMS_SCHEMA = {
    "type": "object",
    "properties": {
        "_metadata": {
            "type": "object",
            "properties": {
                "version": {"type": "string"},
                "description": {"type": "string"},
                "last_update": {"type": "string"}
            },
            "required": ["version"]
        },
        "configurations": {
            "type": "object",
            "patternProperties": {
                "^.*$": {  # Para cada chave de órgão (ex: lung, liver)
                    "type": "object",
                    "properties": {
                        "hotspot_organ": {"type": "string"},
                        "beir_VII_equivalence": {"type": "string"},
                        "beir_vii": {
                            "type": "object",
                            "properties": {
                                "model_type": {"type": "string"},
                                "latency": {"type": "number"},
                                "ddref": {"type": "number"},
                                "params": {
                                    "type": "object",
                                    "properties": {
                                        # Parâmetros genéricos podem ser float ou dict (M/F)
                                        "gamma": {"type": ["number", "null"]},
                                        "eta": {"type": ["number", "null"]},
                                        "beta": {
                                            "anyOf": [
                                                {"type": "number"},
                                                {"type": "object", "properties": {"M": {}, "F": {}}}
                                            ]
                                        }
                                    }
                                }
                            }
                        },
                        "beir_v": {
                            "type": "object",
                            "properties": {
                                "model_type": {
                                    "type": "string",
                                    "enum": ["breast_incidence_temporal", "leukemia_lq", "thyroid_age_dependent", "linear", "linear_other", "linear_digestive", "breast_age_dependent"]
                                },
                                "endpoint_type": {
                                    "type": "string",
                                    "enum": ["incidence", "mortality"]
                                },
                                "params": {"type": "object"}
                            },
                            "required": ["model_type", "endpoint_type", "params"],
                            "additionalProperties": False
                        }
                    },
                    "required": ["hotspot_organ"]
                }
            }
        }
    },
    "required": ["configurations"]
}

SCENARIO_INPUT_SCHEMA = {
    "type": "object",
    "required": ["sex"],
    "properties": {
        "sex": {
            "type": "string",
            "enum": ["female", "male"]
        }
    }
}


def validate_scenario_input(scenario_dict: dict) -> bool:
    """
    Valida os dados de entrada do cenário (ex: sexo) contra o SCENARIO_INPUT_SCHEMA.

    Args:
        scenario_dict (dict): Dicionário contendo dados do cenário.

    Raises:
        RiskParameterValidationError: Se a validação do cenário falhar.

    Returns:
        bool: True se válido.
    """
    try:
        validate(instance=scenario_dict, schema=SCENARIO_INPUT_SCHEMA)
        return True
    except jsonschema.ValidationError as e:
        raise RiskParameterValidationError(f"FALHA DE VALIDAÇÃO DE ENTRADA DO CENÁRIO: {e.message}")


def validate_risk_parameters(json_data: dict) -> bool:
    """
    Valida o dicionário de configuração de risco contra o esquema estrito e executa
    validações semânticas adicionais.

    Args:
        json_data (dict): Dicionário carregado do JSON.

    Raises:
        jsonschema.ValidationError: Se a validação estrutural do schema falhar.
        RiskParameterValidationError: Se houver falha na validação semântica dos parâmetros.

    Returns:
        bool: True se válido.
    """
    try:
        validate(instance=json_data, schema=RISK_PARAMS_SCHEMA)
    except jsonschema.ValidationError as e:
        error_msg = f"FALHA DE VALIDAÇÃO DE SCHEMA: {e.message} (Caminho: {list(e.path)})"
        logging.error(f"AUDIT_FAILURE: {error_msg}")
        raise e

    # Validação semântica específica para modelos temporais em configurations
    configs = json_data.get("configurations", {})
    allowed_models = ["breast_incidence_temporal", "leukemia_lq", "thyroid_age_dependent", "linear", "linear_other", "linear_digestive", "breast_age_dependent"]
    
    for organ, organ_cfg in configs.items():
        if "beir_v" in organ_cfg:
            beir_v_cfg = organ_cfg.get("beir_v", {})
            m_type = beir_v_cfg.get("model_type")
            if m_type not in allowed_models:
                raise RiskParameterValidationError(f"Modelo desconhecido ou inválido detectado para órgão {organ}: '{m_type}'")

            if m_type == "breast_incidence_temporal":
                # Validar endpoint_type const
                if beir_v_cfg.get("endpoint_type") != "incidence":
                    raise jsonschema.ValidationError(
                        f"Modelo 'breast_incidence_temporal' exige endpoint_type='incidence', recebido: {beir_v_cfg.get('endpoint_type')}"
                    )

                params = beir_v_cfg.get("params", {})
                # Validar parâmetros pelo schema de parâmetros do modelo temporal
                try:
                    validate(instance=params, schema=BREAST_INCIDENCE_TEMPORAL_PARAMS_SCHEMA)
                except jsonschema.ValidationError as e:
                    raise e

                # Validações semânticas avançadas (finitude, não-booleano e regras de negócio)
                param_names = [
                    "latency", "minimum_attained_age", "constant", "coef_young",
                    "threshold_young", "coef_old", "threshold_old", "coef_log_t",
                    "t_ref", "coef_log_t_early", "t_ref_early", "t_threshold_early"
                ]
                for p_name in param_names:
                    p_val = params[p_name]
                    if isinstance(p_val, bool) or not isinstance(p_val, (int, float)):
                        raise RiskParameterValidationError(f"Parâmetro '{p_name}' deve ser numérico e não booleano.")
                    if not math.isfinite(p_val):
                        raise RiskParameterValidationError(f"Parâmetro '{p_name}' deve ser finito (recebido: {p_val}).")

                if params["latency"] <= 0:
                    raise RiskParameterValidationError("latência deve ser estritamente positiva (> 0).")
                if params["minimum_attained_age"] <= 0:
                    raise RiskParameterValidationError("idade atingida mínima deve ser estritamente positiva (> 0).")
                if params["t_ref"] <= 0 or params["t_ref_early"] <= 0:
                    raise RiskParameterValidationError("Tempos de referência t_ref e t_ref_early devem ser maiores que zero.")
                if params["threshold_young"] >= params["threshold_old"]:
                    raise RiskParameterValidationError("threshold_young deve ser estritamente menor que threshold_old.")
                if params["t_ref_early"] != params["t_threshold_early"]:
                    raise RiskParameterValidationError(
                        f"Regra de continuidade violada: t_ref_early ({params['t_ref_early']}) deve ser igual a t_threshold_early ({params['t_threshold_early']})."
                    )

    logging.info("AUDIT_SUCCESS: Arquivo de parâmetros validado com sucesso contra o JSON Schema e validações semânticas.")
    return True

