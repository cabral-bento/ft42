FROM debian:bookworm

RUN apt-get update && apt-get install -y php-fpm php-mysql curl mariadb-client \
    && rm -rf /var/lib/apt/lists/*

COPY tools/setup.sh /usr/local/bin/setup.sh

EXPOSE 9000

ENTRYPOINT ["bash", "/usr/local/bin/setup.sh"]
