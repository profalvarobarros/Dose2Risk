import pytest
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.firefox.service import Service as FirefoxService
from webdriver_manager.chrome import ChromeDriverManager
from webdriver_manager.firefox import GeckoDriverManager
import multiprocessing
import time
from dose2risk.api import create_app

def run_server():
    """Função para rodar o servidor Flask em um processo separado."""
    app = create_app()
    app.run(port=5001, debug=False, use_reloader=False)

@pytest.fixture(scope="session", autouse=True)
def server():
    """Inicia o servidor Flask antes dos testes e o finaliza depois."""
    proc = multiprocessing.Process(target=run_server)
    proc.start()
    time.sleep(2)  # Aguarda o servidor subir
    yield
    proc.terminate()

@pytest.fixture(params=["chrome", "firefox"], scope="class")
def driver(request):
    """Fixture para inicializar o WebDriver para Chrome e Firefox."""
    browser = request.param
    driver = None
    
    if browser == "chrome":
        options = webdriver.ChromeOptions()
        options.add_argument("--headless")  # Modo headless para CI/Ambiente sem display
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        try:
            driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=options)
        except Exception as e:
            pytest.skip(f"Chrome não disponível: {e}")
            
    elif browser == "firefox":
        options = webdriver.FirefoxOptions()
        options.add_argument("--headless")
        try:
            driver = webdriver.Firefox(service=FirefoxService(GeckoDriverManager().install()), options=options)
        except Exception as e:
            pytest.skip(f"Firefox não disponível: {e}")
            
    yield driver
    if driver:
        driver.quit()
