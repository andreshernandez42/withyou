import 'package:geolocator/geolocator.dart';
import 'api_service.dart';

class LocationService {
  final ApiService api;
  LocationService(this.api);

  Future<bool> ensurePermission() async {
    if (!await Geolocator.isLocationServiceEnabled()) return false;
    var p = await Geolocator.checkPermission();
    if (p == LocationPermission.denied)
      p = await Geolocator.requestPermission();
    return p == LocationPermission.whileInUse || p == LocationPermission.always;
  }

  Future<Map<String, dynamic>?> captureAndUpload({
    bool Function()? allowed,
  }) async {
    if (!await ensurePermission()) return null;
    final pos = await Geolocator.getCurrentPosition(
      locationSettings: const LocationSettings(
        accuracy: LocationAccuracy.high,
        timeLimit: Duration(seconds: 20),
      ),
    );
    if (allowed != null && !allowed()) return null;
    if (allowed == null) {
      api.unsent = (
        lat: pos.latitude,
        lon: pos.longitude,
        accuracy: pos.accuracy,
        at: DateTime.now().toUtc(),
      );
      return api.retryCheckpoint();
    }
    return api.postCheckpoint(
      pos.latitude,
      pos.longitude,
      accuracy: pos.accuracy,
      movement: 'UNKNOWN',
    );
  }
}
