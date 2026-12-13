import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';
import '../services/api_service.dart';
import 'components.dart';

class SourcesScreen extends StatefulWidget {
  final ApiService api;
  const SourcesScreen({super.key, required this.api});
  @override
  State<SourcesScreen> createState() => _Sources();
}

class _Sources extends Panel<SourcesScreen> {
  @override
  String get title => 'Sismos y fuentes';
  ApiService get a => widget.api;
  Map sgc = {}, usgs = {}, me = {}, stats = {};
  List events = [];
  String info = '';
  @override
  Future<void> fetch() async {
    final v = await Future.wait<dynamic>([
      a.sgcStatus(),
      a.usgsStatus(),
      a.me(),
      a.events(),
    ]);
    sgc = v[0];
    usgs = v[1];
    me = v[2];
    events = v[3];
  }

  @override
  List<Widget> contents() => [
    box([
      const Icon(Icons.monitor_heart_outlined, size: 36),
      section('Servicio Geológico Colombiano'),
      Text('Consulta automática · ${label(sgc["state"])}'),
      Text('Última lectura · ${when(sgc["last_success_at"])}'),
      const SizedBox(height: 10),
      const Text(
        'With You consulta eventos ya reportados. No predice sismos ni emite alertas tempranas.',
      ),
      if (me['role'] == 'ADMIN')
        OutlinedButton.icon(
          onPressed:
              () => act(() async {
                final r = await a.syncSgc();
                info = 'SGC · ${r["fetched"]} leídos, ${r["created"]} nuevos';
              }),
          icon: const Icon(Icons.sync),
          label: const Text('Sincronizar SGC ahora'),
        ),
      if (usgs['enabled'] && me['role'] == 'ADMIN')
        TextButton(
          onPressed:
              () => act(() async {
                final r = await a.usgs();
                info = 'USGS · ${r["fetched"]} eventos para contraste';
              }),
          child: const Text('Consultar USGS'),
        ),
      if (info.isNotEmpty) Text(info),
    ]),
    section('Eventos registrados'),
    if (events.isEmpty)
      const Text(
        'Aún no hay eventos oficiales almacenados. Los simulacros se excluyen de esta lista.',
      ),
    for (final e in events)
      Card(
        child: Padding(
          padding: const EdgeInsets.symmetric(
            horizontal: 16,
            vertical: 12,
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                '${e["source"]} · Magnitud ${e["magnitude"] ?? "s/d"}',
                style: Theme.of(context).textTheme.titleMedium,
              ),
              const SizedBox(height: 8),
              if ((e["place"] ?? "").toString().trim().isNotEmpty)
                Text('Lugar: ${e["place"]}')
              else
                const Text('Lugar: no informado por la fuente'),
              const SizedBox(height: 4),
              Text('Fecha: ${when(e["starts_at"])}'),
              Text('Profundidad: ${e["depth_km"] ?? "s/d"} km'),
              if (e["distance_from_me_km"] is num)
                Text(
                  'Distancia desde tu última ubicación: '
                  '${(e["distance_from_me_km"] as num).toStringAsFixed(1)} km',
                ),
              if ((e["agency"] ?? "").toString().trim().isNotEmpty)
                Text('Agencia: ${e["agency"]}'),
            ],
          ),
        ),
      ),
    section('Datos abiertos y SIRDEC'),
    box([
      const Text(
        'El conteo histórico no indica cuántas personas siguen desaparecidas. La búsqueda individual se realiza en el portal oficial.',
      ),
      OutlinedButton(
        onPressed:
            () => act(() async {
              stats = await a.sirdecPreview(limit: 1);
            }),
        child: const Text('Consultar total histórico'),
      ),
      if (stats.isNotEmpty)
        Text(
          '${stats["dataset_title"] ?? "Datos abiertos"} · ${stats["records"].isEmpty ? "Sin conteo" : stats["records"][0]["total"]} registros. Corte del contenido por verificar.',
        ),
      TextButton.icon(
        icon: const Icon(Icons.open_in_new),
        onPressed:
            () => act(() async {
              final portal = await a.sirdecPortal();
              if (!await launchUrl(Uri.parse(portal['url'])))
                throw Exception('No se pudo abrir el portal.');
            }),
        label: const Text('Ir a Medicina Legal'),
      ),
    ]),
  ];
}
