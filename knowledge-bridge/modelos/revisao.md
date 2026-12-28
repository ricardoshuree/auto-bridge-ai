# Modelo · revisão do lote

| Campo | Valor |
|---|---|
| Versão do modelo | 0.3 |
| Data | 26/12/2026 |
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

<aprovado → Portão 3 com o dono (ou, com a autonomia ligada, os cinco critérios do trabalho.md §9, item 6) | ajuste → próximo bilhete com os Must fix>
```

---

## O resultado gravado

Depois de mostrar a revisão ao dono, o chat grava o resultado em `bridge-notes\revisoes\<id da execução>.json` (num
projeto, `auto-bridge\bridge-notes\revisoes\`), com o mesmo id do placar do lote. A pasta nasce na primeira gravação.
O observa lê esse arquivo para mostrar a etapa 5 (em revisão, revisado à espera do dono ou com correção) e o cartão
O5 da aba Placar.

| Campo | O que vai | Obrigatório |
|---|---|---|
| `etapa` | A do bilhete do chat (`"Fase 3"`, `"Onda 2"`) | sim |
| `lote` | O número do lote, como no bilhete (`"2"`) | sim |
| `hora` | Data e hora da revisão, com fuso (`"2027-03-10T15:02:00-03:00"`) | sim |
| `correcoes_obrigatorias` | Quantos Must fix: número inteiro, zero ou mais | sim |
| `sugestoes` | Quantos Should fix e Nice to have: número inteiro, zero ou mais | sim |
| `nota` | Uma linha de texto | não |

```json
{"etapa": "Fase 3", "lote": "2", "hora": "2027-03-10T15:02:00-03:00", "correcoes_obrigatorias": 0, "sugestoes": 2, "nota": "Lido e rodado numa cópia; nada obrigatório."}
```

Vale também na volta agendada, nunca com um lote rodando, e **não aprova nada**: o aprovado é o sim do dono ou, com
a autonomia ligada (`autonomia: true` no `bridge.yaml`), a revisão que passa nos cinco critérios do `trabalho.md` §9,
item 6, sempre com o card em "Entregue". Com a autonomia ligada, a revisão aprovada assim diz ao dono o que aprovou,
por quê e o que vale ele olhar. Arquivo com defeito não conta como revisado. A regra inteira:
`knowledge-bridge\regras\trabalho.md` §9.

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
| O resultado gravado | Nosso método |
