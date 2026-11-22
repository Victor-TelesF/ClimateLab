# Testes da extração do INMET

Na raiz do repositório, prepare o ambiente e execute a suíte com pytest.

```bash
uv sync --locked
uv run --locked pytest -q
```

As fixtures criam CSVs sintéticos em diretórios temporários e redirecionam a origem do extrator. Nos cenários de lote, prepare os arquivos antes de instanciar `ExtractInmet`, que descobre os caminhos no construtor. Os testes de leitura exercitam o parser real de `csv`. Alguns testes do iterador simulam o leitor para isolar a ordem das chamadas e a reação a erros. [Fixtures](conftest.py)

| Arquivo | Cenários exercitados |
| --- | --- |
| [test_data_paths.py](test_data_paths.py) | Seleção do ano, extensões CSV, ordem dos caminhos, pasta vazia, ausente ou inválida. |
| [test_extract_inmet.py](test_extract_inmet.py) | Conteúdo e ordem dos registros brutos, acentos, campos vazios, zeros, sentinelas, observações repetidas e leitura sob demanda. |
| [test_extract_inmet_errors.py](test_extract_inmet_errors.py) | Erros de estrutura, avisos e continuidade do lote, preservação de arquivos distintos com a mesma estação e ano. |
| [test_extract_inmet_contract.py](test_extract_inmet_contract.py) | Nomes e datas, ordem das leituras, tradução de erro de sintaxe CSV, arquivo que desaparece após a descoberta e propagação de erro inesperado. |
| [test_inmet_csv_format.py](test_inmet_csv_format.py) | Leitura em lote de exemplos sintéticos dos perfis de 2000, 2010 e 2024, com rótulos temporais e dados brutos correspondentes. |

## Expectativas e limites

Os testes esperam que o construtor sinalize pasta ausente ou caminho anual que seja um arquivo. Para uma pasta existente sem CSVs, esperam `NoInmetFilesFoundError` no primeiro avanço dos iteradores. A leitura do conteúdo começa ao consumir o lote.

Os testes atuais exigem 20 campos no cabeçalho, inclusive quando o último rótulo é vazio. Esperam preservar chaves de metadados desconhecidas ou repetidas, registros de metadados com um ou três campos, rótulos de medição repetidos e valores na coluna final sem nome. Para arquivos distintos da mesma estação e ano, conferem os dois caminhos e o conteúdo de cada um. [Estrutura aceita hoje](../docs/fontes.md#estrutura-aceita-pelo-leitor-atual)

Seguem em aberto a aceitação de um arquivo com apenas as 19 colunas nomeadas e o grau de validação dos metadados, dos rótulos repetidos e do campo final. Uma mudança nessas regras exige rever tanto o leitor quanto as expectativas acima.

Dois limites importam ao interpretar uma execução verde. Os testes de largura tornam a segunda observação curta ou longa, deixando descoberta a mesma falha na primeira observação. No lote, há um caso real de arquivo removido após a descoberta. Falta exercitar a continuidade após `PermissionError` ou após um caminho descoberto passar a apontar para um diretório. [Casos de largura](test_extract_inmet_errors.py) · [Casos do iterador](test_extract_inmet_contract.py)

## Execução de 22 de novembro de 2026

Na árvore de trabalho com alterações locais sobre `71cc8a4`, a suíte completa passou nos **102 casos**, com Python 3.14.4 e pytest 9.2.0.

```bash
.venv/bin/python -B -m pytest -q -p no:cacheprovider
```
