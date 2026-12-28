# Modelo · bilhete (chat → Claude Code)

| Campo | Valor |
|---|---|
| Versão do modelo | 0.6 |
| Data | 24/12/2026 |
| Fonte | `knowledge-bridge\ciclo\ciclo.md`; os primeiros bilhetes do auto-bridge |
| Origem | Nosso método + Superpowers (D3, D4, D5) + Ponytail (D1, D2, D5) + GitHub Spec Kit (checagem cruzada) |
| Uso | Escrito pelo chat, mostrado ao dono no bloco 🟪; depois do sim (Portão 2), entregue pela ponte e gravado no fim do `ponte.md`. Copiar e trocar cada `<campo>`. |

---

```markdown
🟪 BILHETE · Claude do chat → Claude Code
<Fase: F | Onda: N> · Lote: <L>
Card: <TASK-N[, TASK-M]>
Branch: <task-N-tema> (sai de <branch de partida>)

Assunto: <assunto em uma frase>
Origem: <chat, Project "<nome>">, <com o sim do dono em <dd/mm hh:mm> | pela fila que o dono aprovou em <dd/mm> (autonomia ligada)>.
Modo: <pela ponte | colado (exceção declarada: motivo)>.
Pasta: <caminho da raiz onde o Claude Code roda>
DET: <DET-NN v0.N | ficha curta de dd/mm>

LEITURA (inteiros, antes de começar)
- <arquivo> (<sha256 começa com ...>, se o chat gravou)

ITENS (um commit e push por item; mensagem "<Fase F ou Onda N> · Lote <L> · item k/M: <resumo>")

1. Pendentes no git<, e a junção do TASK-K> · requisito: <placar versionado no DET>
   - Commit de todo arquivo de bridge-notes\placares\ ainda fora do git (o executor grava o placar do lote anterior
     depois do bilhete de volta). Sem placar pendente: dizer no bilhete de volta e seguir.
   - <Com um card anterior em "Entregue" e ainda não juntado: juntar o branch <task-K-tema> ao <branch de partida>,
     como diz knowledge-bridge\regras\trabalho.md §3.1 (pendentes gravados no branch do card, junção sem gravar,
     testes, commit de junção e push). Conflito ou teste falhando: desfazer a junção, parar e avisar.
     Card anterior recusado: só os registros de bridge-notes voltam. Sem junção pendente: apagar esta linha.>

<k>. <título do item> · requisito: <R-N ou seção do DET>[ · card: <TASK-N>, quando o lote cita mais de um card]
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
- <US$ N por lote, a partir de lotes medidos | "sem teto: lote sem chamada paga">

CHECAGEM CRUZADA
| Requisito do DET | Item |
|---|---|
| <R-N> | <k> |
(Todo requisito do lote tem item; todo item aponta para um requisito.)

REGRAS DO LOTE
- Só o que está nos itens; o resto vira sugestão no bilhete de volta.
- Nunca se corta: lista genérica + regras_do_dominio do bridge.yaml.
- <regra específica deste lote: arquivos que não se tocam, conferência antes do commit>

REGRA DE PARADA
- Este lote tem só estes <M> itens. <limite de lotes do tema, se houver>

BILHETE DE VOLTA (fim da resposta e fim do ponte.md, cabeçalho "🟪 BILHETE · Claude Code → Claude do chat"; modelo em knowledge-bridge\modelos\bilhete-de-volta.md)
- Status por item, arquivo e commit; testes e conferências medidos; decisões tomadas; sugestões; perguntas; "não verificado".

FIM DO BILHETE
```

**Recebimento:** o bilhete termina sempre com a linha `FIM DO BILHETE`. Antes de começar, o Claude Code confirma
que a recebeu; sem ela, o bilhete chegou cortado: ele para, não executa nada e pede o resto.

**Formato que a ponte lê:** o cabeçalho `🟪 BILHETE · Claude do chat → Claude Code` e, logo abaixo, a linha
`Fase: F · Lote: L` (ou `Onda: N · Lote: L`) são os que a ponte reconhece para achar o último bilhete e mostrar a
etapa e o lote. A checagem `tools-bridge\checagens\molde.py` confere o cabeçalho, essa linha, as seções na ordem, os
itens numerados contra o M do padrão de commit e a linha `FIM DO BILHETE`. A ponte roda essa checagem no
`entregar` e só avisa (campo `avisos_molde`); a tool `<prefixo>checar` traz o relatório com a checagem cruzada.

**O branch do bilhete:** cada card é feito no seu branch (uma cópia de trabalho do projeto dentro do git), e o
bilhete o diz na linha `Branch: task-7-tema (sai de main)`, logo abaixo da linha Card: o número é o do card, o tema
tem de 2 a 4 palavras, sem acento, e o branch de partida é o principal do projeto, com o nome que ele tem. A junção ao
branch principal, depois do "Entregue" (do dono, ou da revisão do chat com a autonomia ligada), vai no item 1 do lote seguinte. Sem a linha Branch, o
`molde.py` dá um aviso, que nunca impede a entrega. A regra inteira está em `knowledge-bridge\regras\trabalho.md`
§3.1.

**O card do bilhete:** todo bilhete nasce de um card do quadro do Backlog.md e o cita na
linha `Card: TASK-7` (ou `Card: TASK-7, TASK-9`), logo abaixo da linha Fase/Lote; com mais de um card, cada item diz o
seu (`· card: TASK-9` no título). O caminho é card → especificação → bilhete → entrega: o chat leva o card a
"Especificar" ao escrever a especificação; o Claude Code o leva a "Em execução" no primeiro commit do lote e a "Em
teste" no último, pelo comando do Backlog.md (`backlog task edit <n> -s "<coluna>"`, com o nome da coluna em
`kanban.etapas` do `bridge.yaml`); o chat o leva a "Entregue" com o sim do dono, ou pela própria revisão com a autonomia
ligada. Sem a linha Card, o `molde.py`
dá um aviso, que nunca impede a entrega; card citado que não existe no quadro é aviso da `cruzada.py`.

---

## Origem de cada seção

| Seção | Origem |
|---|---|
| Cabeçalho, leitura, commit por item | Nosso método |
| Linha Card e "card:" no item | Nosso método (o quadro faz parte do método) |
| Linha Branch e a junção no item 1 | Nosso método (um branch por card); a ideia do branch por tarefa é do Superpowers |
| Item 1 com os placares pendentes | Nosso método (o placar sai depois do bilhete de volta) |
| Item no molde (arquivos, comando, saída esperada, ponto de parada) | Superpowers, D3 |
| Escada | Ponytail, D1 |
| Pontos tocados | Ponytail, D2 |
| Teste que falha antes | Superpowers, D5 |
| Teste por risco | Ponytail, D5 |
| Onde pode quebrar | Superpowers, D4 |
| Teto de custo | Nosso método (lição: bilhete que toca em chamada paga leva trava de custo) |
| Checagem cruzada | GitHub Spec Kit |
| Regras do lote, regra de parada, bilhete de volta | Nosso método |
| Linha `FIM DO BILHETE` e a confirmação no recebimento | Nosso método (lição L-13: bilhete longo colado chega cortado) |
