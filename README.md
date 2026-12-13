# With You 1.1.0

La versión para sustentación incluye el código de la aplicación Flutter y su compilación web, el servidor FastAPI, una base local SQLite que se crea al arrancar y cuatro identidades ficticias. Funciona en un equipo. No envía avisos a autoridades ni a teléfonos reales.

## Arrancar en Windows

1. Descomprima el ZIP completo en una carpeta corta con permiso de escritura, por ejemplo C:\WithYou. Entre a la carpeta withyou. No ejecute archivos dentro del ZIP.
2. Instale Python de 64 bits, de 3.11 a 3.13. La versión comprobada es 3.12. Abra INICIAR.cmd. También puede ejecutar python scripts/install.py --open desde esa carpeta.
3. Espere mientras se crea el entorno virtual y se instalan las dependencias. La primera vez requiere Internet. Mantenga abierta la consola. La interfaz se abre en http://127.0.0.1:8080/ y la documentación HTTP en http://127.0.0.1:8000/docs.
4. Abra .local/ACCESO_DEMO.txt en su equipo. Use andres@example.com con la contraseña generada para el laboratorio. Para ver el rol de contacto abra mama@example.com en una ventana privada. Una cuenta nueva no tiene permiso de simulación.
5. Detenga el servidor con Ctrl+C. Para volver a abrirlo use el mismo comando. Conserve juntos la configuración privada y la base de datos. Evite sincronizar o enviar la carpeta .local.

En macOS o Linux ejecute python3 scripts/install.py --open o sh iniciar.sh. Si el sistema separa el módulo venv, instálelo con el gestor de paquetes de su distribución. Para iniciar únicamente la API use la opción --api-only. El asistente se limita a las interfaces de bucle local.

## Recorrido de tres minutos

- En Inicio, permita la ubicación únicamente en el laboratorio o cree el punto sintético descrito en docs/Operacion.md. Pulse Simular sismo. Compruebe la etiqueta de simulacro y el contador. Responda Estoy a salvo.
- Para verificar la privacidad abra dos perfiles de navegador independientes. Mamá solicita una verificación desde Personas. Amiga confirma en Casos. Andrés puede revocar el permiso en Perfil. Una solicitud sola no concede acceso con la política de la demostración.
- El contacto dispone de una bandeja dentro de With You. Un aviso leído en la aplicación no acredita entrega por FCM o SMS.

## Reproducción y estructura

- backend contiene FastAPI, SQLAlchemy, migraciones y las pruebas. Desde backend, con el entorno activado, ejecute python -m pytest tests -q --cov=app. Los datos de las pruebas se aíslan en una base temporal.
- mobile incluye el cliente y las plataformas. web contiene la compilación lista para servir. En mobile use Flutter 3.29.3 y Dart 3.7.2, ejecute flutter pub get, flutter analyze y flutter test. Para compilar ejecute flutter build web --release --no-web-resources-cdn --pwa-strategy=none. Actualice la carpeta web de la raíz con el contenido completo de mobile/build/web tras recompilar.
- Desde la raíz y con el servidor detenido ejecute python scripts/validar_http.py con el entorno activado. El script crea otra base temporal y devuelve las mediciones en JSON. scripts/failover.py necesita el ejecutable Nginx. scripts/fuentes_publicas.py solo consulta fuentes remotas de lectura.
- La colección postman/WithYou.postman_collection.json se importa en Postman. Ejecute únicamente 01 Laboratorio con la API abierta. Las operaciones de 02 Catálogo manual requieren variables y decisiones explícitas. El archivo openapi.json y los documentos API.md y Diccionario.md describen el contrato real.
- docs/Operacion.md incluye el arranque alternativo con Docker, configuración, errores y recuperación. docs/Usuario.md explica cada pantalla. SECURITY.md documenta las precauciones para el laboratorio.

La compilación web se ejecutó con Chromium y la API local. Android requiere SDK, emulador o equipo y permisos. iOS requiere macOS y Xcode. No se adjunta binario móvil firmado. No se dispone de credenciales de entrega externa ni de un piloto con personas.
