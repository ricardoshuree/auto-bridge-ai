# Origem · OpenSpec

| Campo | Valor |
|---|---|
| Versão | 0.1 |
| Data | 21/12/2026 |
| Repositório | https://github.com/Fission-AI/OpenSpec · licença MIT |
| Versão fixada | branch `main`, commit `b63cc4fb9a9c57b3685d2189113107eefca8ffcb` (de 19/12/2026), consultado em 21/12/2026 |

## O que é

Um método e um CLI para desenvolvimento guiado por especificação, em que cada mudança descreve os requisitos como
delta sobre a especificação vigente e, ao terminar, o delta é arquivado na fonte de verdade.

## O que adotamos (como texto)

| Código | Elemento | Onde entra |
|---|---|---|
| delta | Requisitos em delta: acrescentado, modificado, removido | DET (fase 1 · Especificar); modelo `knowledge-bridge\modelos\delta-de-requisitos.md` |
| arquivar | O passo de arquivar, que junta o delta à fonte de verdade | Fechar a onda (fase 6) |

**Buraco que fecha:** deriva entre o DET e os requisitos do projeto.

## O que recusamos, e por quê

| Recusado | Por quê |
|---|---|
| O CLI | O método copia ideias, não instala ferramentas que mudam o fluxo do agente; o delta cabe dentro do DET (nenhum rito sem casa). |
