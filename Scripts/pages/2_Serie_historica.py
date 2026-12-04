import pandas as pd
import streamlit as st

from chat_pagina import chat_da_pagina, insight_da_pagina
from cliente_api import obter, quadro, legenda_origem
from contextos import contexto_serie
from dados import ANO_QUEBRA_SCN, CODIGO_IPEA, data_consulta, serie_transformacao
from insights import insight_serie
from interface import (
    aviso_quebra,
    botao_download,
    configurar_pagina,
    grafico_linha,
    metrica_completude,
    sobre_os_dados,
)

configurar_pagina("IPEA (Série Histórica)")

st.title("IPEA (Série Histórica)")
st.caption(
    "Qual foi a trajetória da indústria de transformação no PIB brasileiro "
    "no maior período disponível."
)
sobre_os_dados(
    f"Ipeadata, série {CODIGO_IPEA} (PIB - indústria - transformação - "
    "preços correntes, % PIB), compilada do IBGE/SCN Anual via ipeadatapy. "
    "É o indicador 9.2.1 da ONU, não uma fonte independente do IBGE. "
    "A página consome GET /serie/transformacao quando a API está no ar."
)
topo = st.empty()  # o insight da página, preenchido depois que os dados chegam


def _fallback_serie() -> dict:
    return {"dados": serie_transformacao().to_dict(orient="records")}


try:
    payload, origem = obter("/serie/transformacao", fallback=_fallback_serie)
except Exception as exc:
    st.error(f"Falha no Ipeadata: {exc}")
    payload, origem = {"dados": []}, "leitura direta"

serie = quadro(payload)
if not serie.empty and "ano" in serie.columns:
    serie["ano"] = pd.to_numeric(serie["ano"], errors="coerce")
    serie["valor"] = pd.to_numeric(serie.get("valor"), errors="coerce")
    serie = serie.dropna(subset=["ano"]).sort_values("ano")

intervalo = None  # o assistente vê o que a tela mostra: o recorte do slider

if not serie.empty:
    anos = serie["ano"].dropna()
    minimo, maximo = int(anos.min()), int(anos.max())
    inicio_padrao = (
        max(minimo, ANO_QUEBRA_SCN) if maximo >= ANO_QUEBRA_SCN else minimo
    )
    if inicio_padrao > maximo:
        inicio_padrao = minimo
    intervalo = st.slider(
        "Anos (Ipeadata)",
        min_value=minimo,
        max_value=maximo,
        value=(inicio_padrao, maximo),
        format="%d",
        key="filtro_ipea",
    )
    st.caption(
        "A série completa continua disponível no slider. "
        f"Só de {ANO_QUEBRA_SCN} em diante os níveis são comparáveis."
    )
    aviso_quebra(intervalo[0], intervalo[1])
    anos_com_valor = serie.loc[serie["valor"].notna(), "ano"]
    serie = serie[
        (serie["ano"] >= intervalo[0]) & (serie["ano"] <= intervalo[1])
    ]
    if "valor" in serie.columns:
        grafico_linha(serie[["ano", "valor"]])
        metrica_completude(
            serie["valor"],
            anos=anos_com_valor,
            inicio=intervalo[0],
            fim=intervalo[1],
        )

legenda_origem(origem)

visivel = serie.copy()
if "ano" in visivel.columns:
    visivel["ano"] = visivel["ano"].astype("Int64").astype(str)
st.dataframe(visivel, hide_index=True, width="stretch")
botao_download(
    visivel,
    "ipeadata.csv",
    "dl_ipea",
    fonte="Ipeadata",
    codigo_serie=CODIGO_IPEA,
    data_extracao=data_consulta(),
)

if not serie.empty and "valor" in serie.columns:
    contexto = contexto_serie(serie.dropna(subset=["valor"]), intervalo)
    chat_da_pagina(
        "serie",
        contexto,
        sugestoes=(
            "A indústria de transformação perdeu participação no PIB desde 1995?",
            "Qual foi o maior valor da série e em que ano?",
            "Qual era o valor em 2010?",
        ),
    )
    insight_da_pagina(topo, insight_serie(serie), contexto)
