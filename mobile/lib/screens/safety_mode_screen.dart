import 'dart:async';
import 'package:flutter/material.dart';
import '../services/api_service.dart';
import '../services/location_service.dart';
import 'components.dart';

class SafetyModeScreen extends StatefulWidget {
  final ApiService api;
  const SafetyModeScreen({super.key, required this.api});
  @override
  State<SafetyModeScreen> createState() => _Safety();
}

class _Safety extends Panel<SafetyModeScreen> {
  @override
  String get title => 'Modo seguridad';
  Map session = {};
  List contacts = [];
  final selected = <String>{};
  bool sampling = false, uploading = false;
  Timer? timer;
  String note = '';
  @override
  void dispose() {
    timer?.cancel();
    super.dispose();
  }

  @override
  Future<void> fetch() async {
    session = await widget.api.activeSafetyMode();
    contacts = await widget.api.contacts();
    if (session['active'] != true) {
      timer?.cancel();
      sampling = false;
    }
  }

  Future<void> sample() async {
    if (!mounted ||
        uploading ||
        !sampling ||
        WidgetsBinding.instance.lifecycleState != AppLifecycleState.resumed)
      return;
    final until = DateTime.tryParse(session['sampling_boost_until'].toString());
    if (until == null || !until.isAfter(DateTime.now())) {
      toggle(false);
      return;
    }
    uploading = true;
    try {
      final status = await widget.api.activeSafetyMode();
      if (status['active'] != true || status['id'] != session['id']) {
        if (mounted) toggle(false);
        return;
      }
      if (!mounted || !sampling) return;
      final p = await LocationService(widget.api).captureAndUpload(
        allowed:
            () =>
                mounted &&
                sampling &&
                WidgetsBinding.instance.lifecycleState ==
                    AppLifecycleState.resumed,
      );
      if (mounted)
        setState(
          () =>
              note =
                  p == null
                      ? 'Revisa el permiso de ubicación.'
                      : 'Posición guardada · ${when(p["created_at"])}',
        );
    } catch (_) {
      if (mounted)
        setState(
          () =>
              note =
                  'No se guardó la posición. Se reintentará en el siguiente minuto.',
        );
    } finally {
      uploading = false;
    }
  }

  void toggle(bool v) {
    timer?.cancel();
    setState(() => sampling = v);
    if (v) {
      sample();
      timer = Timer.periodic(const Duration(minutes: 1), (_) => sample());
    }
  }

  @override
  List<Widget> contents() => [
    const Text(
      'Usa esta opción si percibes una situación de riesgo. Solo se avisa dentro de la aplicación a las personas que elijas.',
    ),
    if (session['active'] == true)
      box([
        section('Sesión activa'),
        Text(
          'Muestreo disponible hasta ${when(session["sampling_boost_until"])}',
        ),
        SwitchListTile(
          value: sampling,
          onChanged: toggle,
          title: const Text('Guardar una posición por minuto'),
          subtitle: const Text(
            'Solo mientras esta pantalla permanezca abierta en primer plano. Al salir se detiene el muestreo.',
          ),
        ),
        Text(note),
        FilledButton(
          onPressed: () {
            toggle(false);
            act(
              () => widget.api.stopSafetyMode(session['id']),
              'Sesión finalizada',
            );
          },
          child: const Text('Finalizar sesión'),
        ),
      ])
    else ...[
      section('A quién avisar'),
      for (final c in contacts.where(
        (c) => c['status'] == 'ACCEPTED' && c['can_receive_sos'],
      ))
        CheckboxListTile(
          title: Text(c['contact_name']),
          value: selected.contains(c['id']),
          onChanged:
              (v) => setState(() {
                if (v == true) {
                  selected.add(c['id']);
                } else {
                  selected.remove(c['id']);
                }
              }),
        ),
      Text(
        selected.isEmpty
            ? 'Sin contactos seleccionados. La activación será privada.'
            : 'Se avisará a ${selected.length} contacto(s).',
      ),
      const SizedBox(height: 16),
      FilledButton(
        onPressed:
            () => act(() => widget.api.startSafetyMode(selected.toList())),
        child: const Text('Activar modo seguridad'),
      ),
    ],
  ];
  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(),
    body: SafeArea(
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 600),
          child: super.build(context),
        ),
      ),
    ),
  );
}
