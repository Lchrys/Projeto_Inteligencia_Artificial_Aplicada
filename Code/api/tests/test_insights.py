"""Testes do insight que as páginas mostram ao abrir (TP5): as frases calculadas e o comentário da IA.

Sem rede nem chave: as frases usam quadros pequenos, e a chamada a POST /chat é substituída por um falso.
"""

import unittest
from unittest import mock

import pandas as pd

from Code.api import _paths  # noqa: F401  (põe Scripts/ no sys.path, para importar insights e chat_pagina)
from Code.api.models import MAX_CARACTERES_PERGUNTA
from Code.api.tests.test_assistente import sidra_falso
import chat_pagina
import cliente_api
import insights
from nucleo import INDICADOR_WB


def serie(valores: dict) -> pd.DataFrame:
    return pd.DataFrame({"ano": list(valores), "valor": list(valores.values())})


def banco(linhas: list[tuple]) -> pd.DataFrame:
    nomes = {"BRA": "Brazil", "CHN": "China", "USA": "United States"}
    return pd.DataFrame(
        [
            {"country.id": p, "country.value": nomes[p], "indicator.id": INDICADOR_WB, "date": ano, "value": valor}
            for p, ano, valor in linhas
        ]
    )


class InsightDaSerie(unittest.TestCase):
    def test_queda_com_valores_maximo_e_meta(self) -> None:
        frase = insights.insight_serie(serie({1995: 16.81, 2004: 17.79, 2025: 11.77}))
        self.assertIn("passou de 16,81% para 11,77% do PIB (uma queda de 5,04 p.p.).", frase)
        self.assertIn("O maior valor do período foi 17,79%, em 2004.", frase)
        self.assertIn("meta 9.2", frase)

    def test_alta_nao_cita_a_meta(self) -> None:
        frase = insights.insight_serie(serie({2020: 10.69, 2023: 13.25}))
        self.assertIn("uma alta de 2,56 p.p.", frase)
        self.assertNotIn("meta 9.2", frase)

    def test_periodo_que_atravessa_1995_avisa(self) -> None:
        frase = insights.insight_serie(serie({1980: 33.2, 2025: 11.77}))
        self.assertIn("atravessa 1995", frase)
        self.assertNotIn("meta 9.2", frase)

    def test_um_ano_so(self) -> None:
        self.assertEqual(
            insights.insight_serie(serie({2010: 14.97})),
            "Em 2010, a indústria de transformação respondia por 14,97% do PIB.",
        )

    def test_sem_valor_nao_ha_frase_e_o_ano_sem_valor_e_ignorado(self) -> None:
        self.assertIsNone(insights.insight_serie(pd.DataFrame()))
        self.assertIsNone(insights.insight_serie(serie({2025: None})))
        self.assertIn("2010 e 2011", insights.insight_serie(serie({2010: 14.97, 2011: 13.86, 2012: None})))


class InsightDoPanorama(unittest.TestCase):
    def test_transformacao_no_pib_na_industria_e_servicos(self) -> None:
        trimestral, subsetores = sidra_falso()
        frase = insights.insight_panorama(trimestral, subsetores)
        # PIB 100, indústria 30, serviços 50, transformação 15
        self.assertIn("respondeu por 15,0% do PIB e por 50,0% da indústria", frase)
        self.assertIn("os serviços responderam por 50,0% do PIB", frase)
        self.assertIn("1º trimestre 2026", frase)

    def test_sem_dados_nao_ha_frase(self) -> None:
        trimestral, subsetores = sidra_falso()
        self.assertIsNone(insights.insight_panorama(pd.DataFrame(), subsetores))
        self.assertIsNone(insights.insight_panorama(trimestral, pd.DataFrame()))


class InsightDaComparacao(unittest.TestCase):
    def test_posicao_do_brasil_no_ano_mais_recente_dele_e_quem_nao_tem_dado(self) -> None:
        wb = banco([("BRA", 2024, 12.11), ("CHN", 2024, 24.84), ("USA", 2021, 10.53), ("CHN", 2025, 24.73)])
        frase = insights.insight_comparacao(wb)
        self.assertIn("Em 2024, a indústria de transformação respondeu por 12,11% do PIB no Brasil", frase)
        self.assertIn("a 2ª posição entre os 2 países", frase)
        self.assertIn("O maior valor foi o de China (24,84%).", frase)
        self.assertIn("Sem dado em 2024: United States.", frase)

    def test_brasil_em_primeiro_e_sozinho(self) -> None:
        primeiro = insights.insight_comparacao(banco([("BRA", 2020, 20.0), ("USA", 2020, 10.0)]))
        self.assertIn("a 1ª posição entre os 2 países", primeiro)
        self.assertNotIn("O maior valor foi", primeiro)
        sozinho = insights.insight_comparacao(banco([("BRA", 1990, 22.83), ("CHN", 1990, None)]))
        self.assertIn("nenhum outro país da tela tem dado", sozinho)

    def test_sem_o_brasil_mostra_maior_e_menor(self) -> None:
        frase = insights.insight_comparacao(banco([("CHN", 2024, 24.84), ("USA", 2024, 10.0)]))
        self.assertIn("China (24,84% do PIB) e o menor, o de United States (10,00%)", frase)

    def test_sem_o_indicador_da_meta_ou_sem_valor_nao_ha_frase(self) -> None:
        outro = banco([("BRA", 2024, 1.0)]).assign(**{"indicator.id": "OUTRO"})
        self.assertIsNone(insights.insight_comparacao(outro))
        self.assertIsNone(insights.insight_comparacao(banco([("BRA", 2024, None)])))
        self.assertIsNone(insights.insight_comparacao(pd.DataFrame()))


class ComentarioDaIA(unittest.TestCase):
    def setUp(self) -> None:
        chat_pagina._comentario.clear()
        self.addCleanup(chat_pagina._comentario.clear)

    def test_pede_pela_rota_do_chat_sem_historico_e_guarda_em_cache(self) -> None:
        resultado = {"resposta": "Caiu.", "motor": "m"}
        with mock.patch.object(chat_pagina, "conversar", return_value=resultado) as pela_api:
            self.assertEqual(chat_pagina.comentario_ia("contexto A"), (resultado, ""))
            chat_pagina.comentario_ia("contexto A")
        pela_api.assert_called_once_with(chat_pagina.PERGUNTA_INSIGHT, [], "contexto A")

    def test_a_pergunta_cabe_no_limite_da_api(self) -> None:
        self.assertLessEqual(len(chat_pagina.PERGUNTA_INSIGHT), MAX_CARACTERES_PERGUNTA)

    def test_falha_vira_motivo_e_nao_fica_em_cache(self) -> None:
        falha = cliente_api.ErroApi(429, "Limite de uso esgotado.")
        with mock.patch.object(chat_pagina, "conversar", side_effect=falha):
            self.assertEqual(chat_pagina.comentario_ia("contexto B"), (None, "Limite de uso esgotado."))
        with mock.patch.object(chat_pagina, "conversar", return_value={"resposta": "ok"}):
            self.assertEqual(chat_pagina.comentario_ia("contexto B"), ({"resposta": "ok"}, ""))

    def test_api_fora_do_ar(self) -> None:
        with mock.patch.object(chat_pagina, "conversar", side_effect=cliente_api.ApiForaDoAr()):
            self.assertEqual(chat_pagina.comentario_ia("contexto C"), (None, "a API não está no ar."))


if __name__ == "__main__":
    unittest.main()
