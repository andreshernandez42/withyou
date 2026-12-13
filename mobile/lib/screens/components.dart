import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

String when(dynamic raw) {
  var s = raw?.toString() ?? '';
  if (s.isEmpty) return 'Sin registro';
  if (!RegExp(r'(Z|[+-]\d\d:\d\d)$').hasMatch(s)) s += 'Z';
  final v = DateTime.tryParse(s)?.toLocal();
  return v == null
      ? 'Sin fecha'
      : '${v.day}/${v.month}/${v.year} · ${v.hour.toString().padLeft(2, "0")}:${v.minute.toString().padLeft(2, "0")}';
}

String label(dynamic s) =>
    const {
      'ACCEPTED': 'Aceptada',
      'PENDING': 'Pendiente',
      'REVOKED': 'Revocada',
      'REJECTED': 'Rechazada',
      'SAFE': 'A salvo',
      'HELP_REQUIRED': 'Necesita ayuda',
      'UNABLE_TO_EXIT': 'Sin poder salir',
      'CHECK_REQUESTED': 'Esperando respuesta',
      'TRUSTED_QUORUM_MET': 'Quórum alcanzado',
      'NO_RESPONSE': 'Sin respuesta',
      'LOCATED_SAFE': 'Localizada a salvo',
      'LOCATED_HELP_REQUIRED': 'Localizada con ayuda pendiente',
      'CLOSED_OTHER': 'Solicitud cerrada',
      'CLOSED': 'Cerrado',
      'OPEN': 'Abierto',
      'VERIFICATION_IN_PROGRESS': 'En verificación',
      'INSTITUTIONAL_REFERENCE_ADDED': 'Con referencia externa',
      'COARSE': 'Aproximada',
      'EXACT': 'Exacta',
      'PAUSED': 'En pausa',
      'ACTIVE': 'Activo',
      'UNAVAILABLE': 'Sin conexión',
      'DELAYED': 'Con retraso',
      'STARTING': 'Iniciando',
      'WELFARE_CHECK': 'Verificación de bienestar',
      'COMMUNITY_CHECK_ACTIVE': 'Consulta comunitaria activa',
    }[s] ??
    s.toString().replaceAll('_', ' ');
Widget section(String text) => Padding(
  padding: const EdgeInsets.only(top: 18, bottom: 6),
  child: Text(
    text,
    style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 18),
  ),
);
Widget box(List<Widget> children) => Card(
  child: Padding(
    padding: const EdgeInsets.all(16),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: children,
    ),
  ),
);
Future<bool> confirm(BuildContext c, String title, String body) async =>
    await showDialog<bool>(
      context: c,
      builder:
          (ctx) => AlertDialog(
            title: Text(title),
            content: Text(body),
            actions: [
              TextButton(
                onPressed: () => Navigator.pop(ctx, false),
                child: const Text('Cancelar'),
              ),
              FilledButton(
                onPressed: () => Navigator.pop(ctx, true),
                child: const Text('Confirmar'),
              ),
            ],
          ),
    ) ??
    false;
Future<String?> ask(BuildContext c, String title, String hint) async {
  String value = '';
  return showDialog<String>(
    context: c,
    builder:
        (ctx) => AlertDialog(
          title: Text(title),
          content: TextField(
            autofocus: true,
            maxLength: 150,
            decoration: InputDecoration(labelText: hint),
            onChanged: (s) => value = s.trim(),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx),
              child: const Text('Cancelar'),
            ),
            FilledButton(
              onPressed: () {
                if (value.isNotEmpty) Navigator.pop(ctx, value);
              },
              child: const Text('Guardar'),
            ),
          ],
        ),
  );
}

Future<void> point(BuildContext c, Map p) async {
  final geo = p['location'];
  if (geo == null) return;
  final lat = geo['lat'], lon = geo['lon'];
  if (await confirm(
    c,
    'Ubicación · ${label(p["level"])}',
    '${when(p["created_at"])}\n$lat, $lon\n\nAl confirmar, se abrirá OpenStreetMap y se enviarán estas coordenadas a ese servicio.',
  )) {
    if (!await launchUrl(
      Uri.parse(
        'https://www.openstreetmap.org/?mlat=$lat&mlon=$lon#map=15/$lat/$lon',
      ),
    ))
      throw Exception('No se pudo abrir el mapa.');
  }
}

abstract class Panel<T extends StatefulWidget> extends State<T> {
  bool busy = true;
  String? error;
  @override
  void initState() {
    super.initState();
    reload();
  }

  Future<void> fetch();
  List<Widget> contents();
  String get title;
  Future<void> reload() async {
    try {
      await fetch();
      if (mounted) setState(() => error = null);
    } catch (e) {
      if (mounted) setState(() => error = e.toString());
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> act(Future<dynamic> Function() f, [String? message]) async {
    if (busy) return;
    setState(() => busy = true);
    try {
      await f();
      if (mounted && message != null) {
        ScaffoldMessenger.of(context)
          ..hideCurrentSnackBar()
          ..showSnackBar(SnackBar(content: Text(message)));
      }
      if (mounted) await reload();
    } catch (e) {
      if (mounted) {
        setState(() => busy = false);
        ScaffoldMessenger.of(context)
          ..hideCurrentSnackBar()
          ..showSnackBar(SnackBar(content: Text(e.toString())));
      }
    }
  }

  @override
  Widget build(BuildContext context) => RefreshIndicator(
    onRefresh: reload,
    child: ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.fromLTRB(20, 24, 20, 38),
      children: [
        Row(
          children: [
            Expanded(
              child: Text(
                title,
                style: const TextStyle(
                  fontWeight: FontWeight.w900,
                  fontSize: 27,
                  letterSpacing: -.6,
                ),
              ),
            ),
            IconButton(
              tooltip: 'Actualizar',
              icon: const Icon(Icons.refresh),
              onPressed: busy ? null : reload,
            ),
          ],
        ),
        const SizedBox(height: 12),
        if (busy)
          const LinearProgressIndicator()
        else if (error != null)
          box([
            Text(error!),
            TextButton(onPressed: reload, child: const Text('Reintentar')),
          ])
        else
          ...contents(),
      ],
    ),
  );
}
