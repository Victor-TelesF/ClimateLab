# Arquitetura do pipeline

O pipeline parte dos CSVs das estações automáticas do INMET. A Extract v1 está implementada em Python. O restante do fluxo mostra como as observações deverão chegar aos consumidores externos.

```mermaid
flowchart LR
    raw["📂 INMET CSVs<br/>CSVs anuais brutos"] --> ext["🐍 Extract v1<br/>Python stdlib<br/>(Implementado)"]
    ext --> trf["⚡ Transform<br/>Polars → Apache Parquet<br/>(Planejado)"]
    trf --> load["🦆 Load<br/>DuckDB · ext. postgres<br/>(Planejado)"]
    load --> pg["🐘 PostgreSQL<br/>Staging → Tabelas finais<br/>(Planejado)"]
    pg --> cons["📊 Consumidores<br/>Projetos externos"]

    classDef raw fill:#1e293b,stroke:#64748b,color:#f8fafc,stroke-width:1.5px;
    classDef done fill:#065f46,stroke:#10b981,color:#ecfdf5,stroke-width:2px;
    classDef plan fill:#0f172a,stroke:#38bdf8,stroke-dasharray:5 4,color:#e2e8f0,stroke-width:1.5px;

    class raw,cons raw;
    class ext done;
    class trf,load,pg plan;
```

## Interfaces

Na Extract v1, o construtor descobre caminhos e o iterador de lote abre um arquivo por vez, conforme o consumo. Cada resultado contém todas as observações daquele CSV em memória. [Descoberta](../src/climatelab/utils/data_paths.py) · [Leitor](../src/climatelab/etl/extract.py)

| Interface | Comportamento atual |
| --- | --- |
| `DataPaths.csv_paths(year)` | Lista os arquivos diretamente em `data/raw/inmet/<ano>/`, ordenados por caminho. Aceita variações de caixa na extensão `.csv`. A raiz padrão é relativa ao diretório de trabalho. |
| `ExtractInmet(year)` | Consulta a pasta anual no construtor e guarda a lista de caminhos em `paths`. Arquivos adicionados depois da construção exigem uma nova instância para entrar na descoberta. |
| `inmet_paths()` | Ao consumir o iterador, valida o nome de cada arquivo e produz pares `(identificador, caminho)`, como `("A620_2024", caminho)`. |
| `read_inmet_csv(file)` | Recebe um `Path`, lê seu conteúdo e devolve `(metadados, cabecalho, observacoes)`. Metadados e observações são listas de registros (`list[list[str]]`), e o cabeçalho é uma `list[str]`. |
| `iter_file_records()` | Ao avançar o iterador, entrega `(identificador, caminho, metadados, cabecalho, observacoes)` para o próximo arquivo aceito. |

Use `inmet_paths()` para validar nomes e listar caminhos sem abrir os CSVs. A leitura direta verifica apenas o conteúdo do caminho recebido e propaga falhas de acesso. O parser preserva os campos como texto, a ordem e as repetições. Os CSVs originais permanecem intactos. [Formato aceito pelo leitor](fontes.md#estrutura-aceita-pelo-leitor-atual) · [Exemplo de leitura individual](preparacao.md#primeira-leitura)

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

A identificação usa o código da estação (uma letra maiúscula e três dígitos) e o ano da data final do nome. A estação pode ter espaços, acentos e `_` no nome. O extrator confere a ordem das datas e compara o ano final com o solicitado. Uma falha estrutural invalida o arquivo inteiro. Os avisos de rejeição usam o logger do módulo. [Exceções de domínio](../src/climatelab/exceptions/inmet_exception.py) · [Cenários da suíte](../tests/README.md)

## Transform e Parquet (planejados)

A Transform receberá os registros brutos, padronizará o esquema, converterá tipos e normalizará unidades e timestamps. As regras deverão verificar limites físicos, consistência entre variáveis, duplicatas, conflitos e lacunas temporais. A implementação dará preferência a expressões nativas e vetorizadas do Polars, com a Lazy API e execução em streaming quando as operações permitirem. [Lazy API](https://docs.pola.rs/user-guide/lazy/using/) · [Streaming no Polars](https://docs.pola.rs/user-guide/concepts/streaming/)

| Condição da medição | Tratamento previsto |
| --- | --- |
| Ausente | Reconhecer campos vazios e sentinelas conforme o perfil de origem, registrar a ausência e preservar o zero medido. |
| Comprovadamente inválida | A regra poderá substituir o valor por `NULL`. A auditoria conservará o texto original, a regra e a ação. |
| Suspeita | Manter o valor e sinalizar a ocorrência para revisão. |

Campos ausentes e lacunas temporais permanecerão sem imputação. Apache Parquet será a fronteira entre transformação e carga. Os arquivos guardarão observações tratadas, ocorrências de qualidade, registros rejeitados ou em quarentena e metadados de rastreabilidade. Com essas quatro saídas, será possível repetir a carga de um lote sem refazer a transformação. Organização física, particionamento e retenção estão em avaliação.

## Load e PostgreSQL (planejados)

O DuckDB lerá Parquet, preparará os lotes e usará a extensão oficial `postgres` para transferi-los às tabelas de staging. A Load deverá registrar o resultado de cada operação e lidar com falhas de comunicação ou persistência. O PostgreSQL será o destino persistente e terá execução independente do pipeline para atender outros projetos. [Preparação da extensão](preparacao.md#infraestrutura-planejada)

A modelagem será feita diretamente em SQL, sem ORM na primeira versão. A proposta abaixo orienta a separação dos dados. Os nomes e relacionamentos definitivos serão definidos nas migrações.

| Schema proposto | Tabelas ou finalidade |
| --- | --- |
| `metadata` | `stations` e `source_files` para identificar estações e arquivos de origem. |
| `weather` | `observations` para as observações publicadas. |
| `quality` | `quality_issues` e `rejected_records` para ocorrências e rejeições. |
| `audit` | `pipeline_runs` e `processing_metrics` para execuções e métricas. |
| `staging` | `temporary_loading_tables` representa as tabelas de passagem para receber e conferir cada lote. Sua duração será definida na modelagem. |

Scripts SQL e migrações versionados deverão definir chaves primárias e estrangeiras, restrições de integridade e unicidade, índices, views, roles e permissões. A publicação de staging para as tabelas definitivas deverá resolver conflitos em lote dentro de uma transação. Funções, procedimentos e gatilhos serão avaliados conforme a necessidade.

## Qualidade, rastreabilidade e operação

Hoje, o lote fornece o caminho do arquivo, o identificador estação/ano e os registros brutos em ordem. A numeração usada nos erros de largura corresponde a registros CSV. O vínculo persistente de cada observação à sua linha física de origem faz parte da linhagem planejada.

| Conceito | Aplicação no pipeline |
| --- | --- |
| Qualidade dos dados (Data Quality) | A Extract verifica a estrutura do CSV. A Transform deverá classificar medições conforme as regras de domínio. |
| Linhagem (Data Lineage) | Vincular a observação publicada ao arquivo, ao identificador da estação, ao timestamp e, quando aplicável, à linha original. |
| Auditoria (Data Auditing) | Registrar a variável afetada, o valor original, a regra aplicada e sua versão, a classificação de qualidade, a ação tomada e a execução responsável. |
| Integridade (Data Integrity) | Usar chaves e restrições no PostgreSQL para impedir, por exemplo, uma observação vinculada a uma estação inexistente. |
| Idempotência (Idempotency) | Recarregar o mesmo lote sob as mesmas regras deve produzir o mesmo estado nas tabelas definitivas. A chave e a política de conflitos estão em aberto. |
| Atomicidade (Atomicity) | Confirmar a publicação do lote inteiro ou desfazer a tentativa em caso de falha. O limite da transação será definido no desenho da carga. |
| Reprodutibilidade (Reproducibility) | O uv fixa as dependências em `uv.lock`. O pipeline completo deverá também identificar entradas, configuração e versão das regras para repetir uma execução. |
| Observabilidade (Observability) | A extração já emite avisos por arquivo rejeitado. Estão previstas métricas de qualidade, vazão e consumo de recursos por execução. |

A sequência de implementação, os testes de recuperação e as medições de desempenho estão no [roadmap](roadmap.md).
