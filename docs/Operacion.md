# Instalación, configuración y operación

## Demostración local

El instalador crea .venv y conserva una huella de requirements.txt para evitar reinstalaciones innecesarias. El proceso abre la interfaz en 8080 y la API en 8000. La ruta /api/v1/health/ready debe devolver status ready y database ok. Si ya hay un servicio en alguno de esos puertos, detenga la otra copia del laboratorio antes de iniciar. Evite abrir index.html como archivo. La geolocalización y el almacén web requieren un origen seguro o de bucle local.

Las cuatro claves se generan localmente. Para trabajar sin geolocalización real abra /docs, ejecute POST /api/v1/auth/login con la cuenta ficticia del administrador, copie solo el access_token en Authorize y ejecute POST /api/v1/checkpoints con {"latitude":4.711,"longitude":-74.072,"accuracy_m":10}. Recargue Inicio. Esta coordenada de laboratorio es sintética. La interfaz recupera el último punto y habilita el simulacro. Cierre la ventana interactiva al terminar.

En Windows el intérprete se encuentra en .venv\Scripts\python.exe y en Linux o macOS en .venv/bin/python. Si ya creó el entorno ejecute el intérprete indicado seguido de scripts/run_local.py. Para aislar otra demostración configure WITHYOU_DATA a una carpeta nueva. Un archivo .local/config.json perdido puede impedir descifrar la información existente. Haga una copia antes de cambiar el directorio.

## Flutter

El cliente lee API_BASE_URL al compilar. Para el emulador Android ejecute flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/v1. En un dispositivo conectado localmente use adb reverse tcp:8000 tcp:8000 y compile la versión de depuración apuntando a http://127.0.0.1:8000/api/v1. La excepción de tráfico HTTP se limita al manifiesto de depuración. Para un servidor fuera del equipo use HTTPS y un nombre de host autorizado.

La carpeta android se alineó con Gradle de Flutter 3.29.3. Instale JDK 17, Android SDK y las plataformas señaladas por flutter doctor -v. Revise las licencias en el equipo de desarrollo. Ejecute flutter devices y flutter build apk --debug. Si no aparece el emulador, compruebe la aceleración de virtualización, el espacio y su arranque desde Device Manager. Revise adb devices -l antes de atribuir el fallo a la API. Para iOS se conserva una plataforma preparada con descripción de permiso de ubicación en uso. Verifique en macOS el llavero, la firma y una URL HTTPS accesible. Las plataformas nativas no se ensayaron en este corte.

## Despliegue opcional con Compose

Con el laboratorio detenido genere la configuración con python scripts/init_env.py --demo. El generador impide sobrescribir un entorno ya existente. Use docker compose config --quiet, docker compose up -d --build y docker compose ps. Tras completar migrate, ejecute docker compose exec api1 python -m app.seed. Consulte solo las variables DEMO de su .env local para las cuentas ficticias. Sirva la carpeta web con python -m http.server 8080 --bind 127.0.0.1 --directory web. Nginx publica la API en 127.0.0.1:8000. Verifique /api/v1/health/ready y abra la interfaz. Para detener sin retirar los volúmenes ejecute docker compose down.

Esta composición separa dos API, migración, base, Redis, Celery worker, Beat y Nginx. No duplique Beat. En laboratorio simple el mantenimiento corre dentro de FastAPI. Fuera de laboratorio desactive ALLOW_TEST_ENDPOINTS y AUTO_CREATE_SCHEMA, use migraciones y gestione TLS, identidades y secretos antes de exponer servicios. La estructura Compose se entrega para validación adicional. La prueba de conmutación se ejecutó con dos procesos reales y Nginx en un solo host.

## Parámetros críticos

| Configuración | Referencia de laboratorio | Efecto |
|---|---|---|
| CHECKPOINT_TTL_HOURS | 24 | Vigencia por captura original. |
| INCIDENT_HOLD_HOURS | 72 | Retención acotada del punto asociado al incidente. |
| SAFETY_CHECK_TIMEOUT_SECONDS | 300 | Ventana de verificación por evento. |
| CLEANUP_INTERVAL_SECONDS | 60 | Mantenimiento local. El vencimiento y su limpieza pueden diferir. |
| WELFARE_CHECK_TTL_HOURS | 2 | Intervalo de petición de un contacto. |
| EARTHQUAKE_MIN_MAGNITUDE | 4,5 | Filtro técnico configurable, sin valor predictivo. |
| EARTHQUAKE_MAX_DISTANCE_KM | 150 | Radio de referencia para la ingesta. |
| EARTHQUAKE_MAX_AGE_MINUTES | 30 | Antigüedad máxima del evento sísmico. |
| EARTHQUAKE_CHECKPOINT_MAX_AGE_MINUTES | 60 | Antigüedad máxima del punto para exposición sísmica. |
| SGC_SOURCE | arcgis | Fuente primaria. biweekly exige validar el servicio antes de habilitarlo. |
| SGC_POLL_ENABLED | false | Consulta automática pausada. El administrador puede consultar manualmente. |
| USGS_POLL_ENABLED | false | Activa únicamente el contraste manual por administrador. |
| FCM_ENABLED | false | Canal externo inhabilitado. La bandeja local sigue operativa. |

## Recuperación y diagnóstico

Detenga el laboratorio. Copie la base, los archivos auxiliares SQLite si existen y la configuración privada en un respaldo protegido. Restrinja por separado el acceso a las claves. Restaure en otra carpeta con WITHYOU_DATA, nunca encima de la copia original. Compruebe integridad, relaciones, autenticación y lectura de un punto sintético. La prueba validar_http.py hace una copia SQLite, restaura una segunda base y compara contenido de las 20 tablas. No cubre recuperación interregional. En PostgreSQL prepare una copia con pg_dump en formato personalizado y ensaye pg_restore en una base vacía aislada antes de cualquier corte.

Un 404 en último punto antes de guardar es normal. Para un 403 de ubicación compruebe aceptación, voto, política, vigencia y destinatario. Un 502 al consultar una fuente exige revisar conectividad, formato y última consulta correcta. Una colección vacía significa cero coincidencias en la consulta. No prueba ausencia de fenómenos. Un 409 al activar SOS o modo seguridad exige consultar y resolver la sesión activa.

## Avisos externos

Para validar FCM se requiere un proyecto autorizado, credencial de servicio montada fuera del árbol, FIREBASE_CREDENTIALS_PATH y registro del dispositivo. El cliente distribuido usa la bandeja HTTP y no incorpora el SDK receptor de mensajería remota. Un piloto debe integrar dicho SDK, permisos del sistema, renovación de tokens y, en iOS, configuración APNs. Medir con dos dispositivos en primer plano, segundo plano, aplicación cerrada y cierre forzado. Separar registro, aceptación del proveedor, entrega y lectura. La prueba con proveedor sustituido valida uno o tres intentos y nunca se contabiliza como recepción real.
