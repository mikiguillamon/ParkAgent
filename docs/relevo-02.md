# ParkAgent · Segunda entrega web

Relevo previo al desarrollo del 12 de diciembre de 2026. Se conserva como referencia histórica. Consulta la [segunda entrega implementada y sus pruebas](entrega-web-02.md) para el estado actual. [Prompt original](prompt-02.txt).

## Qué quiere poder hacer Miki

«Tengo que aparcar ahora o a tal hora, hasta tal momento, en tal zona. ¿Qué opciones tengo?»

Una persona llega con un destino. Quiere comparar el coste de toda la estancia, cuánto tendrá que caminar y qué condiciones debe cumplir. Elige dónde intentará aparcar y abre su navegador de rutas. Si falla la primera opción, debe poder volver a la misma búsqueda y elegir otra. La referencia de sencillez es la elección de rutas en Waze. Mantener el diseño propio de ParkAgent.

Decisiones del usuario que siguen vigentes

- Barcelona primero. Mapa y buscador al abrir. Visitante y reparto desde el principio. Consultas sin cuenta, interfaz pública en castellano y catalán. Conservar Comunidad, revisión interna, cobertura, simulador y aparcamiento guardado.
- Somos Miki y Codex. Aprovechar el Mac, los recursos y la infraestructura actuales. Solo fuentes públicas o de acceso libre. Como máximo, valorar un registro gratuito de autoservicio si no existe alternativa. Sin pagos, contratación, despliegue, correos, solicitudes institucionales ni contactos. Anotar en [datos pendientes](datos-pendientes.md) qué falta, cuánto mejoraría el producto y cuándo tendría sentido pedirlo.
- Conservar cada discrepancia, su procedencia y sus fechas. Integrar las nuevas incidencias en la revisión interna y las comprobaciones voluntarias. Ningún voto, mayoría o archivo de un expediente constituye una regla aprobada.

## Recorrido propuesto para implementar

1. **¿Adónde vas?** Un único campo para dirección, barrio, coordenadas, texto o enlace compartido. Conservar GPS voluntario y selección en el mapa. Mostrar el destino interpretado y permitir corregirlo. Si solo se conoce una zona, indicar su carácter aproximado.
2. **¿Cuándo?** Ahora o llegada programada, salida por hora o duración, con fecha para pernoctas. Reutilizar la hora de Barcelona y el control de cambios de hora. Perfil y permisos editables sin repetirlos en cada búsqueda.
3. **Comparar.** Una lista sincronizada con el mapa para calle y parkings de acceso público. Distinguir acceso público de titularidad municipal. Excluir de las recomendaciones los privados sin acceso de rotación y los incompatibles conocidos. Separar las opciones que necesitan comprobación. Mantener disponibles las fichas para entender el motivo.
4. **Elegir.** Mostrar en cada resultado el nombre, tipo, coste total o motivo por el que falta, distancia al destino, condiciones de acceso y salida, restricciones, fiabilidad y disponibilidad si hay evidencia reciente. Ofrecer orden por cercanía y coste. Comparar importes de la misma estancia y modalidad. Un precio desconocido nunca vale cero. Si la distancia es en línea recta, etiquetarla. Solo indicar minutos a pie con una base defendible.
5. **Ir y volver.** Conservar tres ubicaciones distintas cuando existan, el destino final, la entrada de vehículos y la salida peatonal. «Ir con…» debe dirigir a la entrada escogida o al tramo aproximado. Avisar si solo se conoce el centro del recinto. Permitir copiar la ubicación y cambiar de alternativa sin perder fechas, filtros ni destino. Abrir la ruta no inicia la sesión de estacionamiento. Tras «He aparcado aquí», ofrecer continuar a pie al destino original.

Prioridad propuesta para evitar quedarse en una auditoría interminable. Completar primero una búsqueda real de principio a fin con calle, al menos un parking verificable, un precio sustentado si es posible y salida a mapas. Extender de inmediato a tantas fuentes, tarifas y formas de entrada como permitan los datos. No detenerse en el primer ejemplo.

## Fuentes y precios

Pistas de partida consultadas para el relevo. Comprobar de nuevo las condiciones de reutilización, las distribuciones actuales, la vigencia y la cobertura antes de integrarlas.

| Fuente | Trabajo pendiente |
|---|---|
| B11 del [catálogo inicial](../Data/Pre/catalogo_fuentes_aparcamiento.json) y [ficha de datos.gob.es](https://datos.gob.es/es/catalogo/l01080193-aparcamientos-en-la-ciudad-de-barcelona) | La ficha enlaza CSV y JSON y señala CC BY 4.0 para el CSV. La fecha del CSV es 31/10/2023. Revisar la distribución municipal actual. El binario y los campos útiles para rotación siguen pendientes de validar. |
| [Aparcaments BSM](https://aparcamentsbsm.cat/es/) y [BSM sobre SMOU](https://bsmsa.cat/es/noticias/smou-ya-permite-conocer-la-ubicacion-y-los-servicios-de-la-mitad-de-aparcamientos-de) | Localizar fichas de instalaciones y publicaciones autorizadas de precios, accesos, horarios y ocupación. Que un dato se vea en una app no acredita que exista un canal reutilizable. |
| [Saba BAMSA Francesc Cambó](https://www.saba.es/es/parking-barcelona/parking-saba-bamsa-francesc-cambo) | Caso para contrastar precisión. Revalidar la ficha y las condiciones. No extrapolar a otros centros, fechas, productos o duraciones. |
| B01, B02, B03 y B08 de la [auditoría](auditoria/README.md), [AREA](https://areaverda.cat/es/informacion/tipos-de-plazas/area-azul) y normativa oficial aplicable | Contrastar tarifas por zona, distintivo, perfil, calendario y máximos. El importe único del código A de B03 no resuelve los distintos distintivos. No convertir ausencia de pago, un hueco horario o una reserva DUM en permiso de estacionamiento. |

Guardar originales y metadatos por versión. Distinguir la instalación de sus accesos y productos. Deduplicar por identificadores y evidencias, evitando fusionar parkings distintos por proximidad. Conservar fuente, ID, URL, licencia, fecha de consulta, publicación, observación y vigencia. Mantener ambos valores cuando discrepen, señalar qué referencia es posterior y explicar qué fecha representa. Usar el [registro de revisión continua](adr/0002-revision-continua.md) sin mezclar los identificadores de parkings y tramos. Medir cobertura de inventario, accesos y precios por separado.

**Calculadora.** Evaluar la estancia completa. Separar rotación sin reserva, precio de reserva, bonos, abonos y descuentos condicionados. Comprobar entrada y salida, franjas, mínimos, fracciones, redondeo, máximos diarios, medianoche, festivos, límites, cambios de tarifa y condiciones del vehículo. Usar precisión decimal suficiente antes del redondeo documentado. Mostrar desglose, condiciones, fuente y fecha. Si solo hay una tarifa orientativa, explicar la hipótesis o dejar el total sin calcular. Separar siempre precio, compatibilidad y ocupación. Los datos de ahora no predicen una plaza libre en el futuro.

## Enlaces y aplicaciones

| Sentido | Objetivo y límites |
|---|---|
| Recibir | Procesar primero texto y coordenadas locales. Admitir enlaces de Waze, Google Maps, Apple Maps y fichas de negocio de Google cuando contengan un destino interpretable. Una vista centrada del mapa puede diferir del punto seleccionado. Ante varios puntos, mostrar la interpretación y pedir elección. Un identificador opaco o nombre de negocio aislado puede requerir una dirección. |
| Compartir desde el sistema | Evaluar [Web Share Target](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Manifest/Reference/share_target) como mejora para instalaciones compatibles. Verificar por dispositivo y navegador. Conservar «Pegar enlace o dirección» en todas las plataformas. Explorar un atajo de iOS si aporta utilidad. Distinguir la recepción del envío y lo probado en dispositivos de lo emulado. |
| Enviar | Generar enlaces oficiales para [Waze](https://developers.google.com/waze/deeplinks), [Google Maps](https://developers.google.com/maps/documentation/urls/get-started) y [Mapas de Apple](https://developer.apple.com/documentation/mapkit/unified-map-urls). Abrir solo el proveedor elegido por el usuario. Incluir salida alternativa mediante coordenadas copiables. Las fichas de Google son una posible entrada, Google Maps es la salida de navegación. |

Validar coordenadas, orden de latitud y longitud y cobertura local. No guardar enlaces completos, ubicaciones ni parámetros de seguimiento en registros. Si es necesario resolver enlaces cortos, limitarse a destinos HTTPS admitidos, validar cada redirección y bloquear redes locales, destinos ajenos y respuestas excesivas. Si faltan permisos o no es seguro, pedir enlace largo, dirección o elección sobre el mapa. No enviar ubicaciones a terceros por defecto. El servidor actual solo escucha en el Mac. Probar una pantalla estrecha no demuestra integración nativa con un teléfono.

## Dónde retomar el trabajo

Proyecto en `/Users/mikiguillamon/ZZ_Dev/ParkAgent`. Leer [AGENTS.md](../AGENTS.md), [README](../README.md), [primera entrega](entrega-web.md), [producto](../PRODUCT.md) y [diseño](../DESIGN.md). Originales en [Data/Pre](../Data/Pre/) sin modificar. El repositorio tenía archivos sin seguimiento y ningún commit al preparar este relevo. Preservarlos y revisar el estado real antes de tocar nada.

- [Planificador](../services/app/planner.py) y [motor](../services/rules/engine.py). La primera versión permite consultar 10.469 tramos de 67 barrios. Los tramos reales siguen sin permiso confirmado o fuera de cobertura. Los precios del simulador son ficticios.
- [Mapa y búsqueda](../services/app/ui/map.js), [flujo](../services/app/ui/app.js), [idiomas](../services/app/ui/text.js) y [manifiesto](../services/app/ui/manifest.webmanifest). La búsqueda por cercanía se calcula en el cliente. El [callejero](../services/app/streets.py) proyecta las coordenadas del mapa en metros locales. Conservar las coordenadas geográficas para los enlaces externos.
- [Ingesta](../services/ingestion/), [servidor y rutas](../services/review/web.py) y [registro SQLite](../services/review/store.py). No alterar los cortes de referencia para añadir otra fuente. Revisar la validación de las peticiones y las rutas permitidas en modo Comunidad.
- [Web de trabajo](http://127.0.0.1:8767/) y [simulación](http://127.0.0.1:8765/comunidad?tramo=8999). Comprobar si siguen activas. Arrancar solo lo necesario según el README. Para pruebas de escritura usar una base temporal o de simulación. No registrar observaciones ficticias en `Data/review/barcelona.sqlite3`.

## Cómo comprobar que está listo

- Llegada inmediata y futura, cambios de duración, búsqueda por barrio, dirección y ubicación compartida. Ver alternativas de calle y parking en el mismo mapa. Al cambiar la salida, recalcular coste y compatibilidad sin perder la selección.
- Contrastar un precio publicado con su fuente y probar un caso sin tarifa, una pernocta, un aparcamiento cerrado a la salida, redondeo por fracciones, topes, cambio horario y una discrepancia. Comparar visitante y reparto. Mantener la regresión del sábado en Pau Claris, tramo 8999.
- Probar entradas completas, acortadas, ambiguas y fuera de Barcelona. Verificar el destino codificado de los tres enlaces de salida con coordenadas de prueba distintas de las del destino original. Volver para elegir un plan B sin crear una sesión falsa.
- Ejecutar `.venv/bin/python -m unittest discover`, `.venv/bin/ruff check services tests` y `.venv/bin/ruff format --check services tests`. La primera entrega pasó 63 pruebas. Añadir pruebas reproducibles y verificar con navegador en escritorio y móvil, en ES y CA. Documentar cobertura obtenida, fuentes descartadas, resultados reales, limitaciones y pruebas pendientes en dispositivo físico.
