# Modelo · delta de requisitos

| Campo | Valor |
|---|---|
| Versão do modelo | 0.1 |
| Data | 21/12/2026 |
| Fonte | `knowledge-bridge\origens\openspec.md` |
| Origem | OpenSpec (requisitos em delta e passo de arquivar), sem o CLI |
| Uso | Quando um DET muda a fonte de verdade dos requisitos do projeto. O delta vive dentro do DET (nenhum rito sem casa) e é arquivado no fechamento da Release. Copiar e trocar cada `<campo>`. |

---

```markdown
## Delta de requisitos · DET-<NN>

Fonte de verdade: <caminho do documento de requisitos do projeto> · versão antes: <vN>

### Acrescentado
| Requisito | Texto antes | Texto depois | Motivo | DET de origem |
|---|---|---|---|---|
| <R-N> | — | <texto novo> | <por quê> | DET-<NN> |

### Modificado
| Requisito | Texto antes | Texto depois | Motivo | DET de origem |
|---|---|---|---|---|
| <R-N> | <texto atual> | <texto novo> | <por quê> | DET-<NN> |

### Removido
| Requisito | Texto antes | Texto depois | Motivo | DET de origem |
|---|---|---|---|---|
| <R-N> | <texto atual> | — | <por quê> | DET-<NN> |

### Arquivar (fechamento da Release)
- [ ] Cada linha acima aplicada à fonte de verdade, que passa à versão <vN+1>.
- [ ] O requisito removido sai do texto vigente; o texto antigo fica no histórico do git (nada se apaga).
- [ ] Este delta marcado como "arquivado em <dd/mm/aaaa>, commit <hash>".
```

---

## Origem de cada seção

| Seção | Origem |
|---|---|
| Acrescentado, Modificado, Removido | OpenSpec (delta) |
| Texto antes e depois, motivo, DET de origem | Nosso método (rastro de decisão) |
| Arquivar no fechamento da Release | OpenSpec (archive), na etapa 6 do ciclo |
