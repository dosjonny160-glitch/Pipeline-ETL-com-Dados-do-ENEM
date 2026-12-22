# Dados processados

A DAG grava Parquet agregado em subpastas por edição, por exemplo ano=2025/. O relatório de qualidade é salvo junto ao Parquet. A saída não contém número de inscrição e aplica supressão de pequenos grupos pelo limite ENEM_MIN_GROUP_SIZE. Arquivos processados são artefatos de execução e não são versionados por padrão.


## Snapshot automatizado publicado

O workflow publica Parquet agregado da edição ENEM 2025 e relatório de qualidade. O agrupamento omite a inscrição individual e aplica supressão de grupos menores que 20 registros na execução automatizada. O ZIP e as linhas individuais nunca são publicados.
