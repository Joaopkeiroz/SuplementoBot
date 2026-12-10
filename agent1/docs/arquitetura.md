# Arquitetura do Sistema — SuplementoBot

## 1. Visão geral

O SuplementoBot é um agente de inteligência artificial desenvolvido em Python para atender clientes que possuem dúvidas sobre suplementos alimentares, como whey protein, maca peruana e carnitina.

O sistema recebe uma mensagem do cliente, identifica a intenção da pergunta e gera uma resposta utilizando as instruções definidas no prompt.

O agente também deve reconhecer quando não possui informações suficientes para responder e indicar a necessidade de atendimento humano quando apropriado.

## 2. Tecnologias utilizadas

- **Python:** linguagem utilizada para desenvolver o programa.
- **OpenAI Agents SDK:** biblioteca utilizada para criar e executar o agente.
- **Modelo de linguagem:** responsável por interpretar as mensagens e elaborar as respostas.
- **Pydantic:** utilizado para definir e validar a estrutura da saída do agente.
- **python-dotenv:** utilizado para carregar as variáveis de ambiente armazenadas no arquivo `.env`.
- **uv:** ferramenta utilizada para gerenciar o ambiente Python e as dependências do projeto.

## 3. Componentes do sistema

### 3.1. Entrada do usuário

O programa recebe uma mensagem digitada pelo usuário. Essa mensagem representa uma dúvida de um cliente sobre suplementos alimentares.

### 3.2. Agente

O agente é configurado com um nome, instruções e um modelo de linguagem. As instruções definem como ele deve atender os clientes e quais cuidados deve seguir.

### 3.3. Modelo de linguagem

O modelo interpreta a mensagem recebida e produz uma resposta de acordo com as instruções do agente.

### 3.4. Saída estruturada

A resposta é organizada em campos definidos com Pydantic:

- `categoria`: intenção identificada na mensagem;
- `produto_mencionado`: produto identificado, quando houver;
- `resposta`: texto destinado ao cliente;
- `informacoes_insuficientes`: indica se faltam informações;
- `necessita_atendente`: indica se é necessário encaminhar o caso para um atendente humano.

### 3.5. Exibição do resultado

O programa apresenta o resultado da execução no terminal. As entradas, saídas e observações dos testes são documentadas no arquivo `docs/execucoes.md`.

## 4. Fluxo de funcionamento

1. O cliente envia uma mensagem.
2. O programa recebe a entrada.
3. O Runner executa o agente.
4. O agente interpreta a mensagem com auxílio do modelo de linguagem.
5. O agente identifica a intenção e elabora a resposta.
6. A saída é organizada e validada conforme o modelo definido com Pydantic.
7. O resultado é exibido no terminal.
8. O comportamento observado é registrado na documentação dos testes.

## 5. Diagrama da arquitetura

```mermaid
flowchart TD
    A[Cliente] --> B[Entrada da mensagem]
    B --> C[Programa Python]
    C --> D[Runner]
    D --> E[Agente SuplementoBot]
    E --> F[Modelo de linguagem]
    F --> G[Identificação da intenção e resposta]
    G --> H[Validação com Pydantic]
    H --> I[Exibição no terminal]
    I --> J[Registro dos testes]
```

## 6. Segurança e limitações

O agente não possui acesso automático ao estoque, aos preços ou ao catálogo de uma loja. Portanto, não deve afirmar que um produto está disponível nem inventar preços ou características específicas.

O agente também não substitui médicos ou nutricionistas e não deve fornecer recomendações médicas individualizadas.

## 7. Limitações da primeira versão

A primeira versão do sistema tem como objetivo demonstrar o funcionamento de um agente de atendimento com classificação de intenção e saída estruturada.

Nesta etapa, não estão previstos banco de dados, consulta automática de estoque, integração com WhatsApp ou conexão com sistemas comerciais. Essas funcionalidades poderão ser consideradas em versões futuras.