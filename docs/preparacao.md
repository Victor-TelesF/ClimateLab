# Preparação local

## Ambiente Python

Use uv na raiz do repositório. O projeto aceita Python 3.14 e o arquivo `.python-version` seleciona 3.14.4. O comando abaixo prepara a `.venv` a partir de `uv.lock` e inclui o grupo de desenvolvimento `dev`. [Instalação do uv](https://docs.astral.sh/uv/getting-started/installation/) · [Configuração do projeto](../pyproject.toml)

```bash
uv sync --locked
```

Polars e DuckDB são as dependências principais para as futuras etapas de transformação e carga. Ambos têm suporte nativo a Parquet. A Extract v1 usa a biblioteca padrão. Os testes rodam com pytest do grupo `dev`, usando somente arquivos sintéticos. [Execução e cobertura dos testes](../tests/README.md)

## Dados do INMET

1. No portal do INMET, selecione **ANO 2024 (AUTOMÁTICA)** e baixe o ZIP. Os arquivos meteorológicos são obtidos separadamente do clone. [Históricos anuais](https://portal.inmet.gov.br/dadoshistoricos/)
2. Extraia os CSVs diretamente em `data/raw/inmet/2024/`, preservando seus nomes. O extrator lista os arquivos nesse nível ao ser instanciado. Se adicionar CSVs depois, crie uma nova instância para incluí-los.

## Primeira leitura

Abra o interpretador com `uv run --locked python` na raiz do repositório. Com ao menos um CSV válido na pasta de 2024, o exemplo seleciona o primeiro caminho com nome aceito, lê o arquivo e mostra quantos registros de metadados, campos do cabeçalho e observações ele contém.

```python
from climatelab.etl.extract import ExtractInmet

extrator = ExtractInmet(year=2024)
identificador, arquivo = next(extrator.inmet_paths())
metadados, cabecalho, observacoes = extrator.read_inmet_csv(arquivo)
print(identificador, len(metadados), len(cabecalho), len(observacoes))
```

- `FileNotFoundError` ou `NotADirectoryError` no construtor indica um problema no caminho da pasta anual. Confira o diretório de trabalho e a estrutura de `data/raw/inmet/`.
- `NoInmetFilesFoundError` em `next()` indica que a pasta anual existe sem CSVs diretamente nela.
- `StopIteration` no primeiro `next()` de `inmet_paths()` indica que todos os nomes encontrados foram rejeitados. Confira os nomes originais e os motivos registrados no log.

Para processar a pasta inteira, use o iterador de lote. Ele registra os arquivos rejeitados e continua até esgotar os caminhos. [Falhas tratadas pelo lote](arquitetura.md#falhas-e-limites)

```python
for identificador, arquivo, metadados, cabecalho, observacoes in extrator.iter_file_records():
    print(identificador, arquivo.name, len(observacoes))
```

## Notebooks históricos

Para abrir os notebooks no JupyterLab, inclua o grupo opcional `notebooks` e selecione o kernel da `.venv`. Esse grupo reúne JupyterLab, ipykernel e pandas para o material histórico. [Grupos de dependências do uv](https://docs.astral.sh/uv/concepts/projects/dependencies/#dependency-groups)

```bash
uv run --locked --group notebooks jupyter lab
```

O inventário ainda chama o método removido `inmet_dataframe()`. Seu título identifica A620 e a célula seleciona A223. Para ler dados com a API atual, use o exemplo da primeira leitura. O segundo notebook compara cabeçalhos em arquivos locais de 2000, 2010 e 2024. [Inventário](../notebooks/01-inventario.ipynb) · [Comparação de formatos](../notebooks/testes.ipynb)

## Infraestrutura planejada

O PostgreSQL será um serviço externo com armazenamento próprio, acessível aos consumidores mesmo entre execuções do pipeline. Docker está previsto para reproduzir o ambiente integrado. A preparação da Extract e a execução de pytest dispensam esses componentes.

Na futura carga, o DuckDB usará a extensão oficial `postgres`. Na primeira instalação, `INSTALL` obtém a extensão do repositório do DuckDB. `LOAD` a disponibiliza na sessão que fará a transferência. Em Python, abra uma conexão com `duckdb.connect()` e use o método `execute()` dessa conexão para cada instrução SQL. [Extensão PostgreSQL do DuckDB](https://duckdb.org/docs/2.0/core_extensions/postgres/overview)

```sql
INSTALL postgres;
LOAD postgres;
```
