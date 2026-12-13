#!/bin/bash
set -e
DB_PASSWORD=$(cat /run/secrets/db_password)
ADMIN_PASSWORD=$(grep WP_ADMIN_PASSWORD /run/secrets/credentials | cut -d= -f2)

for i in $(seq 30); do
    mariadb -h mariadb -u "$MYSQL_USER" -p"$DB_PASSWORD" -e ";" && break
    sleep 1
done

if [ ! -f /var/www/html/wp-config.php ]; then
    wp core download --allow-root --path=/var/www/html
    wp config create --allow-root --dbname="$MYSQL_DATABASE" \
        --dbuser="$MYSQL_USER" --dbpass="$DB_PASSWORD" --dbhost=mariadb
    wp core install --allow-root --url="$DOMAIN_NAME" --title=Inception \
        --admin_user="$WP_ADMIN_USER" --admin_password="$ADMIN_PASSWORD" \
        --admin_email=wil@student.42.fr
fi

exec php-fpm8.2 -F
