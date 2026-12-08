# Imagem dos serviços `lote_aberto` e `cdc` (python -m aberto).
# Separada da imagem de ingestão porque deltalake + pyarrow pesam ~150 MB e
# só estas etapas os usam. Contexto ./codigos (ver docker-compose.yml).
FROM python:3.12-slim

WORKDIR /app/codigos

COPY aberto/requirements.txt /tmp/requirements-aberto.txt
RUN pip install --no-cache-dir -r /tmp/requirements-aberto.txt

COPY aberto/ aberto/

ENV PYTHONUNBUFFERED=1 \
    LAGO_DIR=/app/dados/lago

ENTRYPOINT ["python", "-m", "aberto"]
CMD ["--help"]
