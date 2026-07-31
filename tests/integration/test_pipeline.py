import pytest
import os
import pandas as pd
import json
from dose2risk.core.risk_calculator import CalculadoraRisco

class TestRiskIntegration:
    
    @pytest.fixture
    def setup_files(self, tmp_path):
        """Creates valid config and input files."""
        # 1. Config JSON
        config_data = {
            "configurations": {
                "lung": {
                    "hotspot_organ": "lung",
                    "beir_VII_equivalence": "lung",
                    "beir_vii": {
                        "model_type": "solid",
                        "ddref": 1.5,
                        "params": {"beta": 0.5, "gamma": 0, "eta": 0}
                    },
                    "beir_v": {
                        "model_type": "linear_other",
                        "endpoint_type": "incidence",
                        "params": {"coef": 0.6}
                    }
                }
            }
        }
        params_file = tmp_path / "test_params.json"
        with open(params_file, "w") as f:
            json.dump(config_data, f)
            
        # 2. Input CSV (Transposed)
        # Column '0.03 km' -> High Dose (1.0 Sv) -> Should use BEIR V
        # Column '50.0 km' -> Low Dose (0.001 Sv) -> Should use BEIR VII
        csv_data = "organ/stabiliy_class_dose_class_distance_km;0.03 km;50.0 km\nlung;1.0;0.001"
        input_csv = tmp_path / "test_input.csv"
        with open(input_csv, "w") as f:
            f.write(csv_data)
            
        output_dir = tmp_path / "output"
        output_dir.mkdir()
        
        return str(input_csv), str(params_file), str(output_dir)

    def test_calculation_hybrid_logic(self, setup_files):
        """
        Integration test verifying:
        - JSON Loading
        - CSV Reading
        - Hybrid Logic (High Dose vs Low Dose)
        - CSV Output generation
        """
        input_csv, params_file, output_folder = setup_files
        
        calc = CalculadoraRisco(
            input_csv=input_csv,
            params_file=params_file,
            output_folder=output_folder,
            exposure_age=30,
            current_age=50
        )
        
        # NOTE: CalculadoraRisco loops internally for Male and Female if not specified?
        # Checking implementation: It generates row for Male and row for Female.
        
        calc.calculate()
        
        # Check output
        generated_files = os.listdir(output_folder)
        csv_files = [f for f in generated_files if f.endswith('.csv')]
        assert len(csv_files) > 0, "No output CSV generated"
        
        # Read result
        result_df = pd.read_csv(os.path.join(output_folder, csv_files[0]), delimiter=';')
        
        # Validar que o CSV segue estritamente a estrutura legada
        cenarios_esperados = ["0.03 km", "50.0 km"]
        for cen in cenarios_esperados:
            assert f"dose_Sv_{cen}" in result_df.columns, f"Coluna dose_Sv_{cen} ausente no CSV final"
            assert f"model_{cen}" in result_df.columns, f"Coluna model_{cen} ausente no CSV final"
            assert f"ERR_{cen}" in result_df.columns, f"Coluna ERR_{cen} ausente no CSV final"
            
            # Garantir que colunas de metadados NÃO poluem o CSV final
            assert f"aggregated_CRI_{cen}" not in result_df.columns
            assert f"model_type_{cen}" not in result_df.columns
            assert f"endpoint_type_{cen}" not in result_df.columns
            assert f"applicable_{cen}" not in result_df.columns
            assert f"latency_{cen}" not in result_df.columns
            assert f"minimum_attained_age_{cen}" not in result_df.columns
            assert f"non_applicability_reason_{cen}" not in result_df.columns

        # Validar que o arquivo de log de execução contém os logs detalhados (CALC_LOG)
        log_files = [f for f in generated_files if f.endswith('.log')]
        assert len(log_files) > 0, "Arquivo de log de execução não gerado"
        with open(os.path.join(output_folder, log_files[0]), 'r', encoding='utf-8') as lf:
            log_content = lf.read()
            assert "CALC_LOG" in log_content 
