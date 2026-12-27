## opac_proc

Processamento que coleta os dados desde o Article Meta e armazena eles no MongoDB para serem expostos pelo OPAC.

### Badges:

[![Code Health](https://landscape.io/github/scieloorg/opac_proc/master/landscape.svg?style=flat)](https://landscape.io/github/scieloorg/opac_proc/master)
[![Build Status](https://travis-ci.org/scieloorg/opac_proc.svg?branch=master)](https://travis-ci.org/scieloorg/opac_proc)
[![Updates](https://pyup.io/repos/github/scieloorg/opac_proc/shield.svg)](https://pyup.io/repos/github/scieloorg/opac_proc/)
[![Python 3](https://pyup.io/repos/github/scieloorg/opac_proc/python-3-shield.svg)](https://pyup.io/repos/github/scieloorg/opac_proc/)
[![](https://images.microbadger.com/badges/image/scieloorg/opac_proc.svg)](https://microbadger.com/images/scieloorg/opac_proc "Get your own image badge on microbadger.com")
[![](https://images.microbadger.com/badges/version/scieloorg/opac_proc.svg)](https://microbadger.com/images/scieloorg/opac_proc "Get your own version badge on microbadger.com")

### Pre-requisitos

- Docker
- Acesso a uma instância de MongoDB com permissão de escita.
- Acesso ao filesystem para escrita de logs

### Pull

Caso você queira baixar a imagem pronta para executar:

```
docker pull scieloorg/opac_proc
```


### docker build

Se você quer contruir a imagem localmente, execute:

```
docker build -t opac_proc .
```


### docker run

Neste exemplo vamos a executar o processamento sobre a coleção com acorônimo: ``spa``, mepeando o volume ``/app/logs`` ao diretorio local: ``/tmp/opac_proc_logs/``.
Também indicamos como acessar a instância do MongoDB para escrever os dados (localhost:27017) e que queremos utilzar o banco: ``opac_test``.
Finalmente indicamos que queremos ativar os logs no nível DEBUG.

```
docker run -v /tmp/opac_proc_logs/:/app/logs/ \
    -e OPAC_PROC_COLLECTION="spa" \
    -e OPAC_PROC_MONGODB_HOST="localhost" \
    -e OPAC_PROC_MONGODB_PORT="27017" \
    -e OPAC_PROC_MONGODB_NAME="opac_test" \
    -e OPAC_PROC_LOG_LEVEL="DEBUG" \
    opac_proc
```

Existem outros parametros de configuração, veja a continuação.


### Configuração com variáveis de ambiente no container:

- ``OPAC_PROC_LOG_LEVEL``: nivel de log (opções: ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]). Default: "INFO"
- ``OPAC_PROC_LOG_FILE_PATH``: caminho absoluto do arquivo de log. Default: "<volume-do-container>/app/log/<data-de-hoje>.log"
- ``OPAC_PROC_ARTICLE_META_THRIFT_DOMAIN``: Dominio do article meta para conectar na API Thrift. Default: "articlemeta.scielo.org"
- ``OPAC_PROC_ARTICLE_META_THRIFT_PORT``: Porta do article meta para conectar na API Thrift. Default: "11720"
- ``OPAC_PROC_COLLECTION``: Acrônimo da coleção a ser processada. Default: "spa"
- ``OPAC_PROC_MONGODB_NAME``: Nome do banco mongodb, que armazenara os dados. Default: "opac"
- ``OPAC_PROC_MONGODB_HOST``: Host/IP do banco mongodb. Default: "localhost"
- ``OPAC_PROC_MONGODB_PORT``: Porta do banco mongodb. Default: 27017
- ``OPAC_PROC_MONGODB_USER``: [OPCIONAL] Usuário com acesso ao banco mongodb.
- ``OPAC_PROC_MONGODB_PASS``: [OPCIONAL] Senha do usuário com acesso ao banco mongodb.


### Logs:

O arquivo de log fica armazendo na pasta ``/app/logs/``. O nome do arquivo é a data de execução com formato: ``YYYY-MM-DD.log``.

O diretorio de armazenamento do logs, esta disponível como volume (ver exemplo de docker run acima).


### rodar com docker-compose:

Editar/ajustar os parâmetros no arquivo ``docker-compose.yml`` e executar.

```
docker-compose up
```

**OBS**: sempre vai recuparar a imagem de: ``scieloorg/opac_proc``, para rodar com a instância local, troque: ``image: scieloorg/opac_proc`` por: ``build: .``

### Runtime e testes

O build usa Python 3.11, Flask 3.1.3 e MongoDB 8. As dependências da
aplicação estão em `requirements.txt`; o Dockerfile instala o cliente SSM
legado separadamente e prepara os adaptadores de compatibilidade no build.
O runtime final não inclui shell nem pip. A compilação requer acesso aos
repositórios de imagens, ao PyPI, ao GitHub e ao snapshot Debian.

Para executar a suíte com bancos descartáveis, sem portas publicadas,
a partir da raiz do projeto:

```sh
docker compose -p opac-tests -f compose.test.yaml up --build --abort-on-container-exit --exit-code-from tests
docker compose -p opac-tests -f compose.test.yaml down -v
```

As variáveis `OPAC_PROC_MONGODB_URI`, `OPAC_PROC_LOG_MONGODB_URI` e
`OPAC_MONGODB_URI` aceitam URIs completas. Em uma implantação, injete
as credenciais e a chave de sessão fora do repositório. O modo padrão do
agendador mantém a inicialização anterior; `OPAC_PROC_SCHEDULER_MODE=catalog`
somente valida os dois agendamentos de catálogo previamente criados.

Fluxo opcional pelo painel: [Processar scilista](docs/scilista.md).
