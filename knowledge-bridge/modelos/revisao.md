# Modelo · revisão do lote

| Campo | Valor |
|---|---|
| Versão do modelo | 0.1 |
| Data | 21/12/2026 |
| Fonte | `knowledge-bridge\ciclo\ciclo.md` (fase 5 · Revisar) |
| Origem | Nosso método + Superpowers (R1 dois veredictos, R2 limite de rodadas) + Ponytail (R1 formato dos achados, R2 dívida) |
| Uso | Escrita pelo chat depois de ler o código do lote no repositório (arquivo inteiro, sha256, fim de linha, testes). Leva ao Portão 3. Copiar e trocar cada `<campo>`. |

---

```markdown
# Revisão · <Fase F ou Onda N> · Lote <L> · rodada <k> de <limite>

## O que esta mudança faz

<2 ou 3 frases, sem jargão>

## Veredictos

- **Conformidade com a especificação:** <conforme | não conforme> · <requisito ou item que falta ou sobra>
- **Qualidade:** <boa | com ajustes> · <motivo em uma linha>

## Achados

### Must fix
- **<título>** · <arquivo:linha>
  - O que é: <descrição>
  - Problema: <caso concreto que quebra>
  - Correção: <o que fazer>
  - Se não corrigir: <consequência>

### Should fix
- <mesmo formato>

### Nice to have
- <mesmo formato>

## Rodadas

Rodada <k> de <limite>. Atingido o limite, o que sobrar vira cartão e o lote segue para a decisão.

## Para depois

| Origem | O que | Cartão |
|---|---|---|
| <achado adiado | `shortcut:` em <arquivo:linha>> | <descrição> | <id do cartão> |

## Não verificado

- <o que a revisão não conseguiu conferir>

## Decisão

<aprovado → Portão 3 com o dono | ajuste → próximo bilhete com os Must fix>
```

---

## Origem de cada seção

| Seção | Origem |
|---|---|
| O que esta mudança faz | Ponytail, R1 |
| Dois veredictos | Superpowers, R1 |
| Must fix, Should fix, Nice to have; achado com caso concreto; nada de "considere" | Ponytail, R1 |
| Rodada k de limite | Superpowers, R2 |
| Adiados e `shortcut:` viram cartão | Superpowers, R2 (registro do que fica para depois) + Ponytail, R2 (registro de dívida) |
| Não verificado | Ponytail, X1 |
| Decisão e Portão 3 | Nosso método |
