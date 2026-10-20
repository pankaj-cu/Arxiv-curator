FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /usr/local/bin/uv
ENV AIRFLOW_HOME=/opt/airflow PYTHONPATH=/opt/airflow UV_NO_CACHE=1 UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 PATH="/opt/airflow/.venv/bin:$PATH" HF_HOME=/opt/airflow/models \
    OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libglib2.0-0 libgl1 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -g 50000 airflow && useradd -u 50000 -g 50000 -m airflow
WORKDIR /opt/airflow
COPY airflow/pyproject.toml airflow/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project \
    && mkdir -p logs models data dags \
    && chown -R airflow:airflow /opt/airflow
COPY --chown=airflow:airflow src ./src
COPY --chown=airflow:airflow airflow/dags ./dags
COPY --chmod=755 airflow/entrypoint.sh /entrypoint.sh
USER airflow
CMD ["/entrypoint.sh"]
