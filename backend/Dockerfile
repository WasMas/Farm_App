FROM python:3.13.18-slim-trixie
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DJANGO_SETTINGS_MODULE=config.cluster
COPY requirements.txt requirements-cluster.txt ./
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu --no-deps torch==2.15.0+cpu \
 && pip install --no-cache-dir -r requirements-cluster.txt
COPY . .
RUN DJANGO_SECRET_KEY=build-only python manage.py collectstatic --noinput
USER 10001:10001
ENV HOME=/tmp
CMD ["gunicorn", "--bind=0.0.0.0:8000", "--workers=1", "--threads=4", "--timeout=180", "config.wsgi:application"]
