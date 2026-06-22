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
        with open(log_path, 'w') as f:
            f.write(f"METADATA_HEADER: {json.dumps(header)}\n")
            f.write(f"CALC_LOG: {json.dumps(calc_log)}\n")
            
        auditor = AuditorConformidadeBeir(str(log_path), params_ref, str(tmp_path))
        auditor.auditar_execucao()
        assert auditor.resumo_auditoria["total_linhas"] == 1
