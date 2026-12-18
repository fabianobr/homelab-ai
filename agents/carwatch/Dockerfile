FROM python:3.12.16-slim-trixie@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b

RUN pip install --no-cache-dir uv==0.13.9

WORKDIR /app
COPY pyproject.toml ./
COPY src/ ./src/
COPY migrations/ ./migrations/
COPY config/ ./config/

RUN uv pip install --system --no-cache . certifi==2026.10.18 Pillow==13.0.0

# `carwatch` is installed non-editably into site-packages, so cli.py cannot
# infer config/ and migrations/ from its own __file__ — point it at WORKDIR,
# where both directories were COPYed above.
ENV CARWATCH_ROOT=/app

ENTRYPOINT ["carwatch"]
CMD ["--help"]
