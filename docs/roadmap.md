# Roadmap do ClimateLab

A Extract v1 está implementada. Polars e DuckDB já constam no ambiente do projeto. As etapas 2 a 6 seguem planejadas, sem implementação em andamento no repositório. O fluxo entre elas está descrito na [arquitetura](arquitetura.md).

| Etapa | Estado | Entrega e verificação |
| --- | --- | --- |
| 1. Extract | Implementada (v1) | Descoberta por ano, validação de nome e estrutura, leitura individual ou em lote e avisos para rejeições recuperáveis. A suíte usa CSVs sintéticos. [Contrato e limites de cobertura](../tests/README.md) |
| 2. Transform | Planejada | Definir contratos de entrada e saída e avaliar as expressões do Polars com amostras dos perfis aceitos. Padronizar esquema, tipos, unidades e timestamps. Aplicar regras de qualidade, registrar auditoria e quarentena e exportar para Parquet. Cobrir conversões, classificações e preservação dos valores originais com testes unitários. |
| 3. Database Design | Planejada | Elaborar os modelos conceitual, lógico e físico. Definir schemas, tabelas, relacionamentos, chaves, restrições, usuários e permissões. Versionar os scripts SQL e as migrações do PostgreSQL. |
| 4. Load | Planejada | Integrar DuckDB e PostgreSQL, carregar Parquet em lotes via staging e resolver conflitos ao publicar. Testar integridade referencial, atomicidade, repetição idempotente e recuperação após falhas de conexão ou persistência. |
| 5. Pipeline Integration | Planejada | Integrar Extract, Transform e Load sob configuração centralizada. Automatizar a execução em Python, preparar o ambiente com Docker e documentar como executá-lo. Verificar o percurso de um CSV até o destino em testes de ponta a ponta. |
| 6. Performance and Observability | Planejada | Medir tempo, uso de CPU, pico de RAM, bytes lidos e escritos e vazão em registros por segundo. Acompanhar contagens de observações, ocorrências de qualidade e rejeições. Comparar estratégias de transformação e carga com as mesmas entradas e usar os gargalos medidos para orientar otimizações. |

## Decisões em avaliação

- **Formatos de origem.** O leitor v1 exige 20 campos no cabeçalho. A eventual aceitação de 19 campos nomeados e mudanças na validação dos metadados, rótulos repetidos e campo final dependem de uma decisão de contrato. As lacunas de teste conhecidas estão na [documentação da suíte](../tests/README.md#expectativas-e-limites).
- **Transform e Parquet.** Definir o esquema de cada saída, as sentinelas e os limites por variável e perfil, os critérios de quarentena e o vínculo com o registro de origem. Escolher o particionamento, a organização física e a retenção dos arquivos.
- **Banco e carga.** Definir a chave de uma observação, a regra para dados conflitantes, a unidade de transação e a estratégia de reprocessamento. Avaliar Psycopg 3 apenas se surgir uma operação administrativa ou transacional que a extensão `postgres` não atenda adequadamente. Uma comparação de vazão com `COPY` exigirá um benchmark equivalente.
- **Operação.** Selecionar a forma de coletar e armazenar métricas a partir das necessidades das execuções. O serviço PostgreSQL deverá continuar disponível aos consumidores entre execuções do pipeline.

**Fora do escopo deste repositório** ficam análise exploratória, pesquisa climática, visualizações estatísticas, dashboards e modelos de aprendizado de máquina. Esses projetos poderão consumir os dados publicados.
