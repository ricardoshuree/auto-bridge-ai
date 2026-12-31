# Modelo · bilhete (chat → Claude Code)

| Campo | Valor |
|---|---|
| Versão do modelo | 0.7 |
| Data | 30/12/2026 |
| Fonte | `knowledge-bridge\ciclo\ciclo.md`; os primeiros bilhetes do auto-bridge |
| Origem | Nosso método + Superpowers (D3, D4, D5) + Ponytail (D1, D2, D5) + GitHub Spec Kit (checagem cruzada) |
| Uso | Escrito pelo chat, mostrado ao Product Owner no bloco 🟪; depois do sim (Gate 2), entregue pela ponte e gravado no fim do `ponte.md`. Copiar e trocar cada `<campo>`. |

---

```markdown
🟪 BILHETE · Claude do chat → Claude Code
<Fase: F | Release: N> · Sprint: <S>
Card: <TASK-N[, TASK-M]>
Branch: <task-N-tema> (sai de <branch de partida>)

Assunto: <assunto em uma frase>
Origem: <chat, Project "<nome>">, <com o sim do Product Owner em <dd/mm hh:mm> | pela fila que o Product Owner aprovou em <dd/mm> (autonomia ligada)>.
Modo: <pela ponte | colado (exceção declarada: motivo)>.
Pasta: <caminho da raiz onde o Claude Code roda>
DET: <DET-NN v0.N | ficha curta de dd/mm>

LEITURA (inteiros, antes de começar)
- <arquivo> (<sha256 começa com ...>, se o chat gravou)

ITENS (um commit e push por tarefa; mensagem "<Fase F ou Release N> · Sprint <S> · item k/M: <resumo>")

1. Pendentes no git<, e a junção do TASK-K> · requisito: <Métricas versionadas no DET>
   - Commit de todo arquivo de bridge-notes\placares\ ainda fora do git (o executor grava as Métricas da Sprint anterior
     depois do bilhete de volta). Sem Métricas pendentes: dizer no bilhete de volta e seguir.
   - <Com um Item do Backlog anterior em "Entregue" e ainda não juntado: juntar o branch <task-K-tema> ao <branch de partida>,
     como diz knowledge-bridge\regras\trabalho.md §3.1 (pendentes gravados no branch do Item do Backlog, junção sem gravar,
     testes, commit de junção e push). Conflito ou teste falhando: desfazer a junção, parar e avisar.
     Item do Backlog anterior recusado: só os registros de bridge-notes voltam. Sem junção pendente: apagar esta linha.>

<k>. <título da tarefa> · requisito: <R-N ou seção do DET>[ · card: <TASK-N>, quando a Sprint cita mais de um Item do Backlog]
   - Arquivos: <criar | alterar> <caminho>
   - Escada: <degrau em que parou: não precisa · já existe em <onde> · biblioteca padrão · dependência instalada · uma linha · código novo mínimo>
   - Pontos tocados: <chamadores, testes, fixtures, configs, exports; o que pode quebrar para quem usa>
   - Teste que falha antes: <teste e por que falha hoje>
   - Teste por risco: <obrigatório se há desvio, laço, parser, dinheiro ou segurança; "dispensado: trivial" se não>
   - Comando: <comando exato>
   - Saída esperada: <o que deve aparecer>
   - Ponto de parada: <quando parar e devolver, em vez de seguir>

ONDE PODE QUEBRAR
- <condição de falha que os testes ainda não cobrem>

TETO DE CUSTO
- <US$ N por Sprint, a partir de Sprints medidas | "sem teto: Sprint sem chamada paga">

CHECAGEM CRUZADA
| Requisito do DET | Item |
|---|---|
| <R-N> | <k> |
(Todo requisito da Sprint tem tarefa; toda tarefa aponta para um requisito.)

REGRAS DA SPRINT
- Só o que está nas tarefas; o resto vira sugestão no bilhete de volta.
- Nunca se corta: lista genérica + regras_do_dominio do bridge.yaml.
- <regra específica desta Sprint: arquivos que não se tocam, conferência antes do commit>

REGRA DE PARADA
- Esta Sprint tem só estas <M> tarefas. <limite de Sprints do tema, se houver>

BILHETE DE VOLTA (fim da resposta e fim do ponte.md, cabeçalho "🟪 BILHETE · Claude Code → Claude do chat"; modelo em knowledge-bridge\modelos\bilhete-de-volta.md)
- Status por tarefa, arquivo e commit; testes e conferências medidos; decisões tomadas; sugestões; perguntas; "não verificado".

FIM DO BILHETE
```

**Recebimento:** o bilhete termina sempre com a linha `FIM DO BILHETE`. Antes de começar, o Claude Code confirma
que a recebeu; sem ela, o bilhete chegou cortado: ele para, não executa nada e pede o resto.

**Formato que a ponte lê:** o cabeçalho `🟪 BILHETE · Claude do chat → Claude Code` e, logo abaixo, a linha
`Fase: F · Sprint: S` (ou `Release: N · Sprint: S`) são os que a ponte reconhece para achar o último bilhete e
mostrar a etapa e a Sprint. O formato antigo segue valendo: `Fase: F · Lote: L` (ou `Onda: N · Lote: L`), a seção
REGRAS DO LOTE e a mensagem de commit com `Lote`. A checagem `tools-bridge\checagens\molde.py` confere o cabeçalho,
essa linha, as seções na ordem, as tarefas numeradas contra o M do padrão de commit (`item k/M`) e a linha
`FIM DO BILHETE`. A ponte roda essa checagem no
`entregar` e só avisa (campo `avisos_molde`); a tool `<prefixo>checar` traz o relatório com a checagem cruzada.

**O branch do bilhete:** cada Item do Backlog é feito no seu branch (uma cópia de trabalho do projeto dentro do git), e o
bilhete o diz na linha `Branch: task-7-tema (sai de main)`, logo abaixo da linha Card: o número é o do Item do Backlog, o tema
tem de 2 a 4 palavras, sem acento, e o branch de partida é o principal do projeto, com o nome que ele tem. A junção ao
branch principal, depois do "Entregue" (do Product Owner, ou da revisão do chat com a autonomia ligada), vai na tarefa 1 da Sprint seguinte. Sem a linha Branch, o
`molde.py` dá um aviso, que nunca impede a entrega. A regra inteira está em `knowledge-bridge\regras\trabalho.md`
§3.1.

**O Item do Backlog do bilhete:** todo bilhete nasce de um Item do Backlog do quadro do Backlog.md e o cita na
linha `Card: TASK-7` (ou `Card: TASK-7, TASK-9`), logo abaixo da linha Fase/Sprint; com mais de um Item do Backlog, cada tarefa diz o
seu (`· card: TASK-9` no título). O caminho é Item do Backlog → especificação → bilhete → entrega: o chat leva o Item do Backlog a
"Especificar" ao escrever a especificação; o Claude Code o leva a "Em execução" no primeiro commit da Sprint e a "Em
teste" no último, pelo comando do Backlog.md (`backlog task edit <n> -s "<coluna>"`, com o nome da coluna em
`kanban.etapas` do `bridge.yaml`); o chat o leva a "Entregue" com o sim do Product Owner, ou pela própria revisão com a autonomia
ligada. Sem a linha Card, o `molde.py`
dá um aviso, que nunca impede a entrega; Item do Backlog citado que não existe no quadro é aviso da `cruzada.py`.

---

## Origem de cada seção

| Seção | Origem |
|---|---|
| Cabeçalho, leitura, commit por tarefa | Nosso método |
| Linha Card e "card:" na tarefa | Nosso método (o quadro faz parte do método) |
| Linha Branch e a junção na tarefa 1 | Nosso método (um branch por Item do Backlog); a ideia do branch por tarefa é do Superpowers |
| Tarefa 1 com as Métricas pendentes | Nosso método (as Métricas saem depois do bilhete de volta) |
| Tarefa no molde (arquivos, comando, saída esperada, ponto de parada) | Superpowers, D3 |
| Escada | Ponytail, D1 |
| Pontos tocados | Ponytail, D2 |
| Teste que falha antes | Superpowers, D5 |
| Teste por risco | Ponytail, D5 |
| Onde pode quebrar | Superpowers, D4 |
| Teto de custo | Nosso método (lição: bilhete que toca em chamada paga leva trava de custo) |
| Checagem cruzada | GitHub Spec Kit |
| Regras da Sprint, regra de parada, bilhete de volta | Nosso método |
| Linha `FIM DO BILHETE` e a confirmação no recebimento | Nosso método (lição L-13: bilhete longo colado chega cortado) |
