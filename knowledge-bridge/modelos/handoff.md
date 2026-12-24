# Modelo · handoff (passagem para uma sessão nova)

| Campo | Valor |
|---|---|
| Versão do modelo | 0.2 |
| Data | 21/12/2026 |
| Fonte | `knowledge-bridge\regras\trabalho.md` §7 |
| Origem | Nosso método |
| Uso | Em sessão longa, ao perder detalhe, e no fechamento da onda. O estado vem das ferramentas e do repositório, nunca da memória da conversa. Copiar e trocar cada `<campo>`. |

---

```markdown
# Handoff · <projeto> · <dd/mm/aaaa hh:mm>

| Campo | Valor |
|---|---|
| Sessão de origem | <Project e conversa> |
| Onda ou fase | <Fase F ou Onda N> |
| Plano vigente | <DET-NN vN> |

## 1. O que ler primeiro na sessão nova

1. Este handoff, inteiro.
2. <DET vigente e documentos da onda>
3. O estado real: <comandos ou tools para conferir git, andamento e ponte>

## 2. Estado real (conferido em <hh:mm>)

- **Git:** branch <main>, último commit <hash · mensagem>, <limpo | arquivos fora do commit: ...>
- **Andamento:** lote <L> <✅ | parou no item k/M>
- **Último bilhete:** <de volta, <status>, em <dd/mm hh:mm>>
- **Ponte:** <livre | execução em curso | não existe ainda>

## 3. Decisões desta sessão

- **[R] <decisão>** (<dd/mm hh:mm>)

## 4. Pendências

- <pendência> · <de quem: dono | chat | Claude Code>

## 5. Nomes pendentes

- <nome proposto> · <para quê> · <alternativa>

## 6. Lições

- <o que aconteceu> → <a regra que nasceu ou a proposta de regra>

## 7. Próximo passo

<uma ação, de quem, com o que precisa estar pronto antes>

## 8. Fechamento da onda (só no handoff do fim da onda)

- **Auditoria de excesso:** <N achados por etiqueta (delete:, stdlib:, native:, reuse:, yagni:, shrink:)> ·
  foi para `z_quarentena/`: <arquivos ou símbolos, com o commit>
- **Dívida `shortcut:` aberta:** <N> · <arquivo:linha · limite · quando rever · cartão>
- **Delta de requisitos arquivado:** <DET-NN> → <fonte de verdade vN+1>, commit <hash> | "sem delta nesta onda"
- **Board da onda (O6):** custo equivalente <US$ | —> · tempo <—> · lotes <N> · itens reabertos <N> ·
  comparação com a onda anterior <—>
- **Lições novas para `knowledge-bridge\licoes\`:** <L-NN · título> (o que aconteceu → a regra que nasceu)
```

---

## Origem de cada seção

| Seção | Origem |
|---|---|
| Todas | Nosso método (passagem entre sessões; estado pelas ferramentas, nunca pela memória) |
| Lições datadas | Nosso método; voltam para `knowledge-bridge\licoes\` no fechamento da onda |
| 8 · Fechamento da onda | Ponytail, F1 (auditoria) e R2 (dívida `shortcut:`) + OpenSpec (arquivar o delta) + Ponytail, ideia do board (O6) + nosso método (lições) |
