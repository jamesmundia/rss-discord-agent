.PHONY: test validate build deploy register-commands

test:
	python3 -m compileall src
	pytest -q

validate:
	sam validate --template-file infra/template.yaml

build:
	sam build --template-file infra/template.yaml

deploy:
	./scripts/deploy.sh

register-commands:
	@echo "Usage: make register-commands APP_ID=<id> BOT_TOKEN=<token> GUILD_ID=<id>"
	@[ -n "$(APP_ID)" ] || (echo "APP_ID is required"; exit 1)
	@[ -n "$(BOT_TOKEN)" ] || (echo "BOT_TOKEN is required"; exit 1)
	@[ -n "$(GUILD_ID)" ] || (echo "GUILD_ID is required"; exit 1)
	./scripts/register_discord_commands.sh "$(APP_ID)" "$(BOT_TOKEN)" "$(GUILD_ID)"
