#!/bin/sh
set -e
export REDIS_URL=redis://$OPAC_PROC_REDIS_HOST:$OPAC_PROC_REDIS_PORT/0
export WORKER_PATH="/app/"

case "${OPAC_PROC_SCHEDULER_MODE:-all}" in
    catalog) python -m opac_proc.core.catalog_schedule ;;
    all) python "$WORKER_PATH/opac_proc/manage.py" clear_and_setup_all_schedulers ;;
    *) echo "Modo de agendamento inválido" >&2; exit 1 ;;
esac

exec rqscheduler \
    --url=$REDIS_URL \
    --path=$WORKER_PATH \
    --interval=2 \
    --verbose
