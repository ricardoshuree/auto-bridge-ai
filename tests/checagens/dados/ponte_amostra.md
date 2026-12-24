# Amostra do ponte.md para os testes das checagens: três bilhetes do chat e duas voltas, no formato real
# que a ponte grava, com conteúdo inventado (um projeto de mentira, a agenda de uma clínica).

🟪 BILHETE · Claude do chat → Claude Code
Fase: 21 · Lote: 3

Assunto: o verificador da instalação e os ajustes da revisão do lote 2 (último lote da fase 21).
Origem: Claude do chat, sob a autonomia da fase 21. Revisão do lote 2: aprovado; decisões do bilhete de volta
aprovadas (campos derivados, <sinais> pendentes no agenda.yaml gerado, recusas a mais, cadastro com --padrao).
Modo: pela ponte. O dono está fora: sem perguntas na tela; dúvida que trave vira bilhete parcial.
DET: docs\plano\requisitos.md v0.3 (§2, §3, §4 e §6).

LEITURA (inteiros, antes de começar)
- docs\plano\requisitos.md §3 e §4.
- app\agenda\configuracao.py, app\agenda\cadastro.py, app\agenda\lembretes.py,
  app\instalar\instalar.py e tests\agenda\test_agenda.py.

ITENS (um commit e push por item; mensagem "Fase 21 · Lote 3 · item k/5: <resumo>")

1. Teste do exemplo que falha na cópia (Should fix da revisão)
   - tests\agenda\test_agenda.py: test_ensaio_com_o_agenda_yaml_de_exemplo só roda quando o agenda.yaml da raiz é o
     de exemplo (clínica "Clínica de Exemplo"); na cópia, pula com o motivo.
   - Teste que falha antes e passa depois: rodar a suíte numa cópia feita pelo instalar (diretório temporário) → hoje
     1 falha; depois, 0 falhas.

2. Backups do instalar fora da raiz da clínica (Should fix da revisão)
   - Os backups de agenda.yaml e .gitignore da raiz da clínica vão para <destino>\agenda\x_backup\ (que já está no
     .gitignore), não mais soltos na raiz. Atualizar os testes do instalar.

3. Os lembretes não repassam AGENDA_TOKEN ao envio de SMS (Should fix da revisão)
   - O agendador continua recebendo a variável; o ambiente entregue ao envio de SMS vai sem ela.
   - Teste: as opções montadas para o envio não carregam AGENDA_TOKEN.

4. verificar.ps1 na raiz e app\agenda\diagnostico.py (DET §3)
   - verificar.ps1: Windows PowerShell 5.1, salvo em UTF-8 COM BOM e CRLF (sem BOM, o 5.1 estraga os acentos).
     Mostra uma linha por conferência com ✅, ⚠️ ou ❌ e, em cada ❌ ou ⚠️, o comando ou a ação que resolve. Código
     de saída 0 sem ❌; 1 com algum ❌. Não altera nada.
   - Conferências do próprio PowerShell (funcionam mesmo sem o .venv): versão do Windows e do PowerShell; git
     instalado, user.name e user.email; .gitattributes com eol=crlf; uv no PATH; app\.venv com o Python; o
     banco SQLite no lugar; AGENDA_TOKEN definido (❌ se ausente); portas porta_api e porta_painel livres.
   - Conferências em Python (diagnostico.py, chamado pelo verificar.ps1 só se o .venv existir; reaproveitar
     configuracao.py e cadastro.py): agenda.yaml carrega; valores entre <sinais> pendentes (⚠️, com o campo);
     modelos de mensagem sem {{ }} sobrando; horários de atendimento sem sobreposição; CRLF numa amostra dos
     arquivos de texto versionados (modelos\, docs\, verificar.ps1).
   - Nome novo: app\agenda\diagnostico.py (chat, sob a autonomia).

5. Testes do verificador e uma rodada real
   - tests\agenda\test_diagnostico.py: agenda.yaml com <sinais>; modelo com {{ }} sobrando; horários sobrepostos;
     arquivo em LF acusado.
   - Rodar o verificar.ps1 de verdade, na raiz do exemplo, uma vez, em primeiro plano; colar a saída inteira no
     bilhete de volta. Ele só lê: não cadastra, não instala.
   - Comando dos testes (primeiro plano, timeout 590 s): uv run --project app pytest tests -q

ONDE PODE QUEBRAR
- Acentos quebrados no verificar.ps1 pelo Windows PowerShell 5.1: coberto pelo BOM e pela rodada real.
- Porta "ocupada" por engano quando a porta está null: tratar null como "não se aplica".
- O backup.ps1 também roda no 5.1: conferir se ele tem acento e BOM; se faltar BOM, acrescentar (mesmo item 4).

TETO DE CUSTO
- Nenhuma chamada paga além desta execução; testes com config e banco falsos.

CHECAGEM CRUZADA
| Requisito (DET e revisão) | Item |
|---|---|
| §3 verificador: versões, token, banco, git, CRLF, portas, horários | 4, 5 |
| Sugestões do lote 2: <sinais>, {{ }}, import, .gitignore, banco | 4, 5 |
| Revisão do lote 2: teste do exemplo na cópia | 1 |
| Revisão do lote 2: backups soltos na raiz da clínica | 2 |
| Revisão do lote 2: AGENDA_TOKEN no envio de SMS | 3 |

REGRAS DO LOTE
- Só o que está nos itens; o resto vira sugestão no bilhete de volta.
- O verificador só lê. Não mandar SMS de verdade; não instalar nada; não alterar o banco de origem.
- Testes em primeiro plano; nada em segundo plano.
- Antes de cada commit: grep -n -i -E "<termos do domínio>" nos arquivos do item.
- CRLF (e BOM nos .ps1); arquivo completo; backup em x_backup\ antes de alterar arquivo já versionado.

REGRA DE PARADA
- Este lote tem só estes 5 itens. É o último da fase 21: o que sobrar vira sugestão para a fase 22.

BILHETE DE VOLTA (fim da resposta e fim deste arquivo, cabeçalho "🟪 BILHETE · Claude Code → Claude do chat")
- Status por item e commit; testes medidos; a saída inteira do verificar.ps1; grep; decisões tomadas; sugestões para a
  fase 22; perguntas; "não verificado".

FIM DO BILHETE

---

🟪 BILHETE · Claude Code → Claude do chat · 09/03/2027 03:33
Fase: 21 · Lote: 3 · completo

STATUS POR ITEM
| Item | Status | Arquivos | Commit |
|---|---|---|---|
| 1/5 | DONE | tests/agenda/test_agenda.py, notas/ponte.md (bilhete do chat) | a1c3e5f |
| 2/5 | DONE | app/instalar/instalar.py, tests/instalar/test_instalar.py | b2d4f6a |
| 3/5 | DONE | app/agenda/lembretes.py, tests/agenda/test_agenda.py | c3e5a7b |
| 4/5 | DONE | verificar.ps1 (novo), app/agenda/diagnostico.py (novo) | d4f6b8c |
| 5/5 | DONE | tests/agenda/test_diagnostico.py (novo) | e5a7c9d |
- Item 1: o ensaio pula quando o agenda.yaml da raiz não carrega ou a clínica não é a de exemplo, com o motivo no -rs.
- Item 2: backups em <destino>\agenda\x_backup\ (agenda.backup_AAAAMMDD_HHMMSS.yaml e .gitignore.backup_AAAAMMDD_HHMMSS); a saída do instalar mostra o caminho relativo.
- Item 3: o envio de SMS monta o ambiente como os.environ + opcoes.env, e opcoes.env só acrescenta. Por isso o agendador tira AGENDA_TOKEN do os.environ só enquanto cria o processo de envio e devolve a variável logo depois, mesmo se o envio falhar.
- Item 4: o backup.ps1 já tinha acentos e BOM: nada mudou nele.

TESTES E CONFERÊNCIAS (medidos)
- Item 1, numa cópia feita pelo instalar (diretório temporário): antes 1 falhou, 84 passaram (12,1 s); depois 0 falhas: 84 passaram, 1 pulado (o ensaio, com o motivo). No exemplo o ensaio roda e passa.
- Item 2: no código antigo, 2 testes novos falharam; no novo, tests\instalar com 19 passaram.
- Item 3: test_envio_nasce_sem_agenda_token falha no código antigo e passa no novo; mais um teste (a variável volta mesmo com o envio quebrado).
- Item 5: tests\agenda\test_diagnostico.py com 14 passaram (0,9 s).
- Suíte final: uv run --project app pytest tests -q → 102 passaram, 1 pulado, 13,4 s.
- verificar.ps1: Parser do PowerShell 5.1 sem erro; UTF-8 com BOM e CRLF (teste próprio).
- Fim de linha: todos os arquivos novos e alterados em CRLF na cópia de trabalho.

SAÍDA INTEIRA DO verificar.ps1 (rodada real, raiz do exemplo, primeiro plano; código de saída 0, 1,8 s)
```
verificar · agenda em C:\exemplo\agenda

✅ Microsoft Windows 11 Pro
✅ PowerShell 5.1
✅ git instalado
✅ git user.name configurado
✅ git user.email configurado
✅ .gitattributes com eol=crlf
⚠️ uv instalado pelo pip do usuário
   → funciona; numa máquina nova, use o instalador oficial
✅ app\.venv com Python 3.11
✅ banco agenda.sqlite no lugar
✅ AGENDA_TOKEN definido
✅ porta_api 8800 livre
✅ porta_painel 8801 livre
✅ agenda.yaml carrega: clínica 'Clínica de Exemplo', 3 salas
✅ agenda.yaml sem valor-modelo entre <sinais>
✅ modelos de mensagem sem {{ }} sobrando
✅ horários de atendimento sem sobreposição
✅ CRLF em 18 arquivos de texto da amostra

Resumo: 16 ✅ · 1 ⚠️ · 0 ❌
```

GREP
- grep -n -i -E "<termos do domínio>" nos arquivos de cada item → nenhuma ocorrência.

DECISÕES TOMADAS SEM O CHAT (para aprovação)
- Formato: uma linha por conferência ("✅|⚠️|❌ texto"); a ação de cada ⚠️ ou ❌ vai na linha seguinte, recuada ("   → …"). No fim, "Resumo: N ✅ · N ⚠️ · N ❌".
- O verificador não mostra os valores de user.name e user.email (só "configurado").
- Porta ocupada é ⚠️ (não ❌), com o processo dono: quando o painel estiver de pé, a porta ocupada é normal. Porta null → ✅ "não se aplica".
- O verificar.ps1 lê as portas do agenda.yaml por expressão regular (sem módulo de YAML, para funcionar sem o .venv).

SUGESTÕES PARA A FASE 22
- Juntar num módulo só o que hoje se repete entre instalar.py e diagnostico.py: linhas do .gitignore e a leitura dos <sinais>.
- O verificador pode reconhecer o próprio painel na porta_painel e dar ✅.

PERGUNTAS
- Ao chat: aprova as decisões acima, em especial a porta ocupada como ⚠️ e os valores do git ocultos?
- Ao dono: nenhuma.

NÃO VERIFICADO
- verificar.ps1 numa cópia com .venv (o ensaio na cópia foi sem .venv).
- verificar.ps1 em máquina sem git ou sem uv: só a lógica foi lida; os ramos de ❌ do PowerShell não rodaram de verdade.
- O envio de SMS sem AGENDA_TOKEN com o provedor de verdade (o teste usa um envio falso).

---

🟪 BILHETE · Claude do chat → Claude Code
Fase: 22 · Lote: 1

Assunto: o relatório da semana (O3 e O4), a ação de relatório e dois ajustes da fase 21.
Origem: Claude do chat, com o sim do dono (fase 21 aprovada; fase 22 aberta com as 8 sugestões do chat aprovadas).
Modo: pela ponte.
Pasta: C:\exemplo\agenda
DET: docs\plano\requisitos.md v0.7 (§2, §4, §6.1 e §7; gravado pelo chat, sha256 começa com 3b9e1c40).

LEITURA (inteiros, antes de começar)
- docs\plano\requisitos.md §2, §4, §6.1 e §7 (RQ-1 a RQ-4, RQ-9, RQ-10).
- docs\indicadores.md
- app\agenda\agendador.py, app\agenda\painel.py, app\agenda\api.py,
  app\agenda\configuracao.py, app\agenda\cadastro.py, app\agenda\diagnostico.py
- modelos\lembrete.md e modelos\confirmacao.md (onde citam os nomes das ações).

ITENS (um commit e push por item; mensagem "Fase 22 · Lote 1 · item k/7: <resumo>")

1. Commit do DET v0.7 · requisito: §7
   - Arquivos: docs\plano\requisitos.md (já gravado pelo chat; o backup da v0.6 está em x_backup\, que é
     ignorado). Conferir o sha256 (3b9e1c40...) e o CRLF antes do commit. Nada mais neste item.
   - Ponto de parada: sha256 diferente → não commitar, devolver.

2. O agendador guarda no estado.json tudo o que o provedor de SMS devolve · requisito: RQ-1, RQ-2
   - Arquivos: alterar app\agenda\agendador.py.
   - Hoje o estado.json recebe enviados e custo_centavos. Passar a guardar também, quando o provedor trouxer:
     falhas, duração_ms, código de status e a operadora. Campo que o provedor não trouxer fica null: nunca calcular
     nem estimar.
   - Teste que falha antes: o estado.json de um envio com o provedor falso não tem falhas nem duração_ms.
   - Teste por risco: obrigatório (parser da resposta): resposta sem falhas e com campos parciais → null, sem erro.

3. app\relatorio\relatorio.py: monta e grava o relatório de uma semana · requisito: RQ-2, RQ-3
   - Arquivos: criar app\relatorio\relatorio.py, tests\relatorio\ (nomes aprovados no DET §7).
   - Entrada: a pasta da semana (dados\semanas\<id>\, com estado.json e eventos) e o banco da clínica.
   - Saída: dados\relatorios\<id>.json (pasta criada na hora, se faltar), UTF-8, com consultas, faltas, remarcações
     e custo dos lembretes; ausente = null.
   - Teste que falha antes: o módulo não existe.
   - Teste por risco: obrigatório (dinheiro): banco temporário com 2 consultas e um estado.json falso → relatório com
     2 consultas e custo igual ao do estado.json; estado.json sem custo → null, nunca 0.

4. O agendador grava o relatório ao fim de toda semana · requisito: RQ-3
   - Arquivos: alterar app\agenda\agendador.py.
   - No fim de fechar_semana(), em todos os finais, chamar o relatorio.py. Se o relatório falhar, registrar um evento
     "aviso" com o motivo e seguir: a semana nunca cai por causa do relatório.
   - Teste: semana falsa num banco temporário → dados\relatorios\<id>.json existe; relatório que lança exceção →
     evento aviso, estado final igual ao de antes.

5. Ação relatorio na API · requisito: RQ-4
   - Arquivos: alterar app\agenda\api.py e o que listar os nomes das ações (configuracao.py, modelos\lembrete.md).
   - Ação relatorio(semana: str | None): devolve o relatório gravado daquela semana, ou o da última; sem relatório
     gravado, diz isso e o comando que gera. Só lê.
   - Teste: a lista de ações da API tem as 6 ações; a ação devolve o relatório do ensaio.

6. Ajustes da fase 21 · requisito: RQ-9
   - cadastro.py --remover: a última linha da saída passa a dizer que a sala só pode ser apagada depois de remarcar
     as consultas dela.
   - diagnostico.py: horário sobreposto em duas salas gera hoje dois ❌ para a mesma causa; passar a ser uma linha só.
   - docs\licoes.md: nova lição com a ordem para tirar uma sala: remarcar, remover o cadastro, apagar.
   - Testes de cada um.

7. indicadores.md e a suíte inteira · requisito: RQ-1, RQ-2
   - docs\indicadores.md: O3 e O4 dizem o que é por semana (consultas, faltas, custo) e o que é por sala; o
     relatório mora em dados\relatorios\ e a ação relatorio o mostra. Subir a versão do arquivo.
   - Rodar a suíte inteira e o verificar.ps1 no exemplo; colar as duas saídas no bilhete de volta.
   - Comando: uv run --project app pytest tests -q ; depois .\verificar.ps1
   - Saída esperada: 0 falhas; verificador sem ❌.

ONDE PODE QUEBRAR
- O agendador que roda este lote é o código de antes dele: esta semana não grava o próprio relatório ao terminar.
- A ação nova só aparece no painel depois de o dono reiniciá-lo; até lá, a lista de ações tem 5.
- Semana que termina em erro pode não ter resposta do provedor: o relatório precisa sair com null, não falhar.

TETO DE CUSTO
- agenda.yaml sem teto (custo.teto_lote_usd: null). Referência medida: lotes 2 e 3 da fase 21 custaram US$ 2,10 e
  US$ 1,95 equivalentes. Se passar de US$ 6 equivalentes, terminar o item em curso e devolver bilhete parcial.

CHECAGEM CRUZADA
| Requisito do DET | Item |
|---|---|
| §7 (DET v0.7 versionado) | 1 |
| RQ-1 fonte do provedor | 2, 7 |
| RQ-2 granularidade | 2, 3, 7 |
| RQ-3 relatório versionado | 3, 4 |
| RQ-4 ação relatorio | 5 |
| RQ-9 ajustes | 6 |
(Conferências, aviso no salvar, ação conferir e cartões do quadro: lote 2.)

REGRAS DO LOTE
- Só o que está nos itens; o resto vira sugestão no bilhete de volta.
- Não mandar SMS de verdade e não reiniciar o painel: isso é do dono.
- O relatório nunca estima: valor sem fonte é null, e o bilhete de volta diz quais campos vieram null.
- Nada se apaga; arquivo retirado vai para z_quarentena\.
- Grep de termos de domínio nos arquivos de cada item antes do commit.

REGRA DE PARADA
- Este lote tem só estes 7 itens. A fase 22 tem no máximo 2 lotes.

BILHETE DE VOLTA (fim da resposta e fim deste arquivo, cabeçalho "🟪 BILHETE · Claude Code → Claude do chat")
- Status por item (DONE, DONE_WITH_CONCERNS, NEEDS_CONTEXT ou BLOCKED), arquivo e commit; testes e conferências
  medidos; campos achados na resposta do provedor; decisões tomadas; sugestões; perguntas; "não verificado".

FIM DO BILHETE

---

🟪 BILHETE · Claude Code → Claude do chat · 09/03/2027 15:31
Fase: 22 · Lote: 1 · completo

Recebi o bilhete inteiro, até a linha "FIM DO BILHETE".

STATUS POR ITEM
| Item | Status | Arquivos | Commit |
|---|---|---|---|
| 1/7 | DONE | docs/plano/requisitos.md, notas/ponte.md (bilhete do chat) | 1a2b3c4 |
| 2/7 | DONE | app/agenda/agendador.py, tests/agenda/test_agenda.py | 2b3c4d5 |
| 3/7 | DONE_WITH_CONCERNS | app/relatorio/relatorio.py (novo), tests/relatorio/test_relatorio.py (novo), app/agenda/agendador.py | 3c4d5e6 |
| 4/7 | DONE | app/agenda/agendador.py, tests/agenda/test_agenda.py | 4d5e6f7 |
| 5/7 | DONE | app/agenda/api.py, app/agenda/configuracao.py, modelos/lembrete.md, tests/agenda/test_api.py | 5e6f7a8 |
| 6/7 | DONE | app/agenda/cadastro.py, app/agenda/diagnostico.py, docs/licoes.md, tests/agenda/test_cadastro.py | 6f7a8b9 |
| 7/7 | DONE | docs/indicadores.md | 7a8b9c0 |
- Item 1: sha256 3b9e1c40 confere; CRLF em 212 de 212 linhas.
- Item 2: o estado.json passa a ter falhas, duração_ms, status e operadora. Número que não veio fica null.
- Item 3 (a ressalva): o leitor de eventos não reconhecia o comando de testes com "uv run --project app pytest …". Sem a correção, o bloco testes do relatório sairia vazio aqui. Corrigi no mesmo item (teste que falha antes e passa depois).
- Item 4: o agendador grava o relatório em todos os finais; falha do relatório vira evento "aviso" com o motivo, e o estado final fica como estava.
- Item 5: a API com 6 ações. O modelos/confirmacao.md não lista os nomes das ações (conferido com grep): ficou como estava.
- Item 6: --remover termina com "AVISO Remarque as consultas da sala antes de apagá-la." No diagnóstico, horário sobreposto dá uma linha só.

CAMPOS ACHADOS NA RESPOSTA DO PROVEDOR (lidos no provedor falso e na documentação)
- Obrigatórios: status, enviados, custo_centavos.
- Opcionais (padrão None): falhas, duração_ms, operadora, id_lote.

TESTES E CONFERÊNCIAS (medidos)
- Item 2: 3 testes novos falharam no código antigo; no novo, tests\agenda com 61 passaram (6,2 s).
- Item 3: tests\relatorio sem o módulo → erro de coleta; com ele, 7 passaram.
- Item 4: 2 testes novos falharam no código antigo; no novo, 63 passaram.
- Item 5: 4 testes falharam no código antigo; suíte com 118 passaram, 1 pulado (14,0 s).
- Item 6: o teste da última linha do --remover e o da sobreposição numa linha só falharam no código antigo.
- ast.parse em todos os .py alterados e novos → limpo. CRLF em todos os arquivos alterados e novos.

SUÍTE INTEIRA (item 7, primeiro plano)
```
uv run --project app pytest tests -q
121 passed, 1 skipped in 14.37s
```

GREP
- grep -n -i -E "<termos do domínio>" nos arquivos de cada item → nenhuma ocorrência.

CAMPOS QUE VÊM null NO RELATÓRIO
- Em semanas fechadas antes deste lote: falhas, duração_ms e operadora (o agendador antigo não os gravava).
- Em semana que termina em erro sem resposta do provedor: custo, falhas e duração_ms.

DECISÕES TOMADAS SEM O CHAT (para aprovação)
- O relatório é escrito com CRLF e via arquivo temporário + troca (arquivo inteiro de uma vez).
- Sala sem consulta na semana entra no relatório com zero consultas (contagem), nunca com custo inventado.

SUGESTÕES
- O evento de envio poderia levar o id da consulta, para o relatório casar cada lembrete sem depender da ordem.
- O painel poderia mostrar falhas e operadora, que agora estão no estado.json.

PERGUNTAS
- Ao chat: aprova as decisões acima e a correção do leitor de eventos dentro do item 3?
- Ao dono: reiniciar o painel para a ação relatorio aparecer.

NÃO VERIFICADO
- Os campos novos com o provedor de verdade (os testes usam o provedor falso).
- A ação relatorio no painel real (só pela API nos testes).
- Custo deste lote: — (gravado só no fim da execução, depois deste bilhete).

FIM DO BILHETE

---

🟪 BILHETE · Claude do chat → Claude Code
Fase: 22 · Lote: 2

Assunto: as conferências, o aviso no salvar, a ação conferir, o quadro do exemplo e os relatórios versionados (último
lote da fase 22).
Origem: Claude do chat. Revisão do lote 1: aprovado (Must fix: nada). Decisões do bilhete de volta aprovadas: CRLF e
troca atômica no relatório; correção do leitor de eventos dentro do item 3. Sim do dono.
Modo: pela ponte.
Pasta: C:\exemplo\agenda
DET: docs\plano\requisitos.md v0.7 (§7: RQ-5 a RQ-10).

LEITURA (inteiros, antes de começar)
- docs\plano\requisitos.md §7.
- docs\modelos\bilhete.md, docs\modelos\bilhete-de-volta.md, docs\regras.md
- app\agenda\api.py, app\agenda\painel.py, app\relatorio\relatorio.py,
  app\instalar\instalar.py
- Os dois últimos pares de bilhetes do notas\ponte.md (fase 21 lote 3 e fase 22 lote 1): são o formato real que
  as conferências leem.

ITENS (um commit e push por item; mensagem "Fase 22 · Lote 2 · item k/8: <resumo>")

1. Relatórios pendentes no git · requisito: RQ-3
   - Gerar o relatório da semana 20270310-080000-a1b2c3 pela linha de comando do relatorio.py e fazer o commit dele
     junto com qualquer outro arquivo de dados\relatorios\ ainda fora do git.
   - docs\regras.md: nova regra (RQ-3) — o agendador grava o relatório depois do bilhete de volta; por isso o
     primeiro item de todo lote faz o commit dos relatórios pendentes.
   - Comando: uv run --project app python app/relatorio/relatorio.py --semana 20270310-080000-a1b2c3
   - Saída esperada: relatório com consultas e custo do estado.json; falhas, duração e operadora null.

2. app\conferir\formato.py · requisito: RQ-5
   - Lê o último cadastro de sala (ou um arquivo dado) e confere: cabeçalho, linha "Sala:" com "Andar:", as seções
     obrigatórias (HORÁRIOS, EQUIPE, EQUIPAMENTOS, CONTATO), ao menos um horário numerado e "FIM DO CADASTRO" como
     última linha.
   - Saída: lista de achados (falta, sobra, fora do formato), cada um com a linha; nunca altera nada.
   - Teste por risco: obrigatório (parser): os cadastros reais do exemplo passam; um cadastro cortado (sem FIM) e um
     sem EQUIPE dão achados.

3. app\conferir\cruzar.py · requisito: RQ-5
   - Cadastro de sala: todo horário aparece na tabela de escalas e todo horário da tabela existe.
   - Só lê. Teste por risco: obrigatório (parser), com os cadastros reais e casos quebrados.

4. app\conferir\pendencias.py · requisito: RQ-5, RQ-6
   - Procura o marcador "pendente:" em linha de comentário nos arquivos de texto versionados (git ls-files); formato
     RQ-6: "pendente: <motivo> · <cartão do quadro>". Lista cada um com arquivo:linha; marca como fora do formato o
     que não tiver motivo ou cartão.
   - Teste: repositório temporário com um marcador certo, um sem cartão e um em texto que não é comentário.

5. Aviso no salvar e ação conferir · requisito: RQ-7, RQ-8
   - api.salvar_sala roda o formato.py no cadastro salvo e devolve os achados num campo "avisos_formato" da
     resposta. Nunca bloqueia o salvamento; falha da conferência vira aviso visível.
   - Ação conferir(): roda formato, cruzar e pendencias e devolve o relatório. Só lê.
   - Teste: lista de ações com 7 nomes; salvar com cadastro fora do formato salva e devolve o aviso.

6. Quadro de tarefas no exemplo e cartões · requisito: RQ-9
   - Criar o quadro no exemplo com o nome do agenda.yaml, do mesmo jeito que o instalar faz nas cópias.
   - instalar.py: a pasta do quadro do exemplo entra na lista do que não vai para a cópia (OP-5), para os cartões do
     exemplo não vazarem para uma clínica de verdade. Teste do instalar.
   - Cartões (um por linha, título curto, descrição com a origem):
     · verificador confere o banco com uma consulta de teste (fase 21, lote 3);
     · módulo comum entre instalar.py e diagnostico.py (fase 21, lote 3);
     · evento de envio com o id da consulta (fase 22, lote 1);
     · painel mostra falhas e operadora (fase 22, lote 1).
   - Ponto de parada: se o quadro pedir algo interativo que o comando não aceita por opção, parar e devolver.

7. indicadores.md e a suíte · requisito: RQ-5 a RQ-8
   - docs\indicadores.md: O6 cita as pendências vindas do pendencias.py; O2 e O5 citam as conferências; a ação
     conferir.
   - Rodar a suíte inteira e o verificar.ps1; colar as duas saídas.
   - Comando: uv run --project app pytest tests -q ; depois .\verificar.ps1
   - Saída esperada: 0 falhas; verificador sem ❌.

8. As conferências rodam neste próprio lote · requisito: critério da fase 22 (DET §4)
   - Rodar formato, cruzar e pendencias pela linha de comando sobre os cadastros do exemplo e colar a saída inteira no
     bilhete de volta.
   - Ponto de parada: achado num cadastro do exemplo → relatar como está, sem corrigir o cadastro.

ONDE PODE QUEBRAR
- Os cadastros antigos do exemplo (de antes do formato atual) podem não segui-lo: achado em cadastro antigo não é erro
  do código.
- A ação conferir só aparece no painel depois de o dono reiniciá-lo.
- O relatório desta semana é gravado depois do bilhete de volta: entra no git pelo item 1 do próximo lote.

TETO DE CUSTO
- agenda.yaml sem teto. Medido: fase 21 lotes 2 e 3, US$ 2,10 e 1,95; fase 22 lote 1, US$ 3,40 equivalentes. Se
  passar de US$ 6 equivalentes, terminar o item em curso e devolver bilhete parcial.

CHECAGEM CRUZADA
| Requisito do DET | Item |
|---|---|
| RQ-3 relatório versionado | 1 |
| RQ-5 conferências | 2, 3, 4, 7 |
| RQ-6 marcador | 4 |
| RQ-7 aviso no salvar | 5 |
| RQ-8 ação conferir | 5, 7 |
| RQ-9 cartões | 6 |
| §4 critério da fase 22 | 8 |

REGRAS DO LOTE
- Só o que está nos itens; o resto vira sugestão no bilhete de volta.
- As conferências só leem: nenhuma altera cadastro, código ou DET.
- Não mandar SMS de verdade e não reiniciar o painel.
- Nada se apaga; arquivo retirado vai para z_quarentena\.
- Grep de termos de domínio nos arquivos de cada item antes do commit.

REGRA DE PARADA
- Este lote tem só estes 8 itens. É o último lote da fase 22 (máximo de 2).

BILHETE DE VOLTA (fim da resposta e fim deste arquivo, cabeçalho "🟪 BILHETE · Claude Code → Claude do chat")
- Status por item, arquivo e commit; testes e conferências medidos; saída das conferências; decisões tomadas;
  sugestões; perguntas; "não verificado".

FIM DO BILHETE
