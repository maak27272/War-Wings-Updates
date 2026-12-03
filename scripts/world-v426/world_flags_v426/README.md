# Banderas del mundo — v426 de prueba

**Candidata de prueba, pendiente de validación dentro del juego.** Publicar esta APK no despliega el servidor ni modifica datos de jugadores.

La candidata añade 164 banderas y amplía el catálogo a **250 países y territorios**: los 249 códigos ISO 3166-1 alfa-2 del catálogo usado, más `XK`. Incluye Costa Rica, los demás países de Centroamérica, Palestina y el Vaticano. Las opciones existentes y las variantes especiales se conservan.

Se corrige además una asociación incorrecta del recurso original: `DO` tenía la imagen de Dominica. Ahora `DO` muestra República Dominicana y el nuevo código `DM` muestra Dominica. Los archivos originales y los países guardados de los jugadores no se modifican.

## Integración en las pantallas

La ampliación cubre las dos rutas de carga que ya utiliza la APK:

1. `IntegrationBridge.OriginalCountryTexture335`: perfil, previsualizaciones, selector, tablas individuales, tabla de escuadrones, miembros y otras pantallas que llaman a `osNguiRoot.LoadNationTexture`.
2. `osNguiRoot.LoadAsset<T>`: amigos y componentes que solicitan directamente `Nation_XX`. Solo se interceptan solicitudes de `Texture2D` para los recursos nuevos o corregidos; prefabs, otros tipos y otros nombres mantienen su ruta original.

Ambas rutas utilizan `WarWingsWorldFlags.dll`. El cargador comparte la textura por código, la crea cuando se solicita y conserva los filtros y el ajuste de bordes adecuados para la UI. Los recursos nuevos van dentro de la APK; no requieren descargar cada bandera mientras se juega.

También se amplían las listas fijas de `ProfileCountriesV367.Codes` y `LocalPlayerIdentity.Countries`, que antes podían convertir un país nuevo en `Unknown` o impedir guardarlo. Los nombres del selector están disponibles en español e inglés. La selección y el servidor siguen intercambiando códigos, por ejemplo `CR`, y no el texto traducido.

Las imágenes se preparan en PNG RGBA de **122 × 77 píxeles**, con una ligera textura derivada de la tela original. Se conservan los dibujos y las proporciones de las banderas nuevas, incluidas las no rectangulares; el espacio sobrante queda transparente. Los widgets, materiales y dimensiones de cada pantalla permanecen a cargo de la interfaz nativa.

Las banderas anteriores, incluidas las históricas o variantes que ya tenía el juego, siguen disponibles mediante su cargador previo. Esta ampliación no sustituye todas las banderas antiguas por diseños actuales.

## Servidor y versiones

**Esta ampliación de banderas no necesita una modificación del servidor:** los modelos actuales admiten códigos de nacionalidad de dos letras y los devuelven en perfiles y clasificaciones. Sí es necesaria la APK nueva en los dispositivos que deban seleccionar o ver los códigos añadidos. Un cliente antiguo puede mostrar su bandera de reserva para un código que no conozca.

La base es la candidata local v425, por lo que se conservan la corrección de mandos de la v424 y los cambios preparados de escuadrones. **El cambio correspondiente del servidor de escuadrones ya está desplegado y verificado** en la rama activa `war-wings-online-api` (commit `e10dfd5c26644f862aedd91ed5cecdcebd3244de`).

## Comprobaciones realizadas

- Cobertura y códigos únicos para las 250 entradas del catálogo.
- 2.342 comprobaciones administradas con las clases reales de la APK: catálogo del selector, aceptación de códigos para guardado, normalización del perfil y combate, nombres, selección por tipo de recurso y cabeceras/dimensiones de los PNG.
- Validación de las 165 imágenes incorporadas: 164 nuevas y la corrección de `DO`, con hashes y decodificación completa del PNG.
- Comparación semántica de 41.321 métodos sin cambios. Se modifican cinco métodos de país/carga respecto de la v425 y se incorpora el proveedor nuevo.
- Las 19 comprobaciones administradas del cliente de escuadrones de la v425 también pasan utilizando las DLL de esta candidata.
- Conservación de los recursos anteriores, cambios de ZIP limitados a las tres DLL modificadas, el proveedor nuevo y `versionName`.
- Alineación y firmas APK v1/v2/v3 verificadas con el mismo certificado de depuración que las versiones anteriores. Se comprueba que firmar no altere el contenido del paquete.

**Pendiente:** comprobar visualmente la selección, persistencia y presentación dentro de Android o un emulador. Las comprobaciones administradas no ejecutan los renderizadores ni los componentes nativos de Unity. Esta candidata no se ha distribuido como versión final.

## Reproducir la compilación

Los PNG preparados y el catálogo están incluidos en este directorio; no se necesita red para compilarlos. Se requieren Python 3 con Pillow, Mono/mcs, Mono.Cecil 0.11 y la candidata v425 cuyo SHA-256 es `d9ac1d23adbabc27c3624afba71e9d2bb23a3fc4613c2bcd82a9f23b11ccb999`.

```bash
python tools/world_flags_v426/build.py /ruta/v425.apk \
  --output /ruta/build-v426 \
  --cecil /ruta/Mono.Cecil.dll
```

Para firmar y verificar, añadir `--signer /ruta/uber-apk-signer-1.3.0.jar` y, si corresponde, `--debug-keystore /ruta/debug.keystore`. Se usa la clave pública de depuración que ya firmaba las versiones anteriores, no una clave de producción privada.

Las instalaciones de Mono fuera del sistema pueden indicar `--mono`, `--mcs` y `--mono-config`, con su framework primero en `MONO_PATH`. El script genera un `validation.json` con los hashes y resultados efectivos. No contiene comandos de publicación ni despliegue.

## Origen de los recursos

Los dibujos nuevos y los nombres proceden de [Flagpedia / Flagcdn](https://flagpedia.net/download/api), cuyo servicio declara que utiliza vectores de Wikimedia Commons. Se empleó el formato PNG `https://flagcdn.com/w320/{codigo}.png`, consultado el 3 de diciembre de 2026. Se agradece y conserva la atribución al proveedor.

`catalog.json` registra las URLs y SHA-256 de origen y del PNG preparado. `prepare_assets.py` permite regenerar los recursos a partir de ese servicio y de las texturas originales, con Pillow, NumPy y pycountry:

```bash
python tools/world_flags_v426/prepare_assets.py \
  --work /ruta/recursos-descargados \
  --original /ruta/banderas-originales
```

Los nombres de países y territorios identifican las entradas del catálogo; no cambian las reglas de combate, los árboles de aviones ni las clasificaciones del servidor.
