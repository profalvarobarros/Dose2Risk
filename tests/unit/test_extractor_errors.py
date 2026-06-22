import pytest
import os
import math
from dose2risk.core.extractor import ExtratorHotspot

class TestExtractorErrors:
    """Testes de robustez para o extrator HotSpot (erros de I/O e encoding)."""

    def test_parse_number_invalid(self):
        """Cobre linha 72-74: Erro de conversão numérica."""
        extractor = ExtratorHotspot(input_folder="", output_file="")
        # "." sozinho ou algo que re.sub não remova mas float() não aceite
        # re.sub(r'[^0-9.\+\-eE]', '', "abc") -> ""
        # float("") -> ValueError
        val = extractor.parse_number("abc")
        assert math.isnan(val)

    def test_parse_hotspot_file_not_found(self):
        """Cobre linha 99-101: Falha ao ler arquivo."""
        extractor = ExtratorHotspot(input_folder="", output_file="")
        # Caminho inexistente
        result = extractor.parse_hotspot_file("non_existent_file.txt")
        assert result == []

    def test_extract_invalid_folder(self):
        """Cobre linha 250-252: Pasta de entrada não encontrada."""
        extractor = ExtratorHotspot(input_folder="invalid_folder_xyz", output_file="out.csv")
        extractor.extract()
        # Não deve levantar exceção, apenas logar erro e retornar
        assert not os.path.exists("out.csv")
