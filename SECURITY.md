# Privacidad y preparación de un piloto

Este laboratorio trabaja con adultos ficticios y escucha en bucle local. Es inadecuado para operar emergencias reales. La interfaz conserva una sesión en flutter_secure_storage. En web se confía también en la seguridad del navegador y del origen. La API verifica identidad, vínculo, propósito y vigencia. La posición exacta usa Fernet, mientras la celda aproximada, las relaciones y las fechas son datos sensibles que requieren protección adicional en el disco y en los respaldos.

## Gestión de secretos

No incluya en Git ni en la entrega la carpeta .local, .env, certificados, credenciales de proveedor o volcados. Si algún secreto se compartió anteriormente, el responsable debe invalidarlo en origen, revisar dependencias y comprobar que los consumidores obtengan nuevas credenciales. La exclusión de archivos de esta versión no acredita rotación del historial.

Para una rotación de la clave de campos, suspenda escrituras, genere un respaldo verificable y mantenga bajo custodia la clave anterior. Pruebe en una copia aislada el descifrado con la clave antigua y el cifrado con la nueva. Compare conteos y lectura antes de cambiar la configuración. Si falla, vuelva de forma conjunta a datos y clave anteriores. El MVP no incluye un mecanismo automático de recifrado. Nunca reemplace esa clave directamente en una base poblada. Cambiar la clave de firma invalida tokens firmados y exige gestionar además las sesiones de renovación. El plan de piloto requiere un gestor de secretos y registros administrativos segregados.

## Controles pendientes antes de exposición pública

Verificar titularidad de correo y mayoría de edad, implantar límites de abuso, revisar ciclos de consentimiento, protección del almacenamiento y de los metadatos, someter el tratamiento a revisión jurídica, definir retirada y supresión, validar accesibilidad con usuarios, probar concurrencia de entregas y restauración PostgreSQL y cerrar la mensajería nativa. Los votos y la participación voluntaria no acreditan por sí mismos una ubicación ni una identidad.
