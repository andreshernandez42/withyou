import 'package:flutter/material.dart';
import '../services/api_service.dart';
import 'components.dart';

class CasesScreen extends StatefulWidget {
  final ApiService api;
  const CasesScreen({super.key, required this.api});
  @override
  State<CasesScreen> createState() => _Cases();
}

class _Cases extends Panel<CasesScreen> {
  @override
  String get title => 'Verificaciones';
  ApiService get a => widget.api;
  List checks = [], cases = [], nearby = [];
  bool queried = false;
  @override
  Future<void> fetch() async {
    final v = await Future.wait([a.welfareChecks(), a.cases()]);
    checks = v.first;
    cases = v.last;
  }

  @override
  List<Widget> contents() => [
    const Text(
      'Desde Personas puedes solicitar una verificación. La primera solicitud cuenta como un voto. La ubicación exige permisos adicionales.',
    ),
    section('Solicitudes'),
    if (checks.isEmpty) box([const Text('Sin verificaciones por ahora.')]),
    for (final x in checks)
      box([
        Text(
          x['subject_name'],
          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
        ),
        Text('${label(x["status"])} · ${when(x["requested_at"])}'),
        const SizedBox(height: 8),
        Text(x['reason'] ?? ''),
        const SizedBox(height: 12),
        Text('Quórum · ${x["quorum_count"]} de ${x["quorum_required"]}'),
        const SizedBox(height: 8),
        LinearProgressIndicator(
          value: (x['quorum_count'] / x['quorum_required']).clamp(0.0, 1.0),
        ),
        if (!x['closed']) ...[
          if (x['is_subject'])
            const Padding(
              padding: EdgeInsets.only(top: 12),
              child: Text('En Inicio puedes responder a esta solicitud.'),
            ),
          if (!x['is_subject'] && !x['is_requester'])
            Wrap(
              children: [
                for (final p
                    in {
                      'ALSO_CONCERNED': 'También me preocupa',
                      'NOT_CONCERNED': 'Sin preocupación',
                      'CANNOT_CONFIRM': 'No sé',
                    }.entries)
                  TextButton(
                    onPressed:
                        () => act(
                          () => a.confirmQuorum(x['id'], p.key),
                          'Respuesta registrada',
                        ),
                    child: Text(p.value),
                  ),
              ],
            ),
          if (!x['is_subject'])
            TextButton(
              onPressed:
                  () => act(() async {
                    final p = await a.welfareLocation(x['id']);
                    if (mounted) await point(context, p);
                  }),
              child: const Text('Consultar ubicación autorizada'),
            ),
          if (x['is_requester'] && x['status'] == 'TRUSTED_QUORUM_MET')
            TextButton(
              onPressed: () async {
                if (await confirm(
                      context,
                      'Consulta comunitaria',
                      'Se solicitará verificación en la zona si la política lo permite.',
                    ) &&
                    mounted)
                  await act(() => a.activateCommunity(x['id']));
              },
              child: const Text('Pedir verificación comunitaria'),
            ),
          if (x['is_requester'] &&
              [
                'TRUSTED_QUORUM_MET',
                'COMMUNITY_CHECK_ACTIVE',
                'COMMUNITY_HELP_REPORTED',
                'NO_RESPONSE',
              ].contains(x['status']) &&
              !cases.any((c) => c['welfare_check_id'] == x['id']))
            TextButton(
              onPressed: () async {
                final n = await ask(
                  context,
                  'Abrir caso ciudadano',
                  'Nota sin datos sensibles',
                );
                if (n != null && mounted)
                  await act(
                    () => a.openCase(x['subject_user_id'], n, checkId: x['id']),
                  );
              },
              child: const Text('Abrir caso ciudadano'),
            ),
          if (x['is_requester'] || x['is_subject'])
            TextButton(
              onPressed: () async {
                if (await confirm(
                      context,
                      'Cerrar solicitud',
                      'Se retirarán los permisos de esta verificación.',
                    ) &&
                    mounted)
                  await act(() => a.closeWelfare(x['id'], 'CLOSED_OTHER'));
              },
              child: const Text('Cerrar solicitud'),
            ),
        ],
      ]),
    section('Apoyo comunitario'),
    const Text(
      'Activa la participación en Perfil. Se usa tu último punto guardado para buscar solicitudes en 5 km. Solo se muestran zonas aproximadas.',
    ),
    OutlinedButton(
      onPressed:
          () => act(() async {
            final p = await a.latestCheckpoint();
            final v = p['location'];
            nearby = await a.nearby(v['lat'], v['lon']);
            queried = true;
          }),
      child: const Text('Consultar mi zona'),
    ),
    if (queried && nearby.isEmpty) const Text('Sin solicitudes cercanas.'),
    for (final item in nearby)
      box([
        Text(
          'Zona aproximada · ${item["zone"]["lat"]}, ${item["zone"]["lon"]}',
        ),
        for (final v
            in {
              'LOCATED_SAFE': 'Está a salvo',
              'LOCATED_HELP_REQUIRED': 'Requiere ayuda',
              'CANNOT_VERIFY': 'No puedo verificar',
            }.entries)
          TextButton(
            onPressed: () async {
              if (await confirm(context, 'Enviar reporte', v.value) && mounted)
                await act(() async {
                  await a.communityReply(item['welfare_check_id'], v.key);
                  nearby.remove(item);
                }, 'Reporte registrado');
            },
            child: Text(v.value),
          ),
      ]),
    section('Casos ciudadanos'),
    const Text(
      'El registro es interno. No inicia una denuncia ni crea un registro en SIRDEC.',
    ),
    for (final x in cases)
      box([
        Text(
          label(x['status']),
          style: const TextStyle(fontWeight: FontWeight.bold),
        ),
        Text(x['notes'] ?? ''),
        Text(when(x['created_at'])),
        if (x['closed_at'] == null)
          TextButton(
            onPressed: () async {
              final n = await ask(
                context,
                'Referencia ya existente',
                'Número de referencia',
              );
              if (n != null && mounted)
                await act(
                  () => a.addInstitutionalReference(
                    x['id'],
                    'Registro del usuario',
                    n,
                  ),
                );
            },
            child: const Text('Añadir referencia externa'),
          ),
        if (x['status'] != 'CLOSED')
          PopupMenuButton<String>(
            onSelected:
                (v) => act(() => a.updateCase(x['id'], v, x['notes'] ?? '')),
            itemBuilder:
                (_) => [
                  for (final s in [
                    if (x['status'] == 'OPEN') 'VERIFICATION_IN_PROGRESS',
                    if (x['closed_at'] == null) ...[
                      'LOCATED_SAFE',
                      'LOCATED_HELP_REQUIRED',
                    ],
                    'CLOSED',
                  ])
                    PopupMenuItem(value: s, child: Text(label(s))),
                ],
            child: const ListTile(
              title: Text('Cambiar estado'),
              trailing: Icon(Icons.expand_more),
            ),
          ),
      ]),
  ];
}
