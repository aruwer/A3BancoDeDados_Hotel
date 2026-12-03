import os
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator
import psycopg
from psycopg.rows import dict_row

app = FastAPI(title="API Hotel Host - Complemento Web")

DB_DSN = os.getenv(
    "PG_DSN",
    "host=localhost port=5432 dbname=hotel user=hotel password=hotel_lab_pwd"
)

FRONTEND_PATH = Path(__file__).resolve().parent.parent / "frontend" / "index.html"


def get_conn():
    return psycopg.connect(DB_DSN, row_factory=dict_row)


def serialize_row(row: dict) -> dict:
    out = {}
    for k, v in row.items():
        if isinstance(v, Decimal):
            out[k] = float(v)
        elif isinstance(v, datetime):
            out[k] = v.isoformat(sep=" ", timespec="minutes")
        elif isinstance(v, date):
            out[k] = v.isoformat()
        else:
            out[k] = v
    return out


STATUS_QUARTO_DB_TO_UI = {
    "DISPONIVEL": "Disponível",
    "OCUPADO": "Ocupado",
    "LIMPEZA": "Limpeza",
    "MANUTENCAO": "Manutenção",
}

STATUS_QUARTO_UI_TO_DB = {
    "Disponível": "DISPONIVEL",
    "DISPONIVEL": "DISPONIVEL",
    "Ocupado": "OCUPADO",
    "OCUPADO": "OCUPADO",
    "Limpeza": "LIMPEZA",
    "LIMPEZA": "LIMPEZA",
    "Manutenção": "MANUTENCAO",
    "MANUTENCAO": "MANUTENCAO",
}


@app.get("/")
def servir_frontend():
    return FileResponse(FRONTEND_PATH)


# --- Modelos de Entrada com Validação ---
class ReservaCreate(BaseModel):
    id_hospede: int = Field(gt=0)
    id_quarto: int = Field(gt=0)
    numero_hospedes: int = Field(default=1, ge=1, le=20)
    data_checkin: str
    data_checkout: str


class CheckoutRequest(BaseModel):
    id_reserva: int = Field(gt=0)
    # Dinheiro sempre em Decimal (regras.md, seção 11): float perde centavos e o CALL pode não achar a procedure.
    valor_recebido: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    forma_pagamento: Literal["PIX", "DINHEIRO", "CARTAO_CREDITO", "CARTAO_DEBITO"] = "PIX"

    @field_validator("valor_recebido", mode="before")
    @classmethod
    def arredondar_centavos(cls, v):
        """O JSON do navegador traz float (ex.: 1315.1000000000001); arredonda a 2 casas antes de validar."""
        if isinstance(v, bool):
            raise ValueError("Valor inválido.")
        if isinstance(v, (int, float)):
            return Decimal(str(v)).quantize(Decimal("0.01"))
        return v


class CancelarRequest(BaseModel):
    id_reserva: int = Field(gt=0)
    motivo: str | None = Field(default=None, max_length=255)


class ConsumoCreate(BaseModel):
    id_reserva: int = Field(gt=0)
    id_servico: int = Field(gt=0)
    quantidade: int = Field(ge=1, le=100)


class HospedeCreate(BaseModel):
    nome: str = Field(min_length=2, max_length=100)
    cpf: str = Field(min_length=11, max_length=14)
    email: str = Field(min_length=5, max_length=100)
    telefone: str = Field(default="", max_length=16)

    @field_validator("nome")
    @classmethod
    def validar_nome(cls, v: str) -> str:
        limpo = v.strip()
        if len(limpo) < 2:
            raise ValueError("Nome deve ter pelo menos 2 caracteres.")
        return limpo

    @field_validator("email")
    @classmethod
    def validar_email(cls, v: str) -> str:
        limpo = v.strip()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", limpo):
            raise ValueError("E-mail inválido.")
        return limpo


class QuartoStatusUpdate(BaseModel):
    status: str


# --- Carga completa do estado ---
@app.get("/api/estado")
def obter_estado_completo():
    try:
        with get_conn() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT id_hospede, nome_completo AS nome, cpf, email, COALESCE(telefone, '-') AS telefone
                FROM hospede
                ORDER BY id_hospede;
            """)
            hospedes = [serialize_row(r) for r in cur.fetchall()]

            cur.execute("""
                SELECT id_servico, nome_servico AS nome, valor_unitario AS preco
                FROM servico
                ORDER BY id_servico;
            """)
            servicos = [serialize_row(r) for r in cur.fetchall()]

            cur.execute("""
                SELECT id_consumo, id_reserva, id_servico, quantidade,
                       ROUND(valor_total_item / NULLIF(quantidade, 0), 2) AS valor_unitario,
                       valor_total_item,
                       TO_CHAR(COALESCE(data_consumo, NOW()), 'DD/MM HH24:MI') AS data_hora
                FROM consumo_servico
                ORDER BY id_consumo DESC;
            """)
            consumos = [serialize_row(r) for r in cur.fetchall()]

            cur.execute("""
                SELECT r.id_reserva, r.id_hospede, r.id_quarto,
                       r.numero_hospedes,
                       r.data_entrada_prevista AS data_checkin,
                       r.data_saida_prevista AS data_checkout,
                       r.status_reserva AS status,
                       COALESCE(r.valor_total_bruto, 0) AS valor_diarias,
                       COALESCE(r.percentual_desconto, 0) AS percentual_desconto,
                       COALESCE(r.taxa_checkout, 0) AS taxa_checkout,
                       r.valor_final_pago,
                       COALESCE(c.taxa_multa_aplicada, 0) AS multa_cancelamento,
                       COALESCE(c.valor_devido, 0) AS valor_devido_cancelamento,
                       c.motivo_cancelamento,
                       COALESCE((
                           SELECT SUM(CASE p.tipo WHEN 'PAGAMENTO' THEN p.valor ELSE -p.valor END)
                           FROM pagamento p
                           WHERE p.id_reserva = r.id_reserva
                       ), 0) AS total_pago
                FROM reserva r
                LEFT JOIN cancelamento c ON c.id_reserva = r.id_reserva
                ORDER BY r.id_reserva;
            """)
            reservas = []
            for row in cur.fetchall():
                r = serialize_row(row)
                if r["status"] in ("CANCELADA", "NO-SHOW"):
                    r["valor_total"] = r["multa_cancelamento"]
                elif r["valor_final_pago"] is not None:
                    r["valor_total"] = r["valor_final_pago"]
                else:
                    r["valor_total"] = r["valor_diarias"]
                reservas.append(r)

            cur.execute("""
                SELECT q.id_quarto,
                       q.numero_quarto AS numero,
                       COALESCE(q.andar, 1) AS andar,
                       c.nome_categoria AS categoria,
                       c.capacidade_maxima AS capacidade,
                       c.valor_diaria_base AS valor_diaria,
                       q.status_quarto
                FROM quarto q
                JOIN categoria_quarto c ON c.id_categoria = q.id_categoria
                ORDER BY q.numero_quarto;
            """)
            quartos = []
            for row in cur.fetchall():
                q = serialize_row(row)
                st_db = q.pop("status_quarto")
                q["status_codigo"] = st_db
                q["status"] = STATUS_QUARTO_DB_TO_UI.get(st_db, st_db)
                quartos.append(q)

        return {
            "quartos": quartos,
            "hospedes": hospedes,
            "servicos": servicos,
            "reservas": reservas,
            "consumos": consumos,
        }
    except psycopg.Error as e:
        raise HTTPException(status_code=500, detail=e.diag.message_primary or str(e))


# --- Operações de Negócio ---
@app.post("/api/reservas")
def criar_reserva(payload: ReservaCreate):
    try:
        d_in = date.fromisoformat(payload.data_checkin)
        d_out = date.fromisoformat(payload.data_checkout)
        dias = (d_out - d_in).days
        if dias <= 0:
            raise HTTPException(status_code=400, detail="A data de saída deve ser posterior à data de entrada.")

        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT c.valor_diaria_base
                    FROM quarto q
                    JOIN categoria_quarto c ON c.id_categoria = q.id_categoria
                    WHERE q.id_quarto = %s;
                """, (payload.id_quarto,))
                row = cur.fetchone()
                if not row:
                    raise HTTPException(status_code=404, detail="Quarto não encontrado.")

                valor_bruto = row["valor_diaria_base"] * dias

                cur.execute("""
                    INSERT INTO reserva (
                        id_hospede, id_quarto, numero_hospedes, data_entrada_prevista,
                        data_saida_prevista, status_reserva, valor_total_bruto
                    )
                    VALUES (%s, %s, %s, %s, %s, 'CONFIRMADA', %s)
                    RETURNING id_reserva;
                """, (payload.id_hospede, payload.id_quarto, payload.numero_hospedes, d_in, d_out, valor_bruto))
                novo_id = cur.fetchone()["id_reserva"]
            conn.commit()
        return {"status": "ok", "id_reserva": novo_id}
    except ValueError:
        raise HTTPException(status_code=400, detail="Formato de data inválido (use YYYY-MM-DD).")
    except psycopg.Error as e:
        raise HTTPException(status_code=400, detail=e.diag.message_primary or str(e))


@app.post("/api/reservas/{id_reserva}/confirmar")
def confirmar_reserva(id_reserva: int):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE reserva
                    SET status_reserva = 'CONFIRMADA'
                    WHERE id_reserva = %s
                    RETURNING id_reserva;
                """, (id_reserva,))
                if not cur.fetchone():
                    raise HTTPException(status_code=404, detail="Reserva não encontrada.")
            conn.commit()
        return {"status": "ok"}
    except psycopg.Error as e:
        raise HTTPException(status_code=400, detail=e.diag.message_primary or str(e))


@app.post("/api/reservas/{id_reserva}/checkin")
def realizar_checkin(id_reserva: int):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE reserva
                    SET status_reserva = 'CHECK-IN',
                        data_checkin_real = LOCALTIMESTAMP
                    WHERE id_reserva = %s
                    RETURNING id_reserva, id_quarto;
                """, (id_reserva,))
                res = cur.fetchone()
                if not res:
                    raise HTTPException(status_code=404, detail="Reserva não encontrada.")

                cur.execute("""
                    UPDATE quarto
                    SET status_quarto = 'OCUPADO'
                    WHERE id_quarto = %s
                      AND status_quarto <> 'MANUTENCAO';
                """, (res["id_quarto"],))
            conn.commit()
        return {"status": "ok"}
    except psycopg.Error as e:
        raise HTTPException(status_code=400, detail=e.diag.message_primary or str(e))


@app.post("/api/reservas/{id_reserva}/preview-checkout")
def preview_checkout(id_reserva: int):
    """Executa fazer_checkout em transação isolada com ROLLBACK para obter os valores exatos da RN-05, RN-08 e RN-09."""
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT COALESCE(SUM(CASE tipo WHEN 'PAGAMENTO' THEN valor ELSE -valor END), 0) AS ja_pago
                    FROM pagamento
                    WHERE id_reserva = %s;
                """, (id_reserva,))
                row_pago = cur.fetchone()
                ja_pago = float(row_pago["ja_pago"]) if row_pago else 0.0

                cur.execute(
                    "CALL fazer_checkout(%s::integer, %s::numeric, LOCALTIMESTAMP::timestamp, %s::varchar);",
                    (id_reserva, 9999999.00, "PIX")
                )
                cur.execute("""
                    SELECT valor_total_bruto, percentual_desconto, taxa_checkout, valor_final_pago
                    FROM reserva
                    WHERE id_reserva = %s;
                """, (id_reserva,))
                calc = serialize_row(cur.fetchone())

                cur.execute("""
                    SELECT COALESCE(SUM(valor_total_item), 0) AS total_consumos
                    FROM consumo_servico
                    WHERE id_reserva = %s;
                """, (id_reserva,))
                consumos = float(cur.fetchone()["total_consumos"])
            conn.rollback()

        saldo_a_pagar = max(0.0, round(calc["valor_final_pago"] - ja_pago, 2))
        return {
            "valor_diarias": calc["valor_total_bruto"],
            "percentual_desconto": calc["percentual_desconto"],
            "total_consumos": consumos,
            "taxa_checkout": calc["taxa_checkout"],
            "valor_final": calc["valor_final_pago"],
            "ja_pago": ja_pago,
            "saldo_a_pagar": saldo_a_pagar,
        }
    except psycopg.Error as e:
        raise HTTPException(status_code=400, detail=e.diag.message_primary or str(e))


@app.post("/api/reservas/checkout")
def executar_checkout(payload: CheckoutRequest):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "CALL fazer_checkout(%s::integer, %s::numeric, LOCALTIMESTAMP::timestamp, %s::varchar);",
                    (payload.id_reserva, payload.valor_recebido, payload.forma_pagamento)
                )
                cur.execute("""
                    SELECT percentual_desconto, taxa_checkout, valor_final_pago
                    FROM reserva
                    WHERE id_reserva = %s;
                """, (payload.id_reserva,))
                res = serialize_row(cur.fetchone())
            conn.commit()
        return {
            "status": "ok",
            "mensagem": "Check-out concluído com sucesso.",
            "resultado": res,
        }
    except psycopg.Error as e:
        raise HTTPException(status_code=400, detail=e.diag.message_primary or str(e))


@app.post("/api/reservas/{id_reserva}/preview-cancelamento")
def preview_cancelamento(id_reserva: int):
    """Executa cancelar_reserva em transação isolada com ROLLBACK para obter a multa e status exatos da RN-04."""
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "CALL cancelar_reserva(%s::integer, CURRENT_DATE, NULL::varchar);",
                    (id_reserva,)
                )
                cur.execute("""
                    SELECT r.status_reserva, c.taxa_multa_aplicada, c.valor_devido, c.motivo_cancelamento
                    FROM reserva r
                    JOIN cancelamento c ON c.id_reserva = r.id_reserva
                    WHERE r.id_reserva = %s;
                """, (id_reserva,))
                dados = serialize_row(cur.fetchone())
            conn.rollback()
        return dados
    except psycopg.Error as e:
        raise HTTPException(status_code=400, detail=e.diag.message_primary or str(e))


@app.post("/api/reservas/cancelar")
def cancelar_reserva(payload: CancelarRequest):
    try:
        motivo_limpo = payload.motivo.strip() if payload.motivo and payload.motivo.strip() else None
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "CALL cancelar_reserva(%s::integer, CURRENT_DATE, %s::varchar);",
                    (payload.id_reserva, motivo_limpo)
                )
                cur.execute("""
                    SELECT r.status_reserva, c.taxa_multa_aplicada, c.valor_devido
                    FROM reserva r
                    JOIN cancelamento c ON c.id_reserva = r.id_reserva
                    WHERE r.id_reserva = %s;
                """, (payload.id_reserva,))
                dados = serialize_row(cur.fetchone())
            conn.commit()
        return {
            "status": "ok",
            "mensagem": f"Reserva atualizada para {dados['status_reserva']}.",
            "resultado": dados,
        }
    except psycopg.Error as e:
        raise HTTPException(status_code=400, detail=e.diag.message_primary or str(e))


@app.post("/api/consumos")
def lancar_consumo(payload: ConsumoCreate):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT valor_unitario FROM servico WHERE id_servico = %s;", (payload.id_servico,))
                srv = cur.fetchone()
                if not srv:
                    raise HTTPException(status_code=404, detail="Serviço não encontrado.")

                total_item = srv["valor_unitario"] * payload.quantidade
                cur.execute("""
                    INSERT INTO consumo_servico (id_reserva, id_servico, quantidade, valor_total_item)
                    VALUES (%s, %s, %s, %s);
                """, (payload.id_reserva, payload.id_servico, payload.quantidade, total_item))
            conn.commit()
        return {"status": "ok"}
    except psycopg.Error as e:
        raise HTTPException(status_code=400, detail=e.diag.message_primary or str(e))


@app.post("/api/hospedes")
def criar_hospede(payload: HospedeCreate):
    cpf_limpo = re.sub(r"\D", "", payload.cpf)
    if len(cpf_limpo) != 11 or len(set(cpf_limpo)) == 1:
        raise HTTPException(status_code=400, detail="CPF inválido: informe exatamente 11 dígitos.")

    tel_digitos = re.sub(r"\D", "", payload.telefone or "")
    if tel_digitos and len(tel_digitos) not in (10, 11):
        raise HTTPException(status_code=400, detail="Telefone inválido: informe DDD + número (10 ou 11 dígitos).")

    tel_formatado = None
    if len(tel_digitos) == 11:
        tel_formatado = f"({tel_digitos[:2]}) {tel_digitos[2:7]}-{tel_digitos[7:]}"
    elif len(tel_digitos) == 10:
        tel_formatado = f"({tel_digitos[:2]}) {tel_digitos[2:6]}-{tel_digitos[6:]}"

    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO hospede (nome_completo, cpf, email, telefone)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id_hospede;
                """, (payload.nome, cpf_limpo, payload.email, tel_formatado))
                novo_id = cur.fetchone()["id_hospede"]
            conn.commit()
        return {"status": "ok", "id_hospede": novo_id}
    except psycopg.Error as e:
        raise HTTPException(status_code=400, detail=e.diag.message_primary or str(e))


@app.patch("/api/quartos/{id_quarto}/status")
def alterar_status_quarto(id_quarto: int, payload: QuartoStatusUpdate):
    status_db = STATUS_QUARTO_UI_TO_DB.get(payload.status)
    if not status_db:
        raise HTTPException(
            status_code=400,
            detail="Status inválido. Use DISPONIVEL, OCUPADO, LIMPEZA ou MANUTENCAO."
        )
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE quarto SET status_quarto = %s WHERE id_quarto = %s RETURNING id_quarto;",
                    (status_db, id_quarto)
                )
                if not cur.fetchone():
                    raise HTTPException(status_code=404, detail="Quarto não encontrado.")
            conn.commit()
        return {"status": "ok"}
    except psycopg.Error as e:
        raise HTTPException(status_code=400, detail=e.diag.message_primary or str(e))