export function get(key) {
  try {
    return JSON.parse(localStorage.getItem('park.' + key));
  } catch {
    return null;
  }
}
export function save(key, value) {
  try {
    if (value == null) localStorage.removeItem('park.' + key);
    else localStorage.setItem('park.' + key, JSON.stringify(value));
    return true;
  } catch {
    return false;
  }
}
export let ca = get('lang') === 'ca';
export const tr = (es, cat) => (ca ? cat : es);
const words = {
  navigation: 'Navegación principal|Navegació principal',
  skipSearch: 'Ir al buscador|Ves al cercador',
  filters: 'Filtros|Filtres',
  resetFilters: 'Restablecer|Restableix',
  showResults: 'Ver resultados|Veure resultats',
  clearFilters: 'Quitar filtros|Treu els filtres',
  stayLength: 'Duración de la estancia|Durada de l’estada',
  expandPanel: 'Ampliar ficha|Amplia la fitxa',
  reducePanel: 'Reducir ficha|Redueix la fitxa',
  safetyNotice:
    'Revisa siempre las señales y las tarifas.|Revisa sempre els senyals i les tarifes.',
  regional: 'Municipios|Municipis',
  balance: 'Equilibrio|Equilibri',
  report_sign: 'Señal pendiente de contraste|Senyal pendent de contrast',
  timingFilter: 'Filtrar por coste y horario|Filtra per cost i horari',
  zoneFilter: 'Tipo de estacionamiento|Tipus d’estacionament',
  withPrice: 'Con total calculado|Amb total calculat',
  freeStay: 'Gratis toda la estancia|Gratis tota l’estada',
  verifiedFree: 'Gratis verificado|Gratis verificat',
  areaFree: 'Gratis según horario|Gratis segons horari',
  areaFee: 'Tasa AREA|Taxa AREA',
  freeUntil: 'Gratis hasta las |Gratis fins a les ',
  discarded: 'Descartado|Descartat',
  conditioned: 'Condicionado|Condicionat',
  paid: 'De pago|De pagament',
  noData: 'Sin datos suficientes|Sense prou dades',
  noFree:
    'Sin opciones con permiso y coste cero confirmados para toda la estancia.|Cap opció amb permís i cost zero confirmats per a tota l’estada.',
  checkSign: 'Comprueba el uso en esta acera.|Comprova l’ús en aquesta vorera.',
  onlyInside:
    'El horario lleva una marca especial. Falta confirmar el uso fuera de la franja.|L’horari té una marca especial. Cal confirmar l’ús fora de la franja.',
  ticket: 'Si la señal confirma el uso, necesitas tique.|Si el senyal confirma l’ús, cal tiquet.',
  resident:
    'Confirma tu zona, la vigencia del distintivo y el pago de residente.|Confirma la teva zona, la vigència del distintiu i el pagament de resident.',
  exclusive: 'Reserva para residentes de esta zona.|Reserva per a residents d’aquesta zona.',
  loadingOnly: 'Reserva DUM para carga y descarga.|Reserva DUM per a càrrega i descàrrega.',
  loadingVehicle:
    'Comprueba que el vehículo esté admitido en la reserva DUM.|Comprova que el vehicle estigui admès a la reserva DUM.',
  loadingActivity:
    'Se requiere una operación de carga o descarga.|Cal fer una operació de càrrega o descàrrega.',
  loadingPermit: 'Falta declarar la autorización DUM.|Falta declarar l’autorització DUM.',
  validate:
    'Comprueba el máximo y valida la operación DUM.|Comprova el màxim i valida l’operació DUM.',
  loadingLimit:
    'Se supera el máximo de carga y descarga.|Se supera el màxim de càrrega i descàrrega.',
  bus: 'Reserva para autobuses.|Reserva per a autobusos.',
  vh: 'Horario de Vall d’Hebron por confirmar.|Horari de la Vall d’Hebron per confirmar.',
  withdrawn:
    'Falta evidencia vigente para esta estancia.|Falta evidència vigent per a aquesta estada.',
  garage:
    'Confirma la entrada y las condiciones del parking.|Confirma l’entrada i les condicions del pàrquing.',
  free: 'Sin coste de estacionamiento|Sense cost d’estacionament',
  move: 'Retira el vehículo antes de la reserva.|Retira el vehicle abans de la reserva.',
  why: 'Por qué|Per què',
  nextWindow: 'Próxima franja con total|Propera franja amb total',
  sameDuration: 'Misma duración|Mateixa durada',
  subtotal: 'Parte calculada|Part calculada',
  firstAction: 'Primera acción|Primera acció',
  noAction: 'Sin acciones pendientes|Sense accions pendents',
  outsideUse: 'Comprueba las reservas fuera de horario.|Comprova les reserves fora d’horari.',
  shortStayChoice: '¿Y si salgo 15 min antes?|I si surto 15 min abans?',
  shiftChoice: '¿Y si llego 15 min después?|I si arribo 15 min després?',
  extension: '¿Y si me quedo 30 min más?|I si em quedo 30 min més?',
  tonight: 'Esta noche|Aquesta nit',
  tomorrow: 'Hasta mañana a las 8|Fins demà a les 8',
  timeZone:
    'Hora de Barcelona. Los ajustes cambian solo la salida.|Hora de Barcelona. Els ajustos només canvien la sortida.',
  earlier: 'Adelantar 15 min la llegada y la salida|Avança 15 min l’arribada i la sortida',
  later: 'Retrasar 15 min la llegada y la salida|Endarrereix 15 min l’arribada i la sortida',
  shorter: 'Salir 15 min antes|Surt 15 min abans',
  longer: 'Salir 15 min después|Surt 15 min després',
  minusMinute: 'Salir un minuto antes|Surt un minut abans',
  plusMinute: 'Salir un minuto después|Surt un minut després',
  noResidence: 'Sin derecho de residente|Sense dret de resident',
  ownZone: 'En mi zona de residente|A la meva zona de resident',
  otherZone: 'Fuera de mi zona de residente|Fora de la meva zona de resident',
  residence: 'Residente del AREA|Resident de l’AREA',
  residenceHelp:
    'Comprueba los límites de tu zona en cada tramo.|Comprova els límits de la teva zona a cada tram.',
  loadingGoods:
    'Realizo una operación de carga o descarga.|Faig una operació de càrrega o descàrrega.',
  reminderEdit: 'Editar estancia guardada|Edita l’estada desada',
  noRefresh:
    'No se ha podido actualizar el horario. Solo queda el aviso de salida.|No s’ha pogut actualitzar l’horari. Només queda l’avís de sortida.',
  simulation: 'Simulación|Simulació',
  updated: 'Hay una versión nueva de ParkAgent.|Hi ha una versió nova de ParkAgent.',
  reload: 'Recargar|Torna a carregar',
  retry: 'Reintentar|Torna-ho a provar',
  offline:
    'Sin conexión. Las consultas necesitan acceso al servidor.|Sense connexió. Les consultes necessiten accés al servidor.',
  offHours: 'Fuera de horario|Fora d’horari',
  nearest: 'Más cerca|Més a prop',
  cheapest: 'Más barato|Més barat',
  inside: 'En horario publicado|En horari publicat',
  timingLimit: 'Excede el límite del cálculo|Supera el límit del càlcul',
  timingUnknown: 'Horario por confirmar|Horari per confirmar',
  limitChange: 'Límite del cálculo|Límit del càlcul',
  startChange: 'Empieza el horario publicado|Comença l’horari publicat',
  checkChange: 'Cambia la cobertura del horario|Canvia la cobertura de l’horari',
  endChange: 'Termina el horario publicado|Acaba l’horari publicat',
  alt: 'Ver alternativas para toda la estancia|Veure alternatives per a tota l’estada',
  expandRadius: 'Ampliar a |Amplia a ',
  freeCheck:
    'Solo la tasa AREA. Permiso y plaza sin confirmar.|Només la taxa AREA. Permís i plaça sense confirmar.',
  checkNearby:
    'Hay dudas sobre el horario de una señal cercana. Comprueba el cartel de esta acera.|Hi ha dubtes sobre l’horari d’un senyal proper. Comprova el cartell d’aquesta vorera.',
  checkInventory:
    'Inventario sin contrastar para esta fecha. Comprueba la señal.|Inventari sense contrastar per a aquesta data. Comprova el senyal.',
  inventoryReview: 'Inventario pendiente de contraste|Inventari pendent de contrast',
  taxReview: 'Tarifa en revisión|Tarifa en revisió',
  checkTax:
    'La tarifa está en revisión. Comprueba el importe en el parquímetro.|La tarifa està en revisió. Comprova l’import al parquímetre.',
  freeScope:
    'Tasa AREA según horario · Sin plaza garantizada|Taxa AREA segons horari · Sense plaça garantida',
  freeSign:
    'Permiso sin confirmar. Comprueba las reservas.|Permís sense confirmar. Comprova les reserves.',
  noAssumption:
    'Fuera de horario también puede haber reservas. Comprueba el permiso en la señal.|Fora d’horari també hi pot haver reserves. Comprova el permís al senyal.',
  walkEstimate:
    'Según el callejero, a 75 m/min. Comprueba accesos y cruces.|Segons el plànol, a 75 m/min. Comprova accessos i encreuaments.',
  changeAlert:
    'Se acerca un cambio de horario o el límite del cálculo. Comprueba la señal.|S’acosta un canvi d’horari o el límit del càlcul. Comprova el senyal.',
  addCalendar: 'Descargar aviso para el calendario|Descarrega un avís per al calendari',
  invalidPrice:
    'Indica un importe positivo y minutos enteros de 1 a 1440. El mínimo puede ser cero.|Indica un import positiu i minuts enters d’1 a 1440. El mínim pot ser zero.',
  manual: 'Calcular con el precio del cartel|Calcula amb el preu del cartell',
  verifySign: 'Permiso sin confirmar|Permís sense confirmar',
  verifyHours: 'Confirma el horario|Confirma l’horari',
  deliveryCar:
    'Voy en turismo. Usar su tarifa general en calle y parking.|Vaig en turisme. Fes servir la tarifa general al carrer i al pàrquing.',
  P: 'Parking|Pàrquing',
  L: 'Libre según inventario|Lliure segons inventari',
  lotsNote:
    'B07 · «Estacionament lliure» en el inventario municipal. Comprueba si puedes aparcar gratis en esta plaza.|B07 · «Estacionament lliure» a l’inventari municipal. Comprova si pots aparcar gratis en aquesta plaça.',
  lotsOffer: 'Ver indicios de «Estacionament lliure»|Veure indicis d’«Estacionament lliure»',
  street: 'Calle|Carrer',
  near: 'Cercanía|Proximitat',
  byPrice: 'Precio|Preu',
  order: 'Ordenar por|Ordena per',
  update: 'Recalcular estancia|Recalcula l’estada',
  height: 'Altura del vehículo en cm (opcional)|Alçada del vehicle en cm (opcional)',
  heightLimit: 'Supera una altura publicada|Supera una alçada publicada',
  entryClosed: 'Cerrado al llegar|Tancat en arribar',
  exitClosed: 'Cerrado al salir|Tancat en sortir',
  checkRotation: 'Rotación sin verificar|Rotació sense verificar',
  rotation: 'Rotación|Rotació',
  vehicleRate: 'Vehículo por comprobar|Vehicle per comprovar',
  noRate: 'Sin tarifa verificable|Sense tarifa verificable',
  noTotal: 'Sin total|Sense total',
  calendar: 'Calendario por verificar|Calendari per verificar',
  reserved: 'Uso reservado|Ús reservat',
  partial: 'Falta cubrir la estancia|Falta cobrir l’estada',
  overnight: 'Pernocta sin confirmar|Pernoctació sense confirmar',
  overLimit: 'Supera el límite del cálculo|Supera el límit del càlcul',
  publishedHour: 'Hora publicada|Hora publicada',
  perMinute: 'Estimación por minuto|Estimació per minut',
  ordinary: 'Tarifa ordinaria del AREA|Tarifa ordinària de l’AREA',
  estimate: 'Estimación con tarifa ordinaria|Estimació amb tarifa ordinària',
  streetWarning:
    'Cálculo sin episodio de contaminación. Consulta el parquímetro.|Càlcul sense episodi de contaminació. Consulta el parquímetre.',
  season: 'Cambio de temporada por verificar|Canvi de temporada per verificar',
  shortStay: 'Estancia demasiado breve para estimar|Estada massa curta per estimar',
  beforeRate: 'Fecha anterior a la ordenanza|Data anterior a l’ordenança',
  holiday: 'Festivo sin tarifa confirmada|Festiu sense tarifa confirmada',
  unassignedRate: 'Tarifa sin vehículo identificado|Tarifa sense vehicle identificat',
  excluded: 'Descartadas para esta estancia|Descartades per a aquesta estada',
  unconfirmed: 'Por confirmar|Per confirmar',
  priceGroup: 'Con precio|Amb preu',
  straight: 'En línea recta|En línia recta',
  choose: 'Elige el destino|Tria la destinació',
  outsideCity:
    'Fuera de Barcelona. Comprueba el orden latitud, longitud.|Fora de Barcelona. Comprova l’ordre latitud, longitud.',
  opaque:
    'El enlace no revela el destino. Pega una dirección, coordenadas o un enlace largo, o elige en el mapa.|L’enllaç no mostra la destinació. Enganxa una adreça, coordenades o un enllaç llarg, o tria al mapa.',
  copy: 'Copiar ubicación|Copia la ubicació',
  copied: 'Ubicación copiada|Ubicació copiada',
  navigate: 'Ir con…|Ves-hi amb…',
  walk: 'A pie al destino|A peu a la destinació',
  returnCar: 'Volver al vehículo|Torna al vehicle',
  Apple: 'Mapas de Apple|Mapes d’Apple',
  entrance: 'Entrada de vehículos|Entrada de vehicles',
  centerOnly:
    'Punto del recinto. Comprueba la entrada de vehículos.|Punt del recinte. Comprova l’entrada de vehicles.',
  streetOnly:
    'Punto aproximado del tramo. Confirma la acera.|Punt aproximat del tram. Confirma la vorera.',
  parkingHours: 'Horario del recinto|Horari del recinte',
  open: 'Abierto según ficha|Obert segons fitxa',
  closed: 'Cerrado según ficha|Tancat segons fitxa',
  noExit: 'Salida peatonal sin localizar|Sortida de vianants sense localitzar',
  priceDetails: 'Cómo se ha calculado|Com s’ha calculat',
  owner: 'Titularidad|Titularitat',
  '0010201002': 'Privada',
  '0010201003': 'Mixta',
  '0010201001': 'Pública',
  '0010203001001001': 'Municipal',
  municipal: 'Ficha municipal|Fitxa municipal',
  capacity: 'Capacidad|Capacitat',
  height_cm: 'Altura|Alçada',
  rate: 'Precios con distinto alcance|Preus amb abast diferent',
  rounding: 'Precio por hora y por minuto|Preu per hora i per minut',
  location: 'Ubicación por revisar|Ubicació per revisar',

  reported: 'Aviso sin verificar|Avís sense verificar',
  report_temporary: 'Posible restricción temporal|Possible restricció temporal',
  report_missing: 'Señal ausente|Senyal absent',
  report_side: 'Acera incorrecta|Vorera incorrecta',
  report_space: 'Plaza inexistente|Plaça inexistent',
  report_schedule: 'Horario distinto|Horari diferent',
  report_tariff: 'Tarifa distinta|Tarifa diferent',
  conflict: 'Horarios en conflicto|Horaris en conflicte',
  unreadable: 'Horario por verificar|Horari per verificar',
  outside: 'Fuera del horario publicado|Fora de l’horari publicat',
  overlaps: 'Coincide con horario publicado|Coincideix amb l’horari publicat',
  noDUM: 'Sin autorización declarada|Sense autorització declarada',
  explore: 'Explorar|Explora',
  session: 'Mi aparcamiento|El meu aparcament',
  community: 'Comunidad|Comunitat',
  simulate: 'Simulador',
  pilot: 'Piloto local|Pilot local',
  review: 'Revisión interna|Revisió interna',
  mapHelp:
    'Mapa de Barcelona. Flechas para desplazarte, + y − para acercar o alejar y Enter para elegir destino.|Mapa de Barcelona. Fletxes per desplaçar-te, + i − per apropar o allunyar i Enter per triar destinació.',
  zoomIn: 'Acercar|Apropa',
  zoomOut: 'Alejar|Allunya',
  center: 'Centrar destino|Centra la destinació',
  here: 'Buscar en esta zona|Cerca en aquesta zona',
  credits: 'Datos del mapa|Dades del mapa',
  loading: 'Preparando el mapa de Barcelona…|Preparant el mapa de Barcelona…',
  heading: '¿Adónde vas?|On vas?',
  destination: 'Dirección, barrio o enlace|Adreça, barri o enllaç',
  pasteHelp:
    'Pega una dirección o un enlace de Waze, Google Maps o Mapas de Apple.|Enganxa una adreça o un enllaç de Waze, Google Maps o Mapes d’Apple.',
  locate: 'Usar mi ubicación|Fes servir la meva ubicació',
  arrival: 'Llegada|Arribada',
  departure: 'Salida|Sortida',
  now: 'Ahora|Ara',
  find: 'Comparar|Compara',
  radius: 'Radio de búsqueda|Radi de cerca',
  list: 'Ampliar lista|Amplia la llista',
  reduceList: 'Reducir lista|Redueix la llista',
  scope:
    'Distancias en línea recta · Sin plaza garantizada|Distàncies en línia recta · Sense plaça garantida',
  profile: 'Uso del vehículo|Ús del vehicle',
  vehicle: 'Mi vehículo|El meu vehicle',
  visitor: 'Visitante|Visitant',
  delivery: 'Reparto|Repartiment',
  badge: 'Distintivo ambiental|Distintiu ambiental',
  none: 'Sin distintivo|Sense distintiu',
  authorized: 'Tengo autorización DUM.|Tinc autorització DUM.',
  remember: 'Recordar el perfil en este navegador|Recorda el perfil en aquest navegador',
  apply: 'Aplicar perfil|Aplica el perfil',
  close: 'Cerrar|Tanca',
  all: 'Todas|Totes',
  VM: 'Verde|Verda',
  AZL: 'Azul|Blava',
  DUM: 'DUM',
  VR: 'Residentes|Residents',
  BUS: 'Bus',
  unknown: 'Permiso sin confirmar|Permís sense confirmar',
  out_of_coverage: 'Sin cobertura|Sense cobertura',
  prohibited: 'Estancia incompatible|Estada incompatible',
  conditional: 'Requiere una acción|Requereix una acció',
  compatible_known_rules: 'Estancia compatible|Estada compatible',
  dst: 'Esa hora se repite o no existe por el cambio horario. Elige otra hora.|Aquesta hora es repeteix o no existeix pel canvi horari. Tria una altra hora.',
  duration:
    'La salida debe ser posterior a la llegada y la estancia no puede superar 168 horas.|La sortida ha de ser posterior a l’arribada i l’estada no pot superar les 168 hores.',
  date: 'Comprueba las fechas y horas de Barcelona.|Comprova les dates i hores de Barcelona.',
  stale:
    'Los datos han cambiado. Recarga la página.|Les dades han canviat. Torna a carregar la pàgina.',
  error:
    'No se pudo consultar ParkAgent. Comprueba la conexión y vuelve a intentarlo.|No s’ha pogut consultar ParkAgent. Comprova la connexió i torna-ho a provar.',
  back: 'Volver al mapa|Torna al mapa',
  results: 'Opciones|Opcions',
  noMatch:
    'No hay coincidencias. Prueba con la calle sin número o elige un punto del mapa.|Cap coincidència. Prova amb el carrer sense número o tria un punt del mapa.',
  noResults:
    'No hay opciones para esta búsqueda. Amplía el radio o cambia de zona.|No hi ha opcions per a aquesta cerca. Amplia el radi o canvia de zona.',
  geoError:
    'No hemos podido localizarte en Barcelona. Elige el destino en el mapa.|No t’hem pogut localitzar a Barcelona. Tria la destinació al mapa.',
  point: 'Punto del mapa|Punt del mapa',
  myLocation: 'Mi ubicación|La meva ubicació',
  work: 'Obra cercana|Obra propera',
  dispute: 'En revisión|En revisió',
  area: 'Barrio|Barri',
  approx: 'Tramo de calle aproximado|Tram de carrer aproximat',
  safety:
    'Comprueba las marcas y restricciones temporales de esta acera.|Comprova les marques i restriccions temporals d’aquesta vorera.',
  cost: 'Coste estimado|Cost estimat',
  unknownCost: 'Sin calcular|Sense calcular',
  limit: 'Límite del cálculo|Límit del càlcul',
  unknownLimit: 'Sin verificar|Sense verificar',
  occupancy: 'Ocupación|Ocupació',
  unknownOccupancy: 'Desconocida|Desconeguda',
  side: 'Acera|Vorera',
  even: 'Pares|Parells',
  odd: 'Impares|Senars',
  unsure: 'Sin identificar|Sense identificar',
  stay: 'Tu estancia|La teva estada',
  source: 'Horarios publicados|Horaris publicats',
  changes: 'Cambios dentro de tu estancia|Canvis durant l’estada',
  identify: 'He aparcado aquí|He aparcat aquí',
  report: 'Avisar de un cambio|Avisa d’un canvi',
  check: 'Comprobar la señal|Comprova el senyal',
  compare: 'Comparar discrepancias|Compara discrepàncies',
  latest: 'Referencia posterior|Referència posterior',
  around: 'En el entorno|A l’entorn',
  evidence: 'Fuentes y fechas|Fonts i dates',
  format: 'Texto sin interpretar|Text sense interpretar',
  noOverlap:
    'Sin coincidencia horaria. No implica gratuidad ni permiso.|Sense coincidència horària. No implica gratuïtat ni permís.',
  overlap: 'Franjas que coinciden con la estancia|Franges que coincideixen amb l’estada',
  notValid:
    'Estas franjas semanales no confirman vigencia ni excepciones. El cálculo comprueba el calendario aparte.|Aquestes franges setmanals no confirmen vigència ni excepcions. El càlcul comprova el calendari a part.',
  pause: 'Barrio suspendido para revisión|Barri suspès per revisió',
  fiction: 'Ejemplo ficticio, sin validez en la calle.|Exemple fictici, sense validesa al carrer.',
  pay: 'Pago con pausa|Pagament amb pausa',
  night: 'Estancia nocturna|Estada nocturna',
  loadingExample: 'Carga y descarga|Càrrega i descàrrega',
  calculate: 'Calcular ejemplo|Calcula l’exemple',
  EXPLICIT_FREE_USE: 'Gratuidad explícita|Gratuïtat explícita',
  LOADING_ONLY: 'Reservado para reparto autorizado|Reservat a repartiment autoritzat',
  LOADING_VALIDATION: 'Valida la operación de carga|Valida l’operació de càrrega',
  TICKET_REQUIRED: 'Necesitas tique|Cal un tiquet',
  TARIFF_UNKNOWN: 'Tarifa sin determinar|Tarifa sense determinar',
  DURATION_EXCEEDED: 'Límite de tiempo superado|Límit de temps superat',
  NO_EFFECTIVE_RULE: 'Sin regla aplicable|Sense regla aplicable',
  CALENDAR_INCOMPLETE: 'Falta el calendario|Falta el calendari',
  noSession:
    'Todavía no has guardado dónde has aparcado. Elige una opción en el mapa para empezar.|Encara no has desat on has aparcat. Tria una opció al mapa per començar.',
  until: 'Salida prevista|Sortida prevista',
  reminder: 'Avisarme con este margen|Avisa’m amb aquest marge',
  finish: 'He movido el vehículo|He mogut el vehicle',
  remaining: 'Tiempo restante|Temps restant',
  ended: 'Hora de salida alcanzada|Hora de sortida assolida',
  alert:
    'Se acerca la salida prevista. Comprueba la señal.|S’acosta la sortida prevista. Comprova el senyal.',
  local:
    'Guardado en este navegador. El aviso solo aparece con la web abierta. La hora prevista no acredita el tiempo permitido.|Desat en aquest navegador. L’avís només apareix amb el web obert. L’hora prevista no acredita el temps permès.',
  storage: 'No se ha podido guardar en este navegador.|No s’ha pogut desar en aquest navegador.',
  view: 'Ver ficha|Veure fitxa',
  showMore: 'Mostrar más|Mostra’n més',
};
export function translate(key, catalan) {
  const v = (words[key] || key).split('|');
  return catalan && v.length > 1 ? v[1] : v[0];
}
export const t = (key) => translate(key, ca);
const paths = {
  moon: 'M20 14A9 9 0 0 1 10 4a9 9 0 1 0 10 10Z',
  check: 'M4 13l5 5L20 6',
  alert: 'M12 3 2 21h20L12 3z M12 9v5m0 3v.2',
  coin: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0 M15 8a4.5 4.5 0 1 0 0 8 M7 11h6m-6 2h6',
  walk: 'M15 4a1.6 1.6 0 1 1-3.2 0A1.6 1.6 0 0 1 15 4 M5 13l1-4 6-2 4 5 4 1 M12 7l-2 7 5 2 1 6 M10 14l-2 5-4 2',
  map: 'M3 5l6-3 6 3 6-3v17l-6 3-6-3-6 3z M9 2v17 M15 5v17',
  car: 'M3 13l3-7h12l3 7v6H3z M3 13h18 M6 16h2 M16 16h2 M5 19v2 M19 19v2',
  van: 'M2 17V5h12v12H9 M14 9h4l4 5v3h-2 M14 17h1 M8 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0 M20 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  users:
    'M14 20v-1a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v1 M12 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M16 4a3 3 0 0 1 0 6 M17 14a5 5 0 0 1 5 5v1',
  clock: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M12 7v5l3 2',
  globe: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M3 12h18 M12 3q-8 9 0 18 8-9 0-18',
  settings:
    'M3 6h12m4 0h2M3 12h3m4 0h11M3 18h10m4 0h4 M19 6a2 2 0 1 1-4 0 2 2 0 0 1 4 0 M10 12a2 2 0 1 1-4 0 2 2 0 0 1 4 0 M17 18a2 2 0 1 1-4 0 2 2 0 0 1 4 0',
  plus: 'M5 12h14 M12 5v14',
  minus: 'M5 12h14',
  focus: 'M3 9V4h5 M16 4h5v5 M3 15v5h5 M16 20h5v-5 M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  search: 'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0 M16 16l5 5',
  locate: 'M3 10l18-7-7 18-3-8z',
  info: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M12 11v5 M12 7v.5',
  x: 'M5 5l14 14 M19 5L5 19',
  back: 'M20 12H4 M11 5l-7 7 7 7',
  up: 'M5 15l7-7 7 7',
  next: 'M9 5l7 7-7 7',
  pin: 'M19 10c0 5-7 12-7 12S5 15 5 10a7 7 0 1 1 14 0 M14 10a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
};
export function icon(name) {
  const ns = 'http://www.w3.org/2000/svg',
    svg = document.createElementNS(ns, 'svg'),
    path = document.createElementNS(ns, 'path');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  path.setAttribute('d', paths[name]);
  svg.append(path);
  return svg;
}
export function localize() {
  ca = get('lang') === 'ca';
  document.documentElement.lang = ca ? 'ca' : 'es';
  for (const e of document.querySelectorAll('[data-t]')) e.textContent = t(e.dataset.t);
  for (const e of document.querySelectorAll('[data-icon]')) {
    e.querySelector(':scope > svg')?.remove();
    e.prepend(icon(e.dataset.icon));
  }
  for (const e of document.querySelectorAll('[data-tip]')) {
    e.title = t(e.dataset.tip);
    e.setAttribute('aria-label', e.title);
  }
}
