#!/bin/bash

set -e

export PATH=$PATH:/tmp/oracle_lib
export OMP_NUM_THREADS=1

apt-get update --allow-releaseinfo-change

REQSSUM=`md5sum /etc/odoo/requirements.txt`
if [ "$REQSUM" != "`cat /etc/_dependencies_installed`" ]; then
    echo ">> Dependencies already installed"
else
    echo ">> Installing dependencies"
    apt install zip wget libaio1 libaio-dev -y
    # install python packages
    pip3 install pip --upgrade
    pip3 install -r /etc/odoo/requirements.txt --log /var/log/pip.log
    md5sum /etc/odoo/requirements.txt > /etc/_dependencies_installed
fi

if [ -v PASSWORD_FILE ]; then
    PASSWORD="$(< $PASSWORD_FILE)"
fi

# set the postgres database host, port, user and password according to the environment
# and pass them as arguments to the odoo process if not present in the config file
: ${HOST:=${DB_PORT_5432_TCP_ADDR:='db'}}
: ${PORT:=${DB_PORT_5432_TCP_PORT:=5432}}
: ${USER:=${DB_ENV_POSTGRES_USER:=${POSTGRES_USER:='odoo'}}}
: ${PASSWORD:=${DB_ENV_POSTGRES_PASSWORD:=${POSTGRES_PASSWORD:='odoo'}}}

DB_ARGS=()
function check_config() {
    param="$1"
    value="$2"
    if grep -q -E "^\s*\b${param}\b\s*=" "$ODOO_RC" ; then
        value=$(grep -E "^\s*\b${param}\b\s*=" "$ODOO_RC" |cut -d " " -f3|sed 's/["\n\r]//g')
    fi;
    DB_ARGS+=("--${param}")
    DB_ARGS+=("${value}")
}
check_config "db_host" "$HOST"
check_config "db_port" "$PORT"
check_config "db_user" "$USER"
check_config "db_password" "$PASSWORD"

case "$1" in
    -- | odoo)
        shift
        if [[ "$1" == "scaffold" ]] ; then
            echo "Scaffold ..."
            echo "executing odoo $@"
            exec odoo "$@"
        else
            echo "Waiting for PSQL..."
            wait-for-psql.py ${DB_ARGS[@]} --timeout=30
            echo "executing odoo with args $@"
            exec odoo "$@" "${DB_ARGS[@]}"
        fi
        ;;
    -*)
        echo "Waiting for PSQL..."
        wait-for-psql.py ${DB_ARGS[@]} --timeout=30
        echo "executing odoo with args $@"
        exec odoo "$@" "${DB_ARGS[@]}"
        ;;
    *)
        echo "executing $@"
        exec "$@"
esac

exit 1
