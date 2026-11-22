# Arquitetura da extração

O pacote em `src/climatelab/` concentra a descoberta e a leitura dos arquivos. A extração preserva os CSVs de origem. Ao consumir o lote, cada resultado contém um arquivo inteiro em memória.

```mermaid
flowchart LR
    CSV["CSVs anuais do INMET"] --> P["DataPaths"]
    P --> E["ExtractInmet"]
    E --> M["Metadados da estação"]
    E --> H["Cabeçalho das observações"]
    E --> O["Linhas de observação"]
```

## Interfaces

| Interface | Comportamento atual |
| --- | --- |
| `DataPaths.csv_paths(year)` | Lista os arquivos diretamente em `data/raw/inmet/<ano>/`, ordenados por caminho. Aceita variações de caixa na extensão `.csv`. A raiz padrão é relativa ao diretório de trabalho. |
| `ExtractInmet(year)` | Consulta a pasta anual no construtor e guarda a lista de caminhos em `paths`. Arquivos adicionados depois da construção exigem uma nova instância para entrar na descoberta. |
| `inmet_paths()` | Ao consumir o iterador, valida o nome de cada arquivo e produz pares `(identificador, caminho)`, como `("A620_2024", caminho)`. |
| `read_inmet_csv(file)` | Recebe um `Path`, lê seu conteúdo e devolve `(metadados, cabecalho, observacoes)`. Metadados e observações são listas de registros (`list[list[str]]`), e o cabeçalho é uma `list[str]`. |
| `iter_file_records()` | Ao avançar o iterador, entrega `(identificador, caminho, metadados, cabecalho, observacoes)` para o próximo arquivo aceito. |

Use `inmet_paths()` para listar caminhos sem abrir os CSVs. A validação de nome pertence à descoberta. A leitura direta verifica o conteúdo do caminho recebido. [Formato do INMET](fontes.md) · [Exemplo de leitura individual](preparacao.md#primeira-leitura)

## Falhas e limites

| Situação | Momento e comportamento |
| --- | --- |
| Pasta anual ausente ou caminho anual que aponta para um arquivo | O construtor propaga `FileNotFoundError` ou `NotADirectoryError`, respectivamente. |
| Pasta existente sem CSVs | `DataPaths.csv_paths(year)` retorna uma lista vazia. Ao iniciar o consumo de qualquer iterador do extrator, ocorre `NoInmetFilesFoundError`. |
| Nome ou código inválido, data inválida ou invertida, ano final divergente | `inmet_paths()` registra um aviso com nome do arquivo, tipo da exceção e motivo, e segue para o próximo caminho. Se todos os nomes forem rejeitados, o iterador se esgota sem resultados. |
| Identificador repetido | Dois arquivos válidos da mesma estação e ano geram dois resultados com o mesmo identificador. O caminho distingue os arquivos. |
| CSV vazio ou incompleto | A leitura direta lança `EmptyInmetFileError` se encontrar fim de arquivo ou registro em branco nas oito posições de metadados, se faltar o cabeçalho ou se não houver observações. |
| Erro de sintaxe ou estrutura | A leitura direta lança `InvalidInmetCsvStructureError` para sintaxe CSV inválida, largura incorreta do cabeçalho ou das observações, ou par de rótulos temporais desconhecido. |
| Falha de leitura no lote | O lote registra um aviso com arquivo, tipo e motivo e continua após os dois erros de domínio acima, `FileNotFoundError`, `IsADirectoryError` ou `PermissionError`. Se todos os arquivos forem rejeitados, o iterador se esgota. Outros erros propagam. |

A identificação usa o código da estação (uma letra maiúscula e três dígitos) e o ano da data final do nome. A estação pode ter espaços, acentos e `_` no nome. O extrator confere a ordem das datas e compara o ano final com o solicitado. [Código do extrator](../src/climatelab/etl/extract.py) · [Exceções de domínio](../src/climatelab/exceptions/inmet_exception.py) · [Cenários da suíte](../tests/README.md)

## Destinos previstos

A estrutura reserva `data/processed/` para as séries preparadas a partir dos CSVs do INMET. Tabelas e figuras de análises terão como destino `outputs/tables/` e `outputs/figures/`. A transformação, a validação temporal e a geração desses resultados continuam planejadas.
