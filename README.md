# AlquilerRadar España

Assistente em **Streamlit** para brasileiros que vão alugar imóvel na Espanha.
O painel **não coleta anúncios**: ele ajuda a montar a busca e a se preparar para alugar.

![Prévia do painel](docs/preview.png)

## O que o painel faz

- **Busca nos portais oficiais**: você escolhe cidade, tipo de imóvel, quartos, banheiros, preço,
  modalidade de contrato e extras. O painel mostra um botão para cada portal que atende aquela
  cidade e lista, em cada portal, os filtros que precisam ser aplicados à mão.
- **Só os portais que servem para a cidade**: Idealista, Fotocasa, Habitaclia, Pisos.com,
  Yaencontre e Milanuncios aparecem para toda a Espanha. Spotahome e HousingAnywhere (média
  temporada) só aparecem nas cidades listadas em `MID_TERM_CITIES` (`core/portals.py`) e quando
  o contrato é "Todos" ou "Alquiler temporal".
- **Captura de anúncios pelo navegador**: um botão "Capturar anúncios", instalado uma vez na barra
  de favoritos, lê a página de resultados que a pessoa abriu no portal e copia os anúncios (preço,
  m², quartos, banheiros, título e link). Colando no painel, todos entram na lista de uma vez,
  sem anúncios fora da faixa de preço/quartos. O servidor do painel não acessa os portais (eles
  bloqueiam servidores na nuvem); a leitura acontece no navegador da pessoa, e nada é enviado a
  outro servidor. A leitura é genérica (dados estruturados da página ou cards com preço) e ainda
  precisa ser confirmada em cada portal real.
- **Minha lista de imóveis**: a pessoa cola o link de cada anúncio que encontrou nos portais e
  informa preço, área e quartos. O painel ordena do menor para o maior preço, calcula €/m² e o
  custo de entrada estimado, mostra o botão para o anúncio oficial e um checklist curto por anúncio.
  Links de sites fora dos portais conhecidos recebem um alerta. A lista fica na sessão do
  navegador; para guardar, baixe o CSV e carregue-o depois. O painel não busca nem confere anúncios.
- **Preço de referência por m²**: aparece somente quando há fonte, link e data em
  `data/precos_referencia.json`. Sem isso, não aparece nada.
- **Calculadora do custo de entrada**: aluguel adiantado, fiança, garantia adicional, honorários,
  seguro e despesas, com valores editáveis, marcados como estimativa, e conversão opcional para
  reais com a cotação que você informar.
- **Checklist contra golpes de aluguel**, com o motivo de cada item.
- **Acesso por código individual com validade**. Sem código válido, o painel mostra uma
  demonstração com uma busca de exemplo fixa.

### Situação dos links dos portais

Nenhum formato de URL de busca foi inventado. Enquanto o formato de um portal não for confirmado
com um link real copiado do navegador, o botão abre a **página inicial** do portal e todos os
filtros aparecem como "aplique à mão". Quando um formato for confirmado, o portal ganha um
montador (`build`) em `core/portals.py` e só os filtros que não cabem na URL continuam na lista.

| Portal | Situação | Cidades confirmadas | Filtros que vão no link |
|---|---|---|---|
| Idealista | Confirmado (versão `/pt/`, ordenado por menor preço) | Elche / Elx, Madrid | preço mínimo e máximo; quartos 2, 3 e 4+ |
| Demais portais | Aguardando link de exemplo | — | — |

## Estrutura

```
alquiler-radar-espana/
├── app.py                     # Interface Streamlit
├── core/
│   ├── access.py              # Validação dos códigos de acesso (lidos dos secrets)
│   ├── checklist.py           # Itens do checklist antigolpe
│   ├── costs.py               # Calculadora do custo de entrada
│   ├── filters.py             # Filtros e sua descrição em português
│   ├── locations.py           # Comunidades → províncias → municípios (sem preços)
│   ├── portals.py             # Portais, cobertura e montagem dos links
│   ├── references.py          # Preço de referência com fonte, link e data
│   ├── shortlist.py           # Minha lista de imóveis (validação, ordem, custo, CSV)
│   ├── capture.py             # Leitura da captura colada + favorito "Capturar anúncios"
│   └── capturar.js            # Script do favorito (roda no navegador da pessoa)
├── data/precos_referencia.json
├── tools/gerar_codigo.py      # Gera um código de acesso para colar nos secrets
├── tests/test_core.py
├── .streamlit/config.toml
├── .streamlit/secrets.toml.example
└── requirements.txt
```

## Códigos de acesso

Os códigos ficam **somente** nos secrets do Streamlit, nunca no repositório
(`.streamlit/secrets.toml` está no `.gitignore`).

1. Gere um código para cada pessoa, com a data de validade:

```bash
python tools/gerar_codigo.py "Nome da pessoa" 2027-03-31
```

2. O comando imprime uma linha como `ABCD-EFGH-JKLM = { validade = "2027-03-31", nome = "Nome da pessoa" }`.
   No Streamlit Cloud, abra **Manage app → Settings → Secrets** e cole sob a tabela `[access_codes]`:

   ```toml
   [access_codes]
   ABCD-EFGH-JKLM = { validade = "2027-03-31", nome = "Nome da pessoa" }
   ```

3. Envie o código para a pessoa por um canal privado.

O código vale até o fim do dia da validade, no horário de Madri. Para revogar, apague a linha
dos secrets: a pessoa perde o acesso na próxima interação. Depois de 5 tentativas erradas, o
formulário bloqueia por 10 minutos naquela sessão do navegador.

## Executar localmente

Requer Python 3.10+.

```bash
pip install -r requirements.txt
```

```bash
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
```

Edite `.streamlit/secrets.toml` com um código de teste e rode:

```bash
streamlit run app.py
```

Testes:

```bash
pip install pytest && python -m pytest -q
```

## Deploy no Streamlit Community Cloud

1. Em <https://share.streamlit.io>, clique em **Create app** e escolha este repositório.
2. Escolha a branch e o arquivo principal `app.py`.
3. Em **Advanced settings → Secrets**, cole a tabela `[access_codes]`.
4. Clique em **Deploy**.

## Aviso

O painel não coleta, armazena nem verifica anúncios. Os valores da calculadora são estimativas e
não substituem a leitura do contrato nem orientação jurídica.
