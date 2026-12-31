import httpx
import pytest

from app.clients.aliexpress import consult, parameters

ENV = {"ALIEXPRESS_APP_KEY": "test", "ALIEXPRESS_APP_SECRET": "private"}


@pytest.mark.parametrize("price,currency,expected", [
    ("19.90", "USD", "19.90"), ("0", "USD", None), ("NaN", "USD", None),
    ("5", "BRL", None), (None, "USD", None),
])
def test_probe(price, currency, expected):
    def respond(request):
        assert b"private" not in request.content
        assert b"sign=" in request.content and b"country=BR" in request.content
        item = dict(product_id=1, target_sale_price=price,
                    target_sale_price_currency=currency)
        result = dict(resp_code=200, result={"products": {"product": [item]}})
        return httpx.Response(200, json={
            "aliexpress_affiliate_productdetail_get_response": {"resp_result": result}})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        rows = consult(client, ENV, ["1", "2"])
    assert rows["1"]["preco_anuncio"] == expected
    assert rows["2"]["erro"] == "ausente"


def test_invalid_id():
    with pytest.raises(ValueError):
        parameters(ENV, ["abc"])


def test_api_error():
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json={"error_response": {}}))
    with httpx.Client(transport=transport) as client, pytest.raises(ValueError, match="recusou"):
        consult(client, ENV, ["1"])
