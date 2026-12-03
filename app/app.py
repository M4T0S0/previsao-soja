"""Previsão do preço médio da soja para o próximo mês."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

RAIZ = Path(__file__).resolve().parents[1]
RESULTS = RAIZ / "results"
sys.path.insert(0, str(RAIZ / "src"))
from soja import ao_vivo  # noqa: E402
BUSHELS_POR_T = 1000 / 27.2155
SACA_KG = 60
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
         "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
REPOSITORIO = "https://github.com/M4T0S0/previsao-soja"
FATORES = {
    "fim_do_mes": "Como o mês terminou em Chicago",
    "preco_recente": "Tendência recente do preço",
    "sazonalidade": "Época do ano",
    "enso": "El Niño / La Niña",
    "fundos": "Posição dos grandes fundos",
}

st.set_page_config(page_title="Previsão do preço da soja", page_icon="🌱", layout="centered")

# paleta: neutros cinza + um acento verde (Tailwind gray / emerald), uma para cada tema
ESCURO = st.context.theme.type == "dark"
if ESCURO:
    VERDE, VERDE_FAIXA = "#10b981", "rgba(16,185,129,0.22)"
    TEXTO, SUAVE, LINHA, BORDA, CARTAO, SELO = "#e5e7eb", "#9ca3af", "#374151", "#262a31", "#1a1d23", "#d1d5db"
    OK_TXT, OK_BG, ALERTA_TXT, ALERTA_BG = "#6ee7b7", "rgba(16,185,129,0.14)", "#fcd34d", "rgba(245,158,11,0.14)"
else:
    VERDE, VERDE_FAIXA = "#047857", "rgba(4,120,87,0.15)"
    TEXTO, SUAVE, LINHA, BORDA, CARTAO, SELO = "#111827", "#6b7280", "#d1d5db", "#e5e7eb", "#ffffff", "#374151"
    OK_TXT, OK_BG, ALERTA_TXT, ALERTA_BG = "#065f46", "#d1fae5", "#92400e", "#fef3c7"

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, .stCaption {{ font-family: 'Inter', sans-serif; }}
.block-container {{ padding-top: 3rem; max-width: 760px; }}
header[data-testid="stHeader"] {{ background: transparent; }}
.titulo {{ color: {TEXTO}; font-size: 1.875rem; font-weight: 700; letter-spacing: -.02em; margin: 0 0 .25rem; }}
.sub {{ color: {SUAVE}; font-size: .875rem; margin-bottom: 1rem; }}
.cartao {{ background: {CARTAO}; border: 1px solid {BORDA}; border-radius: .75rem; padding: 1.75rem 2rem;
           box-shadow: 0 1px 2px rgba(17,24,39,.04); }}
.rotulo {{ color: {SUAVE}; font-size: .875rem; }}
.valor {{ color: {TEXTO}; font-size: 3rem; font-weight: 700; letter-spacing: -.03em; line-height: 1.1;
          font-variant-numeric: tabular-nums; margin: .25rem 0 .5rem; }}
.valor small {{ font-size: 1.125rem; font-weight: 500; color: {SUAVE}; letter-spacing: 0; }}
.outra {{ color: {SUAVE}; font-size: 1rem; margin: -.25rem 0 .75rem; font-variant-numeric: tabular-nums; }}
.variacao {{ display: inline-block; font-size: .875rem; font-weight: 500; padding: .125rem .625rem; border-radius: 999px;
             color: {SELO}; background: {BORDA}; }}
.faixa {{ color: {TEXTO}; font-size: 1rem; margin-top: 1.25rem; }}
.barra {{ position: relative; height: .5rem; border-radius: 999px; background: {BORDA}; margin: 1rem 0 .5rem; }}
.barra .faixa-v {{ position: absolute; top: 0; bottom: 0; border-radius: 999px; background: {VERDE_FAIXA}; }}
.barra .ponto {{ position: absolute; top: 50%; width: .875rem; height: .875rem; border-radius: 50%;
                 transform: translate(-50%, -50%); background: {VERDE}; box-shadow: 0 0 0 3px {CARTAO}; }}
.extremos {{ position: relative; height: 1.25rem; color: {SUAVE}; font-size: .8125rem; font-variant-numeric: tabular-nums; }}
.extremos span {{ position: absolute; transform: translateX(-50%); white-space: nowrap; }}
.nota {{ color: {SUAVE}; font-size: .8125rem; margin-top: .75rem; }}
.linha {{ display: flex; gap: 1rem; margin: 1rem 0; }}
.mini {{ flex: 1; background: {CARTAO}; border: 1px solid {BORDA}; border-radius: .75rem; padding: 1rem 1.25rem; }}
.mini .num {{ color: {TEXTO}; font-size: 1.25rem; font-weight: 600; font-variant-numeric: tabular-nums; }}
.mini small {{ display: block; color: {SUAVE}; font-size: .8125rem; margin-top: .25rem; }}
.pilha {{ display: flex; flex-direction: column; gap: 1rem; margin-bottom: 2rem; }}
.bloco {{ background: {CARTAO}; border: 1px solid {BORDA}; border-radius: .75rem; padding: 1rem 1.25rem;
          color: {TEXTO}; font-size: .9375rem; }}
.bloco .topo {{ display: flex; justify-content: space-between; align-items: center; gap: .75rem; margin-bottom: .75rem; }}
.bloco .topo b {{ font-weight: 600; }}
.chip {{ font-size: .75rem; font-weight: 600; padding: .125rem .625rem; border-radius: 999px; white-space: nowrap; }}
.trio {{ display: flex; gap: 2rem; }}
.trio div {{ color: {SUAVE}; font-size: .8125rem; }}
.trio b {{ display: block; color: {TEXTO}; font-size: 1.125rem; font-weight: 600; font-variant-numeric: tabular-nums; }}
.fator {{ display: grid; grid-template-columns: 1fr 10rem 3.75rem; align-items: center; gap: .75rem; padding: .375rem 0; }}
.fator .eixo {{ position: relative; height: .5rem; background: {BORDA}; border-radius: 999px; }}
.fator .eixo i {{ position: absolute; top: 0; bottom: 0; border-radius: 999px; background: {VERDE}; }}
.fator .eixo::after {{ content: ""; position: absolute; left: 50%; top: -3px; bottom: -3px; width: 1px; background: {SUAVE}; }}
.fator span:last-child {{ text-align: right; font-weight: 600; font-variant-numeric: tabular-nums; }}
.pontos {{ display: flex; justify-content: space-between; margin: .25rem 0 .5rem; }}
.pontos div {{ display: flex; flex-direction: column; align-items: center; gap: .25rem; color: {SUAVE}; font-size: .6875rem; }}
.pontos i {{ width: .875rem; height: .875rem; border-radius: 50%; }}
.pontos div {{ position: relative; cursor: pointer; outline: none; padding: .25rem; border-radius: .375rem; }}
.pontos div:hover, .pontos div:focus {{ background: {BORDA}; }}
.pontos .dica {{ display: none; position: absolute; top: calc(100% + .25rem); left: 50%; transform: translateX(-50%);
                 background: {TEXTO}; color: {CARTAO}; font-size: .75rem; line-height: 1.35; padding: .375rem .5rem;
                 border-radius: .375rem; white-space: nowrap; z-index: 5; text-align: left; }}
.pontos .dica.esq {{ left: 0; transform: none; }}
.pontos .dica.dir {{ left: auto; right: 0; transform: none; }}
.pontos div:hover .dica, .pontos div:focus .dica {{ display: block; }}
.alerta {{ background: {ALERTA_BG}; color: {ALERTA_TXT}; border-radius: .75rem; padding: .875rem 1.25rem; margin-bottom: 1rem;
           font-size: .9375rem; }}
.legenda {{ color: {SUAVE}; font-size: .8125rem; }}
.aviso {{ color: {SUAVE}; font-size: .8125rem; margin: 1rem 0 1.5rem; }}
.creditos {{ color: {SUAVE}; font-size: .8125rem; border-top: 1px solid {BORDA}; padding-top: 1rem; line-height: 1.6; }}
.creditos b {{ color: {TEXTO}; font-weight: 600; }}
.creditos a {{ color: {VERDE}; text-decoration: none; }}
div[data-testid="stSegmentedControl"] {{ margin-bottom: .25rem; }}
@media (max-width: 640px) {{
  .block-container {{ padding-top: 2rem; }}
  .titulo {{ font-size: 1.5rem; }}
  .valor {{ font-size: 2.5rem; }}
  .cartao {{ padding: 1.25rem; }}
  .linha {{ gap: .75rem; }}
  .mini {{ padding: .875rem 1rem; }}
  .trio {{ gap: 1.25rem; }}
  .fator {{ grid-template-columns: 1fr 4.5rem 3.5rem; gap: .5rem; font-size: .875rem; }}
}}
h3 {{ font-size: 1.125rem !important; font-weight: 600 !important; color: {TEXTO}; }}
</style>
""", unsafe_allow_html=True)


def mes(periodo: pd.Period) -> str:
    return MESES[periodo.month - 1]


def mes_curto(periodo: pd.Period) -> str:
    return f"{mes(periodo)[:3]}/{periodo.year % 100:02d}"


def usd(valor: float) -> str:
    return "US$ " + f"{valor:,.0f}".replace(",", ".")


def pct(valor: float) -> str:
    return f"{valor:.1%}".replace(".", ",")


def sinal(valor: float) -> str:
    return ("+" if valor >= 0 else "−") + pct(abs(valor))


def brl(valor: float) -> str:
    return "R$ " + f"{valor:,.2f}".replace(",", "x").replace(".", ",").replace("x", ".")


def saca(usd_t: float) -> float:
    """US$/t para R$ por saca de 60 kg, com o dólar do dia."""
    return usd_t * dolar[0] * SACA_KG / 1000


def valor(usd_t: float) -> str:
    """Preço na unidade escolhida no topo da página."""
    return brl(saca(usd_t)) if em_reais else usd(usd_t)


def outra(usd_t: float) -> str:
    """O mesmo preço na outra unidade, para aparecer pequeno embaixo."""
    if em_reais:
        return f"≈ {usd(usd_t)}/t"
    return f"≈ {brl(saca(usd_t))}/saca" if dolar else ""


def pos(v, lo, hi):
    """Posição de um valor numa barra horizontal, em % da largura."""
    return f"{(v - lo) / (hi - lo) * 100:.1f}%"


@st.cache_data
def carregar():
    previsao = json.loads((RESULTS / "08_modelo_final" / "previsao.json").read_text())
    tabela = pd.read_csv(RESULTS / "05_tabela" / "tabela_mensal.csv", index_col="mes")
    tabela.index = pd.PeriodIndex(tabela.index, freq="M")
    teste = pd.read_csv(RESULTS / "07_modelos" / "previsoes.csv").query("modelo == 'ridge' and periodo == 'teste'").copy()
    teste["mes"] = pd.PeriodIndex(teste["mes"], freq="M")
    resumo = pd.read_csv(RESULTS / "07_modelos" / "resumo.csv").query("modelo == 'ridge' and periodo == 'teste'").iloc[0]
    return previsao, tabela, teste.set_index("mes"), resumo


@st.cache_data(ttl=6 * 3600, show_spinner="Buscando os dados de hoje no FMI, na NOAA, na CFTC e em Chicago. "
                                          "Na primeira visita isso pode levar alguns segundos...")
def previsao_ao_vivo():
    """Previsão com os dados de hoje (FRED, NOAA, CFTC e Yahoo). Devolve None se alguma fonte falhar."""
    try:
        previsao, preco = ao_vivo.baixar_e_prever()
        return previsao, preco, pd.Timestamp.today().date()
    except Exception:
        return None


@st.cache_data(ttl=3600)
def cotacao_hoje():
    """Último fechamento do contrato de Chicago (ZS=F) em US$/t, ou None se o Yahoo não responder."""
    try:
        import yfinance as yf
        fech = yf.download("ZS=F", period="5d", progress=False, auto_adjust=False)["Close"].dropna()
        fech = fech.iloc[:, 0] if isinstance(fech, pd.DataFrame) else fech
        return float(fech.iloc[-1]) / 100 * BUSHELS_POR_T, fech.index[-1].date()
    except Exception:
        return None


@st.cache_data(ttl=6 * 3600)
def dolar_hoje():
    """Último dólar PTAX de venda do Banco Central (série 1 do SGS), ou None se a API não responder."""
    try:
        import requests
        url = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.1/dados/ultimos/1?formato=json"
        ultimo = requests.get(url, timeout=10).json()[-1]
        return float(ultimo["valor"]), pd.to_datetime(ultimo["data"], dayfirst=True).date()
    except Exception:
        return None


def estilo(fig, altura):
    fig.update_layout(height=altura, margin=dict(l=0, r=0, t=10, b=0), plot_bgcolor="rgba(0,0,0,0)",
                      paper_bgcolor="rgba(0,0,0,0)", font=dict(family="Inter, sans-serif", color=SUAVE, size=12),
                      showlegend=False, hoverlabel=dict(bgcolor=CARTAO, font_color=TEXTO, bordercolor=LINHA))
    fig.update_xaxes(showgrid=False, linecolor=LINHA, ticks="")
    fig.update_yaxes(gridcolor=BORDA, zeroline=False, ticksuffix="  ")
    return fig


previsao, tabela, teste, resumo = carregar()
modelo = ao_vivo.carregar_modelo()
config_08 = json.loads((RESULTS / "08_modelo_final" / "config.json").read_text())
preco = tabela["preco_usd_t"]
ao_vivo_ok = previsao_ao_vivo()
if ao_vivo_ok:  # se alguma fonte estiver fora do ar, fico com a última previsão salva na etapa 08
    previsao, preco, atualizado = ao_vivo_ok
mes_base, mes_prev = pd.Period(previsao["mes_base"], "M"), pd.Period(previsao["mes_previsto"], "M")
atual, prevista = previsao["preco_atual"], previsao["preco_previsto"]
a80, b80 = previsao["faixas"]["80%"]
var = prevista / atual - 1
# sem dados ao vivo, a previsão salva pode ser de um mês que já passou: aviso em vez de fingir que é atual
vencida = not ao_vivo_ok and mes_prev < pd.Timestamp.today().to_period("M")
dolar = dolar_hoje()
cotacao = cotacao_hoje()

# 1. topo: título, data e a unidade em que os preços aparecem
titulo = "Última previsão salva" if vencida else f"Quanto a soja deve custar em {mes(mes_prev)}?"
subtitulo = "Preço internacional, média do mês" + (f" · atualizado em {atualizado:%d/%m/%Y}" if ao_vivo_ok else "")
st.markdown(f'<div class="titulo">{titulo}</div><div class="sub">{subtitulo}</div>', unsafe_allow_html=True)
em_reais = False
if dolar:  # sem o dólar do dia não dá para converter, então o seletor só aparece quando ele existe
    # a unidade fica no link (?unidade=reais), assim dá para mandar o app já aberto em reais
    opcoes = {"dolar": "US$ por tonelada", "reais": "R$ por saca de 60 kg"}
    # o valor inicial vai uma vez só para o session_state: se o default mudasse a cada clique,
    # o Streamlit recriaria o seletor e o primeiro clique se perderia
    if "unidade" not in st.session_state:
        st.session_state.unidade = opcoes.get(st.query_params.get("unidade"), opcoes["dolar"])
        st.session_state.unidade_anterior = st.session_state.unidade

    def manter_uma_opcao():
        """Clicar de novo na opção já marcada desmarcaria tudo: nesse caso, volto para a anterior."""
        if st.session_state.unidade is None:
            st.session_state.unidade = st.session_state.unidade_anterior
        st.session_state.unidade_anterior = st.session_state.unidade

    escolha = st.segmented_control("Unidade", list(opcoes.values()), key="unidade", on_change=manter_uma_opcao,
                                   label_visibility="collapsed")
    em_reais = escolha == opcoes["reais"]
    st.query_params["unidade"] = "reais" if em_reais else "dolar"
unidade = "por saca" if em_reais else "por tonelada"

# 2. a resposta: o preço previsto e a faixa provável
aviso_vencida = (f'<div class="alerta"><b>Sem dados de hoje.</b> Não consegui acessar as fontes agora. Abaixo está a última '
                 f'previsão salva, para {mes(mes_prev)} de {mes_prev.year}, um mês que já terminou. '
                 f'Tente de novo mais tarde.</div>') if vencida else ""
lo, hi = a80 - (b80 - a80) * 0.35, b80 + (b80 - a80) * 0.35  # a barra tem uma folga dos dois lados da faixa
barra = (f'<div class="barra"><div class="faixa-v" style="left:{pos(a80, lo, hi)};right:calc(100% - {pos(b80, lo, hi)})"></div>'
         f'<div class="ponto" style="left:{pos(prevista, lo, hi)}"></div></div>'
         f'<div class="extremos"><span style="left:{pos(a80, lo, hi)}">{valor(a80)}</span>'
         f'<span style="left:{pos(prevista, lo, hi)};color:{VERDE};font-weight:600">{valor(prevista)}</span>'
         f'<span style="left:{pos(b80, lo, hi)}">{valor(b80)}</span></div>')
st.markdown(f"""
{aviso_vencida}
<div class="cartao">
  <div class="rotulo">Preço médio previsto para {mes(mes_prev)} de {mes_prev.year}</div>
  <div class="valor">{valor(prevista)} <small>{unidade}</small></div>
  <div class="outra">{outra(prevista)}</div>
  <span class="variacao">{'▲' if var >= 0 else '▼'} {pct(abs(var))} em relação a {mes(mes_base)}</span>
  <div class="faixa">Faixa provável</div>
  {barra}
  <div class="nota">Nos {len(teste) // 12} anos em que testei o modelo, o preço real ficou numa faixa assim em 8 de cada 10 meses.</div>
</div>
""", unsafe_allow_html=True)

# 3. referência: a média do mês base e o último fechamento em Chicago
quando = f"Fechamento de {cotacao[1]:%d/%m}" if cotacao else "Último fechamento"
st.markdown(f"""
<div class="linha">
  <div class="mini"><div class="rotulo">Média de {mes(mes_base)}</div><div class="num">{valor(atual)}</div><small>{outra(atual)}</small></div>
  <div class="mini"><div class="rotulo">{quando}</div><div class="num">{valor(cotacao[0]) if cotacao else "indisponível"}</div>
    <small>{outra(cotacao[0]) if cotacao else ""}</small></div>
</div>
""", unsafe_allow_html=True)

# 4. contexto: últimos 2 anos e a previsão
st.markdown("### Últimos 2 anos e a previsão")
hist = preco.loc[mes_base - 23:mes_base]
x0, x1 = mes_base.to_timestamp(), mes_prev.to_timestamp()
fig = go.Figure()
fig.add_trace(go.Scatter(x=[x0, x1, x1, x0], y=[atual, b80, a80, atual], mode="lines", fill="toself",
                         fillcolor=VERDE_FAIXA, line=dict(width=0), hoverinfo="skip"))
fig.add_trace(go.Scatter(x=hist.index.to_timestamp(), y=hist, mode="lines", line=dict(color=TEXTO, width=2),
                         customdata=[mes_curto(m) for m in hist.index],
                         hovertemplate="%{customdata} · <b>US$ %{y:.0f}</b><extra></extra>"))
fig.add_trace(go.Scatter(x=[x0, x1], y=[atual, prevista], mode="lines", line=dict(color=VERDE, width=2, dash="dot"),
                         hoverinfo="skip"))
fig.add_trace(go.Scatter(x=[x1], y=[prevista], mode="markers", marker=dict(size=10, color=VERDE),
                         error_y=dict(type="data", symmetric=False, array=[b80 - prevista], arrayminus=[prevista - a80],
                                      color=VERDE, thickness=2, width=6),
                         hovertemplate=f"previsão para {mes_curto(mes_prev)} · <b>US$ %{{y:.0f}}</b><br>"
                                       f"faixa provável: {usd(a80)} a {usd(b80)}<extra></extra>"))
fig.add_annotation(x=x1, y=b80, text=f"<b>{prevista:.0f}</b>", showarrow=False, yanchor="bottom", yshift=6,
                   font=dict(color=VERDE, size=13))
ticks = pd.period_range(hist.index[0], mes_prev, freq="M")[::6]
fig.update_xaxes(range=[hist.index[0].to_timestamp(), (mes_prev + 3).to_timestamp()], tickvals=ticks.to_timestamp(),
                 ticktext=[mes_curto(t) for t in ticks])
aviso_dolar = " · fica em dólar para não misturar o câmbio de épocas diferentes" if em_reais else ""
st.markdown(f'<div class="legenda">US$ por tonelada · a faixa verde é onde o preço deve ficar{aviso_dolar}</div>',
            unsafe_allow_html=True)
st.plotly_chart(estilo(fig, 320), width="stretch", config={"displayModeBar": False})

# 5. por que o modelo acha isso, como foi o mês passado e os acertos recentes
blocos = []
fatores = previsao.get("fatores")
if fatores is None and mes_base in tabela.index:  # a previsão salva não guardou os fatores: refaço a conta
    fatores = ao_vivo.contribuicoes(tabela.loc[mes_base], modelo)
if fatores:
    principais = sorted(fatores.items(), key=lambda kv: -abs(kv[1]))[:3]
    escala = max(abs(v) for _, v in principais) * 2.2
    linhas = ""
    for nome, v in principais:
        esq = pos(min(v, 0), -escala, escala)
        larg = f"{abs(v) / (2 * escala) * 100:.1f}%"
        linhas += (f'<div class="fator"><span>{FATORES[nome]}</span><div class="eixo"><i style="left:{esq};width:{larg}"></i></div>'
                   f'<span>{sinal(np.expm1(v))}</span></div>')
    blocos.append(f"""
<div class="bloco">
  <div class="topo"><b>O que mais pesou nesta previsão</b></div>
  {linhas}
  <div class="nota">Quanto cada fator empurra o preço para cima (+) ou para baixo (−) em relação à média de {mes(mes_base)}.</div>
</div>""")

passado = previsao.get("mes_passado")
if passado:
    m = pd.Period(passado["mes"], "M")
    erro = passado["real"] / passado["previsto"] - 1
    a, b = passado["faixa_80"]
    chip = (f'<span class="chip" style="color:{OK_TXT};background:{OK_BG}">Dentro da faixa</span>' if a <= passado["real"] <= b else
            f'<span class="chip" style="color:{ALERTA_TXT};background:{ALERTA_BG}">Fora da faixa</span>')
    blocos.append(f"""
<div class="bloco">
  <div class="topo"><b>Como foi em {mes(m)}</b>{chip}</div>
  <div class="trio">
    <div>Previ<b>{usd(passado['previsto'])}</b></div>
    <div>Foi<b>{usd(passado['real'])}</b></div>
    <div>Diferença<b>{sinal(erro)}</b></div>
  </div>
  {'<div class="nota">Em US$ por tonelada, porque o dólar de hoje não é o dólar de ' + mes(m) + '.</div>' if em_reais else ''}
</div>""")

# acertos: as previsões do teste (etapa 07) e, depois dele, as do modelo final, cada uma com a faixa de 80%
base_teste = tabela.loc[teste.index, "preco_usd_t"]
real_teste = base_teste * np.exp(teste["alvo"])
prev_teste = base_teste * np.exp(teste["previsao"])
e_lo, e_hi = modelo["faixas"]["80%"]
dentro_teste = (real_teste >= base_teste * np.exp(teste["previsao"] + e_lo)) & (real_teste <= base_teste * np.exp(teste["previsao"] + e_hi))
acertos = pd.DataFrame({"previsto": prev_teste.to_numpy(), "real": real_teste.to_numpy(), "ok": dentro_teste.to_numpy()},
                       index=teste.index + 1)  # indexado pelo mês previsto
depois = [r for r in previsao.get("recentes", []) if pd.Period(r["mes"], "M") > acertos.index[-1]]
for r in depois:
    a, b = r["faixa_80"]
    acertos.loc[pd.Period(r["mes"], "M")] = [r["previsto"], r["real"], a <= r["real"] <= b]
ultimos = acertos.iloc[-12:]
pontos = "".join(
    f'<div tabindex="0"><i style="background:{VERDE if r.ok else "transparent"};border:2px solid {VERDE if r.ok else ALERTA_TXT}"></i>'
    f'{mes(m)[:1].upper()}<span class="dica {"esq" if n < 2 else "dir" if n > 9 else ""}">'
    f'<b>{mes_curto(m)}</b><br>previ {usd(r.previsto)}<br>foi {usd(r.real)}</span></div>'
    for n, (m, r) in enumerate(ultimos.iterrows()))
fim_teste = teste.index[-1] + 1
if depois:
    treino = pd.Period(config_08["meses_treino"][1], "M") + 1  # último mês previsto que entrou no treino do modelo final
    origem = (f"Até {mes_curto(fim_teste)}, são as previsões do teste. Depois, são do modelo final"
              + (f" ({mes_curto(fim_teste + 1)} a {mes_curto(treino)} já estavam nos dados de treino dele)." if treino > fim_teste else "."))
else:
    origem = "São as previsões do teste."
blocos.append(f"""
<div class="bloco">
  <div class="topo"><b>Acertos nos últimos 12 meses</b>
    <span class="chip" style="color:{SELO};background:{BORDA}">{int(ultimos["ok"].sum())} de 12 na faixa</span></div>
  <div class="pontos">{pontos}</div>
  <div class="nota">De {mes_curto(ultimos.index[0])} a {mes_curto(ultimos.index[-1])}.
    Bolinha cheia: o preço real ficou dentro da faixa. Vazia: ficou fora. Toque numa bolinha para ver os valores. {origem}
    No teste inteiro, foram {int(dentro_teste.sum())} de {len(dentro_teste)} meses.</div>
</div>""")
st.markdown(f'<div class="pilha">{"".join(blocos)}</div>', unsafe_allow_html=True)

# 6. para quem quer saber mais
meses_chicago = previsao.get("meses_de_chicago", [])
with st.expander("Como a previsão é feita"):
    st.markdown(f"""
Todo mês, o modelo olha para o preço recente da soja, como o mês terminou na bolsa de Chicago,
o fenômeno El Niño e as apostas dos grandes fundos, e estima a média do mês seguinte.

Testei o modelo nos últimos {len(teste) // 12} anos, sempre prevendo só com o que se sabia na época.
Em média, ele errou **{pct(np.expm1(resumo['mae']))}** do preço.
""")
    if str(mes_base) in meses_chicago:
        st.markdown(f"""
A média de {mes(mes_base)} ainda não foi publicada pelo FMI, que costuma atrasar uns 20 dias.
Por isso usei a média diária de Chicago no lugar. Nos meus testes, as duas séries diferem só 0,13% em média.
""")
    st.markdown(f'<div class="legenda"><span style="color:{TEXTO}">●</span> preço real &nbsp;&nbsp; '
                f'<span style="color:{VERDE}">●</span> previsto</div>', unsafe_allow_html=True)
    x = (teste.index + 1).to_timestamp()
    comp = go.Figure([
        go.Scatter(x=x, y=real_teste, line=dict(color=TEXTO, width=1.5), hovertemplate="real: US$ %{y:.0f}<extra></extra>"),
        go.Scatter(x=x, y=prev_teste, line=dict(color=VERDE, width=1.5), hovertemplate="previsto: US$ %{y:.0f}<extra></extra>"),
    ])
    comp.update_xaxes(tickformat="%Y")
    st.plotly_chart(estilo(comp, 260), width="stretch", config={"displayModeBar": False})

    st.markdown("""
**O que significa cada coisa**

- **Chicago:** a bolsa americana (CBOT) onde se negocia o contrato de soja mais usado no mundo. O fechamento é o preço do último pregão.
- **FMI:** o Fundo Monetário Internacional publica todo mês o preço médio internacional da soja. É essa série que o modelo prevê.
- **Faixa provável:** o intervalo em que o preço real caiu em 8 de cada 10 meses do teste. Fora dela não é impossível, só menos comum.
- **Por que a média do mês:** contratos e planejamento usam a média. Prever o preço de um dia específico não funcionou melhor do que repetir o preço de ontem.
- **El Niño / La Niña:** aquecimento ou resfriamento do Oceano Pacífico, que muda as chuvas nas regiões produtoras.
- **Grandes fundos:** quanto os fundos especulativos estão apostando na alta ou na queda em Chicago, segundo o relatório semanal da CFTC.
""")

    historico = pd.DataFrame({"mes": preco.index.astype(str), "preco_usd_t": preco.round(2).to_numpy()})
    linha_prev = pd.DataFrame([{"mes_previsto": str(mes_prev), "preco_previsto_usd_t": round(prevista, 2),
                                "faixa_80_min": round(a80, 2), "faixa_80_max": round(b80, 2),
                                "mes_base": str(mes_base), "media_mes_base_usd_t": round(atual, 2)}])
    col1, col2 = st.columns(2)
    # ; e vírgula decimal para abrir direto no Excel em português
    col1.download_button("Baixar histórico (CSV)", historico.to_csv(index=False, sep=";", decimal=","),
                         "soja_historico.csv", "text/csv", width="stretch")
    col2.download_button("Baixar previsão (CSV)", linha_prev.to_csv(index=False, sep=";", decimal=","),
                         "soja_previsao.csv", "text/csv", width="stretch")

cambio = (f" Valores em reais com o dólar PTAX de {brl(dolar[0])} ({dolar[1]:%d/%m}), sem frete nem prêmio de porto."
          if dolar else "")
fmi_ate = max(m for m in preco.index if str(m) not in meses_chicago)
fontes = f" Dados mais recentes: FMI até {mes_curto(fmi_ate)}" + (f", Chicago até {cotacao[1]:%d/%m}." if cotacao else ".")
st.markdown(f'<div class="aviso">Feito para ajudar a planejar compras, vendas e contratos pela média do mês. '
            f'Não é recomendação de investimento.{cambio}{fontes}</div>', unsafe_allow_html=True)
st.markdown(f"""
<div class="creditos">
  Feito por <b>Matheus Leineker Stanula</b> · orientação do Prof. Dr. Luiz Fernando Puttow Southier<br>
  Oficina de Projetos em Ciência de Dados e IA · UTFPR · <a href="{REPOSITORIO}" target="_blank">código no GitHub</a><br>
  Baseado no artigo do Prof. Dr. Jefferson Tales Oliva e colegas, <a href="https://doi.org/10.1109/ACCESS.2025.3577087" target="_blank"><i>The Use of LSTM Models to Estimate Soybean Pricing</i></a> (IEEE Access, 2025)<br>
  Agradecimento ao Prof. Dr. Ives Rene Venturini Pola, que me orientou no TCC, trabalho que também ajudou neste projeto
</div>
""", unsafe_allow_html=True)
