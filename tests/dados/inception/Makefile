COMPOSE = docker compose -f srcs/docker-compose.yml

all:
	mkdir -p /home/wil/data/wordpress /home/wil/data/mariadb
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

clean: down
	docker system prune -af

fclean: clean
	sudo rm -rf /home/wil/data

re: fclean all

.PHONY: all down clean fclean re
