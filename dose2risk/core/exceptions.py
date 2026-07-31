"""
Exceções customizadas do sistema Dose2Risk.

Este módulo centraliza as exceções de domínio utilizadas na validação,
cálculo e agregação de riscos de radiação.
"""


class InvalidSexError(ValueError):
    """
    Exceção lançada quando o parâmetro de sexo fornecido é inválido.
    """
    pass


class RiskParameterValidationError(ValueError):
    """
    Exceção lançada quando há falha na validação semântica dos parâmetros do modelo.
    """
    pass


class EndpointMismatchError(TypeError):
    """
    Exceção lançada ao tentar agregar resultados com endpoints incompatíveis
    (ex: combinar incidência com mortalidade no índice CRI).
    """
    pass
