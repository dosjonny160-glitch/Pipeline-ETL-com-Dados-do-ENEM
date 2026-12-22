# Arquitetura e desenho do ETL

## 1. Origem oficial

A origem da primeira execução é o pacote ZIP de Microdados do ENEM 2025, publicado no portal de Dados Abertos do Inep. O link de download pertence ao domínio download.inep.gov.br. O ano é configurável, mas o repositório não assume uma URL para uma edição sem que o endereço oficial seja confirmado.

## 2. Fluxo de dados

| Etapa | Componente | Entrada | Saída |
|---|---|---|---|
| Extract | download.py | URL oficial e edição | ZIP local, SHA-256 e manifesto |
| Inspect | inspect_archive | ZIP oficial | CSV, encoding, delimitador, colunas e mapeamento |
| Transform | transform_archive | CSV em chunks | Parquet agregado e relatório de qualidade |
| Load | load_to_postgres | Parquet agregado | fato_desempenho_uf no banco enem_dw |

A DAG Airflow define a dependência estrita entre download, inspeção, transformação e carga. A transformação só começa depois da inspeção. A carga só ocorre quando o Parquet é concluído com sucesso.

## 3. Chaves e granularidade

A granularidade da tabela analítica é:

**ano × UF de aplicação × sexo × faixa etária × cor/raça × tipo de escola × situação de conclusão**

Os campos de perfil opcionais ficam como Não informado quando não existem no leiaute da edição. Ano e UF de aplicação são obrigatórios. A origem geográfica deve ser SG_UF_PROVA ou CO_UF_PROVA; UF de residência não substitui UF de prova.

Cada linha agregada representa um grupo. O arquivo final não contém NU_INSCRICAO nem outra chave individual. O campo total_inscritos conta registros de inscrição no arquivo dentro do grupo e não deve ser interpretado como contagem de pessoas únicas sem verificação adicional do leiaute.

## 4. Agregação das notas

Para cada área do exame:
- participantes = registros com TP_PRESENCA da área igual a 1, quando o campo existe;
- sem campo de presença, participantes é o número de notas válidas;
- notas_validas = registros elegíveis com nota numérica no intervalo de 0 a 1.000;
- nota_media = soma das notas elegíveis dividida pela quantidade de notas válidas.

As áreas são mantidas separadas. Ausência de campo de nota não é transformada em zero. Presença com código diferente de 0, 1 ou 2 é contabilizada como código não mapeado no relatório; só o código 1 é tratado como presença confirmada.

## 5. Leitura em chunks

O CSV é lido diretamente do ZIP em blocos, com tamanho padrão de 200.000 linhas. Cada bloco gera somas e contagens por grupo. Os blocos parciais são consolidados antes de calcular as médias, de modo que a média final seja ponderada pela quantidade de notas válidas e não pela média simples das médias dos blocos.

## 6. Carga idempotente

A tabela fato recebe apenas uma edição por execução. A carga:
1. cria tabela de staging para o ano;
2. inicia transação no PostgreSQL;
3. cria a tabela final na primeira carga, se não existir;
4. remove os registros da edição que está sendo reprocessada;
5. insere os novos agregados da staging;
6. remove a staging e confirma a transação.

Se alguma etapa falhar, a transação não deixa a tabela final parcialmente substituída. O DAG limita execuções ativas simultâneas a uma para evitar colisão na staging.

## 7. Supressão de pequenos grupos

O parâmetro ENEM_MIN_GROUP_SIZE controla o limite mínimo de tamanho de grupo, padrão 5. Para grupos abaixo do limite, as métricas de contagem e nota são suprimidas e a coluna grupo_suprimido recebe verdadeiro. A linha permanece para auditoria de cobertura sem exibir o tamanho exato. O limite pode ser elevado conforme a política de divulgação adotada.

A supressão não substitui revisão de risco de reidentificação; antes de publicação externa, avalie também combinações raras de UF e atributos de perfil.
