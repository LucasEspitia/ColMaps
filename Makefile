.PHONY: data

data:
	docker compose up --build data-import
