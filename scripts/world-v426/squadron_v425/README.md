# Escuadrones v425 — borrador local

Estado: candidata de prueba para revisión, incluida en la APK v426. **El servidor y la migración de puntos se desplegaron y verificaron el 3 de diciembre de 2026.** La APK parte de la v424 y conserva su corrección de mandos. La APK v426 permite mostrar los campos nuevos de aporte y nivel del servidor actualizado.

## Causa del problema

La API ordenaba los escuadrones por fecha de creación descendente. Además, buscaba los puntos en una temporada antigua `Community PvE YYYY-MM`, aunque las partidas actuales ya usan temporadas semanales. Los totales quedaban en cero y la posición dependía del orden de creación.

La APK tenía otros valores provisionales: aporte personal fijo en `0`, nivel `ONLINE` y puntos semanales del miembro calculados como puntos acumulados divididos entre cuatro. Al abrir la lista, también volvía a ordenar por cargo y puntos acumulados.

## Comportamiento preparado

| Concepto | Regla de esta beta |
| --- | --- |
| Aporte semanal por victoria | +30 |
| Aporte semanal por derrota | −15, con mínimo individual de 0 |
| Puntaje del escuadrón | Suma de los aportes semanales ganados para ese escuadrón |
| Orden global | Puntos, victorias y, en caso de empate, fecha de creación e identificador estables |
| Reinicio semanal | Lunes a las 00:00 UTC; la consulta cambia a la nueva semana |
| Experiencia permanente | +30 por victoria; una derrota no resta experiencia |
| Nivel | Empieza en 1; sube cada 50.000 de experiencia |

La escala de 50.000 aprovecha el valor que ya tenía la barra reconstruida. La experiencia, los niveles y sus coeficientes son una **regla de reconstrucción para esta beta**, no una afirmación sobre las reglas históricas originales de War Wings. Los niveles no entregan moneda ni desbloquean automáticamente plazas o recompensas.

El escuadrón se captura al iniciar la partida. Cambiar de grupo durante el combate no transfiere su aporte al grupo nuevo. Las contribuciones ya ganadas permanecen en el escuadrón de origen aunque el miembro salga. La experiencia permanente tampoco se reinicia con la semana.

El registro de puntos, los resultados personales, la liga y el recibo de la partida se confirman en la misma transacción. Una repetición del mismo resultado devuelve el recibo guardado; un resultado vencido o rechazado no aporta puntos. Si falla el guardado, se revierte toda la transacción.

La migración local recupera únicamente resultados aceptados y atribuibles a la membresía documentada. Es idempotente. No inventa aportes de periodos anteriores al ingreso, ni reconstruye movimientos históricos entre grupos que no se registraron.

## Compatibilidad y pruebas

El servidor responde con `ProtocolVersion: 425` y campos separados para puntos semanales, aporte personal, experiencia, nivel y progreso. La nueva APK conserva la ruta anterior cuando recibe datos de un servidor antiguo. Para mostrar correctamente todos los campos nuevos se necesitan ambos cambios.

Comprobaciones realizadas:

- 14 pruebas de integración en PostgreSQL local, con transacciones reales y reintentos concurrentes. Incluyen clasificación antes del límite de 50, búsqueda con puesto global, historial, cambio de grupo, reinicio semanal y reversión ante fallo de guardado.
- 75 pruebas existentes de resultados, vencimientos, MVP, tabla semanal y liga.
- 21 pruebas existentes de permisos y operaciones de escuadrones, con configuración de autenticación de prueba.
- 19 comprobaciones del cliente administrado: decodificador real de la APK, modelos nativos, etiquetas, progreso, clasificación de miembros y compatibilidad anterior.
- Comparación de 38.919 métodos sin cambios; seis métodos de escuadrones modificados intencionalmente.
- Integridad del ZIP, conservación del contenido durante la firma, alineación y firmas APK v1/v2/v3 con el mismo certificado de la v424.

**Pendiente:** prueba visual y funcional dentro de Android o un emulador. Las pruebas administradas no ejecutan la interfaz de Unity ni sustituyen una partida real. Los resultados siguen usando el protocolo de beta con combates locales y validación existente; esta corrección no lo convierte en un servidor de combate autoritativo.

## Reproducir la APK local

Se requieren Python 3, Mono con `mcs`, Mono.Cecil 0.11 y la APK v424 firmada cuyo SHA-256 es `f6b0aa8205faa0b7af5b94995b772c352d9ab67da40c9195a834039365696996`.

```bash
python tools/squadron_v425/build.py /ruta/v424.apk \
  --output /ruta/build-v425 \
  --cecil /ruta/Mono.Cecil.dll
```

Para firmar y verificar localmente, añadir `--signer /ruta/uber-apk-signer-1.3.0.jar`. Si la instalación del firmador necesita su keystore de depuración incorporado por separado, usar `--debug-keystore /ruta/debug.keystore`. Java debe estar disponible. La clave de depuración es pública y ya era la utilizada por la v424.

Con una instalación de Mono fuera del sistema se pueden indicar `--mono`, `--mcs` y `--mono-config`; su directorio de bibliotecas del framework debe ir primero en `MONO_PATH`.

El script genera la candidata y `validation.json` localmente. No contiene operaciones de Git, GitHub, Render o base de datos.

## Reproducir las pruebas del servidor

```bash
TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55439/postgres \
  python -m unittest test_squad_points_v425 -v
```

Las pruebas crean y borran únicamente esquemas temporales y rechazan destinos que no sean `localhost` o `127.0.0.1`. Deben ejecutarse con una instancia local de PostgreSQL desechable.

```bash
python -m unittest test_community test_expired_results test_mvp_v371 test_weekly_v370 test_league_v364 -q
JWT_SECRET=squadron-test-secret-32-characters-long python -m unittest test_squadrons_v362 -q
```
