import 'package:flutter/material.dart';
import '../services/api_service.dart';
import 'components.dart';

class PeopleScreen extends StatefulWidget {
  final ApiService api;
  const PeopleScreen({super.key, required this.api});
  @override
  State<PeopleScreen> createState() => _People();
}

class _People extends Panel<PeopleScreen> {
  @override
  String get title => 'Personas';
  ApiService get a => widget.api;
  List contacts = [], invites = [], owners = [];
  @override
  Future<void> fetch() async {
    final v = await Future.wait([
      a.contacts(),
      a.invitations(),
      a.authorizedSubjects(),
    ]);
    contacts = v[0];
    invites = v[1];
    owners = v[2];
  }

  Future<void> add() async {
    var name = '', mail = '', location = false;
    final valid = GlobalKey<FormState>();
    final ok = await showDialog<bool>(
      context: context,
      builder:
          (ctx) => StatefulBuilder(
            builder:
                (ctx, update) => AlertDialog(
                  title: const Text('Invitar a mi red'),
                  content: SingleChildScrollView(
                    child: Form(
                      key: valid,
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          TextFormField(
                            decoration: const InputDecoration(
                              labelText: 'Nombre',
                            ),
                            onChanged: (s) => name = s.trim(),
                            validator:
                                (_) =>
                                    name.length < 2
                                        ? 'Escribe el nombre'
                                        : null,
                          ),
                          const SizedBox(height: 12),
                          TextFormField(
                            keyboardType: TextInputType.emailAddress,
                            decoration: const InputDecoration(
                              labelText: 'Correo',
                            ),
                            onChanged: (s) => mail = s.trim(),
                            validator:
                                (_) =>
                                    !mail.contains('@')
                                        ? 'Revisa el correo'
                                        : null,
                          ),
                          SwitchListTile(
                            contentPadding: EdgeInsets.zero,
                            title: const Text(
                              'Permitir ubicación con autorización temporal',
                            ),
                            value: location,
                            onChanged: (v) => update(() => location = v),
                          ),
                          const Text(
                            'La invitación aparecerá en la cuenta del contacto. Podrá solicitar verificaciones y recibir SOS cuando acepte.',
                          ),
                        ],
                      ),
                    ),
                  ),
                  actions: [
                    TextButton(
                      onPressed: () => Navigator.pop(ctx),
                      child: const Text('Cancelar'),
                    ),
                    FilledButton(
                      onPressed: () {
                        if (valid.currentState!.validate())
                          Navigator.pop(ctx, true);
                      },
                      child: const Text('Invitar'),
                    ),
                  ],
                ),
          ),
    );
    if (ok == true && mounted)
      await act(
        () => a.addContact(name, mail, canView: location),
        'Invitación registrada',
      );
  }

  @override
  List<Widget> contents() => [
    const Text(
      'Tú eliges quién puede pedir una verificación, recibir avisos o consultar tu ubicación con permiso temporal.',
    ),
    const SizedBox(height: 18),
    FilledButton.icon(
      onPressed: add,
      icon: const Icon(Icons.person_add_alt),
      label: const Text('Invitar a una persona'),
    ),
    if (invites.isNotEmpty) section('Invitaciones recibidas'),
    for (final i in invites)
      box([
        Text(i['owner_name'] ?? 'Invitación'),
        Wrap(
          children: [
            TextButton(
              onPressed: () => act(() => a.acceptInvitation(i['id'], true)),
              child: const Text('Aceptar'),
            ),
            TextButton(
              onPressed: () => act(() => a.acceptInvitation(i['id'], false)),
              child: const Text('Rechazar'),
            ),
          ],
        ),
      ]),
    section('Mi red de confianza'),
    if (contacts.isEmpty) const Text('Aún no has enviado invitaciones.'),
    for (final x in contacts)
      Card(
        child: ExpansionTile(
          leading: const Icon(Icons.person_outline),
          title: Text(x['contact_name']),
          subtitle: Text('${x["contact_email"]}\n${label(x["status"])}'),
          children: [
            if (x['status'] == 'ACCEPTED')
              for (final p
                  in {
                    'can_receive_sos': 'Recibir avisos SOS',
                    'can_request_welfare': 'Solicitar verificación',
                    'can_view_checkpoint':
                        'Consultar ubicación con permiso temporal',
                  }.entries)
                SwitchListTile(
                  title: Text(p.value),
                  value: x[p.key] == true,
                  onChanged:
                      (v) => act(() => a.updateContact(x['id'], {p.key: v})),
                ),
            if (['ACCEPTED', 'PENDING'].contains(x['status']))
              TextButton(
                onPressed: () async {
                  if (await confirm(
                        context,
                        'Revocar vínculo',
                        'Se cancelarán los permisos de este contacto.',
                      ) &&
                      mounted)
                    await act(() => a.revokeContact(x['id']));
                },
                child: const Text('Revocar vínculo'),
              ),
          ],
        ),
      ),
    section('Personas que confían en mí'),
    if (owners.isEmpty) const Text('Aquí verás las redes a las que te unas.'),
    for (final x in owners)
      box([
        Text(
          x['full_name'],
          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
        ),
        if (x['can_request_welfare'])
          TextButton.icon(
            icon: const Icon(Icons.favorite_outline),
            onPressed: () async {
              final s = await ask(
                context,
                'Solicitar verificación',
                'Motivo breve',
              );
              if (s != null && mounted)
                await act(
                  () => a.requestWelfare(x['user_id'], s),
                  'Solicitud enviada. Consulta el avance en Casos.',
                );
            },
            label: const Text('Preguntar cómo está'),
          ),
        if (x['can_view_checkpoint'])
          TextButton(
            onPressed:
                () => act(() async {
                  final p = await a.contactCheckpoint(x['user_id']);
                  if (mounted) await point(context, p);
                }),
            child: const Text('Ver ubicación autorizada'),
          ),
      ]),
  ];
}
