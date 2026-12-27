"""One RQ job owns the entire batch; individual ETL calls are synchronous."""
import json
from uuid import uuid4

from redis.exceptions import WatchError
from rq import Queue, get_current_job
from rq.exceptions import NoSuchJobError
from rq.job import Job

from opac_proc.web import config

STAGES = ("extract", "transform", "load")
TERMINAL = {"finished", "failed", "stopped", "canceled"}
RETENTION = 7 * 24 * 3600


def current_run(redis, collection):
    key = redis.get("scilista:latest:" + collection)
    if not key:
        return "", None
    job_id = key.decode()
    try:
        return job_id, Job.fetch(job_id, connection=redis)
    except NoSuchJobError:
        return job_id, None


def submit(redis, collection, previous, operator, snapshot):
    """Compare the form's generation and enqueue in one Redis transaction."""
    key = "scilista:latest:" + collection
    queue = Queue("scilista-" + collection, connection=redis)
    with redis.pipeline() as pipe:
        try:
            pipe.watch(key)
            latest, job = current_run(redis, collection)
            if latest != previous or (job and job.get_status() not in TERMINAL):
                return False
            new = queue.create_job(run_batch, args=(collection, snapshot),
                                   job_id=uuid4().hex, timeout=24 * 3600,
                                   result_ttl=RETENTION, failure_ttl=RETENTION,
                                   description="Processar scilista",
                                   meta={"operator": operator, "stage": "prepare"})
            # RQ starts MULTI on the watched pipeline when it enqueues the job.
            queue.enqueue_job(new, pipeline=pipe)
            pipe.set(key, new.id)
            pipe.execute()
            return True
        except WatchError:
            return False


def resolve(collection, snapshot):
    from articlemeta.client import ThriftClient
    from opac_proc.datastore import identifiers_models as ids
    from opac_proc.datastore.mongodb_connector import get_db_connection

    lines = {tuple(line.split()) for line in snapshot.splitlines() if line.strip()}
    if not lines or any(len(row) != 2 for row in lines):
        raise ValueError("Scilista vazia ou malformada")
    get_db_connection()
    client = ThriftClient("%s:%s" % (config.ARTICLE_META_THRIFT_DOMAIN,
                                      config.ARTICLE_META_THRIFT_PORT),
                          timeout=config.ARTICLE_META_THRIFT_TIMEOUT)
    journals = {j.acronym: j.scielo_issn for j in client.journals(collection=collection)}
    entities = {"journal": set(), "issue": set(), "article": set()}
    for acronym, label in sorted(lines):
        issn = journals[acronym]
        issue = client.get_issue_code_from_label(label, issn, collection)
        if not issue:
            raise ValueError("Fasciculo nao encontrado")
        entities["journal"].add(issn)
        entities["issue"].add(issue)
    for issue in sorted(entities["issue"]):
        articles = client.documents(collection=collection, only_identifiers=True,
                                    extra_filter=json.dumps({"code_issue": issue}))
        for article in articles:
            if not article or not article.code:
                raise ValueError("Artigo sem identificador")
            entities["article"].add(article.code)
    if not entities["article"]:
        raise ValueError("Nenhum artigo selecionado")

    scope = {"collection_acronym": collection}
    batch = [("collection", None, ids.CollectionIdModel.objects.get(**scope).uuid)]
    for kind, model, field in (("journal", ids.JournalIdModel, "journal_issn"),
                               ("issue", ids.IssueIdModel, "issue_pid"),
                               ("article", ids.ArticleIdModel, "article_pid")):
        for code in sorted(entities[kind]):
            ident = model.objects.get(**scope, **{field: code})
            batch.append((kind, code, ident.uuid))
    return batch


def process_item(stage, item):
    from opac_proc.extractors import jobs as extract
    from opac_proc.transformers import jobs as transform
    from opac_proc.loaders import jobs as load

    kind, code, uid = item
    module = {"extract": extract, "transform": transform, "load": load}[stage]
    task = getattr(module, "task_%s_one_%s" % (stage, kind))
    if stage == "load":
        task(uid)
    elif kind == "collection":
        task()
    else:
        task(code)


def run_batch(collection, snapshot):
    if not config.SCILISTA_ENABLED or collection != config.OPAC_PROC_COLLECTION:
        raise RuntimeError("Worker nao habilitado para esta colecao")
    job = get_current_job()
    batch = resolve(collection, snapshot)
    for stage in STAGES:
        job.meta.update(stage=stage, completed=0, total=len(batch))
        job.save_meta()
        for count, item in enumerate(batch, 1):
            job.meta["item"] = str(item[1] or collection)
            job.save_meta()
            process_item(stage, item)
            job.meta["completed"] = count
            job.save_meta()
