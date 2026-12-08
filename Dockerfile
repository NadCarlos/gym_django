ARG TARGETARCH
# SQLite security update, pinned Debian packages compatible with glibc >= 2.38.
# Keep the stable base; do not enable the unstable repository in the runtime.
FROM scratch AS sqlite-amd64
ADD --checksum=sha256:7789bf0b2338b781de388d83d7c473f9386c9ef638af110b5c1b3d1debb36f00 https://deb.debian.org/debian/pool/main/s/sqlite3/libsqlite3-0_3.54.1-2_amd64.deb /libsqlite3-0.deb
FROM scratch AS sqlite-arm64
ADD --checksum=sha256:27416ae5fd9a8a491cacc2316cb08ebf31ac0d3d628da5576e04eeba365605a4 https://deb.debian.org/debian/pool/main/s/sqlite3/libsqlite3-0_3.54.1-2_arm64.deb /libsqlite3-0.deb
FROM sqlite-${TARGETARCH} AS patched-sqlite

# Official CPython currently bundles Expat 2.9.0; use 2.11.0 with the upstream CVE-2026-137992 fix.
FROM python:3.12.16-slim-trixie@sha256:8523d6abeb48ceae0b7240d30c5808fc26cb79c1a635bacdf19cf3baecfbec07 AS patched-expat
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential pkg-config xz-utils patch \
    && rm -rf /var/lib/apt/lists/*
ADD --checksum=sha256:61e7614b602201c28a189dafee78f5bceaee192bbde46a930752ff09cf5542fa https://github.com/libexpat/libexpat/releases/download/R_2_11_0/expat-2.11.0.tar.xz /tmp/expat.tar.xz
ADD --checksum=sha256:b5796915dc45ff745cfb4e990a7e7c93d6f546328a102ce31448d69ebc37575c https://www.python.org/ftp/python/3.12.16/Python-3.12.16.tar.xz /tmp/python.tar.xz
ADD --checksum=sha256:55350bc82eeb09b0626bda68f590ebdeafc271b064b947e7cbd40e4924df2351 https://github.com/libexpat/libexpat/commit/accaab524822d6191bc2ddbeeb7f01e0a56c37fc.patch /tmp/expat-fix.patch
COPY scripts/tests/expat-duplicate-attributes.c /tmp/expat-duplicate-attributes.c
COPY scripts/build-patched-pyexpat.sh /tmp/build-patched-pyexpat.sh
RUN sh /tmp/build-patched-pyexpat.sh

# Shared base keeps native mysqlclient libraries compatible across build/runtime.
FROM python:3.12.16-slim-trixie@sha256:8523d6abeb48ceae0b7240d30c5808fc26cb79c1a635bacdf19cf3baecfbec07 AS base
COPY --from=patched-expat /out/ /usr/local/lib/python3.12/lib-dynload/
RUN python3 -c 'import pyexpat; assert pyexpat.version_info == (2, 11, 0), pyexpat.EXPAT_VERSION'
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY config/dpkg-runtime-excludes /etc/dpkg/dpkg.cfg.d/cermed-runtime-excludes
# MariaDB 11.8.10 fixes the client advisories still present in Debian 13 packages.
# Signing key: 177F4010FE56CA3336300305F1656F24C74CD1D8; scoped to this source.
ADD --chmod=0644 --checksum=sha256:00adb387f4c12e8982cfc28165d225695621494354cd58108c6845063bfb74b5 https://mariadb.org/mariadb_release_signing_key.pgp /usr/share/keyrings/mariadb.asc
RUN printf '%s\n' 'deb [signed-by=/usr/share/keyrings/mariadb.asc] https://archive.mariadb.org/mariadb-11.8.10/repo/debian trixie main' > /etc/apt/sources.list.d/mariadb.list
RUN --mount=type=bind,from=patched-sqlite,source=/libsqlite3-0.deb,target=/tmp/libsqlite3-0.deb \
    set -eux; \
    apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends default-mysql-client cron locales ca-certificates \
        libssl3t64 openssl openssl-provider-legacy \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libc6)" ge '2.41-12+deb13u5' \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libmariadb3)" eq '1:11.8.10+maria~deb13' \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libssl3t64)" ge '3.5.10-1~deb13u1' \
    && sed -i '/es_AR.UTF-8/s/^# //g' /etc/locale.gen \
    && locale-gen \
    && dpkg -i /tmp/libsqlite3-0.deb \
    && python3 -c 'import sqlite3; assert sqlite3.sqlite_version_info == (3, 54, 1), sqlite3.sqlite_version' \
    && python3 -c 'import ssl; assert ssl.OPENSSL_VERSION_NUMBER >= 0x305000A0, ssl.OPENSSL_VERSION' \
    && rm -f /usr/bin/nsenter /usr/bin/infocmp /usr/bin/newgidmap /usr/bin/newuidmap \
    && perl -e 'for (@INC) { my $file = "$_/Net/FTP.pm"; if (-e $file) { unlink $file or die "Cannot remove $file: $!\n"; } }' \
    && perl -e 'for (@INC) { die "Net::FTP remains installed\n" if -e "$_/Net/FTP.pm"; }' \
    && rm -rf /var/lib/apt/lists/*
ENV LANG=es_AR.UTF-8 LANGUAGE=es_AR:es LC_ALL=es_AR.UTF-8
RUN python -m pip install --no-cache-dir pip==26.2.2

FROM base AS dependencies
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential default-libmysqlclient-dev pkg-config \
    && rm -rf /var/lib/apt/lists/*
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt /app/
RUN pip install --no-cache-dir pip==26.2.2 \
    && pip install --no-cache-dir --require-hashes -r requirements.txt \
    && pip check

FROM base AS runtime
COPY --from=dependencies /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY . /app/
EXPOSE 8000
