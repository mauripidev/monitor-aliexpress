import os
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
BASE = os.getenv("DASHBOARD_API_URL", "http://127.0.0.1:8000")
LOCAL = ZoneInfo("America/Sao_Paulo")
st.set_page_config(page_title="Radar de preços", page_icon="📉", layout="wide")
st.markdown("""<style>
.block-container{padding-top:3rem;max-width:1450px}
[data-testid=stMetric]{border:1px solid #879ca640;border-radius:14px;padding:14px 18px}
[data-testid=stMetricValue]{font-weight:650}
h1,h2,h3{letter-spacing:-.035em}
</style>""", unsafe_allow_html=True)


def api(path, method="GET", **kwargs):
    res = client.request(method, path, **kwargs)
    if res.status_code == 404 and path.endswith(("/analysis", "/history")):
        return None
    if 400 <= res.status_code < 500:
        detail = res.json().get("detail")
        st.warning(detail if isinstance(detail, str) else "Confira o ID, a URL e o preço informado.")
        st.stop()
    res.raise_for_status()
    return res.json()


def money(value, symbol="US$"):
    if value is None:
        return "—"
    return symbol + " " + f"{Decimal(value):,.2f}".translate(str.maketrans(",.", ".,"))


def pct(a):
    return Decimal(a["discount_pct"]) if a.get("discount_pct") is not None else None


def stale(p, a):
    if not a.get("as_of"):
        return False
    minutes = {"baixa": 360, "normal": 30, "alta": 10, "campanha": 5}[p["priority"]]
    return datetime.now(LOCAL) - datetime.fromisoformat(a["as_of"]) > timedelta(minutes=2*minutes)


def chart(points, a):
    period = st.radio("Período", ["7 dias", "30 dias", "90 dias", "Completo"],
                      index=1, horizontal=True)
    end = datetime.fromisoformat(points[-1]["time"])
    if period != "Completo":
        start = end.date() - timedelta(days=int(period.split()[0])-1)
        points = [p for p in points if datetime.fromisoformat(p["time"]).date() >= start]
    fig = go.Figure()
    for key, label, color in [("price", "Preço", "#008873"), ("reference", "Mediana 30d", "#8071d9")]:
        fig.add_scatter(x=[p["time"] for p in points],
                        y=[float(p[key]) if p[key] else None for p in points],
                        name=label, mode="lines+markers" if len(points)<60 else "lines",
                        line=dict(color=color, width=2.5, dash="solid" if key=="price" else "dot"))
    promos = [p for p in points if p["promotion"]]
    if promos:
        fig.add_scatter(x=[p["time"] for p in promos], y=[float(p["price"]) for p in promos],
                        name="Promoção", mode="markers", marker=dict(color="#e88c25", size=9))
    if a.get("minimum"):
        fig.add_hline(y=float(a["minimum"]), line_dash="dash", line_color="#8599a9",
                      annotation_text="Mínimo histórico")
    fig.update_layout(height=340, margin=dict(l=5,r=10,t=35,b=10),
                      legend=dict(orientation="h", y=1.15), hovermode="x unified",
                      yaxis_tickprefix="US$ ", separators=",.")
    st.plotly_chart(fig, width="stretch")


def panel():
    with st.sidebar:
        st.caption("ALIEXPRESS   /   BRASIL")
        st.header("Cotação do dólar")
        with st.form("exchange", clear_on_submit=True):
            raw = st.text_input("Reais por US$ 1", placeholder="Ex.: 5,25")
            if st.form_submit_button("Salvar cotação", width="stretch"):
                value = raw.strip().replace(",", ".")
                import re
                if re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,6})?", value) and Decimal(value)>0:
                    api("/exchange-rates", "POST", json={"brl_per_usd":value})
                    st.success("Cotação registrada.")
                else:
                    st.warning("Use um valor positivo com até seis casas decimais.")
        rates = api("/exchange-rates")
        if rates:
            def rate_label(row):
                return row["brl_per_usd"].rstrip("0").rstrip(".").replace(".", ",")
            st.metric("US$ 1 equivale a", "R$ " + rate_label(rates[0]))
            with st.expander("Histórico de cotações"):
                for row in rates:
                    when = datetime.fromisoformat(row["created_at"]).astimezone(LOCAL)
                    st.text(f"{when:%d/%m/%Y %H:%M}   R$ {rate_label(row)}")
        else:
            st.caption("Salve uma cotação para ver os preços em reais.")
        st.divider()
        st.header("Novo produto")
        with st.form("add"):
            code = st.text_input("ID ou URL do produto", placeholder="1001")
            sku = st.text_input("SKU opcional", placeholder="azul ou verde para 1001")
            goal = st.number_input("Alvo em US$ · opcional", min_value=0.01, value=None)
            if st.form_submit_button("Cadastrar", type="primary", width="stretch"):
                added = api("/products", "POST", json=dict(product=code, sku_id=sku or None,
                                                            target_price=goal))
                st.session_state["focus"] = (added["id"], (added["sku_ids"] or [None])[0])
                st.success("Produto localizado no cadastro.")
        if st.button("Coletar preços agora", width="stretch"):
            status = api("/collections/demo", "POST")["status"]
            st.info({"ok":"Coleta concluída.", "empty":"Nenhum produto ativo.",
                     "busy":"Coleta em andamento."}.get(status, "Verifique a coleta."))
        st.button("Atualizar painel", width="stretch")
        st.caption("Simulação local · Sem compras ou envios externos")
    st.caption("MONITORAMENTO   /   USD     •     DADOS SIMULADOS")
    st.title("Radar de preços")
    products = [p for p in api("/products") if p["source"] == "demo"]
    if not products:
        st.info("Cadastre um produto na barra lateral e colete o primeiro preço.")
        return
    data = {}
    for p in products:
        for sku in p["sku_ids"] or [None]:
            params = {"sku_id":sku} if sku else {}
            a = api(f"/products/{p['id']}/analysis", params=params) or {}
            data[p["id"],sku] = (p,a)
    active = [a for p,a in data.values() if p["active"] and not stale(p,a)
              and a.get("confirmation") != "pending"]
    metrics = [("Produtos ativos",sum(p["active"] for p in products)),
               ("Em queda",sum((pct(a) or 0)>0 for a in active)),
               ("Ofertas",sum("drop" in a["reasons"] for a in active if a)),
               ("Novos mínimos",sum("new_low" in a["reasons"] for a in active if a))]
    for col,(label,value) in zip(st.columns(4),metrics):
        col.metric(label,value)
    st.caption("Indicadores por série ativa. Preços desatualizados e quedas em confirmação ficam fora das contagens de preço.")
    left,right = st.columns([3,1])
    term = left.text_input("Pesquisar", placeholder="Nome, ID ou SKU").casefold()
    scope = right.selectbox("Exibir", ["Todos","Ativos","Ofertas","Pausados"])
    keys = [k for k,(p,a) in data.items()
            if term in f"{p['title']} {p['external_id']} {k[1] or ''}".casefold()
            and (scope=="Todos" or scope=="Ativos" and p["active"]
                 or scope=="Pausados" and not p["active"]
                 or scope=="Ofertas" and p["active"] and not stale(p,a) and "drop" in a.get("reasons",[]))]
    if not keys:
        st.info("Nenhum resultado com estes filtros.")
        return
    keys.sort(key=lambda k: pct(data[k][1]) if pct(data[k][1]) is not None else Decimal("-Infinity"),
              reverse=True)
    def name(k):
        p = data[k][0]
        return f"{p['title'] or p['external_id']} · {k[1] or 'Anúncio'}"
    ranking = []
    for k in keys:
        p,a = data[k]
        state = ("Pausado" if not p["active"] else "Desatualizado" if stale(p,a)
                 else "Confirmando" if a.get("confirmation")=="pending"
                 else a.get("classification") or {"insufficient":"Histórico curto",
                      "no_price":"Sem preço"}.get(a.get("status"),"Sem coleta"))
        ranking.append({"Produto":name(k), "Atual":money(a.get("current")),
                        "Em reais":money(a.get("current_brl"), "R$"),
                        "Referência":money(a.get("reference")),
                        "Desconto":str(pct(a)).replace(".",",")+"%" if pct(a) is not None else "—",
                        "Situação":state})
    st.subheader("Ranking por desconto")
    st.dataframe(ranking, hide_index=True, width="stretch")
    focus = st.session_state.pop("focus",None)
    key = st.selectbox("Detalhar produto", keys, format_func=name,
                       index=keys.index(focus) if focus in keys else 0)
    p,a = data[key]
    path = f"/products/{p['id']}"
    if a.get("current") is not None:
        usd_col, brl_col = st.columns(2)
        usd_col.metric("Preço em dólar", money(a["current"]))
        brl_col.metric("Em reais pela última cotação", money(a["current_brl"], "R$"))
    if p.get("legacy_target_brl") and not p["target_price"]:
        st.info("Alvo anterior em reais: " + money(p["legacy_target_brl"], "R$") +
                ". Defina um novo alvo em US$ para receber alertas de preço-alvo.")
    if p["image_url"]:
        st.image(p["image_url"],width=96)
    st.caption(f"Loja {p['store_id'] or 'não informada'} · {key[1] or 'Mínimo do anúncio, sem SKU'} · {p['price_mode']}")
    if p["url"]:
        st.link_button("Ver anúncio ↗",p["url"])
    if not a:
        st.info("Sem histórico. Use Coletar preços agora.")
    else:
        when = datetime.fromisoformat(a["as_of"]).astimezone(LOCAL)
        st.caption(f"Última coleta · {when:%d/%m/%Y %H:%M} · São Paulo")
        if stale(p,a):
            st.warning("Coleta desatualizada.")
        if a["status"] in ("preliminary","insufficient","no_price"):
            st.info({"preliminary":"Análise preliminar", "insufficient":"Menos de 7 dias válidos",
                     "no_price":"Preço indisponível nesta modalidade"}[a["status"]])
        if a["unknown_costs"]:
            st.caption("Custos desconhecidos · "+", ".join("frete" if c=="shipping_price" else "impostos" for c in a["unknown_costs"]))
        points = api(path+"/history",params={"sku_id":key[1]} if key[1] else {})
        if points:
            chart(points,a)
    with st.form(f"settings-{p['id']}"):
        st.subheader("Monitoramento")
        target = st.number_input("Preço-alvo em US$",value=float(p["target_price"]) if p["target_price"] else None,
                                 min_value=0.0001,format="%.4f")
        enabled = st.toggle("Produto ativo",p["active"])
        alerts = st.toggle("Alertas simulados",p["alerts_enabled"])
        if st.form_submit_button("Salvar alterações"):
            api(path,"PATCH",json=dict(active=enabled,alerts_enabled=alerts,target_price=target))
            st.session_state["focus"]=key
            st.rerun()
    with st.expander("Alertas recentes"):
        events = [x for x in api("/alerts") if x["product_id"]==p["id"]]
        if not events:
            st.caption("Nenhum alerta para este produto.")
        for event in events:
            st.text(event["message"])


try:
    with httpx.Client(base_url=BASE,timeout=30) as client:
        panel()
except httpx.HTTPError:
    st.error("API indisponível. Verifique o servidor e use Atualizar painel.")
