# monitor-aliexpress

Consulte [o plano e o ponto de retomada](PLANO.md).

## Dólar e conversão para reais

A partir da migração 0005, os preços, alvos, referências, gráficos e alertas usam USD com entrega no Brasil. A simulação gera novos preços em dólar. O histórico anterior em reais permanece separado e pode ser consultado com GET /products/{id}/history?currency=BRL. Os alvos antigos ficam arquivados em legacy_target_brl. Cadastre um novo alvo em US$ para voltar a usar essa condição.

No painel, em **Cotação do dólar**, digite quantos reais equivalem a US$ 1 e clique em **Salvar cotação**. Use um número positivo com vírgula ou ponto e até seis casas decimais. A última cotação salva vale para todos os produtos. A lista mostra os 100 registros mais recentes, com data e hora de São Paulo. Sem cadastro, o equivalente em reais fica em branco.

A conversão multiplica o preço atual pela cotação e arredonda para centavos. A cotação é manual, sem atualização externa. Não altera a série em USD nem dispara alertas por variação cambial. Cada mensagem mantém o equivalente disponível quando foi gerada.

- GET /exchange-rates lista as cotações da mais recente para a mais antiga.
- POST /exchange-rates registra uma cotação com corpo JSON como {"brl_per_usd":"5.25"}.
- GET /products/{id}/analysis inclui currency, current, brl_per_usd e current_brl.

## E08 — Operação local com Docker Compose

Esta é a instalação integrada em modo simulado. As seções E01 a E07 descrevem a execução por componente para desenvolvimento. Evite iniciar um segundo agendador ou Streamlit. No Windows, inicie o Docker Desktop com contêineres Linux e execute os comandos na raiz do projeto.

### Primeira instalação

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Preencha POSTGRES_PASSWORD no .env com uma senha local aleatória antes de criar o volume. Preserve a senha usada na primeira instalação. Alterar apenas o arquivo não rotaciona a senha do banco. Não é preciso configurar AliExpress ou Telegram.

```powershell
docker compose config --quiet
docker compose build api
docker compose up -d --wait --wait-timeout 240
docker compose ps -a
```

A imagem é compartilhada pelos serviços Python. O serviço migrate aplica o Alembic e termina com código zero. Banco, API, worker e painel ficam ativos com reinício automático enquanto o Docker estiver funcionando, exceto após parada manual. Habilite o início do Docker Desktop no login se necessário. O computador precisa permanecer ligado e acordado.

- [Painel](http://127.0.0.1:8501) e [API](http://127.0.0.1:18000/docs) estão restritos à máquina local. A API usa 18000 para evitar conflito com o serviço na porta 8000. O PostgreSQL usa 55432. Não exponha essas portas à internet. Não há autenticação no painel ou na API.
- Cadastre um produto de demonstração no painel. A coleta automática segue os horários UTC da E04. O worker mantém um bloqueio de sessão PostgreSQL para impedir dois agendadores. Ao perder a conexão de liderança, o processo termina e o Docker o reinicia.
- [Saúde](http://127.0.0.1:18000/health) consulta o banco. [Operação](http://127.0.0.1:18000/operations) informa ciclos, tentativas de lote e falhas parciais ou totais nas últimas 24 horas. A lista overdue inclui séries sem coleta ou com atraso superior a dois intervalos. A cota oficial fica nula e o consumo oficial é zero em simulação. O worker sinaliza atividade a cada 15 segundos. Um estado unhealthy requer investigação.
- Use docker compose logs --tail 50 worker para consultar ciclos recentes. Não compartilhe a saída de docker compose config sem --quiet, pois ela contém a senha. A imagem exclui .env, capturas e backups. O Compose não repassa tokens do AliExpress nem do Telegram.

### Backup e restauração

Com Python 3.12+ disponível no host, execute o utilitário abaixo. Ele usa apenas a biblioteca padrão e o cliente Docker. Troque py pelo Python do ambiente virtual se necessário.

```powershell
py -m scripts.backup
$arquivo = Get-ChildItem backups/*.dump | Sort-Object LastWriteTime -Descending | Select-Object -First 1
py -m scripts.backup --verify $arquivo.FullName
```

O primeiro comando cria um arquivo binário em backups e já verifica a restauração. O segundo teste pode ser repetido com qualquer cópia confiável. A verificação cria um banco com nome exclusivo no mesmo servidor, restaura com pg_restore, mostra versão e contagens e remove somente o banco de teste. Guarde cópias fora da máquina, com acesso restrito.

Para recuperar em uma instalação limpa, inicie apenas o banco em um projeto novo com volume vazio e portas livres. Copie o arquivo confiável para o contêiner e restaure antes de iniciar os serviços. Nunca execute a recuperação sobre um banco com dados.

```powershell
docker compose up -d --wait db
docker compose cp $arquivo.FullName db:/tmp/monitor.dump
docker compose exec -T db pg_restore -U monitor -d monitor --exit-on-error --single-transaction --no-owner /tmp/monitor.dump
```

Confira o código de saída e as contagens antes de executar a sequência de inicialização da primeira instalação.

### Atualização e interrupção

Faça backup verificado. Para atualizar, execute docker compose build api, pare os serviços Python com docker compose stop worker dashboard api e execute docker compose up -d --wait --wait-timeout 240. Confira a versão, saúde e última coleta. Para pausar tudo use docker compose stop. O volume pgdata mantém o histórico. Evite down -v, que apaga os dados. Em caso de falha de migração, mantenha o coletor parado e restaure a versão anterior com o backup em instalação limpa.

O teste tests/test_operations.py usa um PostgreSQL temporário para simular uma queda de US$ 245 para US$ 179, gerar alerta, restaurar o histórico em outro banco e verificar deduplicação após a recuperação. Execute a suíte conforme a E02.

## E01 — Consulta experimental no PowerShell

```powershell
if (!(Test-Path .venv)) { py -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m pytest -q
```

Preencha localmente ALIEXPRESS_APP_KEY e ALIEXPRESS_APP_SECRET no .env ignorado pelo Git. Configure ALIEXPRESS_TRACKING_ID se exigido pela aplicação. Em ALIEXPRESS_PRODUCT_IDS use inicialmente o número entre /item/ e .html do link de um produto. Depois, para o lote, separe IDs por vírgulas dentro do limite da conta.

```powershell
.\.venv\Scripts\python.exe -m scripts.probe_api
```

O script envia uma consulta assinada ao gateway api-sg.aliexpress.com/sync e mostra preço do anúncio, moeda e nomes dos campos disponíveis. Gateway, assinatura SHA-256 e formato da resposta ainda dependem de validação real. Preço nulo indica ausência de valor positivo válido na moeda configurada. A consulta não grava histórico nem confirma SKU, frete ou impostos.
Monitor de preços  Armazenar o histórico de preços e identificar quedas reais.

## E02 — Banco local

Use Python 3.12+ e instale as dependências conforme a E01. Defina POSTGRES_PASSWORD no .env antes da primeira inicialização. Escolha uma senha local exclusiva. O Compose usa PostgreSQL 17 em 127.0.0.1:55432, usuário e banco monitor. O volume mantém os dados após a parada.

```powershell
docker compose up -d --wait db
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
docker compose stop db
```

Para testar, instale os binários do PostgreSQL 17 no PATH ou no diretório padrão do Windows. O teste cria uma instância temporária com senha aleatória e porta local própria. Aplica a migração, reverte até base e reaplica antes de verificar as restrições. Sem initdb, o teste de banco é ignorado. A reversão remove as tabelas e deve ser feita apenas em banco descartável.

```powershell
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp="$env:TEMP\monitor-$([guid]::NewGuid())"
```

## E03 — API local com catálogo simulado

Atualize as dependências e siga a E02 para definir POSTGRES_PASSWORD. A API usa o banco local e marca os cadastros com source=demo. Nenhuma consulta é enviada ao AliExpress.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
docker compose up -d --wait db
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1
```

Abra http://127.0.0.1:8000/docs ou execute em outro PowerShell.

```powershell
$base = 'http://127.0.0.1:8000/products'
$p = Invoke-RestMethod $base -Method Post -ContentType application/json -Body '{"product":"https://pt.aliexpress.com/item/1001.html","sku_id":"azul","priority":"alta","price_mode":"item"}'
Invoke-RestMethod $base -Method Post -ContentType application/json -Body '{"product":"2002"}'
$url = "$base/$($p.id)"
Invoke-RestMethod $url
Invoke-RestMethod $url -Method Patch -ContentType application/json -Body '{"target_price":"99.90","active":false}'
Invoke-RestMethod $url -Method Patch -ContentType application/json -Body '{"active":true}'
Invoke-RestMethod "${base}?active=true"
```

Use IDs como texto. O ID 1001 oferece azul e verde na criação. Os IDs 404 e 503 simulam item ausente e falha temporária. Repetir o cadastro retorna o registro existente sem alterações (200). Outra seleção de SKU para o mesmo anúncio retorna 409. Use PATCH com target_price nulo para limpar o alvo. As prioridades são baixa, normal, alta e campanha. A modalidade item considera o anúncio e total inclui frete e impostos quando conhecidos.

## E04 — Histórico simulado

Atualize as dependências, inicie o banco, aplique as migrações e cadastre produtos conforme E02 e E03. Em outro PowerShell na raiz, execute dois ciclos distintos e repita o primeiro para verificar a deduplicação.

```powershell
$cycle = [guid]::NewGuid()
.\.venv\Scripts\python.exe -m app.workers.scheduler once --cycle $cycle
.\.venv\Scripts\python.exe -m app.workers.scheduler once
.\.venv\Scripts\python.exe -m app.workers.scheduler once --cycle $cycle
```

Sem --cycle, cada execução manual cria um UUID. Um ciclo já gravado devolve o status original, inclusive se parcial. Para tentar de novo após falha use outro UUID. O estado empty indica ausência de produtos elegíveis e busy indica outra coleta em curso. Nenhum dos dois grava ciclo.

Para a coleta periódica, mantenha o banco ativo e o comando abaixo aberto em terminal próprio. A API web pode ser encerrada. Interrompa com Ctrl+C e repita o comando para reiniciar. Não há reposição dos horários perdidos.

```powershell
.\.venv\Scripts\python.exe -m app.workers.scheduler run
```

A primeira execução ocorre no próximo múltiplo de cinco minutos UTC. Campanhas rodam a cada 5 minutos, alta a cada 10, normal a cada 30 e baixa às 0h, 6h, 12h e 18h UTC. Só entram produtos ativos de origem demo. Os valores são fictícios e estáveis por produto e SKU. Frete, imposto e total ficam nulos. O lote de 10 é apenas para simulação.

Para ver o último ciclo registrado, o histórico recente e o espaço ocupado com índices, execute no PowerShell.

```powershell
@'
SET TIME ZONE 'UTC';
SELECT * FROM collection_logs ORDER BY started_at DESC LIMIT 1;
SELECT p.external_id, h.variant_id, h.offer_type, h.collected_at, h.sale_price,
       h.currency, h.available, h.cycle_id
FROM price_history h JOIN products p ON p.id=h.product_id
WHERE p.source='demo' ORDER BY h.collected_at DESC LIMIT 20;
SELECT pg_size_pretty(pg_total_relation_size('price_history')) AS tamanho;
'@ | docker compose exec -T db psql -U monitor -d monitor
```

## E05 — Análise do histórico simulado

Após a coleta consulte pelo ID interno do produto. Para uma variante, informe o SKU cadastrado. Sem SKU a rota busca somente o anúncio. Uma série ausente retorna 404.

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/products/1/analysis?sku_id=azul"
Invoke-RestMethod "http://127.0.0.1:8000/products/2/analysis"
```

A análise usa a última observação registrada (as_of e cycle_id), inclusive para produtos pausados. Não faz nova consulta ao AliExpress. Considera apenas séries demo em USD no Brasil e usa a modalidade atual do cadastro para todo o histórico. Total desconhecido não é substituído pelo preço do item. Valores decimais são strings no JSON.

| Campo | Interpretação para alertas e painel |
|---|---|
| status | no_price se a última observação não tem preço válido disponível. Com preço válido, insufficient para 0–6 dias, preliminary para 7–29 e complete para 30 dias válidos |
| windows | days, mean e median das medianas diárias de 7, 30 e 90 dias anteriores, sem o dia da última coleta em São Paulo |
| current, previous, minimum, maximum, previous_min | Preço atual, anterior válido, extremos de toda a série e mínimo antes da coleta atual |
| reference, discount_pct, classification, savings | Mediana de 30 dias, desconto calculado, faixa e diferença entre referência e preço. Exigem 7 dias. Classificação antes do arredondamento |
| change_24h_pct | Variação contra o último preço válido de pelo menos 24 horas atrás. Pode usar uma observação mais antiga se houver lacunas |
| seconds_since_promotion | Segundos desde a última promoção anterior com referência própria, ou nulo sem registro elegível |
| recent_spike | Alta sobre a referência nas 72 horas anteriores a uma promoção. Não indica intenção do vendedor |
| confirmation | not_required, pending ou confirmed. Queda extrema exige o mesmo preço em duas observações consecutivas de ciclos e horários distintos |
| reasons | Candidatos target, new_low e drop. Antes de sete dias só target. Enquanto pending não há motivos liberados |
| unknown_costs | Componentes desconhecidos de frete e imposto |

Os limites no .env são PROMOTION_PERCENT=10, SPIKE_PERCENT=20 e EXTREME_PERCENT=50. Use percentuais positivos até 100. As faixas de classificação seguem a E05 do plano. A confirmação aguarda o próximo ciclo manual ou agendado. A E06 deve verificar se o produto está ativo e se o ciclo é novo antes de notificar. Nenhuma mensagem é enviada por esta rota.

## E06 — Alertas locais

Com o banco iniciado, execute a migração antes de reiniciar a API e o agendador. O modo local dispensa credenciais. Para experimentar, cadastre um produto demo com alvo acima do preço simulado e rode uma coleta.

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.workers.scheduler once
$alerts = 'http://127.0.0.1:8000/alerts'
Invoke-RestMethod $alerts
Invoke-RestMethod "$alerts/simulate" -Method Post
Invoke-RestMethod "$alerts/daily"
Invoke-RestMethod "$alerts/daily?day=2026-12-31"
```

A coleta manual e a agendada avaliam a última observação de cada série demo ativa. POST /alerts/simulate repete a avaliação local e processa tentativas vencidas. GET /alerts mostra os últimos 100 registros. O resumo agrupa por combinação de motivos e estado no dia de criação em São Paulo.

Cada série e modalidade mantém seus motivos ativos. Um motivo novo gera uma única mensagem com os motivos simultâneos. Após recuperação, a condição pode disparar novamente. O retorno ao estoque exige uma ausência explícita seguida por duas observações disponíveis. Mudanças de alvo são avaliadas na próxima observação.

A migração 0003 cria alert_state e alert_attempts. Falhas simuladas permitem até três tentativas, com esperas mínimas de 1 e 2 minutos até a próxima execução elegível. O estado simulated indica validação local, com sent_at nulo. Nenhuma chamada ao Telegram ocorre. MONITOR_BASE_URL inclui um link para a análise. TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID são opcionais e usados apenas pelo construtor de requisição, sem transporte real habilitado.

## E07 — Dashboard local

Use o banco da E02 e o ambiente virtual do projeto. Na raiz, atualize as dependências, aplique a migração 0004 e inicie a API.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
docker compose up -d --wait db
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Em outro terminal, também na raiz, execute o painel.

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

Abra http://127.0.0.1:8501. O endereço padrão da API é http://127.0.0.1:8000 e pode ser alterado em DASHBOARD_API_URL. Cadastre 1001 com SKU azul e clique em **Coletar preços agora**. O botão coleta todos os produtos demo ativos e processa os alertas locais. Use **Atualizar painel** para ver novas coletas do agendador.

O ranking ordena os descontos da E05. Séries sem referência aparecem por último. O filtro Ofertas usa o limite configurado na E05. O painel considera o dado desatualizado após dois intervalos da prioridade atual. Os períodos do gráfico terminam na última observação da série, no fuso de São Paulo. Promoções usam a referência histórica de cada data. O catálogo simulado não fornece imagem nem loja e mantém preços constantes. Os testes usam valores variados.

Desligue **Alertas simulados** e salve para manter a coleta sem gerar ou processar avisos daquele produto. A pausa do produto interrompe a coleta e preserva o histórico. A rota GET /products/{pid}/history aceita sku_id. POST /collections/demo dispara uma coleta manual.

O teste opcional de navegador exige Chrome instalado e os binários do PostgreSQL da E02. Cria servidores temporários em portas locais e descarta os dados ao encerrar.

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
$env:TEST_BROWSER = '1'
.\.venv\Scripts\python.exe -m pytest tests/test_dashboard.py -q -p no:cacheprovider --basetemp="$env:TEMP\monitor-$([guid]::NewGuid())"
Remove-Item Env:TEST_BROWSER
```
