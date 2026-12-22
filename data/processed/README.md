# Dados processados

A DAG grava Parquet agregado em subpastas por edição, por exemplo ano=2025/. O relatório de qualidade é salvo junto ao Parquet. A saída não contém número de inscrição e aplica supressão de pequenos grupos pelo limite ENEM_MIN_GROUP_SIZE. Arquivos processados são artefatos de execução e não são versionados por padrão.
