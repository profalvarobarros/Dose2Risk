"""
Script para gerar o pacote ZIP de deploy para o Railway.
Exclui arquivos desnecessários para produção.
"""
import os
import zipfile
from pathlib import Path

# Diretório raiz do projeto
RAIZ = Path('e:/Projetos_ARB/__TESTE_DOSE_2_RISK')
# Arquivo de saída
ARQUIVO_ZIP = RAIZ / 'dose2risk_deploy.zip'

# Padrões a excluir do ZIP
EXCLUIR_DIRS = {
    '.git', '.venv', 'venv', 'env', '__pycache__', '.pytest_cache',
    'htmlcov', '.idea', '.vscode', '.agents', 'tests',
}

EXCLUIR_EXTENSOES = {
    '.pyc', '.pyo', '.pyd', '.log', '.zip',
}

EXCLUIR_ARQUIVOS = {
    '.env',           # segredos — Railway usa variáveis de ambiente
    '.gitignore',
    'coverage.txt',
    'coverage_debug.txt',
    'pytest.ini',
    'pytest_error.log',
    'pytest_failures.log',
    'dose2risk_deploy.zip',
    'refatoracao-strategy.md',
    'relatorio_analise.md',
}

# Diretórios de dados a excluir (uploads e outputs de execuções locais)
EXCLUIR_DIR_PREFIXO_DATA = {
    'data/uploads',
    'data/outputs',
}

def deve_excluir(caminho_relativo: str) -> bool:
    """Retorna True se o arquivo/pasta deve ser excluído do ZIP."""
    partes = Path(caminho_relativo).parts

    # Exclui diretórios na raiz
    if partes[0] in EXCLUIR_DIRS:
        return True

    # Exclui por extensão
    if Path(caminho_relativo).suffix.lower() in EXCLUIR_EXTENSOES:
        return True

    # Exclui arquivos específicos na raiz
    if len(partes) == 1 and partes[0] in EXCLUIR_ARQUIVOS:
        return True

    # Exclui __pycache__ em qualquer subdiretório
    if '__pycache__' in partes:
        return True

    # Exclui uploads e outputs de dados
    caminho_normalizado = caminho_relativo.replace('\\', '/')
    for prefixo in EXCLUIR_DIR_PREFIXO_DATA:
        if caminho_normalizado.startswith(prefixo):
            return True

    return False


def gerar_zip():
    """Gera o ZIP de deploy."""
    arquivos_incluidos = []
    arquivos_excluidos = []

    with zipfile.ZipFile(ARQUIVO_ZIP, 'w', zipfile.ZIP_DEFLATED) as zf:
        for caminho_abs in sorted(RAIZ.rglob('*')):
            if caminho_abs.is_dir():
                continue
            if caminho_abs == ARQUIVO_ZIP:
                continue

            caminho_rel = str(caminho_abs.relative_to(RAIZ))

            if deve_excluir(caminho_rel):
                arquivos_excluidos.append(caminho_rel)
                continue

            zf.write(caminho_abs, arcname=caminho_rel)
            arquivos_incluidos.append(caminho_rel)

    tamanho_mb = ARQUIVO_ZIP.stat().st_size / (1024 * 1024)

    print(f"\n{'=' * 60}")
    print(f"ZIP GERADO: {ARQUIVO_ZIP.name}")
    print(f"Tamanho:    {tamanho_mb:.1f} MB")
    print(f"Arquivos incluídos: {len(arquivos_incluidos)}")
    print(f"Arquivos excluídos: {len(arquivos_excluidos)}")
    print(f"{'=' * 60}")

    print("\nArquivos incluídos no ZIP:")
    for f in arquivos_incluidos:
        print(f"  + {f}")

    print(f"\nArquivo ZIP pronto em: {ARQUIVO_ZIP}")
    print("\nPróximos passos no Railway:")
    print("  1. Na aba 'Fonte' -> 'Upload', arraste o arquivo dose2risk_deploy.zip")
    print("  2. Em 'Construção' -> mantenha 'Dockerfile' selecionado")
    print("  3. Configure as variáveis de ambiente:")
    print("     FLASK_SECRET_KEY = <chave segura>")
    print("     FLASK_ENV = production")
    print("  4. Clique em 'Implantar'")


if __name__ == '__main__':
    gerar_zip()
