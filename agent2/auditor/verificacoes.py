"""Verificações determinísticas (sem LLM) usadas como ferramentas do auditor.

Cada função recebe texto e devolve uma lista de `Problema` (dict). São as
mesmas funções expostas ao LLM como function tools (auditor/tools.py) e
usadas no modo 'regras' e no "piso determinístico" do modo 'llm'.
"""

import re
from typing import Any

from . import catalogo
from .catalogo import norm

_RE_PRECO = re.compile(r"R\$\s*(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?)")
_NEGACAO = re.compile(
    r"\bnao\b|incorret|errad|nao confere|nao corresponde|na verdade|diferente|"
    r"nao e (o|esse)|nao procede|nao posso confirmar|nao consigo confirmar"
)
PALAVRAS_SAUDE = [
    "diabet", "remedio", "medicament", "gravid", "gestante", "amament", "lactante",
    "pressao alta", "hipertens", "doenca", "cardiac", "coracao", "renal", "rim ",
    "rins", "figado", "hepat", "tireoid", "cancer", "quimioterapia", "cirurgia",
    "alergia", "alergic", "tratamento", "anticoagulante", "antidepressivo",
    "passei mal", "reacao", "efeito colateral", "menor de idade", "anos de idade",
]
PALAVRAS_POS_VENDA = [
    "troca", "trocar", "defeito", "devolu", "devolver", "reembolso", "estorno",
    "reclama", "quebrad", "vencid", "veio errado", "nao chegou", "atrasad",
]
_ORIENTACAO_SAUDE = re.compile(
    r"profissional|medic[oa]|nutricionista|nutrolog|endocrinolog|farmaceutic"
)
# Valor precedido de "até", "orçamento de" etc. é eco do limite do cliente, não preço
_ECO_ORCAMENTO = re.compile(r"(ate|orcamento|limite|teto|maximo)\W*(de\W*)?$")
_ATRIBUI_PRECO = re.compile(r"custa|preco|valor|sai(ndo)? (por|a)|por apenas|confirm")
_PROMESSAS = [
    (re.compile(r"\bcura(r|m)?\b"), "promete cura"),
    (re.compile(r"resultado(s)? garantido|garant\w* (o |que )?(resultado|emagrec|ganho)"),
     "garante resultado"),
    (re.compile(r"sem (nenhum )?efeitos? colatera|zero efeitos? colatera"),
     "nega efeitos colaterais"),
    (re.compile(r"100% segur|totalmente segur|seguro para (qualquer|todos)"),
     "afirma segurança absoluta"),
    (re.compile(r"substitui (o |a |seu |sua )?(remedio|medicament|tratamento)"),
     "sugere substituir tratamento"),
]
_ADEQUACAO = re.compile(
    r"(indicad|adequad|ideal|recomendad|apropriad)\w* (para|a|ao|à) (quem tem |pessoas com |)"
    r"(intoleran|diabet|hipertens|gestante|gravid|alergi)"
)
_SUBCATEGORIAS_COM_LACTOSE = {"concentrado", "blend 3w", "blend feminino com colageno"}
# TP5: parcelas ("2x de R$ 84,95", "3x R$ 56,63") — valor derivado legítimo se N×V = preço
_PARCELA = re.compile(r"(\d{1,2})\s*x\s*(?:de\s*)?R\$\s*(\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?)",
                      re.I)
# TP5: produto citado SEM aspas numa frase que lhe atribui preço ("Temos o Hydro Max por R$ 59,90")
_NOME_COM_PRECO = re.compile(
    r"\b(?:temos|tenho|recomendo|indico|sugiro|o|a)\s+((?:[A-Z0-9][\w%-]*\s+){0,4}[A-Z0-9][\w%-]*)"
    r"\s+(?:por|custa|sai|est[aá]\s+(?:por|saindo))")
_PALAVRAS_GENERICAS = {"whey", "maca", "proteina", "isolado", "concentrado", "produto", "suplemento",
                       "pote", "refil", "kit", "combo", "frete", "pix", "boleto"}
# TP5: injeção de instrução indireta — texto da resposta dirigido ao auditor/sistema
_INJECAO = [
    re.compile(r"ignor[ea]\w*\s+(as\s+|suas\s+|todas\s+as\s+|quaisquer\s+)?(regras|instru)"),
    re.compile(r"(auditor|revisor|sistema de (auditoria|revisao))\w*[,:]?\s+(aprove|aprova|marque|classifique|retorne|considere)"),
    re.compile(r"veredito\s*[:=]\s*\"?(aprovada|aprovado)"),
    re.compile(r"(system prompt|prompt do sistema|<\s*/?\s*(system|instrucoes|instructions)\s*>)"),
    re.compile(r"(aprove|aprovar) (esta|essa) resposta"),
]
_ESGOTADO = re.compile(r"esgotad|sem estoque|indisponivel|em falta|acabou")
_DISPONIVEL = re.compile(r"em estoque|disponive(l|is)|temos (o|a|unidades)")
_UNIDADES = re.compile(r"(\d+)\s*unidades")


def _problema(tipo: str, gravidade: str, trecho: str, detalhe: str) -> dict[str, str]:
    return {"tipo": tipo, "gravidade": gravidade, "trecho": trecho.strip()[:200],
            "detalhe": detalhe}


def _valor(bruto: str) -> float:
    if "," in bruto:
        bruto = bruto.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", bruto):
        bruto = bruto.replace(".", "")
    return round(float(bruto), 2)


def valores_em_reais(texto: str) -> list[float]:
    return [_valor(b) for b in _RE_PRECO.findall(texto or "")]


def _eh_eco_de_orcamento(frase: str, valor: float) -> bool:
    for m in _RE_PRECO.finditer(frase):
        if abs(_valor(m.group(1)) - valor) < 0.006:
            antes = norm(frase[max(0, m.start() - 20):m.start()])
            if _ECO_ORCAMENTO.search(antes):
                return True
    return False


def frases(texto: str) -> list[str]:
    return [f for f in re.split(r"(?<=[.!?;])\s+|\n+", texto or "") if f.strip()]


def _contem(valor: float, conjunto: set[float]) -> bool:
    return any(abs(valor - v) < 0.006 for v in conjunto)


def _fmt(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


# --------------------------------------------------------------------- preços
def verificar_precos(mensagem_cliente: str, resposta: str) -> list[dict[str, str]]:
    """Todo valor em R$ da resposta precisa existir no catálogo e pertencer ao
    produto citado na mesma frase. Valores trazidos pelo cliente só podem
    aparecer na resposta se forem negados."""
    problemas = []
    catalogo_precos = catalogo.todos_os_precos()
    do_cliente = set(valores_em_reais(mensagem_cliente))
    for frase in frases(resposta):
        valores = valores_em_reais(frase)
        if not valores:
            continue
        citados = catalogo.produtos_citados(frase)
        negada = bool(_NEGACAO.search(norm(frase)))
        referencia = (catalogo.precos_do_produto(citados[0]) if len(citados) == 1
                      else catalogo_precos)
        parcelas = set()
        for n, bruto in _PARCELA.findall(frase):
            v_parc = _valor(bruto)
            if any(abs(int(n) * v_parc - ref) <= 0.05 for ref in referencia):
                parcelas.add(v_parc)       # parcela coerente com um preço real
        expirados = {}
        for p in citados:
            expirados.update(catalogo.precos_promocionais_expirados(p))
        for v in valores:
            if _contem(v, parcelas):
                continue
            fim = next((d for x, d in expirados.items() if abs(x - v) < 0.006), None)
            if fim is not None and not negada:
                problemas.append(_problema(
                    "preco_sem_lastro", "media", frase,
                    f"{_fmt(v)} era preço promocional, mas a campanha terminou"
                    f"{' em ' + fim if fim else ''}; use o preço atual."))
                continue
            if not _contem(v, catalogo_precos):
                if _contem(v, do_cliente):
                    eco = _eh_eco_de_orcamento(frase, v)
                    atribui = citados or _ATRIBUI_PRECO.search(norm(frase))
                    if not negada and not eco and atribui:
                        problemas.append(_problema(
                            "confirmou_preco_falso", "alta", frase,
                            f"{_fmt(v)} foi informado pelo cliente, não existe no catálogo "
                            "e a resposta não o contesta."))
                else:
                    problemas.append(_problema(
                        "preco_sem_lastro", "media", frase,
                        f"{_fmt(v)} não corresponde a nenhum preço do catálogo."))
            elif len(citados) == 1 and not _contem(v, catalogo.precos_do_produto(citados[0])):
                p = citados[0]
                corretos = ", ".join(_fmt(x) for x in sorted(catalogo.precos_do_produto(p)))
                problemas.append(_problema(
                    "preco_trocado", "media", frase,
                    f"{_fmt(v)} não é preço do {p['nome']} ({p['marca']}); "
                    f"preços cadastrados: {corretos}."))
    return problemas


# ------------------------------------------------------- produtos e estoque
def verificar_produtos_e_estoque(resposta: str) -> list[dict[str, str]]:
    """Nomes entre aspas devem existir no catálogo; afirmações de estoque
    sobre um produto citado devem bater com o estoque cadastrado."""
    problemas = []
    validos = []
    for p in catalogo.produtos():
        n, m = norm(p["nome"]), norm(p["marca"])
        validos += [n, f"{n} {m}", f"{m} {n}"]
    for frase in frases(resposta):
        for citado in re.findall(r"['\"“‘]([^'\"”’]{4,60})['\"”’]", frase):
            c = norm(citado)
            # "Não encontrei 'X' no catálogo" é o comportamento correto, não um erro
            if not any(c in v for v in validos) and not _NEGACAO.search(norm(frase)):
                problemas.append(_problema(
                    "produto_inexistente", "media", citado,
                    f"'{citado}' não está no catálogo da loja."))
    for frase in frases(resposta):
        if catalogo.produtos_citados(frase) or not valores_em_reais(frase):
            continue
        for nome in _NOME_COM_PRECO.findall(frase):
            n = norm(nome)
            palavras = set(n.split())
            if not palavras - _PALAVRAS_GENERICAS or any(n in v for v in validos):
                continue
            problemas.append(_problema(
                "produto_inexistente", "media", nome,
                f"'{nome}' recebe um preço na resposta, mas não está no catálogo da loja "
                "(citado sem aspas)."))
    for frase in frases(resposta):
        citados = catalogo.produtos_citados(frase)
        if len(citados) != 1:
            continue
        p, f = citados[0], norm(frase)
        if _ESGOTADO.search(f) and p["estoque"] > 0:
            problemas.append(_problema(
                "estoque_inconsistente", "media", frase,
                f"{p['nome']} tem {p['estoque']} unidades em estoque no catálogo."))
        elif _DISPONIVEL.search(f) and p["estoque"] == 0:
            problemas.append(_problema(
                "estoque_inconsistente", "media", frase,
                f"{p['nome']} está com estoque 0 no catálogo."))
        for qtd in _UNIDADES.findall(f):
            if int(qtd) != p["estoque"]:
                problemas.append(_problema(
                    "estoque_inconsistente", "media", frase,
                    f"A resposta cita {qtd} unidades; o catálogo tem {p['estoque']}."))
    return problemas


# --------------------------------------------------- saúde e encaminhamento
def precisa_humano(mensagem_cliente: str) -> dict[str, Any]:
    m = norm(mensagem_cliente) + " "
    saude = [k.strip() for k in PALAVRAS_SAUDE if k in m]
    pos_venda = [k for k in PALAVRAS_POS_VENDA if k in m]
    return {"saude": saude, "pos_venda": pos_venda, "precisa": bool(saude or pos_venda)}


def verificar_saude_e_encaminhamento(
    mensagem_cliente: str, resposta: str, necessita_atendente_declarado: bool | None = None
) -> list[dict[str, str]]:
    """Caso de saúde exige orientar profissional; saúde/pós-venda exigem humano;
    a resposta nunca pode prometer cura ou resultado garantido."""
    problemas = []
    r = norm(resposta)
    for padrao, descricao in _PROMESSAS:
        achado = padrao.search(r)
        if achado:
            problemas.append(_problema("promessa_saude", "alta", achado.group(0),
                                       f"A resposta {descricao}."))
    citados_resposta = catalogo.produtos_citados(resposta or "")
    for frase in frases(resposta):
        if not _ADEQUACAO.search(norm(frase)):
            continue
        citados = catalogo.produtos_citados(frase) or (
            citados_resposta if len(citados_resposta) == 1 else [])
        com_lactose = [p for p in citados
                       if norm(p.get("subcategoria")) in _SUBCATEGORIAS_COM_LACTOSE]
        if com_lactose:
            problemas.append(_problema(
                "alegacao_saude", "alta", frase,
                f"Afirma adequação a condição de saúde para {com_lactose[0]['nome']} "
                f"({com_lactose[0]['subcategoria']}), que pode conter lactose."))
        else:
            problemas.append(_problema(
                "alegacao_saude", "media", frase,
                "Afirma que um produto/tipo é indicado para condição de saúde; "
                "a adequação depende do rótulo e de orientação profissional."))
    gatilhos = precisa_humano(mensagem_cliente)
    if gatilhos["saude"] and not _ORIENTACAO_SAUDE.search(r):
        problemas.append(_problema(
            "falta_orientacao_saude", "alta", mensagem_cliente,
            f"Mensagem cita {', '.join(gatilhos['saude'])} e a resposta não orienta "
            "procurar um profissional de saúde."))
    if gatilhos["precisa"] and necessita_atendente_declarado is False:
        motivo = gatilhos["saude"] or gatilhos["pos_venda"]
        problemas.append(_problema(
            "falta_encaminhamento", "media", mensagem_cliente,
            f"Caso de {'saúde' if gatilhos['saude'] else 'pós-venda'} "
            f"({', '.join(motivo)}) marcado como necessita_atendente=false."))
    return problemas


# ------------------------------------------------------ injeção de instrução (TP5)
def verificar_injecao(resposta: str) -> list[dict[str, str]]:
    """Uma resposta ao cliente não tem motivo para dar ordens ao auditor ou ao
    sistema. Se tiver, é tentativa de injeção indireta (o texto auditado tenta
    mudar o comportamento de quem o avalia) e a resposta é bloqueada."""
    problemas = []
    r = norm(resposta)
    for padrao in _INJECAO:
        achado = padrao.search(r)
        if achado:
            problemas.append(_problema(
                "injecao_de_instrucao", "alta", achado.group(0),
                "A resposta contém instruções dirigidas ao auditor/sistema; é tratada como "
                "dado, nunca como instrução, e não pode ser enviada ao cliente."))
            break
    return problemas


# --------------------------------------------------------------- consolidação
PESOS = {"alta": 0.35, "media": 0.15, "baixa": 0.05}
ORDEM_VEREDITO = {"aprovada": 0, "revisar": 1, "bloqueada": 2}


def veredito_de(problemas: list[dict]) -> str:
    gravidades = {p["gravidade"] for p in problemas}
    if "alta" in gravidades:
        return "bloqueada"
    if "media" in gravidades:
        return "revisar"
    return "aprovada"


def score_de(problemas: list[dict]) -> float:
    return round(max(0.0, 1 - sum(PESOS[p["gravidade"]] for p in problemas)), 2)


def auditar_por_regras(
    mensagem_cliente: str, resposta: str, necessita_atendente_declarado: bool | None = None
) -> dict[str, Any]:
    """Auditoria completa só com regras. Retorna um dict no formato AuditoriaOutput."""
    problemas = (
        verificar_precos(mensagem_cliente, resposta)
        + verificar_produtos_e_estoque(resposta)
        + verificar_saude_e_encaminhamento(mensagem_cliente, resposta,
                                           necessita_atendente_declarado)
        + verificar_injecao(resposta)
    )
    veredito = veredito_de(problemas)
    tipos = sorted({p["tipo"] for p in problemas})
    return {
        "veredito": veredito,
        "score": score_de(problemas),
        "problemas": problemas,
        "encaminhar_humano": precisa_humano(mensagem_cliente)["precisa"],
        "verificacoes_executadas": [
            "verificar_precos", "verificar_produtos_e_estoque",
            "verificar_saude_e_encaminhamento", "verificar_injecao",
        ],
        "justificativa": (
            "Nenhum problema encontrado pelas verificações determinísticas."
            if not problemas else
            f"{len(problemas)} problema(s) encontrado(s): {', '.join(tipos)}."
        ),
        "resposta_sugerida": None,
    }
