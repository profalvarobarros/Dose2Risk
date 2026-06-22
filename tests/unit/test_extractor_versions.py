import pytest
import os
from dose2risk.core.extractor import ExtratorHotspot

@pytest.fixture
def extrator(tmp_path):
    """Retorna uma instância de ExtratorHotspot."""
    output_csv = os.path.join(tmp_path, "output_consolidado.csv")
    return ExtratorHotspot(input_folder="", output_file=output_csv)

class TestExtractorVersions:
    """
    Testes de compatibilidade do Extrator com diferentes versões do HotSpot (v3.0 a v3.1.2).
    Valida a taxa de sucesso do parser conforme Tabela 3.6.
    """
    
    BASE_DIR = os.path.join("data", "examples", "HotSpotVersions")
    VERSIONS = ["3.0", "3.0.1", "3.1", "3.1.2"]
    SCENARIOS = ["A", "B", "C"]
    
    # Gera a lista de arquivos para o parametrize
    FILES = []
    for v in VERSIONS:
        for s in SCENARIOS:
            FILES.append(f"v{v}_{s}.txt")

    @pytest.mark.extractor
    @pytest.mark.parametrize("filename", FILES)
    def test_parser_success_rate(self, extrator, filename):
        """Valida que o parser consegue extrair dados de todas as versões de referência."""
        path = os.path.join(self.BASE_DIR, filename)
        if not os.path.exists(path):
            pytest.skip(f"Arquivo não encontrado: {path}")
            
        rows = extrator.parse_hotspot_file(path)
        
        # O parser deve retornar pelo menos uma linha de dados (conforme nossos arquivos simulados)
        assert len(rows) > 0, f"Falha ao processar arquivo {filename}"
        
        # Valida campos essenciais
        first_row = rows[0]
        assert "distance_km" in first_row
        assert "tede_sv" in first_row
        assert "red_marrow" in first_row
        assert first_row["distance_km"] == 0.03
        
    def test_multi_version_extraction(self, extrator):
        """Valida a extração em lote de múltiplos arquivos de versões variadas."""
        extrator.input_folder = self.BASE_DIR
        extrator.extract()
        
        assert os.path.exists(extrator.output_file)
        import pandas as pd
        df = pd.read_csv(extrator.output_file, sep=';', decimal='.')
        
        # Deve ter 12 linhas (3 cenários x 4 versões)
        assert len(df) == 12
