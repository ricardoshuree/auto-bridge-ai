# 05 · Problemas comuns

O que fazer quando algo não sai como nos guias 01 a 04. Primeiro a tabela (sintoma → causa → o que fazer); depois, os
blocos citados nela. Mesmo formato dos outros guias: cada bloco de comando vem com a marca 🟢 logo acima e termina com
`#pronto`, e usa as variáveis do guia 02, passo 1 (num terminal novo, cole antes aquele bloco). `<prefixo>` é o
prefixo das tools do projeto.

## Tabela

| Sintoma | Causa | O que fazer (quem faz) |
|---|---|---|
| As tools `<prefixo>…` não aparecem no chat | O Claude Desktop não foi reiniciado **pela bandeja** depois do registro; ou a ponte não foi registrada; ou foi registrada com outro Python | Rode o doctor da cópia (guia 02, passo 6; pessoa ou Claude Code). `⚠️ ponte … não registrada` → guia 02, passo 5. `❌ ponte … registrada com outro Python` → siga a linha `→`. Depois, confira as pontes (guia 02, passo 8a) e reinicie pela bandeja (só pessoa). |
| As tools `<prefixo>…` sumiram ou não respondem depois de atualizar o método (o `update.ps1` terminou com `ATUALIZAÇÃO PRONTA`) | O Claude Desktop segue com a ponte de antes até o reinício **pela bandeja**; ou o reinício não aconteceu porque havia Sprint rodando noutra ponte; ou as ferramentas da cópia (`tools-bridge\.venv`) ficaram pela metade | Bloco "A ponte não responde depois de atualizar". |
| A aba **Upgrade** diz "Não atualizei: parou na etapa N de 16", com "Tudo voltou como estava" | Uma recusa ou uma falha antes do commit: Sprint rodando, mudança por guardar além do `bridge.yaml`, merge pela metade, sem internet para baixar, o `uv sync` ou o doctor da cópia com erro. O próprio `update.ps1` desfaz o que tinha feito | Leia o motivo e o "O que fazer" na aba, resolva e clique em **Tentar de novo** (pessoa). O passo a passo de cada etapa está no guia 04, "O caminho de um botão". |
| A aba **Upgrade** diz "A atualização parou na etapa N de 16", com a hora | O processo que corria a lista terminou antes do fim: o computador desligou, ou alguém o fechou. Ninguém desfez nada depois disso | Bloco "A atualização parou no meio", abaixo (pessoa ou Claude Code). |
| A aba **Upgrade** diz "A <versão> está instalada; falta reiniciar o Claude Desktop" | Logo antes de fechar o Claude Desktop, havia uma Sprint rodando em algum projeto (a lista confere de novo nessa hora e não fecha); ou fechar, abrir ou a ponte não deu certo | Quando a Sprint terminar, clique em **Reiniciar o Claude Desktop agora** (ou **Continuar de onde parou**); ou reinicie pela bandeja: Sair, e abra de novo (só pessoa). A versão nova já está instalada e com commit. |
| A aba **Upgrade** diz que não conferiu a versão ("sem internet", "resposta estranha") ou nunca mostra o 🔔 | Sem internet, o GitHub fora do ar ou respondendo outra coisa; ou **Conferir sozinho** desmarcado na aba Configurações (nenhuma consulta sai) | Com internet, clique em **Conferir de novo** (uma vez por minuto). Desligado de propósito: a aba diz isso; marque de novo nas Configurações para voltar a conferir (pessoa). |
| O chat diz que a ponte está ocupada: a entrega foi recusada | Já há uma execução rodando **neste** projeto: a ponte roda uma por vez | Peça ao chat o andamento (`<prefixo>andamento`; só pessoa, no chat) e espere terminar. Nada a consertar. |
| O andamento mostra **PAROU** | O processo do Claude Code morreu com o estado "rodando": queda de conexão no meio da tarefa (lição L-11), reinício ou atualização do Claude Desktop com a Sprint iniciada como antes, dentro do grupo dele (L-07), ou o computador desligou | A perda é de no máximo uma tarefa: as anteriores já têm commit e push. Veja o bloco "Retomar depois de PAROU". |
| A execução caiu logo depois de o Claude Desktop se atualizar sozinho | A Sprint nasceu como antes, dentro do grupo de processos do Claude Desktop (L-07): a resposta da entrega trouxe o aviso "Esta Sprint não sobrevive a uma atualização do Claude Desktop", com o motivo (no `estado.json` da execução, campo `lancamento`); ou o aviso "Não deu para confirmar que esta Sprint sobrevive a uma atualização do Claude Desktop" (nasceu pelo caminho novo, mas a ponte não conseguiu conferir o grupo); ou ela é de uma versão de antes do caminho novo. O doctor diz se aqui a Sprint nasce fora do grupo | Igual ao PAROU: retomar da primeira tarefa sem `[x]`. Para evitar: rode o doctor e veja a linha do grupo do Claude Desktop; com o aviso, não reinicie nem aceite atualização com Sprint rodando (guia 03, passo 6). |
| O chat diz que a entrega foi recusada: "Entrega recusada, nada foi criado nem lançado: …"; ou a aba Configurações mostra "O bridge.yaml tem um limite inválido" e não oferece Salvar | Na hora de entregar (e de responder), a ponte lê de novo o `bridge.yaml` da cópia que está no disco. Ele não carrega (ilegível, campo faltando) ou a parada automática escrita à mão não vale como dinheiro: `custo.parada_lote_usd` com texto (mesmo entre aspas, como `"12"`), `true`/`false`, zero, negativo ou `.inf`. A mensagem traz o campo, o valor e o motivo; nenhuma execução é criada e o modelo não é chamado. O aviso de custo (`custo.teto_lote_usd`) inválido não recusa: a entrega segue, o chat conta o aviso (campo `avisos_configuracao`) e a Sprint sai sem aviso nas Métricas | Abra o `bridge.yaml` da cópia e corrija o campo citado na mensagem: um número em dólares maior que zero (ex.: `8`) ou `null` para desligar (pessoa ou Claude Code). O doctor mostra o mesmo motivo (`powershell -NoProfile -ExecutionPolicy Bypass -File .\doctor.ps1`, na pasta da cópia). Depois, peça ao chat para entregar de novo: não precisa reiniciar o Claude Desktop, porque a ponte lê o arquivo a cada entrega. |
| O painel da aba Ao vivo mostra o custo como **—** | O contador ainda não recebeu nenhuma resposta do modelo (o começo da Sprint), ou não abriu: o motivo aparece ao lado do traço ("o contador ainda não gravou o custo.json", "nenhum evento api_request recebido ainda", "Sprint sem contador de custo: …"). Execução de antes do contador: "execução sem custo.json". A Sprint segue igual em todos os casos | Nada a fazer na Sprint. Se continuar sem número depois das primeiras respostas, veja os eventos "aviso" da execução (motivo do contador) e o `stderr.log` da pasta da execução; no fim, o custo final do Agent SDK segue nas Métricas. |
| Cliquei em **Parar** › **No fim da tarefa atual** e a Sprint ainda não parou | O recado chega ao Claude Code no retorno da **próxima ferramenta**: um comando longo (a suíte de testes, por exemplo) segura o recado até terminar. Depois, ele ainda termina a tarefa, com testes, commit e push, antes de escrever o bilhete parcial | Espere: o painel passa de "Esperando a próxima ferramenta" para "Recado entregue" e depois para "Parado por você". Com pressa, **Parar agora** no mesmo painel interrompe na hora (a tarefa em curso fica pela metade; os prontos estão no git). |
| O painel diz **A parada automática não vai funcionar nesta Sprint** | A parada automática está ligada, mas o contador não tem número: ele não abriu, nenhuma resposta do modelo chegou a ele, ou uma tarefa foi gravado sem número. O motivo aparece na faixa | A Sprint segue até o fim ou até você parar no botão **Parar**. Para a causa do contador, veja a linha do custo **—** neste guia. Na Sprint seguinte, a parada volta a valer sozinha. |
| A Sprint parou pelo limite da parada automática, mas o custo final passou do limite | A parada é sempre no fim da tarefa em curso: o recado chega na próxima ferramenta, e a tarefa ainda termina, com testes, commit, push e o bilhete parcial. Se o limite chegou logo depois de uma tarefa terminar, ele para no fim da tarefa seguinte | Nada a corrigir. Para parar mais cedo, baixe o limite na aba Configurações; para continuar a Sprint, peça no chat (a conta recomeça). |
| O doctor mostra `❌ bridge.yaml: custo.parada_lote_usd inválido …` ou `❌ bridge.yaml: custo.teto_lote_usd inválido …` | A linha da parada automática (ou a do aviso de custo) foi escrita à mão com texto, booleano, zero, negativo ou infinito. Com a parada inválida, a ponte recusa a entrega (linha acima); com o aviso inválido, a Sprint seguiria sem o aviso de custo | Troque no `bridge.yaml` por um número em dólares maior que zero (ex.: 12) ou `null` para desligar. Enquanto o valor for inválido, a aba Configurações mostra o erro e não salva. |
| O doctor mostra `⚠️ bridge.yaml: custo.parada_lote_usd (…) menor ou igual ao aviso` | A parada está igual ou abaixo do aviso: a Sprint para antes de o painel avisar | Se é o que você quer, deixe. Senão, suba a parada acima do aviso (ou baixe o aviso) na aba Configurações. |
| O doctor mostra `⚠️ bridge.yaml: custo.freio_lote_usd: … não tem efeito: o campo foi aposentado` | Uma cópia antiga ainda tem a linha do freio automático, que saiu do método; ela não para nada | Guia 04, bloco "Uma cópia antiga com `custo.freio_lote_usd`". |
| O bilhete de volta diz que **a junção parou**: a tarefa 1 está `BLOCKED`, com "conflito em …" ou "teste falhando: …" | Ao juntar o branch do Item do Backlog aprovado ao branch principal, o git achou a mesma parte mudada nos dois (conflito), ou um teste falhou com os dois juntos. O Claude Code desfez a junção: o branch principal está como antes, o branch do Item do Backlog está intacto, e nada se perdeu | Nada a desfazer à mão. Leia no bilhete de volta os arquivos em conflito ou o teste que falhou e peça ao chat uma Sprint de correção no branch do Item do Backlog (bloco "A junção parou"; só pessoa, no chat). Nunca junte à mão. |
| O chat não voltou depois da Sprint: o observa mostra o fim, e a conversa segue parada | A volta agendada na entrega não aconteceu (a conversa ou o Claude Desktop estava fechado na hora, ou o chat não tinha como agendar e você não escreveu "terminou"). O Claude Code não consegue chamar o chat | Escreva no chat (só pessoa): `terminou. Leia o bilhete de volta com <prefixo>bilhete, confira os arquivos e o git e responda.` Nada se perdeu: o bilhete de volta está no `ponte.md` e no último commit da Sprint. Na próxima entrega, confira se o chat disse a hora da volta. |
| A Sprint parou esperando você (bilhete parcial: "esperando …") | O bilhete pediu uma decisão ou uma rodada real do Product Owner | Responda no chat; o chat continua a **mesma** sessão com `<prefixo>responder`. |
| O iniciar ou o `registrar.py` recusa: servidor ou prefixo já usados; ou o doctor mostra `❌ colisão` | Dois projetos com o mesmo `mcp.servidor` (colisão no Claude Desktop) ou o mesmo `mcp.prefixo_tools` (o chat confundiria as tools) | Antes do primeiro bilhete: veja o bloco "Trocar o servidor ou o prefixo". O nome do modelo (`ponte-auto-bridge-ai`, `ponte_abai_`, os do bridge.yaml dele) o iniciar já recusa. |
| `⚠️ porta_observa (ou porta_reservada) … ocupada por <processo>` no doctor, ou `ERRO  porta … ocupada por …` no `start.ps1` | Outro programa, ou o observa de outro projeto, usa a porta (o `start.ps1` nunca encerra nada que não seja o observa deste projeto; com o observa deste projeto no ar, o doctor mostra ✅) | Troque `execucao.porta_observa` no `bridge.yaml` da cópia (uma porta por projeto, ex.: 8702) e rode `powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1` de novo; ou feche você mesmo o programa citado (pessoa). |
| A página Ao vivo não abre (na entrega ou no `start.ps1`) | O observa não subiu (veja o fim do log), o navegador não abriu, ou a página já estava aberta havia menos de 90 s (aí a aba só se destaca) | Na pasta `auto-bridge`: `powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 status`; se parado, `… .\start.ps1` e leia a mensagem; `… .\start.ps1 logs -n 80` mostra o erro. Abra à mão `http://127.0.0.1:<porta>/`. A resposta da entrega traz o motivo no campo `pagina`. |
| A faixa do tester diz "As partes rápidas passaram" e a Sprint não fecha | Com `suite_completa: no_fim`, as partes rápidas a cada commit não são o "passou" que fecha: no fim, a suíte inteira roda no último commit de código, e a Sprint espera por ela | Nada: espere a suíte inteira (a faixa diz "Testando a suíte inteira do commit …"). Para ver antes, o desenvolvedor pede com `tester.py suite` (guia 03, "O tester mais econômico") |
| O tester diz "falha por tempo: passou do limite duas vezes" | Com `suite_completa: no_fim`, a parte passou do tempo limite, rodou mais uma vez sozinha com o dobro do limite, e passou do limite de novo: nenhum teste falhou até onde a saída mostra, mas a parte não terminou | Veja a saída da parte (o caminho vem no recado): se ela trava, corrija o teste; se a máquina está lenta, divida a parte em duas em `execucao.partes_testes` (o doctor confere se nenhum arquivo ficou de fora) (pessoa ou chat) |
| O doctor avisa `execucao.partes_rapidas inválido` ou `execucao.pastas_de_registro inválido` | A parte rápida não está escrita igual à de `execucao.partes_testes`; ou a pasta de registro é a raiz, fica fora do projeto, é citada por uma parte dos testes ou fica dentro de uma pasta que eles rodam (`tests/unit` com `pytest tests`) | Copie o comando igual ao de `partes_testes`; tire a pasta que os testes usam. As outras valem; o aviso diz o motivo de cada uma (pessoa ou chat) |
| O doctor avisa "`execucao.pastas_de_registro`: … vale, mas não dá para saber se os testes leem esta pasta" | Uma parte dos testes não diz pasta nenhuma (`pytest`, `npm test`, um script): o tester não sabe o que ela lê. A pasta vale; se um teste a ler, uma mudança só nela fecharia a Sprint sem teste | Escreva a pasta dos testes no comando da parte (`pytest tests -q`) ou tire a pasta do registro; se ela é mesmo só registro, deixe: o aviso é só um lembrete (pessoa ou chat) |
| A cada Sprint, abre uma janela preta do Windows Terminal chamada "claude", vazia, na frente das outras | A ponte lançava o programa que roda a Sprint sem terminal nenhum; o Windows criava então um terminal visível para ele, e o Claude Code, que usa o mesmo terminal, punha nele o título "claude". A janela não mostra nada, mas é da Sprint | O conserto vem na versão 0.5.0: o programa da Sprint nasce com um terminal escondido, e nada mais aparece, nem com o tester, o revisor ou a fila. A ponte é carregada pelo Claude Desktop quando ele abre: depois de atualizar a cópia (guia 04), reinicie o Claude Desktop **pela bandeja** (Sair e abrir de novo), sem Sprint rodando. Até lá, minimize a janela; **não a feche com Sprint rodando**: fechar derruba a Sprint, e o andamento mostra PAROU. Para ver o que o Claude Code está fazendo, a janela não serve (ela fica vazia): use a aba **Terminal** do observa, a conversa corrida da Sprint, só de leitura (guia 03, passo 3) (pessoa). |
| Mudei a tela (o `observa.html`) e a página continua a de antes, mesmo recarregando | O observa lê a página uma vez, quando sobe, e serve sempre essa: recarregar o navegador não traz a nova | Na pasta `auto-bridge`: `powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 restart` e recarregue a página (pessoa ou Claude Code). |
| O celular (ou outro computador do mesmo Wi-Fi) não abre a página | O observa está sem a rede (só abre neste computador): a opção não foi salva, ou foi salva e o observa não voltou do reinício; ou o firewall do Windows bloqueia a porta; ou o endereço usado é o do nome do computador, que muitos celulares não encontram; ou o IP mudou | Neste computador, na aba Configurações, bloco **Acesso pela rede**: "Agora: esta tela só abre neste computador." → marque **Permitir abrir pela rede** e **Salvar**: o observa reinicia sozinho (se ele não voltar, a aba mostra o comando, com o **Copiar**). Com "✗ Ainda não acessível pela rede: …", clique em **Liberar** (ou **Liberar e marcar esta rede como privada**, quando o Windows marca a rede como pública; na rede de empresa, a de domínio, quem libera a porta é quem cuida da rede) e aceite a janela de administrador do Windows (pessoa); recusada, nada muda e o botão continua ali. O `doctor.ps1` diz o mesmo na linha `rede_observa`. Use o **Endereço no celular ou em outro computador** que a aba mostra; o IP pode mudar (ao trocar de Wi-Fi, por exemplo): abra a aba de novo neste computador e copie. Celular e computador precisam estar no mesmo Wi-Fi. |
| O `install.ps1 -Projeto` termina com `❌ a pasta do projeto: falta · pasta com código (…): projeto com código só instala com -ComCodigo` | A pasta já tem código (dependências, fontes ou commits com eles) e a caixa veio sem `-ComCodigo`: o caso é o roteiro B, que o chat combina antes (etapa 4 do prompt). Nada foi gravado | Volte ao chat; com o seu sim na etapa 4, ele põe `-ComCodigo` (e `-Testes`, se houver testes) na caixa da etapa 5 (pessoa, no chat). |
| `❌ a pasta do projeto: falta · a pasta tem mais de 20000 itens, e a procura por código parou antes de ver tudo` | A procura por código chegou ao limite sem achar nenhum: sem ver a pasta inteira, não dá para dizer que ela não tem código. Nada foi gravado | Confira se `$projeto` é mesmo a pasta do projeto (e não uma pasta de cima, como a do usuário). Se for, e tiver código, volte ao chat para combinar o roteiro B (pessoa). |
| `❌ o repositório git do projeto: falta · o CLAUDE.md (ou o .gitignore) da raiz tem mudanças por guardar` | Com `-ComCodigo`, o commit da instalação leva o `CLAUDE.md` e o `.gitignore`: uma mudança sua neles, ainda sem commit, iria junto. Nada foi gravado. As linhas que a própria instalação acrescentou numa rodada interrompida não contam | Guarde a mudança num commit seu (`git add CLAUDE.md ; git commit -m "..."`) ou desfaça; depois cole a caixa de novo (pessoa ou Claude Code). |
| `❌ o repositório git do projeto: falta · há um merge (rebase, cherry-pick) pela metade no git` | Uma junção de branches, um rebase ou um cherry-pick começou e não terminou (talvez com conflito). Nada foi gravado | Termine (`git merge --continue`, `git rebase --continue`, `git cherry-pick --continue`) ou desfaça (`--abort`); depois cole a caixa de novo (pessoa ou Claude Code). |
| `⚠️ trabalho por guardar no git (N): …` no `install.ps1 -Projeto` | Há arquivos mudados ou novos fora da instalação | Nada a fazer: eles ficam fora do commit da instalação, como estavam. A instalação fica no branch em que a pasta está e nunca troca de branch. |
| `❌ o commit da instalação: falta` com uma saída do projeto (lint, formatador) logo acima | Um gancho do git do projeto (`pre-commit`) recusou o commit. A instalação nunca pula o gancho | Leia a saída do gancho; ajuste o que ele pede (ou peça ao chat) e cole a caixa de novo: o resto não é refeito (pessoa ou Claude Code). |
| Conferir instalação (aba Configurações) diz **Não deu para conferir** | O doctor não respondeu em 150 s, a saída veio sem a linha `Resumo:`, ou outra conferência estava em curso | Espere a outra terminar e clique de novo; se repetir, rode no terminal, na pasta `auto-bridge`: `powershell -NoProfile -ExecutionPolicy Bypass -File .\doctor.ps1` (pessoa ou Claude Code). |
| Qualquer ❌ ou ⚠️ do doctor ou do `install.ps1` | Varia: cada linha traz embaixo (`→ …`) o comando ou a ação | Tabelas do guia 01 ("O que fazer com cada ❌ e ⚠️"). |
| `git commit` falha com `Please tell me who you are` | Falta o `user.name` ou o `user.email` do git | `git config --global user.name "<seu nome>"` e `git config --global user.email "<seu e-mail>"` (guia 01, tabela do doctor). |
| O Windows não deixa apagar a pasta de um projeto tirado do método | O `python.exe` da cópia continua aberto pelo Claude Desktop até o reinício (L-12) | Reinicie o Claude Desktop pela bandeja e rode o mesmo `uninstall.ps1` de novo (bloco "Tirar um projeto do método"): a segunda rodada termina o que falta. |
| A Sprint está bem mais lenta que o mesmo trabalho no terminal; o doctor ou um aviso da Sprint diz "a ponte está N vezes mais lenta que o direto" | O Windows põe no modo de eficiência (o freio de energia) o programa sem janela que nasce pela ponte. Cada Sprint mede isso no começo (a razão de 1,5 ou mais vira aviso) | Bloco "A ponte está lenta", abaixo (o medir, pessoa ou Claude Code; o ajustar, só pessoa, como administrador). |

## Retomar depois de PAROU

- **Quem faz:** o bloco, pessoa ou Claude Code; a mensagem no chat, **só pessoa**. **Onde:** PowerShell e chat.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
git -C $projeto status --short
Select-String -Path (Join-Path $projeto 'auto-bridge\bridge-notes\andamento.md') -Pattern '^- \[ \]' | Select-Object -First 1 | ForEach-Object { "Primeira tarefa sem [x]: $($_.Line)" }
#pronto
```

- **O que esperar:** os arquivos que ficaram sem commit (a tarefa pela metade, se houver) e a primeira tarefa sem `[x]`.
  Daí, no chat:

```text
A execução parou (PAROU). Entregue pela ponte um pedido para continuar a mesma Sprint a partir da primeira tarefa sem [x] do andamento.md, partindo do git status.
```

## A junção parou

- **Quem faz:** a mensagem no chat, **só pessoa**. **Onde:** chat.

O que você vê: no bilhete de volta, a tarefa 1 com `BLOCKED` e a linha `Branch: … · junção: parou: …`, com os arquivos
em conflito ou o nome do teste que falhou. O Item do Backlog continua aprovado, o trabalho dele continua no branch do Item do Backlog, e o
branch principal está igual ao de antes da tentativa. Daí, no chat:

```text
A junção do branch do Item do Backlog parou. Leia o bilhete de volta, explique em linguagem simples o conflito ou o teste que falhou e proponha uma Sprint de correção no branch do Item do Backlog; depois dela, a junção de novo.
```

## Trocar o servidor ou o prefixo

- **Quem faz:** pessoa ou Claude Code. **Onde:** PowerShell. **Quando:** antes do primeiro bilhete (o `soul.md` e o
  `CLAUDE.md` gerados citam o servidor e o prefixo).

A cópia vai para a quarentena (nada se apaga) e o iniciar roda de novo com outros valores. O `CLAUDE.md` e o
`.gitignore` da raiz já têm as linhas do método e não são duplicados.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
New-Item -ItemType Directory -Force (Join-Path $projeto 'z_quarentena') | Out-Null
Move-Item (Join-Path $projeto 'auto-bridge') (Join-Path $projeto ('z_quarentena\auto-bridge_' + (Get-Date -Format 'yyyyMMdd_HHmmss')))
'Cópia movida para a quarentena: troque $servidor ou $prefixo no bloco do guia 02, passo 1, cole-o e refaça os passos 3 a 7.'
#pronto
```

- **Se a ponte antiga já estava registrada:** antes de mover, remova o registro dela (primeiro bloco de "Tirar um
  projeto do método") e só apague a quarentena depois de um reinício do Claude Desktop (L-12).

## Tirar um projeto do método

- **Quem faz:** os comandos, pessoa ou Claude Code; o reinício e as Instruções do Project, **só pessoa**. **Onde:**
  PowerShell, na pasta do modelo (nunca na cópia que está dentro do projeto), e a bandeja.

Um comando desfaz o que a instalação fez: o registro da ponte, a pasta `auto-bridge` e as linhas que ela pôs no fim do
`CLAUDE.md` e do `.gitignore`. Antes de mudar qualquer coisa, ele guarda uma cópia de segurança em
`<modelo>\x_backup\uninstall\<projeto>.<data>\`. Fica como está: o código, o quadro que já era do projeto, o que o
método gerou em `docs\`, os branches e o GitHub (o commit da retirada não é enviado).

**1 · Conferir antes, sem mudar nada:**

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd $modelo
powershell -NoProfile -ExecutionPolicy Bypass -File .\uninstall.ps1 -Projeto $projeto -SoConferir
#pronto
```

- **O que esperar:** as etapas de (a) a (f), cada uma com `faria`, e a última linha `SÓ CONFERI: nada foi mudado`.
- **Se der errado:** `❌ recusado: …`, com o motivo e, na linha de baixo, a ação (Sprint rodando, merge pela metade,
  `CLAUDE.md` com mudança por guardar, a pasta sem o auto-bridge…). Nada foi mudado: resolva e confira de novo.

**2 · Desfazer:**

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd $modelo
powershell -NoProfile -ExecutionPolicy Bypass -File .\uninstall.ps1 -Projeto $projeto
#pronto
```

- **O que esperar:** as mesmas etapas com `feito` ou `já estava` e a última linha `DESINSTALAÇÃO PRONTA`. O commit
  `auto-bridge: método retirado do projeto` fica no branch em que a pasta está, sem envio; o git guarda todo o
  histórico (bilhetes, andamento e Métricas).
- **`⚠️ (f) … falta reiniciar` e a última linha `FALTA REINICIAR: reinicie o Claude Desktop e rode o mesmo comando de
  novo`:** só falta apagar o que a ponte desta cópia prende (o `python.exe`, lição L-12), e ela ainda está aberta no
  Claude Desktop. Não é erro: reinicie o Claude Desktop pela bandeja e rode o mesmo comando de novo; a segunda rodada
  só termina o que falta. Numa pasta já limpa, ele diz que não há nada a fazer.
- **`❌ (f) …` e `FALTA RESOLVER: 1`:** outro programa prende um arquivo da pasta `auto-bridge`, e a linha diz qual, com o
  pid. Feche-o (um terminal, editor ou explorador aberto na pasta) e rode o mesmo comando de novo; se a linha também
  citar a ponte desta cópia, reinicie o Claude Desktop antes.
- **`⚠️ a retirada vale só no …: outros branches locais ainda têm a auto-bridge: …`:** a retirada muda só o branch em
  que a pasta está. Junte ao branch principal o que falta nos branches da lista e rode o `uninstall.ps1` no principal:
  um branch juntado depois da retirada traz a auto-bridge de volta.
- **`fica __pycache__/: o projeto tem a pasta …`, na etapa (d):** o projeto tem código Python fora da auto-bridge, e a
  linha fica no `.gitignore` para o cache do Python não entrar no git. Nada a fazer.
- **`⚠️ (c) … a ponte … registrada é a de outra pasta (…), não a desta cópia`:** a ponte com esse nome no Claude
  Desktop é de outra cópia do projeto, noutra pasta, e ficou como está. Nada a fazer aqui; se aquela cópia também deve
  sair, rode o `uninstall.ps1` com o `-Projeto` da outra pasta.

**3 · O que é seu:** no Project do projeto, no Claude Desktop, devolva as Instruções que ele tinha antes (o `soul.md`
colado na instalação sai). Para conferir, procure pelo prefixo da ponte (o das ferramentas, como `ponte_lj_`; a saída
diz qual); se aparecer, o texto do auto-bridge ainda está lá: apague-o e deixe o que for seu. Reinicie o Claude
Desktop pela bandeja só se a saída pedir: ela pede enquanto a ponte desta cópia está aberta; sem ela, diz que não
precisa reiniciar.

## A ponte não responde depois de atualizar

- **Quem faz:** o reinício, **só pessoa**; o doctor e o `uv sync`, pessoa ou Claude Code. **Onde:** a bandeja e o
  PowerShell, na pasta da cópia.

O `update.ps1` troca o código da ponte na cópia, mas o Claude Desktop só carrega a ponte nova quando abre de novo.

**1 · Reinício:** confira que nenhuma Sprint está rodando, em nenhum projeto (a saída do `update.ps1` avisa se havia Sprint
noutra ponte), saia do Claude Desktop pelo ícone perto do relógio (fechar a janela não basta) e abra de novo.

**2 · Doctor da cópia:**

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd (Join-Path $projeto 'auto-bridge')
powershell -NoProfile -ExecutionPolicy Bypass -File .\doctor.ps1
#pronto
```

- **O que esperar:** nenhum ❌, com a linha que diz que a ponte respondeu e quantas ferramentas ela tem; depois, peça
  ao chat o andamento (`<prefixo>andamento`).
- **`❌` no `tools-bridge\.venv` ou no Python da cópia:** rode, na mesma pasta, `uv sync --project tools-bridge --locked`
  e o doctor de novo. Se o `uv sync` falhar com `os error 32` (arquivo em uso), a ponte de antes ainda prende o
  `python.exe` da cópia: reinicie o Claude Desktop pela bandeja e rode de novo.
- **`❌ bridge.yaml …`:** o `update.ps1` muda só a linha `versao_metodo`; compare com a cópia de segurança em
  `x_backup\update\<data>\arquivos\bridge.yaml` da cópia e desfaça o que não for seu.
- **Ainda sem resposta:** o branch de antes ficou intacto. Para voltar à versão de antes, `git -C $projeto switch
  <branch de antes>` e reinicie o Claude Desktop; o branch `auto-bridge-<versão>` fica, para tentar de novo depois
  (pessoa ou Claude Code).

## A atualização parou no meio

- **Quem faz:** pessoa ou Claude Code; o reinício, **só pessoa**. **Onde:** PowerShell (com `$projeto` do guia 02,
  passo 1) e a aba Upgrade.

O processo da aba Upgrade terminou antes do fim (o computador desligou, ou ele foi fechado). O que ficou depende de onde
ele estava: antes do commit da atualização, os arquivos podem estar pela metade; depois, a versão nova já está
instalada.

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
git -C $projeto branch --show-current
git -C $projeto log --oneline -3
git -C $projeto status --short
#pronto
```

- **O último commit é "auto-bridge: método atualizado da … para a …":** a versão nova está instalada. Na aba Upgrade,
  clique em **Continuar de onde parou** (refaz só o reinício), ou reinicie o Claude Desktop pela bandeja.
- **Não é, e o branch é `auto-bridge-<versão>`:** a troca ficou pela metade. Volte ao que era: `git -C $projeto
  restore --staged --worktree auto-bridge` (os arquivos que já existiam), `git -C $projeto switch <o branch de antes>`
  e `git -C $projeto branch -D auto-bridge-<versão>`. Arquivos novos da troca aparecem no `git status` com `??`
  dentro de `auto-bridge\`: compare com a cópia de segurança em `auto-bridge\x_backup\update\<data>\` e apague só
  esses. Depois, rode `uv sync --project tools-bridge --locked` na pasta da cópia e clique em **Tentar de novo**.
- **Não é, e o branch é o de antes, sem mudança:** nada foi mudado. Clique em **Tentar de novo**.
- **O que fica gravado:** o andamento da lista em `auto-bridge\x_backup\observa\atualizacao\andamento.json` e as
  saídas do `update.ps1` e do `start.ps1` na mesma pasta (fora do git).

## A ponte está lenta

- **Quem faz:** o medir, pessoa ou Claude Code; o ajustar e o desfazer, **só pessoa** (pedem administrador). **Onde:**
  a aba Ciclo do observa, ou o PowerShell, na pasta da cópia (ou do modelo).

**Pelo observa (o mais fácil):** aba **Ciclo**, cartão **Este computador**. **Medir de novo** roda a medida curta;
com a ponte lenta, **Ajustar** abre a janela de administrador do Windows (recusou: nada muda) e, depois, mede de novo e
mostra o antes e o depois, com quantos programas ajustou e as falhas; **Desfazer** volta tudo. Os botões só aparecem no
computador onde o observa roda e esperam a Sprint que estiver rodando terminar. Se continuar lenta, a tela confere e
explica o que mais pode frear (a tomada, o plano de energia, o processador ocupado, o disco; o antivírus aparece como
"não conferido"), só lendo. Sem o observa, o caminho é o PowerShell, abaixo.

**1 · Medir** (só lê; perto de meio minuto, ou um minuto no computador lento):

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd (Join-Path $projeto 'auto-bridge')
powershell -NoProfile -ExecutionPolicy Bypass -File .\desempenho.ps1 medir
#pronto
```

- **O que esperar:** uma tabela com o mesmo trabalho direto, pela ponte e pelo explorer, e a razão pela ponte sobre
  direto. Perto de 1: a ponte não está lenta aqui, e o ajuste não muda nada. De 1,5 para cima: siga para o 2.

**2 · Ajustar**, num PowerShell aberto como administrador (clique direito, "Executar como administrador"):

🟢 **Terminal (PowerShell) · copie e cole:**
```powershell
cd (Join-Path $projeto 'auto-bridge')
powershell -NoProfile -ExecutionPolicy Bypass -File .\desempenho.ps1 ajustar
#pronto
```

- **O que faz:** mostra a lista dos programas que a ponte usa (Python, Node, Git, uv, PowerShell, cmd, o Claude Code
  e os ambientes das cópias registradas) e tira cada um do freio (`powercfg /powerthrottling disable`). Vale para o
  que abrir depois; não reinicia nada. Sem administrador, diz como abrir e não muda nada.
- **Depois:** meça de novo (passo 1). Ambiente Python novo (projeto novo, `uv` que recriou o `.venv`) pede rodar o
  ajustar outra vez.
- **Desfazer:** o mesmo comando com `desfazer`, como administrador. Ele usa a lista que o ajustar guardou em
  `%LOCALAPPDATA%\auto-bridge\desempenho-ajustados.txt` (fora do git, uma por computador).

## Não verificado

- **Rodado:** a remoção do registro com `registrar.py --remover` e a ordem registro → reinício → pasta (num ensaio com
  dois projetos, lição L-12); o PAROU e a retomada da primeira tarefa sem `[x]` (lição L-11); a recusa da ponte com uma execução
  rodando e a recusa de nome do modelo pelo iniciar (testes da ponte e do iniciar).
- **Rodado em pasta temporária:** o `uninstall.ps1` instalando e desfazendo num projeto vazio e num com código, quadro
  e regras próprias, comparado byte a byte com o de antes; as recusas, o `-SoConferir`, a cópia de segurança que falha e
  o `python.exe` preso, simulado (testes do install).
- **Rodado com um powercfg de mentira:** o ajustar e o desfazer do bloco "A ponte está lenta" (testes do install);
  o medir rodou de verdade num computador onde a ponte não é lenta (razão perto de 1).
- **Não rodado de ponta a ponta:** o bloco "Trocar o servidor ou o prefixo", só conferido no parser do PowerShell 5.1;
  o `uninstall.ps1` num projeto real com o Claude Desktop aberto (o `python.exe` preso de verdade). O arquivo com o
  histórico do método para o Product Owner ainda não tem comando próprio: o histórico fica no git do projeto.
