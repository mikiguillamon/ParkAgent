# ParkAgent · Actualizaciones y acceso a staging

12 de diciembre de 2026 · Barcelona

## Qué usar

| Entorno | Acceso | Datos |
|---|---|---|
| Web del Mac | [Explorar](http://127.0.0.1:8767/) · [Cobertura](http://127.0.0.1:8767/operaciones) · [Revisión](http://127.0.0.1:8767/revision) | Base de trabajo local, actualizaciones municipales y complementos privados opcionales. |
| Demostración | [Simulación](http://127.0.0.1:8765/) | Base independiente. Conserva los cambios de simulación. |
| Pruebas de navegador | `python -m tests.simulation` en 127.0.0.1, puerto 8772 | Precios de ejemplo y base temporal. Se elimina al salir. |
| Staging de Coolify | [Buscador sin contraseña](https://park-stage.mikiguillamon.com/) y panel interno por túnel SSH | Datos municipales y base de simulación persistente propia. |

La aplicación conserva los perfiles, idiomas, navegación, calculadora del cartel y comunidad. En una instalación sin complementos privados se indica que falta la tarifa cuando los datos municipales no identifican un precio aplicable al vehículo y la estancia. No se garantiza plaza ni permiso. Solo el equipo tiene acceso a la revisión interna.

## Actualización automática

Al abrir `ParkAgent.command` el servidor de trabajo comprueba si ha actualizado los datos ese día en Barcelona. Mientras esté en marcha, lo comprueba cada 15 minutos. Si falla, espera una hora desde el intento antes de repetir. La consulta puede seguir usando la última versión válida. El servidor de demostración no ejecuta la actualización.

En Coolify hay una tarea diaria a las **04:20 UTC** del servidor, equivalente a las 05:20 de invierno y las 06:20 de verano en Barcelona. Es independiente del Mac. La primera ejecución y las que llevan siete días naturales desde el último ciclo completo incluyen todos los inventarios. Los demás días reutilizan el último inventario semanal y actualizan los registros DUM, las zonas de carga y descarga y las obras.

| Frecuencia | Fuentes o comprobaciones |
|---|---|
| Diaria | B08, B09 y B10, revisión de fechas, cruces urbanos, comparación de los dos perfiles y detección de cambios. |
| Semanal | Además, tramos, horarios, tarifas municipales, barrios, colores, señales, postes, tipologías, mobiliario, reservas y B11. |
| Manual | Cambios del callejero, calendarios, derechos de reutilización y fichas privadas. Revisar mensualmente y ante discrepancias. No hay un rastreador de webs comerciales. |

La actualización se limita al catálogo municipal abierto. Comprueba origen, tamaño, licencia, esquema, claves y trimestres antes de activar. El piloto detiene una caída superior al 10 % o un aumento superior al 25 % en recuentos de referencia. Se detiene también ante un cambio en el CSV de tarifas que requiera revisar los códigos, un cambio de límites municipales, un retroceso del día DUM o una antigüedad de más de siete días en ese registro. Estos umbrales son criterios operativos del piloto.

El proceso genera una versión nueva por separado y prueba ambas clases de vehículo en una base temporal. Conserva archivos por huella y registra las fechas de observación y recuperación por separado. Sin cambios en la misma fecha la ejecución no crea otra generación. Los dos inventarios se incorporan en una única transacción de SQLite. Un fallo previo al compromiso conserva la versión activa. Una carpeta de datos sin referencia en SQLite no se sirve. Recarga una pestaña abierta si aparece el aviso de cambio de versión.

Los cruces de obras abren un [expediente de revisión](adr/0002-revision-continua.md) por tramo con identificador de obra, periodo publicado y ambas fuentes. Un cambio material reabre el expediente. Ninguna intersección, aportación ni acción de archivo aprueba una regla.

## Diagnóstico y recuperación

El panel **Cobertura y datos** muestra el último intento, estado, fase de error, comprobaciones diarias y semanales, versión e intersecciones. Cada base tiene al lado una carpeta con el sufijo `.jobs`. Contiene el último estado, el historial y hasta siete copias íntegras anteriores a activaciones. La carpeta de datos almacena también los cortes históricos. Revisar espacio disponible y antigüedad en operaciones. El actualizador se detiene si al empezar queda menos de 1 GiB libre.

Para repetir una actualización desde la raíz, después de inicializar la base que corresponda, ejecuta uno de estos comandos según el entorno.

```sh
# Mac, base de trabajo
.venv/bin/python -m services.delivery.update --weekly

# Dentro del contenedor privado, base del staging
python -m services.delivery.check
python -m services.delivery.update --db /app/Data/review/staging.sqlite3
python -m services.delivery.check
```

En la tarea de Coolify se ejecutan las tres líneas del contenedor en ese orden, con límite de 30 minutos. No dupliques el proceso si ya está en curso. Ante un fallo, comprueba los datos antes de modificar las referencias. Si hay que recuperar una copia, detén el proceso y la tarea programada, conserva la base actual, valida la copia con `PRAGMA integrity_check` y verifica la disponibilidad de los cortes referenciados. Restaura primero en simulación. Recuperar una copia anterior puede dejar fuera aportaciones posteriores. Las copias del mismo volumen no protegen ante la pérdida del servidor.

## Código y despliegue

1. Los cambios en `main` y las solicitudes de cambio ejecutan las pruebas de [GitHub Actions](../.github/workflows/staging.yml). La comprobación de contenido impide subir archivos de uso privado. El arranque usa el [paquete abierto de Barcelona](../deploy/README.md).
2. Las comprobaciones incluyen Python, JavaScript, Ruff, navegación con Chrome, construcción de Docker y recreación del contenedor. En la copia distribuible solo se admiten las cuatro omisiones identificadas que requieren archivos históricos originales. En el Mac se usa `python -m tests.verify --full`.
3. Solo si se valida la punta actual de `main`, el flujo puede avanzar `staging` sin forzar el historial. No subas directamente a esa rama. La integración GitHub App de Coolify recibe el cambio, construye el Dockerfile del commit y comprueba `/healthz`. El repositorio no necesita credenciales de Coolify.
4. El volumen persistente se monta en `/var/lib/parkagent`. La aplicación se ejecuta con el usuario 10001, escucha en el puerto interno 8080 y mantiene la asignación local `127.0.0.1:8787:8080`. La sustitución puede interrumpir brevemente el acceso. El [despliegue de producción](entrega-web-04.md) utiliza otra aplicación y otro volumen.

Para revertir una versión de código, usa un cambio de reversión en `main` y repite las pruebas. Comprueba primero la compatibilidad con el esquema y los datos activos.

## Acceder al staging

El [buscador de prueba](https://park-stage.mikiguillamon.com/) funciona sin contraseña. El dominio HTTPS usa Cloudflare y permite las mismas consultas de solo lectura y cálculos que la web pública. Los enlaces antiguos con `?vista=publica` siguen funcionando. Se pide a los buscadores que no lo indexen.

En Coolify, solo la aplicación de staging tiene `PARKAGENT_PUBLIC_STAGING=1` junto a `PARKAGENT_ORIGIN=https://park-stage.mikiguillamon.com`. Para volver a exigir credenciales también en el dominio, retira la primera variable y vuelve a desplegar staging.

Para acceder a la revisión, comunidad, operaciones y [versión](http://127.0.0.1:8787/version), abre un túnel desde un equipo con acceso SSH al servidor. Sustituye el destino de ejemplo por el usuario y el host de administración autorizados. Si tienes la copia de Docker local en marcha, detén primero ese servicio para liberar el puerto 8787.

```sh
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8787:127.0.0.1:8787 usuario@servidor
```

Con el túnel abierto, visita [ParkAgent privado](http://127.0.0.1:8787/).

Para el panel interno el usuario es `parkagent`. La clave se genera en el servidor. Se consulta exclusivamente en la terminal privada del contenedor con `cat /var/lib/parkagent/review/staging.key`. No copies la clave a Git, incidencias, chats ni registros. El contenedor local de Docker usa una clave independiente generada mediante `python -m services.delivery.credentials`.

Para probar Docker localmente, desde la raíz usa estos comandos.

```sh
.venv/bin/python -m services.delivery.credentials
docker compose --env-file Data/private/staging.env up --build --wait
.venv/bin/python -m services.delivery.check
docker compose --env-file Data/private/staging.env stop
```

## Conservación de datos privados

El repositorio y las imágenes incluyen solo la base municipal distribuible y casos de prueba ficticios. El perfil del navegador, los avisos, las visitas, las copias y las bases de datos del Mac permanecen separados del servidor. Las observaciones comerciales del equipo local quedan fuera de Git y Docker. La actualización semanal del Mac permite un complemento local de operadores en `Data/private/BCN/operadores.json`. Conserva también las referencias locales de tarifas y observaciones del corte inicial, la carpeta `Data/updates`, los originales, las versiones derivadas y la base de revisión al cambiar de equipo.

Las pruebas móviles se han hecho en ventanas estrechas. Falta validar en iOS y Android físicos el menú de compartir del sistema, el GPS y la transferencia real a las aplicaciones de navegación. El puerto privado del servidor no se expone a la red del teléfono.
