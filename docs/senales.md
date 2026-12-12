# Comprobación de señales en el Mac

La herramienta interna de Barcelona permite comparar una observación de campo con el horario principal de B02. Se accede desde **Comprobar señal** en la ficha de calle y desde la bandeja de revisión. Se ofrece en castellano y catalán. La versión distribuida, incluido el panel de staging, y el modo de Comunidad carecen de estas rutas.

## Probar con datos ficticios

1. Ejecuta `.venv/bin/python -m services.review demo` y abre [Pau Claris, 166 en simulación](http://127.0.0.1:8765/senales?tramo=8999) o [la versión en catalán](http://127.0.0.1:8765/senales?tramo=8999&lang=ca). Comprueba que figura «Simulación local».
2. Selecciona acera de pares, flecha izquierda y sábado. Usa el ejemplo inventado de 08:00 a 18:00. La fecha corresponde al día de la visita y el sábado al día de la semana que indica el panel.
3. Revisa y guarda. La bandeja muestra el expediente [BCN:8999:sign:even:5](http://127.0.0.1:8765/revision#BCN%3A8999%3Asign%3Aeven%3A5) con la diferencia respecto al horario principal B02. El caso [DUM de las dos fuentes municipales](http://127.0.0.1:8765/revision#BCN%3A8999%3Adum_text) mantiene su propio historial.
4. Si cambias de acera, se abre otro expediente. Una segunda observación distinta sobre la misma acera y día queda en el historial del primero. El filtro **Señales por acera** agrupa estos casos.

## Lectura asistida y privacidad

El navegador recibe una foto opcional de hasta 12 MB y la convierte a escala de grises con un máximo de 1.600 píxeles por lado. Al servicio de bucle local solo llegan las dimensiones y los píxeles. ParkAgent invoca el motor neuronal LSTM del Tesseract disponible en el equipo por entrada y salida estándar. Procesa una lectura a la vez con diez segundos de límite. El formulario manual sigue disponible si falta el lector o la lectura falla.

El texto se muestra como borrador. **Copiar horas al formulario** admite una o dos franjas completas en orden ascendente. Revisa los números, todas las excepciones y el contexto del poste. Dos horarios visibles pueden corresponder a días distintos. La acera, la flecha mirando de frente y el día requieren elección manual. Si el tramo o el texto son dudosos, registra la incertidumbre. Para franjas que crucen medianoche, más de dos periodos o excepciones complejas, selecciona «Lectura incompleta o dudosa».

Evita personas y matrículas incluso en pruebas. ParkAgent descarta la imagen y el texto automático al guardar, al salir o al descartar la foto. La foto original que elijas sigue en su ubicación de origen. La base guarda únicamente la observación estructurada confirmada y sus metadatos de contraste. La aportación ciudadana se mantiene separada de esta herramienta del equipo local. Mantén fuera de ella las visitas de evaluación ciega del piloto.

## Revisión y límites

- La clave de campo contiene municipio, tramo, acera y día de semana con lunes igual a cero. La identidad de la observación es la huella SHA-256 de los campos confirmados, el método de transcripción, la versión y la geometría de referencia. Se conservan el código y texto original de B02, la procedencia, la fecha de alta del ZIP, la descarga, la observación local y la incorporación. La comparación cronológica de referencias no determina la vigencia.
- Cada nuevo corte vuelve a contrastar la última ficha de campo registrada para esa combinación. Conserva cada valor y decisión anterior. Si cambia un dato material, se reabre el mismo expediente. Si desaparece el tramo, el caso pasa a revisión. Si cambia la geometría, se solicita otra comprobación. La proximidad a una señal carece de valor probatorio sobre la acera.
- Una coincidencia de franjas únicamente describe el horario de un día ordinario. La validación del ámbito, excepciones y vigencia sigue pendiente. Una diferencia, una lectura incompleta o un cambio de geometría mantienen en suspenso el precio automático del tramo en el entorno local, incluso tras archivar. Ni el archivo ni una observación posterior aprueban reglas. Se aplica el [flujo de revisión continua](adr/0002-revision-continua.md).

## Pruebas

`.venv/bin/python -m unittest tests.test_signs` cubre versiones, evidencias, caducidad de formularios, discrepancias, aislamiento y fallos del lector. Para probar el navegador, inicia `.venv/bin/python -m tests.simulation`, abre [la simulación temporal](http://127.0.0.1:8772/) con Playwright CLI y ejecuta `playwright-cli run-code --filename=tests/signs.playwright.js`. El recorrido genera texto sintético en memoria, revisa una corrección y comprueba el historial y la interfaz móvil. La comprobación con el lector instalado se realizó en Chrome con Tesseract 5.5.3 y el modelo disponible en inglés. Queda por medir el acierto con fotos de señales reales y con paneles en catalán y castellano.
