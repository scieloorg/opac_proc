# coding: utf-8
import os

from opac_proc.web import config


def task_create_collection_static_catalog(format, source_path):
    """
    Task para gerar catálogo estático do formato de artigos informado.
    É esperado que um arquivo TXT com todas as URIs dos arquivos encontrados
    seja salvo no diretório STATIC da aplicação WEB para posterior consulta.

    Entrada: formato e caminho origem dos artigos.
    """
    static_file_path = os.path.join(config.OPAC_PROC_STATIC_CATALOG,
                                    'static_%s_files.txt' % format)
    if not os.path.isdir(source_path):
        raise NotADirectoryError(source_path)
    with open(static_file_path, 'w') as file:
        for root, directories, files in os.walk(source_path):
            for name in directories + files:
                if name.endswith('.' + format):
                    relative = os.path.relpath(os.path.join(root, name), source_path)
                    file.write('./' + relative + '\n')
