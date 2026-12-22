# Operação local do Apache Airflow

## 1. Pré-requisitos

- Docker Engine instalado e em execução.
- Docker Compose v2.
- Memória e armazenamento dimensionados conforme o tamanho do pacote e edição.
- Acesso de rede ao domínio oficial do Inep.

## 2. Preparar configuração

Copie .env.example para .env e edite antes do primeiro start:
- troque POSTGRES_PASSWORD por uma senha local forte, preferencialmente com caracteres URL-safe;
- troque AIRFLOW_ADMIN_PASSWORD;
- defina AIRFLOW_WEBSERVER_SECRET_KEY com um segredo longo e aleatório;
- no Linux, ajuste AIRFLOW_UID para o resultado do comando id -u para evitar problemas de permissão em volumes locais;
- mantenha ENEM_YEAR e ENEM_SOURCE_URL coerentes com a edição selecionada.

O arquivo .env não deve ser versionado. O exemplo público contém valores de desenvolvimento e não deve ser reutilizado em servidores compartilhados.

## 3. Inicialização

~~~bash
docker compose build
docker compose up airflow-init
docker compose up -d
docker compose ps
~~~

A interface fica disponível em http://localhost:8080, vinculada ao loopback local. Use o usuário e a senha informados em .env. O PostgreSQL não expõe a porta para a rede do host.

## 4. Executar a DAG

1. Na interface, localize a DAG enem_microdados_etl.
2. Ative a DAG.
3. Dispare a execução manual.
4. Acompanhe as tarefas download, inspect, transform e load.
5. Consulte os logs e o relatório em data/processed/ano=2025/relatorio_qualidade.json.

A primeira execução baixa o ZIP. Em execuções posteriores, o pacote é baixado novamente para registrar a versão efetivamente coletada. O arquivo é substituído apenas depois da validação do ZIP e do hash.

## 5. Execução sem Airflow

Para depurar em ambiente Python, instale requirements-dev.txt, configure ENEM_DW_CONN e execute:

~~~bash
python scripts/03_executar_etl.py --year 2025
~~~

Esse comando executa o mesmo pacote de download, transformação e carga, mas sem orquestração Airflow.

## 6. Alterar a edição

Antes de mudar ENEM_YEAR:
1. confirme a URL da edição no portal oficial do Inep;
2. atualize ENEM_YEAR e ENEM_SOURCE_URL em .env;
3. revise o Leia-me da edição e as colunas identificadas;
4. execute a inspeção antes de atualizar o fluxo;
5. mantenha o mesmo conceito de UF de prova para comparabilidade.

O repositório só fornece URL padrão confirmada para ENEM 2025. Outras edições exigem ENEM_SOURCE_URL explícita. O código rejeita anos diferentes do parâmetro selecionado.

## 7. Operações úteis

~~~bash
docker compose ps
docker compose logs -f airflow-scheduler
docker compose down
~~~

O comando docker compose down -v é destrutivo: remove o volume do PostgreSQL e elimina o histórico local do Airflow e os dados armazenados no banco.

## 8. Segurança

O Compose local não é uma implantação produtiva. Não exponha a interface à internet, não reutilize as credenciais de exemplo e não publique os ZIPs ou microdados individuais. Para ambientes compartilhados, use gestão própria de segredos, autenticação, backup e controles de acesso.
