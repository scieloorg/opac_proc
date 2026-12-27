# Processar scilista

Recurso opcional, desligado por padrão. Sem ativação não há link no menu
nem acesso às rotas. A CLI anterior continua disponível.

- Configure `OPAC_PROC_SCILISTA_ENABLED=true` no painel e no worker dedicado.
- Use uma chave de sessão privada de pelo menos 32 caracteres em
  `OPAC_PROC_SECRET_KEY`. Configure `OPAC_PROC_SCILISTA_OPERATORS` com IDs de
  contas locais autorizadas, separados por espaços. Não use endereços de e-mail.
- Monte o arquivo em modo somente leitura no painel e informe o caminho em
  `OPAC_PROC_SCILISTA_FILE`. O navegador não escolhe arquivo ou caminho.
- Execute um worker RQ dedicado escutando **scilista-<coleção>** no mesmo
  Redis da aplicação, com o código desta versão, a mesma coleção, os mounts,
  serviços e as permissões de ETL usuais. Não dê permissão de escrita no
  MongoDB ao painel. Isole o Redis entre ambientes. Sem consumidor, o lote
  permanece na fila.
- Se houver bloqueio geral de escrita no painel, permita exclusivamente o
  POST do endpoint `scilista.start` além das exceções existentes. Preserve
  autenticação, CSRF, TLS e controle de acesso da implantação.

O clique captura o arquivo (UTF-8, até 1 MiB). O worker resolve os
identificadores uma única vez antes do ETL. Dentro de cada etapa processa
coleção, periódicos, fascículos e artigos nessa ordem. Só avança quando
todas as chamadas da etapa retornam. O operador pode sair da página e
consultar a última execução e suas contagens depois, por até sete dias.
Só há um lote do painel ativo por coleção; o bloqueio não cobre a CLI.
Não dispare scripts externos sobre o mesmo lote durante o processamento.

Falhas interrompem o lote, sem retentativa automática. Uma falha na carga
não desfaz gravações já concluídas. Confira o item e a etapa no painel e os
logs restritos do worker antes de iniciar novo lote. O limite de execução
por lote é de 24 horas; dimensione o worker para o volume pretendido.
