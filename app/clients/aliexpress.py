import hashlib
import hmac
import re
import time
from decimal import Decimal, InvalidOperation

import httpx

URL = "https://api-sg.aliexpress.com/sync"
METHOD = "aliexpress.affiliate.productdetail.get"


def parameters(env, ids):
    if not ids or not all(re.fullmatch("[0-9]+", i) for i in ids):
        raise ValueError("Informe IDs numéricos separados por vírgula.")
    data = dict(method=METHOD, app_key=env["ALIEXPRESS_APP_KEY"],
                timestamp=str(time.time_ns() // 1_000_000),
                sign_method="sha256", format="json", product_ids=",".join(ids),
                country=env.get("ALIEXPRESS_COUNTRY", "BR"),
                target_currency=env.get("ALIEXPRESS_CURRENCY", "USD"),
                target_language=env.get("ALIEXPRESS_LANGUAGE", "PT"))
    if env.get("ALIEXPRESS_TRACKING_ID"):
        data["tracking_id"] = env["ALIEXPRESS_TRACKING_ID"]
    payload = "".join(k + data[k] for k in sorted(data))
    secret = env["ALIEXPRESS_APP_SECRET"].encode()
    data["sign"] = hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest().upper()
    return data


def consult(client, env, ids):
    data = parameters(env, ids)
    response = client.post(URL, data=data)
    response.raise_for_status()
    body = response.json(parse_float=Decimal)
    if "error_response" in body:
        raise ValueError("API recusou a consulta. Verifique acesso e assinatura.")
    result = body[METHOD.replace(".", "_") + "_response"]["resp_result"]
    if str(result["resp_code"]) != "200":
        raise ValueError("Consulta sem sucesso na API de afiliados.")
    products = result["result"]["products"]["product"]
    rows = {}
    for item in products:
        pid = str(item["product_id"])
        if pid not in ids:
            continue
        currency = item.get("target_sale_price_currency")
        try:
            price = Decimal(str(item.get("target_sale_price")))
        except InvalidOperation:
            price = None
        valid = (currency == data["target_currency"] and price is not None
                 and price.is_finite() and price > 0)
        rows[pid] = {
            "preco_anuncio": str(price) if valid else None,
            "moeda": currency,
            "campos_disponiveis": sorted(item),
        }
    return {pid: rows.get(pid, {"erro": "ausente"}) for pid in ids}
