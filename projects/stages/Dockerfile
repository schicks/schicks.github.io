FROM python:3.13-slim

# Without this, output still buffered when a container is killed is lost.
ENV PYTHONUNBUFFERED=1
WORKDIR /app

COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir '.[s3]'
COPY examples ./examples

USER nobody
CMD ["python", "examples/export.py", "--help"]
