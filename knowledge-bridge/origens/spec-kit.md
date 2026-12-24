# Origem · GitHub Spec Kit

| Campo | Valor |
|---|---|
| Versão | 0.1 |
| Data | 21/12/2026 |
| Repositório | https://github.com/github/spec-kit · licença MIT · guia: https://github.github.io/spec-kit/quickstart.html |
| Versão fixada | branch `main`, commit `ef49c03881f773da55019f50bc41156a6334ec43` (de 17/12/2026), consultado em 21/12/2026 |

## O que é

Um kit para desenvolvimento guiado por especificação: uma "constitution" com os princípios do projeto, especificação,
plano e tarefas, com verificação de consistência entre eles.

## O que adotamos (como texto)

| Código | Elemento | Onde entra |
|---|---|---|
| checagem cruzada | Antes do Portão 2: todo requisito do DET tem item no bilhete e todo item aponta para um requisito | Desenhar o lote (fase 2); seção "Checagem cruzada" do modelo de bilhete |
| constitution | A "constitution" como confirmação da lista "nunca se corta" | `knowledge-bridge\regras\nunca-se-corta.md` |

**Buraco que fecha:** requisito que some entre o DET e o bilhete.

## O que recusamos, e por quê

| Recusado | Por quê |
|---|---|
| O CLI e a estrutura de pastas do kit | O método copia ideias em texto; os artefatos já existem (DET, bilhete) e nenhum rito ganha casa nova. |
