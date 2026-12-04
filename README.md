# WebAPIs Builder

API en Python y FastAPI que recibe una instantánea del CMS y ejecuta Astro con Node.js. Devuelve una vista previa y un archivo ZIP con el sitio estático. El CMS utiliza ese artefacto para publicar.

## Instalación local

Requisitos: Python 3.12 y Node.js compatible con el proyecto Astro. Desde la raíz del repositorio, en Bash:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix site ci
cp .env.example .env
# Configura .env antes de cargarlo.
set -a
source ./.env
set +a
python -m uvicorn builder_api.main:app --host 127.0.0.1 --port 8001
```

[Swagger local](http://127.0.0.1:8001/docs) · [OpenAPI](docs/openapi.json)

## Variables de entorno

- `SERVICE_TOKEN` debe coincidir con el del CMS.
- `BUILD_DIR` indica dónde se guardan los artefactos. `BUILD_TIMEOUT` y `MAX_BUILDS` controlan el tiempo y la retención. `NODE_BINARY` permite indicar el ejecutable de Node.js.
- `PUBLIC_SITE_ORIGIN` indica el origen del sitio. `PUBLIC_SITE_ORIGINS_BY_BLOG` permite configurar un origen por blog. `METRICS_PUBLIC_URL` señala el servicio al que el sitio envía las visitas.

## Despliegue y comunicación

En EC2 el CMS se conecta a Builder por `http://172.31.39.191:8001`. El proxy acepta solicitudes desde la instancia del CMS. Builder usa un proceso de Uvicorn bajo systemd y guarda los artefactos en `/var/lib/webapis-builder/builds`. El [panel de producción](https://webapis-frontend.vercel.app/) recibe la vista previa a través del CMS.
