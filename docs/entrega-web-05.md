# Barcelona · Coste de la estancia

12 de diciembre de 2026 · [Acceso a staging](entrega-web-03.md#acceder-al-staging) · [Proceso de publicación manual](entrega-web-04.md)

## Pruebas que se pueden repetir

En la [vista de prueba](https://park-stage.mikiguillamon.com/), elige Visitante, turismo C, 14/12/2026 a las 10:00 y 500 m. Al abrir un enlace de tramo, toca la hora para fijar la llegada y la salida.

| Destino o ficha | Qué comprobar |
|---|---|
| Ali Bei, 42 | La lista ordenada por precio distingue los totales orientativos de los importes pendientes. Compara 1 h y 2 h. |
| [Tramo 19 · Ali Bei, 42](https://park-stage.mikiguillamon.com/?tramo=19) | Verde A. 3,75 € a las 11:00 y 7,50 € a las 12:00. El permiso sigue sin confirmar. |
| [Tramo 7 · Roger de Flor, 79](https://park-stage.mikiguillamon.com/?tramo=7) | Azul A. 1,60 € a las 10:30 por redondeo y 3,25 € a las 11:00. A las 11:01 se supera el límite del cálculo. |
| [Tramo 19050](https://park-stage.mikiguillamon.com/?tramo=19050) | El posible cambio de temporada impide dar un total. |
| [Estació Barcelona Nord](https://park-stage.mikiguillamon.com/?tramo=P-93308083222) | Si se aplica el máximo de BSM, 4,01 € por 60 min y 8,01 € por 120 min. Introducir como ejemplo 1,50 € por 15 minutos da 6,00 € en una hora. Ese ejemplo es ficticio, privado y no cambia la ficha. |
| [SABA Lluís Companys](https://park-stage.mikiguillamon.com/?tramo=P-93245161339) | Si se aplicara el importe por minuto de la ficha modificada en 2024, 3,06 € por 60 min o 6,12 € por 120 min. |
| [Caspe](https://park-stage.mikiguillamon.com/?tramo=P-99400388878) | Rotación pendiente de verificar. La única orientación es el intervalo histórico de Barcelona, de 3,50 a 4,10 € para 60 min. |
| [Pau Claris, 166](https://park-stage.mikiguillamon.com/?tramo=8999) | Sábado 12/12/2026 de 10:00 a 11:00. Comparar B02 y B08 con Visitante y Reparto. El desacuerdo sigue visible en la referencia. |

## Cobertura reproducible

Mismo inventario municipal, dos imágenes limpias sin conexión, sin complementos, sin avisos de prueba ni entradas del usuario. Referencia anterior `41a2e363400b81095784d2442b096c47f8d04dba`. Datos de calle `b033d6f48549` y de recintos `P-bcbae42ea8ea`. Se cuentan identificadores únicos que devuelven un importe para toda la estancia en la comparación, incluidas en el denominador las opciones descartadas. Las plazas físicas, la ocupación y el permiso quedan fuera de la métrica. Los cortes diarios del servidor pueden variar.

| Ámbito · lunes 14/12/2026, 10:00, Europe/Madrid | Inventario | Antes, 1 h o 2 h | Ahora, 1 h | Ahora, 2 h |
|---|---:|---:|---:|---:|
| Ali Bei, 42 · 500 m · azul | 34 | 0 | 33 | 3 |
| Verde | 108 | 0 | 108 | 86 |
| Toda la calle, incluidas reservas | 210 | 0 | 141 | 89 |
| Parkings | 15 | 0 | 0 | 0 |
| Barcelona · azul | 906 | 0 | 872 | 557 |
| Verde | 6.180 | 0 | 5.995 | 5.898 |
| Toda la calle, incluidas reservas | 10.469 | 0 | 6.867 | 6.455 |
| Parkings | 478 | 0 | 0 | 0 |

Resultados iguales para Visitante C y Reparto C con «Voy en turismo». Para Reparto sin turismo declarado, incluso con autorización DUM declarada, quedan cero totales en ambos ámbitos y duraciones. La aplicación no atribuye la tarifa de turismo a otros vehículos.

- Antes faltaba la tabla de importes por distintivo en las 7.086 opciones azules y verdes. Ahora, en una hora, quedan fuera 200 por incidencias u obras, 14 por posible cambio de temporada, 3 por horario y 2 por excepciones de fútbol. Otra coincidencia de temporada está entre las obras. Para dos horas se añaden 315 azules y 97 verdes por límite. Las 3.383 reservas restantes son DUM, residentes o bus.
- En 500 m, una azul queda bloqueada y hay 68 reservas. Para dos horas se añaden 30 azules y 22 verdes por límite. Los 15 parkings incluyen 13 sin rotación acreditada y 2 con importes sin vehículo asignado.
- En toda Barcelona, a una hora, antes faltaba confirmar rotación en 408, horario en 2 y tarifa en 68. Ahora quedan 408 sin rotación confirmada, 67 con precio sin vehículo asignado, 2 sin tarifa y 1 con horario indeterminado. El calendario abierto permite interpretar un horario adicional. A dos horas una salida cerrada sustituye uno de los 408 diagnósticos de rotación. Se muestra el primer motivo que impide el cálculo.

## Fuentes, alcance y mantenimiento

El [extracto revisado](auditoria/of-312.json) identifica la procedencia, las fechas con su significado y las huellas SHA-256. Los precios se obtienen del texto normativo. No se distribuye la tabla privada de AREA ni se leen sus importes. La interfaz atribuye los datos y enlaza las fuentes. ParkAgent realiza la interpretación y los cálculos de manera independiente, sin patrocinio municipal.

1. [Ajuntament de Barcelona · BOPB CVE 202610021075](https://bop.diba.cat/anuncio/ver-pdf/3893255#page=20), OF 3.12, arts. 2 y 5 y anexos A, E y G. Disposición reglamentaria, [art. 13 TRLPI](https://www.boe.es/buscar/act.php?id=BOE-A-1996-8930#a13). Aprobada el 30/01/2026, publicada el 02/02/2026. Efecto general desde la publicación hasta modificación o derogación, con salvedad de adaptaciones técnicas o logísticas. [AREA Azul](https://areaverda.cat/es/informacion/tipos-de-plazas/area-azul), [Verde](https://areaverda.cat/es/informacion/tipos-de-plazas/area-verde) y [pago por minutos](https://areaverda.cat/es/apps) se consultaron solo para contrastar la aplicación ordinaria. No se acredita vigencia de la señal en cada acera.
2. [B01, B02 y B03](auditoria/fuentes.json), Ajuntament de Barcelona · Open Data BCN, BSM, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Se enlazan las claves exactas de zona, tarifa y horario del extracto 2026 T3, incluida la tarifa secundaria de residente cuando corresponde. El alta del ZIP no fecha la norma. El CSV se repite desde 2025 T1. Se comprueban las huellas de B02 y B03 antes de activar otro corte. Un fallo detiene la actualización y conserva el último corte válido.
3. [Calendario de Barcelona](https://ajuntament.barcelona.cat/calendarifestius/ca/index.html) de 2026 y 2027, 14 festivos por año, y [aviso municipal de Sant Martí](https://ajuntament.barcelona.cat/santmarti/ca/noticies/finalitza-la-regulacio-especial-d-estacionament-de-la-zona-de-platges-41187). Se usan fechas y hechos con atribución según las [condiciones municipales](https://www.barcelona.cat/ca/avis-legal). Revisar mensualmente, al cambiar la ordenanza o al publicarse las fechas de temporada. Para una revisión nueva, contrastar las fuentes, actualizar el extracto y su huella en [area.py](../services/ingestion/area.py), y repetir las pruebas. No se extrapola a años sin calendario.

| Zona y código B03 | Base por hora | Distintivo 0 por hora | Límite del cálculo |
|---|---:|---:|---:|
| AZL 46 A | 2,50 € | 1,25 € | 60 min |
| AZL 47 B | 2,25 € | 1,15 € | 120 min |
| VM 53 MA1 | 3,00 € | 1,50 € | 60 min |
| VM 54 MA2 | 3,00 € | 1,50 € | 120 min |
| VM 56 MB2 | 2,75 € | 1,40 € | 120 min |

Se suma a la base 0 € para ECO, 0,75 € para C, 1 € para B o 1,25 € sin distintivo. El distintivo 0 usa su propia columna. Se prorratea por los minutos transcurridos y se redondea una vez al múltiplo inferior de cinco céntimos. La señal determina el máximo real. En azul 46 se mantienen 60 minutos como precaución pese a los 120 indicados por B03. Estancias de dos minutos o menos, franjas incompletas, pernoctas, avisos activos, obras o conflictos dejan el importe pendiente. Solo se admite el festivo si B02 lo incluye expresamente. No se aplican recargos por episodios, convenios profesionales, abonos ni tarifas de residente. No hay detección en directo de episodios.

Las [revisiones](adr/0002-revision-continua.md) se añaden al incorporar un corte nuevo, sin reescribir los históricos. El nombre de la calle solo selecciona casos para revisar. El aviso 41187 del 16/09/2026 anuncia cambios desde el 01/10/2026. Hay 15 candidatos en Icària y Salvador Espriu. El cálculo queda bloqueado incluso en cortes ya incorporados. Los casos generales de ECO comparan la exención del anexo A.2.1 con la mención únicamente de 0 en las explicaciones divulgativas. Una consulta más reciente no prueba una modificación. Ejemplos de claves estables son `BCN:19050:season_area` y `BCN:AREA-VM:episode_eco`.

## Rotación en parkings

### Referencias para preparar un presupuesto

La comparación con `d522b7a` usa las mismas imágenes aisladas, hora de llegada, vehículos y cortes descritos arriba. El total de parking sigue sin verificarse en los 478 recintos. El nuevo campo `budget` está separado de `cents`, la ordenación por precio, la elección del más barato y el registro de la estancia. El usuario puede sustituir la hipótesis por su propio cálculo con el cartel.

| Tipo de información en Barcelona | Antes | 60 min | 120 min |
|---|---:|---:|---:|
| Escenario del máximo municipal con IVA | 0 | 33 | 33 |
| Escenario con una cifra por minuto de B11 | 0 | 26 | 26 |
| Solo contexto de ciudad | 0 | 416 | 415 |
| Sin orientación automática | 478 | 3 | 4 |

Hay **59 referencias individuales** entre los 70 recintos con indicio de rotación. A 500 m de Ali Bei, 42, son 2 de 15. Los otros 13 comparten la misma referencia de ciudad. En el conjunto de Barcelona, una alerta en dos fichas y una incidencia de ubicación dejan tres sin referencia. Para dos horas se añade una salida cerrada.

1. **Máximos.** El [acuerdo municipal del 30 de julio de 2026](https://bop.diba.cat/anuncio/ver-pdf/3978932), CVE 202610129674, se publicó el 5 de agosto y se aplica desde el 1 de septiembre. Actualiza la revisión de marzo. [Artículo 13 del TRLPI](https://www.boe.es/buscar/act.php?id=BOE-A-1996-8930#a13). El escenario usa la columna con IVA del anexo I. Para BSM exige ID de recinto revisado y las clasificaciones 27793745 y 40196907 en B11. Para SABA Catedral exige también 27794734, ID 93245161954, nombre y dirección. La titularidad es un indicio. Falta confirmar gestión, aplicación al turismo y precio efectivo. ParkAgent deja de proyectar este acuerdo el 01/03/2027 por precaución hasta nueva revisión. Esa fecha es una decisión de mantenimiento.
2. **Precio de ficha.** Si falta el escenario anterior, solo se admite una etiqueta B11 revisada con ID, unidad de un minuto e importe exactos. La fecha de modificación del registro debe estar entre 2024 y la fecha de consulta de la estancia. Es un filtro de antigüedad. La tarifa puede ser anterior y se desconoce el vehículo y el producto al que se aplica. Nunca se escoge entre dos precios sin perfil.
3. **Ciudad.** El [informe técnico municipal para 2025, página 4](https://ajuntament.barcelona.cat/transparencia/sites/default/files/of_3.12_informe_tecnic_economic_ooff_3_12_2025-_130924.pdf#page=4) sitúa la mayoría de las tarifas horarias del sector en 2024 entre 3,50 y 4,10 €. Se reutilizan esas cifras con atribución según el [aviso municipal](https://www.barcelona.cat/ca/avis-legal). ParkAgent proyecta linealmente los dos extremos y redondea hacia fuera al céntimo. El informe advierte que puede haber tramos no lineales. Es un contexto de presupuesto histórico compartido. Se muestra una sola vez en la lista y puede consultarse en la ficha. No acredita rotación ni un precio mínimo o máximo del recinto.

Se limita la proyección a turismos, de 1 a 240 minutos en el mismo día de Barcelona, para 2026 y 2027. Se evitan extrapolaciones a abonos, pernoctas y máximos diarios. Los cálculos individuales requieren rotación, llegada y salida cubiertas y redondean una vez al céntimo. Se omiten referencias ante avisos, alertas, conflictos, cierres o exceso de altura. La calculadora continúa disponible.

El [extracto revisado](auditoria/parking-references.json) recoge ID, fuentes, fechas y huellas. El original B11 que dio lugar a la semilla permite reproducir las clasificaciones. Las nuevas descargas guardan los códigos de titularidad y pasan las dudas de perfil a la [revisión continua](adr/0002-revision-continua.md). Para actualizar, contrastar las publicaciones, revisar los ID, cambiar el extracto y su huella en [parking_refs.py](../services/ingestion/parking_refs.py) y ejecutar las comprobaciones.

### Límites del inventario

- El [catálogo B11](auditoria/parkings/2026-12-12/b11.json) utiliza CC BY 4.0. Entre los 555 registros hay 478 recintos de acceso público para turismo y 70 con indicios de rotación. El árbol de precios no vincula el importe a un vehículo y un producto por ID. No se selecciona una cifra por posición, cercanía o nombre. La referencia a un plan de visitantes del Tibidabo tampoco acredita la rotación ordinaria.
- La [revisión municipal de marzo](https://bop.diba.cat/anuncio/ver-pdf/3900361) distingue IVA y publica máximos. Por ejemplo, la coincidencia con Catedral no prueba el cobro de la ficha B11 93245161954. Los [precios municipales generales](https://bop.diba.cat/anuncio/ver-pdf/3878477) tampoco permiten asignar una tarifa de rotación por centro. El [inventario de BSM](https://opendata-ajuntament.barcelona.cat/data/dataset/aparcaments-sota-superficie) declara CC BY 4.0 y exige token. Solo se revisaron sus metadatos abiertos.
- Las [condiciones del portal de transparencia de BSM](https://transparencia.bsmsa.cat/avaluacio-transparencia/reutilitzacio-informacio) se refieren a ese portal. No se extendieron a las [fichas comerciales](https://aparcamentsbsm.cat/es/aviso-legal-y-privacidad). No se importaron tarifas, accesos, reservas, bonos, abonos ni descuentos privados. [Datos pendientes](datos-pendientes.md).

## Verificación

Desde la raíz, para medir también la versión anterior, pasar el mismo script por la entrada estándar de su imagen limpia. Cada ejecución necesita un volumen nuevo. La [comprobación de despliegue](../services/delivery/check.py) mide además el inventario activo por HTTP, sin credenciales en el dominio de staging y con autenticación en el panel interno.

```sh
docker build -t parkagent:quinta05 .
docker run --rm --network none --mount type=volume,destination=/var/lib/parkagent \
  -e PARKAGENT_MODE=production -e PARKAGENT_ORIGIN=https://park.example.invalid \
  -i parkagent:quinta05 python - < services/delivery/coverage.py
.venv/bin/python -m tests.verify --full
node --test tests/locations.test.mjs
.venv/bin/ruff check services tests
.venv/bin/ruff format --check services tests
```

En una copia limpia, instalar el paquete de referencia y omitir `--full`. Para Chrome, usar `python -m tests.simulation` en 8772 con [el recorrido sintético](../tests/web.playwright.js) y `python -m tests.simulation --open-data` en 8773 con [el recorrido abierto](../tests/open.playwright.js). En cada caso ejecutar `playwright-cli run-code --filename=tests/…` con Chrome abierto por la CLI. Las dos bases son temporales. Las ventanas estrechas simulan móvil. GPS, compartir y transferencia a navegadores nativos siguen pendientes en dispositivos físicos.
