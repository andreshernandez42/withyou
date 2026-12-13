import 'dart:convert';
import 'dart:async';
import 'package:http/http.dart' as http;
import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

class ApiException implements Exception {
  final int? statusCode;
  final String message;
  const ApiException(this.message, {this.statusCode});
  @override
  String toString() => message;
}

class ApiService {
  final http.Client _client;
  final FlutterSecureStorage _storage;
  Future<void>? _refreshing;
  Future<void> _sessionWrites = Future<void>.value();
  int _sessionGeneration = 0;
  String? token, refreshToken;
  ({double lat, double lon, double accuracy, DateTime at})? unsent;
  bool retrying = false;
  Future<Map<String, dynamic>?> retryCheckpoint() async {
    final p = unsent;
    if (p == null || retrying) return null;
    if (DateTime.now().difference(p.at) >= const Duration(hours: 24)) {
      unsent = null;
      return null;
    }
    retrying = true;
    try {
      final r = await postCheckpoint(
        p.lat,
        p.lon,
        accuracy: p.accuracy,
        createdAt: p.at,
        movement: 'UNKNOWN',
      );
      if (p == unsent) unsent = null;
      return r;
    } on ApiException catch (e) {
      if ([400, 403, 422].contains(e.statusCode) && p == unsent) unsent = null;
      rethrow;
    } finally {
      retrying = false;
    }
  }

  Future<List<dynamic>> nearby(double lat, double lon) async =>
      List<dynamic>.from(
        await _send(
          'GET',
          '/community/welfare-checks/nearby?latitude=$lat&longitude=$lon',
        ),
      );
  Future<void> communityReply(String id, String result) async {
    await _send('POST', '/welfare-checks/$id/community-verification', {
      'result': result,
    });
  }

  void Function()? onSessionExpired;

  ApiService({http.Client? client, FlutterSecureStorage? storage})
    : _client = client ?? http.Client(),
      _storage = storage ?? const FlutterSecureStorage();
  void dispose() => _client.close();
  static const String baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue:
        kIsWeb ? 'http://127.0.0.1:8000/api/v1' : 'http://10.0.2.2:8000/api/v1',
  );
  Map<String, String> get _headers => {
    'Content-Type': 'application/json',
    if (token != null) 'Authorization': 'Bearer $token',
  };

  Future<http.Response> _get(Uri uri, {Map<String, String>? headers}) =>
      _authorized(uri, () => _client.get(uri, headers: _headers));
  Future<http.Response> _post(
    Uri uri, {
    Map<String, String>? headers,
    Object? body,
  }) =>
      _authorized(uri, () => _client.post(uri, headers: _headers, body: body));

  Future<http.Response> _authorized(
    Uri uri,
    Future<http.Response> Function() send,
  ) async {
    final generation = _sessionGeneration;
    final usedToken = token;
    final response = await _request(send);
    if (generation != _sessionGeneration)
      throw const ApiException('La sesión cambió. Vuelve a intentarlo.');
    if (response.statusCode != 401 || uri.path.contains('/auth/'))
      return response;
    if (refreshToken == null) {
      await _clearSession();
      onSessionExpired?.call();
      return response;
    }
    // Concurrent requests reuse the same rotation. A late 401 from the old token
    // retries with the already rotated session instead of rotating it again.
    if (token == usedToken) await _refreshOnce();
    if (generation != _sessionGeneration)
      throw const ApiException('La sesión cambió. Vuelve a intentarlo.');
    if (token == null)
      throw const ApiException(
        'Tu sesión venció. Vuelve a iniciar sesión.',
        statusCode: 401,
      );
    final retried = await _request(send);
    if (retried.statusCode == 401) {
      await _clearSession();
      onSessionExpired?.call();
    }
    return retried;
  }

  Future<http.Response> _request(
    Future<http.Response> Function() action,
  ) async {
    try {
      return await action().timeout(const Duration(seconds: 30));
    } on TimeoutException {
      throw const ApiException(
        'La conexión tardó demasiado. Inténtalo de nuevo.',
      );
    } on http.ClientException {
      throw const ApiException(
        'No pudimos conectar. Revisa tu conexión e inténtalo de nuevo.',
      );
    }
  }

  Future<void> restoreToken() async {
    final saved = await _storage.read(key: 'session');
    if (saved != null) {
      final data = Map<String, dynamic>.from(jsonDecode(saved));
      token = data['access_token'] as String?;
      refreshToken = data['refresh_token'] as String?;
    } else {
      token = await _storage.read(key: 'access_token');
    }
  }

  Future<void> _writeSession(Future<void> Function() action) {
    final task = _sessionWrites.then((_) => action());
    _sessionWrites = task.then<void>(
      (_) {},
      onError: (Object error, StackTrace stack) {},
    );
    return task;
  }

  Future<void> _saveSession(
    Map<String, dynamic> data,
    int generation,
  ) => _writeSession(() async {
    if (generation != _sessionGeneration) return;
    final access = data['access_token'];
    final refresh = data['refresh_token'];
    if (access is! String ||
        access.isEmpty ||
        refresh is! String ||
        refresh.isEmpty) {
      throw const ApiException(
        'No pudimos validar la sesión. Vuelve a iniciar sesión.',
      );
    }
    // Persist the rotated pair in one storage write, never a mixed old/new pair.
    await _storage.write(
      key: 'session',
      value: jsonEncode({'access_token': access, 'refresh_token': refresh}),
    );
    if (generation != _sessionGeneration) return;
    token = access;
    refreshToken = refresh;
    await _storage.delete(key: 'access_token');
  });

  Future<void> _refreshOnce() {
    final existing = _refreshing;
    if (existing != null) return existing;
    final task = _rotateSession();
    _refreshing = task;
    return task.whenComplete(() {
      if (identical(_refreshing, task)) _refreshing = null;
    });
  }

  Future<void> _rotateSession() async {
    final generation = _sessionGeneration;
    final refresh = refreshToken;
    if (refresh == null)
      throw const ApiException('Vuelve a iniciar sesión.', statusCode: 401);
    try {
      final response = await _request(
        () => _client.post(
          Uri.parse('$baseUrl/auth/refresh'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'refresh_token': refresh}),
        ),
      );
      final data = Map<String, dynamic>.from(await _handle(response));
      await _saveSession(data, generation);
    } on ApiException catch (e) {
      if (e.statusCode == 401 && generation == _sessionGeneration) {
        await _clearSession();
        onSessionExpired?.call();
      }
      rethrow;
    }
  }

  Future<void> _clearSession() async {
    unsent = null;
    _sessionGeneration++;
    token = null;
    refreshToken = null;
    await _writeSession(() async {
      await _storage.delete(key: 'session');
      await _storage.delete(key: 'access_token');
    });
  }

  Future<void> logout() async {
    final access = token;
    final refresh = refreshToken;
    await _clearSession();
    if (access != null && refresh != null) {
      try {
        await _request(
          () => _client.post(
            Uri.parse('$baseUrl/auth/logout'),
            headers: {
              'Content-Type': 'application/json',
              'Authorization': 'Bearer $access',
            },
            body: jsonEncode({'refresh_token': refresh}),
          ),
        );
      } on ApiException catch (_) {
        // Local logout succeeds without connectivity; server sessions expire normally.
      }
    }
  }

  Future<dynamic> _handle(http.Response r) async {
    dynamic data;
    try {
      data = jsonDecode(utf8.decode(r.bodyBytes));
    } catch (_) {
      throw const ApiException(
        'La respuesta no pudo procesarse. Inténtalo de nuevo.',
      );
    }
    if (r.statusCode < 200 || r.statusCode >= 300) {
      final message = switch (r.statusCode) {
        401 =>
          r.request?.url.path.endsWith('/auth/login') == true
              ? 'Correo o contraseña incorrectos.'
              : 'Tu sesión venció. Vuelve a iniciar sesión.',
        403 => 'No tienes autorización para realizar esta acción.',
        404 => 'No hay información disponible todavía.',
        409 =>
          data is Map && data['detail'] is String
              ? data['detail'] as String
              : 'La información cambió. Actualiza e inténtalo de nuevo.',
        422 =>
          'Revisa los datos del formulario. Hay valores incompletos o no válidos.',
        _ => 'No pudimos completar la solicitud. Inténtalo de nuevo.',
      };
      throw ApiException(message, statusCode: r.statusCode);
    }
    return data;
  }

  Future<Map<String, dynamic>> login(String email, String password) async {
    final r = await _post(
      Uri.parse('$baseUrl/auth/login'),
      headers: _headers,
      body: jsonEncode({'email': email, 'password': password}),
    );
    final data = Map<String, dynamic>.from(await _handle(r));
    _sessionGeneration++;
    await _saveSession(data, _sessionGeneration);
    return data;
  }

  Future<Map<String, dynamic>> me() async => Map<String, dynamic>.from(
    await _handle(await _get(Uri.parse('$baseUrl/me'), headers: _headers)),
  );
  Future<List<dynamic>> users() async => List<dynamic>.from(
    await _handle(await _get(Uri.parse('$baseUrl/users'), headers: _headers)),
  );
  Future<List<dynamic>> contacts() async => List<dynamic>.from(
    await _handle(
      await _get(Uri.parse('$baseUrl/trusted-contacts'), headers: _headers),
    ),
  );
  Future<List<dynamic>> invitations() async => List<dynamic>.from(
    await _handle(
      await _get(
        Uri.parse('$baseUrl/trusted-contacts/invitations'),
        headers: _headers,
      ),
    ),
  );
  Future<void> acceptInvitation(String id, bool accept) async {
    await _handle(
      await _post(
        Uri.parse('$baseUrl/trusted-contacts/$id/accept'),
        headers: _headers,
        body: jsonEncode({'accept': accept}),
      ),
    );
  }

  Future<Map<String, dynamic>> addContact(
    String name,
    String email, {
    bool canView = false,
  }) async => Map<String, dynamic>.from(
    await _handle(
      await _post(
        Uri.parse('$baseUrl/trusted-contacts'),
        headers: _headers,
        body: jsonEncode({
          'contact_name': name,
          'contact_email': email,
          'can_view_checkpoint': canView,
        }),
      ),
    ),
  );
  Future<List<dynamic>> notifications({bool pendingOnly = true}) async =>
      List<dynamic>.from(
        await _handle(
          await _get(
            Uri.parse('$baseUrl/notifications?pending_only=$pendingOnly'),
            headers: _headers,
          ),
        ),
      );
  Future<void> markRead(String id) async {
    await _handle(
      await _post(
        Uri.parse('$baseUrl/notifications/$id/read'),
        headers: _headers,
      ),
    );
  }

  Future<Map<String, dynamic>> postCheckpoint(
    double lat,
    double lon, {
    double? accuracy,
    double? battery,
    String? network,
    String? movement,
    DateTime? createdAt,
  }) async => Map<String, dynamic>.from(
    await _handle(
      await _post(
        Uri.parse('$baseUrl/checkpoints'),
        headers: _headers,
        body: jsonEncode({
          'latitude': lat,
          'longitude': lon,
          'accuracy_m': accuracy,
          'battery_pct': battery,
          'network_type': network,
          'movement_state': movement,
          if (createdAt != null)
            'created_at': createdAt.toUtc().toIso8601String(),
        }),
      ),
    ),
  );
  Future<Map<String, dynamic>> latestCheckpoint() async =>
      Map<String, dynamic>.from(
        await _handle(
          await _get(
            Uri.parse('$baseUrl/checkpoints/me/latest'),
            headers: _headers,
          ),
        ),
      );
  Future<Map<String, dynamic>> respondSafety(
    String status, {
    String? eventId,
    String? welfareCheckId,
  }) async => Map<String, dynamic>.from(
    await _handle(
      await _post(
        Uri.parse('$baseUrl/safety/respond'),
        headers: _headers,
        body: jsonEncode({
          'status': status,
          'event_id': eventId,
          'welfare_check_id': welfareCheckId,
        }),
      ),
    ),
  );
  Future<Map<String, dynamic>> createTestEvent({
    String type = 'EARTHQUAKE',
    double magnitude = 6.6,
    double lat = 4.7110,
    double lon = -74.0721,
    double radius = 80,
  }) async => Map<String, dynamic>.from(
    await _handle(
      await _post(
        Uri.parse('$baseUrl/test/emergency-events'),
        headers: _headers,
        body: jsonEncode({
          'type': type,
          'source': 'TEST-$type',
          'severity': 'SEVERE',
          'certainty': 'OBSERVED',
          'urgency': 'IMMEDIATE',
          'latitude': lat,
          'longitude': lon,
          'radius_km': radius,
          'magnitude': type == 'EARTHQUAKE' ? magnitude : null,
          'depth_km': 20,
        }),
      ),
    ),
  );
  Future<Map<String, dynamic>> requestWelfare(
    String subjectId,
    String reason,
  ) async => Map<String, dynamic>.from(
    await _handle(
      await _post(
        Uri.parse('$baseUrl/welfare-checks'),
        headers: _headers,
        body: jsonEncode({'subject_user_id': subjectId, 'reason': reason}),
      ),
    ),
  );
  Future<List<dynamic>> welfareChecks() async => List<dynamic>.from(
    await _handle(
      await _get(Uri.parse('$baseUrl/welfare-checks'), headers: _headers),
    ),
  );
  Future<Map<String, dynamic>> confirmQuorum(
    String id,
    String response,
  ) async => Map<String, dynamic>.from(
    await _handle(
      await _post(
        Uri.parse('$baseUrl/welfare-checks/$id/quorum'),
        headers: _headers,
        body: jsonEncode({'response': response}),
      ),
    ),
  );
  Future<Map<String, dynamic>> openCase(
    String subjectId,
    String notes, {
    String? checkId,
  }) async => Map<String, dynamic>.from(
    await _handle(
      await _post(
        Uri.parse('$baseUrl/cases'),
        headers: _headers,
        body: jsonEncode({
          'subject_user_id': subjectId,
          'notes': notes,
          if (checkId != null) 'welfare_check_id': checkId,
        }),
      ),
    ),
  );
  Future<List<dynamic>> cases() async => List<dynamic>.from(
    await _handle(await _get(Uri.parse('$baseUrl/cases'), headers: _headers)),
  );
  Future<Map<String, dynamic>> startSafetyMode(List<String> contactIds) async =>
      Map<String, dynamic>.from(
        await _handle(
          await _post(
            Uri.parse('$baseUrl/personal-safety/start'),
            headers: _headers,
            body: jsonEncode({
              'notify_contact_ids': contactIds,
              'boost_minutes': 30,
            }),
          ),
        ),
      );
  Future<Map<String, dynamic>> sirdecPortal() async =>
      Map<String, dynamic>.from(
        await _handle(
          await _get(
            Uri.parse('$baseUrl/official/sirdec/public-portal'),
            headers: _headers,
          ),
        ),
      );
  Future<Map<String, dynamic>> sirdecPreview({int limit = 20}) async =>
      Map<String, dynamic>.from(
        await _handle(
          await _get(
            Uri.parse('$baseUrl/official/sirdec/preview?limit=$limit'),
            headers: _headers,
          ),
        ),
      );
  Future<Map<String, dynamic>> syncSgc() async => Map<String, dynamic>.from(
    await _handle(
      await _post(Uri.parse('$baseUrl/events/sync/sgc'), headers: _headers),
    ),
  );
  Future<Map<String, dynamic>> sgcStatus() async => Map<String, dynamic>.from(
    await _handle(
      await _get(Uri.parse('$baseUrl/official/sgc/status'), headers: _headers),
    ),
  );
  Future<List<dynamic>> pendingSafety() async => List<dynamic>.from(
    await _handle(
      await _get(Uri.parse('$baseUrl/safety/pending'), headers: _headers),
    ),
  );
  Future<Map<String, dynamic>> reportEmergency({String? eventId}) async =>
      Map<String, dynamic>.from(
        await _handle(
          await _post(
            Uri.parse('$baseUrl/sos'),
            headers: _headers,
            body: jsonEncode({
              'message': 'Emergencia reportada desde With You',
              if (eventId != null) 'event_id': eventId,
            }),
          ),
        ),
      );

  Future<dynamic> _send(
    String method,
    String path, [
    Map<String, dynamic>? data,
  ]) async {
    final uri = Uri.parse('$baseUrl$path');
    final body = data == null ? null : jsonEncode(data);
    final response = await _authorized(
      uri,
      () => switch (method) {
        'GET' => _client.get(uri, headers: _headers),
        'POST' => _client.post(uri, headers: _headers, body: body),
        'PUT' => _client.put(uri, headers: _headers, body: body),
        'PATCH' => _client.patch(uri, headers: _headers, body: body),
        'DELETE' => _client.delete(uri, headers: _headers),
        _ => throw ArgumentError('Método no admitido'),
      },
    );
    return _handle(response);
  }

  Future<void> register(String name, String email, String password) async {
    await _send('POST', '/auth/register', {
      'full_name': name.trim(),
      'email': email.trim(),
      'password': password,
      'is_minor': false,
      'locale': 'es-CO',
    });
  }

  Future<void> revokeContact(String id) async {
    await _send('DELETE', '/trusted-contacts/$id');
  }

  Future<void> updateContact(String id, Map<String, dynamic> data) async {
    await _send('PATCH', '/trusted-contacts/$id', data);
  }

  Future<List<dynamic>> authorizedSubjects() async =>
      List<dynamic>.from(await _send('GET', '/authorized-subjects'));
  Future<Map<String, dynamic>> activeSafetyMode() async =>
      Map<String, dynamic>.from(await _send('GET', '/personal-safety/active'));
  Future<void> stopSafetyMode(String id) async {
    await _send('POST', '/personal-safety/$id/stop');
  }

  Future<Map<String, dynamic>> activeSos() async =>
      Map<String, dynamic>.from(await _send('GET', '/sos/active'));
  Future<void> resolveSos(String id) async {
    await _send('POST', '/sos/$id/resolve');
  }

  Future<Map<String, dynamic>> contactCheckpoint(String id) async =>
      Map<String, dynamic>.from(await _send('GET', '/checkpoints/$id/latest'));
  Future<Map<String, dynamic>> welfareLocation(String id) async =>
      Map<String, dynamic>.from(
        await _send('GET', '/welfare-checks/$id/location'),
      );
  Future<void> closeWelfare(String id, String outcome) async {
    await _send('POST', '/welfare-checks/$id/close', {'outcome': outcome});
  }

  Future<List<dynamic>> policies() async =>
      List<dynamic>.from(await _send('GET', '/policies'));
  Future<void> savePolicy(String id, Map<String, dynamic> data) async {
    await _send('PUT', '/policies/$id', data);
  }

  Future<List<dynamic>> locationGrants() async =>
      List<dynamic>.from(await _send('GET', '/privacy/location-grants'));
  Future<void> revokeGrant(String id) async {
    await _send('DELETE', '/privacy/location-grants/$id');
  }

  Future<List<dynamic>> accessHistory() async =>
      List<dynamic>.from(await _send('GET', '/privacy/access-history'));
  Future<List<dynamic>> checkpointHistory() async =>
      List<dynamic>.from(await _send('GET', '/checkpoints/me/history'));
  Future<void> updateProfile({required bool communityOptIn}) async {
    await _send('PATCH', '/me', {'community_opt_in': communityOptIn});
  }

  Future<List<dynamic>> events() async =>
      List<dynamic>.from(await _send('GET', '/events'));
  Future<Map<String, dynamic>> caseDetail(String id) async =>
      Map<String, dynamic>.from(await _send('GET', '/cases/$id'));
  Future<void> updateCase(String id, String status, String notes) async {
    await _send('PATCH', '/cases/$id', {'status': status, 'notes': notes});
  }

  Future<void> addInstitutionalReference(
    String id,
    String source,
    String reference,
  ) async {
    await _send('POST', '/cases/$id/institutional-reference', {
      'source': source,
      'reference_number': reference,
      'status': 'REGISTERED',
    });
  }

  Future<Map<String, dynamic>> usgsStatus() async =>
      Map<String, dynamic>.from(await _send('GET', '/official/usgs/status'));
  Future<Map<String, dynamic>> usgs() async =>
      Map<String, dynamic>.from(await _send('POST', '/events/sync/usgs'));
  Future<void> activateCommunity(String id) async {
    await _send('POST', '/welfare-checks/$id/community/activate');
  }

  Future<List<dynamic>> safetyHistory() async =>
      List<dynamic>.from(await _send('GET', '/safety/history'));
}
