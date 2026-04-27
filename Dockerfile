FROM python:3.13.3-slim-bookworm AS vault-tui

COPY ./vault_tui ./vault_tui
COPY ./requirements.txt ./requirements.txt
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV TERM=linux
ENV TERMINFO=/etc/terminfo

RUN uv pip install --system -r requirements.txt
