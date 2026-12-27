"""Validate the existing XML/PDF schedules without modifying Redis."""
from redis import Redis
from rq.job import Job
from rq_scheduler import Scheduler

from opac_proc.core.jobs import task_create_collection_static_catalog
from opac_proc.web import config


def validate_catalog_schedule(connection):
    scheduler = Scheduler(connection=connection)
    expected = {
        'qxml_catalog': ('xml', config.OPAC_PROC_ASSETS_SOURCE_XML_PATH,
                         config.XML_CATALOG_CRON_STRING),
        'qpdf_catalog': ('pdf', config.OPAC_PROC_ASSETS_SOURCE_PDF_PATH,
                         config.PDF_CATALOG_CRON_STRING),
    }
    ids = connection.zrange(scheduler.scheduled_jobs_key, 0, -1)
    if len(ids) != len(expected):
        raise RuntimeError('Esperados exatamente dois agendamentos de catálogo')
    for job_id in ids:
        job = Job.fetch(job_id.decode('ascii'), connection=connection)
        spec = expected.pop(job.origin, None)
        if (not spec or job.func != task_create_collection_static_catalog
                or tuple(job.args) != spec[:2] or job.kwargs
                or job.meta.get('cron_string') != spec[2]
                or job.meta.get('use_local_timezone') or job.meta.get('interval')
                or job.meta.get('repeat') is not None
                or job.timeout != config.DEFAULT_SCHEDULER_TIMEOUT
                or job.result_ttl != -1):
            raise RuntimeError('Agendamento divergente do catálogo esperado')
    print('Agendamentos XML e PDF conferidos. Mantendo os registros existentes.')


if __name__ == '__main__':
    validate_catalog_schedule(Redis(**config.REDIS_SETTINGS))
