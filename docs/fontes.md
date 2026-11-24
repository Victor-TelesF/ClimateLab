# Dados meteorológicos do INMET

O ClimateLab lê os CSVs do pacote anual de estações automáticas do Instituto Nacional de Meteorologia (INMET). Cada arquivo reúne a identificação de uma estação e suas observações. Conserve o original em `data/raw/inmet/<ano>/`. Ao distribuir dados derivados, identifique o INMET como fonte e registre estação, período e arquivo de origem. [Históricos anuais](https://portal.inmet.gov.br/dadoshistoricos/) · [Catálogo de estações automáticas](https://portal.inmet.gov.br/paginas/catalogoaut/)

## Formato dos arquivos de 2024

| Parte do CSV | Conteúdo |
| --- | --- |
| Linhas 1 a 8 | Pares de campo e valor para região, UF, estação, código WMO, latitude, longitude, altitude e data de fundação. |
| Linha 9 | Cabeçalho das observações, com data, hora UTC e variáveis meteorológicas identificadas por nome e unidade. |
| Linhas seguintes | Registros horários. Entre as variáveis estão temperatura do ar de bulbo seco (°C), umidade relativa do ar (%) e precipitação total horária (mm). |

## Estrutura aceita pelo leitor atual

O leitor usa `csv.reader` com codificação Latin-1, delimitador `;` e `strict=True`. Trata os oito primeiros registros como metadados e exige que cada registro contenha pelo menos um campo. Preserva a ordem, as chaves repetidas e a quantidade de campos de cada registro.

O cabeçalho deve ter 20 campos e começar com um dos pares `Data` / `Hora UTC` ou `DATA (YYYY-MM-DD)` / `HORA (UTC)`. Um ponto e vírgula após o 19º rótulo produz um 20º campo vazio (`""`). O leitor preserva os demais rótulos, inclusive repetições. Exige ao menos uma observação e a mesma largura do cabeçalho em cada registro. Um valor presente sob o último rótulo vazio também é preservado. [Cenários de estrutura](../tests/test_extract_inmet_errors.py)

Preserve os nomes originais dos arquivos. Em `INMET_SE_RJ_A620_CAMPOS DOS GOYTACAZES - SAO TOME_01-01-2024_A_31-12-2024.CSV`, o extrator obtém `A620` do código da estação e `2024` da data final. As datas do nome indicam o período declarado. A verificação de lacunas nas observações está prevista na Transform. [Validação dos nomes](arquitetura.md#falhas-e-limites)

Data e hora ficam em colunas separadas. Uma medição em branco chega como `""`, zero como `"0"` e um decimal como `"23,6"`. Literais como `NA`, `NULL`, `N/A` e `-9999` conservam a grafia original. A interpretação de datas, unidades e marcadores de ausência caberá à Transform. [Preparação e primeira leitura](preparacao.md#primeira-leitura)
