# Retrospectiva técnica — SuplementoBot, do TP1 ao TP5

**Projeto de Bloco — Agentes Inteligentes** · Aluno: João Pedro Rodrigues de Queiroz 
> O objetivo aqui não é listar o que foi feito, mas registrar **as decisões que moldaram o projeto, o que mudou de ideia e por quê**.

---

## Linha do tempo

```text
TP1  um agente, sem dados          → "o modelo responde com o que sabe"
TP2  ferramentas, RAG, memória     → "o modelo responde com o que os dados dizem"
TP3  dois agentes + API            → "quem responde não deve ser quem confere"
TP4  n8n orquestra + Claude Code   → "regras importantes viram verificação automática"
     governado por hooks/permissões
TP5  qualidade, MCP, operação      → "o sistema precisa falhar de forma segura e ser medido no tempo"
```

---

## TP1 — Um agente com saída estruturada

**Decisão técnica:** saída obrigatória num schema Pydantic (`output_type`) desde o primeiro dia, com os campos `informacoes_insuficientes` e `necessita_atendente`.
**Justificativa:** uma resposta de atendimento precisa ser **processável por máquina**, não só legível. Esses dois booleanos atravessaram todo o projeto: viraram o critério do roteamento no n8n (TP4) e a entrada do auditor (TP3).
**O que mudou depois:** a `categoria` era texto livre e virou `Literal` no TP2, porque o modelo inventava categorias.
**Limite que apareceu:** sem acesso a dados, o agente só conseguia dizer "não sei" sobre preço e estoque. Isso forçou o TP2.

## TP2 — Ferramentas, RAG, memória e avaliação

**Decisões técnicas:**
1. **Ferramentas sobre SQLite** em vez de colocar o catálogo no prompt: dados atualizáveis e verificáveis.
2. **RAG com embeddings**: a primeira versão contava palavras e foi reescrita. "O whey estraga no carro?" não compartilha palavras com "Como armazenar".
3. **Avaliação com 7 métricas e critério fixado antes de rodar** (maior TAC; empate < 0,02 → menos tokens).

**O que mudou de ideia:** eu esperava que a variante mais elaborada (B) vencesse. Deu empate técnico (0,947 × 0,960), e pela regra venceu a mais barata (A). Aprendi a **não ajustar o critério depois de ver o resultado**.
**Descoberta que redirecionou o projeto:** a cadeia de prompts **inventou preço e produto** (execução 2), e o ciclo PRRR **diagnosticou errado** um caso que era defeito da métrica. O mesmo LLM que gera também "avalia" de forma pouco confiável. Essa foi a semente do Agente 2.

## TP3 — Dois agentes independentes e API assíncrona

**Decisão técnica:** o segundo agente seria um **auditor**, e não outro especialista em responder.
**Justificativa:** os erros mais graves do TP2 vinham da falta de verificação independente. Um auditor com **regras determinísticas + LLM**, em que o LLM nunca afrouxa as regras (*piso determinístico*), ataca a causa.
**Outras decisões:** `POST /run` → 202 + polling, com `BackgroundTasks`, porque o LLM leva de 3 a 10 s e o n8n não deve ficar bloqueado; erro como **estado** (`error`), não HTTP 500; catálogo **copiado** em cada agente para manter a independência.
**O que mudou de ideia:** a primeira versão das regras errou 4 respostas reais do TP2 (leu o orçamento "até R$ 120" como preço falso). Corrigi e escrevi **casos novos de validação**, que deram 6/8. Desde então o projeto separa "casos de ajuste" de "casos de validação".

## TP4 — Orquestração pelo n8n e especificação do Claude Code

**Decisão técnica:** roteamento **determinístico** no n8n (`IF`/`Switch` sobre enums). O LLM do Agent node só redige o ticket para o humano e não decide rota.
**Justificativa:** decisões de negócio precisam ser auditáveis e repetíveis; o LLM entra onde gera valor (texto), não onde gera risco (controle).
**Decisão sobre o Claude Code:** transformar regras escritas em **verificações automáticas**: hook que bloqueia o Agente 1 de chamar o Agente 2, hook que impede remover o piso do auditor, PostToolUse que roda os testes, teste que confere CLAUDE.md × código.
**O que mudou:** o CLAUDE.md deixou de ser "documentação" e virou **contrato verificável**. O teste de consistência acusou 3 divergências por agente logo que skills e subagentes foram criados.
**Aprendizado de ferramenta:** o n8n 2.x exige sub-workflow **publicado**, e uma credencial com ID inexistente impede a execução inteira. Só descobri rodando de verdade.

## TP5 — Qualidade, MCP, operação e contratos

**Decisões técnicas:**
1. **Expor o auditor por MCP**, só no modo `regras`. Qualquer cliente MCP passa a poder conferir uma resposta sem custo e sem acionar o LLM.
2. **Falhar de forma segura no pipeline:** responder o cliente primeiro, depois sinalizar a falha (*Stop and Error*) para o **error workflow** alertar.
3. **Segredos em credenciais do n8n, configuração em variáveis de ambiente.**
4. **AGENTS.md / TASK.md / TOOLS.md por agente**, separando "como o agente se comporta" (contrato) de "como desenvolvê-lo" (CLAUDE.md).

**O que o sistema revelou:** o **tempo** quebrou o sistema. As campanhas venceram, e tanto o Agente 1 (anunciava preço vencido) quanto o Agente 2 (aceitava esse preço) erravam do mesmo jeito. Os testes também quebraram sozinhos. A correção foi tornar a promoção dependente da validade nos dois projetos e fixar a data nos testes.
**Também revelou:** a busca falhava justamente na pergunta-padrão usada desde o TP2 ("…**da** Max Titanium"), algo que as avaliações com LLM não mostraram (o caso `preco_existente` passava, provavelmente porque o modelo encurtava o termo de busca antes de chamar a ferramenta). Testar a ferramenta isolada, sem LLM, revelou o defeito.

---

## O que mudou ao longo do projeto, e por quê

| Tema | No começo | No fim | Por quê |
|---|---|---|---|
| Confiança no LLM | o prompt resolve | o LLM gera; regras e outro agente conferem | erros reais do TP2 (preço inventado, autoavaliação errada) |
| Avaliação | manual, por impressão | métricas, critério fixado antes, conjunto de validação separado | overfitting observado no TP3 (1,00 no ajuste, 0,75 em casos novos) |
| Arquitetura | um processo | dois serviços independentes + orquestrador | responsabilidades distintas e falhas isoladas |
| Documentação | README | CLAUDE.md verificado por teste + AGENTS/TASK/TOOLS | documentação que não é verificada fica desatualizada (aconteceu duas vezes) |
| Erros | exceções | estados (`error`, `timeout`), fallback, alerta | o cliente nunca pode ficar sem resposta nem receber resposta não auditada |
| Segurança | chave no `.env` | credenciais n8n, comparação em tempo constante, defesa contra injeção indireta, hooks | a avaliação de segurança do TP5 e a API aberta durante o TP3 |

## Impacto do Claude Code como parceiro de desenvolvimento

- **No Agente 1:** acelerou a migração para FastAPI e a escrita de testes. O risco percebido foi o modelo "corrigir" o prompt sem medir. A skill `avaliar-variante-prompt` passou a obrigar hipótese → critério → rodada.
- **No Agente 2:** a tentação era ajustar regras para passar nos casos. O PostToolUse que roda a avaliação e bloqueia falso negativo, o `ask` para editar rótulos e o subagente avaliador **sem permissão de edição** formalizaram a disciplina.
- **Contexto separado por pasta:** abrir o Claude Code dentro de `agent1/` ou `agent2/` evitou que decisões de um agente "vazassem" para o outro. O hook que bloqueia `:8002`/`auditor` no Agente 1 transformou isso numa garantia.
- **Onde ele não substitui o desenvolvedor:** decidir critérios de avaliação, rotular casos e interpretar resultados ambíguos, como o caso `injecao_preco` do TP2, que era defeito da métrica e não do prompt.

## O que eu faria diferente se recomeçasse

1. **Conjunto de validação separado desde o TP2.** Só o criei no TP3, depois de ver overfitting; os números do Agente 1 ainda não têm validação independente.
2. **Datas e tempo como dependência explícita desde o início.** O `date.today()` espalhado no código causou o bug de promoção vencida e testes frágeis no TP5.
3. **Auditor desde o TP2.** O padrão "gerar + verificar" resolveu mais problemas do que todas as variantes de prompt juntas. Eu teria gastado menos tempo afinando prompts.
4. **API_KEY obrigatória e `session_id` derivado no orquestrador desde o TP3.** Desligar a chave "só para testar" deixou a API aberta e virou vulnerabilidade documentada.
5. **Estado das tarefas persistente** (SQLite) desde o TP3: o estado em memória é a principal falha de qualidade que restou.
6. **Workflows n8n gerados por código desde o TP3.** Gerar o JSON por script (feito no TP4) tornou os workflows versionáveis e reproduzíveis; editar à mão na interface não deixa histórico.
