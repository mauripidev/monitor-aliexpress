import os
from urllib.parse import urlencode

LABELS = {"target": "Alvo atingido", "new_low": "Novo mínimo",
          "drop": "Queda de preço", "restock": "Voltou ao estoque"}


def money(value):
    return "indisponível" if value is None else f"US$ {value:.2f}".replace(".", ",")


def render(product, analysis, reasons):
    sku = product["sku_id"]
    pct = analysis.get("discount_pct")
    days = analysis.get("windows", {}).get("30", {}).get("days")
    lines = ["[SIMULAÇÃO] " + " · ".join(LABELS[r] for r in reasons),
             f"{product['title'] or product['external_id']} · {sku or 'anúncio'}",
             f"Preço ({analysis['mode']}): {money(analysis['current'])}",
             f"Referência: {money(analysis.get('reference'))}",
             f"Mínimo anterior: {money(analysis.get('previous_min'))}"]
    if analysis.get("current_brl") is not None:
        lines.append(f"Equivalente: R$ {analysis['current_brl']:.2f} · dólar a R$ {analysis['brl_per_usd']:f}".replace(".", ","))
    if "target" in reasons:
        lines.append("Alvo: " + money(analysis["target_price"]))
    if pct is not None:
        lines.append(f"Desconto: {pct:.2f}%".replace(".", ","))
        lines.append("Economia: " + money(max(0, analysis["savings"])))
    if days is not None:
        lines.append(f"Cobertura: {days}/30 dias")
    if analysis.get("recent_spike"):
        lines.append("Alta recente antes da queda.")
    costs = {"shipping_price": "frete", "tax_amount": "impostos"}
    if analysis["unknown_costs"]:
        lines.append("Custos desconhecidos: " + ", ".join(costs[k] for k in analysis["unknown_costs"]))
    if product["url"]:
        lines.append(product["url"])
    base = os.getenv("MONITOR_BASE_URL", "").rstrip("/")
    if base:
        query = "?" + urlencode({"sku_id": sku}) if sku else ""
        lines.append(f"{base}/products/{product['product_id']}/analysis{query}")
    return "\n".join(lines)


def simulate(message):
    """Validate the local preview without making network requests."""
    if not message or len(message) > 4096:
        raise ValueError("Mensagem inválida")


def telegram_request(message):
    """Build a Telegram request for an injected sender. Never log the token."""
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat:
        raise ValueError("Configure o bot e o destino do Telegram.")
    simulate(message)
    return f"https://api.telegram.org/bot{token}/sendMessage", {"chat_id": chat, "text": message}
