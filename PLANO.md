# Monitor de preços do AliExpress

## Retomada

**Objetivo** — Armazenar preços observados pela API oficial e detectar quedas reais em relação ao histórico comparável.

- Última entrega — Migração 0005 aplicada no Docker. Preços e alvos em USD. Cadastro manual de reais por dólar em dashboard/app.py e app/api/exchange.py. Painel http://127.0.0.1:8501 e API http://127.0.0.1:18000. Produto simulado 90001 ativo.
- Próxima ação — Retomar E01. Validar a autorização de aliexpress.ds.product.get no API Explorer após IllegalAccessToken. Usar um ID real com destino BR e moeda USD. Não registrar tokens nem requisições assinadas.
- Pendências — E01 e parte real da E04. Confirmar acesso, preços por SKU, cotas, retenção, amostra, quantidade de produtos e finalidade de uso. Telegram real permanece desligado.
- Decisão — Operação local no Docker Desktop, com API oficial e envios externos desativados. Todos os preços coletados são simulados.
- Evidências — 25 testes passaram com python -m pytest -q conforme E02, mais o teste de navegador da E07 em separado. Cinco observações BRL preservadas e primeira USD gravada. Quatro serviços saudáveis.

### Como continuar em outra sessão

Copie este pedido para iniciar uma sessão curta.

> Leia o início de PLANO.md até o primeiro marcador de fim e apenas a seção da próxima etapa. Confira o estado do repositório, abra os arquivos indicados e execute essa etapa. Verifique os critérios de conclusão e atualize a retomada antes de encerrar. Se houver bloqueio, registre o ponto exato e o que falta.

Para ler só esses trechos no PowerShell, ajuste o código da etapa conforme a retomada.

```powershell
$etapa = 'E01'
$partes = (Get-Content -Raw -Encoding UTF8 PLANO.md) -split '(?m)^<!-- fim -->'
$partes[0]
$partes | Where-Object { $_ -match "(?m)^## $etapa " }
```

Ao encerrar cada sessão, atualize o quadro e substitua o resumo acima. Inclua caminhos dos arquivos relevantes, decisões que afetam a próxima etapa, comando de teste, resultado e próxima ação concreta. Registre detalhes duradouros na seção correspondente. Mantenha o resumo curto e livre de credenciais. Use os estados pendente, em andamento, bloqueada e concluída. Só marque uma etapa como concluída após verificar seus critérios.

### Quadro de execução

| Etapa | Entrega | Depende de | Estado | Dias estimados |
|---|---|---|---|---|
| [E01](#e01) | Prova de conceito da API | — | Bloqueada | 1 |
| [E02](#e02) | Projeto e banco de dados | E01 parcial | Concluída | 1 |
| [E03](#e03) | Cadastro e consulta | E02 | Concluída | 1 |
| [E04](#e04) | Coleta e histórico | E03 | Em andamento | 1 |
| [E05](#e05) | Análise de preços | E04 simulada | Concluída | 1–2 |
| [E06](#e06) | Alertas | E05 | Concluída | 1 |
| [E07](#e07) | Dashboard | E05 | Concluída | 2 |
| [E08](#e08) | Implantação e operação | E06, E07 | Concluída | 1–2 |

Estimativa inicial de 9 a 11 dias de desenvolvimento dedicado, excluindo aprovação da API e formação do histórico. A coleta contínua começa na E04. As etapas seguintes podem usar dados simulados em testes separados da base real.

### Regras comuns

- Destino Brasil e preço principal USD. A última cotação manual converte o preço atual para BRL apenas para exibição. Separar o histórico legado em BRL e manter os alvos anteriores em legacy_target_brl. Usar valores decimais, horários em UTC e dias de análise em America/Sao_Paulo.
- Comparar o mesmo anúncio, vendedor, variação, país, moeda e condições de compra. Separar preço do item e custo total. Frete ou imposto desconhecido fica nulo. Evitar somar componentes já incluídos.
- Se houver apenas o mínimo do anúncio, identificar essa série separadamente. Nunca atribuir esse valor a um SKU específico.
- Manter segredos em variáveis de ambiente, fora do Git, de logs, amostras e registros de retomada.
- Os caminhos nas etapas são propostos. Atualizá-los conforme a implementação.

<!-- fim -->

<a id="e01"></a>
## E01 — Validar a API oficial

**Console de Dropshipping** — Aplicação de teste com grupo AliExpress-dropship ativo. O Explorer gerou requisição para aliexpress.ds.product.get em api-sg.aliexpress.com/sync com sha256. Resposta IllegalAccessToken. Obter autorização válida via Get Token, carregar parâmetros e testar um ID com destino BR e moeda USD. Verificar moeda e preços por SKU antes de decidir sobre a integração. A permissão de afiliados segue sem confirmação. Não versionar capturas do console.

**Verificação de 31/12/2026** — O Git ignora o .env. As duas credenciais e a lista de IDs estão vazias. O script interrompeu a execução ao verificar as credenciais, antes de enviar qualquer pedido.

- A [referência oficial do método](https://developer.alibaba.com/docs/doc.htm?articleId=48595&docType=2&treeId=674) lista BRL e PT, mostra IDs separados por vírgulas e descreve target_sale_price como preço de venda convertido, acompanhado de target_sale_price_currency. Esses campos são candidatos para o anúncio. Ainda falta verificar o destino BR e comparar os valores com o site.
- A referência descreve o gateway TOP https://eco.taobao.com/router/rest e exemplifica sign_method=hmac. O cliente usa https://api-sg.aliexpress.com/sync com HMAC-SHA256. Confirmar o protocolo da aplicação antes de alterar o cliente.
- Ainda faltam as cotas, o limite por lote e as regras de retenção e exibição. Validar a amostra e decidir quais preços podem compor o histórico antes de iniciar a coleta real.

**Arquivos** — README.md, .gitignore, .env.example, app/clients/aliexpress.py, scripts/probe_api.py e tests/fixtures/.

1. Confirmar acesso à aplicação e permissões. Consultar a [documentação de detalhes de produtos](https://developer.alibaba.com/docs/api.htm?apiId=48595&source=search) e validar endpoint HTTPS, assinatura, cotas, consultas em lote e regras de retenção e exibição de dados.
2. Configurar ALIEXPRESS_APP_KEY, ALIEXPRESS_APP_SECRET e, se aplicável, ALIEXPRESS_TRACKING_ID. Testar ALIEXPRESS_COUNTRY=BR, ALIEXPRESS_CURRENCY=USD e ALIEXPRESS_LANGUAGE=PT. Confirmar valores aceitos.
3. Usar HTTPX para chamar `aliexpress.affiliate.productdetail.get` com um ID e depois dez produtos variados. Comparar com o site no mesmo momento e destino, registrando diferenças de SKU, estoque, cupons, novos usuários, frete e impostos.
4. Documentar campos confiáveis, ausentes e condicionais. Guardar exemplos sanitizados se permitido. Se faltar acesso, preparar testes simulados e registrar a validação real como bloqueada.

**Concluída quando** a consulta real for reproduzível, a amostra estiver conferida e houver decisão documentada sobre quais preços podem ser armazenados e comparados. Informar à E02 os campos, limites e restrições encontrados.

<!-- fim -->

<a id="e02"></a>
## E02 — Estruturar projeto e banco

**Entrega de 31/12/2026** — PostgreSQL 17, SQLAlchemy Core, Alembic e Psycopg. A migração 0001 usa NUMERIC(18,4) e define a série por anúncio, variante opcional, país, moeda e tipo de oferta. NULLS NOT DISTINCT garante unicidade por ciclo mesmo sem SKU. Uma chave composta impede associar uma variante a outro produto. Cada ciclo tem um registro em collection_logs.

**Verificação** — tests/test_database.py usou uma instância temporária local. Migração, reversão, reaplicação, precisão, nulos, duplicatas com e sem SKU e repetição em ciclos distintos passaram. Compose validado com docker compose config --quiet, sem iniciar contêiner. Para repetir no PowerShell, use o comando abaixo.

```powershell
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp="$env:TEMP\monitor-$([guid]::NewGuid())"
```

**Entrada** — Mapeamento da E01. **Arquivos** — pyproject.toml, docker-compose.yml, app/core/, app/database/, migrations/ e tests/.

Usar Python 3.12+, PostgreSQL, SQLAlchemy, Alembic e Pytest. Configurar ambiente, conexão, logs e migração inicial. Usar chaves internas e relacionamentos explícitos.

| Tabela | Campos principais |
|---|---|
| products | id, external_id, title, url, image_url, store_id, category_id, target_price, active, created_at |
| product_variants | id, product_id, sku_id, attributes, active, target_price, quando houver SKU confiável |
| price_history | id, product_id, variant_id, country, currency, tipo de oferta, original_price, sale_price, shipping_price, tax_amount, total_price, available, collected_at, identificador do ciclo |
| alerts | id, product_id, variant_id, alert_type, previous_price, current_price, reference_price, discount_percentage, sent_at, status, chave de deduplicação |
| collection_logs | ciclo, horário, duração, resultado, tentativas, erro sanitizado |

Indexar histórico por série e data. Garantir unicidade de anúncio e de observação por série e ciclo, inclusive sem SKU. Permitir preços iguais em ciclos distintos.

**Concluída quando** o banco vazio aceitar a migração, a reversão e a reaplicação em ambiente de teste. Testar precisão decimal, campos nulos e duplicatas. Registrar comandos de inicialização e testes.

<!-- fim -->

<a id="e03"></a>
## E03 — Cadastrar e consultar produtos

**Entrega de 31/12/2026** — FastAPI com catálogo simulado. A migração 0002 registra origem, prioridade e modalidade. GET /products?active=true retorna os ativos, inclusive simulados. Para a E04 usar apenas source=demo na simulação. A integração de metadados oficiais depende da E01.

**Verificação** — tests/test_products.py cobre ID e URL, domínio inválido, SKU na criação, repetição sem sobrescrita, erros 404 e 503, consulta, alteração do alvo, pausa, reativação e preservação do histórico. Um SKU por anúncio nesta versão. Exemplos de POST, GET e PATCH no README.md.

**Entrada** — Cliente da E01 e modelos da E02. **Arquivos** — app/main.py, app/api/products.py, app/repositories/products.py e tests/.

- Criar API FastAPI para cadastrar por URL ou ID, consultar, listar, pausar e reativar produtos. Validar domínio e extrair o identificador.
- Buscar metadados pela API oficial. Permitir escolher SKU quando disponível, definir preço-alvo, prioridade e modalidade de preço.
- Tratar URL inválida, duplicata, item ausente e indisponibilidade temporária da API. Preservar histórico ao pausar.

**Concluída quando** testes cobrirem cadastro repetido sem duplicação, consulta, alteração de alvo, pausa e reativação. Deixar exemplos de requisição e consulta de produtos ativos para a E04.

<!-- fim -->

<a id="e04"></a>
## E04 — Coletar preços e iniciar o histórico

**Entrega parcial de 31/12/2026** — Coleta manual e agendada restrita a produtos ativos de origem demo. APScheduler usa janelas UTC e UUID por janela. O bloqueio transacional do PostgreSQL impede sobreposição. Lotes de 10, tempo limite de 15 s por tentativa e até três tentativas com esperas de 1 e 2 s. Itens ausentes não geram observação. Indisponibilidade explícita gera preço nulo. Preço inválido é descartado. Valores simulados estáveis não demonstram queda real.

**Verificação** — tests/test_collector.py validou falha parcial, tempo limite, pausa, nova conexão, repetição de janela, concorrência e exclusão de produto oficial. A função agendada foi chamada diretamente. O processo contínuo não ficou ativo porque falta POSTGRES_PASSWORD no .env local. Configurar o banco conforme E02 e iniciar o worker conforme README.md. Para concluir E04, validar limites e metadados na E01, integrar a fonte oficial, iniciar a coleta contínua e conferir dois ciclos reais persistidos.

**Entrada** — Produtos ativos da E03 e limites da E01. **Arquivos** — app/services/collector.py, app/workers/scheduler.py, app/repositories/prices.py e tests/.

1. Criar coleta manual e recorrente com APScheduler em processo separado. Evitar execuções simultâneas e agrupar IDs conforme a cota.
2. Propor intervalos de 6 h para prioridade baixa, 30 min para normal, 10 min para alta e 5 min para campanhas. Ajustar à capacidade autorizada.
3. Normalizar respostas, registrar disponibilidade e descartar preços inválidos ou zerados da análise. Falha de consulta não significa falta de estoque.
4. Aplicar tempo limite, tentativas limitadas com espera crescente e tratamento de respostas parciais. Registrar falhas por ciclo sem perder itens válidos.
5. Iniciar coleta contínua local e documentar como mantê-la ativa. Com 48 coletas diárias, mil séries geram 1,44 milhão de observações em 30 dias. Dimensionar armazenamento conforme o volume real.

**Concluída quando** dois ciclos reais estiverem persistidos, repetir um ciclo não duplicar dados e testes cobrirem falha parcial, pausa e reinício. Registrar como consultar o histórico e verificar a última coleta.

<!-- fim -->

<a id="e05"></a>
## E05 — Detectar quedas reais

**Entrega de 31/12/2026** — GET /products/{pid}/analysis com sku_id opcional, restrito a dados simulados BR/USD. A data de corte é a última observação em São Paulo. Promoção a partir de 10%, pico de 20% nas 72 horas anteriores e queda extrema de 50% são limites configuráveis. A confirmação aguarda o mesmo preço no próximo ciclo distinto. Antes de integrar dados reais, garantir que a série preserve vendedor e condições da oferta ao longo do tempo.

**Verificação** — tests/test_analysis.py e tests/test_products.py cobrem faixas, cobertura, picos, confirmação, exclusão do dia atual e dois SKUs no mesmo ciclo. Com referência de R$ 245, R$ 250 ficou acima do habitual (−2,04%) e R$ 179 foi ótima oferta (26,94%). Saída para E06 e E07 documentada no README.md.

**Entrada** — Séries da E04. **Arquivos** — app/services/price_analyzer.py, app/services/deal_detector.py, app/api/prices.py e tests/.

1. Calcular a mediana de cada dia com observações válidas e comparáveis. Usar a mediana dessas medianas nos 30 dias anteriores, excluindo hoje. Assim, dias com mais coletas não ganham peso extra.
2. Calcular `100 × (referência − preço atual) / referência` para referência positiva. O desconto anunciado não participa da fórmula.
3. Exigir sete dias distintos válidos na janela. Entre 7 e 29 dias, sinalizar análise preliminar. Antes disso, permitir somente alerta de preço-alvo entre os alertas de preço.
4. Calcular preço anterior, mínimos e máximos históricos, médias e medianas de 7, 30 e 90 dias, variação em 24 h, cobertura e tempo desde a última promoção. Verificar novo mínimo contra o histórico anterior à observação atual.
5. Sinalizar aumentos recentes antes de promoções e confirmar quedas extremas em nova consulta. Definir e documentar limiares configuráveis com testes. Não inferir intenção do vendedor.

| Desconto calculado | Classificação inicial |
|---|---|
| Menor que 0% | Acima do habitual |
| De 0% a menos de 5% | Normal |
| De 5% a menos de 10% | Pequena queda |
| De 10% a menos de 20% | Boa oferta |
| De 20% a menos de 30% | Ótima oferta |
| A partir de 30% | Excelente oferta |

**Concluída quando** testes com referência de R$ 245 classificarem R$ 250 como acima do habitual (−2,04%) e R$ 179 como ótima oferta (26,94%). Cobrir limites, histórico insuficiente, picos, mistura de SKUs e exclusão do dia atual. Documentar a saída para E06 e E07.

<!-- fim -->

<a id="e06"></a>
## E06 — Notificar pelo Telegram

**Entrega de 31/12/2026** — Simulação integrada à coleta manual e agendada. GET /alerts, POST /alerts/simulate e GET /alerts/daily. A migração 0003 persiste estado por série e modalidade, mensagem e tentativas. Retorno ao estoque exige duas observações disponíveis após indisponibilidade explícita. Até três tentativas, com esperas mínimas de 1 e 2 minutos.

**Verificação** — tests/test_alerts.py validou alvo sem histórico, motivos consolidados, deduplicação, recuperação, estoque, resumo, falhas, reinício e configuração fictícia do bot. Nenhuma entrega real. O construtor de requisição lê as variáveis do Telegram, mas o transporte real permanece desconectado. Antes da operação real, integrar e validar o envio em destino autorizado.

**Entrada** — Resultado da E05. **Arquivos** — app/services/notifications.py, app/notifications/telegram.py, app/api/alerts.py e tests/.

- Configurar bot e destino por ambiente. Implementar modo de simulação local.
- Alertar por preço-alvo atingido, novo mínimo, queda acima do limite e retorno ao estoque confirmado. Permitir resumo diário.
- Informar produto, variação, preço atual, referência, desconto, mínimo anterior, economia, cobertura, custos desconhecidos e links de compra e histórico quando disponíveis.
- Persistir envio, falha e retentativas. Consolidar motivos simultâneos e evitar repetição enquanto a condição persistir. Permitir novo aviso após recuperação e nova queda.

**Concluída quando** testes simulados cobrirem mensagens, falhas, reinício, deduplicação e alvo sem histórico. Registrar separadamente se houve entrega real em destino autorizado.

<!-- fim -->

<a id="e07"></a>
## E07 — Visualizar oportunidades

**Entrega de 31/12/2026** — Streamlit e Plotly com cadastro, busca, filtros, ranking, gráfico, ajustes de alvo, pausa e alertas por produto. A rota GET /products/{pid}/history separa os SKUs. POST /collections/demo coleta todos os ativos simulados. Após dois intervalos da prioridade, o preço fica desatualizado e sai das contagens de preço. Imagens e loja dependem de metadados ausentes no catálogo simulado.

**Verificação** — tests/test_dashboard.py executado com TEST_BROWSER=1, Chrome sem interface, PostgreSQL 17 temporário, FastAPI e Streamlit. Passaram tela vazia, cadastro, primeira coleta, gráfico com 121 observações, referência de R$ 245, desconto de 26,94% para R$ 179, ajuste de alertas via API e tela com API desligada. Servidores de teste encerrados. Nenhuma operação contínua iniciada.

**Entrada** — API da E03 e indicadores da E05. **Arquivos** — dashboard/app.py, dashboard/pages/, app/api/ e tests/.

- Criar painel Streamlit com Plotly consumindo a FastAPI. Exibir totais monitorados, quedas, ofertas, mínimos históricos e ranking por desconto real.
- Permitir cadastro, pesquisa, filtros, pausa, preço-alvo e configuração de alertas.
- Exibir imagem, loja, SKU, link, última coleta, evolução do preço, mediana, mínimo e promoções. Oferecer períodos de 7, 30, 90 dias e histórico completo.
- Sinalizar histórico preliminar, preço mínimo do anúncio, custos desconhecidos e dados desatualizados.

**Concluída quando** o fluxo de cadastro até o gráfico funcionar e os indicadores coincidirem com os testes da E05. Verificar telas sem dados, com falha de API e com histórico longo.

<!-- fim -->

<a id="e08"></a>
## E08 — Implantar e operar

**Entrega de 31/12/2026** — Docker Desktop local. Banco PostgreSQL 17 em volume pgdata, migração 0004, API na porta 18000 porque 8000 estava ocupada, painel em 8501 e banco em 55432, todos publicados apenas em 127.0.0.1. Senha local gerada no .env ignorado. O worker usa bloqueio de sessão PostgreSQL e verificação de atividade. A segunda instância foi recusada. Instruções de atualização, backup e recuperação na E08 do README.md.

**Operação verificada** — docker compose ps confirmou quatro serviços saudáveis. Produto fictício 90001 com prioridade campanha. Observação manual às 16h39 preservada após reiniciar o banco e nova coleta automática às 16h55, horário de São Paulo. O gráfico do Compose mostrou R$ 10,01 no Chrome. Manter Docker ativo e máquina acordada. GET /operations informa falhas, tentativas de lote e atrasos. Cota oficial ainda desconhecida.

**Recuperação** — python -m scripts.backup criou backups/monitor-20261231T194021905805Z.dump antes da segunda coleta. Restauração verificada em banco separado com um produto e uma observação. tests/test_operations.py verificou também a queda de R$ 245 para R$ 179, alerta simulado e restauração de oito observações sem duplicar o aviso.

**Entrada** — Serviços da E04, E06 e E07. **Arquivos** — Dockerfile, docker-compose.yml, README.md e tests/.

- Empacotar API, banco, coletor e dashboard. Garantir um único agendador ativo, volume persistente, reinício automático e verificação de saúde.
- Configurar acesso restrito, logs sem segredos, acompanhamento de cotas, falhas e atraso das coletas. Documentar backup, restauração e atualização.
- Executar testes integrados, simular interrupção e restaurar backup em banco isolado. Validar o fluxo de uma queda até a notificação simulada.
- Validar localmente e registrar o ambiente escolhido para operação contínua. VPS é opcional e depende da definição de hospedagem.

**Concluída quando** a instalação puder ser reproduzida pelo README, o histórico sobreviver ao reinício, a restauração for verificada e a coleta recorrente estiver ativa no ambiente escolhido.

<!-- fim -->

## Evoluções após o MVP

- Descobrir produtos por categoria, palavra-chave e popularidade. Verificar acesso a `aliexpress.affiliate.product.query` e `aliexpress.affiliate.hotproduct.query`.
- Comparar vendedores, acompanhar cupons, fretes e impostos quando houver dados confiáveis.
- Avaliar `aliexpress.affiliate.link.generate` e publicação de ofertas em canais conforme a finalidade comercial e as permissões da conta.
- Ampliar o ranking e estudar outros marketplaces após validar a qualidade das séries.
