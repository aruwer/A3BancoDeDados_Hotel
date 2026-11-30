import os
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
import psycopg
from psycopg.rows import dict_row

app = FastAPI(title="API Hotel Host - A3")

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
            out[k] = v.date().isoformat()
        elif isinstance(v, date):
            out[k] = v.isoformat()
        else:
            out[k] = v
    return out


STATUS_DB_TO_UI = {
    "PENDENTE": "Confirmada",
    "CONFIRMADA": "Confirmada",
    "CHECK-IN": "Check-in Realizado",
    "CHECK-OUT": "Finalizada",
    "CANCELADA": "Cancelada",
    "NO-SHOW": "Cancelada",
}


@app.get("/")
def servir_frontend():
    return FileResponse(FRONTEND_PATH)


# --- Modelos de Entrada ---
class ReservaCreate(BaseModel):
    id_hospede: int
    id_quarto: int
    data_checkin: str
    data_checkout: str


class CheckoutRequest(BaseModel):
    id_reserva: int
    desconto: float = 0.0
    multa: float = 0.0
    forma_pagamento: str = "PIX"


class CancelarRequest(BaseModel):
    id_reserva: int
    motivo: str | None = None


class ConsumoCreate(BaseModel):
    id_reserva: int
    id_servico: int
    quantidade: int


class HospedeCreate(BaseModel):
    nome: str
    cpf: str
    email: str
    telefone: str


class QuartoStatusUpdate(BaseModel):
    status: str


# --- Carga completa do estado para o Frontend ---
@app.get("/api/estado")
def obter_estado_completo():
    try:
        with get_conn() as conn, conn.cursor() as cur:
            # 1. Hóspedes
            cur.execute("""
                SELECT id_hospede, nome_completo AS nome, cpf, email, COALESCE(telefone, '-') AS telefone
                FROM hospede
                ORDER BY id_hospede;
            """)
            hospedes = [serialize_row(r) for r in cur.fetchall()]

            # 2. Serviços
            cur.execute("""
                SELECT id_servico, nome_servico AS nome, valor_unitario AS preco
                FROM servico
                ORDER BY id_servico;
            """)
            servicos = [serialize_row(r) for r in cur.fetchall()]

            # 3. Consumos
            cur.execute("""
                SELECT id_consumo, id_reserva, id_servico, quantidade,
                       ROUND(valor_total_item / NULLIF(quantidade, 0), 2) AS valor_unitario,
                       TO_CHAR(COALESCE(data_consumo, NOW()), 'DD/MM HH24:MI') AS data_hora
                FROM consumo_servico
                ORDER BY id_consumo DESC;
            """)
            consumos = [serialize_row(r) for r in cur.fetchall()]

            # 4. Reservas
            cur.execute("""
                SELECT id_reserva, id_hospede, id_quarto,
                       data_entrada_prevista AS data_checkin,
                       data_saida_prevista AS data_checkout,
                       status_reserva,
                       COALESCE(valor_total_bruto, 0) AS valor_diarias,
                       COALESCE(valor_final_pago, valor_total_bruto, 0) AS valor_total
                FROM reserva
                ORDER BY id_reserva;
            """)
            reservas_raw = [serialize_row(r) for r in cur.fetchall()]
            reservas = []
            for r in reservas_raw:
                st_db = r.pop("status_reserva")
                r["status"] = STATUS_DB_TO_UI.get(st_db, st_db)
                r["desconto"] = 0
                r["multa_cancelamento"] = r["valor_total"] if st_db == "CANCELADA" else 0
                reservas.append(r)

            # 5. Quartos (deriva status visual a partir de status_manutencao e reservas ativas)
            cur.execute("""
                SELECT q.id_quarto,
                       q.numero_quarto AS numero,
                       COALESCE(q.andar, 1) AS andar,
                       c.nome_categoria AS categoria,
                       c.capacidade_maxima AS capacidade,
                       c.valor_diaria_base AS valor_diaria,
                       q.status_manutencao
                FROM quarto q
                JOIN categoria_quarto c ON c.id_categoria = q.id_categoria
                ORDER BY q.numero_quarto;
            """)
            quartos_raw = [serialize_row(r) for r in cur.fetchall()]
            quartos = []
            for q in quartos_raw:
                em_manutencao = q.pop("status_manutencao")
                tem_checkin = any(
                    r["id_quarto"] == q["id_quarto"] and r["status"] == "Check-in Realizado"
                    for r in reservas
                )
                tem_confirmada = any(
                    r["id_quarto"] == q["id_quarto"] and r["status"] == "Confirmada"
                    for r in reservas
                )
                if em_manutencao:
                    q["status"] = "Manutenção"
                elif tem_checkin:
                    q["status"] = "Ocupado"
                elif tem_confirmada:
                    q["status"] = "Reservado"
                else:
                    q["status"] = "Disponível"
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

                valor_bruto = float(row["valor_diaria_base"]) * dias

                cur.execute("""
                    INSERT INTO reserva (
                        id_hospede, id_quarto, data_entrada_prevista,
                        data_saida_prevista, status_reserva, valor_total_bruto
                    )
                    VALUES (%s, %s, %s, %s, 'CONFIRMADA', %s)
                    RETURNING id_reserva;
                """, (payload.id_hospede, payload.id_quarto, d_in, d_out, valor_bruto))
                novo_id = cur.fetchone()["id_reserva"]
            conn.commit()
        return {"status": "ok", "id_reserva": novo_id}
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
                        data_checkin_real = NOW()
                    WHERE id_reserva = %s
                      AND status_reserva IN ('PENDENTE', 'CONFIRMADA')
                    RETURNING id_reserva;
                """, (id_reserva,))
                if not cur.fetchone():
                    raise HTTPException(status_code=400, detail="Reserva não está pendente/confirmada para check-in.")
            conn.commit()
        return {"status": "ok"}
    except psycopg.Error as e:
        raise HTTPException(status_code=400, detail=e.diag.message_primary or str(e))


@app.post("/api/reservas/checkout")
def executar_checkout(payload: CheckoutRequest):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT COALESCE(r.valor_total_bruto, 0) + COALESCE(SUM(cs.valor_total_item), 0) AS subtotal
                    FROM reserva r
                    LEFT JOIN consumo_servico cs ON cs.id_reserva = r.id_reserva
                    WHERE r.id_reserva = %s
                    GROUP BY r.id_reserva, r.valor_total_bruto;
                """, (payload.id_reserva,))
                row = cur.fetchone()
                if not row:
                    raise HTTPException(status_code=404, detail="Reserva não encontrada.")

                valor_pago = max(0.0, float(row["subtotal"]) - payload.desconto + payload.multa)

                cur.execute(
                    "CALL fazer_checkout(%s::integer, %s::numeric, NOW()::timestamp, %s::varchar);",
                    (payload.id_reserva, valor_pago, payload.forma_pagamento)
                )
            conn.commit()
        return {"status": "ok", "mensagem": "Checkout concluído com sucesso."}
    except psycopg.Error as e:
        raise HTTPException(status_code=400, detail=e.diag.message_primary or str(e))


@app.post("/api/reservas/cancelar")
def cancelar_reserva(payload: CancelarRequest):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "CALL cancelar_reserva(%s::integer, CURRENT_DATE, %s::varchar);",
                    (payload.id_reserva, payload.motivo or "Solicitação do hóspede")
                )
            conn.commit()
        return {"status": "ok", "mensagem": "Reserva cancelada com sucesso."}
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

                total_item = float(srv["valor_unitario"]) * payload.quantidade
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
    if len(cpf_limpo) != 11:
        raise HTTPException(status_code=400, detail="CPF deve conter exatamente 11 dígitos numéricos.")

    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO hospede (nome_completo, cpf, email, telefone)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id_hospede;
                """, (payload.nome, cpf_limpo, payload.email, payload.telefone))
                novo_id = cur.fetchone()["id_hospede"]
            conn.commit()
        return {"status": "ok", "id_hospede": novo_id}
    except psycopg.Error as e:
        raise HTTPException(status_code=400, detail=e.diag.message_primary or str(e))


@app.patch("/api/quartos/{id_quarto}/status")
def alterar_status_quarto(id_quarto: int, payload: QuartoStatusUpdate):
    em_manutencao = payload.status == "Manutenção"
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE quarto SET status_manutencao = %s WHERE id_quarto = %s;",
                    (em_manutencao, id_quarto)
                )
            conn.commit()
        return {"status": "ok"}
    except psycopg.Error as e:
        raise HTTPException(status_code=400, detail=e.diag.message_primary or str(e))