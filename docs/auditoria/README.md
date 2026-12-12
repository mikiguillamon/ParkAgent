# Barcelona · Auditoría inicial del estacionamiento en superficie

**12 de diciembre de 2026 · Se puede avanzar con la validación de campo. Se mantiene bloqueada la recomendación de aparcamiento real.**

En seis cortes del primer trimestre de 2025 al tercero de 2026 se repiten exactamente los CSV de tramos, horarios y tarifas. El registro DUM del 11 de diciembre de 2026 presenta diferencias con esos ficheros. La fecha en que se publica cada ZIP resulta insuficiente para establecer desde cuándo rige su contenido.

[Mapa de incidencias](../../Data/derived/BCN/b033d6f48549/mapa.html) · [Muestra de campo](../../Data/field/visitas-b033d6f48549.csv) · [Clasificación de barrios](../../Data/derived/BCN/b033d6f48549/barrios.csv) · [Guía de reproducción](../../README.md)

## Qué se ha comprobado

De las 90 referencias del catálogo inicial, 23 son datos o servicios localizados, 18 son visores o fuentes informativas, 34 son vías de descubrimiento y 15 son auxiliares. Se han analizado cinco de esas referencias y dos conjuntos complementarios de Open Data BCN. El resto queda pendiente de verificación.

| Fuente | Inspección y límite |
|---|---|
| [B01 · Tramos](https://opendata-ajuntament.barcelona.cat/data/dataset/trams-aparcament-superficie) | 17.275 filas y 10.596 valores de `ID_TRAM` en 2026 T3. La ficha lo denomina `ID_TRAMO`. |
| [B02 · Horarios](https://opendata-ajuntament.barcelona.cat/data/dataset/horaris-aparcaments-superficie) | 105 claves únicas de horario. Parte de la semántica solo aparece como texto libre en catalán. |
| [B03 · Tarifas](https://opendata-ajuntament.barcelona.cat/data/dataset/tarifes-aparcament-superficie) | 27 claves únicas. Falta la relación completa entre importes, distintivos y excepciones. |
| [B08 · Estacionamientos DUM](https://opendata-ajuntament.barcelona.cat/data/dataset/estacionaments-dum) | 3.070 zonas y un total declarado de 252 tiques en la respuesta del 11 de diciembre. Se usa para contrastar atributos. Los tiques del día anterior no permiten conocer las plazas libres. |
| [B09 · Carga y descarga](https://opendata-ajuntament.barcelona.cat/data/dataset/zones-carrega-descarrega) | 2.759 registros CSV UTF-16. Todos con horario vacío. Última modificación indicada en las filas el 15 de abril de 2025. No se asignan tramos por proximidad. |
| [Colores](https://opendata-ajuntament.barcelona.cat/data/dataset/colors-aparcaments-superficie) | Cinco códigos. El RGB difiere del inventario para residentes y bus. Se conserva la categoría original. |
| [Unidades administrativas](https://opendata-ajuntament.barcelona.cat/data/dataset/20170706-districtes-barris) | 73 polígonos de barrio. Asignación solo cuando toda la geometría del ID está dentro de un único barrio. |

Los [manifiestos de base](fuentes.json) y [contraste DUM](dum.json) recogen 25 distribuciones con URL, autor, licencia declarada, hash y fecha de recuperación. Los originales y las siete fichas CKAN se conservan localmente por SHA-256. El contraste usa el cuerpo real de B08, de 952.758 bytes, aunque la ficha anunciaba 949.941. El atributo de vigencia permanece vacío.

### Evolución de los datos

| Cortes comunes | Filas B01 | ID de tramo | Horarios | Tarifas |
|---|---:|---:|---:|---:|
| 2024 T4 | 17.311 | 10.608 | 104 | 25 |
| 2025 T1, T2, T3 y T4, 2026 T1 y T3 | 17.275 | 10.596 | 105 | 27 |

Entre 2024 T4 y 2025 T1 hay 49 altas de ID, 61 bajas, 11 cambios de geometría y 586 cambios de atributos en ID compartidos. Se añadió un horario y dos tarifas y cambiaron otras tres tarifas. A partir de ahí el SHA-256 de cada CSV descomprimido es idéntico en los seis cortes disponibles. Los ZIP sí cambian. No se encontró 2026 T2 en las tres series.

### Integridad y geometría

- Se conservan 3.462 ID con más de una línea de geometría. La capacidad se repite por ID. Sumar todas las filas arrojaría 168.836 frente a 78.324 al contar el campo una vez por ID. Ambas cifras requieren contraste antes de usarlas como capacidad operativa.
- El inventario agrupa 6.266 ID de verde, 929 de azul, 370 de residentes, 3.009 DUM y 22 de bus. Los dos campos de horario enlazan con `ID_HORARI` y los dos de tarifa con `ID_TARIFA`. La tarifa secundaria está vacía en 5.632 filas. Se deja sin asignar.
- **10.595 de 10.596 ID resuelven sus referencias** (99,99 %). El ID 8448 tiene claves cero y queda fuera de los polígonos. Resolver una clave acredita la existencia de una fila, sin confirmar el precio, horario o lado de calle.
- Se contrastaron los extremos de longitud y latitud con las columnas UTM probando la transformación de EPSG:4326 a EPSG:25831. La diferencia mediana es 0,703 m y la máxima 0,893 m. Es un control interno de coherencia. El datum de origen y el bordillo siguen pendientes de confirmación independiente.
- **928 ID presentan al menos una alerta**. Las categorías se solapan. Hay 392 con diferencias de color, 94 con minutos de tres cifras en el horario, 76 sin asignación inequívoca en límites de barrio, 50 con geometría para revisar, uno con capacidad cero y el caso 8448. También se incluyen las incidencias DUM de la siguiente sección.

El [perfil de campos](metricas.json) contiene ejemplos, valores vacíos, cardinalidades, recuentos, hashes por CSV y diferencias entre cortes. Los tres CSV principales tienen BOM UTF-8 y separador de coma.

### Reparto y tarifas

B08 documenta el enlace de `idZonaDUM` con el prefijo numérico de `ADREÇA` en B01 para los registros DUM. El cruce encuentra **2.940 zonas comunes**, 69 exclusivas de B01 y 130 exclusivas de B08. Entre las comunes, 353 tienen alguna diferencia. Se cuentan 207 diferencias de capacidad, 162 diferencias de texto de horario tras normalizar espacios y 15 del indicador de uso exclusivamente en horario. Una diferencia de texto puede ser tipográfica.

En el área azul, el [cuadro oficial de AREA](https://areaverda.cat/es/informacion/tipos-de-plazas/area-azul) distingue importes por etiqueta ambiental. B03 da un único importe para el código A. Para [DUM](https://areaverda.cat/es/informacion/tipos-de-plazas/area-de-distribucion-urbana-de-mercancias) también deben contrastarse categoría de vehículo, actividad, validación, límites y excepciones. No se importa automáticamente ninguna de estas condiciones al motor.

## Primer trabajo de calle

Se ordenaron los barrios según el menor recuento entre azul, verde y DUM tras retirar las incidencias. Se desempató por el total de candidatos y luego por nombre. Así se favorece la variedad de casos para los dos perfiles. No se ha medido aún la exactitud física.

| Barrio | ID localizados | Azul candidata | Verde candidata | DUM candidata | Con incidencia |
|---|---:|---:|---:|---:|---:|
| La Dreta de l’Eixample | 394 | 99 | 83 | 178 | 34 |
| Sant Gervasi - Galvany | 408 | 70 | 191 | 89 | 58 |

Se han preparado 100 visitas por barrio, con 25 azules, 25 verdes y 50 DUM. La selección por hash estable reserva 40 casos para ajuste y 160 para evaluación ciega en total. **Las 200 visitas siguen pendientes.** La muestra mide candidatos sin incidencias y no representa toda Barcelona ni las calles sin datos.

1. Empezar por los casos difíciles de la tabla inferior, fuera de la muestra ciega. Después, verificar las 40 filas de ajuste.
2. En la hoja de campo, registrar fecha y hora locales, sentido de observación, lado, inicio y fin, texto completo del poste y paneles, marcas, reserva temporal y motivo si no se puede evaluar. Las coordenadas son el inicio de la primera línea del ID. Evitar recoger datos personales.
3. Reservar las 160 filas ciegas hasta fijar reglas y predicciones. Quien evalúe esas filas debe usar solo la hoja de campo, que omite la respuesta prevista. El mapa y el GeoJSON revelan la categoría. Vincular por `caso` tras cerrar las observaciones.
4. Añadir controles independientes en calles sin inventario, intersecciones, eventos temporales y otros supuestos críticos. Registrar cada desacuerdo con fuente, fecha y alcance. La revisión independiente queda pendiente antes de activar reglas.

| ID para buscar en el mapa | Lugar | Motivo de la comprobación |
|---|---|---|
| 8999 | Pau Claris, 166 | B02 indica lunes a viernes y B08 incluye el sábado. |
| 18326 | Consell de Cent, 296 | Una franja continua frente a dos periodos. |
| 9884 | Tuset, 24 | B08 añade el sábado de 08:00 a 14:00. |
| 18810 | Balmes, 270 | B02 termina en `17:000`. B08 indica `17:00`. |
| 8245 | Méndez Núñez, 18 bis | Capacidad cero. |
| 8522 | Passeig de Gràcia, 35 | La zona 1016 falta en la respuesta diaria DUM. |

### Cómo seguir sin solicitar datos

El [contraste de vía pública](via-publica.md) incorpora seis inventarios y un [comparador de procedencia y fechas](../../Data/derived/BCN/b033d6f48549/via/2026-12-12-631c845eb1c3/discrepancias.html). Los casos sin resolver se mantienen como indeterminados. La [lista de posibles datos adicionales](../datos-pendientes.md) explica qué aportaría cada uno a la aplicación si hiciera falta en una fase futura.

## Procedencia

Open Data BCN, B:SM, Gerència Municipal, Gerència d'Ecologia, Urbanisme i Mobilitat y Gerència d'Àrea Agenda 2030, Transició Digital i Esports del Ayuntamiento de Barcelona. Las siete fichas consultadas declaran [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). ParkAgent ha agrupado líneas, cruzado fuentes, marcado discrepancias, clasificado barrios y seleccionado una muestra. Quedan pendientes la revisión de reutilización para difusión y la verificación normativa.
