# Pipeline ETL — Microdados do ENEM | Python + Apache Airflow

Projeto de engenharia e análise de dados para orquestrar a extração, validação, transformação e carga de microdados do Exame Nacional do Ensino Médio (ENEM). A solução utiliza Python, Pandas, Parquet, PostgreSQL e Apache Airflow executado localmente com Docker Compose.

> **Fonte e versão:** os microdados são publicados pelo próprio Inep no portal de Dados Abertos do Gov.br. A edição de 2025 é a mais recente listada na página oficial consultada em 22/12/2026; o arquivo foi atualizado em 01/09/2026 após ajuste no Leia-me. O pacote ZIP é obtido diretamente do domínio oficial download.inep.gov.br. Não atribuímos ao catálogo Dados.gov.br um arquivo que está publicado pelo portal oficial do Inep. [Ver página oficial](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/enem).

> **Privacidade e integridade:** os arquivos originais são grandes e não são versionados no Git. O pipeline foi projetado para não transportar identificadores individuais para a camada analítica final: os registros são agregados por UF e grupos demográficos, e a tabela de saída não contém número de inscrição. As colunas e métricas efetivamente disponíveis são verificadas no arquivo baixado; se o leiaute mudar, o processo falha de forma explícita em vez de inferir campos. A ingestão automatizada ainda não concluiu a publicação de um snapshot; por isso, não há resultados agregados finais a interpretar nesta versão.

> **Regra de divulgação:** o limite mínimo é aplicado ao grupo completo e também separadamente às contagens de participantes e às notas válidas de cada área. Assim, uma média não é publicada quando foi calculada com uma amostra menor que o limite configurado. Códigos de presença não reconhecidos interrompem o ETL para revisão do Leia-me, em vez de serem classificados automaticamente como ausência.

## Objetivo

Entregar um fluxo reprodutível e orquestrado que:
1. obtenha o pacote oficial de microdados de uma edição do ENEM;
2. registre a proveniência, o tamanho e o hash SHA-256 do pacote;
3. inspecione os arquivos e identifique a tabela de microdados;
4. valide campos essenciais e tipos;
5. transforme os registros em agregados por UF e perfil, preservando notas e presença por área;
6. grave uma camada analítica em Parquet e PostgreSQL;
7. publique logs e métricas de qualidade da execução.

## Fonte oficial e edição inicial

- **INEP — Microdados do ENEM:** https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/enem
- **Pacote ENEM 2025:** https://download.inep.gov.br/microdados/microdados_enem_2025.zip
- **Dicionário/Leia-me:** arquivo incluído no pacote oficial; consultar a versão correspondente à edição baixada.

O portal descreve os microdados como o menor nível de desagregação das informações coletadas no exame, incluindo provas, gabaritos, itens, notas e questionário. A estrutura e a nomenclatura de colunas podem variar entre edições; o Leia-me da própria edição prevalece sobre qualquer dicionário genérico neste projeto.

## Arquitetura

~~~text
INEP (ZIP oficial)
      |
      v
[extract] download + hash + inventário
      |
      v
[validate] inspeção CSV + validação de colunas
      |
      v
[transform] leitura em chunks + padronização
      |
      v
[aggregate] agregação por UF e perfil, sem identificador individual
      |
      +------> Parquet (data/processed/)
      |
      +------> PostgreSQL (enem_dw.fato_desempenho_uf)
                   ^
                   |
             Apache Airflow
             (Docker Compose local)
~~~

### Camadas

| Camada | Conteúdo | Persistência |
|---|---|---|
| Raw | ZIP original do INEP e manifesto de download | data/raw/, local e não versionado |
| Staging | CSV original dentro do ZIP; inventário de arquivos e colunas | leitura em streaming |
| Processed | Métricas agregadas por ano, UF e dimensões disponíveis | Parquet |
| Data warehouse | Agregados para consulta e BI | PostgreSQL, tabela fato_desempenho_uf |
| Observabilidade | Logs do Airflow, cobertura, linhas lidas e agregadas | logs e tabela de execução |

## Métricas e granularidade

A saída agrega por ano, UF de aplicação (SG_UF_PROVA ou CO_UF_PROVA), sexo, faixa etária, raça/cor, tipo de escola e situação de conclusão, quando esses campos existirem na edição. A UF de residência não é usada como substituta, para manter a definição geográfica consistente.

Para cada área, o pipeline preserva:
- quantidade de participantes com presença confirmada (quando o campo de presença existe);
- quantidade de notas válidas;
- média da nota entre registros elegíveis;
- registros lidos e grupos agregados.

As áreas são mantidas separadas: Ciências da Natureza, Ciências Humanas, Linguagens, Matemática e Redação. Uma média só é calculada com notas válidas e, quando a presença está disponível, para participantes presentes na respectiva prova. Os resultados não devem ser interpretados como nota média de todos os inscritos.

## Requisitos

- Docker Engine e Docker Compose v2;
- Memória e armazenamento dimensionados conforme o tamanho do pacote da edição; leitura por chunks reduz a necessidade de carregar a base individual inteira na memória;
- conexão de internet para baixar o pacote;
- Python 3.11 para executar testes/ferramentas fora do Airflow.

O tamanho do pacote pode ser elevado. O ETL utiliza leitura em chunks e não carrega a base individual inteira em memória.

## Como executar localmente

~~~bash
git clone https://github.com/dosjonny160-glitch/Pipeline-ETL-com-Dados-do-ENEM.git
cd Pipeline-ETL-com-Dados-do-ENEM

cp .env.example .env
# Ajuste a senha no .env antes do primeiro uso.

docker compose build
docker compose up airflow-init
docker compose up -d

# Interface local do Airflow:
# http://localhost:8080
~~~

Acesse a interface do Airflow, habilite a DAG enem_microdados_etl e execute-a. Por padrão, a edição configurada é 2025. O ano e a URL podem ser sobrescritos por variáveis do ambiente no Compose.

Para executar apenas a lógica de transformação e os testes:

~~~bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
PYTHONPATH=src pytest -q
ruff check src scripts tests dags
~~~

## Estrutura

~~~text
.
├── .github/workflows/ci.yml
├── dags/enem_pipeline.py
├── docker/init/01-create-enem-db.sql
├── docs/
│   ├── arquitetura.md
│   ├── dicionario_e_regras.md
│   └── operacao_airflow.md
├── scripts/
│   ├── 01_download.py
│   ├── 02_inspecionar.py
│   └── 03_executar_etl.py
├── src/enem_etl/
│   ├── __init__.py
│   ├── download.py
│   ├── schema.py
│   └── transform.py
├── tests/
├── data/raw/README.md
├── data/processed/README.md
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── .gitignore
├── requirements.txt
└── requirements-dev.txt
~~~

## Critérios de qualidade

- URL de origem deve pertencer ao domínio oficial do Inep.
- Arquivo ZIP deve abrir sem erro de integridade e conter ao menos um CSV de microdados.
- O leiaute deve incluir ano, UF e pelo menos uma área de nota ou campo de presença reconhecido.
- Notas são convertidas para número; valores inválidos ficam ausentes e não viram zero.
- Presença é interpretada conforme os códigos e o Leia-me da edição; nenhuma regra de nota/presença é inferida de campos desconhecidos.
- O pipeline registra arquivos, campos encontrados, linhas lidas, linhas rejeitadas e registros agregados.
- A tabela final não contém número de inscrição nem qualquer chave individual.
- A carga no PostgreSQL é idempotente por ano e edição: reprocessar substitui os agregados daquela edição, sem duplicá-los.

## Limitações e uso responsável

Os microdados públicos são preparados pelo Inep para divulgação; variáveis, cobertura e leiaute devem ser lidos conforme o Leia-me da edição. O projeto não busca reidentificar participantes nem publicar linhas individuais. Mesmo agregados, recortes com baixa contagem podem exigir supressão antes de divulgação; este pipeline inclui parâmetro para o tamanho mínimo do grupo. As notas não medem sozinhas a qualidade de escolas, professores ou redes de ensino, e diferenças entre grupos não demonstram causalidade.


## Atualização automatizada — publicação pendente

O workflow `.github/workflows/atualizar-dados-enem.yml` está configurado para baixar diretamente o ZIP oficial do Inep para a edição 2025, validar o pacote, processar os microdados em chunks, agregar por UF e perfil, suprimir grupos pequenos e carregar os agregados em PostgreSQL. A execução automatizada utiliza tamanho mínimo de grupo 20. A execução registrada ainda está na etapa de download/processamento e não concluiu as etapas de validação e publicação. Portanto, o Parquet agregado e o relatório de qualidade ainda não devem ser apresentados como artefatos publicados. O ZIP bruto e identificadores individuais não são versionados.

Fonte oficial: [Microdados do ENEM — Inep](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/enem). O pacote 2025 está no domínio oficial `download.inep.gov.br`.
