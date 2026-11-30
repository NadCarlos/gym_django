build:
	docker compose build

VERANO_DEV_COMPOSE = docker compose -f docker-compose.yaml -f docker-compose-verano-dev.yaml

.PHONY: verano-init verano-import verano-up verano-stop verano-logs

# One-time setup against the local MySQL stack; refuses existing database/data.
verano-init:
	$(VERANO_DEV_COMPOSE) build web_verano
	docker compose run --rm --no-deps web python gym/manage.py create_verano_database
	$(VERANO_DEV_COMPOSE) run --rm --no-deps web_verano python gym/manage.py migrate --noinput
	docker compose run --rm --no-deps web python gym/manage.py verano_data export /app/backup_data/verano-local-inicial.json
	$(MAKE) verano-import

# Retry only the final import, using the existing snapshot and empty database.
verano-import:
	$(VERANO_DEV_COMPOSE) run --rm --no-deps web_verano python gym/manage.py verano_data import /app/backup_data/verano-local-inicial.json

verano-up:
	$(VERANO_DEV_COMPOSE) up --build -d web_verano

verano-stop:
	$(VERANO_DEV_COMPOSE) stop web_verano

verano-logs:
	$(VERANO_DEV_COMPOSE) logs -f web_verano

CERMED_REHEARSAL_PROJECT ?= cermed-upgrade

.PHONY: upgrade-inventory upgrade-build upgrade-check

upgrade-inventory:
	bash scripts/upgrade-inventory.sh

upgrade-build:
	docker compose --project-name "$(CERMED_REHEARSAL_PROJECT)" --env-file /dev/null -f docker-compose-upgrade.yaml build web db84

upgrade-check:
	docker compose --project-name "$(CERMED_REHEARSAL_PROJECT)" --env-file /dev/null -f docker-compose-upgrade.yaml up -d --wait db84
	docker compose --project-name "$(CERMED_REHEARSAL_PROJECT)" --env-file /dev/null -f docker-compose-upgrade.yaml run --rm web sh /app/scripts/validate-upgrade.sh

up:
	docker compose up

up-d:
	docker compose up -d

down:
	docker compose down

prod-up:
	sh scripts/compose-prod.sh up --build -d

prod-config:
	sh scripts/compose-prod.sh config --quiet

prod-deploy:
	sh scripts/compose-prod.sh up --build -d

prod-status:
	sh scripts/compose-prod.sh ps

prod-down:
	sh scripts/compose-prod.sh down

prod-restart:
	sh scripts/compose-prod.sh restart

run:
	docker compose build && docker compose up

down-v:
	docker compose down -v

migrate:
	docker compose run web python gym/manage.py migrate

makemigrations:
	docker compose run web python gym/manage.py makemigrations

create-superuser:
	docker compose run web python manage.py createsuperuser

shell:
	docker compose run web python manage.py shell

bash:
	docker exec -it gym_web bash

logs-web:
	docker logs gym_web

backup:
	docker compose exec web python gym/manage.py dbbackup

restore:
	docker compose exec web python gym/manage.py dbrestore -i "$(file)"

load:
	docker compose exec web ./load_db_to_docker_mysql.sh $(file)

dump:
	docker compose exec web ./dump_db_from_docker.sh
