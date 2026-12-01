FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY releasegate releasegate
COPY vendor vendor
COPY fixtures fixtures
RUN mkdir /reports && chown 65532:65532 /reports
USER 65532:65532
WORKDIR /reports
ENV PYTHONPATH=/app
ENTRYPOINT ["python", "-m", "releasegate"]
CMD ["demo", "--out", "/reports"]
