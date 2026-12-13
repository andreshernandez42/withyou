import 'package:flutter/material.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/semantics.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'services/api_service.dart';
import 'screens/login_screen.dart';
import 'screens/shell_screen.dart';
import 'screens/safety_mode_screen.dart';

final appearance = ValueNotifier<ThemeMode>(ThemeMode.system);
Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  if (kIsWeb) SemanticsBinding.instance.ensureSemantics();
  final prefs = await SharedPreferences.getInstance();
  appearance.value = ThemeMode.values.byName(
    prefs.getString('theme') ?? 'system',
  );
  appearance.addListener(() => prefs.setString('theme', appearance.value.name));
  runApp(const WithYouApp());
}

class WithYouApp extends StatefulWidget {
  const WithYouApp({super.key});
  @override
  State<WithYouApp> createState() => _WithYouAppState();
}

class _WithYouAppState extends State<WithYouApp> {
  final api = ApiService();
  bool ready = false;
  bool logged = false;
  final navigation = GlobalKey<NavigatorState>();
  @override
  void initState() {
    super.initState();
    api.onSessionExpired = () {
      navigation.currentState?.popUntil((r) => r.isFirst);
      if (mounted) setState(() => logged = false);
    };
    restore();
  }

  Future<void> restore() async {
    try {
      await api.restoreToken();
    } catch (_) {
      api.token = null;
    }
    if (mounted)
      setState(() {
        logged = api.token != null;
        ready = true;
      });
  }

  @override
  void dispose() {
    api.dispose();
    super.dispose();
  }

  ThemeData palette(Brightness b) {
    final s = ColorScheme.fromSeed(
      seedColor: const Color(0xffad4723),
      brightness: b,
    );
    return ThemeData(
      useMaterial3: true,
      colorScheme: s,
      scaffoldBackgroundColor:
          b == Brightness.light
              ? const Color(0xfff5f1eb)
              : const Color(0xff201d1b),
      cardTheme: CardThemeData(
        color: s.surface,
        elevation: 0,
        margin: const EdgeInsets.symmetric(vertical: 6),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: s.surface,
        border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(minimumSize: const Size(0, 48)),
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: s.surface,
        height: 72,
        labelTextStyle: WidgetStateProperty.all(
          const TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) => ValueListenableBuilder(
    valueListenable: appearance,
    builder:
        (context, mode, _) => MaterialApp(
          navigatorKey: navigation,
          debugShowCheckedModeBanner: false,
          title: 'With You',
          theme: palette(Brightness.light),
          darkTheme: palette(Brightness.dark),
          themeMode: mode,
          routes: {'/safety': (_) => SafetyModeScreen(api: api)},
          home:
              !ready
                  ? const Scaffold(
                    body: Center(child: CircularProgressIndicator()),
                  )
                  : logged
                  ? ShellScreen(
                    api: api,
                    onLogout: () => setState(() => logged = false),
                  )
                  : LoginScreen(
                    api: api,
                    onLogged: () => setState(() => logged = true),
                  ),
        ),
  );
}
