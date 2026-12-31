#!/bin/sh
# Restart this workspace's private development server after a reboot.
set -eu
cd "$(dirname "$0")/.."
data=/private/tmp/naren-tasks-729
test -d "$PWD/.mysql/data/mysql"
if [ ! -L "$data" ]; then ln -s "$PWD/.mysql/data" "$data"; fi
test "$(readlink "$data")" = "$PWD/.mysql/data"
exec mysqld --no-defaults --basedir=/usr/local/mysql --datadir="$data" --secure-file-priv=NULL --skip-networking --mysqlx=OFF --socket="$data/app.sock" --log-error=server.log
