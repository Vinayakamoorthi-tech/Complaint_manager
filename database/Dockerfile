# Build from the database/ directory (or repo root with -f database/Dockerfile database):
#   docker build -t smart-complaint-db ./database
#
# Required runtime environment variables (pass via -e or Docker Compose, never hardcode here):
#   MYSQL_ROOT_PASSWORD   (or MYSQL_RANDOM_ROOT_PASSWORD=1)
#   MYSQL_USER
#   MYSQL_PASSWORD
#   MYSQL_DATABASE=smart_complaint_system

FROM mysql:8.0

ENV MYSQL_DATABASE=smart_complaint_system

# Numeric prefixes guarantee MySQL runs initialization scripts in exact order
# on first startup with an empty data volume.
COPY init.sql /docker-entrypoint-initdb.d/01-init.sql
COPY schema.sql /docker-entrypoint-initdb.d/02-schema.sql
COPY seed.sql /docker-entrypoint-initdb.d/03-seed.sql

EXPOSE 3306

HEALTHCHECK --interval=10s --timeout=5s --retries=5 --start-period=30s \
  CMD ["mysqladmin", "ping", "-h", "127.0.0.1", "--silent"]
