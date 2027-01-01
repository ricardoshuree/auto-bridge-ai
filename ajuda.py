"""
ajuda.py — guia rápido dos arquivos do auto-bridge que se lançam pelo terminal.

Só mostra texto: não lança, não instala e não altera nada. Só usa a biblioteca padrão, então
funciona antes do install.ps1 criar o ambiente (basta ter um Python).

Uso, na raiz do auto-bridge (no modelo ou na subpasta auto-bridge do projeto):
    python ajuda.py                 # lista todos os arquivos
    python ajuda.py <apelido>       # detalha um arquivo (ex.: python ajuda.py observa)

Apelidos: install, doctor, iniciar, registrar, start, observa, acompanhar, placar, molde, cruzada,
atalhos, diagnostico, servidor, executor. O nome do arquivo também serve (ex.: install.ps1).

Saída 0 quando mostrou a lista ou o detalhe; 1 quando o apelido não existe ou é ambíguo.

Arquivo novo que se lança pelo terminal ganha uma entrada em SCRIPTS; o .py ou .ps1 que não se lança
entra em NAO_SE_LANCA, com o motivo (tests\ajuda\test_ajuda.py confere os dois). Script de tools-bridge\
que não vem em toda cópia do auto-bridge traz a própria entrada, na constante ENTRADA_AJUDA (um literal
com apelido, grupo, resumo e detalhe), lida sem importar o script: onde ele não existe, a ajuda não o cita.
"""

from __future__ import annotations

import ast
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent

# -- Cores (só num terminal; saída redirecionada sai sem códigos de cor) -------


def _terminal_com_cor() -> bool:
    if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
        return False
    if sys.platform == "win32":
        try:
            import ctypes

            k = ctypes.windll.kernel32
            return bool(k.SetConsoleMode(k.GetStdHandle(-11), 7))
        except (AttributeError, OSError):
            return False
    return True


_COR = False  # ligado no main, depois de conferir o terminal

VERDE = "\x1b[38;5;82m"
VERMELHO = "\x1b[31m"
AMARELO = "\x1b[33m"
AMBAR = "\x1b[38;5;214m"
CIANO = "\x1b[36m"
LARANJA = "\x1b[38;5;208m"
NEGRITO = "\x1b[1m"
FRACO = "\x1b[2m"
_FIM = "\x1b[0m"


def _c(texto: str, cor: str) -> str:
    return f"{cor}{texto}{_FIM}" if _COR else texto


# -- Começo dos comandos --------------------------------------------------------

_PS = "powershell -NoProfile -ExecutionPolicy Bypass -File "
_PY = r"& .\tools-bridge\.venv\Scripts\python.exe "
_UV = "uv run --project tools-bridge python "

# -- Os arquivos ----------------------------------------------------------------
#
# Cada detalhe é uma lista de (título, linhas). Linha que começa com "$ " é comando (sai em verde,
# sem o "$ "); as outras são texto.

PREPARAR = "Preparar"
ACOMPANHAR = "Acompanhar"
CONFERIR = "Conferir"
INTERNO = "Interno · a ponte ou o doctor chamam; não precisa lançar à mão"

SCRIPTS = [
    {
        "apelido": "install",
        "arquivo": "install.ps1",
        "grupo": PREPARAR,
        "resumo": "Prepara a máquina (e, com -Projeto, instala o método num projeto)",
        "detalhe": [
            ("PARA QUE SERVE", [
                "Confere cada peça que o método usa e instala só a que faltar: Git, Node,",
                "Backlog.md, uv, Python 3.11+, o ambiente tools-bridge\\.venv e o Claude Code.",
                "O Claude Desktop é só conferido; se faltar, mostra o link.",
            ]),
            ("COMO LANÇAR", [
                "Só conferir, sem instalar nada:",
                "$ " + _PS + r".\install.ps1 -SoConferir",
                "Conferir e instalar o que falta:",
                "$ " + _PS + r".\install.ps1",
                "Instalar num projeto, com um comando só (o caminho curto: o prompt do",
                "docs\\instalacao\\guia-ilustrado.html monta este comando com você):",
                "$ " + _PS + r".\install.ps1 -Projeto 'C:\pasta\do-projeto' -Nome 'Meu Projeto'"
                " -Servidor 'ponte-mp' -Prefixo 'ponte_mp_' -Regra 'regra 1|regra 2'",
                "Num projeto que já tem código (roteiro B, depois do sim no chat):",
                "$ " + _PS + r".\install.ps1 -Projeto 'C:\pasta\do-projeto' -Nome 'Meu Projeto'"
                " -Servidor 'ponte-mp' -Prefixo 'ponte_mp_' -Regra 'regra 1' -ComCodigo -Testes 'npm test'",
            ]),
            ("COM -PROJETO", [
                "Depois das peças da máquina: git init (se faltar), iniciar.py, porta do observa",
                "(a primeira livre a partir da 8702), uv sync da cópia, registrar.py, doctor da",
                "cópia e o commit só do que gravou. Pasta com código: sem -ComCodigo, recusa sem",
                "gravar nada; com -ComCodigo, instala no branch em que está (sem trocar), avisa o",
                "trabalho por guardar (fica fora do commit) e para antes de gravar se o CLAUDE.md",
                "ou o .gitignore têm mudança por guardar ou há merge, rebase ou cherry-pick pela",
                "metade. Pasta com mais de 20.000 itens sem código achado: recusa sem -ComCodigo.",
                "Rodar de novo não refaz o que está pronto. Grava o resultado em",
                "<projeto>\\auto-bridge\\bridge-notes\\instalacao.json (fora do git); a última linha é",
                "INSTALAÇÃO PRONTA ou FALTA RESOLVER: N. -Testes '<comando>' é opcional.",
            ]),
            ("QUANDO USAR", ["Uma vez por máquina. Pode repetir: o que já existe fica como está."]),
            ("ATENÇÃO", [
                "Nunca atualiza, reinstala nem reinicia. O winget pode pedir aceite ou permissão",
                "de administrador: quem decide é você.",
            ]),
            ("SAÍDA", ["0 sem nenhum ❌; 1 com algum ❌ (cada um traz embaixo o que fazer)."]),
            ("GUIA", ["docs\\instalacao\\guia-ilustrado.html (o prompt) e docs\\01-instalar-maquina-nova.md"]),
        ],
    },
    {
        "apelido": "iniciar",
        "arquivo": "tools-bridge/iniciar/iniciar.py",
        "grupo": PREPARAR,
        "resumo": "Leva o método para um projeto: cria a subpasta auto-bridge\\ configurada",
        "detalhe": [
            ("PARA QUE SERVE", [
                "Copia o modelo para <projeto>\\auto-bridge\\ e gera o bridge.yaml, o soul.md, o",
                "CLAUDE.md, o ponte.md e o andamento.md do projeto. No fim, lista os próximos",
                "passos com os comandos completos.",
            ]),
            ("COMO LANÇAR", [
                "Na raiz do modelo; o que faltar é perguntado no terminal:",
                "$ " + _PY + r".\tools-bridge\iniciar\iniciar.py",
                "Com os valores no comando (troque os exemplos pelos do seu projeto):",
                "$ " + _PY + r".\tools-bridge\iniciar\iniciar.py --destino C:\pasta\do-projeto"
                " --nome \"Meu Projeto\" --servidor ponte-mp --prefixo ponte_mp_",
                "Na cópia, depois de editar o bridge.yaml (ou de trocar os templates\\): gera de",
                "novo o soul.md e o CLAUDE.md de bridge-notes\\; o escrito à mão no bloco do projeto fica:",
                "$ " + _PY + r".\tools-bridge\iniciar\iniciar.py --regerar",
            ]),
            ("OPÇÕES", [
                "--destino        pasta do projeto (precisa existir)",
                "--nome           nome do projeto",
                "--servidor       nome da ponte no Claude Desktop; um por projeto",
                "--prefixo        começo do nome das tools da ponte; um por projeto",
                "--kanban         nome do quadro (opcional)",
                "--testes         comando de testes do projeto (opcional)",
                "--regra          regra do domínio; pode repetir (opcional)",
                "--sem-quadro     não cria nem pergunta o quadro do auto-bridge (não vai junto",
                "                 com --kanban). O quadro do Backlog.md que o projeto já tem na",
                "                 raiz é achado e usado onde está, com ou sem esta opção",
                "--porta-observa  porta do observa do projeto, ou auto (a primeira livre a partir",
                "                 da 8702 que nenhum outro projeto registrado usa)",
                "--pelo-install   a lista final só com o que é do Product Owner (o install.ps1 faz o resto)",
                "--sem-perguntas  não pergunta: campo obrigatório faltando vira erro",
            ]),
            ("ATENÇÃO", [
                "Recusa, sem gravar nada, se <projeto>\\auto-bridge\\ já existir. Não registra a",
                "ponte e não faz commit: são passos da lista final. O CLAUDE.md e o .gitignore",
                "que já existem só ganham as linhas que faltam, com o fim de linha deles.",
            ]),
            ("GUIA", ["docs\\02-primeiro-projeto.md e docs\\04-atualizar-o-metodo.md (--regerar)"]),
        ],
    },
    {
        "apelido": "registrar",
        "arquivo": "tools-bridge/ponte/registrar.py",
        "grupo": PREPARAR,
        "resumo": "Liga a ponte deste projeto ao Claude Desktop (ou tira, com --remover)",
        "detalhe": [
            ("PARA QUE SERVE", [
                "Grava a ponte, com o nome do bridge.yaml, na configuração do Claude Desktop. As",
                "outras pontes ficam como estão. Faz backup da configuração antes de mudar.",
            ]),
            ("COMO LANÇAR", [
                "Ligar:",
                "$ " + _PY + r".\tools-bridge\ponte\registrar.py",
                "Tirar:",
                "$ " + _PY + r".\tools-bridge\ponte\registrar.py --remover",
                "Listar os outros auto-bridges registrados (só lê; usado pelo install.ps1):",
                "$ " + _PY + r".\tools-bridge\ponte\registrar.py --outros",
            ]),
            ("DEPOIS", [
                "Reinicie o Claude Desktop pela bandeja (Sair, e abra de novo). Antes, confira se",
                "nenhuma ponte tem Sprint rodando: o reinício derruba a execução.",
                "Para tirar o método de um projeto inteiro, use o uninstall.ps1 (python ajuda.py",
                "uninstall): ele faz o --remover, as linhas e a pasta, com cópia de segurança.",
            ]),
            ("SAÍDA", [
                "0 feito ou nada a mudar; 1 recusado (com o motivo); 2 opção desconhecida: as",
                "opções são --remover e --outros, e qualquer outra, até --help, é recusada sem",
                "gravar nada.",
            ]),
            ("GUIA", ["docs\\02-primeiro-projeto.md (ligar) e docs\\05-problemas-comuns.md (tirar)"]),
        ],
    },
    {
        "apelido": "uninstall",
        "arquivo": "uninstall.ps1",
        "grupo": PREPARAR,
        "resumo": "Tira o método de um projeto, com cópia de segurança (o contrário do install -Projeto)",
        "detalhe": [
            ("PARA QUE SERVE", [
                "Desfaz o que a instalação fez: o registro da ponte, a pasta auto-bridge e as linhas",
                "que ela pôs no fim do CLAUDE.md e do .gitignore. O código, o quadro que já era do",
                "projeto, o que o método gerou em docs\\, os branches e o GitHub ficam como estão.",
            ]),
            ("COMO LANÇAR", [
                "Na pasta do modelo (nunca na cópia que está dentro do projeto). Só conferir:",
                "$ " + _PS + r".\uninstall.ps1 -Projeto 'C:\pasta\do-projeto' -SoConferir",
                "Desfazer:",
                "$ " + _PS + r".\uninstall.ps1 -Projeto 'C:\pasta\do-projeto'",
            ]),
            ("O QUE FAZ", [
                "(a) cópia de segurança em x_backup\\uninstall\\<projeto>.<data>\\ do modelo, conferida;",
                "(b) para o observa da cópia; (c) tira o registro da ponte; (d) tira as linhas da",
                "instalação do CLAUDE.md e do .gitignore; (e) git rm e um commit só disso, sem envio;",
                "(f) apaga o que sobrou. Recusa, sem mudar nada, com Sprint rodando, merge pela metade",
                "ou mudança por guardar no CLAUDE.md, no .gitignore ou na auto-bridge.",
            ]),
            ("ATENÇÃO", [
                "A ponte aberta prende o python.exe da cópia: se só falta isso, a última linha é",
                "FALTA REINICIAR (reinicie o Claude Desktop pela bandeja e rode o mesmo comando",
                "de novo). No fim, devolva as Instruções do Project e procure nelas o prefixo da",
                "ponte: se aparecer, o texto do auto-bridge ainda está lá.",
            ]),
            ("SAÍDA", ["0 com DESINSTALAÇÃO PRONTA (ou nada a fazer, ou só conferido); 1 com FALTA REINICIAR ou FALTA RESOLVER: N."]),
            ("GUIA", ["docs\\05-problemas-comuns.md (Tirar um projeto do método)"]),
        ],
    },
    {
        "apelido": "update",
        "arquivo": "update.ps1",
        "grupo": PREPARAR,
        "resumo": "Atualiza o método de um projeto para a versão mais nova, num branch à parte",
        "detalhe": [
            ("PARA QUE SERVE", [
                "Lê o projeto, diz se há versão mais nova (a maior entre a da pasta do modelo e a",
                "do GitHub) e, com o seu sim, troca a base do método num branch novo, com cópia de",
                "segurança e um commit, sem envio. O que é do projeto nunca é sobrescrito.",
            ]),
            ("COMO LANÇAR", [
                "Na pasta do modelo: sem -Projeto, lista os projetos registrados e você escolhe:",
                "$ " + _PS + r".\update.ps1",
                "Um projeto, só conferindo (nada muda):",
                "$ " + _PS + r".\update.ps1 -Projeto 'C:\pasta\do-projeto' -SoConferir",
                "Um projeto, com o sim já dado no chat (não pergunta):",
                "$ " + _PS + r".\update.ps1 -Projeto 'C:\pasta\do-projeto' -Sim",
                "Dentro da cópia (auto-bridge do projeto), ele chama o do modelo para este projeto.",
            ]),
            ("O QUE FAZ", [
                "Branch auto-bridge-<versão com hífens> a partir do atual; cópia de segurança em",
                "x_backup\\update\\ da cópia; troca da base; iniciar.py --regerar; a linha versao_metodo;",
                "uv sync; doctor da cópia; um commit só da auto-bridge (os registros de bridge-notes",
                "por guardar ficam fora). Falhou um passo: volta ao branch e aos arquivos de antes.",
            ]),
            ("ATENÇÃO", [
                "Recusa, sem mudar nada, com Sprint rodando, fora do git ou de um branch, merge pela",
                "metade, mudança por guardar na base da cópia ou branch novo que já existe. A ponte",
                "nova só vale depois do reinício do Claude Desktop. Campos novos chegam desligados.",
            ]),
            ("SAÍDA", ["0 com ATUALIZAÇÃO PRONTA, NADA A ATUALIZAR ou SÓ CONFERI; 1 com NÃO ATUALIZEI ou FALTA RESOLVER: N."]),
            ("GUIA", ["docs\\04-atualizar-o-metodo.md"]),
        ],
    },
    {
        "apelido": "start",
        "arquivo": "start.ps1",
        "grupo": ACOMPANHAR,
        "resumo": "Sobe o observa em segundo plano e abre a página Ao vivo no navegador",
        "detalhe": [
            ("PARA QUE SERVE", [
                "Sobe o observa sem janela (fica no ar com o terminal fechado) e abre a página",
                "Ao vivo. A ponte já chama o start sozinha na entrega do bilhete: lance à mão para",
                "ver a página fora de uma Sprint, parar o observa ou ligar a rede.",
            ]),
            ("COMO LANÇAR", [
                "Subir e abrir a página (se já está no ar, não sobe outro):",
                "$ " + _PS + r".\start.ps1",
                "Ver se está no ar, parar, subir de novo ou ler o log:",
                "$ " + _PS + r".\start.ps1 status",
                "$ " + _PS + r".\start.ps1 stop",
                "$ " + _PS + r".\start.ps1 restart",
                "$ " + _PS + r".\start.ps1 logs -n 80",
                "Para ver de outro aparelho da mesma rede (celular, outro computador): marque",
                "\"Permitir abrir pela rede\" na aba Configurações e salve (ele reinicia sozinho); só nesta subida:",
                "$ " + _PS + r".\start.ps1 restart --rede",
                "Subir sem abrir o navegador:",
                "$ " + _PS + r".\start.ps1 start --sem-navegador",
            ]),
            ("PORTA", [
                "execucao.porta_observa do bridge.yaml (null ou ausente: 8701). Porta com outro",
                "programa ou com o observa de outro projeto: erro com o programa que ocupa a porta,",
                "e nada é encerrado.",
            ]),
            ("ATENÇÃO", [
                "Com a rede ligada, o start diz o endereço e se está acessível pela rede; com a porta fechada, no start",
                "ou restart à mão, pede a liberação do firewall numa janela de administrador do Windows.",
                "Se a página já está aberta, não abre outra: a aba se destaca sozinha.",
            ]),
            ("SAÍDA", ["0 feito; 1 recusado ou falhou (com o motivo); 2 opção desconhecida."]),
            ("GUIA", ["docs\\03-dia-a-dia.md, passo 3"]),
        ],
    },
    {
        "apelido": "observa",
        "arquivo": "tools-bridge/observa/observa.py",
        "grupo": ACOMPANHAR,
        "resumo": "Página no navegador: abas Ao vivo, Ciclo, Trilha, Métricas, Backlog e Configurações (só esta grava: o aviso de custo e a parada automática do bridge.yaml, neste computador); na Ao vivo, o custo correndo e o botão Parar",
        "detalhe": [
            ("PARA QUE SERVE", [
                "Mostra a Sprint ao vivo, em que ponto está o ciclo, as execuções com as durações",
                "medidas e as Métricas de cada Sprint. O jeito de todo dia é o start.ps1",
                "(python ajuda.py start), que sobe o observa sem janela.",
                "Na aba Ao vivo, o painel da Sprint mostra o custo correndo (o aviso muda a cor;",
                "só para sozinho com a parada automática ligada, no fim da tarefa) e o botão",
                "Parar, só neste computador: no fim da tarefa atual (recomendado) ou agora.",
                "Na aba Backlog, o quadro do projeto (só leitura): colunas, busca e, por Item,",
                "o bilhete, o custo medido e os testes da última Sprint que o cita.",
                "Na aba Configurações, muda o aviso de custo por Sprint e a parada automática",
                "(desligada ou ligada, com o limite) no bridge.yaml (backup em",
                "x_backup\\observa\\). Só salva quem abre a página neste computador;",
                "vale a partir da próxima entrega; o commit do bridge.yaml entra na Sprint seguinte.",
                "No fim da aba Configurações, Conferir instalação: o doctor.ps1 por um botão",
                "(POST /api/doctor), só ao clicar e só neste computador; só lê, sem modelo.",
            ]),
            ("COMO LANÇAR", [
                "Num PowerShell só para ele (fica no ar até Ctrl+C):",
                "$ " + _UV + r"tools-bridge\observa\observa.py",
                "Escolhendo a porta:",
                "$ " + _UV + r"tools-bridge\observa\observa.py --porta 8702",
                "Aceitando a rede local:",
                "$ " + _UV + r"tools-bridge\observa\observa.py --rede",
                "Com o bridge.yaml de outra pasta:",
                "$ " + _UV + r"tools-bridge\observa\observa.py --bridge-yaml <arquivo>",
                "Abra no navegador o endereço que ele mostrar (http://127.0.0.1:<porta>/).",
            ]),
            ("PORTA", [
                "Sem --porta, usa execucao.porta_observa do bridge.yaml. Se a porta estiver",
                "ocupada, diz qual programa a usa e não tenta outra.",
            ]),
            ("GUIA", ["docs\\03-dia-a-dia.md, passo 3"]),
        ],
    },
    {
        "apelido": "acompanhar",
        "arquivo": "tools-bridge/ponte/acompanhar.ps1",
        "grupo": ACOMPANHAR,
        "resumo": "Mostra ao vivo, no PowerShell, o que o Claude Code está fazendo (opção)",
        "detalhe": [
            ("PARA QUE SERVE", [
                "Mostra cada passo da execução assim que acontece. A tela padrão agora é a página",
                "Ao vivo (python ajuda.py start); esta janela é opção: a ponte só a abre com",
                "janela=true na entrega. Lance à mão para ver no PowerShell ou rever uma execução.",
            ]),
            ("COMO LANÇAR", [
                "A execução mais recente:",
                "$ " + _PS + r".\tools-bridge\ponte\acompanhar.ps1",
                "Uma execução específica (o id é o nome da pasta em bridge-notes\\execucoes\\):",
                "$ " + _PS + r".\tools-bridge\ponte\acompanhar.ps1 -Id <id>",
            ]),
            ("ATENÇÃO", ["Fechar a janela não para a Sprint: a execução segue sozinha."]),
        ],
    },
    {
        "apelido": "doctor",
        "arquivo": "doctor.ps1",
        "grupo": CONFERIR,
        "resumo": "Diagnóstico da máquina e do projeto, com a solução de cada problema",
        "detalhe": [
            ("PARA QUE SERVE", [
                "Confere os programas, o ambiente Python, o bridge.yaml, as instruções do projeto,",
                "o registro no Claude Desktop, as portas e as checagens dos bilhetes. Só lê.",
            ]),
            ("COMO LANÇAR", ["$ " + _PS + r".\doctor.ps1"]),
            ("QUANDO USAR", [
                "Depois do install.ps1, depois de ligar um projeto e sempre que algo não funcionar.",
            ]),
            ("COMO LER", [
                "✅ certo · ⚠️ aviso · ❌ precisa resolver. A linha com → diz o que fazer.",
                "Saída 0 sem nenhum ❌; 1 com algum ❌.",
            ]),
            ("GUIA", ["docs\\01-instalar-maquina-nova.md e docs\\05-problemas-comuns.md"]),
        ],
    },
    {
        "apelido": "desempenho",
        "arquivo": "desempenho.ps1",
        "grupo": CONFERIR,
        "resumo": "Mede a velocidade do que a ponte inicia e tira do freio de energia os programas dela",
        "detalhe": [
            ("PARA QUE SERVE", [
                "Em alguns computadores, o Windows põe no modo de eficiência o que nasce pela ponte, e a",
                "Sprint fica várias vezes mais lenta. O medir compara o mesmo trabalho pela ponte e direto;",
                "o ajustar tira do freio, de uma vez, os programas que a ponte usa; o desfazer volta.",
            ]),
            ("COMO LANÇAR", [
                "Medir (só lê; leva perto de meio minuto, ou um minuto no computador lento):",
                "$ " + _PS + r".\desempenho.ps1 medir",
                "Ajustar e desfazer, num PowerShell de administrador (sem ele, nada muda):",
                "$ " + _PS + r".\desempenho.ps1 ajustar",
                "$ " + _PS + r".\desempenho.ps1 desfazer",
            ]),
            ("QUANDO USAR", [
                "Quando o doctor ou um aviso da Sprint disser que a ponte está lenta (razão de 1,5 ou mais).",
                "Ambiente Python novo pede rodar o ajustar de novo.",
            ]),
            ("SAÍDA", ["0 feito; 1 recusado ou falhou; 2 opção desconhecida."]),
            ("GUIA", ["docs\\05-problemas-comuns.md, A ponte está lenta"]),
        ],
    },
    {
        "apelido": "molde",
        "arquivo": "tools-bridge/checagens/molde.py",
        "grupo": CONFERIR,
        "resumo": "Confere se o último bilhete do chat segue o molde",
        "detalhe": [
            ("PARA QUE SERVE", [
                "Confere o cabeçalho, as seções na ordem, os itens numerados e a linha",
                "FIM DO BILHETE. Só lê. A ponte já roda esta checagem na entrega.",
            ]),
            ("COMO LANÇAR", [
                "O último bilhete do ponte.md:",
                "$ " + _UV + r"tools-bridge\checagens\molde.py",
                "Um bilhete em outro arquivo:",
                "$ " + _UV + r"tools-bridge\checagens\molde.py --arquivo <bilhete.md>",
            ]),
            ("SAÍDA", ["0 sem achados; 1 com achados; 2 se não deu para ler."]),
        ],
    },
    {
        "apelido": "cruzada",
        "arquivo": "tools-bridge/checagens/cruzada.py",
        "grupo": CONFERIR,
        "resumo": "Cruza o bilhete com o plano (DET) e com o bilhete de volta",
        "detalhe": [
            ("PARA QUE SERVE", [
                "Confere se cada item está na tabela de checagem, se cada requisito existe no DET",
                "e se o bilhete de volta traz o status de todos os itens. Só lê.",
            ]),
            ("COMO LANÇAR", ["$ " + _UV + r"tools-bridge\checagens\cruzada.py"]),
            ("OPÇÕES", [
                "--arquivo   outro ponte.md ou bilhete",
                "--raiz      raiz do projeto, de onde o DET é lido",
            ]),
            ("SAÍDA", ["0 sem achados; 1 com achados; 2 se não deu para ler."]),
        ],
    },
    {
        "apelido": "atalhos",
        "arquivo": "tools-bridge/checagens/atalhos.py",
        "grupo": CONFERIR,
        "resumo": "Lista os atalhos declarados no código (a dívida assumida)",
        "detalhe": [
            ("PARA QUE SERVE", [
                "Procura os comentários \"shortcut: <motivo> · <cartão>\" nos arquivos versionados",
                "e mostra o arquivo e a linha de cada um. Só lê.",
            ]),
            ("COMO LANÇAR", ["$ " + _UV + r"tools-bridge\checagens\atalhos.py"]),
            ("OPÇÕES", ["--raiz      outra pasta de projeto"]),
            ("SAÍDA", ["0 com todos no formato (ou nenhum); 1 com algum fora; 2 se não leu o git."]),
        ],
    },
    {
        "apelido": "placar",
        "arquivo": "tools-bridge/placar/placar.py",
        "grupo": INTERNO,
        "resumo": "Grava custo, tempo, itens e testes de uma execução",
        "detalhe": [
            ("PARA QUE SERVE", [
                "Grava bridge-notes\\placares\\<id>.json. A ponte já faz isso no fim de toda Sprint:",
                "lance à mão só para gravar as Métricas que faltaram.",
            ]),
            ("COMO LANÇAR", ["$ " + _UV + r"tools-bridge\placar\placar.py --execucao <id>"]),
            ("ATENÇÃO", [
                "Grava por cima das Métricas que existirem, e o teto de custo sai vazio.",
                "Sem --execucao, regrava o da última execução.",
                "Para só ver as Métricas, abra o observa.",
            ]),
        ],
    },
    {
        "apelido": "tester",
        "arquivo": "tools-bridge/tester/tester.py",
        "grupo": CONFERIR,
        "resumo": "Roda os testes numa cópia do projeto, sem gastar modelo",
        "detalhe": [
            ("PARA QUE SERVE", [
                "O tester: um programa que roda os testes numa cópia (git worktree), fora do projeto.",
                "Com tester: true no bridge.yaml, a ponte o sobe a cada Sprint e ele testa cada commit.",
                "À mão: testa um commit e mostra cada parte, o tempo e o veredicto.",
            ]),
            ("COMO LANÇAR", [
                "$ " + _UV + r"tools-bridge\tester\tester.py testar",
                "$ " + _UV + r"tools-bridge\tester\tester.py testar <commit> --partes-juntas 2",
                "$ " + _UV + r"tools-bridge\tester\tester.py --esperar",
            ]),
            ("OPÇÕES", [
                "testar [<commit>]   de fábrica, o HEAD; vale também com o tester desligado",
                "--partes-juntas N   quantas partes rodam ao mesmo tempo (de fábrica, o do bridge.yaml)",
                "--esperar           o veredicto do último commit de código da Sprint em curso",
            ]),
            ("SAÍDA", ["0 passou; 1 falhou; 2 ainda testando (--esperar); 3 não rodou ou sem veredicto."]),
        ],
    },
    {
        "apelido": "diagnostico",
        "arquivo": "tools-bridge/ponte/diagnostico.py",
        "grupo": INTERNO,
        "resumo": "A parte em Python do doctor.ps1",
        "detalhe": [
            ("PARA QUE SERVE", [
                "Confere o bridge.yaml, as instruções, o registro no Claude Desktop e as",
                "checagens. Só lê. O doctor.ps1 já o chama: prefira o doctor, que confere mais.",
            ]),
            ("COMO LANÇAR", ["$ " + _PY + r".\tools-bridge\ponte\diagnostico.py"]),
        ],
    },
    {
        "apelido": "servidor",
        "arquivo": "tools-bridge/ponte/servidor.py",
        "grupo": INTERNO,
        "resumo": "A ponte em si: o servidor MCP que o Claude Desktop abre",
        "detalhe": [
            ("PARA QUE SERVE", [
                "Oferece ao chat as tools de entregar, andamento, bilhete, responder, parar,",
                "placar e checar. O Claude Desktop o abre sozinho depois do registrar.py.",
            ]),
            ("COMO LANÇAR", [
                "Só para ver se sobe (fica esperando, sem mostrar nada; Ctrl+C para sair):",
                "$ " + _PY + r".\tools-bridge\ponte\servidor.py",
            ]),
        ],
    },
    {
        "apelido": "executor",
        "arquivo": "tools-bridge/ponte/executor.py",
        "grupo": INTERNO,
        "resumo": "Roda o Claude Code com o bilhete entregue",
        "detalhe": [
            ("PARA QUE SERVE", [
                "A ponte o inicia a cada entrega. Roda a Sprint em separado, registra os eventos e",
                "o custo correndo (custo.json) e grava as Métricas no fim.",
            ]),
            ("COMO LANÇAR", [
                "Não lance à mão: rodaria a Sprint de novo, fora do controle da ponte. Entregue o",
                "bilhete pelo chat.",
            ]),
        ],
    },
]

GRUPOS = [PREPARAR, ACOMPANHAR, CONFERIR, INTERNO]


def entradas_proprias(raiz: Path = RAIZ) -> list[dict]:
    """As entradas que os scripts de tools-bridge\\ sem lugar em SCRIPTS trazem em ENTRADA_AJUDA. Lidas
    com ast (o script não roda); entrada sem os campos, com grupo desconhecido ou que não é literal: fica de fora."""
    conhecidos = {s["arquivo"] for s in SCRIPTS}
    achadas = []
    for pasta, subpastas, arquivos in os.walk(raiz / "tools-bridge"):
        subpastas[:] = sorted(s for s in subpastas if s not in (".venv", "__pycache__", ".pytest_cache"))
        for nome in sorted(a for a in arquivos if a.endswith(".py")):
            caminho = Path(pasta) / nome
            rel = caminho.relative_to(raiz).as_posix()
            try:
                texto = caminho.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeDecodeError):
                continue
            if rel in conhecidos or "ENTRADA_AJUDA" not in texto:
                continue
            try:
                corpo = ast.parse(texto).body
            except SyntaxError:
                continue
            for no in corpo:
                if isinstance(no, ast.Assign) and any(isinstance(a, ast.Name) and a.id == "ENTRADA_AJUDA" for a in no.targets):
                    try:
                        e = ast.literal_eval(no.value)
                    except ValueError:
                        break
                    if isinstance(e, dict) and {"apelido", "grupo", "resumo", "detalhe"} <= e.keys() and e["grupo"] in GRUPOS:
                        achadas.append({**e, "arquivo": rel, "detalhe": [tuple(d) for d in e["detalhe"]]})
                    break
    return achadas


SCRIPTS += entradas_proprias()

# -- Telas ----------------------------------------------------------------------


# Os .py e .ps1 da raiz e de tools-bridge\ que não se lançam pelo terminal, com o motivo.
NAO_SE_LANCA = {
    "ajuda.py": "é esta ajuda (python ajuda.py)",
    "tools-bridge/observa/ajustes.py": "leitura e gravação do bridge.yaml da aba Configurações; o observa.py o importa",
    "tools-bridge/observa/ao_vivo.py": "só cálculo da aba Ao vivo; o observa.py o importa",
    "tools-bridge/observa/previsao.py": "só as contas da previsão por tarefa e do histórico das Sprints; o observa.py e o ao_vivo.py o importam",
    "tools-bridge/observa/firewall.py": "só a leitura e a liberação do firewall do bloco Acesso pela rede, pelo firewall.ps1; o observa.py o importa",
    "tools-bridge/observa/firewall.ps1": "o caminho único da liberação do firewall para o observa abrir nos outros aparelhos: o start.ps1, o observa e o uninstall.ps1 o chamam, com os números deles",
    "tools-bridge/observa/computador.py": "só o cartão Este computador da aba Ciclo (a medida, o Ajustar e a solução de problemas); o observa.py o importa",
    "tools-bridge/observa/atualizacao.py": "a versão publicada e o que a aba Upgrade mostra; o observa.py o importa",
    "tools-bridge/observa/claude_desktop.py": "fecha e abre o Claude Desktop para a aba Upgrade, só depois do clique; o atualizar.py o importa (à mão, só a lista do que fecharia: claude_desktop.py --lista)",
    "tools-bridge/observa/atualizar.py": "o processo que corre a lista da aba Upgrade; o observa o inicia a cada clique em Atualizar, fora dele e do grupo do Claude Desktop",
    "tools-bridge/observa/quadro.py": "só leitura do quadro do Backlog.md para a aba Backlog; o observa.py o importa",
    "tools-bridge/observa/terminal.py": "só cálculo da aba Terminal; o observa.py o importa",
    "tools-bridge/ponte/comum.py": "o que o iniciar.py e o diagnostico.py usam igual; os dois o importam",
    "tools-bridge/ponte/configuracao.py": "lê o bridge.yaml; a ponte, o observa e o doctor o importam",
    "tools-bridge/ponte/contador.py": "o contador do custo correndo (custo.json); o executor.py o abre a cada Sprint",
    "tools-bridge/ponte/eficiencia.py": "desliga o modo de eficiência do Windows 11 no executor, no tester e nos que eles iniciam; os dois o importam",
    "tools-bridge/ponte/velocidade.py": "a velocidade da ponte medida no começo de cada Sprint; o executor.py o importa (à mão, só a medida em JSON: velocidade.py)",
    "tools-bridge/ponte/grupo.py": "inicia a Sprint fora do grupo de processos do Claude Desktop; a ponte e o doctor o importam (o Python de base o roda só para ler a lista do grupo)",
    "tools-bridge/ponte/linha_fixa.py": "a regra única das duas palavras (Lote ou Sprint) na linha fixa do bilhete e no andamento; a ponte, as checagens e o observa o importam",
    "tools-bridge/revisor/revisor.py": "o revisor, outro Claude que só lê; o executor.py o chama no fim da Sprint, com revisor: true",
    "tools-bridge/ponte/fila.py": "a fila de bilhetes; o executor.py a chama no fim da Sprint, com fila: true e bilhetes em bridge-notes\\fila\\",
    "tools-bridge/ponte/ponte.py": "as ações da ponte; o servidor.py (MCP) o importa",
}


def _existe(script: dict) -> bool:
    return (RAIZ / script["arquivo"]).is_file()


def _caminho(script: dict) -> str:
    return script["arquivo"].replace("/", "\\")


def _titulo(texto: str, complemento: str = "") -> None:
    linha = _c("  " + "━" * 72, AMBAR)
    print()
    print(linha)
    print("  " + _c(texto, NEGRITO) + complemento)
    print(linha)


def listar() -> None:
    _titulo("auto-bridge", " · guia dos arquivos que se lançam pelo terminal")
    for grupo in GRUPOS:
        print()
        print("  " + _c(grupo.upper(), CIANO))
        for s in (x for x in SCRIPTS if x["grupo"] == grupo):
            print("    " + _c(f"{s['apelido']:<12}", VERDE) + _c(_caminho(s), LARANJA))
            print(" " * 16 + s["resumo"])
            if not _existe(s):
                print(" " * 16 + _c("AVISO arquivo não encontrado nesta pasta", VERMELHO))
    print()
    print("  Detalhes e comando completo:  " + _c("python ajuda.py <apelido>", VERDE))
    print("  Exemplo:                      " + _c("python ajuda.py observa", VERDE))
    print("  Lance os comandos na raiz do auto-bridge: " + str(RAIZ))
    print()


def detalhar(script: dict) -> None:
    _titulo(_caminho(script))
    print("  " + script["resumo"])
    if not _existe(script):
        print("  " + _c("AVISO arquivo não encontrado nesta pasta: " + str(RAIZ), VERMELHO))
    for titulo, linhas in script["detalhe"]:
        print()
        print("  " + _c(titulo, CIANO))
        for linha in linhas:
            if linha.startswith("$ "):
                print("      " + _c(linha[2:], VERDE))
            else:
                print("    " + linha)
    print()
    print("  " + _c("Lance na raiz do auto-bridge: " + str(RAIZ), FRACO))
    print("  " + _c("python ajuda.py", VERDE) + " mostra todos os arquivos")
    print()


def procurar(pedido: str) -> list[dict]:
    """O arquivo do apelido ou do nome; sem igual, os que contêm o texto pedido."""
    texto = pedido.strip().replace("\\", "/").split("/")[-1].lower()
    for fim in (".py", ".ps1"):
        texto = texto.removesuffix(fim)
    if not texto:
        return []
    iguais = [s for s in SCRIPTS if s["apelido"] == texto]
    return iguais or [s for s in SCRIPTS if texto in s["apelido"]]


def main(argv: list[str]) -> int:
    global _COR
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    _COR = _terminal_com_cor()
    if not argv or argv[0] in ("-h", "--help", "/?"):
        listar()
        return 0
    achados = procurar(argv[0])
    if len(achados) == 1:
        detalhar(achados[0])
        return 0
    print()
    if achados:
        print("  " + _c(f"'{argv[0]}' serve para mais de um arquivo:", AMARELO))
        for s in achados:
            print("    " + _c("python ajuda.py " + s["apelido"], VERDE))
    else:
        print("  " + _c(f"ERRO  não conheço '{argv[0]}'.", VERMELHO))
        print("  Apelidos: " + ", ".join(s["apelido"] for s in SCRIPTS))
    print()
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
