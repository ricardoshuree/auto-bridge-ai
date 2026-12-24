# Origem · telemetria nativa do Claude Code

| Campo | Valor |
|---|---|
| Versão | 0.1 |
| Data | 21/12/2026 |
| Documentação | https://code.claude.com/docs/en/agent-sdk/observability · https://code.claude.com/docs/en/monitoring-usage · https://code.claude.com/docs/en/worktrees |
| Versão fixada | links da documentação conforme lidos no benchmark de 20 e 21/12/2026 (documentação viva, sem versão) |

## O que é

O Agent SDK roda o CLI do Claude Code, que já emite métricas OpenTelemetry (custo, tokens, tempo, commits). O fluxo de
resposta do SDK também traz custo e uso direto na mensagem de resultado. Langfuse ou Grafana entram só como painel
opcional.

## O que adotamos

| Código | Elemento | Onde entra |
|---|---|---|
| O3, O4 | Custo, tokens, tempo e turnos medidos pela própria execução | Placar do lote (`tools-bridge\placar\`) |
| fonte (a) | Leitura do custo e do uso no retorno do SDK, sem instalar nada (recomendada; decisão do dono pendente) | Ponte |
| fonte (b) | `CLAUDE_CODE_ENABLE_TELEMETRY` e exportadores OTLP para um coletor local, se o placar em arquivo não bastar | Opcional |
| Escrita em paralelo | Worktrees nativos do Claude Code (`--worktree`, `isolation: worktree` em subagente) como base de pistas paralelas | Fora do plano atual (só referência) |

**Buraco que fecha:** observabilidade com número medido.

## O que recusamos, e por quê

| Recusado | Por quê |
|---|---|
| Painel externo (Langfuse, Grafana) agora | Não-objetivo do método: o placar em arquivo vem primeiro. |
| Tratar o valor do SDK como fatura | A ponte roda com o login do Claude Desktop, sem API key: o valor é custo equivalente (preço de tabela). |
