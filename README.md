# Builder API y sitio Astro

Recibe del CMS una instantánea, ejecuta Astro y guarda el HTML, las portadas y el ZIP de un build. La vista previa, el archivo y la generación requieren el mismo token de servicio que usa el CMS.

1. En `site` ejecuta `npm ci`. Astro genera `/`, `/blog/`, `/portafolio/`, `/contacto/` y `/blog/{slug}/` por cada entrada lista.
2. Crea un entorno virtual Python 3.12 en la raíz del Builder e instala `requirements.txt`. Configura las variables de `.env.example`.
3. Ejecuta `python -m uvicorn builder_api.main:app --host 127.0.0.1 --port 8001`.
4. Verifica [Swagger](http://127.0.0.1:8001/docs). Envía la instantánea en JSON con `Content-Length`. La respuesta 201 identifica el build. El CMS utiliza el mismo `build_id` para retransmitir archivos y publicar.

[OpenAPI para importar](docs/openapi.json).

El directorio `BUILD_DIR` necesita almacenamiento persistente para conservar vistas previas tras reiniciar. Los builds se generan en un directorio temporal y se mueven tras terminar. Conserva un solo proceso por instancia para respetar la exclusión del Builder. Configura `PUBLIC_SITE_ORIGIN` y `METRICS_PUBLIC_URL` para habilitar la captura en el dominio público.

El tema recibe el nombre, la descripción, la landing, la fotografía y las publicaciones del CMS. El contenido de cada blog viaja en su propia instantánea. El Builder escribe en `media/` las imágenes de esa instantánea e incluye `site/public/theme/walnut.webp` como parte compartida del tema.

El panel guarda los tipos de sección como una primera línea del contenido Markdown. Por ejemplo, `<!-- webapis:projects -->` hace que los encabezados `###` se muestren como proyectos con detalles desplegables. Perfil administra `about`, `education`, `contact`, `professional` y `personal` en la misma landing. Los enlaces se guardan como `- [Etiqueta](https://ejemplo.com/) — Descripción`. También se admite `mailto`. Las secciones históricas conservan su contenido y aparecen en el portafolio.

El blog publicado filtra por título, resumen y presencia de portada en el navegador. Las cuatro rutas y los artículos pueden recorrerse dentro de la vista previa con la política de seguridad actual. Las fechas de edición existen en el CMS y el panel. La instantánea del Builder carece de fechas de artículo.

Para varios sitios en dominios distintos, configura `PUBLIC_SITE_ORIGINS_BY_BLOG` como mapa JSON de ID de blog a origen HTTPS. Para ejecutar todos los blogs locales bajo un solo origen, configura `PUBLIC_SITE_ORIGIN`.
