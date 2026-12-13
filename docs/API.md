# Referencia HTTP · WithYou 1.1.0

El servidor local escucha en http://127.0.0.1:8000. La documentación interactiva queda en /docs. Para operaciones protegidas use el botón Authorize y el token de acceso obtenido por el inicio de sesión. Los identificadores pertenecen a los datos de su propia ejecución. Consulte openapi.json para esquemas, restricciones y parámetros.

El código 401 exige renovar la sesión. El 403 indica falta de autorización. El 404 también representa ausencia de posición. El 409 pide revisar el estado actual. El 422 identifica datos inválidos. El 502 distingue una fuente externa que no se pudo procesar.

| Método | Ruta | Acceso | Cuerpo | Éxito |
|---|---|---|---|---|
| POST | `/api/v1/auth/register` | Público | RegisterIn | 201 |
| POST | `/api/v1/auth/login` | Público | LoginIn | 200 |
| POST | `/api/v1/auth/refresh` | Público | RefreshIn | 200 |
| POST | `/api/v1/auth/logout` | Sesión y permisos | RefreshIn | 200 |
| GET | `/api/v1/me` | Sesión y permisos | — | 200 |
| PATCH | `/api/v1/me` | Sesión y permisos | ProfileUpdateIn | 200 |
| GET | `/api/v1/users` | Sesión y permisos | — | 200 |
| GET | `/api/v1/authorized-subjects` | Sesión y permisos | — | 200 |
| GET | `/api/v1/devices` | Sesión y permisos | — | 200 |
| POST | `/api/v1/devices` | Sesión y permisos | DeviceIn | 200 |
| DELETE | `/api/v1/devices/{device_id}` | Sesión y permisos | — | 200 |
| GET | `/api/v1/trusted-contacts` | Sesión y permisos | — | 200 |
| POST | `/api/v1/trusted-contacts` | Sesión y permisos | ContactCreate | 201 |
| GET | `/api/v1/trusted-contacts/invitations` | Sesión y permisos | — | 200 |
| POST | `/api/v1/trusted-contacts/{contact_id}/accept` | Sesión y permisos | ContactAccept | 200 |
| PATCH | `/api/v1/trusted-contacts/{contact_id}` | Sesión y permisos | ContactUpdate | 200 |
| DELETE | `/api/v1/trusted-contacts/{contact_id}` | Sesión y permisos | — | 200 |
| GET | `/api/v1/policies` | Sesión y permisos | — | 200 |
| POST | `/api/v1/policies` | Sesión y permisos | PolicyIn | 201 |
| PUT | `/api/v1/policies/{policy_id}` | Sesión y permisos | PolicyIn | 200 |
| DELETE | `/api/v1/policies/{policy_id}` | Sesión y permisos | — | 200 |
| POST | `/api/v1/checkpoints` | Sesión y permisos | CheckpointIn | 201 |
| GET | `/api/v1/checkpoints/me/latest` | Sesión y permisos | — | 200 |
| GET | `/api/v1/checkpoints/me/history` | Sesión y permisos | — | 200 |
| GET | `/api/v1/checkpoints/{subject_user_id}/latest` | Sesión y permisos | — | 200 |
| POST | `/api/v1/test/emergency-events` | Sesión y permisos | TestEventIn | 201 |
| GET | `/api/v1/events` | Sesión y permisos | — | 200 |
| GET | `/api/v1/events/{event_id}` | Sesión y permisos | — | 200 |
| POST | `/api/v1/events/{event_id}/reprocess` | Sesión y permisos | — | 200 |
| POST | `/api/v1/events/sync/sgc` | Sesión y permisos | — | 200 |
| GET | `/api/v1/official/sgc/status` | Sesión y permisos | — | 200 |
| GET | `/api/v1/official/usgs/status` | Sesión y permisos | — | 200 |
| POST | `/api/v1/events/sync/usgs` | Sesión y permisos | — | 200 |
| GET | `/api/v1/safety/pending` | Sesión y permisos | — | 200 |
| POST | `/api/v1/safety/respond` | Sesión y permisos | SafetyResponseIn | 200 |
| POST | `/api/v1/sos` | Sesión y permisos | SOSIn | 201 |
| POST | `/api/v1/sos/{sos_id}/resolve` | Sesión y permisos | — | 200 |
| GET | `/api/v1/sos/active` | Sesión y permisos | — | 200 |
| GET | `/api/v1/safety/history` | Sesión y permisos | — | 200 |
| GET | `/api/v1/welfare-checks` | Sesión y permisos | — | 200 |
| POST | `/api/v1/welfare-checks` | Sesión y permisos | WelfareRequestIn | 201 |
| GET | `/api/v1/welfare-checks/{check_id}` | Sesión y permisos | — | 200 |
| POST | `/api/v1/welfare-checks/{check_id}/quorum` | Sesión y permisos | WelfareConfirmIn | 200 |
| GET | `/api/v1/welfare-checks/{check_id}/location` | Sesión y permisos | — | 200 |
| POST | `/api/v1/welfare-checks/{check_id}/community/activate` | Sesión y permisos | — | 200 |
| GET | `/api/v1/community/welfare-checks/nearby` | Sesión y permisos | — | 200 |
| POST | `/api/v1/welfare-checks/{check_id}/community-verification` | Sesión y permisos | CommunityVerificationIn | 201 |
| POST | `/api/v1/welfare-checks/{check_id}/close` | Sesión y permisos | WelfareCloseIn | 200 |
| GET | `/api/v1/cases` | Sesión y permisos | — | 200 |
| POST | `/api/v1/cases` | Sesión y permisos | CaseCreateIn | 201 |
| GET | `/api/v1/cases/{case_id}` | Sesión y permisos | — | 200 |
| PATCH | `/api/v1/cases/{case_id}` | Sesión y permisos | CaseUpdateIn | 200 |
| POST | `/api/v1/cases/{case_id}/institutional-reference` | Sesión y permisos | InstitutionalReferenceIn | 201 |
| POST | `/api/v1/personal-safety/start` | Sesión y permisos | SafetyModeIn | 201 |
| GET | `/api/v1/personal-safety/active` | Sesión y permisos | — | 200 |
| POST | `/api/v1/personal-safety/{session_id}/stop` | Sesión y permisos | — | 200 |
| GET | `/api/v1/notifications` | Sesión y permisos | — | 200 |
| POST | `/api/v1/notifications/{notification_id}/read` | Sesión y permisos | — | 200 |
| GET | `/api/v1/official/sirdec/preview` | Sesión y permisos | — | 200 |
| GET | `/api/v1/official/sirdec/public-portal` | Sesión y permisos | — | 200 |
| GET | `/api/v1/official/ideam/status` | Sesión y permisos | — | 200 |
| GET | `/api/v1/official/ungrd` | Sesión y permisos | — | 200 |
| GET | `/api/v1/audit-logs` | Sesión y permisos | — | 200 |
| POST | `/api/v1/admin/maintenance/run` | Sesión y permisos | — | 200 |
| POST | `/api/v1/experiments/runs` | Sesión y permisos | ExperimentRunIn | 201 |
| GET | `/api/v1/experiments/runs` | Sesión y permisos | — | 200 |
| GET | `/api/v1/metrics/summary` | Sesión y permisos | — | 200 |
| GET | `/api/v1/privacy/location-grants` | Sesión y permisos | — | 200 |
| DELETE | `/api/v1/privacy/location-grants/{grant_id}` | Sesión y permisos | — | 200 |
| GET | `/api/v1/privacy/access-history` | Sesión y permisos | — | 200 |
| GET | `/api/v1/checkpoints/me/holds` | Sesión y permisos | — | 200 |
| GET | `/` | Público | — | 200 |
| GET | `/api/v1/health` | Público | — | 200 |
| GET | `/api/v1/health/live` | Público | — | 200 |
| GET | `/api/v1/health/ready` | Público | — | 200 |