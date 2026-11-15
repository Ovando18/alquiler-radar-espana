# AlquilerRadar España

Painel em **Streamlit** para pesquisa consolidada de imóveis para alugar (*alquiler*) na Espanha.
Consulta **8 portais em paralelo**, normaliza os dados, remove anúncios duplicados entre portais e
exporta os resultados para **Excel** e **CSV**.

![Prévia do painel](docs/preview.png)

| Portal | Foco | Observação |
|---|---|---|
| Idealista | Generalista, maior do país | Anti-bot forte (DataDome) — recomenda-se proxy |
| Fotocasa | Generalista | SPA, renderização JS via proxy |
| Habitaclia | Catalunha e C. Valenciana | |
| Pisos.com | Generalista | HTML server-side |
| Yaencontre | Generalista | |
| Milanuncios | Classificados | Anti-bot forte |
| Spotahome | Média temporada | Só grandes cidades; ignorado em "Larga temporada" |
| HousingAnywhere | Média temporada / estudantes | Só grandes cidades; ignorado em "Larga temporada" |

---

## Funcionalidades

- **Localização hierárquica**: Comunidad Autónoma → Provincia → Municipio (19 comunidades/cidades
  autônomas, todas as 50 províncias e ~200 municípios), mais bairro/zona/CEP opcional.
- **Filtros completos**: tipo de imóvel, quartos (seleção múltipla), banheiros, faixa de preço
  (inputs + slider sincronizados), €/m² máximo, modalidade de contrato e extras
  (mobiliado, elevador, ar-condicionado, terraço, garagem, piscina, aceita pets).
- **Motor paralelo** com `ThreadPoolExecutor`, barra de progresso e isolamento de falhas: um portal
  bloqueado ou fora do ar não derruba os demais.
- **Download resiliente** em cascata: `ScraperAPI` → `ZenRows` → `curl_cffi` (impersonação TLS do
  Chrome) → `httpx`, com detecção de páginas de captcha/anti-bot.
- **Parsing em 3 camadas**: seletores CSS do portal → JSON-LD (schema.org) → heurística genérica
  (âncoras de anúncio + regex de preço/m²/quartos). Resiste a pequenas mudanças de layout.
- **Normalização** de preços no formato espanhol (`1.250,50 €`), m², quartos, banheiros e URLs.
- **Deduplicação** entre portais (preço + área + quartos + banheiros + zona), com coluna *Também em*.
- **Cache** de 30 min por portal + parâmetros, compartilhado entre sessões.
- **Modo demonstração**: se nenhum portal retornar dados reais (comum em IPs de cloud sem proxy), o
  app gera anúncios **sintéticos e sinalizados**, coerentes com os filtros e com preços de referência
  do mercado, para que o painel continue explorável. Pode ser forçado ou desativado em *Avançado*.
- **Resultados**: KPIs (total, preço mediano, €/m² vs. referência do município, faixa, portais),
  tabela com links, cards, gráficos (Altair) e log de status por portal.
- **Exportação**: `.xlsx` formatado (cabeçalho, filtros, links clicáveis, aba com os parâmetros da
  busca) e `.csv` (UTF-8 com BOM, separador `;`, compatível com Excel em português/espanhol).

## Estrutura

```
alquiler-radar-espana/
├── app.py                    # UI Streamlit, motor paralelo, filtros locais, deduplicação, exportação
├── scrapers/
│   ├── __init__.py           # Registro dos coletores (SCRAPERS)
│   ├── base.py               # Modelos, normalização, download resiliente, parsing em camadas
│   ├── idealista.py  fotocasa.py  habitaclia.py  pisos.py
│   └── yaencontre.py milanuncios.py spotahome.py housinganywhere.py
├── utils/
│   ├── locations.py          # Comunidades → províncias → municípios (+ €/m² de referência)
│   ├── exporter.py           # Exportação .xlsx / .csv
│   └── demo.py               # Gerador de dados de demonstração
├── tests/test_core.py        # Testes do núcleo (sem rede)
├── .streamlit/
│   ├── config.toml           # Tema (carmim #AA151B, fundo #F8F9FA)
│   └── secrets.toml.example
├── requirements.txt
├── .env.example
└── .gitignore
```

## Executar localmente

Requer Python 3.10+.

```bash
git clone https://github.com/<seu-usuario>/alquiler-radar-espana.git
```

```bash
cd alquiler-radar-espana
```

```bash
python -m venv .venv && source .venv/bin/activate
```

No Windows, ative com `.venv\Scripts\activate`.

```bash
pip install -r requirements.txt
```

```bash
cp .env.example .env
```

```bash
streamlit run app.py
```

O app abre em `http://localhost:8501`. Para rodar os testes:

```bash
pip install pytest && python -m pytest -q
```

## Publicar no GitHub

1. Crie um repositório vazio em <https://github.com/new> (ex.: `alquiler-radar-espana`), sem README.
2. Na pasta do projeto, conecte e envie (o `.gitignore` já exclui `.env` e `secrets.toml`):

```bash
git init -b main
```

```bash
git add . && git commit -m "AlquilerRadar España: versão inicial"
```

```bash
git remote add origin https://github.com/<seu-usuario>/alquiler-radar-espana.git
```

```bash
git push -u origin main
```

## Deploy no Streamlit Community Cloud

1. Acesse <https://share.streamlit.io> e entre com sua conta do GitHub.
2. Clique em **Create app → Deploy a public app from GitHub**.
3. Selecione o repositório, branch `main` e arquivo principal `app.py`.
4. Em **Advanced settings**, escolha Python 3.12 e, em **Secrets**, cole (opcional):

   ```toml
   SCRAPERAPI_KEY = "sua-chave"
   # ou
   ZENROWS_API_KEY = "sua-chave"
   ```

5. Clique em **Deploy**. As chaves ficam disponíveis como variáveis de ambiente; o selo no canto
   superior direito do painel indica qual proxy está ativo.

Para alterar as chaves depois: *Manage app → Settings → Secrets* (o app reinicia sozinho).

## Sobre bloqueios anti-bot

Portais como Idealista, Fotocasa e Milanuncios protegem as buscas com DataDome/Akamai. A partir de
IPs de datacenter (como o do Streamlit Cloud), as requisições diretas costumam receber `403` ou captcha.
Opções, em ordem de eficácia:

| Variável | Serviço | Como funciona |
|---|---|---|
| `SCRAPERAPI_KEY` | [ScraperAPI](https://www.scraperapi.com) | Proxy residencial com IP espanhol e renderização JS nos portais SPA |
| `ZENROWS_API_KEY` | [ZenRows](https://www.zenrows.com) | Proxy *premium* com IP espanhol e `js_render` |
| `SCRAPER_PROXY_URL` | Seu proxy | `http://usuario:senha@host:porta` aplicado ao `curl_cffi`/`httpx` |

Sem nenhuma chave, o app tenta a conexão direta e, se tudo falhar, entra no modo demonstração.
A aba **Status da coleta** mostra, por portal, a situação (concluído, bloqueado, erro, timeout, fora
da cobertura), o tempo e a estratégia usada.

## Manutenção

- **Um portal mudou o layout?** Ajuste o dicionário `selectors` do coletor. Enquanto isso, as camadas
  JSON-LD e heurística genérica (`listing_href_pattern`) costumam continuar extraindo os anúncios.
- **Slug de cidade errado em um portal?** Adicione a exceção em `PORTAL_SLUG_OVERRIDES`
  (`utils/locations.py`).
- **Novo portal**: crie `scrapers/novo.py` herdando de `BaseScraper` (implemente `build_urls` e
  declare `selectors`/`listing_href_pattern`) e registre a classe em `scrapers/__init__.py`.
- **Novas cidades**: acrescente em `LOCATIONS` com o €/m² de referência.

## Aviso legal

Este projeto agrega informações públicas e sempre redireciona para o anúncio original. Respeite os
termos de uso e o `robots.txt` de cada portal, use volumes moderados de requisições e não
redistribua os dados coletados. Os preços de referência por município são estimativas aproximadas
do mercado e **não** são dados oficiais. Os anúncios do modo demonstração são fictícios.
