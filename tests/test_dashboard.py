import os
import socket
import subprocess
import sys
import threading
import time

import httpx
import pytest
import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.main import create_app


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_for(url):
    with httpx.Client(timeout=2) as client:
        for _ in range(120):
            try:
                if client.get(url).is_success:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(.5)
    pytest.fail("Servidor local indisponível")


@pytest.mark.skipif(os.getenv("TEST_BROWSER") != "1", reason="Opt-in Chrome")
def test_dashboard(postgres, tmp_path):
    from playwright.sync_api import sync_playwright, expect

    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = postgres
    command.upgrade(cfg, "head")
    api_port, web_port = port(), port()
    api = f"http://127.0.0.1:{api_port}"
    web = f"http://127.0.0.1:{web_port}"
    server = uvicorn.Server(uvicorn.Config(create_app(postgres.engine), host="127.0.0.1",
                                          port=api_port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    proc = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "dashboard/app.py",
                             "--server.address=127.0.0.1", f"--server.port={web_port}",
                             "--server.headless=true", "--browser.gatherUsageStats=false",
                             "--server.fileWatcherType=none"],
                            env=dict(os.environ, DASHBOARD_API_URL=api))
    try:
        wait_for(api + "/products")
        wait_for(web)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page(viewport={"width":1440,"height":1000})
            page.set_default_timeout(30000)
            page.goto(web)
            expect.set_options(timeout=30000)
            expect(page.get_by_text("Cadastre um produto", exact=False)).to_be_visible()
            page.get_by_placeholder("Ex.: 5,25").fill("5,25")
            page.get_by_role("button",name="Salvar cotação").click()
            expect(page.get_by_text("Cotação registrada.", exact=True)).to_be_visible()
            page.get_by_placeholder("1001", exact=True).fill("1001")
            page.get_by_role("button",name="Cadastrar",exact=True).click()
            expect(page.get_by_text("Sem histórico.",exact=False)).to_be_visible()
            page.get_by_role("button",name="Coletar preços agora").click()
            expect(page.locator(".js-plotly-plot").first).to_be_visible()
            postgres.execute(text("""
                WITH cycles AS (
                    INSERT INTO collection_logs(cycle_id,status,attempts,started_at)
                    SELECT gen_random_uuid(),'ok',1,now()-n*interval '1 day'
                    FROM generate_series(1,120) n RETURNING cycle_id,started_at
                )
                INSERT INTO price_history(product_id,country,currency,offer_type,
                                          sale_price,available,cycle_id,collected_at)
                SELECT 1,'BR','USD','demo_listing',245,true,cycle_id,started_at FROM cycles
            """))
            postgres.execute(text("UPDATE price_history SET sale_price=179 WHERE sale_price<>245"))
            postgres.commit()
            with httpx.Client(base_url=api) as client:
                assert client.get("/products/1/analysis").json()["discount_pct"]=="26.94"
                points = client.get("/products/1/history").json()
                assert len(points)==121 and points[-1]["promotion"]
                assert float(points[-1]["reference"])==245
                assert client.patch("/products/1",json={"alerts_enabled":False}).json()["alerts_enabled"] is False
            page.reload()
            expect(page.get_by_text("Ofertas",exact=True).first).to_be_visible()
            expect(page.get_by_text("R$ 939,75", exact=True).first).to_be_visible()
            page.get_by_text("Completo",exact=True).click()
            page.wait_for_function("""() => document.querySelector('.js-plotly-plot')?.data?.[0].x.length===121""")
            page.screenshot(path=str(tmp_path/"dashboard.png"),full_page=True)
            server.should_exit = True
            thread.join(10)
            page.reload()
            expect(page.get_by_text("API indisponível.",exact=False)).to_be_visible()
            browser.close()
    finally:
        server.should_exit = True
        thread.join(10)
        proc.terminate()
        proc.wait(timeout=10)
