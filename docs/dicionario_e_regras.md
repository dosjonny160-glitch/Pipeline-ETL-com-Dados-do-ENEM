# Dicionário de dados e regras de negócio

## 1. Fonte

Microdados do ENEM publicados pelo Inep. O dicionário oficial contido no ZIP e o Leia-me específico da edição são a referência para interpretar os códigos. Os campos do projeto conservam os códigos de categoria originais quando não há uma tabela de decodificação confirmada.

## 2. Colunas de entrada reconhecidas

| Conceito | Colunas aceitas | Regra |
|---|---|---|
| Ano | NU_ANO, NU_ANO_ENEM, ANO, ANO_ENEM | Obrigatório; numérico. |
| UF de prova | SG_UF_PROVA, CO_UF_PROVA, UF_PROVA | Obrigatório; saída normalizada em sigla. |
| Sexo | TP_SEXO, SEXO | Opcional; mantém código original. |
| Faixa etária | TP_FAIXA_ETARIA, FAIXA_ETARIA | Opcional; mantém código original. |
| Cor/raça | TP_COR_RACA, COR_RACA | Opcional; mantém código original. |
| Tipo de escola | TP_ESCOLA, TIPO_ESCOLA | Opcional; mantém código original. |
| Situação de conclusão | TP_ST_CONCLUSAO, TP_SITUACAO_CONCLUSAO | Opcional; mantém código original. |
| Presença | TP_PRESENCA_CN/CH/LC/MT/REDACAO | Opcional por área; código 1 indica presença. |
| Nota | NU_NOTA_CN/CH/LC/MT/REDACAO | Opcional por área; valores numéricos de 0 a 1.000. |

O pipeline não usa NU_INSCRICAO como variável analítica ou coluna de saída. Colunas inesperadas permanecem fora da tabela agregada.

## 3. Tabela fato_desempenho_uf

**Granularidade:** ano × UF de aplicação × atributos de perfil disponíveis.

| Campo | Tipo | Definição |
|---|---|---|
| ano | inteiro | Ano da edição, conferido com o parâmetro de execução. |
| uf | texto | Sigla da UF de aplicação da prova. |
| sexo | texto | Código/valor de sexo na origem ou Não informado. |
| faixa_etaria | texto | Código de faixa etária na origem ou Não informado. |
| cor_raca | texto | Código de cor/raça na origem ou Não informado. |
| tipo_escola | texto | Código de tipo de escola na origem ou Não informado. |
| situacao_conclusao | texto | Código de situação de conclusão ou Não informado. |
| total_inscritos | inteiro ou nulo | Quantidade de registros de inscrição no grupo; suprimido abaixo do limite mínimo. |
| grupo_suprimido | booleano | Verdadeiro quando o grupo está abaixo do limite mínimo. |
| participantes_cn/ch/lc/mt/redacao | inteiro ou nulo | Registros com presença confirmada por área; suprimidos quando necessário. |
| notas_validas_cn/ch/lc/mt/redacao | inteiro ou nulo | Quantidade de notas elegíveis e válidas; suprimida quando necessário. |
| nota_media_cn/ch/lc/mt/redacao | decimal ou nulo | Média da nota entre registros elegíveis por área; nula quando não há notas. |

## 4. Qualidade e comportamento

- Ano e UF de prova são campos obrigatórios; arquivo sem qualquer deles é rejeitado.
- Apenas siglas e códigos IBGE de UFs reconhecidos são mapeados; outros valores viram Não informada e são contabilizados no relatório.
- A execução deve conter somente o ano configurado; arquivo com outra edição é rejeitado antes de salvar o Parquet.
- Notas menores que zero ou maiores que 1.000 são classificadas como inválidas e não entram nas médias.
- Código de presença igual a 1 conta como presente; outros códigos não são tratados como presença.
- Registros com atributos demográficos faltantes permanecem na categoria Não informado.
- Valores ausentes nunca são preenchidos com zero sem regra explícita.
- O limite de supressão padrão é cinco registros por grupo.
- O campo total_inscritos é a contagem de linhas do arquivo por grupo, não uma afirmação de indivíduos únicos.
