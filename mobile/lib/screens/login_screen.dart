import 'package:flutter/material.dart';
import '../services/api_service.dart';

class LoginScreen extends StatefulWidget {
  final ApiService api;
  final VoidCallback onLogged;
  const LoginScreen({super.key, required this.api, required this.onLogged});
  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final email = TextEditingController(),
      pass = TextEditingController(),
      name = TextEditingController();
  bool busy = false, signup = false, adult = false, obscure = true;
  String? error;
  Future<void> go() async {
    if (busy) return;
    final mail = email.text.trim();
    if (!mail.contains('@') ||
        pass.text.isEmpty ||
        signup &&
            (pass.text.length < 10 || name.text.trim().length < 2 || !adult)) {
      setState(
        () =>
            error =
                signup
                    ? 'Completa tu nombre, correo y una contraseña de al menos 10 caracteres. Confirma que eres mayor de edad.'
                    : 'Ingresa un correo válido y tu contraseña.',
      );
      return;
    }
    setState(() {
      busy = true;
      error = null;
    });
    try {
      if (signup) {
        await widget.api.register(name.text, mail, pass.text);
        if (mounted) setState(() => signup = false);
      }
      await widget.api.login(mail, pass.text);
      if (mounted) widget.onLogged();
    } catch (e) {
      if (mounted) setState(() => error = e.toString());
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  void dispose() {
    email.dispose();
    pass.dispose();
    name.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    body: SafeArea(
      child: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(26),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 410),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Icon(
                  Icons.shield_outlined,
                  size: 64,
                  color: Theme.of(context).colorScheme.primary,
                ),
                const SizedBox(height: 10),
                const Text(
                  'With You',
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    fontSize: 34,
                    fontWeight: FontWeight.w900,
                    letterSpacing: -1,
                  ),
                ),
                const SizedBox(height: 8),
                Text(
                  signup
                      ? 'Crea tu red de confianza'
                      : 'Confirma cómo estás y avisa a los tuyos.',
                  textAlign: TextAlign.center,
                  style: const TextStyle(fontSize: 16),
                ),
                const SizedBox(height: 32),
                if (signup) ...[
                  TextField(
                    controller: name,
                    enabled: !busy,
                    decoration: const InputDecoration(
                      labelText: 'Nombre completo',
                      prefixIcon: Icon(Icons.person_outline),
                    ),
                  ),
                  const SizedBox(height: 14),
                ],
                TextField(
                  controller: email,
                  enabled: !busy,
                  keyboardType: TextInputType.emailAddress,
                  autocorrect: false,
                  decoration: const InputDecoration(
                    labelText: 'Correo',
                    prefixIcon: Icon(Icons.mail_outline),
                  ),
                ),
                const SizedBox(height: 14),
                TextField(
                  controller: pass,
                  enabled: !busy,
                  obscureText: obscure,
                  onSubmitted: (_) => go(),
                  decoration: InputDecoration(
                    labelText: 'Contraseña',
                    prefixIcon: const Icon(Icons.lock_outline),
                    helperText: signup ? 'Mínimo 10 caracteres' : null,
                    suffixIcon: IconButton(
                      tooltip:
                          obscure ? 'Mostrar contraseña' : 'Ocultar contraseña',
                      icon: Icon(
                        obscure
                            ? Icons.visibility_outlined
                            : Icons.visibility_off_outlined,
                      ),
                      onPressed: () => setState(() => obscure = !obscure),
                    ),
                  ),
                ),
                if (signup) ...[
                  CheckboxListTile(
                    contentPadding: EdgeInsets.zero,
                    value: adult,
                    onChanged: (x) => setState(() => adult = x ?? false),
                    title: const Text('Tengo 18 años o más'),
                  ),
                  const Text(
                    'Tu cuenta guarda nombre y correo. Tú decides si registras tu ubicación y a quién das acceso. Usa datos de prueba en esta demostración.',
                  ),
                ],
                const SizedBox(height: 20),
                if (error != null)
                  Semantics(
                    liveRegion: true,
                    child: Padding(
                      padding: const EdgeInsets.only(bottom: 12),
                      child: Text(
                        error!,
                        style: TextStyle(
                          color: Theme.of(context).colorScheme.error,
                        ),
                      ),
                    ),
                  ),
                FilledButton(
                  onPressed: busy ? null : go,
                  child: Text(
                    busy
                        ? 'Un momento…'
                        : signup
                        ? 'Crear cuenta'
                        : 'Ingresar',
                  ),
                ),
                const SizedBox(height: 8),
                TextButton(
                  onPressed:
                      busy
                          ? null
                          : () => setState(() {
                            signup = !signup;
                            error = null;
                            adult = false;
                          }),
                  child: Text(signup ? 'Ya tengo cuenta' : 'Crear mi cuenta'),
                ),
                const SizedBox(height: 24),
                const Text(
                  'Uso académico · Solo para adultos',
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 12),
                ),
              ],
            ),
          ),
        ),
      ),
    ),
  );
}
