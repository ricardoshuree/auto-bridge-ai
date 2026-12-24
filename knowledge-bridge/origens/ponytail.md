# Origem · Ponytail

| Campo | Valor |
|---|---|
| Versão | 0.1 |
| Data | 21/12/2026 |
| Repositório | https://github.com/DietrichGebert/ponytail · licença MIT |
| Versão fixada | branch `main`, commit `c01848810e995f356b91dfcf5d1d24fa8c5dda67` (de 14/12/2026), consultado em 21/12/2026 |

## O que é

Um prompt (skill) para o agente escrever o mínimo de código que resolve, com níveis lite, full e ultra, e comandos de
revisão, auditoria, dívida e placar. Skills lidas no benchmark: `ponytail`, `ponytail-review`, `ponytail-audit`,
`ponytail-debt`.

## O que adotamos (copiado como texto, sem instalar)

| Código | Elemento | Onde entra |
|---|---|---|
| D1 | Escada antes de escrever: precisa existir? já existe no código? biblioteca padrão ou plataforma? dependência instalada? cabe numa linha? só então o mínimo. No nosso caso, o degrau "já existe" inclui repositórios de referência | Bilhete, por item |
| D2 | Mapa de pontos tocados: chamadores, testes, fixtures, configs, exports; o que pode quebrar para quem usa | Bilhete, por item |
| E4 | Lista "nunca se corta", na versão genérica do método; o projeto acrescenta a dele no `bridge.yaml` | Regras |
| D5 | Teste por risco: obrigatório em desvio, laço, parser, dinheiro, segurança; dispensado no trivial | Bilhete |
| X1 | Linha "não verificado" no fim de cada entrega | Bilhete de volta |
| X2 | `shortcut: <limite>, <quando rever>` em todo atalho deliberado | Código |
| X3 | Correção de bug: achar todos os chamadores, corrigir a causa raiz uma vez, manter validações | Execução |
| R1 | Formato de revisão: "o que esta mudança faz" em 2 ou 3 frases; Must fix, Should fix, Nice to have; cada achado com o que é, o problema, a correção e o que acontece se não corrigir; veredito; "não verificado"; caso concreto por achado; nada de "considere" | Revisão |
| R2 | Registro de dívida: os `shortcut:` viram cartões | Revisão e fechamento |
| F1 | Auditoria de excesso no fim da onda, com etiquetas `delete:`, `stdlib:`, `native:`, `reuse:`, `yagni:`, `shrink:` e busca do símbolo no repositório inteiro antes de cortar; o que sai vai para `z_quarentena/` | Fechar a onda |
| F2 | O método se mede (o Ponytail tem benchmark com e sem a skill) | Fechar a onda |
| E1 | Nível ultra ("isto precisa existir?") só na especificação; na execução, o bilhete aprovado manda | Entrada e especificar |
| O* | A ideia da band (custo, tokens, tempo, reuso, testes) e do board local | Observabilidade |

## O que recusamos, e por quê

| Recusado | Por quê |
|---|---|
| O plugin ligado sempre | Regra automática no Claude Code briga com o bilhete aprovado. Anti-objetivo do método. |
| A band em si | Não aparece em `claude -p`, em sessões na nuvem nem no chat do VS Code; a ponte roda sem janela pelo SDK, então a band não veria os lotes. |
| A taxa de reuso | Sem fonte confiável. No lugar, o degrau declarado da escada (D1). |
