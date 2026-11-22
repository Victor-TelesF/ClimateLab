# Preparação local

## Ambiente Python

Use Python 3.14 e uv. Na raiz do repositório, o comando abaixo cria a `.venv` e instala o pacote local e as dependências do lockfile, incluindo pytest no grupo de desenvolvimento. [Instalação do uv](https://docs.astral.sh/uv/getting-started/installation/)

```bash
uv sync --locked
```

A suíte pode ser executada assim que o ambiente estiver pronto. [Execução e cobertura dos testes](../tests/README.md)

## Dados do INMET

1. No portal do INMET, selecione **ANO 2024 (AUTOMÁTICA)** e baixe o ZIP. Os arquivos meteorológicos são obtidos separadamente do clone. [Históricos anuais](https://portal.inmet.gov.br/dadoshistoricos)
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

## Notebook de inventário

O inventário registra uma exploração anterior. A célula de leitura ainda chama o método removido `inmet_dataframe()` e precisa de adaptação para ser reexecutada com o extrator atual. Para explorar os exemplos acima no JupyterLab, inicie-o na raiz e selecione o kernel Python da `.venv`. [Notebook de inventário](../notebooks/01-inventario.ipynb)

```bash
uv run --locked jupyter lab
```
