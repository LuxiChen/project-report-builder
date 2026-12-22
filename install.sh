#!/bin/sh
set -eu
case "$0" in */*) here=${0%/*} ;; *) here=. ;; esac
exec sh "$here/run.sh" manage.py install "$@"
