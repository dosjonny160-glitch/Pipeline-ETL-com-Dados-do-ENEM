# Dados processados

A DAG foi projetada para gravar Parquet agregado em subpastas por edição, por exemplo `ano=2025/`. O relatório de qualidade é salvo junto ao Parquet. A saída não contém número de inscrição e aplica supressão de pequenos grupos pelo limite `ENEM_MIN_GROUP_SIZE`. Arquivos processados são artefatos de execução e não são versionados por padrão.

## Status da publicação

A execução automatizada da edição ENEM 2025 ainda não concluiu as etapas de validação e publicação. Portanto, esta pasta documenta o formato esperado das saídas, mas ainda não há snapshot agregado publicado para análise. O ZIP bruto e as linhas individuais nunca são publicados.
