"""Insight que cada página de dados mostra ao abrir (TP5): uma frase calculada pelo código.

Cada função recebe os mesmos quadros que a página mostra, já com os filtros aplicados, e devolve a frase
(ou None, se não houver dado para ela). Sem Streamlit, para testar sem a interface. O comentário da IA que
acompanha a frase é montado em `chat_pagina.py`.
"""

import pandas as pd

from nucleo import (
    ANO_QUEBRA_SCN,
    INDICADOR_WB,
    participacao_setorial,
    participacao_transformacao,
    periodos_sidra,
)


def numero(valor: float, casas: int = 2) -> str:
    """O número com vírgula decimal, como no resto do texto em português."""
    return f"{valor:.{casas}f}".replace(".", ",")


def insight_serie(serie: pd.DataFrame) -> str | None:
    """Série histórica: de onde a transformação saiu, onde chegou e o maior valor do período na tela."""
    if serie.empty or "valor" not in serie.columns:
        return None
    dados = serie.dropna(subset=["ano", "valor"]).sort_values("ano")
    if dados.empty:
        return None
    primeiro, ultimo = dados.iloc[0], dados.iloc[-1]
    ano_inicial, ano_final = int(primeiro["ano"]), int(ultimo["ano"])
    if ano_inicial == ano_final:
        return f"Em {ano_final}, a indústria de transformação respondia por {numero(ultimo['valor'])}% do PIB."
    diferenca = round(float(ultimo["valor"]), 2) - round(float(primeiro["valor"]), 2)
    if round(diferenca, 2) == 0:
        mudanca = "sem diferença entre as duas pontas"
    else:
        mudanca = f"{'uma alta' if diferenca > 0 else 'uma queda'} de {numero(abs(diferenca))} p.p."
    maior = dados.loc[dados["valor"].idxmax()]
    frase = (
        f"Entre {ano_inicial} e {ano_final}, a participação da indústria de transformação passou de "
        f"{numero(primeiro['valor'])}% para {numero(ultimo['valor'])}% do PIB ({mudanca}). "
        f"O maior valor do período foi {numero(maior['valor'])}%, em {int(maior['ano'])}."
    )
    if ano_inicial < ANO_QUEBRA_SCN <= ano_final:
        frase += (
            f" O período atravessa {ANO_QUEBRA_SCN}: os níveis de antes e depois não são comparáveis, "
            "e a diferença não é só desindustrialização."
        )
    elif diferenca < 0:
        frase += " A meta 9.2 do ODS 9 pede o movimento contrário."
    return frase


def insight_panorama(trimestral: pd.DataFrame, subsetores: pd.DataFrame) -> str | None:
    """Panorama setorial: o peso da transformação no PIB e na indústria, ao lado dos serviços."""
    if trimestral.empty or subsetores.empty:
        return None
    transformacao = participacao_transformacao(trimestral, subsetores)
    setores = participacao_setorial(trimestral)
    if transformacao.get("pct_pib") is None or setores.empty:
        return None
    janela = periodos_sidra(trimestral)
    periodo = (
        f"No acumulado de {janela['rotulo_inicio']} a {janela['rotulo_fim']}"
        if janela["inicio"]
        else "No acumulado dos últimos quatro trimestres"
    )
    frase = f"{periodo}, a indústria de transformação respondeu por {numero(transformacao['pct_pib'], 1)}% do PIB"
    if transformacao.get("pct_industria") is not None:
        frase += f" e por {numero(transformacao['pct_industria'], 1)}% da indústria"
    servicos = setores.loc[setores["setor"] == "Serviços", "pct_pib"].dropna()
    if not servicos.empty:
        frase += f"; os serviços responderam por {numero(servicos.iloc[0], 1)}% do PIB"
    return frase + "."


def insight_comparacao(wb: pd.DataFrame) -> str | None:
    """Comparação internacional: o Brasil entre os países da tela, no ano mais recente com dado dele."""
    if wb.empty:
        return None
    dados = wb[wb["indicator.id"] == INDICADOR_WB].copy()
    dados["value"] = pd.to_numeric(dados["value"], errors="coerce")
    dados["date"] = pd.to_numeric(dados["date"], errors="coerce")
    com_valor = dados.dropna(subset=["value", "date"])
    if com_valor.empty:
        return None
    brasil = com_valor[com_valor["country.id"] == "BRA"]
    ano = int((brasil if not brasil.empty else com_valor)["date"].max())
    no_ano = com_valor[com_valor["date"] == ano].sort_values("value", ascending=False)
    maior, menor = no_ano.iloc[0], no_ano.iloc[-1]
    quantos = len(no_ano)
    if brasil.empty:
        if quantos == 1:
            frase = f"Em {ano}, {maior['country.value']} teve {numero(maior['value'])}% do PIB na transformação."
        else:
            frase = (
                f"Em {ano}, o maior peso da transformação entre os países da tela foi o de "
                f"{maior['country.value']} ({numero(maior['value'])}% do PIB) e o menor, o de "
                f"{menor['country.value']} ({numero(menor['value'])}%)."
            )
    else:
        valor = float(no_ano.loc[no_ano["country.id"] == "BRA", "value"].iloc[0])
        frase = f"Em {ano}, a indústria de transformação respondeu por {numero(valor)}% do PIB no Brasil"
        if quantos == 1:
            frase += "; nenhum outro país da tela tem dado nesse ano."
        else:
            posicao = int((no_ano["value"] > valor).sum()) + 1
            frase += f", a {posicao}ª posição entre os {quantos} países da tela com dado nesse ano."
            if posicao > 1:
                frase += f" O maior valor foi o de {maior['country.value']} ({numero(maior['value'])}%)."
    sem_dado = sorted(set(dados["country.value"]) - set(no_ano["country.value"]))
    if sem_dado:
        frase += f" Sem dado em {ano}: {', '.join(sem_dado)}."
    return frase
