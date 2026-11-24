# 🌦️ ClimateLab

[![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![uv](https://img.shields.io/badge/uv-Astral-blueviolet?style=for-the-badge&logo=astral&logoColor=white)](https://docs.astral.sh/uv/)
[![pytest](https://img.shields.io/badge/Tests-pytest-orange?style=for-the-badge&logo=pytest&logoColor=white)](tests/README.md)

Pipeline de engenharia de dados meteorológicos para as estações automáticas do **INMET** (Instituto Nacional de Meteorologia). O objetivo do projeto é processar séries históricas em lote, preservar integralmente os CSVs originais e publicar no **PostgreSQL** observações com qualidade, linhagem e auditoria documentadas para consumo por projetos externos de pesquisa, visualização e modelagem.

[Arquitetura](docs/arquitetura.md) · [Fontes INMET](docs/fontes.md) · [Preparação local](docs/preparacao.md) · [Roadmap](docs/roadmap.md) · [Testes](tests/README.md)

---

## Visão geral da arquitetura

O projeto separa a preservação e validação inicial dos dados brutos (**Extract**), o tratamento e validação de domínio (**Transform**) e a publicação relacional (**Load**):

```mermaid
flowchart LR
    raw["📂 INMET CSVs<br/>Dados brutos anuais"] --> ext["🐍 Extract v1<br/>Validação & leitura<br/>(Implementado)"]
    ext --> trf["⚡ Transform<br/>Polars → Parquet<br/>(Planejado)"]
    trf --> load["🦆 Load<br/>DuckDB → Staging<br/>(Planejado)"]
    load --> pg["🐘 PostgreSQL<br/>Dados & Auditoria<br/>(Planejado)"]

    classDef raw fill:#1e293b,stroke:#64748b,color:#f8fafc,stroke-width:1.5px;
    classDef done fill:#065f46,stroke:#10b981,color:#ecfdf5,stroke-width:2px;
    classDef plan fill:#0f172a,stroke:#38bdf8,stroke-dasharray:5 4,color:#e2e8f0,stroke-width:1.5px;

    class raw raw;
    class ext done;
    class trf,load,pg plan;
```

## Estado do pipeline

| Etapa | Estado | Escopo e tecnologia | Detalhes |
| --- | --- | --- | --- |
| **1. Extract** | Implementada (v1) | Descoberta anual, validação de nomes/estrutura e leitura em lote com biblioteca padrão do Python | [Interfaces](docs/arquitetura.md#interfaces) |
| **2. Transform** | Planejada | Padronização de esquema, unidades e timestamps, regras físicas, quarentena e saída em Parquet com **Polars** | [Transform e Parquet](docs/arquitetura.md#transform-e-parquet-planejados) |
| **3. Database Design** | Planejada | Modelagem SQL (`metadata`, `weather`, `quality`, `audit`, `staging`), restrições e migrações versionadas | [Esquema proposto](docs/arquitetura.md#load-e-postgresql-planejados) |
| **4. Load** | Planejada | Transferência Parquet → staging via **DuckDB** (`postgres`) e publicação transacional idempotente no **PostgreSQL** | [Load e PostgreSQL](docs/arquitetura.md#load-e-postgresql-planejados) |
| **5. Pipeline Integration** | Planejada | Orquestração ponta a ponta, configuração centralizada e ambiente integrado com Docker | [Roadmap](docs/roadmap.md) |
| **6. Performance & Observability** | Planejada | Medição de tempo, CPU, pico de RAM, I/O, vazão e métricas de qualidade por execução | [Roadmap](docs/roadmap.md) |

### O que a Extract v1 já entrega

- **Descoberta por ano:** localiza os CSVs diretamente em `data/raw/inmet/<ano>/` de forma ordenada (`DataPaths`).
- **Validação de identificação e período:** extrai código da estação e ano final a partir do nome oficial do arquivo, verificando formato, validade e ordem das datas e compatibilidade com o ano solicitado (`ExtractInmet.inmet_paths`).
- **Fidelidade aos dados brutos:** lê em Latin-1 (`;`, `strict=True`) e preserva metadados, cabeçalho de 20 colunas e observações como texto (`""`, `"0"`, decimais com vírgula e sentinelas como `NA`, `NULL`, `N/A` e `-9999`), sem alterar os arquivos originais.
- **Tolerância a falhas no lote:** na iteração em lote (`iter_file_records`), rejeições recuperáveis registram aviso com arquivo, tipo e motivo no log e a leitura segue para o próximo CSV.

## Início rápido

### Pré-requisitos e testes

Na raiz do repositório, com **Python 3.14** (`.python-version` fixa `3.14.4`) e **uv** instalados:

```bash
uv sync --locked
uv run --locked pytest -q
```

A suíte de testes usa apenas CSVs sintéticos em diretórios temporários e dispensa banco de dados, Docker ou arquivos reais do INMET. Veja os cenários cobertos e limites conhecidos em [tests/README.md](tests/README.md).

### Leitura de dados reais do INMET

1. Baixe os arquivos anuais no [portal de dados históricos do INMET](https://portal.inmet.gov.br/dadoshistoricos/) e extraia os CSVs diretamente em `data/raw/inmet/<ano>/`, preservando os nomes originais.
2. Execute a leitura pela API atual da extração com `uv run --locked python`:

```python
from climatelab.etl.extract import ExtractInmet

extrator = ExtractInmet(year=2024)

for identificador, arquivo, metadados, cabecalho, observacoes in extrator.iter_file_records():
    print(identificador, arquivo.name, len(metadados), len(cabecalho), len(observacoes))
```

Para leitura individual de um arquivo específico ou detalhes sobre exceções (`FileNotFoundError`, `NoInmetFilesFoundError`, `EmptyInmetFileError`, `InvalidInmetCsvStructureError`), consulte o [guia de preparação local](docs/preparacao.md#primeira-leitura).

## Estrutura do repositório

```text
ClimateLab/
├── data/
│   ├── raw/inmet/          # CSVs anuais originais do INMET (imutáveis)
│   └── processed/          # Destino previsto para saídas intermediárias
├── docs/                   # Arquitetura, formato das fontes, preparação e roadmap
├── notebooks/              # Notebooks históricos de inventário e comparação de formatos
├── outputs/                # Figuras e tabelas auxiliares
├── src/climatelab/
│   ├── etl/                # Implementação da camada Extract (ExtractInmet)
│   ├── exceptions/         # Exceções de domínio do INMET
│   └── utils/              # Descoberta de caminhos (DataPaths) e nomes de colunas
├── tests/                  # Suíte unitária e de contrato em pytest
└── pyproject.toml          # Dependências (Polars, DuckDB, pytest) e configuração
```

## Documentação e atribuição da fonte

| Documento | Conteúdo |
| --- | --- |
| [docs/arquitetura.md](docs/arquitetura.md) | Contratos da Extract v1, comportamento em falhas e arquitetura-alvo |
| [docs/fontes.md](docs/fontes.md) | Formato dos CSVs do INMET e regras aceitas pelo leitor atual |
| [docs/preparacao.md](docs/preparacao.md) | Setup do ambiente, download dos dados, primeira leitura e notebooks |
| [docs/roadmap.md](docs/roadmap.md) | Fases do projeto, decisões em avaliação e o que fica fora do escopo |
| [tests/README.md](tests/README.md) | Escopo da suíte pytest, fixtures e lacunas de cobertura conhecidas |

Ao redistribuir dados derivados ou análises a partir deste pipeline, atribua a fonte ao **INMET** e preserve a identificação de estação, período e arquivo de origem.
