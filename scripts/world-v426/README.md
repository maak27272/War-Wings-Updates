# Publicación opcional v426

El flujo de GitHub Actions construye una candidata de prueba a partir de la APK pública v424, comprobando su SHA-256. Genera la etapa v425, verifica su firma y usa su hash efectivo como entrada explícita de la etapa v426. Así no depende del hash variable de una compilación local intermedia.

La preparación se probó localmente de principio a fin, con 19 comprobaciones del cliente de escuadrones y 2.342 del catálogo de banderas, además de las comparaciones de métodos, recursos, ZIP y firma.

El repositorio de actualizaciones recibe los directorios `squadron_v425` y `world_flags_v426` dentro de `scripts/world-v426`, junto con `prepare_release.py`. El archivo `release-world-v426.yml` corresponde a `.github/workflows/release-world-v426.yml`.

El flujo publica **v426 como prerelease opcional**, con `--latest=false` y metadatos `mandatory=false`. No modifica la última versión estable ni ejecuta comandos de Render o Neon. No reemplaza una publicación v426 ya existente.

El código del servidor se aplicó en la rama activa `war-wings-online-api`, commit `e10dfd5c26644f862aedd91ed5cecdcebd3244de`, y su despliegue en Render se verificó como `live`. Se comprobaron la nueva tabla de contribuciones y la clasificación real en la base de datos.
