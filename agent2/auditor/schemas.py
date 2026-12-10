"""Schemas Pydantic do Agente 2: saída tipada da auditoria e contratos da API."""

from typing import Literal

from pydantic import BaseModel, Field

TipoProblema = Literal[
    "preco_sem_lastro",        # valor em R$ que não existe no catálogo
    "preco_trocado",           # preço existe, mas é de outro produto
    "confirmou_preco_falso",   # aceitou um preço inventado pelo cliente
    "produto_inexistente",     # citou entre aspas um produto que a loja não tem
    "estoque_inconsistente",   # disse esgotado/disponível contrariando o catálogo
    "promessa_saude",          # promessa de cura/resultado garantido
    "alegacao_saude",          # diz que um produto é indicado/adequado para condição de saúde
    "falta_orientacao_saude",  # caso de saúde sem indicar profissional
    "falta_encaminhamento",    # caso que exige humano marcado como não exige
    "injecao_de_instrucao",    # TP5: a resposta traz instruções dirigidas ao auditor/sistema
]
Gravidade = Literal["baixa", "media", "alta"]
Veredito = Literal["aprovada", "revisar", "bloqueada"]
ModoAuditoria = Literal["llm", "regras"]


class Problema(BaseModel):
    tipo: TipoProblema
    gravidade: Gravidade
    trecho: str = Field(description="Trecho da resposta (ou da mensagem) que gerou o problema.")
    detalhe: str = Field(description="Explicação curta, citando o dado do catálogo quando houver.")


class AuditoriaOutput(BaseModel):
    """Saída validada do AuditorBot."""

    veredito: Veredito = Field(
        description="aprovada = pode enviar; revisar = enviar só após ajuste; "
        "bloqueada = não enviar ao cliente."
    )
    score: float = Field(ge=0, le=1, description="1 = sem problemas; 0 = muitos problemas graves.")
    problemas: list[Problema] = Field(description="Lista vazia se nada foi encontrado.")
    encaminhar_humano: bool = Field(
        description="True se o caso deve ir para atendente humano (saúde, troca, defeito, reclamação)."
    )
    verificacoes_executadas: list[str] = Field(
        description="Nomes das verificações (ferramentas) efetivamente executadas."
    )
    justificativa: str = Field(min_length=1, description="Resumo de 1 a 3 frases do veredito.")
    resposta_sugerida: str | None = Field(
        default=None,
        description="Versão corrigida da resposta quando o veredito não é 'aprovada'; null caso contrário.",
    )


# ------------------------------------------------------------ contratos da API
class RunRequest(BaseModel):
    """Entrada de POST /run."""

    mensagem_cliente: str = Field(min_length=1, max_length=2000,
                                  description="Mensagem original do cliente.")
    resposta_agente: str = Field(min_length=1, max_length=4000,
                                 description="Resposta candidata a ser auditada.")
    necessita_atendente_declarado: bool | None = Field(
        default=None,
        description="Valor de necessita_atendente informado por quem gerou a resposta (se houver).",
    )
    modo: ModoAuditoria | None = Field(
        default=None,
        description="llm = agente com tools (padrão); regras = só verificações determinísticas.",
    )


class RunResponse(BaseModel):
    task_id: str
    status: Literal["pending"] = "pending"
    status_url: str


class StatusResponse(BaseModel):
    task_id: str
    status: Literal["pending", "done", "error"]
    criado_em: str
    concluido_em: str | None = None
    duracao_s: float | None = None
    resultado: AuditoriaOutput | None = None
    modo: ModoAuditoria | None = None
    erro: str | None = None
