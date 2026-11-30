-- 04_indices.sql
-- Banco de Dados: PostgreSQL 17
-- Seis índices (5 em FKs usadas em JOIN e 1 de busca), cada um medido em performance/explain_antes_depois.txt
-- (plano antes e depois, texto real do EXPLAIN ANALYZE).
-- Sem schema nos nomes: o script de medição roda este arquivo com search_path em perf_test.

-- 1) FK usada em JOIN: reservas de um hóspede (consultas Q03, Q08, histórico do hóspede).
CREATE INDEX idx_reserva_hospede ON Reserva (id_hospede);

-- 2) FK da entidade associativa: consumos de uma reserva (consultas Q03, Q07, Q09, fechamento da conta no check-out).
CREATE INDEX idx_consumo_reserva ON Consumo_Servico (id_reserva);

-- 3) Índice de busca: chegadas por situação e data de entrada (consulta Q02, recepção).
--    Igualdade em status primeiro, faixa em data_entrada_prevista depois.
CREATE INDEX idx_reserva_status_entrada ON Reserva (status_reserva, data_entrada_prevista);

-- 4) FK usada em JOIN e na busca de sobreposição: reservas de um quarto (Q01, Q02, Q04, Q08, Q10 e o trigger
--    trg_reserva_sobreposicao, que procura conflito por quarto a cada INSERT/UPDATE).
CREATE INDEX idx_reserva_quarto ON Reserva (id_quarto);

-- 5) FK usada em JOIN: categoria do quarto (Q01, Q02, Q04, Q06, Q08, Q10 e o trigger trg_reserva_validacao).
--    A tabela quarto é pequena: nela o PostgreSQL tende a preferir Seq Scan (ver a consulta E da medição).
CREATE INDEX idx_quarto_categoria ON Quarto (id_categoria);

-- 6) FK da entidade associativa usada em JOIN: consumos de um serviço (Q07 e Q09).
CREATE INDEX idx_consumo_servico ON Consumo_Servico (id_servico);

-- Decisões:
-- * O overbooking é barrado por trigger, e não por constraint de exclusão (btree_gist). Por isso a FK
--   Reserva.id_quarto precisa de índice próprio.
-- * Cancelamento.id_reserva (JOIN da Q10) já é indexada pelo UNIQUE uk_cancelamento_reserva.
-- * Pagamento.id_reserva não entra em JOIN nas consultas nem na aplicação e fica sem índice.
