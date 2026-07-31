"""
Módulo de Agregação de Riscos para o sistema Dose2Risk.

Este módulo centraliza a lógica de agregação de riscos (ex: cálculo do CRI),
garantindo a filtragem de modelos não aplicáveis e a proteção contra a soma
heterogênea de endpoints de incidência e mortalidade, além de alertar e tratar
duplicidades de órgãos/tecidos.
"""

import logging
from typing import List, Dict, Any, Optional
from .exceptions import EndpointMismatchError


def aggregate_results(results: List[Dict[str, Any]]) -> Optional[float]:
    """
    Agrega uma lista de resultados de risco por somatório, ignorando itens
    não aplicáveis, impedindo a combinação de endpoints incompatíveis e
    protegendo contra duplicidade de tecidos.

    Args:
        results (List[Dict[str, Any]]): Lista de dicionários contendo ao menos:
            - "endpoint_type" (str): "incidence" ou "mortality" (obrigatório)
            - "value" (float, optional): Valor do risco (ERR)
            - "applicable" (bool, optional): Booleano indicando aplicabilidade
            - "target_tissue" ou "organ" (str, optional): Identificador do órgão

    Raises:
        EndpointMismatchError: Se houver ausência de 'endpoint_type' ou tentativa
            de agregar diretamente endpoints de incidência com mortalidade.

    Returns:
        Optional[float]: Somatório dos riscos aplicáveis, ou None em caso de duplicidade de tecidos.
    """
    if not results:
        return 0.0

    applicable_results = [
        r for r in results if r.get("applicable", True) is not False and r.get("value") is not None
    ]

    if not applicable_results:
        return 0.0

    # 1. Verificar obrigatoriedade de endpoint_type
    for r in applicable_results:
        if "endpoint_type" not in r or not r["endpoint_type"]:
            raise EndpointMismatchError(
                "Todo resultado elegível para agregação deve especificar obrigatoriamente 'endpoint_type'."
            )

    # 2. Verificar mistura de endpoints
    endpoints_present = {r["endpoint_type"] for r in applicable_results}
    if "incidence" in endpoints_present and "mortality" in endpoints_present:
        raise EndpointMismatchError(
            f"Bloqueio metodológico de agregação: não é permitido agregar diretamente endpoints de incidência "
            f"e mortalidade no mesmo índice (endpoints detectados: {endpoints_present})."
        )

    # 3. Verificar duplicidade de tecidos/órgãos (Decisão do Usuário: alertar no log e retornar None)
    seen_organs = set()
    for r in applicable_results:
        organ_id = r.get("target_tissue") or r.get("organ") or r.get("hotspot_organ")
        if organ_id:
            if organ_id in seen_organs:
                logging.warning(
                    f"AUDIT_WARNING: Órgão/tecido duplicado detectado na agregação: '{organ_id}'. "
                    f"Retornando None para o índice agregador por inconsistência."
                )
                return None
            seen_organs.add(organ_id)

    total_risk = sum(r["value"] for r in applicable_results)
    return total_risk
