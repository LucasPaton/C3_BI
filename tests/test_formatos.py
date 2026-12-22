import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from formatos import br, faixa_curta  # noqa: E402


def test_br():
    assert br(1234567) == "1.234.567"
    assert br(1234.5, 1) == "1.234,5"
    assert br(1.08, 2) == "1,08"


def test_faixa_curta():
    assert faixa_curta("0 a 4 anos") == "0-4"
    assert faixa_curta("05 a 9 anos") == "5-9"
    assert faixa_curta("10 a 19 anos") == "10-19"
    assert faixa_curta("30-39") == "30-39"
    assert faixa_curta("80 a 89 anos") == "80+"
    assert faixa_curta("90 anos ou mais") == "80+"
    assert faixa_curta("Ignorado") is None
