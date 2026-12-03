"""Previsão do próximo mês com dados baixados na hora, usada pelo app.

Monta as 13 features do modelo final só para os meses recentes e aplica os coeficientes
salvos na etapa 08. A conta é a mesma do pipeline (padronização + Ridge), feita à mão
para o app não depender da versão do scikit-learn.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import config, dados, features

PASTA_MODELO = Path(__file__).resolve().parents[2] / "results" / "08_modelo_final"
PASTA_07 = Path(__file__).resolve().parents[2] / "results" / "07_modelos"


def carregar_modelo(pasta: Path = PASTA_MODELO) -> dict:
    coef = pd.read_csv(pasta / "coeficientes.csv").set_index("feature")
    cfg = json.loads((pasta / "config.json").read_text())
    return {"coef": coef, "intercepto": cfg["intercepto"], "faixas": cfg["faixas_erro_log"], "colunas": cfg["colunas"]}


def montar_tabela(preco: pd.Series, oni: pd.Series, cot: pd.DataFrame, diario: pd.Series) -> pd.DataFrame:
    """Mesmas features das etapas 01, 02 e 04, uma linha por mês do preço do FMI."""
    tabela = pd.concat([
        preco.rename("preco_usd_t"),
        features.features_preco(preco),
        features.features_sazonalidade(preco.index),
        features.features_enso(oni),
        features.features_fundos(cot),
        features.features_fim_do_mes(diario),
    ], axis=1)
    return tabela.loc[:preco.index[-1]]


def completar_com_chicago(preco: pd.Series, diario: pd.Series, hoje: pd.Timestamp) -> tuple[pd.Series, list[str]]:
    """Meses já encerrados que o FMI ainda não publicou viram a média diária de Chicago.

    Na etapa 10 vi que as duas séries diferem só 0,13% em média, bem abaixo do erro do modelo.
    O mês corrente fica de fora, porque ainda não terminou.
    """
    mensal = (diario / 100 * config.BUSHELS_POR_T).groupby(diario.index.to_period("M")).mean()
    faltam = mensal[(mensal.index > preco.index[-1]) & (mensal.index < hoje.to_period("M"))]
    return pd.concat([preco, faltam.rename(preco.name)]), [str(m) for m in faltam.index]


# grupos de features que aparecem no app como "o que puxou a previsão"
GRUPOS = {
    "fim_vs_media": "fim_do_mes", "ultima_semana": "fim_do_mes",
    "dlog_preco": "preco_recente", "dlog_preco_lag1": "preco_recente", "tendencia_3m": "preco_recente",
    "mes_sin": "sazonalidade", "mes_cos": "sazonalidade",
    "oni": "enso", "oni_lag2": "enso", "oni_lag8": "enso", "oni_var3": "enso",
    "fundos_liquido": "fundos", "fundos_var": "fundos",
}


def contribuicoes(linha: pd.Series, modelo: dict) -> dict:
    """Quanto cada grupo de features empurrou a variação prevista (em log).

    No Ridge padronizado, a parte de cada feature é coeficiente × (x − média) / desvio.
    O fim_vs_media também entra inteiro, porque o modelo prevê só o que vai além dele.
    Somando os grupos e o intercepto, dá exatamente a variação prevista.
    """
    colunas = modelo["colunas"]
    coef = modelo["coef"].loc[colunas]
    x = linha[colunas].astype(float)
    parte = coef["coeficiente"] * (x - coef["media"]) / coef["desvio_padrao"]
    parte["fim_vs_media"] += x["fim_vs_media"]
    return {g: float(parte[[c for c in colunas if GRUPOS[c] == g]].sum()) for g in dict.fromkeys(GRUPOS.values())}


def prever(tabela: pd.DataFrame, modelo: dict) -> dict:
    """Previsão da média do mês seguinte ao último mês da tabela com todas as features."""
    colunas = modelo["colunas"]
    completos = tabela[colunas].dropna()
    mes_base = completos.index[-1]
    coef = modelo["coef"].loc[colunas]
    x = completos.loc[mes_base].to_numpy(float)
    desvio = modelo["intercepto"] + float(np.sum(coef["coeficiente"] * (x - coef["media"]) / coef["desvio_padrao"]))
    variacao = float(tabela.at[mes_base, "fim_vs_media"]) + desvio
    preco_atual = float(tabela.at[mes_base, "preco_usd_t"])
    return {
        "mes_base": str(mes_base), "mes_previsto": str(mes_base + 1), "preco_atual": preco_atual,
        "variacao_log": variacao, "preco_previsto": float(preco_atual * np.exp(variacao)),
        "preco_ultimo_dia": float(preco_atual * np.exp(tabela.at[mes_base, "fim_vs_media"])),
        "faixas": {n: [float(preco_atual * np.exp(variacao + e)) for e in f] for n, f in modelo["faixas"].items()},
        "fatores": contribuicoes(completos.loc[mes_base], modelo),
    }


def baixar_e_prever(modelo: dict | None = None) -> tuple[dict, pd.Series]:
    """Baixa só o necessário (preço e ONI completos, fundos e preço diário do último ano e meio) e prevê.

    O mês base é sempre o último mês encerrado: se o FMI ainda não publicou, uso a média de Chicago.
    """
    modelo = modelo or carregar_modelo()
    hoje = pd.Timestamp.today()
    oni = dados.baixar_oni()
    cot = dados.baixar_cot(ate=hoje.year, desde=hoje.year - 1)
    diario = dados.baixar_soja_diaria(desde=f"{hoje.year - 1}-01-01")
    diario.index = pd.to_datetime(diario.index).tz_localize(None)
    preco, de_chicago = completar_com_chicago(dados.baixar_preco(), diario, hoje)
    if oni.index[-1] == preco.index[-1] - 1:  # o ONI do último mês ainda não saiu: repito o do mês anterior
        oni = pd.concat([oni, pd.Series([oni.iloc[-1]], index=[preco.index[-1]], name=oni.name)])
    tabela = montar_tabela(preco, oni, cot, diario)
    previsao = prever(tabela, modelo)
    previsao["meses_de_chicago"] = de_chicago
    # o que o modelo teria previsto em cada mês depois do fim do teste, para comparar com o que aconteceu
    previsao["recentes"] = recentes(tabela, modelo)
    previsao["mes_passado"] = previsao["recentes"][-1]
    return previsao, preco


def recentes(tabela: pd.DataFrame, modelo: dict) -> list[dict]:
    """Previsão × real para os meses entre o fim do teste da etapa 07 e o mês base atual."""
    teste_fim = pd.Period(json.loads((PASTA_07 / "config.json").read_text())["teste_fim"], "M")
    base_atual = tabela[modelo["colunas"]].dropna().index[-1]
    saida = []
    for b in pd.period_range(teste_fim + 1, base_atual - 1, freq="M"):
        p = prever(tabela.loc[:b], modelo)
        saida.append({"mes": str(b + 1), "previsto": p["preco_previsto"],
                      "real": float(tabela.at[b + 1, "preco_usd_t"]), "faixa_80": p["faixas"]["80%"]})
    return saida
