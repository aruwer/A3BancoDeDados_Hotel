# Log de Uso de IA: Yuri (Hotel Host)

Registro do que foi feito com a IA na revisão de formatação do `01_ddl.sql`, `02_inserts.sql` e `03_consultas.sql` e na geração de dados fictícios. Para juntar ao `docs/ia-log.md` e à seção 7 do `README.md` (o `AGENTS.md` pede os dois): copie as seções 1, 3 e 4 e renumere as linhas da tabela depois das já existentes.

O registro mede transparência e senso crítico: só entra o que de fato aconteceu nesta sessão.

## 1. Ferramenta e modelo

| Item | Valor |
|---|---|
| Ferramenta | Claude, pelo chat do claude.ai |
| Modelo | Claude Sonnet 5.5 |
| Data da sessão | 18/11/2026 |
| Skills do repositório | nenhuma |
| Banco usado nos testes | nenhum: o ambiente do chat não tem PostgreSQL nem `psql`, então **o Claude não executou nenhum SQL** |
| Dados | só dados fictícios; nenhum dado pessoal real foi enviado |
| Arquivos enviados | `01_ddl.sql`, `02_inserts (1).sql` e `03_consultas (1).sql` |

## 2. Resumo da conversa (em ordem)

1. **Dados fictícios.** O Yuri pediu registros com `cpf`, `nome_completo`, `email`, `telefone` e `data_cadastro`. O Claude gerou 10 registros em SQL, com CPFs de dígitos verificadores válidos e e-mails `example.com`.
2. **Troca de domínio dos e-mails.** A pedido, os e-mails passaram a alternar entre `gmail.com` e `hotmail.com`. O Claude avisou depois da troca que, por serem domínios reais, algum endereço poderia existir e que `example.com` era mais seguro para LGPD.
3. **Pedido de revisão.** O Yuri avisou que enviaria SQLs para checar indentação e estrutura. O Claude descreveu o que iria verificar.
4. **Revisão dos 3 arquivos.** O Claude apontou problemas de indentação nos três arquivos (`REFERENCES` sem recuo, `ck_reserva_status` longo demais, `INSERT` de `Reserva` com linhas de cerca de 200 caracteres, dois estilos de `SELECT`, comentários longos), o nome dos uploads com `(1)` e sugeriu melhorias de esquema (`NOT NULL`, mais `CHECK`s, índices nas FKs). Disse ter conferido à mão os resultados esperados de Q01 a Q05 contra o `02_inserts.sql`.
5. **Aplicação dos ajustes.** A pedido ("faça"), o Claude devolveu os três arquivos corrigidos, com os nomes certos. Avisou que não conseguiu rodar no PostgreSQL 17 e que os `NOT NULL`, os `CHECK`s e os índices mudam o esquema, não só a formatação.
6. **Arquivo da conversa e este log.** O Claude gerou `conversa_completa.md` e, depois, este log.

## 3. Registros

| # | Artefato | Pedido (resumo) | O que o agente errou ou omitiu | O que o grupo fez |
|---|---|---|---|---|
| 1 | Dados fictícios (`cliente`) | 10 registros com `cpf`, `nome_completo`, `email`, `telefone`, `data_cadastro` | **Omissão de contexto:** o agente criou uma tabela `cliente` genérica, que não existe no projeto (a tabela do modelo é `Hospede`), porque o pedido não trazia o esquema. A afirmação de que os CPFs tinham dígitos verificadores válidos não foi testada no momento; ao montar este log os 10 CPFs foram recalculados por script e **todos têm os dois dígitos corretos** | Os 10 CPFs foram recalculados por script e estão corretos; a tabela `cliente` não existe no repositório |
| 2 | Dados fictícios (e-mails) | Alternar os e-mails entre hotmail e gmail | **Omissão:** o risco de usar domínios reais (e-mails que podem existir, LGPD) só foi dito depois de entregar a troca, e não antes de fazê-la | O `02_inserts.sql` do repositório não contém `gmail` nem `hotmail` (conferido ao montar este log); os 9 e-mails do arquivo são `example.com`, como o `ia-log.md` já registra |
| 3 | `01_ddl.sql`, `02_inserts.sql`, `03_consultas.sql` (revisão) | Verificar indentação e estrutura de 3 arquivos SQL | **Risco de afirmação:** o agente disse ter conferido à mão Q01 a Q05, mas não executou SQL, então a conferência foi por leitura. **Fora do escopo pedido:** além da indentação, sugeriu mudanças de esquema (`NOT NULL`, `CHECK`s, índices) sem ter visto as procedures, o trigger, os testes nem o `04_indices.sql`. A sugestão de `percentual_desconto` entre 0 e 100 não conhecia a regra do projeto; o DDL do repositório usa `IN (0, 5, 10)` | O `01_ddl.sql` do repositório usa `IN (0, 5, 10)` para o desconto, e não o intervalo de 0 a 100 sugerido |
| 4 | `01_ddl.sql`, `02_inserts.sql`, `03_consultas.sql` (arquivos corrigidos) | Aplicar os ajustes e devolver os três arquivos com os nomes certos | **Limitação:** o agente não rodou os scripts no PostgreSQL 17 e avisou. **Risco não visto:** criou 5 índices `idx_` nas FKs dentro do `01_ddl.sql`, sem conhecer o `04_indices.sql`, que já cria índices (`idx_reserva_quarto`, `idx_quarto_categoria` etc.); se os dois fossem aceitos, haveria índices duplicados. Também padronizou as tabelas em `snake_case` minúsculo | Conferido ao montar este log: o `01_ddl.sql` do repositório **não tem `CREATE INDEX`** (os índices ficaram só no `04_indices.sql`, então não há duplicação) e usa `snake_case` (`hospede`, `reserva`, `consumo_servico`), com exceção de `Pagamento`; o `04_indices.sql` ainda escreve `Reserva` e `Consumo_Servico`, o que funciona porque o PostgreSQL ignora a caixa em nomes sem aspas. O Claude recomendou rodar `01` e `02` com `ON_ERROR_STOP=1` e conferir as saídas do `03` contra os resultados esperados dos comentários |

Todos os erros acima são da IA ou do pedido sem contexto. O que mais pede atenção do grupo: a conferência de Q01 a Q05 contra o banco (linha 3) e a execução dos scripts, que a IA não fez (linha 4).

## 4. Dificuldades (não foram erros da IA)

- Os arquivos foram enviados com os nomes `02_inserts (1).sql` e `03_consultas (1).sql`. O repositório e os comandos `psql` exigem `02_inserts.sql` e `03_consultas.sql`.
- O conteúdo original dos três arquivos não está no histórico da conversa (só as versões finais), então não dá para mostrar um antes e depois neste log. Se for preciso comparar, o histórico do Git tem as versões anteriores.

## 5. Reflexão

- **Onde a IA mais ajudou:** achar problemas de formatação que passam despercebidos na leitura (recuo de `REFERENCES`, linhas longas, dois estilos de `SELECT` no mesmo arquivo, contradição no cabeçalho do `02`) e gerar dados fictícios com CPFs válidos.
- **Onde mais errou:** em agir sem o contexto do projeto (tabela `cliente` em vez de `Hospede`, índices e `CHECK`s sugeridos sem ver o `04_indices.sql` e as regras) e em avisar sobre risco (domínios reais) só depois de entregar.
- **O que faríamos diferente:** passar à IA o esquema, o `regras.md` e o `04_indices.sql` já no primeiro pedido, pedir só formatação quando o objetivo for só formatação, e rodar cada arquivo no Docker antes de aceitar a versão "corrigida".
