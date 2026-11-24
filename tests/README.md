# Testes da extração do INMET

Na raiz do repositório, prepare o ambiente e execute a suíte com pytest.

```bash
uv sync --locked
uv run --locked pytest -q
```

A suíte cobre a Extract v1 e a descoberta de arquivos. Requer apenas o ambiente padrão com o grupo `dev` do uv. As fixtures criam CSVs sintéticos em diretórios temporários e redirecionam a origem do extrator. Nos cenários de lote, prepare os arquivos antes de instanciar `ExtractInmet`, que descobre os caminhos no construtor. Os testes de leitura exercitam o parser real de `csv`. Alguns testes do iterador simulam o leitor para isolar a ordem das chamadas e a reação a erros. [Fixtures](conftest.py)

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

Uma eventual mudança na aceitação de 19 colunas ou na validação de metadados, rótulos repetidos e campo final exigirá rever o contrato do leitor e as expectativas acima. [Decisões em avaliação](../docs/roadmap.md#decisões-em-avaliação)

Os testes cobrem largura incorreta na segunda observação e remoção de um arquivo após a descoberta. Falta exercitar largura incorreta na primeira observação e continuidade do lote após `PermissionError` ou `IsADirectoryError`. [Casos de largura](test_extract_inmet_errors.py) · [Casos do iterador](test_extract_inmet_contract.py)

Os testes unitários da Transform, os testes de integração e recuperação da carga e os testes de ponta a ponta fazem parte das próximas etapas do [roadmap](../docs/roadmap.md).
