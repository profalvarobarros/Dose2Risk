import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import os
import time

@pytest.mark.selenium
class TestUIFlow:
    """
    Testes de sistema via Selenium para validar o fluxo principal da interface.
    Meta: Validar upload, processamento e download conforme Tabela 3.6.
    """
    
    BASE_URL = "http://localhost:5001"

    def test_upload_flow_and_results_page(self, driver):
        """Valida o fluxo completo: Home -> Upload -> Resultados."""
        if not driver:
            pytest.skip("WebDriver não inicializado.")

        # 1. Acessa a Home
        driver.get(self.BASE_URL)
        assert "Dose2Risk" in driver.title

        # 2. Localiza o input de arquivo e envia um arquivo de exemplo
        # Criamos um arquivo temporário para o teste
        test_file_path = os.path.abspath("data/examples/HotSpotVersions/v3.1.2_A.txt")
        
        file_input = driver.find_element(By.ID, "arquivos")
        file_input.send_keys(test_file_path)

        # 3. Clica no botão de enviar
        submit_btn = driver.find_element(By.CLASS_NAME, "submit-btn")
        submit_btn.click()

        # 4. Aguarda o processamento e redirecionamento para a página de resultados
        # A página de resultados deve conter a tabela ou o botão de download
        wait = WebDriverWait(driver, 10)
        wait.until(EC.presence_of_element_located((By.CLASS_NAME, "results-container")))

        assert "Resultados" in driver.page_source or "Results" in driver.page_source
        
        # 5. Valida presença do botão de exportação (download)
        export_btn = driver.find_element(By.ID, "btn-export-csv")
        assert export_btn.is_displayed()

    def test_validation_empty_upload(self, driver):
        """Valida a mensagem de erro ao tentar enviar sem arquivos."""
        driver.get(self.BASE_URL)
        
        submit_btn = driver.find_element(By.CLASS_NAME, "submit-btn")
        submit_btn.click()
        
        # O alerta de erro (client-side) deve aparecer
        wait = WebDriverWait(driver, 5)
        alert = wait.until(EC.presence_of_element_located((By.CLASS_NAME, "alert-warning")))
        
        assert alert.is_displayed()
        assert "selecione pelo menos um arquivo" in alert.text.lower()
