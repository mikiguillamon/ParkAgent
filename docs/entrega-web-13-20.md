# ParkAgent · Qué cambia si te quedas un minuto más

12 de diciembre de 2026 · [Normativa y fuentes](normativa.md) · [Matriz ES/CA](../services/app/normativa.json) · [Inventario y reservas](inventario-15.md) · [Uso y avisos](experiencia-17.md) · [Girona](regional.md#girona-en-las-entregas-13-a-20)

## Prueba rápida en el Mac

Desde la raíz, ejecuta `.venv/bin/python -m tests.simulation --open-data`. Es una base temporal con datos abiertos. Los enlaces fijan el tramo y las horas de Barcelona. Mantienen tu perfil. Para repetir las cifras usa **Visitante, turismo C, sin derecho de residente y 500 m**.

1. Abre [Ali Bei, 42 · lunes 14 a las 22:00](http://127.0.0.1:8773/?vista=publica&tramo=19#llegada=2026-12-14T22:00&salida=2026-12-15T08:00). Si sales el martes 15 a las 08:00, los 600 minutos quedan fuera de la franja. Verás un indicio nocturno, una hipótesis de tasa AREA nula y el permiso pendiente.
2. Pulsa **+1 min**. La regulación se reanuda a las 08:00 y hay que confirmar el tique si permaneces. Se pierde el indicio. Ese minuto carece de importe confirmado. La reapertura en este tramo no demuestra que haya que retirar el coche.
3. Pulsa **−1 min** y cambia el perfil. Al activar **En mi zona de residente**, la aplicación comprueba la hipótesis de residente por separado. [De 10 a 11 h](http://127.0.0.1:8773/?vista=publica&tramo=19#llegada=2026-12-14T10:00&salida=2026-12-14T11:00) se contrasta una cuota diaria de 0,20 € condicionada a matrícula, zona y periodo pendiente de pago. Fuera de la zona se recupera la estimación ordinaria de 3,75 €.
4. Vuelve a Visitante y prueba [19:30–08:30](http://127.0.0.1:8773/?vista=publica&tramo=19#llegada=2026-12-14T19:30&salida=2026-12-15T08:30). La línea temporal separa 30 min por 1,85 €, 720 min fuera y 30 min que aisladamente costarían 1,85 €. La pausa deja pendiente el reinicio del tique. Al alargar hasta las 09:31, la comprobación del límite acumulado aparece a las 09:30.

| Otra consulta | Qué se puede comprobar |
|---|---|
| [Roger de Flor, 79](http://127.0.0.1:8773/?vista=publica&tramo=7#llegada=2026-12-14T07:30&salida=2026-12-14T08:30) | Siguiente hora completa de tarifa ordinaria, de 09 a 10 h por 3,25 €. Al desplazar se mantiene la duración. El minuto 61 supera el límite prudencial de cálculo. |
| [Litoral, 44](http://127.0.0.1:8773/?vista=publica&tramo=4934#llegada=2026-12-13T10:00&salida=2026-12-13T11:00) | El domingo sí hay estimación de 3 €. En [Salvador Espriu en septiembre](http://127.0.0.1:8773/?vista=publica&tramo=17713#llegada=2026-09-06T10:00&salida=2026-09-06T11:00) se suspende la interpretación de otoño. |
| [Comerç, 6](http://127.0.0.1:8773/?vista=publica&tramo=8707#llegada=2026-12-14T10:00&salida=2026-12-14T10:30) | Declara Reparto, vehículo apto, autorización y operación. Se exige validar aun con tasa DUM de 0 €. La salida ordinaria sería a las 10:30 si se confirma el máximo de 30 min. Añade un minuto, quita la operación o cambia a turismo para ver el descarte. |
| [Pg. de Gràcia, 19](http://127.0.0.1:8773/?vista=publica&tramo=8507#llegada=2026-12-14T11:00&salida=2026-12-14T15:00) | El intervalo entre las dos franjas DUM queda sin régimen acreditado. |
| [Pau Claris, 166](http://127.0.0.1:8773/?vista=publica&tramo=8999#llegada=2026-12-12T10:00&salida=2026-12-12T11:00) | Las fuentes discrepan sobre el sábado. B07 aporta contexto al expediente vigente. La misma discrepancia sobrevive al archivo y a la reimportación. |
| [Doctor Marañón](http://127.0.0.1:8773/?vista=publica&tramo=L-111323#llegada=2026-12-14T20:00&salida=2026-12-15T08:00) | B07 declara 23 plazas y 20–8 h. Faltan una regla de uso revisada y la comprobación del horario efectivo. |
| [Reserva de autocar](http://127.0.0.1:8773/?vista=publica&tramo=11507#llegada=2026-12-25T07:59&salida=2026-12-25T08:01) | B02 incluye festivos. El minuto posterior a las 08:00 entra en la reserva publicada. El visitante debe prever retirar el vehículo si se confirma ese uso. |

Para contrastar un permiso acreditado en un **ejemplo ficticio**, ejecuta `.venv/bin/python -m tests.simulation` en otra terminal. En [el primer ejemplo](http://127.0.0.1:8772/?tramo=99999001#llegada=2026-12-14T22:00&salida=2026-12-15T08:00) se puede aparcar gratis hasta las 08:00. El siguiente minuto entra en una reserva de bus y obliga a moverlo. [El segundo](http://127.0.0.1:8772/?tramo=99999002#llegada=2026-12-14T22:00&salida=2026-12-15T08:00) exige tique aunque el importe sea cero. Ambos están excluidos de las mediciones y de la imagen distribuible.

## Qué se ha implementado

- **13 y 14.** Una [edición documental](normativa.md) con 32 fuentes, 74 afirmaciones bilingües y siete discrepancias. La ficha enlaza la evidencia aplicable, con artículo o localizador, fecha de revisión y procedencia. Se separan cobro, reserva, validación, estacionamiento, acceso y ocupación.
- **15.** [Diccionarios, históricos y cruces](inventario-15.md) con identificación independiente de cada observación. En 2.940 cruces DUM hay 162 discrepancias de texto y 15 de indicador, estas últimas dentro de las primeras. Se han contrastado los 28 casos con otra reserva DUM alineada. Se han registrado además 31 dudas de horario o excepción y 123 solapamientos con otro uso. La capa libre conserva 843 líneas localizables de 844. Su etiqueta no da acceso al filtro estricto.
- **16.** [Evaluación de estancia](../services/app/assessment.py), [horarios](../services/app/timing.py) y [motor de reglas revisadas](../services/rules/engine.py). El intervalo incluye la llegada y excluye la salida. Se cuentan hasta 168 h reales, con las transiciones de Europe/Madrid. Un hueco de calendario no consume un máximo conocido. Tras un hueco se admite una referencia separada. Una interrupción carece de efecto de reinicio hasta que lo acredite la norma. Las alternativas conservan perfil y se vuelven a consultar antes de aplicarlas.
- **17.** [Interacción y accesibilidad](experiencia-17.md). Mapa, lista y ficha comparten la explicación del cambio. Hay atajos para esta noche y mañana, controles de uno y quince minutos, comparación de precio y distancia y calendario UTC ligado a la primera acción futura. Los avisos dependen del consentimiento y de la pestaña. Un calendario ya importado requiere otra importación al cambiar la estancia.
- **18.** Contrastes de artículos, periodos, retirada de fuentes, perfiles, festivos, reservas, horario partido, caducidad, sesión, navegación y actualización. Se separan las respuestas públicas de los controles positivos ficticios.
- **19.** [Girona](regional.md#girona-en-las-entregas-13-a-20) tiene cuatro regímenes horarios y calendario propios. De las 30 fichas de superficie catalogadas como gratuitas, 29 quedan en el filtro de inventario y una en revisión por cesión. Se mantienen AMB y Vigo. También se revisan parkings, episodios, accesos, obras, recarga y lectura local de señales sintéticas.
- **20.** Pruebas sobre bases desechables, copia portátil con semilla y Docker aislado. [Comprobaciones de entrega](../services/delivery/check.py) por escenario y origen. Las [instrucciones de despliegue y reversión](entrega-web-04.md) se aplican solo al autorizar la publicación.

### Cómo interpretar la API

`/api/compare` conserva el resumen. `/api/option` añade franjas y evidencias. La ficha de calle de `/api/stay` devuelve la misma interpretación en `plan` junto a la decisión independiente del motor revisado. `cents` recoge el total orientativo cuando se cubre toda la estancia. `known_cents` es un subtotal. `reference_cents` permite explicar una franja aislada. `fee_cents` representa un supuesto fiscal con condiciones expresas. Solo un uso compatible con regla revisada, cero confirmado en cada minuto y ausencia de actuación o duda permiten `free_verified`. Los controles de [ADR 0001](adr/0001-fase-0.md) se mantienen.

`first_action` y `deadline` conservan la hora y si la instrucción es condicional. `horizon` describe el siguiente límite documentado, con búsqueda acotada a siete días y al plazo de mantenimiento. El final del cálculo solo exige comprobar. `next_window` ofrece una franja ordinaria calculable con la misma duración. En simulación, `first_window` encuentra la primera estancia completa compatible o condicionada, con coste conocido y respetando prohibiciones y máximos. La disponibilidad de plazas de Barcelona sigue siendo desconocida.

## Antes y después

Se reprodujo la medición inicial sin diferencias antes de editar el código. Mismos cortes de calle `b033d6f48549` y de parkings `P-bcbae42ea8ea` en los dos extremos. Referencia anterior de código `6e822c4`. Los 210 tramos de Ali Bei y los 10.469 de la ciudad cuentan una vez por consulta. B07 y parkings quedan fuera de estos denominadores. Las flechas muestran el valor anterior y el actual. Una cifra sola indica que se mantiene.

| Diciembre de 2026 · Visitante C | Fuera a 500 m | Indicios a 500 m | Totales positivos a 500 m | Fuera BCN | Indicios BCN | Totales positivos BCN |
|---|---:|---:|---:|---:|---:|---:|
| 12 · 10:00–11:00 | 133 | 0 | 37 | 7.947 → 7.854 | 0 | 422 → 417 |
| 13 · 10:00–11:00 | 196 → 195 | 108 | 0 | 9.368 → 9.237 | 5.851 → 5.807 | 25 |
| 14 · 10:00–11:00 | 0 | 0 | 141 | 4 | 0 | 6.867 → 6.809 |
| 14 · 10:00–11:01 | 0 | 0 | 89 | 4 | 0 | 6.455 → 6.400 |
| 14 · 10:00–12:00 | 0 | 0 | 89 | 4 | 0 | 6.455 → 6.400 |
| 14 · 10:00–12:01 | 0 | 0 | 0 | 4 | 0 | 0 |
| 14 · 11:00–14:00 | 0 | 0 | 0 | 37 | 0 | 0 |
| 14 · 19:30–20:30 | 2 | 0 | 0 | 179 → 175 | 0 | 0 |
| 14 · 20:00–22:00 | 196 → 201 | 0 | 0 | 9.222 → 9.260 | 0 | 0 |
| 14 · 22:00–día 15 · 08:00 | 196 → 201 | 108 | 0 | 9.330 → 9.367 | 5.851 → 5.807 | 0 |
| 14 · 22:00–día 15 · 08:01 | 33 | 0 | 0 | 947 → 930 | 0 | 0 |
| 14 · 19:30–día 15 · 08:30 | 0 | 0 | 0 | 71 → 67 | 0 | 0 |

La noche de Ali Bei incorpora tres exclusivas de horario parcial y tres reservas de bus. Se retira una DUM de la interpretación horaria por una posible reserva de motos. A las 08:00 quedan **201 fuera** del horario observado, cinco dentro y cuatro sin resolver. Los 201 se reparten entre 108 verdes mixtos, 33 azules, 54 DUM, tres exclusivas y tres de bus. A las 08:01 quedan **33 fuera, 168 mixtos, cinco dentro y cuatro sin resolver**. De los testigos originales solo cambia un motivo de falta de precio, el 8999 pasa de reserva genérica a discrepancia explícita. El expediente `BCN:8999:dum_text` mantiene su identidad.

En Barcelona se retiran 58 estimaciones de una hora, 55 de dos horas y 44 indicios nocturnos ante los nuevos contrastes B07. Hay 859 importes de azul y 5.950 de verde para la hora del lunes. Para dos horas son 547 y 5.853. De los 3.660 sin total a una hora, 3.268 quedan en el grupo de reservas, 373 en discrepancia, 14 en duda estacional, tres con cobertura parcial y dos con horario ilegible. Hay 2.897 descartes y 784 conflictos en las dimensiones de uso y evidencia. Los motivos y dimensiones se solapan. Una hora más allá del horizonte de tarifa no se convierte en una prohibición.

### Cobertura de destinos

La muestra toma un punto interior de cada uno de los 73 polígonos municipales de barrio, incluso donde falta B01. Se usa distancia mínima en el plano local hasta cada línea del mapa. Cada celda cuenta destinos con al menos un resultado del tipo indicado. Los porcentajes describen la distribución de los datos. Los barrios tienen el mismo peso independientemente de población, superficie y demanda. Se conserva cada coordenada en la salida del [medidor](../tests/coverage20.py).

| Tipo de resultado · 73 destinos | 250 m | 500 m | 1.000 m |
|---|---:|---:|---:|
| Precio ordinario sábado 10–11 | 12 (16,4 %) | 25 (34,2 %) | 52 (71,2 %) |
| Precio ordinario domingo 10–11 | 1 (1,4 %) | 2 (2,7 %) | 12 (16,4 %) |
| Precio ordinario lunes 10–11 | 55 (75,3 %) | 64 (87,7 %) | 69 (94,5 %) |
| Precio ordinario lunes 10–12 | 53 (72,6 %) | 62 (84,9 %) | 69 (94,5 %) |
| Indicio lunes 22–08 | 54 (74,0 %) | 60 (82,2 %) | 69 (94,5 %) |
| Indicio lunes 22–08:01 | 0 (0,0 %) | 0 (0,0 %) | 0 (0,0 %) |
| Tasa DUM condicional, reparto 10–10:30 | 59 (80,8 %) | 66 (90,4 %) | 70 (95,9 %) |
| Gratuidad acreditada en calle, todas las consultas | 0 (0,0 %) | 0 (0,0 %) | 0 (0,0 %) |

### Ceros y errores críticos

El medidor amplía las 12 consultas iniciales a **22 combinaciones** de fecha, duración y perfil. Las 230.318 respuestas son 22 evaluaciones de cada uno de los 10.469 ID. Incluyen 34.553 estimaciones positivas y **cero totales de calle de 0 €, cero permisos positivos y cero resultados en el filtro estricto**. Se validó cada uno de los 36.199 supuestos de cuota nula, contando repeticiones entre consultas. Se exige ausencia de conflicto, obra y descarte, además de uno de los dos fundamentos admitidos en la muestra.

- **Fuera de regulación.** En la noche completa hay 6.666 hipótesis de tasa ordinaria nula. Son 859 azules y 5.807 verdes. A las 08:01 quedan las 859 azules. Solo la verde tiene el indicio específico de la guía de AREA. Una calle sin inventario queda fuera de cobertura.
- **Reparto.** A las 10:00–10:30 hay 2.452 de 3.005 DUM, 54 de las 57 locales, con hipótesis de tasa nula condicionada a validación. Al quitar la autorización o la operación quedan cero. Para una hora con distintivo C también quedan cero. El supuesto de ampliación con distintivo 0 se prueba por separado en el tramo 8707.
- **Residente.** Para la hora del lunes hay 6.233 hipótesis de cuota diaria condicionada, 116 en el radio. Se omiten los periodos demasiado cortos y los casos con datos contradictorios. El usuario declara un supuesto por tramo. No se asigna automáticamente su zona a toda Barcelona.

La revisión independiente identificó cinco verdes de Salvador Espriu donde podía aplicarse el patrón de octubre en septiembre, cruces con reservas, el tratamiento de una estancia de residente de dos minutos, un límite tras un festivo y una pausa partida. Quedaron corregidos con [pruebas de regresión](../tests/test_stays.py). Se revisaron, entre otros, B01/967 con taxi, 13475 con PMR, 11027 con DUM, 8935 con taxi y 5444 y 3780 con posibles reservas de sábado. Las fichas conservan los motivos y referencias que hacen falta para resolverlos. En los casos verificados quedan cero falsos permisos y cero falsos gratuitos conocidos. **La precisión física sigue sin medir.** Ningún resultado acredita plaza vacía. La proporción de gratuidades reales omitidas es desconocida.

## Parkings, acceso y cambios temporales

El [extracto municipal de parkings](auditoria/parkings/2026-12-12/b11.json) mantiene 478 recintos, 70 con indicio de rotación. Hay altura en 66, de ellos 59 con indicios de rotación. Son medidas independientes de las [59 referencias económicas individuales](entrega-web-05.md#referencias-para-preparar-un-presupuesto) de una hora, 33 máximos potenciales y 26 importes por minuto. En el radio hay dos referencias individuales de 15. La copia abierta sigue con cero totales de parking y sin puertas verificadas de operador. El recorrido a pie se estima sobre ejes municipales. Faltan accesos peatonales, pasos, barreras y correspondencia con el recinto.

Se contrastaron el [catálogo de aparcamientos bajo superficie](https://opendata-ajuntament.barcelona.cat/data/dataset/aparcaments-sota-superficie), [SMOU](https://www.smou.cat/parquing), el [presupuesto de BSM](https://transparencia.bsmsa.cat/sites/transparencia/files/Media/Files/2025-08/PRESSUPOST_0.pdf#page=22) y la [carta de servicios](https://transparencia.bsmsa.cat/sites/transparencia/files/Media/Files/2025-05/BSM%2020250425%20-%20CaSAB%20-%20Carta%20de%20serveis%202023%20cat.pdf#page=10). El acceso que requiere credenciales, las previsiones económicas y la información general del servicio no aportaron una serie reutilizable de precio efectivo y ocupación por ID, producto, fecha y hora. No se copiaron fichas privadas. Retomar al publicarse un recurso con licencia, marca temporal, caducidad, tarifa por vehículo y correspondencia de puertas.

La ficha contrasta los instantes de llegada y salida con la [ZBE](https://www.zbe.barcelona/es/zones-baixes-emissions/vehicles-afectats.html). Mantiene sin confirmar la ruta, las excepciones y la activación del episodio. Los polígonos B10, el [portal de obras](https://ajuntament.barcelona.cat/obres/ca) y los [avisos de eventos](normativa.md#sábado-festivo-temporada-y-noches) sirven para investigar afecciones. Faltan tramos, aceras, fechas efectivas y cancelaciones para aplicar automáticamente las restricciones. Los [estados de recarga](inventario-15.md#reservas-vados-y-recarga) tampoco miden la ocupación de plazas de aparcamiento. Se mantienen los [datos pendientes y los motivos para revisarlos](datos-pendientes.md).

## Verificación y repetición

Desde la raíz, en una instalación preparada, con Python 3.14. En una copia sin históricos instala la [semilla](../deploy/README.md) y ejecuta `tests.verify` sin `--full`. Todas las pruebas de escritura usan bases temporales.

```sh
.venv/bin/python -m tests.verify --full
node --test tests/*.test.mjs
.venv/bin/ruff check services tests
.venv/bin/ruff format --check services tests
git diff --check
git status -sb
mkdir -p output
.venv/bin/python -m tests.coverage20 > output/coverage-20.json
```

- **Mac con originales.** 160 pruebas Python, sin omisiones, 16 pruebas Node y 73 archivos validados por Ruff. El medidor ampliado coincide con los resultados de las 12 consultas repetidas en ambos ámbitos. Genera contadores por barrio, familia, perfil y hora, motivos de ausencia de precio, condiciones y distancias.
- **Copia portátil.** Semilla de nueve archivos. 156 pruebas Python ejecutadas y cuatro omisiones previstas por falta de históricos. La batería verifica rechazo de cortes dañados, conservación de la pareja de versiones válida, recuperación, identidades, desapariciones, reapariciones, caducidad e invalidación de caché.
- **Chrome local.** Pasaron los seis recorridos de [CI](../.github/workflows/staging.yml) en orden, sobre 8773 y 8772. Un primer intento agotó la espera y se corrigió una incompatibilidad del fichero de prueba con la CLI. Se repitió la serie completa en perfiles limpios. En la última ejecución transcurrieron 144 ms al añadir un minuto, 26 ms al filtrar y 182 ms al buscar, con el mapa estable. Son observaciones de este Mac. Se guardaron 32 capturas en `output/playwright/v20/`. Se probaron teclado y anchos móviles, estado sin conexión, cambio de idioma, avisos y calendario local. Faltan medición con lector de pantalla físico, GPS real y entrega de notificaciones externas.
- **Docker.** Se construyó la imagen con el contexto permitido. Se comprobó el usuario 10001, la ausencia de pruebas, credenciales y complementos locales, salud, PWA, orígenes, rutas privadas, ficha de estancia, casos de tarifa, hipótesis fiscales, reserva superpuesta y Girona. Se arrancó dos veces en producción y dos en staging con vista pública, con un volumen anónimo diferente por entorno y sin red exterior. La cobertura de otra copia limpia reproduce 141 y 89 estimaciones locales y 6.809 y 6.400 en la ciudad. Estos controles se hacen íntegramente en local. El estado de la publicación se comprueba por separado en [GitHub Actions](https://github.com/mikiguillamon/ParkAgent/actions).

```sh
docker build -t parkagent:local20 .
docker run --rm --network none --mount type=volume,destination=/var/lib/parkagent \
  -e PARKAGENT_MODE=production -e PARKAGENT_ORIGIN=https://park.example.invalid \
  parkagent:local20 python -m services.delivery.coverage
```

**Mantenimiento.** La revisión de la edición `2026-12-12.2` debe completarse antes del 1 de enero de 2027. Ese plazo interno también afecta al cálculo de Girona. Cuando se incumple o falla la huella de la matriz, se retiran los resultados dependientes. El flujo local compara ediciones y registra desacuerdos. La búsqueda de nuevas publicaciones oficiales requiere revisión documental. El archivo, una observación privada o una coincidencia espacial no aprueban reglas. La publicación a `main` activa staging después de las comprobaciones. Producción requiere autorización explícita y la misma revisión validada.
