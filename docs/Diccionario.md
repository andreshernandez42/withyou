# Modelo de datos y diccionario

Generado desde el metadato SQLAlchemy de la versión 1.1.0. La clave primaria se identifica con PK y la referencia externa con FK. Las fechas operativas se tratan en UTC. Los registros se crean con identificadores de texto.

## emergency_events

Origen, identificador externo, fecha, geometría y marca de prueba.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| external_id | VARCHAR(160) | No | Índice |
| source | VARCHAR(80) | Sí | Índice |
| type | VARCHAR(60) | Sí | Índice |
| status | VARCHAR(30) | Sí | Índice |
| severity | VARCHAR(30) | Sí | — |
| certainty | VARCHAR(30) | Sí | — |
| urgency | VARCHAR(30) | Sí | — |
| latitude | FLOAT | No | — |
| longitude | FLOAT | No | — |
| radius_km | FLOAT | No | — |
| magnitude | FLOAT | No | — |
| depth_km | FLOAT | No | — |
| area_geojson | TEXT | No | — |
| is_test | BOOLEAN | Sí | Índice |
| starts_at | DATETIME | Sí | — |
| ends_at | DATETIME | No | — |
| received_at | DATETIME | Sí | — |
| raw_payload | TEXT | No | — |
| created_at | DATETIME | Sí | — |

## official_source_syncs

Estado persistente del proceso de consulta de fuentes.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| source | VARCHAR(80) | Sí | Índice |
| status | VARCHAR(40) | Sí | — |
| last_success_at | DATETIME | No | — |
| last_cutoff_date | VARCHAR(120) | No | — |
| records_count | INTEGER | No | — |
| details | TEXT | No | — |

## users

Identidad y preferencias del adulto. El correo vincula invitaciones.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| full_name | VARCHAR(160) | Sí | — |
| email | VARCHAR(254) | Sí | Único, Índice |
| password_hash | TEXT | Sí | — |
| role | VARCHAR(20) | Sí | Índice |
| is_minor | BOOLEAN | Sí | — |
| community_opt_in | BOOLEAN | Sí | — |
| locale | VARCHAR(10) | Sí | — |
| status | VARCHAR(30) | Sí | Índice |
| created_at | DATETIME | Sí | — |
| updated_at | DATETIME | Sí | — |

## audit_logs

Acción, actor, recurso, decisión y razón de auditoría.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| actor_user_id | VARCHAR(36) | No | FK → users.id, Índice |
| action | VARCHAR(120) | Sí | Índice |
| resource_type | VARCHAR(80) | No | — |
| resource_id | VARCHAR(60) | No | — |
| result | VARCHAR(30) | Sí | — |
| reason | TEXT | No | — |
| metadata_json | TEXT | No | — |
| created_at | DATETIME | Sí | Índice |

## consent_policies

Preferencias que gobiernan el acceso a ubicaciones.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| user_id | VARCHAR(36) | Sí | FK → users.id, Índice |
| name | VARCHAR(120) | Sí | — |
| event_type | VARCHAR(60) | Sí | — |
| requires_official_event | BOOLEAN | Sí | — |
| quorum_required | INTEGER | Sí | — |
| allow_coarse_location | BOOLEAN | Sí | — |
| allow_exact_location | BOOLEAN | Sí | — |
| allow_recent_route | BOOLEAN | Sí | — |
| allow_community_check | BOOLEAN | Sí | — |
| release_on_official_event_no_response | BOOLEAN | Sí | — |
| release_after_quorum | BOOLEAN | Sí | — |
| access_ttl_minutes | INTEGER | Sí | — |
| active | BOOLEAN | Sí | — |
| created_at | DATETIME | Sí | — |

## devices

Dispositivo habilitado y referencia de entrega, si se registra.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| user_id | VARCHAR(36) | Sí | FK → users.id, Índice |
| device_uid | VARCHAR(160) | Sí | Índice |
| platform | VARCHAR(30) | Sí | — |
| device_name | VARCHAR(120) | Sí | — |
| push_token | TEXT | No | — |
| active | BOOLEAN | Sí | — |
| last_seen_at | DATETIME | Sí | — |

## experiment_runs

Metadatos de una corrida experimental.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| user_id | VARCHAR(36) | No | FK → users.id, Índice |
| experiment_type | VARCHAR(60) | Sí | Índice |
| scenario | VARCHAR(120) | Sí | — |
| parameters_json | TEXT | No | — |
| metrics_json | TEXT | No | — |
| notes | TEXT | No | — |
| created_at | DATETIME | Sí | — |

## location_access_grants

Permiso temporal acotado a contexto y destinatario.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| subject_user_id | VARCHAR(36) | Sí | FK → users.id, Índice |
| grantee_user_id | VARCHAR(36) | Sí | FK → users.id, Índice |
| level | VARCHAR(20) | Sí | — |
| reason | VARCHAR(160) | Sí | — |
| source_type | VARCHAR(40) | Sí | — |
| source_id | VARCHAR(36) | No | Índice |
| expires_at | DATETIME | Sí | Índice |
| revoked_at | DATETIME | No | — |
| created_at | DATETIME | Sí | — |

## notifications

Bandeja del receptor, estado de canal y lectura.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| user_id | VARCHAR(36) | Sí | FK → users.id, Índice |
| type | VARCHAR(60) | Sí | Índice |
| title | VARCHAR(200) | Sí | — |
| body | TEXT | Sí | — |
| channel | VARCHAR(30) | Sí | — |
| status | VARCHAR(30) | Sí | Índice |
| metadata_json | TEXT | No | — |
| delivery_attempts | INTEGER | Sí | — |
| last_error | TEXT | No | — |
| created_at | DATETIME | Sí | — |
| sent_at | DATETIME | No | — |
| read_at | DATETIME | No | — |

## personal_safety_sessions

Modo de seguridad, contactos elegidos y fin del intervalo de muestreo.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| user_id | VARCHAR(36) | Sí | FK → users.id, Índice |
| status | VARCHAR(40) | Sí | Índice |
| silent | BOOLEAN | Sí | — |
| started_at | DATETIME | Sí | — |
| ended_at | DATETIME | No | — |
| sampling_boost_until | DATETIME | No | — |
| notify_contacts_json | TEXT | No | — |

## refresh_sessions

Rotación de sesión. Solo se conserva la huella del token.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| user_id | VARCHAR(36) | Sí | FK → users.id, Índice |
| token_hash | VARCHAR(64) | Sí | Único, Índice |
| expires_at | DATETIME | Sí | Índice |
| revoked_at | DATETIME | No | — |
| created_at | DATETIME | Sí | — |

## trusted_contacts

Vínculo dirigido entre titular y contacto. La aceptación habilita permisos independientes.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| owner_user_id | VARCHAR(36) | Sí | FK → users.id, Índice |
| contact_user_id | VARCHAR(36) | No | FK → users.id, Índice |
| contact_name | VARCHAR(160) | Sí | — |
| contact_email | VARCHAR(254) | Sí | — |
| status | VARCHAR(30) | Sí | Índice |
| can_receive_sos | BOOLEAN | Sí | — |
| can_view_checkpoint | BOOLEAN | Sí | — |
| can_request_welfare | BOOLEAN | Sí | — |
| quorum_weight | INTEGER | Sí | — |
| created_at | DATETIME | Sí | — |
| revoked_at | DATETIME | No | — |

## checkpoints

Posición exacta cifrada, celda aproximada y datos de vigencia.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| user_id | VARCHAR(36) | Sí | FK → users.id, Índice |
| device_id | VARCHAR(36) | No | FK → devices.id |
| created_at | DATETIME | Sí | Índice |
| synced_at | DATETIME | Sí | — |
| encrypted_location | TEXT | Sí | — |
| coarse_lat | FLOAT | Sí | — |
| coarse_lon | FLOAT | Sí | — |
| accuracy_m | FLOAT | No | — |
| battery_pct | FLOAT | No | — |
| network_type | VARCHAR(40) | No | — |
| movement_state | VARCHAR(40) | No | — |
| expires_at | DATETIME | Sí | Índice |
| incident_hold | BOOLEAN | Sí | Índice |
| hold_reason | TEXT | No | — |
| hold_actor_user_id | VARCHAR(36) | No | FK → users.id |
| hold_expires_at | DATETIME | No | — |

## sos_sessions

Alerta solicitada directamente por el titular y su cierre.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| user_id | VARCHAR(36) | Sí | FK → users.id, Índice |
| personal_safety_session_id | VARCHAR(36) | No | FK → personal_safety_sessions.id |
| status | VARCHAR(30) | Sí | Índice |
| message | TEXT | No | — |
| checkpoint_id | VARCHAR(36) | No | FK → checkpoints.id |
| started_at | DATETIME | Sí | — |
| resolved_at | DATETIME | No | — |

## welfare_checks

Petición de verificación con estado, conteo y vencimiento.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| subject_user_id | VARCHAR(36) | Sí | FK → users.id, Índice |
| requester_user_id | VARCHAR(36) | No | FK → users.id, Índice |
| event_id | VARCHAR(36) | No | FK → emergency_events.id |
| status | VARCHAR(50) | Sí | Índice |
| reason | TEXT | No | — |
| requested_at | DATETIME | Sí | — |
| expires_at | DATETIME | No | — |
| quorum_required | INTEGER | Sí | — |
| quorum_count | INTEGER | Sí | — |
| last_checkpoint_id | VARCHAR(36) | No | FK → checkpoints.id |
| community_active | BOOLEAN | Sí | — |
| closed_at | DATETIME | No | — |

## community_verifications

Reporte de un voluntario optante. Se limita a una respuesta por verificación.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| welfare_check_id | VARCHAR(36) | Sí | FK → welfare_checks.id, Índice |
| verifier_user_id | VARCHAR(36) | Sí | FK → users.id, Índice |
| result | VARCHAR(60) | Sí | — |
| approximate_distance_m | INTEGER | No | — |
| created_at | DATETIME | Sí | — |

## disappearance_cases

Expediente ciudadano de seguimiento, sin efectos institucionales.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| subject_user_id | VARCHAR(36) | Sí | FK → users.id, Índice |
| opened_by_user_id | VARCHAR(36) | Sí | FK → users.id, Índice |
| welfare_check_id | VARCHAR(36) | No | FK → welfare_checks.id |
| status | VARCHAR(50) | Sí | Índice |
| notes | TEXT | No | — |
| created_at | DATETIME | Sí | — |
| updated_at | DATETIME | Sí | — |
| closed_at | DATETIME | No | — |

## safety_statuses

Respuesta del titular y tiempos del ciclo de bienestar.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| user_id | VARCHAR(36) | Sí | FK → users.id, Índice |
| event_id | VARCHAR(36) | No | FK → emergency_events.id, Índice |
| welfare_check_id | VARCHAR(36) | No | FK → welfare_checks.id |
| status | VARCHAR(40) | Sí | Índice |
| message | TEXT | No | — |
| expires_at | DATETIME | No | Índice |
| responded_at | DATETIME | No | — |
| created_at | DATETIME | Sí | — |

## welfare_confirmations

Voto individual para el cómputo de quórum.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| welfare_check_id | VARCHAR(36) | Sí | FK → welfare_checks.id, Índice |
| contact_user_id | VARCHAR(36) | Sí | FK → users.id, Índice |
| response | VARCHAR(40) | Sí | — |
| created_at | DATETIME | Sí | — |

## institutional_references

Referencia externa documentada por un usuario autorizado.

| Campo | Tipo | Obligatorio | Claves y restricciones |
|---|---|---|---|
| id | VARCHAR(36) | Sí | PK |
| case_id | VARCHAR(36) | Sí | FK → disappearance_cases.id, Índice |
| source | VARCHAR(80) | Sí | — |
| reference_number | VARCHAR(160) | Sí | — |
| status | VARCHAR(80) | Sí | — |
| external_url | TEXT | No | — |
| reported_at | DATETIME | Sí | — |
