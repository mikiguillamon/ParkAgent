# ParkAgent

Asistente de aparcamiento para visitantes y profesionales de reparto. Compara calle y parkings de acceso público en Barcelona. Funciona en castellano y catalán, sin cuenta.

## Buscar y comparar

Escribe el destino y toca la hora para ajustar la estancia. En el mapa puedes elegir **Parking**, **Calle** o **Gratis según horario**. Abre **Filtros** para cambiar el radio o elegir una zona. En móvil, amplía la lista o la ficha con la flecha.

La **P** identifica un parking. El símbolo **≈** indica un importe aproximado para toda la estancia. Las estimaciones de parking indican si proceden de una ficha o de un máximo publicado. El **rango BCN** es una referencia general de la ciudad y se muestra por separado. Estas referencias se calculan para turismos hasta cuatro horas en un mismo día y se excluyen del ahorro y del filtro **Con total calculado**.

## Fuentes y actualización automática

[Cómo se renuevan los datos](docs/entrega-web-03.md#actualización-automática) · [Estado local de las descargas](http://127.0.0.1:8767/operaciones) · [Revisión continua](docs/adr/0002-revision-continua.md)

ParkAgent contrasta dos veces al día los tramos, horarios y tarifas de AREA con el último trimestre revisado, el calendario y el documento de Hacienda. En una estancia ordinaria cubierta muestra directamente el importe. Cuando hay información parcial señala qué falta por comprobar. Revisa siempre las señales y las tarifas. El importe calculado no garantiza permiso ni plaza.

## Gratis según horario en Barcelona

Prueba [la verde de Ali Bei, 42](https://park.mikiguillamon.com/?tramo=19#llegada=2026-12-14T20:00&salida=2026-12-15T08:00) y [la azul de Ali Bei, 32](https://park.mikiguillamon.com/?tramo=3687#llegada=2026-12-14T20:00&salida=2026-12-15T09:00). El buscador indica hasta cuándo queda a cero la tasa ordinaria de AREA y propone alternativas si te quedas más. Comprueba en la señal las reservas y condiciones de esa plaza. [Fuentes y mediciones](docs/horarios.md) · [Contraste de señales](docs/contraste-azul.md).

## Entregas 13 a 20 · Decidir para toda la estancia

[Guía local y cobertura](docs/entrega-web-13-20.md) · [Normativa](docs/normativa.md) · [Inventario y reservas](docs/inventario-15.md) · [Mapa, comparación y avisos](docs/experiencia-17.md) · [Girona](docs/regional.md#girona-en-las-entregas-13-a-20)

Ejecuta `.venv/bin/python -m tests.simulation --open-data` y abre [Ali Bei a las 22 h](http://127.0.0.1:8773/?vista=publica&tramo=19#llegada=2026-12-14T22:00&salida=2026-12-15T08:00). Con Visitante C, pulsa **+1 min**. Al permanecer después de las 08:00 la verde deja de cubrir toda la estancia sin cobro y aparece la comprobación de tique. La ficha separa el horario publicado, el permiso, la tasa condicionada, el importe calculado y la primera acción. La gratuidad acreditada y las retiradas confirmadas se demuestran en simulación.

## Entregas 06 a 12 · Elegir, aparcar y volver

En [ParkAgent](https://park.mikiguillamon.com/) elige destino, llegada y salida. Compara el coste orientativo con el tiempo aproximado a pie, prueba media hora más o busca otras opciones sin cambiar de destino. La ficha muestra los cambios de horario y el límite del cálculo. Al guardar el aparcamiento puedes descargar los avisos para el calendario.

- [Guía, ejemplos y pruebas](docs/entrega-web-06-12.md) · [Horarios y gratuidad AREA](docs/horarios.md). Comprueba siempre la señal. Un indicio de gratuidad no acredita el permiso ni la disponibilidad.
- [Municipios](https://park.mikiguillamon.com/municipios) · [Datos regionales](docs/regional.md). Consulta los puntos de intercambio de AMB, el inventario de Girona y la última ocupación publicada de parkings en Vigo.
- [Comprobar señales en el Mac](docs/senales.md). El lector local propone franjas para revisar. Las observaciones por acera quedan en la bandeja interna.

## Quinta entrega · Barcelona

La [guía de tarifas y cobertura](docs/entrega-web-05.md) describe la versión de [staging sin contraseña](https://park-stage.mikiguillamon.com/). Prueba **Ali Bei, 42**, el 14/12/2026 de 10:00 a 11:00, Visitante C y 500 m. La copia distribuible calcula 141 totales de calle para una hora y 89 para dos. Abre «Cómo se ha calculado» para ver el distintivo, el redondeo y las fuentes. Se presupone una estancia ordinaria sin episodio de contaminación. Comprueba señal y parquímetro. El precio no acredita permiso ni disponibilidad.

**Presupuesto de parking.** Para la misma hora, 59 de los 478 recintos tienen [referencias individuales](docs/entrega-web-05.md#referencias-para-preparar-un-presupuesto). Consulta el máximo publicado que podría corresponder o el importe de una ficha municipal. La horquilla de ciudad usa datos de 2024. Las referencias quedan fuera de la ordenación por precio. La calculadora permite usar la tarifa del cartel.

**Datos de la copia pública.** El inventario municipal se distribuye con atribución. La calle usa la ordenanza fiscal 3.12 y el calendario municipal. Los ficheros opcionales de tarifas y accesos de operadores permanecen en el Mac, excluidos de Git y de Docker. Los ejemplos y cifras de la segunda entrega corresponden al equipo local.

## Producción y pruebas

[ParkAgent en Barcelona](https://park.mikiguillamon.com/) · [Probar y publicar una versión](docs/entrega-web-04.md) · [Publicación manual](.github/workflows/production.yml)

Cada cambio validado de `main` pasa a `staging`. La publicación requiere seleccionar la revisión probada. El dominio ofrece el buscador y la calculadora. Comunidad, simulación y revisión se mantienen en los entornos internos.

## Tercera entrega · Actualizaciones y acceso interno

[Guía de operación, acceso y recuperación](docs/entrega-web-03.md) · [Estado de las fuentes en el Mac](http://127.0.0.1:8767/operaciones) · [Pruebas y despliegue](.github/workflows/staging.yml)

El doble clic en `ParkAgent.command` activa dos comprobaciones diarias mientras la web está en marcha. El servidor de cada entorno mantiene su propio calendario y volumen. Puede renovar los datos aunque el Mac esté apagado.

## Arranque desde una copia limpia

Con Python 3.14 y uv instalados, desde la raíz del proyecto ejecuta lo siguiente.

```sh
uv sync --locked
.venv/bin/python -m services.delivery.seed
.venv/bin/python -m services.review demo
```

Abre la [simulación local](http://127.0.0.1:8765/). El [paquete de Barcelona](deploy/README.md) permite arrancar sin descargar los originales históricos. Para verificar una instalación limpia, ejecuta `.venv/bin/python -m tests.verify` y `node --test tests/locations.test.mjs`. En el Mac con los originales usa `.venv/bin/python -m tests.verify --full` para exigir todas las comprobaciones.

## Abrir la web

En este Mac, con los datos preparados, abre [ParkAgent.command](ParkAgent.command) con doble clic. Se inicia el servidor local y se abre el navegador. Si el servicio está en marcha, ve directamente al [mapa y buscador](http://127.0.0.1:8767/). Para arrancar desde la terminal sin abrir el navegador, usa el siguiente comando en la raíz.

```sh
.venv/bin/python -m services.review serve --port 8767 --refresh
```

## Segunda entrega web · 12 de diciembre de 2026

1. Busca una dirección o barrio, pega una ubicación compartida o marca el destino en el mapa. El GPS es opcional. Para probar, deja **Ali Bei, 42**, elige el 14/12/2026 de 10:00 a 11:00 y el perfil Visitante con distintivo C.
2. Compara el importe de la estancia y la distancia en línea recta. Abre [Estació Barcelona Nord](http://127.0.0.1:8767/?tramo=P-93308083222) para ver las dos entradas. En la ficha puedes cambiar la salida o calcular con la tarifa del cartel.
3. Elige Waze, Google Maps o Mapas de Apple. Vuelve a Explorar para cambiar de opción. Solo **He aparcado aquí** guarda el aparcamiento y permite ir a pie al destino y volver al coche.

El mapa incluye 10.469 tramos en 67 barrios y 478 parkings en 50 barrios. Hay indicios de rotación en 74 parkings y precios de turismo observados en 34. Los importes son orientativos. **No se confirma el permiso en calle, la vigencia de la tarifa ni la disponibilidad de plaza.** El simulador sigue usando ejemplos ficticios.

[Guía, fuentes y pruebas de la segunda entrega](docs/entrega-web-02.md) · [Comunidad](http://127.0.0.1:8767/comunidad) · [Bandeja de revisión](http://127.0.0.1:8767/revision) · [Cobertura e importaciones](http://127.0.0.1:8767/operaciones) · [Primera entrega](docs/entrega-web.md)

## Evidencia y revisión

El [sistema de revisión continua](docs/adr/0002-revision-continua.md) enlaza la [auditoría inicial](docs/auditoria/README.md) y el [contraste de vía pública](docs/auditoria/via-publica.md) con la bandeja interna y la participación ciudadana local.

- [Comparador de Barcelona](Data/derived/BCN/b033d6f48549/via/2026-12-12-631c845eb1c3/discrepancias.html) · Busca `8999` para ver qué fuentes difieren sobre el sábado, cuál tiene la referencia más reciente y qué fecha se conoce. [Descargar el CSV local](Data/derived/BCN/b033d6f48549/discrepancias.csv).
- [Mapa interno sin conexión](Data/derived/BCN/b033d6f48549/via/2026-12-12-631c845eb1c3/mapa.html) · Selecciona «Tres horarios para contrastar» en la Dreta de l’Eixample o «Intersección con obras» en Sant Gervasi - Galvany. «Ver entorno» muestra el detalle. «Fuentes y fechas» enlaza a las fichas públicas.
- [Datos pendientes](docs/datos-pendientes.md) · Alternativas abiertas y mejoras que justificarían valorar futuras solicitudes. En esta fase trabajamos sin contactar con terceros.
- [Hoja de visitas](Data/field/visitas-b033d6f48549.csv) · Copia de trabajo independiente de la regeneración. Abrir como UTF-8 y conservar la columna `caso` como texto.
- [Decisión técnica y límites del motor](docs/adr/0001-fase-0.md) · Contrato, hipótesis y próximos pasos.
- [Plan maestro](Data/Pre/plan_maestro_aparcamiento_urbano.md) y [catálogo inicial](Data/Pre/catalogo_fuentes_aparcamiento.json) · Originales sin modificar.

## Probar la revisión continua

Con los datos locales ya preparados, ejecuta desde la raíz y deja el proceso abierto mientras uses la aplicación.

```sh
.venv/bin/python -m services.review demo
```

1. Abre el [expediente 8999 de Pau Claris](http://127.0.0.1:8765/revision#BCN%3A8999%3Adum_text). Compara las fechas y los dos textos de horario.
2. Prueba [Comunidad](http://127.0.0.1:8765/comunidad?tramo=8999). Elige el tramo y simula lo que indica la señal para el sábado. También puedes registrar un cambio en otra calle, consultar «Mis avisos» y retirar la aportación.
3. Vuelve al panel y pulsa «Actualizar». Comprueba la respuesta y el historial. Para revisar ya el caso, pulsa «Retirar pregunta y revisar». Elige un motivo para archivar o déjalo pendiente.

La demostración usa `Data/review/simulacion.sqlite3`. Inicia una sola pregunta en el primer arranque y conserva lo que hagas entre sesiones. Para repetirla tras responder, retira primero tu aportación y habilita la pregunta de nuevo desde el expediente. Detén el proceso con Control+C.

El registro de trabajo está separado, en `Data/review/barcelona.sqlite3`. La interfaz sirve únicamente en este ordenador. No se envían mensajes ni se activa ninguna regla al archivar.

```sh
.venv/bin/python -m services.review summary
.venv/bin/python -m services.review serve --port 8767
```

Para comprobar solo la interfaz de participación se admite `--community-only`. La API del prototipo se limita al equipo local. El [diseño de revisión](docs/adr/0002-revision-continua.md) distingue las funciones operativas y las pendientes antes de una beta.

## Reproducir la auditoría

Desde la raíz, con Python 3.12 o posterior, `uv`, `curl` y la base de zonas horarias del sistema. Probado con Python 3.14 en macOS.

```sh
uv sync --locked --cache-dir .uv-cache
source .venv/bin/activate
python -m services.ingestion.fetch --restore
python -m services.ingestion.audit --field --reviews
python -m services.ingestion.street_sources --restore
python -m services.ingestion.street
python -m services.app.streets --restore
python -m services.ingestion.parking
python -m unittest discover -v
ruff check services tests
ruff format --check services tests
node --test tests/locations.test.mjs
```

Las restauraciones descargan solo lo que falte del [manifiesto base](docs/auditoria/fuentes.json), el [inventario de vía pública](docs/auditoria/via-publica.json) y el [callejero](docs/auditoria/callejero.json). Si cambian los bytes, se detienen. La auditoría usa el [contraste DUM fechado](docs/auditoria/dum.json). Las pruebas de integración se omiten si faltan sus originales. Para recalcular el contraste histórico desde los originales diarios de B08 y B09 guardados en este equipo, ejecutar `python -m services.ingestion.dum --verify`. Una descarga posterior de la misma URL podría corresponder a otro día.

El primer paso de auditoría genera el mapa y el comparador base, el CSV y el JSON de incidencias. El cruce de vía pública genera una segunda versión del mapa y del comparador en `via/<fecha>-<hash>`, con la evidencia espacial adicional. Los HTML funcionan sin servidor ni conexión. Solo se necesita internet para seguir los enlaces a las fichas oficiales.

Las carpetas de datos locales están excluidas de Git. Conservar una copia de `Data/raw`, `Data/field` y `Data/review` antes de cambiar de equipo, con la aplicación detenida. `Data/derived/BCN/<versión>` se regenera. El archivo `tramos.geojson` admite inspección en QGIS. `--field` conserva la hoja existente en `Data/field`. El [extracto B11 y su manifiesto](docs/auditoria/parkings/2026-12-12/) se leen sin descargar nada. Para verificar también los bytes originales de B11, conserva el archivo local y añade `--extract`. Las pruebas de enlaces usan Node.js, probado con la versión 24.

## Probar el motor

Los ejemplos usan fechas de 2026 con el desfase local de Barcelona. Las tarifas, los permisos y el calendario son ficticios.

```sh
python -m services.rules.demo --demo dum --perfil visitante --llegada 2026-12-14T21:00+01:00 --salida 2026-12-15T09:00+01:00
python -m services.rules.demo --demo dum --perfil reparto --llegada 2026-12-15T08:00+01:00 --salida 2026-12-15T08:30+01:00
python -m services.rules.demo --demo pago --perfil visitante --llegada 2026-12-14T13:30+01:00 --salida 2026-12-14T16:30+01:00
python -m services.rules.demo --tramo 9884 --perfil reparto --llegada 2026-12-12T10:00+01:00 --salida 2026-12-12T10:20+01:00
```

| Consulta | Resultado esperado |
|---|---|
| Visitante de noche en el ejemplo DUM | `prohibited` desde las 08:00 |
| Reparto autorizado durante 30 minutos | `conditional` con validación pendiente |
| Pago con pausa expresamente gratuita | Tres intervalos y 240 céntimos en total |
| ID municipal 9884 | `unknown`, incidencia de horario y coste nulo |

## Investigar un corte nuevo

Los comandos de descarga devuelven las rutas de los manifiestos. Los resultados nuevos permanecen separados del corte de referencia.

```sh
BASE=$(python -m services.ingestion.fetch) &&
  CONTRASTE=$(python -m services.ingestion.dum --manifest "$BASE") &&
  python -m services.ingestion.audit --manifest "$BASE" --contrast "$CONTRASTE"
```

Tras comprobar el corte, incorpora su directorio completo mediante `python -m services.review sync --base Data/derived/BCN/<versión>`, sustituyendo `<versión>` por el identificador de 12 caracteres. También puedes añadir `--reviews` al comando de auditoría para incorporar los resultados al terminar. Las consultas de tramos reales usan la última versión incorporada. La ingesta se ejecuta bajo demanda.

El [importador](services/ingestion/fetch.py) exige recursos del mismo trimestre y valida origen, MIME, tamaño y SHA-256. El [lector](services/ingestion/tables.py) comprueba el contenido del ZIP y el esquema antes de procesarlo. Si cambia un campo o falta un trimestre, revisar el histórico, los periodos sin pareja y el adaptador antes de sustituir las referencias en `docs/auditoria`. La actualización de la referencia requiere volver a evaluar los casos de prueba y la muestra de campo.

Para analizar una descarga de vía pública de otro día contra la base AREA de referencia, indica la fecha local del análisis. La fecha filtra los registros del archivo disponible. No reconstruye el estado histórico de la calle.

```sh
VIA=$(python -m services.ingestion.street_sources) &&
  python -m services.ingestion.street --manifest "$VIA" --date "$(TZ=Europe/Madrid date +%F)"
```
