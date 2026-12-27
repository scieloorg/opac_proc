# coding: utf-8

"""
    Copia do `config.py` com as settings para usar no testing`
"""

import os
import datetime
from opac_proc.web.config import mongodb_settings

HERE = os.path.dirname(os.path.abspath(__file__))

# log level
OPAC_PROC_LOG_LEVEL = 'INFO'
# caminho absoluto (default) para o arquivo de log
OPAC_PROC_LOG_FILE_PATH_DEFAULT = '%s/logs/testing_%s.log' % (
    HERE, datetime.datetime.now().strftime('%Y-%m-%d'))

# caminho absoluto para o arquivo de log
OPAC_PROC_LOG_FILE_PATH = OPAC_PROC_LOG_FILE_PATH_DEFAULT

# WEBAPP config: ----------------------------------------------------
DEBUG = False
TESTING = True
SECRET_KEY = 'testing-s3cr3t-k3y'  # noqa
DEBUG_TB_INTERCEPT_REDIRECTS = False

# CONEXÃO MONGO OPAC PROC --------------------------------------------
MONGODB_NAME = 'opac_proc_testing'
MONGODB_HOST = os.environ.get('OPAC_PROC_MONGODB_HOST', 'localhost')
MONGODB_PORT = os.environ.get('OPAC_PROC_MONGODB_PORT', 27017)
MONGODB_USER = os.environ.get('OPAC_PROC_MONGODB_USER', None)
MONGODB_PASS = os.environ.get('OPAC_PROC_MONGODB_PASS', None)

MONGODB_SETTINGS = mongodb_settings('OPAC_PROC_MONGODB', MONGODB_NAME)

# CONEXÃO MONGO OPAC WEB APP -----------------------------------------
OPAC_MONGODB_NAME = 'opac_testing'
OPAC_MONGODB_HOST = os.environ.get('OPAC_MONGODB_HOST', 'localhost')
OPAC_MONGODB_PORT = os.environ.get('OPAC_MONGODB_PORT', 27017)
OPAC_MONGODB_USER = os.environ.get('OPAC_MONGODB_USER', None)
OPAC_MONGODB_PASS = os.environ.get('OPAC_MONGODB_PASS', None)

OPAC_MONGODB_SETTINGS = mongodb_settings('OPAC_MONGODB', OPAC_MONGODB_NAME)


# CONEXÃO MONGO OPAC PROC LOGS ---------------------------------------
OPAC_PROC_LOG_MONGODB_NAME = 'opac_proc_logs_testing'
OPAC_PROC_LOG_MONGODB_HOST = os.environ.get('OPAC_PROC_LOG_MONGODB_HOST', 'localhost')
OPAC_PROC_LOG_MONGODB_PORT = os.environ.get('OPAC_PROC_LOG_MONGODB_PORT', 27017)
OPAC_PROC_LOG_MONGODB_USER = os.environ.get('OPAC_PROC_LOG_MONGODB_USER', None)
OPAC_PROC_LOG_MONGODB_PASS = os.environ.get('OPAC_PROC_LOG_MONGODB_PASS', None)

OPAC_PROC_LOG_MONGODB_SETTINGS = mongodb_settings(
    'OPAC_PROC_LOG_MONGODB', OPAC_PROC_LOG_MONGODB_NAME
)
