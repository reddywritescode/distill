FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY distill_llm ./distill_llm
COPY templates ./templates
COPY prices.yaml ./
RUN pip install --no-cache-dir .
ENTRYPOINT ["distill"]
CMD ["status"]
