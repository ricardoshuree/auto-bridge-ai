# Regra · trabalho

| Campo | Valor |
|---|---|
| Versão | 0.7 |
| Data | 24/12/2026 |
| Fonte | `knowledge-bridge\principios\principios.md`; método de parceria do projeto de origem (seções 1 e 3.3) |
| Origem | Nosso método, salvo onde indicado |
| Escopo | Genérico. Caminhos e comandos do projeto (pasta, comando de testes, timeout) vêm do `bridge.yaml`. |

---

## 1. Nomes alinhados com o dono

Nunca criar nem nomear arquivo, pasta, componente ou tool sem alinhar o nome com o dono. O chat propõe os nomes no DET
ou no bilhete; o Claude Code usa os nomes aprovados e, se precisar de um nome novo, propõe no bilhete de volta e
segue com o que não depende dele.

- **Origem:** nosso método.

## 2. Gravação de arquivos

1. **Ler o arquivo inteiro** antes de propor ou fazer mudança.
2. **Arquivo completo:** grava-se o arquivo inteiro no destino, nunca um trecho solto para o dono copiar.
3. **Backup em `x_backup\`** antes de alterar um arquivo que já existe. **Um lugar só:** a pasta
   `x_backup\` fica na raiz do auto-bridge (no modelo, `auto-bridge\x_backup\`; num projeto, a cópia
   `<projeto>\auto-bridge\x_backup\`), **nunca na raiz do projeto do cliente**, para sair junto com a pasta do método.
   Subpastas por quem gravou: `chat\` (Claude do chat), `claude-code\` (Claude Code) e `iniciar\` (o `iniciar.py`).
   Backups antigos ficam onde estão: não se movem nem se apagam.
4. **sha256 antes e depois** da gravação, para provar o que mudou.
5. **Preservar CRLF** como fim de linha. **Exceção:** os cartões do Backlog.md
   (`bridge-notes\backlog\`) ficam em LF, como a ferramenta grava: ela regrava os cartões a cada mudança.
6. **Conferir com `grep -n`** antes de apresentar.
7. **Python:** validar com `ast.parse` e rodar os testes.
8. **Validar em cópia** antes de gravar no projeto; teste que falha no código antigo e passa no novo.
9. **Aposentado vai para `z_quarentena/`:** nada se apaga.

- **Origem:** nosso método; o teste que falha antes e passa depois também é Superpowers, elemento D5.

## 3. Git é do Claude Code

- O Claude Code faz **commit e push a cada item** do lote, com a mensagem no padrão
  `<Fase F ou Onda N> · Lote L · item k/M: <resumo>` (ex.: `Fase 1 · Lote 2 · item 3/6: modelos`).
- No começo do lote, o Claude Code lista os itens no `andamento.md`; a cada item terminado, marca `- [x]` com hora e
  testes. Se a sessão cair, a próxima continua do primeiro item sem `[x]`.
- O chat **não faz commit**: o que ele gravar sobe no commit seguinte do Claude Code, citado no bilhete.
- **Um de cada vez no repositório:** enquanto o Claude Code trabalha, o chat só lê. Ninguém grava no repositório com
  uma execução em curso.
- **Uma máquina por vez** na branch principal; a outra faz `git pull` antes de começar.
- **Placares pendentes no item 1:** o executor grava o placar do lote (`bridge-notes\placares\<id>.json`, versionado)
  depois do bilhete de volta, quando o Claude Code já terminou e não pode mais fazer o commit. Por isso o **item 1 de
  todo lote** faz o commit dos placares que ficaram fora do git; sem placar pendente, o bilhete de volta diz isso.

- **O card anda com o lote:** todo bilhete cita o seu card do quadro do Backlog.md (linha `Card: TASK-N`; com mais
  de um, `· card: TASK-N` em cada item). O caminho é card → especificação → bilhete → entrega. O Claude Code move o
  card para "Em execução" no primeiro commit do lote e para "Em teste" no último, pelo comando do Backlog.md
  (`backlog task edit <n> -s "<coluna>"`, com o nome da coluna em `kanban.etapas` do `bridge.yaml`). O chat move para
  "Especificar" e, com o sim do dono, para "Entregue", sem lote rodando: só a linha do status do card, com backup.
  O chat abre cada resposta dizendo a etapa em que está.

- **Origem:** nosso método (o placar versionado, o item 1 e o card no bilhete).

## 4. Conduta antes de executar

- **Confirmar a abordagem antes de codificar:** opções com recomendação ("Minha sugestão é: …"), esperar aprovação.
- **Descrição de backlog não é ordem:** avaliar e criticar antes de executar.
- **Antes de desenhar uma tela:** explicar de onde ela vem e esperar o "sim"; depois de desenhar, esperar o
  "aprovado".
- **Dúvida de produto não se inventa:** vai para o bilhete de volta, e o trabalho segue com o que não depende dela.

- **Origem:** nosso método; Superpowers (plano antes da execução).

## 5. Comandos de terminal para o dono

Cada comando numa caixa de código própria, com a marca logo acima e a última linha literal `#pronto` (garante que a
linha anterior rode ao colar no PowerShell):

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
<comando>
#pronto
```

- Python e git em caixas separadas.
- Dizer **o que rodar, onde e o que esperar**.
- Comando que sobe servidor prende o terminal: preferir um lançador `iniciar | parar | status` em segundo plano.

- **Origem:** nosso método.

## 6. Regra de parada

Todo tema que não é o objetivo da onda ganha, **desde o primeiro bilhete**, limite de lotes e regra de parada escrita.
Atingido o limite, o que sobrar vira pendência (cartão) e o trabalho segue. Dentro de um lote, o bilhete lista os
itens: o que não couber vira sugestão para o próximo lote no bilhete de volta.

- **Origem:** nosso método (lição: tema sem limite cresce sozinho).

## 7. Sessão longa → handoff

Em sessão longa, ao começar a perder detalhe, avisar o dono e propor um handoff para uma sessão nova. O handoff traz o
estado real (git, andamento, último bilhete), as decisões, as pendências e o próximo passo.

- **Origem:** nosso método.

## 8. Atalho declarado (`shortcut:`)

Atalho que fica no código (solução provisória, caso não tratado, teste que falta) é dívida declarada, nunca
escondida. Vai numa **linha de comentário** própria, com o motivo e o cartão do backlog que paga a dívida:

```text
# shortcut: <motivo> · <cartão do backlog>
```

- O sinal de comentário é o da linguagem (`#`, `//`, `--`, `;`, `<!--`, `/*`); o marcador no meio de uma linha de
  código não conta.
- Sem motivo ou sem cartão, o atalho está fora do formato: criar o cartão antes do commit.
- `tools-bridge\checagens\atalhos.py` lista os atalhos dos arquivos versionados (arquivo:linha, motivo, cartão) e
  marca os que estão fora do formato; a revisão leva cada um para "Para depois" (modelo de revisão).

- **Origem:** Ponytail, R2 (registro de dívida); o formato do marcador é do nosso método.
