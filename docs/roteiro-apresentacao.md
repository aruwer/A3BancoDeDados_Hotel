# Roteiro da apresentação (10 minutos)

Os comandos e os blocos SQL deste roteiro foram executados em banco novo em 03/12/2026.

## Antes de começar (fazer no mesmo dia)

Os dados de exemplo são relativos à data de hoje, por isso o banco deve ser recriado no dia.

```bash
docker compose --profile apps down -v
docker compose up -d --wait
docker compose run --rm testes        # esperado: 293 passed
docker compose run --rm app
docker compose --profile apps up -d --wait api    # só se for mostrar a tela: http://localhost:8000
```

- Abra o Docker Desktop antes e faça uma subida completa ainda com internet (imagens e bibliotecas ficam em cache; a tela usa CDN).
- Porta 5432 ocupada: `PG_PORT=5433` (no PowerShell: `$env:PG_PORT=5433`).
- Para os blocos SQL, use o pgAdmin (host `localhost`, porta `5432`, banco e usuário `hotel`, senha de laboratório do `docker-compose.yml`) ou `docker compose exec postgres psql -U hotel -d hotel`.
- Grave um vídeo curto da demonstração como reserva.

## Divisão do tempo

| Tempo | O que mostrar | Quem |
|---|---|---|
| 2 min | Problema, regras numeradas ([`regras.md`](../regras.md)) e DER ([`der/hotel.png`](../der/hotel.png)) | a definir |
| 2 min | `docker compose up -d --wait` e `docker compose run --rm testes` | a definir |
| 3 min | Regra ao vivo (blocos 1 a 3) e `docker compose run --rm app` | a definir |
| 1 min | Antes e depois de um índice (README, seção 5) | a definir |
| 2 min | Erros da IA, aprendizados e escolha de PostgreSQL e Python (README, seções 6 e 7) | a definir |

## Demonstração

Rode um bloco por vez.

### Bloco 1: cancelamento, caminho feliz (altera três tabelas)

```sql
BEGIN;
CALL cancelar_reserva(11);
SELECT id_reserva, status_reserva FROM reserva WHERE id_reserva = 11;
SELECT taxa_multa_aplicada, valor_devido, motivo_cancelamento FROM cancelamento WHERE id_reserva = 11;
SELECT tipo, valor FROM pagamento WHERE id_reserva = 11 ORDER BY id_pagamento;
ROLLBACK;
```

Esperado: `CANCELADA`; multa 0,00 ("10 dias de antecedência: sem multa"); `PAGAMENTO 180,00` e `ESTORNO 180,00`. No pgAdmin só a última grade aparece: selecione e execute cada `SELECT` antes do `ROLLBACK`.

### Bloco 2: overbooking barrado mesmo com INSERT direto

```sql
INSERT INTO reserva (id_hospede, id_quarto, data_entrada_prevista, data_saida_prevista, status_reserva, valor_total_bruto)
VALUES (1, 1, CURRENT_DATE + 11, CURRENT_DATE + 12, 'CONFIRMADA', 200);
```

Esperado: erro `HOTEL-005` (conflito com a reserva 11). Nada é gravado.

### Bloco 3: erro de negócio da procedure

```sql
BEGIN;
CALL cancelar_reserva(11);
CALL cancelar_reserva(11);
ROLLBACK;
```

Esperado: o segundo `CALL` falha com `HOTEL-007`. Execute o `ROLLBACK` em seguida.

### Pela aplicação

`docker compose run --rm app` mostra a consulta com parâmetro, o check-out no caminho feliz e o `HOTEL-007` com rollback.

### Pela tela (opcional, se sobrar tempo)

1. Em **Nova Reserva**, reserve um quarto disponível para hoje.
2. Repita a mesma reserva: aparece `HOTEL-005`.
3. Faça o check-in, lance um consumo e abra o check-out: os valores vêm do banco.
4. Informe um valor menor que o saldo: aparece `HOTEL-009`.

A tela grava no banco (não há rollback). Faça os blocos SQL antes, ou recrie o banco depois.

### Índice

Use a consulta A (10,829 ms para 0,039 ms) ou a F (11,508 ms para 2,605 ms), com os planos em [`performance/explain_antes_depois.txt`](../performance/explain_antes_depois.txt). Mostre também a E: o índice não foi usado porque `quarto` tem só 200 linhas na massa.

## Perguntas prováveis

| Pergunta | Resposta curta | Onde mostrar |
|---|---|---|
| Por que trigger e não só a aplicação? | Quem insere direto no banco também precisa ser barrado | `trg_reserva_sobreposicao` |
| E duas recepcionistas ao mesmo tempo? | O trigger trava a linha do quarto com `FOR UPDATE`; a segunda sessão espera e recebe `HOTEL-005` | `regras.md` seção 9; `test_ct_u_concorrencia.py` |
| Por que não `EXCLUDE USING gist`? | Exigiria `btree_gist`; o trigger aplica a regra de status e devolve o erro de negócio | `regras.md` 9.1 |
| Por que a procedure não faz `COMMIT`? | Quem chama decide a transação | `regras.md` 5.1; `main.py` |
| Como é a multa? | 7 dias ou mais: zero; 2 a 6: 50% de uma diária; 0 ou 1: 100%; entrada passada: `NO-SHOW` | `regras.md` 4.1 |
| E o late check-out? | Até 12:00 nada; até 18:00, 50% da diária; depois, uma diária | `regras.md` 4.2 |
| Por que `valor_total_bruto` na reserva? | Guarda o preço do momento; mudar a tarifa não altera reservas antigas | DER e `regras.md` 3 |
| Por que `Decimal`? | `float` perde centavos e pode impedir o `CALL` de achar a procedure | `main.py`, `api.py` |
| Por que não indexar toda coluna? | Índice custa na escrita; `Pagamento.id_reserva` não entra em JOIN | README seção 5 |
| Onde a IA errou? | Resultados de consultas que não batiam, nomes de colunas inexistentes, fuso em UTC | README seção 7 |
| A tela faz parte da regra? | Não: ela chama a API, e a regra está nas procedures, triggers e constraints | README seção 4.0 |

Cada integrante deve conseguir explicar o próprio trecho: o professor pode escolher qualquer um.

## Entrega (depois do merge final)

```bash
git switch main
git pull
git tag v1.0.0
git push origin v1.0.0
git rev-parse v1.0.0                  # hash para a capa
git clone https://github.com/aruwer/A3BancoDeDados_Hotel.git entrega
```

Compacte a pasta `entrega` **inteira, com a `.git`** (não use `git archive`). Teste o clone antes: `docker compose up -d --wait` e `docker compose run --rm testes`.

Capa em PDF: nome do projeto, integrantes com RA, link do repositório, tag e hash do commit.
