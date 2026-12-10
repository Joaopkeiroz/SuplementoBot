"""Modelos Pydantic: saída tipada do agente e contratos da API."""

from typing import Literal

from pydantic import BaseModel, Field

Categoria = Literal[
    "produto", "preço", "disponibilidade", "promoção", "uso", "saúde", "outro"
]
Rota = Literal["conhecimento", "dados", "ambos"]
Fonte = Literal["catalogo", "promocoes", "marcas", "base_conhecimento", "nenhuma"]


class AtendimentoOutput(BaseModel):
    """Saída validada de qualquer agente de atendimento."""

    categoria: Categoria = Field(description="Categoria da mensagem do cliente.")
    produto_mencionado: str | None = Field(
        description="Nome do suplemento mencionado ou null."
    )
    resposta: str = Field(
        min_length=1,
        description="Resposta clara, educada e objetiva para o cliente.",
    )
    informacoes_insuficientes: bool = Field(
        description="True se faltam informações confirmadas para responder."
    )
    necessita_atendente: bool = Field(
        description="True se a solicitação precisa de um atendente humano."
    )
    fontes_consultadas: list[Fonte] = Field(
        description="Fontes realmente consultadas; ['nenhuma'] se nenhuma."
    )


class Classificacao(BaseModel):
    """Saída do classificador/roteador (componente #8)."""

    rota: Rota = Field(
        description="conhecimento = dúvida conceitual/memória; "
        "dados = preço, estoque, promoção, marca; ambos = as duas coisas."
    )
    justificativa: str = Field(description="Uma frase explicando a escolha.")


# ---------- contratos da API (TP3: POST /run + GET /status/{task_id}) ----------
Modo = Literal["unico", "conhecimento", "dados"]
EstadoTarefa = Literal["pending", "done", "error"]


class RunRequest(BaseModel):
    """Entrada de POST /run."""

    mensagem: str = Field(min_length=1, max_length=2000,
                          description="Mensagem do cliente.")
    session_id: str = Field(min_length=1, max_length=128,
                            description="Identificador da conversa (ex.: chat_id do Telegram). "
                            "Mesmo session_id = mesma memória.")
    modo: Modo = Field(
        default="unico",
        description="unico = agente com todas as ferramentas (padrão); "
        "conhecimento = só RAG + memória; dados = só catálogo/promoções.",
    )
    salvar_pergunta_na_memoria: bool = Field(
        default=True,
        description="Só vale para modo 'dados'. Use false quando a mesma mensagem "
        "também for enviada ao modo 'conhecimento'.",
    )


class RunResponse(BaseModel):
    """Resposta imediata (202 Accepted) de POST /run."""

    task_id: str
    status: Literal["pending"] = "pending"
    status_url: str = Field(description="Caminho para consultar o andamento.")


class StatusResponse(BaseModel):
    """Resposta de GET /status/{task_id}."""

    task_id: str
    status: EstadoTarefa
    criado_em: str
    concluido_em: str | None = None
    duracao_s: float | None = None
    resultado: AtendimentoOutput | None = None
    ferramentas: list[dict] | None = None
    erro: str | None = None
