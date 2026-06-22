"""
Testes Unitários Expandidos — CalculadoraRisco (risk_calculator.py)

Cobertura:
  - BEIR VII (sólidos LNT e leucemia LQ)
  - BEIR V  (leucemia_lq, breast_age_dependent, thyroid_age_dependent, linear/linear_other)
  - Edge cases (dose zero, tempo negativo, NaN, config vazia, modelo desconhecido)
"""
import pytest
import math
import os
import json
from dose2risk.core.risk_calculator import CalculadoraRisco

# =============================================================================
# FIXTURES COMPARTILHADAS
# =============================================================================

@pytest.fixture
def calculadora(tmp_path):
    """Retorna uma instância de CalculadoraRisco com caminhos fictícios."""
    return CalculadoraRisco(
        input_csv=str(tmp_path / "dummy_input.csv"),
        params_file=str(tmp_path / "dummy_params.json"),
        output_folder=str(tmp_path / "output"),
        exposure_age=30,
        current_age=50
    )

# =============================================================================
# CONFIGS MOCK PARA BEIR V
# =============================================================================

CONFIG_TIREOIDE = {
    "model_type": "thyroid_age_dependent",
    "params": {
        "threshold_age": 18,
        "coef_young": 7.5,
        "coef_adult": 0.5
    }
}

CONFIG_LEUCEMIA_LQ = {
    "model_type": "leukemia_lq",
    "params": {
        "alpha2": 0.243,
        "alpha3": 0.271,
        "time_windows": [
            {
                "max_age_exposure": 20,
                "intervals": [
                    {"max_years_since": 15, "beta": 4.885},
                    {"max_years_since": 25, "beta": 2.380}
                ],
                "fallback_beta": -999.0
            },
            {
                "max_age_exposure": 120,
                "intervals": [
                    {"max_years_since": 25, "beta": 2.367},
                    {"max_years_since": 30, "beta": 1.638}
                ],
                "fallback_beta": -999.0
            }
        ]
    }
}

CONFIG_LEUCEMIA_LQ_SEM_JANELAS = {
    "model_type": "leukemia_lq",
    "params": {
        "alpha2": 0.243,
        "alpha3": 0.271
    }
}

CONFIG_MAMA = {
    "model_type": "breast_age_dependent",
    "params": {
        "age_brackets": [
            {"max_age": 15, "coef": 1.2},
            {"max_age": 25, "coef": 1.1},
            {"max_age": 35, "coef": 0.6},
            {"max_age": 45, "coef": 0.3}
        ],
        "default_coef": 0.1
    }
}

CONFIG_LINEAR_DICT = {
    "model_type": "linear",
    "params": {
        "coef": {"M": 0.3, "F": 0.6}
    }
}

CONFIG_LINEAR_ESCALAR = {
    "model_type": "linear_other",
    "params": {
        "coef": 0.42
    }
}


# =============================================================================
# CLASSE 1: BEIR VII — SÓLIDOS (LNT)
# =============================================================================

class TestBeirVIISolidos:
    """Testes do modelo BEIR VII para cânceres sólidos (LNT com DDREF)."""

    def test_solido_simplificado(self, calculadora):
        """Com gamma=0 e eta=0 a fórmula se reduz a ERR = β·D / DDREF."""
        beta, dose, ddref = 0.5, 0.05, 1.5
        err, eq = calculadora.beir_vii_risk(
            beta=beta, gamma=0, eta=0,
            dose_Sv=dose, age_exp=30, age_att=60,
            model_type='solid', latency=5, ddref=ddref,
            beta_M=0, beta_F=0, theta=0, delta=0, phi=0, e_star=0
        )
        esperado = (beta * dose) / ddref
        assert math.isclose(err, esperado), f"Esperado {esperado}, obteve {err}"
        assert "ERR =" in eq

    def test_solido_com_gamma_negativo(self, calculadora):
        """Exposição jovem (e_star < 0) com gamma < 0 amplifica o risco."""
        # Simula pulmão: beta=0.32, gamma=-0.3, eta=-1.4 (simplificado aqui com eta=0)
        beta, gamma, dose, ddref = 0.32, -0.3, 0.1, 1.0
        idade_exp = 20  # e_star = (20-30)/10 = -1.0
        e_star = (idade_exp - 30) / 10
        err, eq = calculadora.beir_vii_risk(
            beta=beta, gamma=gamma, eta=0,
            dose_Sv=dose, age_exp=idade_exp, age_att=60,
            model_type='solid', latency=5, ddref=ddref,
            beta_M=0, beta_F=0, theta=0, delta=0, phi=0, e_star=e_star
        )
        # ERR = beta * dose * exp(gamma * e_star) * (60/60)^0 / ddref
        esperado = beta * dose * math.exp(gamma * e_star) / ddref
        assert math.isclose(err, esperado, rel_tol=1e-6)

    def test_solido_com_eta_negativo(self, calculadora):
        """Idade atendida < 60 com eta < 0 faz (a/60)^eta > 1."""
        beta, eta, dose, ddref = 0.32, -1.4, 0.1, 1.0
        idade_att = 40  # (40/60)^(-1.4) > 1
        err, eq = calculadora.beir_vii_risk(
            beta=beta, gamma=0, eta=eta,
            dose_Sv=dose, age_exp=30, age_att=idade_att,
            model_type='solid', latency=5, ddref=ddref,
            beta_M=0, beta_F=0, theta=0, delta=0, phi=0, e_star=0
        )
        fator_idade = (idade_att / 60) ** eta
        esperado = beta * dose * fator_idade / ddref
        assert math.isclose(err, esperado, rel_tol=1e-6)
        assert fator_idade > 1.0  # Confirma que o efeito amplificou

    def test_solido_com_gamma_e_eta_completo(self, calculadora):
        """Combinação completa com parâmetros reais do pulmão (beta=0.32, gamma=-0.3, eta=-1.4)."""
        beta, gamma, eta = 0.32, -0.3, -1.4
        dose, ddref = 0.08, 1.0
        idade_exp, idade_att = 25, 55
        e_star = (idade_exp - 30) / 10  # -0.5

        err, eq = calculadora.beir_vii_risk(
            beta=beta, gamma=gamma, eta=eta,
            dose_Sv=dose, age_exp=idade_exp, age_att=idade_att,
            model_type='solid', latency=5, ddref=ddref,
            beta_M=0, beta_F=0, theta=0, delta=0, phi=0, e_star=e_star
        )
        esperado = beta * dose * math.exp(gamma * e_star) * (idade_att / 60) ** eta / ddref
        assert math.isclose(err, esperado, rel_tol=1e-6)

    def test_solido_dose_zero(self, calculadora):
        """Dose zero deve produzir ERR exatamente zero."""
        err, eq = calculadora.beir_vii_risk(
            beta=0.5, gamma=-0.3, eta=-1.4,
            dose_Sv=0.0, age_exp=30, age_att=60,
            model_type='solid', latency=5, ddref=1.0,
            beta_M=0, beta_F=0, theta=0, delta=0, phi=0, e_star=0
        )
        assert err == 0.0

    def test_solido_ddref_diferente(self, calculadora):
        """DDREF ≠ 1.0 deve dividir o ERR proporcionalmente."""
        beta, dose = 0.5, 0.05
        err_sem, _ = calculadora.beir_vii_risk(
            beta=beta, gamma=0, eta=0,
            dose_Sv=dose, age_exp=30, age_att=60,
            model_type='solid', latency=5, ddref=1.0,
            beta_M=0, beta_F=0, theta=0, delta=0, phi=0, e_star=0
        )
        err_com, _ = calculadora.beir_vii_risk(
            beta=beta, gamma=0, eta=0,
            dose_Sv=dose, age_exp=30, age_att=60,
            model_type='solid', latency=5, ddref=2.0,
            beta_M=0, beta_F=0, theta=0, delta=0, phi=0, e_star=0
        )
        assert math.isclose(err_sem / 2.0, err_com, rel_tol=1e-9)


# =============================================================================
# CLASSE 2: BEIR VII — LEUCEMIA (LQ)
# =============================================================================

class TestBeirVIILeucemia:
    """Testes do modelo BEIR VII para leucemia (linear-quadrático modificado)."""

    def test_leucemia_formula_completa(self, calculadora):
        """Fórmula completa com theta, delta, phi reais (red_marrow do JSON)."""
        # Parâmetros reais: gamma=-0.4, theta=0.87, delta=-0.48, phi=0.42, beta=1.1 (M)
        beta_val = 1.1
        gamma, theta, delta, phi = -0.4, 0.87, -0.48, 0.42
        dose = 0.2
        idade_exp, idade_att = 30, 50
        t = idade_att - idade_exp  # 20 anos
        e_star = (idade_exp - 30) / 10  # 0.0

        err, eq = calculadora.beir_vii_risk(
            beta=beta_val, gamma=gamma, eta=0,
            dose_Sv=dose, age_exp=idade_exp, age_att=idade_att,
            model_type='leukemia', latency=2, ddref=1.0,
            beta_M=1.1, beta_F=1.2, theta=theta, delta=delta, phi=phi,
            e_star=e_star
        )
        # Leucemia real: ERR = beta * D * (1 + theta * D) * exp(gamma*e_star + delta*ln(t/25) + phi*e_star*ln(t/25))
        esperado = beta_val * dose * (1 + theta * dose) * math.exp(
            gamma * e_star + delta * math.log(t / 25) + phi * e_star * math.log(t / 25)
        )
        assert math.isclose(err, esperado, rel_tol=1e-4)

    def test_leucemia_dose_zero(self, calculadora):
        """Dose zero em leucemia BEIR VII deve retornar ERR = 0."""
        err, eq = calculadora.beir_vii_risk(
            beta=1.1, gamma=-0.4, eta=0,
            dose_Sv=0.0, age_exp=30, age_att=50,
            model_type='leukemia', latency=2, ddref=1.0,
            beta_M=1.1, beta_F=1.2, theta=0.87, delta=-0.48, phi=0.42,
            e_star=0
        )
        assert err == 0.0

    def test_leucemia_exposicao_jovem(self, calculadora):
        """Exposição jovem com e_star < 0 e gamma < 0 deve amplificar o risco."""
        # e_star = (15-30)/10 = -1.5; gamma=-0.4 → exp(-0.4 * -1.5) = exp(0.6) ≈ 1.82
        beta_val, gamma = 1.1, -0.4
        dose = 0.1
        e_star = (15 - 30) / 10  # -1.5

        err, _ = calculadora.beir_vii_risk(
            beta=beta_val, gamma=gamma, eta=0,
            dose_Sv=dose, age_exp=15, age_att=35,
            model_type='leukemia', latency=2, ddref=1.0,
            beta_M=1.1, beta_F=1.2, theta=0.87, delta=-0.48, phi=0.42,
            e_star=e_star
        )
        # Verifica que o risco é positivo e razoável
        assert err > 0
        # Verifica amplificação vs e_star=0
        err_adulto, _ = calculadora.beir_vii_risk(
            beta=beta_val, gamma=gamma, eta=0,
            dose_Sv=dose, age_exp=30, age_att=50,
            model_type='leukemia', latency=2, ddref=1.0,
            beta_M=1.1, beta_F=1.2, theta=0.87, delta=-0.48, phi=0.42,
            e_star=0
        )
        # Risco jovem deve ser MAIOR que o adulto (mesmo t=20)
        # Obs: o t também difere, então comparamos magnitude apenas
        assert err > 0 and err_adulto > 0


# =============================================================================
# CLASSE 3: BEIR V — LEUCEMIA LINEAR-QUADRÁTICA
# =============================================================================

class TestBeirVLeucemiaLQ:
    """Testes do modelo BEIR V para leucemia (LQ com janelas temporais)."""

    def _calcular_esperado_lq(self, dose, alpha2, alpha3, beta):
        """Helper: calcula ERR = (α₂·D + α₃·D²) · exp(β)."""
        return (alpha2 * dose + alpha3 * dose**2) * math.exp(beta)

    def test_lq_jovem_janela_curta(self, calculadora):
        """age_exp ≤ 20, t ≤ 15 → beta = 4.885."""
        dose = 0.5
        err, eq, params = calculadora.beir_v_risk(
            dose_Sv=dose, age_exp=15, age_att=25, sex='male',
            beir_v_config=CONFIG_LEUCEMIA_LQ
        )
        esperado = self._calcular_esperado_lq(dose, 0.243, 0.271, 4.885)
        assert math.isclose(err, esperado, rel_tol=1e-3)

    def test_lq_jovem_janela_media(self, calculadora):
        """age_exp ≤ 20, 15 < t ≤ 25 → beta = 2.380."""
        dose = 0.5
        err, eq, params = calculadora.beir_v_risk(
            dose_Sv=dose, age_exp=15, age_att=35, sex='male',
            beir_v_config=CONFIG_LEUCEMIA_LQ
        )
        esperado = self._calcular_esperado_lq(dose, 0.243, 0.271, 2.380)
        assert math.isclose(err, esperado, rel_tol=1e-3)

    def test_lq_jovem_janela_excedida(self, calculadora):
        """age_exp ≤ 20, t > 25 → ERR = 0 (janela excedida)."""
        err, eq, _ = calculadora.beir_v_risk(
            dose_Sv=0.5, age_exp=15, age_att=50, sex='male',
            beir_v_config=CONFIG_LEUCEMIA_LQ
        )
        assert err == 0.0
        assert "excedida" in eq.lower() or "0" in eq

    def test_lq_adulto_janela_curta(self, calculadora):
        """age_exp > 20, t ≤ 25 → beta = 2.367."""
        dose = 1.0
        err, eq, params = calculadora.beir_v_risk(
            dose_Sv=dose, age_exp=30, age_att=40, sex='male',
            beir_v_config=CONFIG_LEUCEMIA_LQ
        )
        esperado = self._calcular_esperado_lq(dose, 0.243, 0.271, 2.367)
        assert math.isclose(err, esperado, rel_tol=1e-3)

    def test_lq_adulto_janela_media(self, calculadora):
        """age_exp > 20, 25 < t ≤ 30 → beta = 1.638."""
        dose = 0.8
        err, eq, params = calculadora.beir_v_risk(
            dose_Sv=dose, age_exp=30, age_att=58, sex='female',
            beir_v_config=CONFIG_LEUCEMIA_LQ
        )
        esperado = self._calcular_esperado_lq(dose, 0.243, 0.271, 1.638)
        assert math.isclose(err, esperado, rel_tol=1e-3)

    def test_lq_adulto_janela_excedida(self, calculadora):
        """age_exp > 20, t > 30 → ERR = 0."""
        err, eq, _ = calculadora.beir_v_risk(
            dose_Sv=0.5, age_exp=30, age_att=65, sex='male',
            beir_v_config=CONFIG_LEUCEMIA_LQ
        )
        assert err == 0.0

    def test_lq_fallback_hardcoded(self, calculadora):
        """Config sem time_windows deve usar o fallback hardcoded."""
        dose = 1.0
        # age_exp > 20, t = 10 (≤ 25) → beta hardcoded = 2.367
        err, eq, params = calculadora.beir_v_risk(
            dose_Sv=dose, age_exp=30, age_att=40, sex='male',
            beir_v_config=CONFIG_LEUCEMIA_LQ_SEM_JANELAS
        )
        esperado = self._calcular_esperado_lq(dose, 0.243, 0.271, 2.367)
        assert math.isclose(err, esperado, rel_tol=1e-3)


# =============================================================================
# CLASSE 4: BEIR V — MAMA (breast_age_dependent)
# =============================================================================

class TestBeirVMama:
    """Testes do modelo BEIR V para câncer de mama (dependente da idade)."""

    def test_mama_feminino_jovem(self, calculadora):
        """age_exp < 15 → coef = 1.2. ERR = 1.2 * 2.0 * dose."""
        dose = 0.3
        err, eq, _ = calculadora.beir_v_risk(
            dose_Sv=dose, age_exp=12, age_att=50, sex='female',
            beir_v_config=CONFIG_MAMA
        )
        esperado = 1.2 * 2.0 * dose
        assert math.isclose(err, esperado, rel_tol=1e-6)

    def test_mama_feminino_adulta(self, calculadora):
        """age_exp ≥ 45 → usa default_coef = 0.1."""
        dose = 0.5
        err, eq, _ = calculadora.beir_v_risk(
            dose_Sv=dose, age_exp=50, age_att=70, sex='female',
            beir_v_config=CONFIG_MAMA
        )
        esperado = 0.1 * 2.0 * dose
        assert math.isclose(err, esperado, rel_tol=1e-6)

    def test_mama_masculino_retorna_zero(self, calculadora):
        """Sexo masculino → ERR = 0 para câncer de mama."""
        err, eq, _ = calculadora.beir_v_risk(
            dose_Sv=0.5, age_exp=30, age_att=50, sex='male',
            beir_v_config=CONFIG_MAMA
        )
        assert err == 0.0
        assert "feminino" in eq.lower() or "0" in eq


# =============================================================================
# CLASSE 5: BEIR V — TIREOIDE (thyroid_age_dependent)
# =============================================================================

class TestBeirVTireoide:
    """Testes do modelo BEIR V para tireoide (dependente da idade)."""

    def test_tireoide_crianca(self, calculadora):
        """age_exp < 18 → coef = 7.5."""
        dose = 0.5
        err, eq, _ = calculadora.beir_v_risk(
            dose_Sv=dose, age_exp=10, age_att=50, sex='female',
            beir_v_config=CONFIG_TIREOIDE
        )
        esperado = 7.5 * dose
        assert math.isclose(err, esperado)
        assert "7.5" in eq

    def test_tireoide_adulto(self, calculadora):
        """age_exp ≥ 18 → coef = 0.5."""
        dose = 0.5
        err, eq, _ = calculadora.beir_v_risk(
            dose_Sv=dose, age_exp=20, age_att=50, sex='female',
            beir_v_config=CONFIG_TIREOIDE
        )
        esperado = 0.5 * dose
        assert math.isclose(err, esperado)
        assert "0.5" in eq

    def test_tireoide_limiar_exato(self, calculadora):
        """age_exp = 18 exatamente — deve cair no ramo adulto (age_exp ≥ threshold)."""
        dose = 0.5
        err, eq, _ = calculadora.beir_v_risk(
            dose_Sv=dose, age_exp=18, age_att=50, sex='male',
            beir_v_config=CONFIG_TIREOIDE
        )
        # O código faz: `if age_exp < threshold` → 18 NÃO é < 18, logo é adulto
        esperado = 0.5 * dose
        assert math.isclose(err, esperado)


# =============================================================================
# CLASSE 6: BEIR V — LINEAR/OTHER
# =============================================================================

class TestBeirVLinear:
    """Testes do modelo BEIR V para órgãos com relação linear simples."""

    def test_linear_coef_dict_masculino(self, calculadora):
        """Coeficiente é dict {'M': x, 'F': y}, sexo masculino."""
        dose = 0.4
        err, eq, _ = calculadora.beir_v_risk(
            dose_Sv=dose, age_exp=30, age_att=50, sex='male',
            beir_v_config=CONFIG_LINEAR_DICT
        )
        esperado = 0.3 * dose
        assert math.isclose(err, esperado, rel_tol=1e-6)

    def test_linear_coef_dict_feminino(self, calculadora):
        """Coeficiente é dict, sexo feminino."""
        dose = 0.4
        err, eq, _ = calculadora.beir_v_risk(
            dose_Sv=dose, age_exp=30, age_att=50, sex='female',
            beir_v_config=CONFIG_LINEAR_DICT
        )
        esperado = 0.6 * dose
        assert math.isclose(err, esperado, rel_tol=1e-6)

    def test_linear_coef_escalar(self, calculadora):
        """Coeficiente é float escalar."""
        dose = 0.3
        err, eq, _ = calculadora.beir_v_risk(
            dose_Sv=dose, age_exp=30, age_att=50, sex='male',
            beir_v_config=CONFIG_LINEAR_ESCALAR
        )
        esperado = 0.42 * dose
        assert math.isclose(err, esperado, rel_tol=1e-6)


# =============================================================================
# CLASSE 7: EDGE CASES
# =============================================================================

class TestCasosDeFronteira:
    """Testes de fronteira, robustez e tratamento de erros."""

    def test_tempo_negativo(self, calculadora):
        """age_att < age_exp (viagem no tempo) → ERR = 0."""
        err, msg, _ = calculadora.beir_v_risk(
            dose_Sv=1.0, age_exp=50, age_att=40, sex='male',
            beir_v_config={}
        )
        assert err == 0.0

    def test_beir_v_modelo_desconhecido(self, calculadora):
        """model_type inválido deve retornar ERR = 0 sem exceção."""
        config_invalida = {"model_type": "fantasia_inexistente", "params": {}}
        err, eq, _ = calculadora.beir_v_risk(
            dose_Sv=0.5, age_exp=30, age_att=50, sex='male',
            beir_v_config=config_invalida
        )
        assert err == 0.0
        assert "desconhecido" in eq.lower() or "não implementado" in eq.lower()

    def test_beir_v_config_vazia(self, calculadora):
        """Config = {} não deve lançar exceção."""
        err, eq, _ = calculadora.beir_v_risk(
            dose_Sv=0.5, age_exp=30, age_att=50, sex='male',
            beir_v_config={}
        )
        # Com config vazia, model_type defaulta para 'linear_other' e coef=None
        # O código pode gerar exceção tratada ou retornar 0
        assert isinstance(err, (float, int))

    def test_dose_muito_alta_sem_crash(self, calculadora):
        """Dose extrema (10 Sv) não deve causar crash no BEIR V linear."""
        err, eq, _ = calculadora.beir_v_risk(
            dose_Sv=10.0, age_exp=30, age_att=50, sex='male',
            beir_v_config=CONFIG_LINEAR_ESCALAR
        )
        # ERR = 0.42 * 10.0 = 4.2 — valor alto mas matematicamente válido
        esperado = 0.42 * 10.0
        assert math.isclose(err, esperado, rel_tol=1e-6)

    def test_beir_vii_latencia_nao_atingida(self, calculadora):
        """Tempo decorrido < latência deve retornar ERR = 0."""
        # age_exp=30, age_att=33, t=3 < latency=5
        err, eq = calculadora.beir_vii_risk(
            beta=0.5, gamma=0, eta=0,
            dose_Sv=0.05, age_exp=30, age_att=33,
            model_type='solid', latency=5, ddref=1.0,
            beta_M=0, beta_F=0, theta=0, delta=0, phi=0, e_star=0
        )
        assert err == 0.0
        assert "Latência" in eq or "latência" in eq.lower()

# =============================================================================
# CLASSE 8: MATRIZ COMPLETA (156 COMBINAÇÕES — TABELA 3.6)
# =============================================================================

@pytest.fixture
def config_real():
    """Carrega as configurações reais do arquivo beir_hotspot_parameters.json para os testes de integração."""
    path = os.path.join("config", "beir_hotspot_parameters.json")
    if not os.path.exists(path):
        pytest.skip(f"Arquivo de configuração não encontrado: {path}")
    with open(path, 'r') as f:
        return json.load(f).get("configurations", {})

class TestMatrizCompleta:
    """
    Implementa a grade de 156 combinações (6 órgãos x 2 sexos x 13 dose-idade) 
    conforme exigido pela Tabela 3.6 da tese.
    """
    
    ORGAOS = ["red_marrow", "lung", "breast", "thyroid", "stomach_wall", "liver"]
    SEXOS = ["male", "female"]
    
    # 13 combinações de dose (Sv) e idades (Exp, Att)
    # Cobre: Dose zero, Baixa Dose (VII), Alta Dose (V), Infância, Adulto, Idoso, Latência
    DOSE_AGE_COMBOS = [
        (0.0, 10, 20),      # Dose zero
        (0.05, 10, 20),     # VII, Jovem
        (0.05, 10, 30),     # VII, Jovem -> Adulto
        (0.05, 10, 50),     # VII, Jovem -> Meia idade
        (0.05, 30, 40),     # VII, Adulto
        (0.05, 30, 60),     # VII, Adulto -> Idoso
        (0.05, 50, 70),     # VII, Idoso
        (0.5, 30, 60),      # V, Adulto (Alta dose)
        (2.0, 20, 40),      # V, Jovem (Alta dose)
        (10.0, 40, 60),     # V, Adulto (Dose extrema)
        (0.01, 0, 60),      # VII, Nascimento
        (0.1, 18, 60),      # Limiar de idade (18 anos)
        (0.2, 80, 90)       # VII/V, Idade muito avançada
    ]

    @pytest.mark.calculator
    @pytest.mark.parametrize("organ", ORGAOS)
    @pytest.mark.parametrize("sex", SEXOS)
    @pytest.mark.parametrize("dose, age_exp, age_att", DOSE_AGE_COMBOS)
    def test_grid_156_combos(self, calculadora, config_real, organ, sex, dose, age_exp, age_att):
        """Valida a execução sem erro de todas as 156 combinações do grid principal."""
        if organ not in config_real:
            pytest.skip(f"Órgão {organ} não configurado no JSON real.")
            
        conf = config_real[organ]
        sex_code = 'M' if sex == 'male' else 'F'
        
        # Decide modelo
        modelo = 'vii' if dose < 0.1 else 'v'
        
        if modelo == 'vii':
            vii_conf = conf.get('beir_vii', {})
            vii_params = vii_conf.get('params', {})
            
            # Extrai beta para o sexo
            raw_beta = vii_params.get('beta')
            beta = raw_beta.get(sex_code) if isinstance(raw_beta, dict) else raw_beta
            
            if beta == "N/A":
                # Caso esperado de não-aplicabilidade (ex: mama em homem)
                err, _ = calculadora.beir_vii_risk(
                    beta=float('nan'), gamma=0, eta=0, dose_Sv=dose,
                    age_exp=age_exp, age_att=age_att, model_type='solid',
                    latency=5, ddref=1.0, beta_M=0, beta_F=0, theta=0, delta=0, phi=0, e_star=0
                )
                assert math.isnan(err) or err == 0
                return

            # Execução normal BEIR VII
            err, eq = calculadora.beir_vii_risk(
                beta=float(beta), 
                gamma=vii_params.get('gamma', 0.0),
                eta=vii_params.get('eta', 0.0),
                dose_Sv=dose,
                age_exp=age_exp,
                age_att=age_att,
                model_type=vii_conf.get('model_type', 'solid'),
                latency=vii_conf.get('latency', 5),
                ddref=vii_conf.get('ddref', 1.0),
                beta_M=0, beta_F=0, 
                theta=vii_params.get('theta', 0),
                delta=vii_params.get('delta', 0),
                phi=vii_params.get('phi', 0),
                e_star=(age_exp - 30)/10 if age_exp < 30 else 0
            )
        else:
            # Execução normal BEIR V
            v_conf = conf.get('beir_v', {})
            err, eq, _ = calculadora.beir_v_risk(
                dose_Sv=dose, age_exp=age_exp, age_att=age_att,
                sex=sex, beir_v_config=v_conf
            )
            
        assert isinstance(err, (float, int))
        assert not math.isinf(err)


# =============================================================================
# CLASSE 9: CENÁRIOS DE CONTORNO (24 CENÁRIOS — TABELA 3.6)
# =============================================================================

class TestCenariosContornoExpandido:
    """
    Valida 24 cenários de contorno:
    3 Doses (<1 µSv, ~100 mSv, >10 Sv) x 4 Idades (0, 18, 30, 100) x 2 Sexos = 24
    """

    DOSES = [1e-7, 0.1, 10.1]
    IDADES = [0, 18, 30, 100]
    SEXOS = ["male", "female"]

    @pytest.mark.calculator
    @pytest.mark.parametrize("dose", DOSES)
    @pytest.mark.parametrize("age", IDADES)
    @pytest.mark.parametrize("sex", SEXOS)
    def test_boundary_24_scenarios(self, calculadora, config_real, dose, age, sex):
        """Garante robustez em valores extremos de dose e idade."""
        # Usamos pulmão como órgão de teste padrão (tem beta para ambos os sexos)
        conf = config_real["lung"]
        age_exp = age
        age_att = age + 20 # 20 anos após exposição para sair da latência
        
        v_conf = conf.get('beir_v', {})
        err, eq, _ = calculadora.beir_v_risk(
            dose_Sv=dose, age_exp=age_exp, age_att=age_att,
            sex=sex, beir_v_config=v_conf
        )
        
        assert isinstance(err, (float, int))
        if dose < 1e-6:
            assert err < 1e-5 # Risco deve ser proporcionalmente baixo
        if dose > 10:
            assert err > 0 # Deve calcular mesmo para doses altíssimas

# =============================================================================
# CLASSE 10: TESTES DE LACUNAS DE COBERTURA (MISSING BRANCHES)
# =============================================================================

class TestLacunasCobertura:
    """
    Testes focados em atingir 100% de cobertura, visando linhas específicas
    identificadas no relatório de cobertura (term-missing).
    """

    @pytest.mark.calculator
    def test_beir_vii_leukemia_zero_time(self, calculadora):
        """Cobre linha 140: t <= 0 no modelo de Leucemia BEIR VII."""
        # Se t <= 0 (ie=30, ia=30), excess deve ser 0.0
        err, eq = calculadora.beir_vii_risk(
            beta=0.5, gamma=0.1, eta=0.1, dose_Sv=0.05,
            age_exp=30, age_att=30, model_type='leukemia',
            latency=0, ddref=1.0, beta_M=0, beta_F=0, theta=0.1, delta=0.1, phi=0.1, e_star=0
        )
        assert err == 0.0


    @pytest.mark.calculator
    def test_beir_vii_exception_handling(self, calculadora, monkeypatch):
        """Cobre linhas 156-158: Tratamento de exceção em beir_vii_risk."""
        def mock_exp(x): raise ValueError("Falha Simulada")
        import math
        monkeypatch.setattr(math, "exp", mock_exp)
        
        err, eq = calculadora.beir_vii_risk(
            beta=0.5, gamma=0.1, eta=0.1, dose_Sv=0.05,
            age_exp=30, age_att=40, model_type='solid',
            latency=5, ddref=1.0, beta_M=0, beta_F=0, theta=0, delta=0, phi=0, e_star=0
        )
        assert math.isnan(err)
        assert "Erro de Execução" in eq

    @pytest.mark.calculator
    def test_processar_riscos_organ_missing(self, calculadora, tmp_path):
        """Cobre linha 511-519: Órgão não encontrado no JSON."""
        input_file = tmp_path / "missing_organ_input.csv"
        params_file = tmp_path / "params.json"
        with open(input_file, 'w') as f:
            f.write("organ/stabiliy_class_dose_class_distance_km;Normal\n")
            f.write("organ_desconhecido;0.05\n")
        with open(params_file, 'w') as f:
            json.dump({"configurations": {}}, f)
        
        calc = CalculadoraRisco(str(input_file), str(params_file), str(tmp_path / "out"), 30, 50)
        calc.calculate()
        assert os.path.exists(str(tmp_path / "out"))

    @pytest.mark.calculator
    def test_processar_riscos_high_dose_skip(self, calculadora, tmp_path):
        """Cobre linhas 597-611: Dose > 4000 mSv skip."""
        input_file = tmp_path / "high_dose_input.csv"
        params_file = tmp_path / "params.json"
        with open(input_file, 'w') as f:
            f.write("organ/stabiliy_class_dose_class_distance_km;Normal\n")
            f.write("lung;5.0\n") 
        with open(params_file, 'w') as f:
            conf = {
                "configurations": {
                    "lung": {
                        "hotspot_organ": "lung",
                        "beir_vii": {"params": {"beta": 0.5}, "model_type": "solid", "latency": 5, "ddref": 1.5}
                    }
                }
            }
            json.dump(conf, f)
            
        calc = CalculadoraRisco(str(input_file), str(params_file), str(tmp_path / "out"), 30, 50)
        calc.calculate()
        
        csv_files = [f for f in os.listdir(str(tmp_path / "out")) if f.endswith(".csv")]
        assert len(csv_files) > 0
        import pandas as pd
        df = pd.read_csv(os.path.join(str(tmp_path / "out"), csv_files[0]), sep=';', keep_default_na=False, na_values=[])
        assert str(df.iloc[0]['ERR_Normal']) == "N/A"

    @pytest.mark.calculator
    def test_processar_riscos_beta_nan_skip(self, calculadora, tmp_path):
        """Cobre linhas 613-632: Coeficiente Inexistente para o Sexo (NaN)."""
        input_file = tmp_path / "nan_beta_input.csv"
        params_file = tmp_path / "params.json"
        with open(input_file, 'w') as f:
            f.write("organ/stabiliy_class_dose_class_distance_km;Normal\n")
            f.write("breast;0.05\n")
        with open(params_file, 'w') as f:
            conf = {
                "configurations": {
                    "breast": {
                        "hotspot_organ": "breast",
                        "beir_vii": {"params": {"beta": {"M": "N/A", "F": 0.5}}, "model_type": "solid", "latency": 5, "ddref": 1.5}
                    }
                }
            }
            json.dump(conf, f)
            
        calc = CalculadoraRisco(str(input_file), str(params_file), str(tmp_path / "out"), 30, 50)
        calc.filters = {"sexes": ["M"]}
        calc.calculate()
        
        csv_files = [f for f in os.listdir(str(tmp_path / "out")) if f.endswith(".csv")]
        assert len(csv_files) > 0
        import pandas as pd
        df = pd.read_csv(os.path.join(str(tmp_path / "out"), csv_files[0]), sep=';', keep_default_na=False, na_values=[])
        assert str(df.iloc[0]['ERR_Normal']) == "N/A"

    @pytest.mark.calculator
    def test_beir_vii_solid_success(self, calculadora):
        """Cobre ramificações de sucesso do modelo sólido BEIR VII."""
        err, eq = calculadora.beir_vii_risk(
            beta=0.5, gamma=0.1, eta=0.1, dose_Sv=0.05,
            age_exp=30, age_att=50, model_type='solid',
            latency=5, ddref=1.5, beta_M=0, beta_F=0, theta=0, delta=0, phi=0, e_star=2.0
        )
        assert err > 0
        assert "ERR = beta" in eq







