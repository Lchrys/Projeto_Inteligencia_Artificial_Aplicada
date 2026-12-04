from pathlib import Path

import pandas as pd
import streamlit as st

from cliente_api import garantir_api, obter, quadro, legenda_origem
from dados import ANO_QUEBRA_SCN, CODIGO_IPEA, fatos_resumo, serie_transformacao
from insights import numero
from interface import configurar_pagina, faixa_ciclo, grafico_linha, sobre_os_dados

ARQ_ODS9_IMG = Path(__file__).resolve().parent / "assets" / "ods9.webp"

# O painel sobe a API junto, se ela for local e ainda não estiver no ar (a primeira abertura leva uns 20 s a mais).
garantir_api()


def _fallback_serie() -> dict:
    return {"dados": serie_transformacao().to_dict(orient="records")}


def mostrar_inicio() -> None:
    configurar_pagina("Monitor Brasileiro de Desindustrialização")

    col_tit, col_img = st.columns((4, 1), vertical_alignment="center")
    with col_tit:
        st.title("Monitor Brasileiro de Desindustrialização")
        st.caption(
            "Participação da indústria de transformação no PIB "
            "(ODS 9, indicador 9.2.1)"
        )
    with col_img:
        if ARQ_ODS9_IMG.exists():
            st.image(str(ARQ_ODS9_IMG), width=120)

    col_problema, col_objetivo = st.columns(2)
    with col_problema:
        st.subheader("Problema")
        st.markdown(
            "A indústria de transformação perde participação no PIB brasileiro "
            "há décadas, movimento que a literatura chama de "
            "desindustrialização (Tregenna, 2009; Oreiro e Feijó, 2010). O "
            "resultado é menos emprego formal e de maior produtividade e menos "
            "capacidade de inovar e de exportar bens sofisticados. A evidência "
            "oficial existe, mas fica dispersa entre bases estatísticas e "
            "relatórios."
        )
    with col_objetivo:
        st.subheader("Objetivo")
        st.markdown(
            "- Reunir num só painel as séries oficiais do indicador 9.2.1 da "
            "ONU: IBGE/SIDRA, Ipeadata e World Bank.\n"
            "- Isolar a transformação do agregado industrial, que pode se "
            "sustentar na extrativa e na construção enquanto a manufatura "
            "recua.\n"
            "- Comparar o Brasil com outros países e registrar fonte, código "
            "da série e data de extração."
        )

    st.caption(
        "ODS 9, meta 9.2 | pilar Social do ESG | público: gestores de política "
        "industrial, federações, pesquisadores e áreas de ESG."
    )

    st.subheader("A trajetória brasileira")

    try:
        fatos, origem = obter("/fatos/resumo", fallback=fatos_resumo)
        payload_serie, origem_serie = obter(
            "/serie/transformacao", fallback=_fallback_serie
        )
    except Exception as exc:
        st.error(f"Falha no Ipeadata: {exc}")
        fatos, origem, payload_serie, origem_serie = {}, "leitura direta", {}, "leitura direta"

    serie = quadro(payload_serie)
    if not serie.empty and "ano" in serie.columns and "valor" in serie.columns:
        serie["ano"] = pd.to_numeric(serie["ano"], errors="coerce")
        serie["valor"] = pd.to_numeric(serie["valor"], errors="coerce")
        serie = serie.dropna().sort_values("ano")

    bloco = fatos.get("serie") if isinstance(fatos, dict) else None
    if bloco:
        c1, c2, c3 = st.columns(3)
        c1.metric(
            f"Transformação no PIB ({int(bloco['ultimo_ano'])})",
            f"{numero(bloco['ultimo_valor'], 1)}%",
        )
        if "variacao_desde_1995" in bloco:
            c2.metric(
                f"Variação desde {ANO_QUEBRA_SCN}",
                f"{bloco['variacao_desde_1995']:+.1f} p.p.".replace(".", ",", 1),
            )
        c3.metric("Máximo do período", f"{numero(bloco['maximo'], 1)}%")

    if not serie.empty:
        comparavel = serie[serie["ano"] >= ANO_QUEBRA_SCN]
        if comparavel.empty:
            comparavel = serie
        grafico_linha(comparavel[["ano", "valor"]])
        st.caption(
            f"Série {CODIGO_IPEA} (Ipeadata, preços correntes), "
            f"de {ANO_QUEBRA_SCN} em diante, quando os níveis das Contas "
            "Nacionais passam a ser comparáveis."
        )

    origem_pagina = origem if origem == origem_serie else f"{origem}; série: {origem_serie}"
    legenda_origem(origem_pagina)

    sobre_os_dados(
        "**Indústria** (código 90691 no SIDRA) é o agregado, que inclui "
        "extrativa, construção e utilities. **Transformação** (90693) é a "
        "manufatura, objeto da desindustrialização na literatura.\n\n"
        "As séries do SIDRA e do Ipeadata estão a preços correntes: a "
        "participação no PIB também se move quando muda o preço relativo "
        "dos setores, e não apenas o volume produzido.\n\n"
        "Os números desta página vêm de GET /fatos/resumo e o gráfico de "
        "GET /serie/transformacao quando a API está no ar."
    )

    st.subheader("Do dado ao insight")
    faixa_ciclo()

    st.subheader("Páginas do painel")

    atalhos = [
        (panorama, "PIB dos últimos quatro trimestres, com a transformação isolada."),
        (historico, "Série anual do Ipeadata, no maior período disponível."),
        (internacional, "World Bank, a partir do CSV enviado pelo usuário."),
        (ods9, "Texto do Ipea, nuvem de palavras, frequência e corpus."),
        (fontes, "Links oficiais, hierarquia das fontes, ressalvas, critérios de sucesso (inclusive os do chat) e API local."),
    ]

    for comeco in (0, 3):
        fatia = atalhos[comeco:comeco + 3]
        colunas = st.columns(len(fatia))
        for col, (pagina, descricao) in zip(colunas, fatia):
            with col:
                st.page_link(pagina, width="stretch")
                st.caption(descricao)


inicio = st.Page(mostrar_inicio, title="Início", default=True)
panorama = st.Page("pages/1_Panorama_setorial.py", title="SIDRA (Panorama Setorial)")
historico = st.Page("pages/2_Serie_historica.py", title="IPEA (Série Histórica)")
internacional = st.Page(
    "pages/3_Comparacao_internacional.py", title="Comparação Internacional"
)
ods9 = st.Page("pages/4_Corpus_e_resumos.py", title="Corpus e resumos")
fontes = st.Page("pages/5_Fontes_e_metodo.py", title="Fontes e método")

pg = st.navigation(
    {
        "Painel": [inicio, panorama, historico, internacional],
        "Contexto": [ods9],
        "Método": [fontes],
    }
)
pg.run()
