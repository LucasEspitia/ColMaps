PYTHON ?= python
.PHONY: data reproduce-rq1 reproduce-rq2 reproduce-rq3

data:
	docker compose up --build data-import

reproduce-rq1 reproduce-rq2 reproduce-rq3:
	$(PYTHON) -IB zenodo/scripts/sanitize-artifacts.py --reproduce $(patsubst reproduce-%,%,$@)
