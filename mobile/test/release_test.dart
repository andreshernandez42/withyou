import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:with_you/screens/login_screen.dart';
import 'package:with_you/screens/people_screen.dart';
import 'package:with_you/screens/cases_screen.dart';
import 'package:with_you/services/api_service.dart';

class LocalApi extends ApiService {
  int calls = 0;
  @override
  Future<void> register(String name, String email, String password) async {
    calls++;
  }

  @override
  Future<Map<String, dynamic>> login(String email, String password) async {
    calls++;
    return {};
  }

  @override
  Future<List<dynamic>> contacts() async => [];
  @override
  Future<List<dynamic>> invitations() async => [
    {'id': 'p', 'owner_name': 'Red de ejemplo'},
  ];
  @override
  Future<List<dynamic>> authorizedSubjects() async => [];
  @override
  Future<void> acceptInvitation(String id, bool accept) async {
    if (accept && id == 'p') calls++;
  }

  @override
  Future<List<dynamic>> cases() async => [];
  @override
  Future<List<dynamic>> welfareChecks() async => [
    {
      'id': 'w',
      'is_subject': false,
      'is_requester': false,
      'subject_name': 'Persona de prueba',
      'status': 'CHECK_REQUESTED',
      'quorum_count': 1,
      'quorum_required': 2,
      'closed': false,
    },
  ];
  @override
  Future<Map<String, dynamic>> confirmQuorum(String id, String response) async {
    if (id == 'w' && response == 'ALSO_CONCERNED') calls++;
    return {};
  }
}

void main() {
  testWidgets('Registro de adultos exige confirmación antes del envío', (
    t,
  ) async {
    final api = LocalApi();
    bool logged = false;
    await t.pumpWidget(
      MaterialApp(home: LoginScreen(api: api, onLogged: () => logged = true)),
    );
    await t.tap(find.text('Crear mi cuenta'));
    await t.pumpAndSettle();
    for (final item
        in [
          'Lucía',
          'prueba@example.com',
          'clave-de-prueba-2026',
        ].asMap().entries) {
      await t.enterText(find.byType(TextField).at(item.key), item.value);
    }
    Future<void> tap(String s) async {
      await t.ensureVisible(find.text(s));
      await t.pumpAndSettle();
      await t.tap(find.text(s));
      await t.pumpAndSettle();
    }

    await tap('Crear cuenta');
    expect(api.calls, 0);
    await tap('Tengo 18 años o más');
    await tap('Crear cuenta');
    expect(api.calls, 2);
    expect(logged, isTrue);
  });
  testWidgets('Invitación atribuida a su titular y aceptación', (t) async {
    final api = LocalApi();
    await t.pumpWidget(
      MaterialApp(home: Scaffold(body: PeopleScreen(api: api))),
    );
    await t.pumpAndSettle();
    expect(find.text('Red de ejemplo'), findsOneWidget);
    await t.tap(find.text('Aceptar'));
    await t.pumpAndSettle();
    expect(api.calls, 1);
  });
  testWidgets('Tercer contacto puede votar pero no cerrar', (t) async {
    final api = LocalApi();
    await t.pumpWidget(
      MaterialApp(
        theme: ThemeData.dark(),
        home: Scaffold(body: CasesScreen(api: api)),
      ),
    );
    await t.pumpAndSettle();
    expect(find.text('Cerrar solicitud'), findsNothing);
    expect(find.text('Quórum · 1 de 2'), findsOneWidget);
    await t.tap(find.text('También me preocupa'));
    await t.pumpAndSettle();
    expect(api.calls, 1);
  });
}
