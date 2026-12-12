# 0002 · Revisión continua de incidencias

12 de diciembre de 2026 · Piloto local de Barcelona. Aplica al mapa, las consultas de estacionamiento de ambos perfiles, la ingesta y la comunidad. Complementa la [decisión sobre el motor](0001-fase-0.md).

## Decisión

Mantener un expediente por municipio, objeto estable y tipo de discrepancia. El expediente sobre el horario de Pau Claris es `BCN:8999:dum_text`. El identificador de la zona DUM es 1429. Los dos identificadores se conservan para no confundir el tramo con el registro del operador.

El análisis puede repetirse sin perder el trabajo de revisión. Cada corte conserva por separado los valores, los identificadores originales y la procedencia. Una decisión interna cierra una investigación durante un plazo. Solo una futura publicación de reglas con evidencia de vigencia podrá cambiar lo que se recomienda al conductor.

## Recorrido implementado

| Punto de entrada | Acción | Efecto |
|---|---|---|
| Ingesta municipal | `audit --reviews` o `services.review sync --base …` | Comprueba versión, fecha del registro DUM, fecha de recuperación, número de tramos y alertas, y lista de zonas sin correspondencia. Si falla, revierte la importación completa. |
| Comparador | «Ver estado e historial» | Abre la incidencia concreta. El comparador conserva los datos tal como se detectaron en el corte. |
| Mapa | «Revisión interna» o «Avisar de un cambio» | Localiza los expedientes del tramo o inicia un aviso aunque no haya discrepancia municipal. El mapa actual cubre los dos barrios piloto. |
| Consulta del visitante o del profesional | `revision_pendiente` y `comprobaciones` | Devuelve las alertas que requieren cautela y las preguntas abiertas de ese tramo. La consulta de diagnóstico interna incluye además los originales. |
| Comunidad | «Comprobar», «Avisar de un cambio», «Mis avisos» | Permite aportar una observación, ver su estado o retirarla desde el mismo navegador. |
| Revisión interna | Elegir expediente, contrastar, pedir comprobación, archivar con motivo o reabrir | Registra versión, origen de la acción, fecha y motivo. Rechaza cambios si la ficha abierta ha quedado desactualizada. |
| Motor | `review_holds` | Ante una discrepancia relevante o un aviso activo, suspende un resultado compatible o condicional y deja el coste sin calcular. Conserva prohibiciones confirmadas. Todos los tramos de este piloto siguen sin una regla municipal aprobada. |

Los enlaces al flujo de trabajo aparecen al servir los HTML desde la aplicación local. Las copias abiertas desde el disco siguen siendo consultas estáticas y no intentan conectarse a ningún servicio.

## Qué sucede en el siguiente corte

| Cambio observado | Tratamiento |
|---|---|
| Misma versión y mismo contenido | Operación idempotente. El historial y la decisión permanecen intactos. Una versión conocida con otros bytes se rechaza. |
| Nueva descarga con idénticos valores y ámbito | Conserva la actuación humana. Adjunta la nueva comparación con sus fechas, publicadores y hashes. |
| Cambia un valor, clave de origen, ficha, vigencia de inicio conocida, dirección, barrio o geometría | Reabre el mismo expediente con una generación nueva. Retira la pregunta anterior y separa las respuestas antiguas. |
| El desacuerdo deja de aparecer | Interrumpe la petición. El expediente queda en revisión con el último contraste disponible y el evento de ausencia. Una fuente incompleta podría hacer desaparecer casos. |
| Reaparece tras una ausencia | Abre una generación nueva con el mismo identificador. |
| Cambia el identificador de tramo | Se mantiene el caso histórico por separado. Conciliar identificadores exige equivalencia comprobada. La distancia por sí sola resulta insuficiente. |
| Nuevo aviso ciudadano | Agrupa los avisos por tramo y clase. Reabre el expediente archivado si recibe nueva evidencia. El cambio de ubicación separa las aportaciones previas. |

En Barcelona se ordenan los cortes por el día de B08 y el instante UTC de recuperación. Se rechazan cortes nuevos que retrocedan en fecha o que no avancen en recuperación. La [política de fechas](../auditoria/via-publica.md) mantiene separadas fecha de referencia, de alta, de observación, de recuperación, de decisión y de vigencia. Se puede identificar la referencia posterior incluso cuando sigue sin saberse qué versión se aplica en la calle.

## Contrastes automáticos de las fuentes públicas

El [ciclo de descarga](../entrega-web-03.md#actualización-automática) conserva los dos valores y las fichas fuente en cada comparación. Una ausencia mantiene el último desacuerdo pendiente. El archivo interno no aprueba una regla.

| Identificador de ejemplo | Alcance |
|---|---|
| `BCN:19:area_csv` | Tramo, incluidas todas las piezas de su geometría. Si solo cambian plazas o color, la diferencia es informativa. |
| `BCN:AREA-B02-82:area_csv` | Horario del CSV actual. Se consultan las dos referencias de horario de cada tramo. |
| `BCN:AREA-B03-46:area_zip` | Tarifa del trimestre pendiente. Tiene su propio historial, separado del CSV actual. |
| `BCN:FEST-2026-12-15:holiday_calendar` | Día que aparece en un solo calendario. Se revisan la estancia, la próxima apertura y las franjas nocturnas que dependen de la víspera. |
| `BCN:AREA-OF312:fiscal_document` | Huella del PDF publicado por Hacienda frente a la del extracto revisado. Un cambio de bytes requiere comprobar su contenido. |
| `BCN:NORM-MATRIX:norm_due` | Aviso previo y fecha de revisión alcanzada, con el mismo identificador. |

El alta del ZIP, la modificación que declara el catálogo, la marca de tiempo de cada evento ICS y la descarga de un PDF describen hechos distintos. La fecha de vigencia requiere evidencia propia.

## Revisión interna y plazos

1. **Pendiente.** Se priorizan los avisos ciudadanos, las diferencias de horario con efectos posibles y las condiciones DUM. Los colores y las diferencias de capacidad por sí solos no suspenden un permiso.
2. **En revisión.** Se comprueba el identificador, el lado, los periodos en disputa y la fecha de cada fuente. El equipo puede anotar qué fuente coincide con la comprobación, registrar un problema de formato, constatar una ausencia, descartar un aviso o indicar evidencia insuficiente.
3. **En la calle.** El equipo habilita una pregunta concreta durante siete días. Se muestra solo al buscar voluntariamente la zona en Comunidad. Se puede retirar antes. Tras dos respuestas de participantes distintos, un aviso temporal o el fin del plazo, el expediente vuelve al equipo.
4. **Archivado.** Exige una revisión previa y un motivo. Vuelve a la cola a los 30 días, a las 24 horas para un expediente de restricción temporal o antes ante cambios materiales. La retirada o caducidad de evidencia activa también obliga a revisar. Una incidencia archivada puede seguir bloqueando recomendaciones.

Los plazos son hipótesis ajustables del piloto. Se procesan al consultar o modificar el registro local y durante cada actualización. Con el Mac apagado continúan los ciclos de los servidores en sus propias bases. Los originales municipales se conservan fuera de la base de revisiones. Los datos que cambian durante las comprobaciones permanecen en `Data/review`, excluido de Git.

## Aparcamientos en la segunda entrega

Cada recinto usa `P-<register_id de B11>`. Por ejemplo, `BCN:P-92086029366:parking_height_cm` conserva las dos alturas de Francesc Cambó. El importador distingue acceso, ubicación, capacidad, altura, alcance del precio y redondeo. Conserva cada valor, campo, fuente y fecha de referencia en el expediente. La fecha de consulta del operador puede ser posterior a la modificación municipal sin acreditar vigencia.

Desde la ampliación de la entrega 05, los nuevos cortes B11 con esquema 2 abren `parking_profile` si la ficha identifica turismos, rotación y un precio sin enlace entre ellos. Por ejemplo, `BCN:P-93245161339:parking_profile` compara las claves de vehículo y producto con los códigos e importes del mismo registro. Comparten fecha de modificación, sin precedencia entre valores. Los cortes anteriores siguen intactos. Una referencia de presupuesto permanece separada de la tarifa incluso después de archivar el expediente.

`serve`, `sync` y `demo` incorporan el catálogo de aparcamientos en su propia base, con una versión y un ámbito de actualización independientes de los tramos. La renovación de un inventario no retira expedientes del otro. El cambio material mantiene el identificador y reabre la revisión. Los desacuerdos de origen se siguen mostrando aunque se archive la tarea.

Comunidad permite avisos espontáneos y retirada para recintos. Se omite la acera y las preguntas de sábado se mantienen limitadas a DUM. Un aviso activo suspende la estimación del lugar afectado. El cálculo manual de un usuario nunca se incorpora como observación. Los avisos y el archivo de expedientes carecen de efectos aprobatorios.

## Cómo preguntar sin inducir la respuesta

La [quinta entrega](../entrega-web-05.md) incorpora en cada nueva importación del inventario de calle los casos de posible cambio estacional por tramo y dos comprobaciones generales sobre ECO en episodio. El registro conserva las versiones anteriores y nunca asigna una regla por nombre de calle. Un expediente general carece de acera y no genera una pregunta para la comunidad.

En Pau Claris se pregunta «¿Qué indica la señal de carga y descarga para el sábado?». La persona ve el tramo, la dirección y el día. No ve las respuestas de otros participantes ni las hipótesis de las dos fuentes. Puede indicar una o dos franjas, que el día no aparece, que falta la señal, que hay una restricción temporal o que no se entiende. Se solicita la acera por numeración, con una opción explícita para la duda. La respuesta se limita a ese día.

La aplicación acepta también avisos espontáneos sobre horario, tarifa, lado, falta de señal, plaza inexistente y restricciones temporales en cualquier tramo del inventario con dirección. En el piloto estos avisos identifican el problema para investigarlo. No determinan el nuevo precio ni el texto de una regulación.

- Solo se permite responder tras indicar que se está en el lugar a pie o con el vehículo estacionado. El simulador lo presenta como situación ficticia. La ubicación se declara eligiendo el tramo. No se mide la posición del dispositivo.
- Se limita a cinco aportaciones en 24 horas por participante local y a una respuesta activa por generación y participante. Dos respuestas coincidentes solo constituyen un indicio. Las respuestas contradictorias, de lados diferentes o sin acera identificable se distinguen en la bandeja.
- Una cookie local aleatoria permite ver y retirar las aportaciones propias. La base guarda una huella de ese identificador. Una persona con varios navegadores podría aparentar ser varios participantes. Es una protección básica para pruebas internas.
- Sin fotografías, matrículas, nombres, teléfono, correo, GPS continuo ni texto libre ciudadano. El servidor omite los registros HTTP de búsquedas. El cuerpo de cada respuesta caduca a los 30 días o a las 24 horas si es temporal. Al retirarla se elimina la respuesta y se conserva la actuación sin identificador del participante. La purga física se ejecuta en el siguiente acceso que procesa vencimientos.
- El modo normal es una herramienta de operador de confianza en `127.0.0.1`. `--community-only` restringe las rutas en ese proceso. Carece de autenticación de equipo y no debe exponerse a Internet. La simulación usa otra base y no participa en el motor.

## Señales por acera en la revisión interna

Las entregas 08 y 10 añaden una [comprobación de campo](../senales.md) separada de Comunidad, solo en el equipo local. Un ejemplo de identificador es `BCN:8999:sign:even:5` para el lado par y el sábado. La foto opcional y el borrador OCR son transitorios. Cada observación confirmada conserva la acera declarada, la flecha, el día, las franjas o la causa de incertidumbre, la fecha de visita y el corte de referencia. El equipo contrasta estos valores con el registro principal B02. El expediente conserva las discrepancias y vuelve a comprobarse en cada corte. La lectura automática, una coincidencia horaria y el archivo de la investigación carecen de efectos aprobatorios.

## Antes de invitar a personas reales

Estas capacidades son de diseño para fases posteriores. En la fase actual no hay envíos, contactos, cuentas nuevas ni servicios contratados.

| Área | Ampliación prevista | Cómo comprobar que mejora el producto |
|---|---|---|
| Participación voluntaria | Mostrar como máximo una pregunta breve al terminar una consulta o al confirmar que se ha estacionado. Ofrecer «Ahora no» y desactivación persistente. Resolver proximidad en el dispositivo si la persona habilita ubicación. Evitar avisos en movimiento y evitar conservar trayectos. | Medir respuestas útiles por invitación, omisiones, tiempo de respuesta y zonas sin cobertura. |
| Identidad y abuso | Separar las interfaces y permisos de consulta, moderación y publicación. Introducir controles de independencia, límites por zona, detección de envíos coordinados, apelación y rectificación. La reputación solo ayuda a ordenar la revisión. | Medir duplicados, conflictos por acera, rechazos erróneos y correcciones posteriores. |
| Operación y urgencia | Incorporar avisos al renovar datos, caducidades con ejecución periódica, asignación a revisores y suspensión inmediata por ámbito ante un falso permitido. Controlar antigüedad y pérdida anómala de cobertura por fuente. | Medir tiempo hasta primera revisión, casos vencidos y tiempo de contención de un error crítico. |
| Publicación | Requerir evidencia fechada y vinculada al bordillo, comprobación del periodo completo para ambos perfiles, segunda revisión independiente en casos críticos, pruebas de regresión y reversión de versión. Un conflicto sin resolver mantiene el resultado indeterminado. | Medir falsos permitidos, exactitud de lado, precio y horario en la muestra ciega. |
| Extensión geográfica | Reutilizar el contrato de expediente con código de municipio y clave propia del adaptador. Incorporar cambios de reservas, señales, obras y tarifas mediante detectores específicos. Mantener los cruces por proximidad como evidencia auxiliar. | Medir cuántos casos pueden vincularse con identidad fiable y qué incidencias reaparecen por fuente. |

El piloto automatiza el seguimiento de las incidencias del contraste AREA y DUM. B04 y B07 se consultan como contexto espacial. En los cortes del actualizador de la tercera entrega, cada tramo que intersecta obras de B10 genera un expediente estable de tipo `work_intersection`. La evidencia conserva el ID y las fechas de obra y se revisa el alcance real en el bordillo. Un cambio material de obra reabre el caso. Al dejar de aparecer pasa a revisión. El corte histórico inicial se mantiene sin alterar. La muestra ciega no debe utilizarse para entrenar al revisor ni para revelar predicciones a quienes realizan las visitas.
