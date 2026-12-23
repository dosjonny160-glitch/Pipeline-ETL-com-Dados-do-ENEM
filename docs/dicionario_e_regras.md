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
| Presença | TP_PRESENCA_CN/CH/LC/MT/REDACAO | Opcional por área; código 1 indica presença. Códigos não nulos diferentes de 0, 1 e 2 interrompem a execução até revisão do Leia-me. |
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
| total_inscritos | inteiro ou nulo | Quantidade de registros de inscrição no grupo; suprimida quando o grupo total está abaixo do limite. |
| grupo_suprimido | booleano | Verdadeiro quando o grupo total está abaixo do limite mínimo. Não substitui a verificação de supressão por área. |
| participantes_cn/ch/lc/mt/redacao | inteiro ou nulo | Registros com presença confirmada por área; suprimidos quando a contagem da área fica abaixo do limite. |
| notas_validas_cn/ch/lc/mt/redacao | inteiro ou nulo | Quantidade de notas elegíveis e válidas; suprimida quando a contagem da área fica abaixo do limite. |
| nota_media_cn/ch/lc/mt/redacao | decimal ou nulo | Média da nota entre registros elegíveis por área; suprimida quando participantes ou notas válidas ficam abaixo do limite. |

## 4. Qualidade, agregação e privacidade

- Ano e UF de prova são campos obrigatórios; arquivo sem qualquer deles é rejeitado.
- Apenas siglas e códigos IBGE de UFs reconhecidos são mapeados; outros valores viram Não informada e são contabilizados no relatório.
- A execução deve conter somente o ano configurado; arquivo com outra edição é rejeitado antes de salvar o Parquet.
- Notas menores que zero ou maiores que 1.000 são classificadas como inválidas e não entram nas médias.
- Código de presença igual a 1 conta como presente. Códigos nulos permanecem sem confirmação de presença; códigos não nulos diferentes de 0, 1 ou 2 fazem a execução falhar para que a regra da edição seja conferida, em vez de classificá-los silenciosamente como ausência.
- Registros com atributos demográficos faltantes permanecem na categoria Não informado.
- Valores ausentes nunca são preenchidos com zero sem regra explícita.
- A supressão é aplicada em dois níveis: ao grupo inteiro, quando total_inscritos fica abaixo do limite; e separadamente a cada área. A contagem de participantes é ocultada quando participantes daquela área fica abaixo do limite. A contagem de notas válidas e a média são ocultadas quando notas válidas daquela área ficam abaixo do limite.
- O limite local padrão é cinco registros por grupo. A execução automatizada de publicação define ENEM_MIN_GROUP_SIZE=20; o limite efetivo deve ser informado ao divulgar qualquer resultado.
- grupo_suprimido indica somente supressão do grupo inteiro. Uma métrica de área nula também pode significar que a amostra correspondente não atingiu o limite ou que não havia nota válida; consulte o relatório de qualidade e as regras de cada área.
- O campo total_inscritos é a contagem de linhas do arquivo por grupo, não uma afirmação de indivíduos únicos.

A supressão reduz a exposição de grupos pequenos, mas não é uma garantia matemática contra reidentificação por cruzamento de filtros. Antes de divulgar resultados em novos recortes, avalie categorias raras e combinações de atributos que possam permitir inferências indiretas.
