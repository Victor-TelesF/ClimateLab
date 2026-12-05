# 🌦️ ClimateLab

[![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![uv](https://img.shields.io/badge/uv-Astral-blueviolet?style=for-the-badge&logo=astral&logoColor=white)](https://docs.astral.sh/uv/)
[![pytest](https://img.shields.io/badge/Tests-pytest-orange?style=for-the-badge&logo=pytest&logoColor=white)](#testes)

Pipeline de engenharia de dados meteorológicos para as estações automáticas do **INMET**. O objetivo é processar as séries históricas anuais em lote, preservar os CSVs originais e publicar no **PostgreSQL** observações com qualidade, linhagem e auditoria, para consumo por projetos externos de pesquisa, visualização e modelagem.

## Pipeline

```mermaid
flowchart LR
    raw["📂 CSVs INMET"] --> ext["🐍 Extract v1<br/>(Implementado)"]
    ext --> trf["⚡ Transform<br/>Polars → Parquet"]
    trf --> load["🦆 Load<br/>DuckDB → staging"]
    load --> pg["🐘 PostgreSQL"]

    classDef done fill:#065f46,stroke:#10b981,color:#ecfdf5;
    classDef plan fill:#0f172a,stroke:#38bdf8,stroke-dasharray:5 4,color:#e2e8f0;
    class ext done;
    class trf,load,pg plan;
```

| Etapa | Estado | Escopo |
| --- | --- | --- |
| 1. Extract | Implementada (v1) | Descoberta por ano, validação de nome e estrutura, leitura em lote com a biblioteca padrão. |
| 2. Transform | Planejada | Esquema, tipos, unidades e timestamps, regras de qualidade, quarentena e saída em Parquet (Polars). |
| 3. Database Design | Planejada | Modelagem SQL, restrições e migrações versionadas. |
| 4. Load | Planejada | Parquet → staging via DuckDB (extensão `postgres`) e publicação transacional e idempotente. |
| 5. Pipeline Integration | Planejada | Coleta automática dos CSVs, execução ponta a ponta por comando local, configuração centralizada, PostgreSQL em Docker Compose e CI para os testes. |
| 6. Performance & Observability | Planejada | Tempo, CPU, RAM, I/O, vazão e métricas de qualidade por execução. |

## Início rápido

Requer **Python 3.14** e **uv**. Na raiz do repositório:

```bash
uv sync --locked
```

1. Baixe o pacote anual (por exemplo, **ANO 2024 (AUTOMÁTICA)**) no [portal de dados históricos do INMET](https://portal.inmet.gov.br/dadoshistoricos/).
2. Extraia os CSVs diretamente em `data/raw/inmet/<ano>/`, preservando os nomes originais.
3. Abra o interpretador com `uv run --locked python`:

```python
from climatelab.etl.extract import InmetExtractor

extrator = InmetExtractor(year=2024)

for registro in extrator.iter_file_records():
    print(registro.file_id, registro.path.name, len(registro.rows))
```

Os arquivos rejeitados geram um aviso no log. Para gravá-los em `logs/climatelab.log`, chame `configure_logging()` de `climatelab.logging_config` antes da leitura.

## Extract v1

O construtor de `InmetExtractor` descobre os CSVs da pasta anual (`DataPaths.csv_paths`, ordenados por caminho). `iter_file_records()` abre um arquivo por vez, conforme o consumo, e entrega um `InmetFileRecord` por CSV aceito. Para incluir CSVs adicionados depois, crie uma nova instância.

| Campo de `InmetFileRecord` | Tipo | Conteúdo |
| --- | --- | --- |
| `file_id` | `str` | Código da estação e ano final do nome, como `A620_2024`. |
| `path` | `Path` | CSV de origem. |
| `metadata` | `list[list[str]]` | Os 8 registros de metadados, na ordem do arquivo. |
| `header` | `list[str]` | Os 20 campos do cabeçalho das observações. |
| `rows` | `list[list[str]]` | Observações na ordem do arquivo, todas como texto. |

### Formato aceito

- Nome original, como `INMET_SE_RJ_A620_CAMPOS DOS GOYTACAZES - SAO TOME_01-01-2024_A_31-12-2024.CSV`. O código da estação (uma letra e três dígitos) e o ano da data final formam o `file_id`. O nome da estação pode ter espaços, acentos e `_`.
- Latin-1, delimitador `;`, `csv.reader` com `strict=True`.
- Linhas 1 a 8: metadados. Linha 9: cabeçalho com 20 campos, começando por `Data`/`Hora UTC` ou `DATA (YYYY-MM-DD)`/`HORA (UTC)`. O 20º campo pode ser um rótulo vazio (`;` final).
- Pelo menos uma observação, todas com a mesma largura do cabeçalho.
- Os valores não são interpretados: vazio chega como `""`, zero como `"0"`, decimal como `"23,6"`, e sentinelas como `NA`, `NULL`, `N/A` e `-9999` mantêm a grafia original. A interpretação é papel da Transform.

### Falhas

| Situação | Comportamento |
| --- | --- |
| Pasta anual ausente ou que é um arquivo | O construtor lança `FileNotFoundError` ou `NotADirectoryError`. |
| Pasta sem CSVs | `csv_paths` devolve lista vazia. O primeiro avanço do iterador lança `NoInmetFilesFoundError`. |
| Nome inválido, data inválida ou invertida, ano final diferente do solicitado | Aviso no log e segue para o próximo arquivo. |
| CSV vazio, sem metadados completos, sem cabeçalho ou sem observações | Aviso com `EmptyInmetFileError` e segue. |
| Sintaxe CSV inválida, cabeçalho desconhecido ou com largura incorreta, observação com largura diferente | Aviso com `InvalidInmetCsvStructureError` e segue. |
| `FileNotFoundError`, `IsADirectoryError` ou `PermissionError` ao abrir | Aviso e segue. |
| Todos os CSVs rejeitados | O iterador se esgota sem registros. |
| Mesma estação e ano em dois arquivos | Dois registros com o mesmo `file_id`. O `path` os distingue. |
| Qualquer outro erro de leitura | Propaga. |

Cada aviso informa arquivo, tipo da exceção e motivo.

## Testes

```bash
uv run --locked pytest -q
```

A suíte cobre a Extract v1 e a descoberta de arquivos. Usa só CSVs sintéticos em diretórios temporários (fixtures em `tests/conftest.py`) e dispensa banco, Docker e dados reais. Os testes de integração com o PostgreSQL entram com a etapa 4.

| Arquivo | Foco |
| --- | --- |
| `test_data_paths.py` | Seleção do ano, extensões, ordem, pasta vazia, ausente ou inválida. |
| `test_extract_inmet.py` | Campos do registro, ordem, acentos, vazios, zeros, sentinelas e leitura sob demanda. |
| `test_extract_inmet_errors.py` | Erros de estrutura, avisos, continuidade do lote e duplicatas de estação/ano. |
| `test_extract_inmet_contract.py` | Nomes e datas, causa do erro de sintaxe, falhas de abertura e erro inesperado. |
| `test_historical_profiles.py` | Perfis sintéticos de 2000, 2010 e 2024. |

## Decisões em aberto

- **Formatos de origem:** aceitar ou não 19 campos no cabeçalho, e como validar metadados, rótulos repetidos e o campo final sem nome. Os testes atuais exigem 20 campos.
- **Transform e Parquet:** esquema das saídas, sentinelas e limites por variável, critérios de quarentena, vínculo com a linha de origem, particionamento e retenção.
- **Banco e carga:** chave de uma observação, regra para conflitos, unidade de transação e estratégia de reprocessamento.
- **Operação:** como coletar e armazenar métricas das execuções.

O pipeline roda **localmente**: só o PostgreSQL usa Docker (Compose), e o restante executa na máquina com `uv`. Ficam **fora do escopo** a execução em nuvem, a containerização do pipeline, a análise exploratória, a pesquisa climática, dashboards e modelos de aprendizado de máquina. Esses projetos poderão consumir os dados publicados.

## Estrutura

```text
ClimateLab/
├── data/raw/inmet/<ano>/   # CSVs originais do INMET (imutáveis)
├── data/processed/         # Destino previsto das saídas intermediárias
├── notebooks/              # Notebooks históricos (grupo `notebooks` do uv)
├── outputs/                # Figuras e tabelas auxiliares
├── src/climatelab/
│   ├── etl/                # InmetExtractor
│   ├── exceptions.py       # Exceções de domínio
│   ├── logging_config.py   # configure_logging
│   ├── models.py           # InmetFileRecord
│   └── utils/              # DataPaths, ColumnName
├── tests/                  # Suíte pytest
└── pyproject.toml          # Dependências e configuração
```

Os notebooks são anteriores à API atual e podem não executar. Para abri-los: `uv run --locked --group notebooks jupyter lab`.

## Fonte dos dados

Ao redistribuir dados derivados deste pipeline, atribua a fonte ao **INMET** ([históricos anuais](https://portal.inmet.gov.br/dadoshistoricos/) · [catálogo de estações](https://portal.inmet.gov.br/paginas/catalogoaut/)) e preserve estação, período e arquivo de origem.
