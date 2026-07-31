import pytest
import os
import json
from datetime import datetime
from dose2risk.core.auditor import AuditorConformidadeBeir

@pytest.fixture
def params_ref(tmp_path):
    """Cria um arquivo de parâmetros de referência para o auditor."""
    params = {
        "configurations": {
            "lung": {
                "beir_vii": {
                    "model_type": "solid",
                    "latency": 5,
                    "ddref": 1.5,
                    "params": {
                        "beta": {"M": 0.8, "F": 1.2},
                        "gamma": 0.5,
                        "eta": -0.3
                    }
                },
                "beir_v": {
                    "model_type": "linear",
                    "params": {"coef": 2.0}
                }
            }
        }
    }
    path = tmp_path / "risk_parameters.json"
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(params, f)
    return str(path)

@pytest.fixture
def execution_log(tmp_path):
    """Cria um arquivo de log de execução simulado."""
    log_path = tmp_path / "execution.log"
    header = {
        "Configuration": {
            "Exposure_Age": 30,
            "Attained_Age": 50
        }
    }
    calc_log = {
        "Row_ID": 1,
        "Context": "male|lung|Normal",
        "Status": "SUCCESS",
        "Model": "BEIR_VII",
        "Dose_Sv": 0.05,
        "Result_ERR": 0.04,  # Valor fictício para teste
        "Params": {"DDREF": 1.5, "Latency": 5, "Model_Type": "solid"}
    }
    
    with open(log_path, 'w', encoding='utf-8') as f:
        f.write(f"INFO | METADATA_HEADER: {json.dumps(header)}\n")
        f.write(f"INFO | CALC_LOG: {json.dumps(calc_log)}\n")
    
    return str(log_path)

class TestAuditor:
    """Suíte de testes para o módulo de auditoria."""

    def test_auditoria_completa(self, execution_log, params_ref, tmp_path):
        """Valida o fluxo básico de auditoria."""
        pasta_saida = str(tmp_path / "audit_output")
        os.makedirs(pasta_saida, exist_ok=True)
        
        auditor = AuditorConformidadeBeir(execution_log, params_ref, pasta_saida)
        relatorio = auditor.auditar_execucao()
        
        assert os.path.exists(relatorio)
        assert auditor.resumo_auditoria["total_linhas"] == 1
        
    def test_auditor_file_not_found(self, params_ref, tmp_path):
        """Valida erro quando o log não existe."""
        auditor = AuditorConformidadeBeir("invalid.log", params_ref, str(tmp_path))
        with pytest.raises(FileNotFoundError):
            auditor.auditar_execucao()

    def test_auditor_invalid_json_log(self, params_ref, tmp_path):
        """Valida que o auditor ignora linhas de log malformadas."""
        log_path = tmp_path / "malformed.log"
        with open(log_path, 'w') as f:
            f.write("INFO | CALC_LOG: {invalid_json}\n")
            
        auditor = AuditorConformidadeBeir(str(log_path), params_ref, str(tmp_path))
        auditor.auditar_execucao()
        assert auditor.resumo_auditoria["total_linhas"] == 0

    def test_auditor_beir_v(self, tmp_path, params_ref):
        """Cobre o ramo BEIR V do auditor."""
        log_path = tmp_path / "beir_v.log"
        header = {"Configuration": {"Exposure_Age": 30, "Attained_Age": 50}}
        calc_log = {
            "Row_ID": 1,
            "Context": "male|lung|Normal",
            "Status": "SUCCESS",
            "Model": "BEIR_V",
            "Dose_Sv": 0.5, 
            "Result_ERR": 1.0,
            "Params": {"beta": 1.0}
        }
        with open(log_path, 'w', encoding='utf-8') as f:
            f.write(f"METADATA_HEADER: {json.dumps(header)}\n")
            f.write(f"CALC_LOG: {json.dumps(calc_log)}\n")
            
        auditor = AuditorConformidadeBeir(str(log_path), params_ref, str(tmp_path))
        auditor.auditar_execucao()
        assert auditor.resumo_auditoria["total_linhas"] == 1

    def test_auditor_validacao_configuracao_antes_de_sexo_masculino(self, tmp_path, params_ref):
        """
        Valida que o Auditor Sombra acusa erro de parâmetro obrigatório ausente
        ou inválido ANTES de avaliar a não aplicabilidade por sexo masculino.
        """
        log_path = tmp_path / "dummy.log"
        with open(log_path, 'w', encoding='utf-8') as f:
            f.write("METADATA_HEADER: {}\n")

        auditor = AuditorConformidadeBeir(str(log_path), params_ref, str(tmp_path))

        # Configuração truncada (faltando t_ref_early e outros parâmetros)
        config_incompleta = {
            "beir_v": {
                "model_type": "breast_incidence_temporal",
                "params": {
                    "latency": 5,
                    "minimum_attained_age": 10
                    # Demais 9 parâmetros ausentes
                }
            }
        }

        import math
        res, trace = auditor._recalculo_sombra_v(dose=0.5, config_orgao=config_incompleta, sexo="male", params_log={}, ie=25, ia=45)

        # Deve retornar math.nan (erro de parâmetro) e NÃO None (que indicaria não aplicabilidade silenciosa por sexo)
        assert math.isnan(res)
        assert any("Parâmetro obrigatório ausente" in t for t in trace)

        # Agora com parâmetros completos e válidos para sujeito masculino:
        config_valida = {
            "beir_v": {
                "model_type": "breast_incidence_temporal",
                "params": {
                    "latency": 5,
                    "minimum_attained_age": 10,
                    "constant": -3.5,
                    "coef_young": 0.5,
                    "threshold_young": 20,
                    "coef_old": -0.2,
                    "threshold_old": 40,
                    "coef_log_t": -0.5,
                    "t_ref": 20.0,
                    "coef_log_t_early": -1.0,
                    "t_ref_early": 15.0,
                    "t_threshold_early": 15.0
                }
            }
        }

        res_val, trace_val = auditor._recalculo_sombra_v(dose=0.5, config_orgao=config_valida, sexo="male", params_log={}, ie=25, ia=45)
        # Com configuração válida, para homem deve retornar None (não aplicável por sexo)
        assert res_val is None
        assert any("não aplicável" in t for t in trace_val)

