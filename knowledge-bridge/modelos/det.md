# Modelo · DET (documento de especificação técnica)

| Campo | Valor |
|---|---|
| Versão do modelo | 0.2 |
| Data | 24/12/2026 |
| Fonte | `knowledge-bridge\ciclo\ciclo.md` (fase 1 · Especificar) |
| Origem | Nosso método + Superpowers (E1, E2, E3, D4) + Ponytail (E4) |
| Uso | Trilha completa (onda). Copiar e trocar cada `<campo>`. Na trilha curta, usar `ficha-curta.md`. |

---

```markdown
# DET-<NN> · <assunto>

| Campo | Valor |
|---|---|
| Versão | <0.1> (<rascunho | aprovado em dd/mm/aaaa>) |
| Data | <dd/mm/aaaa> |
| Fontes | <conversas, documentos, anexos e repositórios lidos inteiros> |
| Regra | Nenhum código nasce antes do sim deste DET (Portão 1). Cada lote só sai com o sim do bilhete (Portão 2). |

Legenda de autoria: **[R]** decidido pelo dono · **[C]** proposto pelo chat, a aprovar.

---

## 1. Para que serve

<o problema, para quem, e o que muda quando estiver pronto; 3 a 5 linhas>

## 2. Decisões

1. **[R|C] <decisão>.** <por quê, em uma linha>
2. ...

## 3. Objetivos, não-objetivos e anti-objetivos

**Objetivos**
- <resultado verificável>

**Não-objetivos (agora)**
- <o que fica para depois, e por quê>

**Anti-objetivos (nunca)**
- <o que este trabalho nunca deve fazer>

## 4. Nunca se corta

- **Genérica:** a lista de `knowledge-bridge\regras\nunca-se-corta.md` vale inteira.
- **Do domínio:** as `regras_do_dominio` do `bridge.yaml` deste projeto, copiadas aqui:
  - <regra>
- **Deste DET:** <requisito aprovado que nenhum lote pode cortar, se houver>

## 5. Desenho

<arquitetura, nomes aprovados, arquivos, tabelas, telas (só com o "aprovado" do dono), fluxo>

## 6. Onde pode quebrar

- **<condição de falha>:** <o que acontece> · <como será coberto: teste, `doctor`, revisão, ou "a verificar">

## 7. Fases e lotes

| Fase ou lote | Card | Entrega | Critério de aceite | Regra de parada |
|---|---|---|---|---|
| <1> | <TASK-N> | <o que sai> | <como se confere, medido> | <máx. N lotes; o que sobrar vira card> |

Cada lote tem o seu card no quadro do Backlog.md; o bilhete do lote o cita na linha `Card:`.

## 8. Leitura a frio

| Data | Revisor | Achado | Tipo | Destino |
|---|---|---|---|---|
| <dd/mm> | <quem leu sem ter escrito> | <achado> | <respondida · menor · do dono> | <corrigido na v0.N · pergunta P-N> |

## 9. Perguntas

**Respondidas**
- **P-<N> · [R]** <resposta do dono, com data>

**Abertas**
- **P-<N> · <pergunta>?** Minha sugestão é: <recomendação e por quê>.

## 10. Fora deste plano

<o que foi considerado e deixado de fora, e por quê>
```

---

## Origem de cada seção

| Seção | Origem |
|---|---|
| Cabeçalho, regra dos portões, decisões | Nosso método |
| Legenda [R] / [C] | Superpowers, E2 |
| 3 · Objetivos, não-objetivos e anti-objetivos | Superpowers, E1 |
| 4 · Nunca se corta | Ponytail, E4 + nosso método (`regras_do_dominio`) |
| 5 · Desenho | Nosso método |
| 6 · Onde pode quebrar | Superpowers, D4 |
| 7 · Fases e lotes, regra de parada | Nosso método |
| 8 · Leitura a frio | Superpowers, E3 |
| 9 · Perguntas com "Minha sugestão é:" | Nosso método |
| 10 · Fora deste plano | Nosso método |
