import re
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.clients.demo import lookup
from app.repositories.products import Products

Priority = Literal["baixa", "normal", "alta", "campanha"]
Mode = Literal["item", "total"]
Price = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=4)]


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_price: Price | None = None
    priority: Priority = "normal"
    price_mode: Mode = "item"


class Registration(Settings):
    product: str = Field(max_length=2048)
    sku_id: str | None = None

    @field_validator("product")
    @classmethod
    def extract_id(cls, value):
        match = re.fullmatch(
            r"(?:https://(?:[a-z0-9-]+\.)*aliexpress\.com/item/([1-9][0-9]{0,29})"
            r"\.html(?:[?#]\S*)?|([1-9][0-9]{0,29}))", value.strip(), re.I | re.ASCII)
        if not match:
            raise ValueError("Informe um ID ou URL HTTPS de produto do AliExpress.")
        return match[1] or match[2]


class Changes(Settings):
    alerts_enabled: bool = True
    active: bool = True


class Product(Changes):
    legacy_target_brl: Decimal | None
    image_url: str | None
    store_id: str | None
    id: int
    external_id: str
    title: str | None
    url: str | None
    source: str
    sku_ids: list[str] | None


def repository(request: Request):
    return request.app.state.products


Repo = Annotated[Products, Depends(repository)]
router = APIRouter(prefix="/products")


def required(row):
    if row is None:
        raise HTTPException(404, "Produto não encontrado.")
    return row


@router.post("", response_model=Product, status_code=201)
def register(data: Registration, response: Response, repo: Repo):
    external_id = data.product
    row = repo.find(external_id=external_id)
    if row is None:
        try:
            metadata = required(lookup(external_id))
        except TimeoutError:
            raise HTTPException(503, "Catálogo temporariamente indisponível.") from None
        if data.sku_id is not None and data.sku_id not in metadata["skus"]:
            raise HTTPException(422, "SKU indisponível.")
        values = data.model_dump(exclude={"product", "sku_id"})
        values.update(external_id=external_id, title=metadata["title"], source="demo",
                      url=f"https://www.aliexpress.com/item/{external_id}.html")
        row, created = repo.create(values, data.sku_id)
        if created:
            return dict_for_api(row)
    if data.sku_id and data.sku_id not in (row["sku_ids"] or []):
        raise HTTPException(409, "Produto já cadastrado com outra seleção de SKU.")
    response.status_code = 200
    return dict_for_api(row)


def dict_for_api(row):
    return {name: row[name] for name in Product.model_fields}


@router.get("", response_model=list[Product])
def products(repo: Repo, active: bool | None = None):
    return [dict_for_api(row) for row in repo.list(active)]


@router.get("/{pid}", response_model=Product)
def get_product(pid: int, repo: Repo):
    return dict_for_api(required(repo.find(id=pid)))


@router.patch("/{pid}", response_model=Product)
def change(pid: int, data: Changes, repo: Repo):
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(422, "Informe uma alteração.")
    return dict_for_api(required(repo.update(pid, changes)))
