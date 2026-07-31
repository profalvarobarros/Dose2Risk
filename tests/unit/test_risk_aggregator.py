"""
Testes Unitários para o Módulo de Agregação de Riscos (risk_aggregator.py).
"""
import pytest
from dose2risk.core.risk_aggregator import aggregate_results
from dose2risk.core.exceptions import EndpointMismatchError


def test_aggregate_results_empty():
    """Agregação de lista vazia deve retornar 0.0."""
    assert aggregate_results([]) == 0.0


def test_aggregate_results_ignores_non_applicable():
    """Agregação deve ignorar itens com applicable=False ou value=None."""
    results = [
        {"endpoint_type": "incidence", "value": 0.5, "applicable": True},
        {"endpoint_type": "incidence", "value": None, "applicable": False, "non_applicability_reason": "Homem"},
        {"endpoint_type": "incidence", "value": 0.3, "applicable": True},
    ]
    assert aggregate_results(results) == pytest.approx(0.8)


def test_aggregate_results_raises_on_endpoint_mismatch():
    """Agregação de endpoints heterogêneos ('incidence' + 'mortality') deve lançar EndpointMismatchError."""
    results = [
        {"endpoint_type": "incidence", "value": 0.5, "applicable": True},
        {"endpoint_type": "mortality", "value": 0.2, "applicable": True},
    ]
    with pytest.raises(EndpointMismatchError):
        aggregate_results(results)
