#!/bin/bash
set -e

# Grant jenkins user access to mounted host Docker socket if present
if [ -S /var/run/docker.sock ]; then
    SOCK_GID=$(stat -c '%g' /var/run/docker.sock)
    if [ "${SOCK_GID}" = "0" ]; then
        chmod 666 /var/run/docker.sock || true
    else
        if ! getent group "${SOCK_GID}" >/dev/null 2>&1; then
            groupadd -g "${SOCK_GID}" hostdocker
        fi
        GROUP_NAME=$(getent group "${SOCK_GID}" | cut -d: -f1)
        usermod -aG "${GROUP_NAME}" jenkins
    fi
fi

chown -R jenkins:jenkins /var/jenkins_home

exec gosu jenkins /usr/bin/tini -- /usr/local/bin/jenkins.sh "$@"
