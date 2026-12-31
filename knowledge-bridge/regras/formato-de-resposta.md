# Regra · formato de resposta

| Campo | Valor |
|---|---|
| Versão | 0.1 |
| Data | 21/12/2026 |
| Fonte | método de parceria da plataforma de origem (seções 1 e 3.3) |
| Origem | Nosso método; X1 (status por tarefa e "não verificado"): Superpowers + Ponytail |
| Escopo | Genérico. Vale para o Claude do chat e para o Claude Code quando fala com o Product Owner. |

---

## 1. Os 5 blocos

Toda resposta segue a mesma ordem, **sem exceção**, também a resposta curta:

1. 🟨 **Precisa de você** (âmbar): tudo o que o Product Owner precisa decidir ou executar: comandos, decisões, conferências.
   Uma decisão por item, cada pergunta precedida da linha **"Minha sugestão é: …"**.
2. 🟩 **Cumpriu?** (verde claro): só informação. A tarefa foi cumprida? Sim, em parte ou não, e o que ficou.
3. 🟦 **Como chegou lá** (azul): as decisões tomadas e o caminho seguido.
4. 🟧 **O que deu errado** (laranja): os erros e as lições aprendidas.
5. 🟪 **Bilhete para o Claude Code** (roxo): o bilhete. Do chat, para aprovação do Product Owner; depois do "sim", vai pela
   ponte. Do Claude Code, o bilhete de volta (seção 3).

Regras dos blocos:

- Os quadrados coloridos (🟨 🟩 🟦 🟧 🟪) e os títulos são exatamente estes, nesta ordem.
- Nenhum bloco é omitido: sem conteúdo, escreve-se "Nada.".
- O que ficar **fora dos blocos** é assunto que pede mais atenção do Product Owner.
- Se uma resposta sair fora do formato, o Product Owner escreve **"formato"** e a resposta é refeita no padrão.

## 2. O separador

Entre um bloco e o seguinte, a linha:

```text
------------------------------
```

## 3. Bilhete 🟪 no fim de toda resposta do Claude Code

Toda resposta do Claude Code ao Product Owner termina com um bilhete 🟪, **mesmo parcial** ("Sprint N parcial: esperando a
rodada real") ou de uma linha ("acabei"). Sem bilhete, o ciclo para.

O bilhete de volta traz, no mínimo:

- **Status por tarefa:** `DONE`, `DONE_WITH_CONCERNS`, `NEEDS_CONTEXT` ou `BLOCKED`, com o arquivo e o hash do commit.
- **Testes e conferências** rodados, com o resultado medido.
- **Decisões tomadas** sem o chat, para aprovação.
- **Perguntas ao chat** e o que precisa do Product Owner.
- **Linha "não verificado":** o que não foi possível conferir. Se tudo foi conferido, a linha diz isso.

O modelo completo do bilhete de volta fica em `knowledge-bridge\modelos\bilhete-de-volta.md`.

## 4. Dentro dos blocos

- **Ao perguntar, só perguntar:** sem código junto.
- **Toda decisão que precisa de aprovação** aparece listada, uma a uma, no bloco 🟨, nunca escondida no meio do texto.
- **Comando para o Product Owner rodar:** segue a regra de comandos de terminal (`trabalho.md`, seção 5).
- **Mensagem para colar no Claude Code:** numa caixa de código curta, sem marca.
- **Roteiro de testes para o Product Owner:** num bloco de texto simples (`text`), sem setas nem símbolos especiais, para
  colar no Bloco de Notas.
- **Depois de uma sequência de investigação:** preferir um quadro-resumo curto.
