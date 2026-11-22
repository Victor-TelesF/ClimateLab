# 🌦️ ClimateLab

[![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![uv](https://img.shields.io/badge/uv-Astral-blueviolet?style=for-the-badge&logo=astral&logoColor=white)](https://docs.astral.sh/uv/)
[![pytest](https://img.shields.io/badge/Tests-pytest-orange?style=for-the-badge&logo=pytest&logoColor=white)](tests/README.md)
[![pandas](https://img.shields.io/badge/pandas-3.x-150458?style=for-the-badge&logo=pandas&logoColor=white)](https://pandas.pydata.org/)

O ClimateLab é um laboratório de engenharia e análise de dados meteorológicos das estações automáticas do INMET. Investiga como temperatura, umidade e chuva variam ao longo do tempo e como as lacunas de observação afetam a identificação de extremos e períodos secos.

## Estado atual

A extração localiza os CSVs anuais das estações automáticas do INMET e entrega os metadados, o cabeçalho e as observações de cada arquivo. As medições são preservadas como texto, inclusive zeros, campos vazios e sentinelas. Na leitura em lote, um CSV com nome ou estrutura inválida gera um aviso e a extração segue para o próximo arquivo. [Arquitetura da extração](docs/arquitetura.md)

## Execução local

Na raiz do repositório, use Python 3.14 e uv.

```bash
uv sync --locked
uv run --locked pytest -q
```

Os testes usam CSVs sintéticos. Para fazer a primeira leitura com dados reais, extraia os CSVs de 2024 em `data/raw/inmet/2024/` e siga o exemplo em Python. [Preparação e primeira leitura](docs/preparacao.md#primeira-leitura) · [Cenários e limites da suíte](tests/README.md)

## Próximas etapas

- Preparar as séries para análise, com tratamento de lacunas, sentinelas e datas.
- Medir a cobertura das séries e investigar extremos térmicos e períodos secos.

Ao publicar recortes ou análises, atribua os dados ao INMET e registre a estação, o período e o arquivo de origem. [Dados do INMET e unidades](docs/fontes.md)
