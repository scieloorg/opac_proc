# coding: utf-8
import os
import sys
import logging
import datetime
from pymongo import MongoClient

PROJECT_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '../'))
sys.path.append(PROJECT_PATH)

from opac_proc.web import config


class MongoHandler(logging.Handler):
    """MongoDB logging handler using the supported PyMongo API."""

    def __init__(self, collection, **settings):
        super().__init__()
        database = settings.pop('db')
        self.client = MongoClient(**settings)
        self.collection = self.client[database][collection]

    def emit(self, record):
        try:
            document = {
                'time': datetime.datetime.fromtimestamp(
                    record.created, tz=datetime.timezone.utc
                ),
                'name': record.name,
                'levelname': record.levelname,
                'message': record.getMessage(),
                'pathname': record.pathname,
                'filename': record.filename,
                'module': record.module,
                'lineno': record.lineno,
                'funcName': record.funcName,
                'process': record.process,
                'thread': record.thread,
            }
            if record.exc_info:
                document['exception'] = logging.Formatter().formatException(
                    record.exc_info
                )
            self.collection.insert_one(document)
        except Exception:
            self.handleError(record)


def getMongoLogger(name, level='INFO', process_stage='default'):
    """
    name = __name__
    level = 'DEBUG' ou 'INFO' ou 'WARNING' ou 'ERROR' ou 'CRITICAL'
    process_stage = 'extract' ou 'tranform' ou 'load' ou 'default'
    """

    logger = logging.getLogger(name)
    allowed_levels = {
        'DEBUG': logging.DEBUG,
        'INFO': logging.INFO,
        'WARNING': logging.WARNING,
        'ERROR': logging.ERROR,
        'CRITICAL': logging.CRITICAL
    }
    logging_level = allowed_levels.get(level, config.OPAC_PROC_LOG_LEVEL)
    logger.setLevel(logging_level)

    collection = "%s_log" % process_stage
    mongo_handler = MongoHandler(
        collection, **dict(config.OPAC_PROC_LOG_MONGODB_SETTINGS)
    )
    if not any(isinstance(handler, MongoHandler) for handler in logger.handlers):
        logger.addHandler(mongo_handler)
    return logger
