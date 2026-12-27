# coding: utf-8
import os
from getpass import getpass

import sys
import itertools
import unittest
import click

PROJECT_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '../'))
sys.path.append(PROJECT_PATH)

from articlemeta.client import ThriftClient

from opac_proc.web.config import (
    OPAC_PROC_ASSETS_SOURCE_PDF_PATH,
    OPAC_PROC_ASSETS_SOURCE_XML_PATH,
    OPAC_PROC_COLLECTION,
    ARTICLE_META_THRIFT_DOMAIN,
    ARTICLE_META_THRIFT_PORT,
    ARTICLE_META_REST_DOMAIN,
    ARTICLE_META_REST_PORT,
    ARTICLE_META_THRIFT_TIMEOUT,
    PDF_CATALOG_CRON_STRING,
    XML_CATALOG_CRON_STRING)

from opac_proc.web.webapp import create_app
from opac_proc.web.accounts.forms import EmailForm
from opac_proc.web.accounts.mixins import User as UserMixin
from opac_proc.web.accounts.models import User as UserModel

from opac_proc.source_sync.ids_data_retriever_jobs import task_call_data_retriver_by_model

from opac_proc.core.jobs import task_create_collection_static_catalog
from opac_proc.core.tasks import (
    clear_setup_scheduler_jobs,
    setup_scheduler_jobs)

from opac_proc.extractors.jobs import (
    task_extract_one_collection,
    task_extract_selected_journals,
    task_extract_selected_issues,
    task_extract_selected_articles)

from opac_proc.transformers.jobs import (
    task_transform_one_collection,
    task_transform_selected_journals,
    task_transform_selected_issues,
    task_transform_selected_articles)

from opac_proc.loaders.jobs import (
    task_load_one_collection,
    task_load_selected_journals,
    task_load_selected_issues,
    task_load_selected_articles)

from opac_proc.datastore.identifiers_models import (
    CollectionIdModel,
    JournalIdModel,
    IssueIdModel,
    ArticleIdModel)

from opac_proc.source_sync.sched import SCHED_ID_BY_MODEL_NAME
from opac_proc.source_sync.utils import MODEL_NAME_LIST
from opac_proc.differs.producer_sched import PRODUCER_SCHEDS
from opac_proc.differs.consumer_sched import CONSUMER_SCHEDS
from opac_proc.differs.utils import (
    ETL_STAGE_LIST,
    ETL_MODEL_NAME_LIST,
    ACTION_LIST
)

from opac_proc.utils import (
    clean_idsync_scheduler_params,
    clean_differ_scheduler_params
)

app = create_app()


class CommandManager:
    """Compatibility facade backed by Flask's maintained Click CLI."""

    def __init__(self, flask_app):
        self.app = flask_app
        self.cli = click.Group()

    def command(self, func):
        self.cli.command(func.__name__)(func)
        return func

    def option(self, *param_decls, **kwargs):
        destination = kwargs.pop('dest', None)
        if destination:
            param_decls = param_decls + (destination,)
        if kwargs.get('default') is False:
            kwargs['is_flag'] = True
        return click.option(*param_decls, **kwargs)

    def run(self):
        with self.app.app_context():
            self.cli()


manager = CommandManager(app)


def make_shell_context():
    app_models = {}  # TODO: adicionar os modelos no contexto
    return dict(app=app, **app_models)
app.shell_context_processor(make_shell_context)


def get_issn_by_acron(collection, acron):

    domain = "%s:%s" % (ARTICLE_META_THRIFT_DOMAIN,
                        ARTICLE_META_THRIFT_PORT)

    cl = ThriftClient(domain, timeout=ARTICLE_META_THRIFT_TIMEOUT)

    for journal in cl.journals(collection=collection):

        if journal.acronym == acron:
            return journal.scielo_issn


def get_issns_by_acrons(collection, acrons):
    issn_list = []

    domain = "%s:%s" % (ARTICLE_META_THRIFT_DOMAIN,
                        ARTICLE_META_THRIFT_PORT)

    cl = ThriftClient(domain, timeout=ARTICLE_META_THRIFT_TIMEOUT)

    acrons = set(acrons)

    for journal in cl.journals(collection=collection):

        if not acrons:
            break

        if journal.acronym in acrons:
            acrons.remove(journal.acronym)
            issn_list.append(journal.scielo_issn)

    return issn_list


def get_file_items(collection, file):
    """
        Return a dictionary, like:

        {'issn':set([issue_label, issue_label]),
         'issn':set([issue_label, issue_label]),
         'issn':set([issue_label, issue_label])}

    """
    data_dict = {}

    with open(file) as fp:

        lines = [line.strip() for line in fp if len(line.strip())]

    for line in lines:
        key, val = line.split()

        d = data_dict.setdefault(get_issn_by_acron(collection, key), set())

        d.add(val)

    return data_dict


def issue_labels_to_ids(collection, items):
    """
        Return a dictionary, like:

        {'issn':set([id, id]),
         'issn':set([id, id]),
         'issn':set([id, id])}
    """

    data_dict = {}

    domain = "%s:%s" % (ARTICLE_META_THRIFT_DOMAIN,
                        ARTICLE_META_THRIFT_PORT)

    cl = ThriftClient(domain, timeout=ARTICLE_META_THRIFT_TIMEOUT)

    for issn, labels in list(items.items()):
        d = data_dict.setdefault(issn, set())
        for label in labels:
            code = cl.get_issue_code_from_label(label, issn, collection)
            if code:
                d.add(code)

    return data_dict


def issue_ids_to_article_ids(collection, items):
    """
        Return a dictionary, like:

        {'issn':[pid, pid, ...]),
         'issn':[pid, pid, ...]),
         'issn':[pid, pid, ...])}
    """

    data_dict = {}

    domain = "%s:%s" % (ARTICLE_META_THRIFT_DOMAIN,
                        ARTICLE_META_THRIFT_PORT)

    cl = ThriftClient(domain, timeout=ARTICLE_META_THRIFT_TIMEOUT)

    for issn, icodes in list(items.items()):
        d = data_dict.setdefault(issn, [])
        for icode in icodes:
            for code in cl.documents(collection=collection,
                                     only_identifiers=True,
                                     extra_filter='{"code_issue":"%s"}' % icode):
                if code:
                    d.append(code.code)

    return data_dict


@manager.command
def process_ids():
    """
    Coleta todos os identifiers de: collection, journal, issue e artigo de forma sincrona
    """
    task_call_data_retriver_by_model(model='collection', force_serial=True)
    task_call_data_retriver_by_model(model='journal', force_serial=True)
    task_call_data_retriver_by_model(model='issue', force_serial=True)
    task_call_data_retriver_by_model(model='article', force_serial=True)


@manager.command
@manager.option('-a', '--acrons', dest='acrons')
@manager.option('-i', '--issns', dest='issns')
@manager.option('-f', '--file', dest='file')
def process_extract(issns=None, acrons=None, file=None):

    if bool(issns) == bool(acrons) == bool(file):
        sys.exit('Utilizar apenas ``issns`` ou apenas ``acrônimos`` ou apenas ``file``, param: -a ou -i ou -f')

    task_extract_one_collection()

    collection = OPAC_PROC_COLLECTION

    print('Colecão que será carregada: %s' % collection)

    issn_list = []

    if acrons:
        clean_acrons = [i.strip() for i in acrons.split(',')]  # Gerando a lista com Acrônimos

        issn_list = get_issns_by_acrons(collection=collection,
                                        acrons=clean_acrons)

    if issns:
        issn_list = [i.strip() for i in issns.split(',')]  # Gerando a lista com ISSNs

    if issns or acrons:
        print('Processando o(s) ISSN(s): %s' % issn_list)

        journal_uuids = JournalIdModel.objects.filter(journal_issn__in=issn_list).values_list('uuid')
        task_extract_selected_journals(journal_uuids)

        issue_uuids = IssueIdModel.objects.filter(journal_issn__in=issn_list).values_list('uuid')
        print('Processando %s issues' % len(issue_uuids))
        task_extract_selected_issues(issue_uuids)

        article_uuids = ArticleIdModel.objects.filter(journal_issn__in=issn_list).values_list('uuid')
        print('Processando %s artigos' % len(article_uuids))
        task_extract_selected_articles(article_uuids)

    if file:

        items = get_file_items(collection, file)
        ids_issue_dict = issue_labels_to_ids(collection, items)
        issn_list = list(ids_issue_dict.keys())
        print('Processando o(s) ISSN(s): %s' % issn_list)

        journal_uuids = JournalIdModel.objects.filter(journal_issn__in=issn_list).values_list('uuid')
        task_extract_selected_journals(journal_uuids)

        issue_ids = list(itertools.chain(*list(ids_issue_dict.values())))
        issue_uuids = IssueIdModel.objects.filter(issue_pid__in=issue_ids).values_list('uuid')
        print('Processando %s issues' % len(issue_uuids))
        task_extract_selected_issues(issue_uuids)

        ids_article_dict = issue_ids_to_article_ids(collection, ids_issue_dict)
        article_ids = list(itertools.chain(*list(ids_article_dict.values())))
        article_uuids = ArticleIdModel.objects.filter(article_pid__in=article_ids).values_list('uuid')
        print('Processando %s artigos' % len(article_uuids))
        task_extract_selected_articles(article_uuids)


@manager.command
@manager.option('-a', '--acrons', dest='acrons')
@manager.option('-i', '--issns', dest='issns')
@manager.option('-f', '--file', dest='file')
def process_transform(issns=None, acrons=None, file=None):

    if bool(issns) == bool(acrons) == bool(file):
        sys.exit('Utilizar apenas ``issns`` ou apenas ``acrônimos`` ou apenas ``file``, param: -a ou -i ou -f')

    task_transform_one_collection()

    collection = OPAC_PROC_COLLECTION

    print('Colecão que será carregada: %s' % collection)

    issn_list = []

    if acrons:
        clean_acrons = [i.strip() for i in acrons.split(',')]  # Gerando a lista com Acrônimos

        issn_list = get_issns_by_acrons(collection=collection,
                                        acrons=clean_acrons)

    if issns:
        issn_list = [i.strip() for i in issns.split(',')]  # Gerando a lista com ISSNs

    if issns or acrons:
        print('Processando o(s) ISSN(s): %s' % issn_list)

        journal_uuids = JournalIdModel.objects.filter(journal_issn__in=issn_list).values_list('uuid')
        task_transform_selected_journals(journal_uuids)

        issue_uuids = IssueIdModel.objects.filter(journal_issn__in=issn_list).values_list('uuid')
        print('Processando %s issues' % len(issue_uuids))
        task_transform_selected_issues(issue_uuids)

        article_uuids = ArticleIdModel.objects.filter(journal_issn__in=issn_list).values_list('uuid')
        print('Processando %s artigos' % len(article_uuids))
        task_transform_selected_articles(article_uuids)

    if file:

        items = get_file_items(collection, file)
        ids_issue_dict = issue_labels_to_ids(collection, items)
        issn_list = list(ids_issue_dict.keys())
        print('Processando o(s) ISSN(s): %s' % issn_list)

        journal_uuids = JournalIdModel.objects.filter(journal_issn__in=issn_list).values_list('uuid')
        task_transform_selected_journals(journal_uuids)

        issue_ids = list(itertools.chain(*list(ids_issue_dict.values())))
        issue_uuids = IssueIdModel.objects.filter(issue_pid__in=issue_ids).values_list('uuid')
        print('Processando %s issues' % len(issue_uuids))
        task_transform_selected_issues(issue_uuids)

        ids_article_dict = issue_ids_to_article_ids(collection, ids_issue_dict)
        article_ids = list(itertools.chain(*list(ids_article_dict.values())))
        article_uuids = ArticleIdModel.objects.filter(article_pid__in=article_ids).values_list('uuid')
        print('Processando %s artigos' % len(article_uuids))
        task_transform_selected_articles(article_uuids)


@manager.command
@manager.option('-a', '--acrons', dest='acrons')
@manager.option('-i', '--issns', dest='issns')
@manager.option('-f', '--file', dest='file')
def process_load(issns=None, acrons=None, file=None):

    if bool(issns) == bool(acrons) == bool(file):
        sys.exit('Utilizar apenas ``issns`` ou apenas ``acrônimos`` ou apenas ``file``, param: -a ou -i ou -f')

    collection = OPAC_PROC_COLLECTION

    collection_uuid = CollectionIdModel.objects.get(collection_acronym=collection).uuid

    task_load_one_collection(collection_uuid)

    print('Colecão que será carregada: %s' % collection)

    issn_list = []

    if acrons:
        clean_acrons = [i.strip() for i in acrons.split(',')]  # Gerando a lista com Acrônimos

        issn_list = get_issns_by_acrons(collection=collection,
                                        acrons=clean_acrons)

    if issns:
        issn_list = [i.strip() for i in issns.split(',')]  # Gerando a lista com ISSNs

    if issns or acrons:
        print('Processando o(s) ISSN(s): %s' % issn_list)

        journal_uuids = JournalIdModel.objects.filter(journal_issn__in=issn_list).values_list('uuid')
        task_load_selected_journals(journal_uuids)

        issue_uuids = IssueIdModel.objects.filter(journal_issn__in=issn_list).values_list('uuid')
        print('Processando %s issues' % len(issue_uuids))
        task_load_selected_issues(issue_uuids)

        article_uuids = ArticleIdModel.objects.filter(journal_issn__in=issn_list).values_list('uuid')
        print('Processando %s artigos' % len(article_uuids))
        task_load_selected_articles(article_uuids)

    if file:

        items = get_file_items(collection, file)
        ids_issue_dict = issue_labels_to_ids(collection, items)
        issn_list = list(ids_issue_dict.keys())
        print('Processando o(s) ISSN(s): %s' % issn_list)

        journal_uuids = JournalIdModel.objects.filter(journal_issn__in=issn_list).values_list('uuid')
        task_load_selected_journals(journal_uuids)

        issue_ids = list(itertools.chain(*list(ids_issue_dict.values())))
        issue_uuids = IssueIdModel.objects.filter(issue_pid__in=issue_ids).values_list('uuid')
        print('Processando %s issues' % len(issue_uuids))
        task_load_selected_issues(issue_uuids)

        ids_article_dict = issue_ids_to_article_ids(collection, ids_issue_dict)
        article_ids = list(itertools.chain(*list(ids_article_dict.values())))
        article_uuids = ArticleIdModel.objects.filter(article_pid__in=article_ids).values_list('uuid')
        print('Processando %s artigos' % len(article_uuids))
        task_load_selected_articles(article_uuids)


@manager.command
@manager.option('-p', '--pattern', dest='pattern', default='test_*.py')
@manager.option('-f', '--failfast', dest='failfast', default=False)
def test(pattern='test_*.py', failfast=False):
    app = create_app(test_mode=True)
    failfast = True if failfast else False
    tests = unittest.TestLoader().discover(
        os.path.join(PROJECT_PATH, 'opac_proc', 'tests'),
        pattern=pattern, top_level_dir=PROJECT_PATH,
    )
    result = unittest.TextTestRunner(verbosity=2, failfast=failfast).run(tests)
    if result.wasSuccessful():
        return sys.exit()
    else:
        return sys.exit(1)


@manager.command
def create_superuser():
    """
    Cria um novo usuário a partir dos dados inseridos na linha de comandos.
    Para criar um novo usuário é necessario preencher:
    - email (deve ser válido é único, se já existe outro usuário com esse email deve inserir outro);
    - senha (modo echo off)
    O usuário criado esta com email confirmado e ativo.
    """
    user_email = None
    user_password = None

    while user_email is None:
        user_email = input('Email: ').strip()
        if user_email == '':
            user_email = None
            print('Email não pode ser vazio')
        else:
            form = EmailForm(data={'email': user_email}, csrf_enabled=False)
            if not form.validate():
                user_email = None
                print('Deve inserir um email válido!')

            if UserModel.objects.filter(email=user_email).count() > 0:
                user_email = None
                print('Já existe outro usuário com esse email!')

    while user_password is None:
        user_password = getpass('Senha: ').strip()
        if user_password == '':
            user_password = None
            print('Senha não pode ser vazio')

    # criamos o usuario
    try:
        password_hash = UserMixin.generate_password_hash(user_password)
        user = UserMixin(user_email, password_hash, email_confirmed=True)
        user.save()
    except Exception as e:
        print('\n\n!!! Ocorreu um erro na criação do usuário. Erro: %s ***\n' % str(e))
    else:
        print('\n\n*** Novo usuário criado com sucesso! ***\n')


@manager.command
@manager.option('-a', '--all', dest='all_formats')
@manager.option('-f', '--format', dest='format')
@manager.option('-c', '--cronstr', dest='cron_string')
def setup_static_catalog_scheduler(all_formats=False,
                                   format=None,
                                   cron_string=None):
    def setup_scheduler_format_task(queue_name, format, source_path,
                                    cron_string):
        clear_setup_scheduler_jobs(queue_name)
        print('Format %s from %s queue %s cron %s' % (format, source_path,
                                                       queue_name, cron_string))
        setup_scheduler_jobs(
            task_create_collection_static_catalog,
            [format, source_path],
            queue_name=queue_name,
            cron_string=cron_string
        )

    catalog_formats = {
        'pdf': (OPAC_PROC_ASSETS_SOURCE_PDF_PATH, PDF_CATALOG_CRON_STRING),
        'xml': (OPAC_PROC_ASSETS_SOURCE_XML_PATH, XML_CATALOG_CRON_STRING)
    }
    print('Config. Static Catalog Scheduler')

    all_formats = True if all_formats else False
    if format and format not in list(catalog_formats.keys()):
        sys.exit('Format "%s" não suportado. Informe "pdf" ou "xml".' % format)
    elif format:
        source_path, catalog_cron_string = catalog_formats[format]
        setup_scheduler_format_task(
            queue_name='q%s_catalog' % format,
            format=format,
            source_path=source_path,
            cron_string=cron_string if cron_string else catalog_cron_string
        )
    elif all_formats:
        for format, catalog_format in list(catalog_formats.items()):
            source_path, catalog_cron_string = catalog_format
            setup_scheduler_format_task(
                queue_name='q%s_catalog' % format,
                format=format,
                source_path=source_path,
                cron_string=cron_string if cron_string else catalog_cron_string
            )
    else:
        sys.exit('Informe --format ou --all.')


@manager.command
@manager.option('-q', '--queue', dest='queue')
def clear_setup_scheduler_queue(queue):
    print('\n Limpando fila %s' % queue)
    clear_setup_scheduler_jobs(queue)
    print('\n Sem jobs em fila %s!' % queue)


@manager.command
@manager.option('-m', '--model', dest='model_name')
def setup_idsync_scheduler(model_name='all'):
    """
    Instala os schedulers para recuperar os identificadores do modelo indicado
    pelo param model_name.
    Por padrão será executado para todos os modelos
    """

    models_selected = clean_idsync_scheduler_params(model_name)
    for model_name_ in models_selected:
        sched_class = SCHED_ID_BY_MODEL_NAME[model_name_]
        sched_instance = sched_class()
        print("instalando scheduler na fila: %s para o modelo: %s" % (sched_instance.queue_name, model_name_))
        sched_instance.setup()


@manager.command
@manager.option('-m', '--model', dest='model_name')
def clear_idsync_scheduler(model_name='all'):
    """
    Removo todos os jobs enfilerados na fila dos schedulers
    indicados pelos param model_name.
    Por padrão será executado para todos os modelos
    """

    models_selected = clean_idsync_scheduler_params(model_name)
    for model_name_ in models_selected:
        sched_class = SCHED_ID_BY_MODEL_NAME[model_name_]
        sched_instance = sched_class()
        print("limpando scheduler na fila: %s para o modelo: %s" % (sched_instance.queue_name, model_name_))
        sched_instance.clear_jobs()


@manager.command
def setup_produce_delete_article_differs():
    """
    Configura os schedulers para produzir a diferença de deleção nos modelos de ETL
    SOMENTE para artigos.
    Caso necessite aplicar para os demais modelos e operações, utilizar o comando
    setup_produce_differ_scheduler().
    """
    stages_list, models_list, actions_list = clean_differ_scheduler_params(
        'all', 'article', 'delete')

    for stage_ in stages_list:
        for model_ in models_list:
            for action_ in actions_list:
                sched_class = PRODUCER_SCHEDS[stage_][model_][action_]
                sched_instance = sched_class()
                print("[%s][%s][%s] instalando scheduler na fila: %s" % (
                    stage_, model_, action_, sched_instance.queue_name))
                sched_instance.setup()


@manager.command
def setup_produce_delete_issue_differs():
    """
    Configura os schedulers para produzir a diferença de deleção nos modelos de ETL
    SOMENTE para fascículos.
    Caso necessite aplicar para os demais modelos e operações, utilizar o comando
    setup_produce_differ_scheduler().
    """
    stages_list, models_list, actions_list = clean_differ_scheduler_params(
        'all', 'issue', 'delete')

    for stage_ in stages_list:
        for model_ in models_list:
            for action_ in actions_list:
                sched_class = PRODUCER_SCHEDS[stage_][model_][action_]
                sched_instance = sched_class()
                print("[%s][%s][%s] instalando scheduler na fila: %s" % (
                    stage_, model_, action_, sched_instance.queue_name))
                sched_instance.setup()


@manager.command
@manager.option('-s', '--stage', dest='stage')
@manager.option('-m', '--model', dest='model_name')
@manager.option('-a', '--action', dest='action')
def setup_produce_differ_scheduler(stage='all', model_name='all', action='all'):
    """
    instala os schedulers para produzir a diferença nos modelos de ETL.
    Por padrão aplica para todas as fases, todos os modelos e todas as açoes, EXCETO
    para artigo.
    Caso necessite aplicar para artigo, utilizar o comando manual
    setup_produce_delete_article_differs().
    """
    stages_list, models_list, actions_list = clean_differ_scheduler_params(
        stage, model_name, action)

    print("ESTE PROCESSO NÃO CRIA TAREFAS DE DELEÇÃO DE REGISTROS DE FASCÍCULO E ARTIGO!")
    "UTILIZE O COMANDO setup_produce_delete_article_differs e setup_produce_delete_issue_differs"
    for stage_ in stages_list:
        for model_ in models_list:
            for action_ in actions_list:
                if not ((model_ == 'article' or model_ == 'issue') and action_ == 'delete'):
                    sched_class = PRODUCER_SCHEDS[stage_][model_][action_]
                    sched_instance = sched_class()
                    print("[%s][%s][%s] instalando scheduler na fila: %s" % (
                        stage_, model_, action_, sched_instance.queue_name))
                    sched_instance.setup()


@manager.command
@manager.option('-s', '--stage', dest='stage')
@manager.option('-m', '--model', dest='model_name')
@manager.option('-a', '--action', dest='action')
def clear_produce_differ_scheduler(stage='all', model_name='all', action='all'):
    """
    remove os jobs enfilerados nas filas usadas pelos schedulers de
    producir as diferencias
    """
    stages_list, models_list, actions_list = clean_differ_scheduler_params(
        stage, model_name, action)
    for stage_ in stages_list:
        for model_ in models_list:
            for action_ in actions_list:
                sched_class = PRODUCER_SCHEDS[stage_][model_][action_]
                sched_instance = sched_class()
                print("[%s][%s][%s] limpando scheduler na fila: %s" % (
                    stage_, model_, action_, sched_instance.queue_name))
                sched_instance.clear_jobs()


@manager.command
@manager.option('-s', '--stage', dest='stage')
@manager.option('-m', '--model', dest='model_name')
@manager.option('-a', '--action', dest='action')
def setup_consume_differ_scheduler(stage='all', model_name='all', action='all'):
    """
    instala os schedulers para consumir a diferencia nos modelos de ETL.
    Por padrão aplica para todas as fases, todos os modelos e todas as açoes
    """
    stages_list, models_list, actions_list = clean_differ_scheduler_params(
        stage, model_name, action)
    for stage_ in stages_list:
        for model_ in models_list:
            for action_ in actions_list:
                sched_class = CONSUMER_SCHEDS[stage_][model_][action_]
                sched_instance = sched_class()
                print("[%s][%s][%s] instalando scheduler na fila: %s" % (
                    stage_, model_, action_, sched_instance.queue_name))
                sched_instance.setup()


@manager.command
@manager.option('-s', '--stage', dest='stage')
@manager.option('-m', '--model', dest='model_name')
@manager.option('-a', '--action', dest='action')
def clear_consume_differ_scheduler(stage='all', model_name='all', action='all'):
    """
    remove os jobs enfilerados nas filas usadas pelos schedulers de
    consumir as diferencias
    """
    stages_list, models_list, actions_list = clean_differ_scheduler_params(
        stage, model_name, action)
    for stage_ in stages_list:
        for model_ in models_list:
            for action_ in actions_list:
                sched_class = CONSUMER_SCHEDS[stage_][model_][action_]
                sched_instance = sched_class()
                print("[%s][%s][%s] limpando scheduler na fila: %s" % (
                    stage_, model_, action_, sched_instance.queue_name))
                sched_instance.clear_jobs()


@manager.command
def clear_and_setup_all_schedulers():
    """
    Comando utilitario para limpar todas filas usadas pelos schedulers e
    instalar todos os schedulers.
    """
    # qxml_catalog e qpdf_catalog
    print('[limpando] filas de schedulers do catalog')
    catalog_queues = ['qxml_catalog', 'qpdf_catalog']
    for queue_name in catalog_queues:
        clear_setup_scheduler_queue(queue_name)

    # qss_* para identificadores
    print('[limpando] filas de schedulers do identificadores')
    clear_idsync_scheduler()

    # qss_* para produzir diff
    print('[limpando] filas de schedulers do produce diff')
    clear_produce_differ_scheduler()

    # qss_* para consumir diff
    print('[limpando] filas de schedulers do consume diff')
    clear_consume_differ_scheduler()

    print('[instalando] schedulers do catalog')
    setup_static_catalog_scheduler(all_formats=True)

    print('[instalando] schedulers do identificadores')
    setup_idsync_scheduler()

    print('[instalando] schedulers do produzir a diff')
    setup_produce_differ_scheduler()

    print('[instalando] schedulers do consumir a diff')
    setup_consume_differ_scheduler()


if __name__ == "__main__":
    manager.run()
