# Regra · nunca se corta (lista genérica)

| Campo | Valor |
|---|---|
| Versão | 0.1 |
| Data | 21/12/2026 |
| Fonte | `knowledge-bridge\principios\principios.md`; `knowledge-bridge\origens\spec-kit.md` |
| Origem | Ponytail, elemento E4 (lista "nunca se corta") + nosso método |
| Escopo | Genérico. Esta lista vale para todo projeto. |

---

## Para que serve

O método pede o mínimo de código que resolve (escada D1, auditoria F1). Esta lista diz o que **nunca** entra nesse
corte: nem para simplificar, nem para caber na Sprint, nem na auditoria de excesso. Um item desta lista só sai com
decisão explícita do Product Owner, registrada no DET.

Na especificação, a lista é confirmada a cada DET (E4); antes do Gate 2, a checagem cruzada confirma que nenhuma tarefa
do bilhete a contraria (ideia da "constitution" do GitHub Spec Kit).

## A lista genérica

1. **Validação de entrada.** Toda entrada que vem de fora do código (usuário, arquivo, rede, outra ferramenta) é
   validada, e o valor fora do esperado é recusado com motivo.
2. **Erro que evita perda de dado.** Verificação, trava ou recusa que impede gravar por cima, apagar ou corromper um
   dado nunca é retirada para simplificar.
3. **Segurança.** Autenticação, permissão, segredo fora do código e do git, e qualquer proteção já existente ficam.
4. **O que o Product Owner pediu.** Requisito aprovado pelo Product Owner não é cortado pelo agente; se não couber na Sprint, vira
   pendência declarada, não sumiço.
5. **Regras de gravação.** Backup antes de alterar, sha256 antes e depois, fim de linha preservado, arquivo completo e
   quarentena em vez de apagar (`knowledge-bridge\regras\trabalho.md`, seção 2).

## As regras do domínio de cada projeto

As regras do domínio **não** entram nesta lista nem em nenhum arquivo do método. Cada projeto declara as suas no
`bridge.yaml`, no campo `regras_do_dominio`. Elas valem como esta lista: nunca se cortam, e sair delas é decisão do
Product Owner.

```yaml
regras_do_dominio:              # a lista "nunca se corta" do projeto
  - "<regra do domínio, escrita pelo dono>"
```

As instruções geradas para o projeto (`soul.md` e `CLAUDE.md`) juntam as duas camadas: esta lista genérica e as regras
do domínio declaradas no `bridge.yaml`.
