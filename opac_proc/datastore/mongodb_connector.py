# coding: utf-8
import os
import sys
import logging
from mongoengine import connect, register_connection

PROJECT_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..'))
sys.path.append(PROJECT_PATH)

from opac_proc.web import config  # noqa

logger = logging.getLogger(__name__)


def get_opac_proc_db_name():
    return config.MONGODB_NAME


def get_opac_webapp_db_name():
    return config.OPAC_MONGODB_NAME


def get_opac_logs_db_name():
    return config.OPAC_PROC_LOG_MONGODB_NAME


def get_db_connection():
    logger.debug('Iniciando conexão com o banco MongoDB %s', config.MONGODB_NAME)
    try:
        db = connect(**config.MONGODB_SETTINGS)
    except Exception as e:   # melhorar captura da Exceção
        logger.exception("Não é possível conectar com banco de dados mongo: %s", e)
        raise
    else:
        db_name = get_opac_proc_db_name()
        msg = "Conexão establecida com banco: %s!" % db_name
        logger.debug(msg)
        return db


def get_connection_credentials(mongo_settings_dict):
    return dict(mongo_settings_dict)


def register_connections():
    # OPAC PROC
    logger.debug('Registrando conexão MongoDB: %s', config.MONGODB_NAME)
    opac_proc_db_credentials = get_connection_credentials(config.MONGODB_SETTINGS)
    opac_proc_db_name = get_opac_proc_db_name()
    register_connection(opac_proc_db_name, **opac_proc_db_credentials)

    # OPAC WEBAPP
    logger.debug('Registrando conexão MongoDB: %s', config.OPAC_MONGODB_NAME)
    opac_webapp_db_credentials = get_connection_credentials(config.OPAC_MONGODB_SETTINGS)
    opac_webapp_db_name = get_opac_webapp_db_name()
    register_connection(opac_webapp_db_name, **opac_webapp_db_credentials)

    # OPAC PROC LOGS
    logger.debug('Registrando conexão MongoDB: %s', config.OPAC_PROC_LOG_MONGODB_NAME)
    opac_logs_db_credentials = get_connection_credentials(config.OPAC_PROC_LOG_MONGODB_SETTINGS)
    opac_logs_db_name = get_opac_logs_db_name()
    register_connection(opac_logs_db_name, **opac_logs_db_credentials)
