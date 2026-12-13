import 'package:flutter/material.dart';
import '../main.dart' show appearance;
import '../services/api_service.dart';
import 'components.dart';

class ProfileScreen extends StatefulWidget {
  final ApiService api;
  final VoidCallback onLogout;
  const ProfileScreen({super.key, required this.api, required this.onLogout});
  @override
  State<ProfileScreen> createState() => _Profile();
}

class _Profile extends Panel<ProfileScreen> {
  @override
  String get title => 'Mi perfil';
  ApiService get a => widget.api;
  Map me = {};
  List policies = [], grants = [], history = [], statuses = [];
  @override
  Future<void> fetch() async {
    final v = await Future.wait<dynamic>([
      a.me(),
      a.policies(),
      a.locationGrants(),
      a.accessHistory(),
      a.safetyHistory(),
    ]);
    me = v[0];
    policies = v[1];
    grants = v[2];
    history = v[3];
    statuses = v[4];
  }

  @override
  List<Widget> contents() => [
    box([
      Text(
        me['full_name'],
        style: const TextStyle(fontSize: 21, fontWeight: FontWeight.w800),
      ),
      Text(me['email'] ?? ''),
      const SizedBox(height: 8),
      OutlinedButton.icon(
        onPressed: () async {
          await a.logout();
          if (mounted) widget.onLogout();
        },
        icon: const Icon(Icons.logout),
        label: const Text('Cerrar sesión'),
      ),
    ]),
    section('Apariencia'),
    SegmentedButton<ThemeMode>(
      segments: const [
        ButtonSegment(value: ThemeMode.system, label: Text('Auto')),
        ButtonSegment(value: ThemeMode.light, label: Text('Claro')),
        ButtonSegment(value: ThemeMode.dark, label: Text('Oscuro')),
      ],
      selected: {appearance.value},
      onSelectionChanged: (v) => setState(() => appearance.value = v.first),
    ),
    section('Privacidad y consentimiento'),
    const Text(
      'Al restringir permisos se pueden revocar accesos vigentes. La ubicación exacta tiene prioridad sobre la aproximada.',
    ),
    for (final p in policies.where((v) => v['active'] == true))
      Card(
        child: Column(
          children: [
            for (final entry
                in {
                  'allow_exact_location': 'Ubicación exacta',
                  'allow_coarse_location': 'Ubicación aproximada',
                  'release_after_quorum': 'Compartir al alcanzar el quórum',
                  'release_on_official_event_no_response':
                      'Compartir si no respondo a un evento oficial',
                  'allow_community_check': 'Permitir verificación comunitaria',
                }.entries)
              SwitchListTile(
                value: p[entry.key] == true,
                title: Text(entry.value),
                onChanged:
                    (v) =>
                        act(() => a.savePolicy(p['id'], {...p, entry.key: v})),
              ),
            ListTile(
              title: const Text('Votos necesarios'),
              trailing: DropdownButton<int>(
                value: p['quorum_required'],
                items: [
                  for (int i = 1; i <= 10; i++)
                    DropdownMenuItem(value: i, child: Text('$i')),
                ],
                onChanged:
                    (n) => act(
                      () => a.savePolicy(p['id'], {...p, 'quorum_required': n}),
                    ),
              ),
            ),
            ListTile(
              title: const Text('Acceso temporal'),
              trailing: DropdownButton<int>(
                value: p['access_ttl_minutes'],
                items: [
                  for (final i in <int>{
                    5,
                    15,
                    30,
                    60,
                    120,
                    p['access_ttl_minutes'],
                  })
                    DropdownMenuItem(value: i, child: Text('$i min')),
                ],
                onChanged:
                    (n) => act(
                      () => a.savePolicy(p['id'], {
                        ...p,
                        'access_ttl_minutes': n,
                      }),
                    ),
              ),
            ),
          ],
        ),
      ),
    Card(
      child: SwitchListTile(
        value: me['community_opt_in'] == true,
        title: const Text('Participar en mi comunidad'),
        onChanged: (v) => act(() => a.updateProfile(communityOptIn: v)),
      ),
    ),
    section('Permisos temporales'),
    if (!grants.any((g) => g['active'] == true))
      const Text('Sin accesos activos.'),
    for (final g in grants.where((g) => g['active'] == true))
      Card(
        child: ListTile(
          title: Text('${label(g["source_type"])} · ${label(g["level"])}'),
          subtitle: Text('Hasta ${when(g["expires_at"])}'),
          trailing: TextButton(
            onPressed: () => act(() => a.revokeGrant(g['id'])),
            child: const Text('Revocar'),
          ),
        ),
      ),
    section('Actividad reciente'),
    for (final pair
        in {'Estado de bienestar': statuses, 'Acceso a datos': history}.entries)
      Card(
        child: ExpansionTile(
          title: Text(pair.key),
          children: [
            if (pair.value.isEmpty)
              const ListTile(title: Text('Sin registros')),
            for (final h in pair.value.take(20))
              ListTile(
                title: Text(label(h['status'] ?? h['action'])),
                subtitle: Text(when(h['created_at'])),
              ),
          ],
        ),
      ),
  ];
}
