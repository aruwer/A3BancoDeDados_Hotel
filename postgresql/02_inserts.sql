-- 02_inserts.sql
-- Banco de Dados: PostgreSQL 17
-- Carga de dados fictícia para fins acadêmicos (LGPD): os hóspedes são inventados e não
-- representam pessoas reais.
-- Todas as datas são RELATIVAS a CURRENT_DATE / CURRENT_TIMESTAMP, então as consultas
-- dão o mesmo resultado em qualquer dia de execução (exceção: a divisão por mês do Q05
-- depende do dia em que a consulta roda; o total geral não muda).
-- Execução (banco vazio, logo após o 01_ddl.sql):
--   psql -v ON_ERROR_STOP=1 -f postgresql/01_ddl.sql
--   psql -v ON_ERROR_STOP=1 -f postgresql/02_inserts.sql
--
-- DADOS DE FRONTEIRA
--   F1 (empate no RANK): Mariana (hósp. 5) e Ricardo (hósp. 6) gastaram exatamente R$ 800,00
--      (reservas 7 e 8) => posição 5 repetida; Larissa fica em 7º e Luciana em 8º. Ana e Carlos
--      têm 2 estadias cada.
--   F2 (limite da multa de cancelamento, regras.md seção 4.1; D = diária; antecedência em dias
--      contada a partir de hoje, data do cancelamento):
--        reserva 13: 7 dias => sem multa (limite inferior da faixa sem multa)
--        reserva 14: 6 dias => 50% de D (limite superior da faixa de 50%)
--        reserva 15: 2 dias => 50% de D (limite inferior da faixa de 50%)
--        reserva 16: 1 dia  => 100% de D (primeiro dia da faixa de 100%)
--        reserva 17: NO-SHOW (entrada já passou sem check-in) => 100% de D
--   F3 (NOT EXISTS): o quarto 302 (ativo) e o quarto 103 (em manutenção) não têm nenhuma reserva.
--   F4 (janela do Q02, hoje até hoje + 7): reserva 19 CONFIRMADA com entrada em hoje + 7 (último
--      dia da janela, entra) e reserva 20 CONFIRMADA com entrada em hoje + 8 (um dia depois, fica
--      de fora). A reserva 20 também bloqueia o quarto 202 no Q04 (entra no período X a Y).
--   F5 (Q06, "acima de 20%"): a categoria Standard tem 10 reservas e 2 canceladas, exatamente
--      20,0%, e por isso NÃO aparece; só a Suíte (33,3%) passa do limite.
--   F6 (Q07): o serviço 8 (Passeio turístico) existe no catálogo e nunca foi consumido (0%);
--      Lavanderia e Translado aeroporto empatam em 90,00.
--   F7 (Q09): a hóspede 9 (Larissa) usou 7 dos 8 serviços, todos menos o Passeio turístico,
--      então não entra; a consulta devolve 0 linhas.
--   F8 (Q05, mês sem receita): a reserva 21 (CHECK-OUT) sai em hoje - 119, 63 dias antes da
--      estadia concluída seguinte (hoje - 56), então sempre há ao menos um mês sem receita
--      entre as duas, qualquer que seja o dia de execução.
--
-- Totais gastos (diárias + consumos) das reservas CHECK-OUT, para conferir o ranking:
--   João Pedro 2420,00 | Carlos Eduardo 2250,00 | Ana Beatriz 1550,00 | Fernanda 1200,00 |
--   Mariana 800,00 = Ricardo 800,00 | Larissa 675,00 | Luciana 400,00

BEGIN;

-- 1) Categorias de quarto
INSERT INTO categoria_quarto (id_categoria, nome_categoria,capacidade_maxima, valor_diaria_base) VALUES
    (1, 'Standard', 2, 200.00),
    (2, 'Superior', 3, 300.00),
    (3, 'Suíte',    4, 500.00);

-- 2) Quartos, com os quatro status do ciclo (regras.md seção 3):
--    101 LIMPEZA     (a reserva 9 fez check-out há 4 dias; aguarda a governança)
--    202 OCUPADO     (reserva 10 em CHECK-IN)
--    103 MANUTENCAO  (não pode ser reservado)
--    302 DISPONIVEL e sem nenhuma reserva; os demais também DISPONIVEL
INSERT INTO quarto (id_quarto, id_categoria, numero_quarto, andar, status_quarto) VALUES
    (1, 1, '101', 1, 'LIMPEZA'),
    (2, 1, '102', 1, 'DISPONIVEL'),
    (3, 1, '103', 1, 'MANUTENCAO'),
    (4, 2, '201', 2, 'DISPONIVEL'),
    (5, 2, '202', 2, 'OCUPADO'),
    (6, 3, '301', 3, 'DISPONIVEL'),
    (7, 3, '302', 3, 'DISPONIVEL');

-- 3) Hóspedes (todos fictícios)
INSERT INTO hospede (id_hospede, cpf, nome_completo, email, telefone, data_cadastro) VALUES
    (1, '12345678909', 'Ana Beatriz Souza Lima', 'ana.lima@example.com', '(51) 99123-4567', CURRENT_DATE - 90),
    (2, '11144477735', 'Carlos Eduardo Menezes', 'carlos.menezes@example.com','(11) 98765-4321', CURRENT_DATE - 85),
    (3, '52998224725', 'Fernanda Rocha Almeida', 'fernanda.almeida@example.com','(21) 97654-3210', CURRENT_DATE - 80),
    (4, '98765432100', 'João Pedro Vasconcelos', 'joao.vasconcelos@example.com','(31) 99876-5432', CURRENT_DATE - 75),
    (5, '24681357928', 'Mariana Costa Ferreira', 'mariana.ferreira@example.com','(41) 98234-5678', CURRENT_DATE - 70),
    (6, '13579246828', 'Ricardo Alves Teixeira', 'ricardo.teixeira@example.com','(51) 99345-6789', CURRENT_DATE - 65),
    (7, '11223344517', 'Luciana Prado Nogueira', 'luciana.nogueira@example.com','(85) 98456-7890', CURRENT_DATE - 60),
    (8, '31415926590', 'Gabriel Santos Oliveira', 'gabriel.oliveira@example.com','(62) 99567-8901', CURRENT_DATE - 55),
    (9, '11122233396', 'Larissa Mendes Carvalho', 'larissa.carvalho@example.com', '(54) 99890-1234', CURRENT_DATE - 140);

-- 4) Serviços
INSERT INTO servico (id_servico, nome_servico, valor_unitario) VALUES
    (1, 'Café da manhã',  35.00),
    (2, 'Jantar',         90.00),
    (3, 'Lavanderia',     45.00),
    (4, 'Spa',           150.00),
    (5, 'Frigobar',       25.00),
    (6, 'Estacionamento', 40.00),
    (7, 'Translado aeroporto', 90.00),
    (8, 'Passeio turístico', 180.00);

-- 5) Reservas
-- valor_total_bruto = noites x diária da categoria; percentual_desconto = 0 em todas
-- (desconto de fidelidade exige 5+ estadias, ninguém chega lá nesta carga).
-- valor_final_pago = bruto + consumos + taxa_checkout, preenchido só nas reservas CHECK-OUT.
-- taxa_checkout fica no DEFAULT 0 em todas: nenhuma saída desta carga passou de 12:00 (saem às 11:00).

-- 5a) Estadias concluídas (CHECK-OUT): entrada às 14:00, saída às 11:00
INSERT INTO reserva (
    id_reserva, id_hospede, id_quarto, data_reserva,
    data_entrada_prevista, data_saida_prevista,
    data_checkin_real, data_checkout_real,
    status_reserva, valor_total_bruto, percentual_desconto, valor_final_pago
) VALUES
    (1, 1, 4, CURRENT_TIMESTAMP - INTERVAL '50 days',
        CURRENT_DATE - 40, CURRENT_DATE - 37,
        CURRENT_DATE - 40 + TIME '14:00', CURRENT_DATE - 37 + TIME '11:00',
        'CHECK-OUT', 900.00, 0, 1080.00),
    (2, 1, 1, CURRENT_TIMESTAMP - INTERVAL '30 days',
        CURRENT_DATE - 20, CURRENT_DATE - 18,
        CURRENT_DATE - 20 + TIME '14:00', CURRENT_DATE - 18 + TIME '11:00',
        'CHECK-OUT', 400.00, 0, 470.00),
    (3, 2, 6, CURRENT_TIMESTAMP - INTERVAL '40 days',
        CURRENT_DATE - 30, CURRENT_DATE - 27,
        CURRENT_DATE - 30 + TIME '14:00', CURRENT_DATE - 27 + TIME '11:00',
        'CHECK-OUT', 1500.00, 0, 1650.00),
    (4, 4, 6, CURRENT_TIMESTAMP - INTERVAL '70 days',
        CURRENT_DATE - 60, CURRENT_DATE - 56,
        CURRENT_DATE - 60 + TIME '14:00', CURRENT_DATE - 56 + TIME '11:00',
        'CHECK-OUT', 2000.00, 0, 2420.00),
    (5, 2, 2, CURRENT_TIMESTAMP - INTERVAL '25 days',
        CURRENT_DATE - 15, CURRENT_DATE - 12,
        CURRENT_DATE - 15 + TIME '14:00', CURRENT_DATE - 12 + TIME '11:00',
        'CHECK-OUT', 600.00, 0, 600.00),
    (6, 3, 5, CURRENT_TIMESTAMP - INTERVAL '35 days',
        CURRENT_DATE - 25, CURRENT_DATE - 21,
        CURRENT_DATE - 25 + TIME '14:00', CURRENT_DATE - 21 + TIME '11:00',
        'CHECK-OUT', 1200.00, 0, 1200.00),
    (7, 5, 2, CURRENT_TIMESTAMP - INTERVAL '20 days',
        CURRENT_DATE - 10, CURRENT_DATE - 7,
        CURRENT_DATE - 10 + TIME '14:00', CURRENT_DATE - 7 + TIME '11:00',
        'CHECK-OUT', 600.00, 0, 800.00),
    (8, 6, 4, CURRENT_TIMESTAMP - INTERVAL '22 days',
        CURRENT_DATE - 12, CURRENT_DATE - 10,
        CURRENT_DATE - 12 + TIME '14:00', CURRENT_DATE - 10 + TIME '11:00',
        'CHECK-OUT', 600.00, 0, 800.00),
    (9, 7, 1, CURRENT_TIMESTAMP - INTERVAL '16 days',
        CURRENT_DATE - 6, CURRENT_DATE - 4,
        CURRENT_DATE - 6 + TIME '14:00', CURRENT_DATE - 4 + TIME '11:00',
        'CHECK-OUT', 400.00, 0, 400.00);

-- 5a-2) Fronteiras F7 e F8: estadia concluída de 1 noite, bem antes das demais (mês sem receita
--       entre ela e a reserva 4). Bruto 200,00 + consumos 475,00 = 675,00.
INSERT INTO reserva (
    id_reserva, id_hospede, id_quarto, data_reserva,
    data_entrada_prevista, data_saida_prevista,
    data_checkin_real, data_checkout_real,
    status_reserva, valor_total_bruto, percentual_desconto, valor_final_pago
) VALUES
    (21, 9, 1, CURRENT_TIMESTAMP - INTERVAL '130 days',
        CURRENT_DATE - 120, CURRENT_DATE - 119,
        CURRENT_DATE - 120 + TIME '14:00', CURRENT_DATE - 119 + TIME '11:00',
        'CHECK-OUT', 200.00, 0, 675.00);

-- 5b) Hóspede hospedado hoje (CHECK-IN), 4 noites: entrou há 2 dias e sai daqui a 2
INSERT INTO reserva (
    id_reserva, id_hospede, id_quarto, data_reserva,
    data_entrada_prevista, data_saida_prevista, data_checkin_real,
    status_reserva, valor_total_bruto, percentual_desconto
) VALUES
    (10, 8, 5, CURRENT_TIMESTAMP - INTERVAL '12 days',
        CURRENT_DATE - 2, CURRENT_DATE + 2, CURRENT_DATE - 2 + TIME '14:00',
        'CHECK-IN', 1200.00, 0);

-- 5c) Reservas futuras (CONFIRMADA e PENDENTE); 19 e 20 são a fronteira F4 (limite da janela do Q02)
INSERT INTO reserva (
    id_reserva, id_hospede, id_quarto, data_reserva,
    data_entrada_prevista, data_saida_prevista,
    status_reserva, valor_total_bruto, percentual_desconto
) VALUES
    (11, 7, 1, CURRENT_TIMESTAMP - INTERVAL '5 days',
        CURRENT_DATE + 10, CURRENT_DATE + 13,
        'CONFIRMADA', 600.00, 0),
    (12, 2, 4, CURRENT_TIMESTAMP - INTERVAL '4 days',
        CURRENT_DATE + 5, CURRENT_DATE + 8,
        'CONFIRMADA', 900.00, 0),
    (18, 7, 4, CURRENT_TIMESTAMP - INTERVAL '1 days',
        CURRENT_DATE + 20, CURRENT_DATE + 22,
        'PENDENTE', 600.00, 0),
    (19, 3, 2, CURRENT_TIMESTAMP - INTERVAL '3 days',
        CURRENT_DATE + 7, CURRENT_DATE + 8,
        'CONFIRMADA', 200.00, 0),
    (20, 5, 5, CURRENT_TIMESTAMP - INTERVAL '2 days',
        CURRENT_DATE + 8, CURRENT_DATE + 9,
        'CONFIRMADA', 300.00, 0);

-- 5d) Fronteira F2: cancelamentos (data_cancelamento = agora) e no-show
INSERT INTO reserva (
    id_reserva, id_hospede, id_quarto, data_reserva,
    data_entrada_prevista, data_saida_prevista,
    status_reserva, valor_total_bruto, percentual_desconto
) VALUES
    (13, 1, 6, CURRENT_TIMESTAMP - INTERVAL '10 days',
        CURRENT_DATE + 7, CURRENT_DATE + 10,
        'CANCELADA', 1500.00, 0),
    (14, 3, 5, CURRENT_TIMESTAMP - INTERVAL '9 days',
        CURRENT_DATE + 6, CURRENT_DATE + 8,
        'CANCELADA', 600.00, 0),
    (15, 4, 2, CURRENT_TIMESTAMP - INTERVAL '8 days',
        CURRENT_DATE + 2, CURRENT_DATE + 4,
        'CANCELADA', 400.00, 0),
    (16, 6, 1, CURRENT_TIMESTAMP - INTERVAL '7 days',
        CURRENT_DATE + 1, CURRENT_DATE + 3,
        'CANCELADA', 400.00, 0),
    (17, 6, 2, CURRENT_TIMESTAMP - INTERVAL '10 days',
        CURRENT_DATE - 3, CURRENT_DATE - 1,
        'NO-SHOW', 400.00, 0);

-- 6) Cancelamentos e multas (regras.md 4.1: 0% / 50% / 100% da primeira diária D)
INSERT INTO cancelamento (id_cancelamento, id_reserva, data_cancelamento,
                          taxa_multa_aplicada, motivo_cancelamento) VALUES
    (1, 13, CURRENT_TIMESTAMP, 0.00,
        'Cancelado com 7 dias de antecedência: sem multa'),
    (2, 14, CURRENT_TIMESTAMP, 150.00,
        'Cancelado com 6 dias de antecedência: 50% da primeira diária (D = 300,00)'),
    (3, 15, CURRENT_TIMESTAMP, 100.00,
        'Cancelado com 2 dias de antecedência: 50% da primeira diária (D = 200,00)'),
    (4, 16, CURRENT_TIMESTAMP, 200.00,
        'Cancelado com 1 dia de antecedência: 100% da primeira diária (D = 200,00)'),
    (5, 17, CURRENT_TIMESTAMP, 200.00,
        'No-show: entrada já passou sem check-in, 100% da primeira diária (D = 200,00)');

-- 7) Consumos (valor_total_item = quantidade x valor_unitario do serviço)
INSERT INTO consumo_servico (id_consumo, id_reserva, id_servico, quantidade,
                             data_consumo, valor_total_item) VALUES
    ( 1,  1, 2, 2, CURRENT_DATE - 39 + TIME '20:00', 180.00),
    ( 2,  2, 1, 2, CURRENT_DATE - 19 + TIME '08:00',  70.00),
    ( 3,  3, 4, 1, CURRENT_DATE - 29 + TIME '16:00', 150.00),
    ( 4,  4, 2, 3, CURRENT_DATE - 58 + TIME '20:00', 270.00),
    ( 5,  4, 4, 1, CURRENT_DATE - 57 + TIME '16:00', 150.00),
    ( 6,  7, 4, 1, CURRENT_DATE -  9 + TIME '16:00', 150.00),
    ( 7,  7, 5, 2, CURRENT_DATE -  8 + TIME '22:00',  50.00),
    ( 8,  8, 1, 2, CURRENT_DATE - 11 + TIME '08:00',  70.00),
    ( 9,  8, 2, 1, CURRENT_DATE - 11 + TIME '20:00',  90.00),
    (10,  8, 6, 1, CURRENT_DATE - 12 + TIME '15:00',  40.00),
    (11, 10, 1, 2, CURRENT_DATE -  1 + TIME '08:00',  70.00),
    (12, 10, 3, 1, CURRENT_DATE -  1 + TIME '18:00',  45.00),
    (13, 21, 1, 1, CURRENT_DATE - 120 + TIME '08:00',  35.00),
    (14, 21, 2, 1, CURRENT_DATE - 120 + TIME '20:00',  90.00),
    (15, 21, 3, 1, CURRENT_DATE - 120 + TIME '18:00',  45.00),
    (16, 21, 4, 1, CURRENT_DATE - 120 + TIME '16:00', 150.00),
    (17, 21, 5, 1, CURRENT_DATE - 120 + TIME '22:00',  25.00),
    (18, 21, 6, 1, CURRENT_DATE - 120 + TIME '15:00',  40.00),
    (19, 21, 7, 1, CURRENT_DATE - 119 + TIME '09:00',  90.00);

-- 8) Pagamentos (valor sempre positivo; o tipo indica o sentido: PAGAMENTO ou ESTORNO)
-- Todo sinal é de exatamente 30% das diárias (limite da RN-10). A reserva 18 (PENDENTE) fica
-- sem nenhum pagamento, porque o sinal ainda não foi pago.
--   Estadias concluídas: sinal + quitação no check-out = valor_final_pago.
--   Cancelamentos e no-show: pagamentos - estornos = multa aplicada.
--     reserva 13: multa 0      => estorno de todo o sinal (450)
--     reserva 14: multa 150    => estorno de 30 (sinal 180 - multa 150)
--     reserva 15: multa 100    => estorno de 20 (sinal 120 - multa 100)
--     reserva 16: multa 200    => sinal 120 + cobrança de 80 (a multa passa do sinal)
--     reserva 17: multa 200    => sinal 120 + cobrança de 80 (no-show)
INSERT INTO Pagamento (id_pagamento, id_reserva, tipo, forma, valor, data_hora) VALUES
    ( 1,  1, 'PAGAMENTO', 'PIX',            270.00, CURRENT_TIMESTAMP - INTERVAL '50 days'),
    ( 2,  1, 'PAGAMENTO', 'CARTAO_CREDITO', 810.00, CURRENT_DATE - 37 + TIME '11:00'),
    ( 3,  2, 'PAGAMENTO', 'DINHEIRO',       120.00, CURRENT_TIMESTAMP - INTERVAL '30 days'),
    ( 4,  2, 'PAGAMENTO', 'PIX',            350.00, CURRENT_DATE - 18 + TIME '11:00'),
    ( 5,  3, 'PAGAMENTO', 'CARTAO_CREDITO', 450.00, CURRENT_TIMESTAMP - INTERVAL '40 days'),
    ( 6,  3, 'PAGAMENTO', 'PIX',           1200.00, CURRENT_DATE - 27 + TIME '11:00'),
    ( 7,  4, 'PAGAMENTO', 'PIX',            600.00, CURRENT_TIMESTAMP - INTERVAL '70 days'),
    ( 8,  4, 'PAGAMENTO', 'CARTAO_CREDITO', 1820.00, CURRENT_DATE - 56 + TIME '11:00'),
    ( 9,  5, 'PAGAMENTO', 'PIX',            180.00, CURRENT_TIMESTAMP - INTERVAL '25 days'),
    (10,  5, 'PAGAMENTO', 'CARTAO_DEBITO',  420.00, CURRENT_DATE - 12 + TIME '11:00'),
    (11,  6, 'PAGAMENTO', 'CARTAO_CREDITO', 360.00, CURRENT_TIMESTAMP - INTERVAL '35 days'),
    (12,  6, 'PAGAMENTO', 'CARTAO_CREDITO', 840.00, CURRENT_DATE - 21 + TIME '11:00'),
    (13,  7, 'PAGAMENTO', 'DINHEIRO',       180.00, CURRENT_TIMESTAMP - INTERVAL '20 days'),
    (14,  7, 'PAGAMENTO', 'PIX',            620.00, CURRENT_DATE -  7 + TIME '11:00'),
    (15,  8, 'PAGAMENTO', 'PIX',            180.00, CURRENT_TIMESTAMP - INTERVAL '22 days'),
    (16,  8, 'PAGAMENTO', 'CARTAO_DEBITO',  620.00, CURRENT_DATE - 10 + TIME '11:00'),
    (17,  9, 'PAGAMENTO', 'PIX',            120.00, CURRENT_TIMESTAMP - INTERVAL '16 days'),
    (18,  9, 'PAGAMENTO', 'DINHEIRO',       280.00, CURRENT_DATE -  4 + TIME '11:00'),
    (19, 10, 'PAGAMENTO', 'CARTAO_CREDITO', 360.00, CURRENT_TIMESTAMP - INTERVAL '12 days'),
    (20, 11, 'PAGAMENTO', 'PIX',            180.00, CURRENT_TIMESTAMP - INTERVAL '5 days'),
    (21, 12, 'PAGAMENTO', 'CARTAO_CREDITO', 270.00, CURRENT_TIMESTAMP - INTERVAL '4 days'),
    (22, 13, 'PAGAMENTO', 'PIX',            450.00, CURRENT_TIMESTAMP - INTERVAL '10 days'),
    (23, 13, 'ESTORNO',   'PIX',            450.00, CURRENT_TIMESTAMP),
    (24, 14, 'PAGAMENTO', 'PIX',            180.00, CURRENT_TIMESTAMP - INTERVAL '9 days'),
    (25, 14, 'ESTORNO',   'PIX',             30.00, CURRENT_TIMESTAMP),
    (26, 15, 'PAGAMENTO', 'PIX',            120.00, CURRENT_TIMESTAMP - INTERVAL '8 days'),
    (27, 15, 'ESTORNO',   'PIX',             20.00, CURRENT_TIMESTAMP),
    (28, 16, 'PAGAMENTO', 'PIX',            120.00, CURRENT_TIMESTAMP - INTERVAL '7 days'),
    (29, 16, 'PAGAMENTO', 'CARTAO_CREDITO',  80.00, CURRENT_TIMESTAMP),
    (30, 17, 'PAGAMENTO', 'CARTAO_CREDITO', 120.00, CURRENT_TIMESTAMP - INTERVAL '10 days'),
    (31, 17, 'PAGAMENTO', 'CARTAO_CREDITO',  80.00, CURRENT_TIMESTAMP),
    (32, 19, 'PAGAMENTO', 'PIX',             60.00, CURRENT_TIMESTAMP - INTERVAL '3 days'),
    (33, 20, 'PAGAMENTO', 'CARTAO_CREDITO',  90.00, CURRENT_TIMESTAMP - INTERVAL '2 days'),
    (34, 21, 'PAGAMENTO', 'PIX',             60.00, CURRENT_TIMESTAMP - INTERVAL '130 days'),
    (35, 21, 'PAGAMENTO', 'CARTAO_CREDITO', 615.00, CURRENT_DATE - 119 + TIME '11:00');

-- 9) Alinha as sequências SERIAL com os ids inseridos explicitamente
SELECT setval(pg_get_serial_sequence('categoria_quarto', 'id_categoria'),  (SELECT MAX(id_categoria)   FROM Categoria_Quarto));
SELECT setval(pg_get_serial_sequence('quarto',           'id_quarto'),     (SELECT MAX(id_quarto)      FROM Quarto));
SELECT setval(pg_get_serial_sequence('hospede',          'id_hospede'),    (SELECT MAX(id_hospede)     FROM Hospede));
SELECT setval(pg_get_serial_sequence('servico',          'id_servico'),    (SELECT MAX(id_servico)     FROM Servico));
SELECT setval(pg_get_serial_sequence('reserva',          'id_reserva'),    (SELECT MAX(id_reserva)     FROM Reserva));
SELECT setval(pg_get_serial_sequence('cancelamento',     'id_cancelamento'), (SELECT MAX(id_cancelamento) FROM Cancelamento));
SELECT setval(pg_get_serial_sequence('consumo_servico',  'id_consumo'),    (SELECT MAX(id_consumo)     FROM Consumo_Servico));
SELECT setval(pg_get_serial_sequence('pagamento',        'id_pagamento'),  (SELECT MAX(id_pagamento)   FROM Pagamento));

COMMIT;