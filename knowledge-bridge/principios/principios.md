# Princípios do método

| Campo | Valor |
|---|---|
| Versão | 0.1 |
| Data | 21/12/2026 |
| Escopo | Genérico: vale para qualquer projeto que use o auto-bridge. Regras do domínio de cada projeto ficam no `bridge.yaml` (`regras_do_dominio`). |

Os princípios dizem **por que** o método é como é. As regras (`knowledge-bridge\regras\`) dizem **como** cada princípio
vira prática; o ciclo (`knowledge-bridge\ciclo\`) diz **quando**.

Papéis citados: **Product Owner** (decide e aprova), **chat** (Claude do chat, no Project do Claude Desktop: planeja e revisa),
**Claude Code** (executa, testa, faz commit e push).

---

## 1. Gates do Product Owner

O Product Owner aprova nos três Gates do ciclo: o DET (Gate 1), o bilhete (Gate 2) e a entrega (Gate 3). Nenhum agente
passa de um Gate sem o "sim" explícito. O tamanho do trabalho muda a cerimônia (trilha curta ou completa), nunca a
aprovação: os três Gates valem nas duas trilhas.

- **Na prática:** toda decisão que precisa de aprovação aparece listada, uma a uma, no bloco 🟨 "Precisa de você";
  nada se escreve como "aprovado pelo Product Owner" antes de ele aprovar; o bilhete só é entregue depois do "sim".
- **Origem:** nosso método (Gates e bloco "Precisa de você"); Superpowers, elemento E5 ("a cerimônia cresce com o
  tamanho; a aprovação nunca diminui").

## 2. Número medido, nunca estimado

Todo número que aparece numa resposta, nas Métricas ou num documento vem do código, de uma tool ou de uma medição, e
declara a fonte e o escopo (Release, Sprint, tarefa). O modelo não inventa nem arredonda número. Sem medição, o valor é "—".

- **Na prática:** custo e tempo vêm do retorno do SDK ou da telemetria; testes, do executor de testes; linhas
  alteradas, do git. Custo da execução é **custo equivalente** (preço de tabela), não fatura.
- **Origem:** nosso método ("nunca estimar número"); Ponytail (ideia das Métricas medidas); telemetria nativa do Claude Code
  (fonte dos números da execução).

## 3. Erro visível

Erro nunca em silêncio: falha aparece com o motivo e, quando possível, com a ação que resolve. Um aviso só existe se
pedir uma ação; o que não pede ação vai para uma lista à parte. O que não foi conferido é dito como "não verificado".

- **Na prática:** exceção não é engolida; ferramenta que recusa explica o porquê; todo bilhete de volta traz a linha
  "não verificado".
- **Origem:** nosso método ("erro nunca em silêncio"; "cada aviso precisa pedir uma ação"); Ponytail, elemento X1
  (linha "não verificado").

## 4. Nada se apaga

Arquivo, código ou documento aposentado vai para `z_quarentena/`, nunca para a lixeira. Antes de alterar um arquivo,
faz-se backup em `x_backup\`, na raiz do auto-bridge e nunca na raiz do projeto (como e onde:
`knowledge-bridge\regras\trabalho.md`, seção 2). Registros do método (bilhetes, andamento, Métricas) só crescem: o mais novo entra no fim.
Correção é feita por novo registro, não por apagar o antigo.

- **Na prática:** auditoria de excesso no fim da Release manda o que sai para `z_quarentena/`; o histórico do git guarda
  o resto.
- **Origem:** nosso método (quarentena, backup, registro de bilhetes que nunca se apaga); Ponytail, elemento F1 (o que
  sai da auditoria vai para a quarentena).

## 5. Não fazer além do pedido

O Claude Code faz o que o bilhete pede, e só isso. O que parecer útil e não estiver no pedido vira sugestão no bilhete
de volta, não código. Antes de escrever, sobe-se a escada: precisa existir? já existe no código? a biblioteca padrão ou
a plataforma resolvem? uma dependência instalada resolve? cabe numa linha? Só então, o mínimo que resolve.

- **Na prática:** regra de parada por tema; descrição de backlog não é ordem (avaliar e criticar antes de executar);
  na execução, o bilhete aprovado manda.
- **Origem:** nosso método ("não fazer além do que o Product Owner pediu"; regra de parada); Ponytail, elemento D1 (escada
  antes de escrever) e a ideia central do mínimo de código que resolve.

## 6. Confirmar a abordagem antes de codificar

Antes de escrever código, o chat apresenta opções com uma recomendação ("Minha sugestão é: …") e espera a aprovação.
Ao perguntar, só pergunta: sem código junto. Nome de arquivo, pasta, componente ou tool é alinhado com o Product Owner antes de
ser criado.

- **Na prática:** DET ou ficha curta antes do bilhete; o bilhete traz os nomes já aprovados; dúvida de produto não se
  inventa: vai para o bilhete de volta como pergunta.
- **Origem:** nosso método ("confirmar a abordagem antes de codificar"; nomes alinhados com o Product Owner); Superpowers
  (brainstorming e plano escrito antes da execução; uma pergunta por vez na especificação).
