# v426 oficial y obligatoria

Esta configuración sustituye la publicación opcional anterior. La versión principal de GitHub es v426 y el feed debe contener `latest_version=426`, `minimum_version=426`, `mandatory=true` y `published=true`.

Se conserva la APK firmada y verificada, con SHA-256 `c01564ed1d3955a5be00fa28cbeaa6a20304c705cbff66a40165c7a9145f9234`. No se recompila ni se cambia el paquete de datos v373.

Se revisó el actualizador Android real en `classes2.dex`: consulta `https://github.com/maak27272/War-Wings-Updates/releases/latest/download/latest.json`, usa `PackageInfo.versionName` para identificar la versión instalada y exige actualizar cuando `mandatory` es verdadero y la versión instalada es inferior a `minimum_version`. Las versiones 423–425 requieren actualizar; la 426 permite continuar.

El flujo verifica la descarga antes de cambiar el canal, reemplaza únicamente los metadatos, convierte la release existente en oficial/principal y comprueba el resultado. El cambio no despliega ni modifica el servidor de Render.
