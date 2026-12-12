# ParkAgent web · Primera entrega local

12 de diciembre de 2026 · Barcelona · [Abrir el buscador](http://127.0.0.1:8767/)

La consulta sirve para localizar un tramo, contrastar las franjas publicadas con una estancia e identificar qué queda por comprobar allí. La documentación municipal reunida todavía no acredita qué regla rige en cada acera. **Todos los tramos reales mantienen el permiso sin confirmar o quedan fuera de cobertura.** Comprueba la señal, las marcas y las restricciones temporales de la acera antes de estacionar.

## Abrir en este Mac

Con el servidor detenido, abre [ParkAgent.command](../ParkAgent.command). Mantén abierta la ventana de terminal y pulsa Control+C para detenerlo. El primer acceso prepara el callejero y tarda unos segundos. Para reconstruir el entorno y los datos desde cero, sigue el [README](../README.md#reproducir-la-auditoría).

La aplicación se sirve en 127.0.0.1. La interfaz se adapta a pantallas móviles, pero un teléfono distinto no puede acceder al servidor del Mac. La consulta y Comunidad están disponibles en castellano y catalán. Los paneles internos están en castellano. El idioma inicial es castellano.

## Probar la consulta

1. **Destino y hora.** El punto inicial es Pau Claris, 166 para poder comparar dos fuentes. Se propone una hora a partir del momento actual de Barcelona y un visitante con distintivo C. Busca por calle, número o ID. Puedes elegir otro punto en el mapa o activar la ubicación del navegador. La posición se procesa en el dispositivo. Con el mapa enfocado, usa las flechas, las teclas + y − y la tecla Intro para cambiar el destino.
2. **Perfil.** Abre el botón del vehículo. Cambia a reparto y marca la autorización DUM solo si corresponde. Una declaración sirve para adaptar la consulta. La app carece de acceso al registro de permisos. En móvil se accede a estos ajustes pulsando la línea de fecha y hora.
3. **Resultados.** Prueba «Carrer de Tuset 24» o el ID 9884. Ajusta el radio de 150 m a 1 km. Selecciona un resultado para localizarlo en el mapa. La distancia es aproximada, en línea recta al tramo. El color identifica la categoría municipal. Las zonas con acceso restringido se pueden consultar para revisar la señalización. No se calcula ocupación ni ruta peatonal.
4. **Discrepancias.** Abre [Pau Claris, 166](http://127.0.0.1:8767/?tramo=8999) y selecciona el sábado 12 de diciembre de 2026 de 10 a 11 h. AREA B02 indica lunes a viernes y DUM B08 incluye el sábado. La referencia de B08 es posterior. Corresponde al día observado, mientras que la de B02 indica el alta del ZIP. La ficha y el [comparador](http://127.0.0.1:8767/discrepancias.html#8999) conservan esa diferencia y la procedencia.
5. **Estancia.** Si ya has estacionado, elige la acera o déjala sin identificar y pulsa «He aparcado aquí». «Mi aparcamiento» guarda el tramo y la salida prevista en este navegador. Puedes elegir un margen de 5, 10, 15 o 30 minutos y borrar la sesión con «He movido el vehículo». El aviso aparece en la web abierta y puede retrasarse si la pestaña se suspende. Es un recordatorio de salida, sin cálculo del límite legal.
6. **Simulador.** Los ejemplos usan reglas ficticias de 2026. Con distintivo C, «Pago con pausa» divide la estancia en tres intervalos y suma 2,40 €. «Carga y descarga» cambia de incompatible a condicionado al declarar reparto autorizado durante 30 minutos. Al subir a 31 minutos supera el máximo de ese ejemplo.

La interpretación automática de horarios es conservadora. Compara los días y las franjas semanales que reconoce, sin aplicar festivos ni excepciones a las calles reales. La ausencia de coincidencias no permite deducir gratuidad. Se rechazan horas inexistentes o ambiguas por el cambio horario y estancias superiores a 168 horas efectivas.

## Participación y operación

Para ensayar con datos ficticios usa la [copia de simulación](http://127.0.0.1:8765/comunidad?tramo=8999). Si está detenida, ejecuta `.venv/bin/python -m services.review demo` en otra terminal. Contiene una pregunta de ejemplo. No introduzcas pruebas ficticias en la base de trabajo del puerto 8767.

- En [Comunidad](http://127.0.0.1:8767/comunidad) se pueden comprobar señales, comunicar cambios, consultar su estado y retirar aportaciones desde el mismo navegador. El formulario pide confirmar que la persona se encuentra en el tramo y está parada. No admite fotos, texto libre ni trayectorias.
- Los avisos activos generan una advertencia en la lista y en la ficha. La ficha identifica Comunidad, el tipo de aviso y la fecha local. Una retirada, caducidad o cambio de generación retira la advertencia en la siguiente consulta. Las respuestas sobre franjas quedan para revisión. Ninguna observación aprueba reglas.
- En [Revisión](http://127.0.0.1:8767/revision) se puede abrir un expediente, pedir comprobación local cuando procede, revisar aportaciones, archivar con motivo y reabrir. El [diseño del registro](adr/0002-revision-continua.md) detalla tiempos, generaciones y conservación. Las caducidades se procesan al consultar el registro, sin un servicio externo.
- En [Cobertura](http://127.0.0.1:8767/operaciones) se muestran importaciones y cambios de barrio. La suspensión persiste entre arranques y retira los candidatos de ese barrio. Una consulta directa devuelve fuera de cobertura. El inventario para revisión se conserva. Las importaciones se ejecutan por la línea de comandos documentada en el README. El panel registra versión, fecha y motivo de los cambios.
- El servidor es para uso local de confianza. La cookie de participación permite recuperar los avisos. El perfil se recuerda solo si se solicita. El navegador puede almacenar la interfaz estática. Los datos del mapa y las respuestas requieren el servidor en marcha. Antes de publicar serían necesarios permisos separados para el equipo, controles de privacidad y protección frente a abuso.

## Cobertura y fuentes

Se muestran 10.469 tramos de los 10.596 ID del inventario, distribuidos en 67 barrios. Se excluyen del buscador los casos sin barrio inequívoco, sin dirección o con geometría descartada. Las líneas representan tramos. La capacidad publicada no permite saber si hay plazas libres.

| Capa | Información y límite |
|---|---|
| [Inventario y contraste](auditoria/README.md) | AREA del tercer trimestre de 2026 y registro DUM del 11 de diciembre. Las series históricas repiten ficheros. |
| [Vía pública](auditoria/via-publica.md) | Señales, reservas y obras del corte del 12 de diciembre. La proximidad sirve para priorizar revisiones. El lado y el alcance siguen por acreditar. |
| [Grafo viario municipal](https://opendata-ajuntament.barcelona.cat/data/dataset/mapa-graf-viari-carrers-wms) | Open Data BCN, Gerència d’Àrea d’Agenda 2030, Transició Digital i Esports, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Distribución modificada el 10 de junio de 2021. Se reproyectan 14.831 ejes para la búsqueda y el dibujo local. Las manzanas son aproximaciones gráficas. Una dirección estimada se sitúa en la sección de calle. [Huella, URL y fechas](auditoria/callejero.json). |

La prioridad siguiente es contrastar el lado, la vigencia, las excepciones y las tarifas con evidencia fechada. El [registro de datos pendientes](datos-pendientes.md) explica qué mejoras permitiría cada fuente adicional y cuándo valorar una petición institucional. En esta fase solo se utilizan fuentes de acceso libre. Quedan fuera el escáner de señales, las alertas nativas, el pago, las reservas y la disponibilidad en tiempo real.
