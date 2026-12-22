"""Formatação para o dashboard: números em pt-BR e faixa etária padronizada."""

import re


def br(valor, casas: int = 0) -> str:
    """Número no formato brasileiro: 12.345,6."""
    return f"{valor:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def faixa_curta(texto) -> str | None:
    """'05 a 9 anos', '30-39' ou '90 anos ou mais' viram as faixas do gráfico (0-4, 5-9, 10-19 ... 80+)."""
    numeros = re.findall(r"\d+", str(texto))
    if not numeros:
        return None
    inicio = int(numeros[0])
    if inicio < 5:
        return "0-4"
    if inicio < 10:
        return "5-9"
    if inicio >= 80:
        return "80+"
    dezena = inicio // 10 * 10
    return f"{dezena}-{dezena + 9}"
