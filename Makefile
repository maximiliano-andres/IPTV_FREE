.PHONY: run run-rust dev-frontend build check update-spa update-sports docker-up docker-down docker-logs

run:
	uv run uvicorn main:app --reload

run-rust:
	uv run granian --interface asgi main:app --host 127.0.0.1 --port 8000

docker-up:
	docker compose up -d --build

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f iptv-studio

dev-frontend:
	npm --prefix frontend run dev

build:
	npm --prefix frontend run build

check:
	npm --prefix frontend run build
	uv run ruff check .
	uv run pyright .
	uv run python -m unittest discover -s tests -v

update-spa:
	uv run python scripts/filter_m3u.py --preset spa

update-sports:
	uv run python scripts/filter_m3u.py --preset sports
