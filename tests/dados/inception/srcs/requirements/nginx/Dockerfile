FROM debian:bookworm

RUN apt-get update && apt-get install -y nginx openssl \
    && rm -rf /var/lib/apt/lists/*

COPY conf/default.conf /etc/nginx/sites-available/default
COPY tools/certificate.sh /usr/local/bin/certificate.sh

RUN bash /usr/local/bin/certificate.sh

EXPOSE 443

CMD ["nginx", "-g", "daemon off;"]
