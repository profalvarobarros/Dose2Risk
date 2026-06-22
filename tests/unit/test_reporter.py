import pytest
import os
import json
import logging
from dose2risk.core.reporter import ValidationReporter

@pytest.fixture
def fake_log(tmp_path):
    """Cria um arquivo de log fake para testar o reporter."""
    log_path = tmp_path / "test_exec.log"
    header = {
        "Inputs_Integrity": {
            "Dose_Matrix_Hash_SHA256": "hash_csv_123",
            "Params_JSON_Hash_SHA256": "hash_json_456"
        },
        "Timestamp_ISO": "2026-04-13T10:00:00.000"
    }
    
    calc_success = {
        "Row_ID": 1,
        "Status": "SUCCESS",
        "Model": "BEIR_VII",
        "Dose_Sv": 0.05
    }
    
    calc_v = {
        "Row_ID": 2,
        "Status": "SUCCESS",
        "Model": "BEIR_V",
        "Dose_Sv": 0.5
    }
    
    calc_skipped = {
        "Row_ID": 3,
        "Status": "SKIPPED",
        "Context": "female|breast",
        "Dose_Sv": 5.0,
        "Reason": "Dose muito alta"
    }

    with open(log_path, 'w', encoding='utf-8') as f:
        f.write(f"INFO | METADATA_HEADER: {json.dumps(header)}\n")
        f.write(f"INFO | CALC_LOG: {json.dumps(calc_success)}\n")
        f.write(f"INFO | CALC_LOG: {json.dumps(calc_v)}\n")
        f.write(f"INFO | CALC_LOG: {json.dumps(calc_skipped)}\n")
        f.write("INFO | CALC_LOG: {invalid_json}\n") # Provoca erro de parse
        f.write("INFO | METADATA_HEADER: {invalid_header}\n") # Erro de header
        
    return str(log_path)

class TestReporter:
    """Testes para o gerador de relatórios HTML."""

    def test_reporter_success(self, fake_log, tmp_path):
        output_folder = str(tmp_path / "reports")
        os.makedirs(output_folder, exist_ok=True)
        
        reporter = ValidationReporter(fake_log, output_folder)
        report_path = reporter.generate_report()
        
        assert report_path is not None
        assert os.path.exists(report_path)
        assert "5_validation_report_exec_" in report_path
        
        # Verifica estatísticas processadas
        assert reporter.stats["total_rows"] == 3 # 3 válidos (1 success vii, 1 success v, 1 skipped)
        assert reporter.stats["success_count"] == 2
        assert reporter.stats["skipped_count"] == 1
        assert reporter.stats["beir_v_count"] == 1
        assert reporter.stats["beir_vii_count"] == 1
        assert len(reporter.skipped_items) == 1
        assert reporter.hashes["input_csv"] == "hash_csv_123"

    def test_reporter_log_not_found(self, tmp_path):
        reporter = ValidationReporter("missing.log", str(tmp_path))
        path = reporter.generate_report()
        # O reporter atual gera o arquivo mesmo se o log não existir (com dados vazios)
        assert path is not None
        assert os.path.exists(path)
        assert reporter.stats["total_rows"] == 0


    def test_reporter_write_error(self, fake_log, tmp_path):
        # Pasta sem permissão ou inexistente sem makedirs
        output_folder = str(tmp_path / "readonly_folder" / "sub")
        # Não criamos a pasta para forçar erro de IO se o código não tratar criação automática de subpastas
        reporter = ValidationReporter(fake_log, output_folder)
        path = reporter.generate_report()
        # O open(path, 'w') falhará se o diretório pai não existir
        assert path is None
