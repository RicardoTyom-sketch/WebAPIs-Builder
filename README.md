# Builder API y sitio Astro

Recibe del CMS una instantánea, ejecuta Astro y guarda el HTML, las portadas y el ZIP de un build. La vista previa, el archivo y la generación requieren el mismo token de servicio que usa el CMS.

1. En `site` ejecuta `npm ci`. El proyecto Astro vive en esta carpeta y genera `/`, `/blog/` cuando hay entradas y `/blog/{slug}/` por cada entrada.
2. Crea un entorno virtual Python 3.12 en la raíz del Builder e instala `requirements.txt`. Configura las variables de `.env.example`.
3. Ejecuta `python -m uvicorn builder_api.main:app --host 127.0.0.1 --port 8001`.
4. Verifica [Swagger](http://127.0.0.1:8001/docs). Envía la instantánea en JSON con `Content-Length`. La respuesta 201 identifica el build. El CMS utiliza el mismo `build_id` para retransmitir archivos y publicar.

[OpenAPI para importar](docs/openapi.json).

El directorio `BUILD_DIR` necesita almacenamiento persistente para conservar vistas previas tras reiniciar. Los builds se generan en un directorio temporal y se mueven tras terminar. Conserva un solo proceso por instancia para respetar la exclusión del Builder. Configura `PUBLIC_SITE_ORIGIN` y `METRICS_PUBLIC_URL` para habilitar la captura en el dominio público.
