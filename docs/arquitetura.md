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

As áreas são mantidas separadas. Ausência de campo de nota não é transformada em zero. Códigos de presença 0, 1 e 2 são reconhecidos; só o código 1 confirma presença. Um código não nulo fora desse conjunto interrompe o ETL com diagnóstico para revisão do Leia-me da edição. Não é convertido automaticamente em ausência.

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

O parâmetro ENEM_MIN_GROUP_SIZE controla o limite mínimo de divulgação. O padrão local é cinco registros; o workflow público define o valor 20. O valor efetivo deve constar dos metadados da execução.

A supressão ocorre em dois níveis:
1. **Grupo completo:** quando total_inscritos fica abaixo do limite, total_inscritos e todas as métricas das áreas são ocultados e grupo_suprimido recebe verdadeiro.
2. **Área de prova:** mesmo quando o grupo geral atinge o limite, cada área é verificada separadamente. A contagem de participantes é ocultada se a quantidade de participantes daquela área fica abaixo do limite. A contagem de notas válidas e a média são ocultadas se a quantidade de notas válidas fica abaixo do limite.

A linha da área pode permanecer com valores nulos, e grupo_suprimido continua falso quando apenas a área foi suprimida. Portanto, nulo pode indicar ausência de nota válida ou amostra da área abaixo do limite; não interprete nulo como zero.

A supressão reduz a exposição de grupos pequenos, mas não substitui a revisão de risco de reidentificação. Antes de publicação externa, avalie categorias raras e combinações de atributos que possam permitir inferências indiretas.
