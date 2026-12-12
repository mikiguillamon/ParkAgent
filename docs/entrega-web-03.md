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

El [actualizador de ParkAgent](../services/delivery/update.py) se ejecuta en Python. Funciona sin cuenta de IA, navegador abierto ni conexión con el Mac del equipo. En el servidor, Coolify lanza el comando con comprobaciones antes y después. El servidor también comprueba por sí mismo los turnos pendientes cada 15 minutos. Deja 15 minutos de margen al programador externo y recupera el último turno si falta. Un bloqueo de archivo y una segunda comprobación evitan solapamientos.

| Entorno | Primer turno | Segundo turno | Base |
|---|---|---|---|
| Staging | 04:20 UTC | 16:20 UTC | `staging.sqlite3` |
| Producción | 04:50 UTC | 16:50 UTC | `production.sqlite3` |
| Mac con `ParkAgent.command` | 00:00 en Barcelona | 12:00 en Barcelona | `barcelona.sqlite3` |

En el Mac la comprobación se hace al abrir y cada 15 minutos mientras el servidor sigue en marcha. Si estuvo apagado, recupera el último turno. El plazo de reintento es de una hora desde el comienzo de un intento fallido. El simulador queda fuera del calendario. La opción `--if-due` del comando local respeta los turnos y devuelve `skipped` cuando ya se ha actualizado.

| Frecuencia | Fuentes o comprobaciones |
|---|---|
| Cada turno | CSV actuales de tramos B01, horarios B02 y tarifas B03, registro DUM B08, zonas B09, obras B10, [festivos municipales](https://ajuntament.barcelona.cat/calendarifestius/ca/index.html) y PDF de la ordenanza 3.12 enlazado desde [Hacienda](https://ajuntament.barcelona.cat/hisenda/ca/normativa). |
| Inicial y cada siete días naturales | Histórico trimestral, barrios, colores, señales, postes, tipologías, mobiliario, reservas y parkings B11. También se comprueban los [inventarios de Girona, Vigo y AMB](regional.md#renovar-y-revisar) en bases de revisión independientes. |
| A petición | Ocupación de Vigo con lecturas de menos de seis minutos y límite de una descarga cada tres minutos por proceso. |
| Revisión del equipo | Nuevas reglas, vigencia de ordenanzas, excepciones, licencias, cambios del callejero y fichas privadas. El aviso de mantenimiento se abre 14 días antes de la fecha de revisión. |

### Qué activa el software

Los CSV se comparan por identificador y conservan todas las geometrías de cada tramo. Si aparece un ZIP distinto, se mantiene como referencia el último trío revisado. Un trimestre a medio publicar queda visible en Operaciones. Los cambios de horario o tarifa suspenden el cálculo en los tramos que comparten ese código. El cambio de capacidad o de color por sí solo conserva el cálculo. Los conflictos entre calendarios afectan a las fechas implicadas. Si cambia el PDF de Hacienda se guarda la nueva huella y se abre un expediente. Ni la descarga ni la coincidencia del PDF prolongan la vigencia de una regla.

Cada corte recalcula los cruces con las señales, reservas y obras a partir de sus originales. Se comprueba la huella de `checks.json` y la de la capa de vía pública al cargar el mapa y la revisión. Para la etiqueta de tarifa ordinaria o de gratuidad por horario, los controles frecuentes admiten 36 horas y los semanales 192 horas. Son márgenes operativos. Una descarga reciente solo indica cuándo se contrastó el archivo. Revisa siempre las señales y tarifas.

Las distribuciones de Open Data BCN se reutilizan con atribución a Ajuntament de Barcelona y B:SM bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). El [calendario](https://ajuntament.barcelona.cat/calendarifestius/files/calendarifestius_ca.ics) se usa según el [aviso municipal](https://www.barcelona.cat/ca/avis-legal). Para la ordenanza se consulta el [texto normativo](https://www.boe.es/buscar/act.php?id=BOE-A-1996-8930#a13). ParkAgent comprueba el origen de los archivos, tamaño, licencia, esquema, claves y trimestres antes de activar. Una caída superior al 10 % o un aumento superior al 25 % de la cobertura de referencia, un cambio de límites municipales o un día DUM anterior al activo, futuro o de más de siete días detienen la activación.

Si la descarga B11 falla por transporte, se conserva su inventario anterior y se reintenta en el siguiente turno. Un fallo regional queda aislado y se reintenta en el próximo ciclo. Si no se puede contrastar la ordenanza, se retiran los indicadores de tarifa confirmada y gratuidad por horario. Los incidentes y los plazos del equipo se consultan en los paneles internos.

El proceso genera una versión nueva por separado y prueba ambas clases de vehículo en una base temporal. Conserva archivos por huella y registra las fechas de observación y recuperación por separado. Sin cambios en la misma fecha la ejecución no crea otra generación. Los dos inventarios se incorporan en una única transacción de SQLite. Un fallo previo al compromiso conserva la versión activa. Una carpeta de datos sin referencia en SQLite no se sirve. Recarga una pestaña abierta si aparece el aviso de cambio de versión.

Los cruces de obras abren un [expediente de revisión](adr/0002-revision-continua.md) por tramo con identificador de obra, periodo publicado y ambas fuentes. Un cambio material reabre el expediente. Ninguna intersección, aportación ni acción de archivo aprueba una regla.

## Diagnóstico y recuperación

El panel **Cobertura y datos** muestra el último intento, estado, fase de error, comprobaciones por turno y semanales, versión e intersecciones. Cada base tiene al lado una carpeta con el sufijo `.jobs`. Contiene el último estado, el historial y hasta siete copias íntegras anteriores a activaciones. La carpeta de datos almacena también los cortes históricos. Revisar espacio disponible y antigüedad en operaciones. El actualizador se detiene si al empezar queda menos de 1 GiB libre.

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
