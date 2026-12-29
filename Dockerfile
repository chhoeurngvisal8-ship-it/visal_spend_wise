FROM python:3.13-slim
WORKDIR /srv/spendwise
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Mount a volume at /srv/spendwise/instance so the SQLite database survives redeploys.
VOLUME /srv/spendwise/instance
ENV PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "gunicorn --workers 1 --threads 4 --bind 0.0.0.0:$PORT wsgi:app"]
