import sys
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch
import psycopg
from psycopg.rows import dict_row
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from decimal import Decimal

from pydantic import ValidationError

from python.api import DB_DSN, CheckoutRequest, app

client = TestClient(app)


def test_get_estado_retorna_entidades_e_status_quarto():
    resp = client.get("/api/estado")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body.keys()) == {"quartos", "hospedes", "servicos", "reservas", "consumos"}
    assert len(body["quartos"]) > 0
    assert "status_codigo" in body["quartos"][0]
    assert body["quartos"][0]["status_codigo"] in {"DISPONIVEL", "OCUPADO", "LIMPEZA", "MANUTENCAO"}


def test_validacao_cadastro_hospede_invalido():
    resp = client.post("/api/hospedes", json={
        "nome": "A",
        "cpf": "123",
        "email": "invalido",
        "telefone": ""
    })
    assert resp.status_code in (400, 422)


def test_fluxo_api_reserva_preview_cancelamento_rn04():
    with psycopg.connect(DB_DSN, row_factory=dict_row) as conn:
        conn.autocommit = False
        # Impede que os endpoints fechem ou commitem a conexão de teste
        conn.commit = lambda: None
        conn.close = lambda: None

        with patch("python.api.get_conn", return_value=conn):
            estado = client.get("/api/estado").json()
            quarto_livre = next(q for q in estado["quartos"] if q["status_codigo"] == "DISPONIVEL")
            hospede = estado["hospedes"][0]

            entrada = date.today() + timedelta(days=3)
            saida = entrada + timedelta(days=2)

            resp_create = client.post("/api/reservas", json={
                "id_hospede": hospede["id_hospede"],
                "id_quarto": quarto_livre["id_quarto"],
                "numero_hospedes": 1,
                "data_checkin": entrada.isoformat(),
                "data_checkout": saida.isoformat(),
            })
            assert resp_create.status_code == 200
            id_reserva = resp_create.json()["id_reserva"]

            # Prévia com 3 dias de antecedência -> RN-04 exige 50% de 1 diária
            resp_prev = client.post(f"/api/reservas/{id_reserva}/preview-cancelamento")
            assert resp_prev.status_code == 200
            prev = resp_prev.json()
            assert prev["status_reserva"] == "CANCELADA"
            assert prev["taxa_multa_aplicada"] == round(quarto_livre["valor_diaria"] * 0.5, 2)

        conn.rollback()


def test_valor_recebido_do_checkout_e_decimal_com_duas_casas():
    """Dinheiro nunca fica em float: o JSON do navegador chega com ruído binário e vira Decimal com 2 casas."""
    req = CheckoutRequest(id_reserva=1, valor_recebido=1315.1000000000001)
    assert isinstance(req.valor_recebido, Decimal)
    assert req.valor_recebido == Decimal("1315.10")
    for invalido in (-1, 123456789.99, True):
        try:
            CheckoutRequest(id_reserva=1, valor_recebido=invalido)
        except ValidationError:
            continue
        raise AssertionError(f"valor_recebido={invalido!r} deveria ser recusado")
