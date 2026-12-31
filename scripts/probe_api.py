import json
import os
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

from app.clients.aliexpress import consult


def main():
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    missing = [name for name in ("ALIEXPRESS_APP_KEY", "ALIEXPRESS_APP_SECRET")
               if not os.getenv(name, "").strip()]
    if missing:
        print("Configure no .env:", ", ".join(missing))
        return 2
    raw = sys.argv[1:] or [os.getenv("ALIEXPRESS_PRODUCT_IDS", "")]
    ids = [i.strip() for arg in raw for i in arg.split(",")]
    try:
        with httpx.Client(timeout=15) as client:
            rows = consult(client, os.environ, ids)
    except httpx.HTTPStatusError as exc:
        print("Erro HTTP", exc.response.status_code)
        return 1
    except httpx.RequestError:
        print("Falha de conexão com o AliExpress.")
        return 1
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError):
        print("Formato de resposta inesperado.")
        return 1
    except ValueError as exc:
        print(exc)
        return 1
    print(json.dumps(rows, indent=2))
    return int(any(not r.get("preco_anuncio") for r in rows.values()))


if __name__ == "__main__":
    sys.exit(main())
