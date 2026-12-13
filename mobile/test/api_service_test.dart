import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:with_you/services/api_service.dart';

void main() {
  test(
    'Safety response carries the event ID and authenticated status',
    () async {
      final api = ApiService(
        client: MockClient((request) async {
          expect(request.url.path.endsWith('/safety/respond'), isTrue);
          expect(request.headers['Authorization'], 'Bearer test-token');
          expect(jsonDecode(request.body), {
            'status': 'HELP_REQUIRED',
            'event_id': 'event-1',
            'welfare_check_id': null,
          });
          return http.Response('{"status":"HELP_REQUIRED"}', 200);
        }),
      )..token = 'test-token';
      expect(
        (await api.respondSafety(
          'HELP_REQUIRED',
          eventId: 'event-1',
        ))['status'],
        'HELP_REQUIRED',
      );
      api.dispose();
    },
  );
  test('Server failure does not expose technical details', () async {
    final api = ApiService(
      client: MockClient(
        (_) async =>
            http.Response('{"detail":"database internal secret"}', 500),
      ),
    );
    await expectLater(
      api.me(),
      throwsA(
        isA<ApiException>().having(
          (e) => e.message,
          'friendly message',
          isNot(contains('secret')),
        ),
      ),
    );
    api.dispose();
  });

  test('Un corte conserva la hora original y reintenta una sola vez', () async {
    int n = 0;
    final stamp = DateTime.now().toUtc().subtract(const Duration(seconds: 20));
    final api = ApiService(
      client: MockClient((r) async {
        n++;
        expect(jsonDecode(r.body)['created_at'], stamp.toIso8601String());
        if (n == 1) throw http.ClientException('offline');
        return http.Response('{"id":"stored"}', 201);
      }),
    );
    api.unsent = (lat: 4.71, lon: -74.0, accuracy: 9.0, at: stamp);
    await expectLater(api.retryCheckpoint(), throwsA(isA<ApiException>()));
    expect(api.unsent, isNotNull);
    final r = await api.retryCheckpoint();
    expect(r!['id'], 'stored');
    expect(api.unsent, isNull);
    await api.retryCheckpoint();
    expect(n, 2);
  });
}
