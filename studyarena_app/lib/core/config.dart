import 'package:flutter/foundation.dart';

/// Where the Django backend lives.
///
/// Override at build time:
///   flutter run --dart-define=API_BASE_URL=https://api.example.com
///
/// Defaults are for local development with `python manage.py runserver`:
///  * web: same host as the page, port 8000
///  * Android emulator: 10.0.2.2 is the host machine
///  * iOS simulator / desktop: localhost
const _fromEnvironment = String.fromEnvironment('API_BASE_URL');

String get apiBaseUrl {
  if (_fromEnvironment.isNotEmpty) return _fromEnvironment;
  if (kIsWeb) {
    final page = Uri.base;
    return '${page.scheme}://${page.host}:8000';
  }
  if (defaultTargetPlatform == TargetPlatform.android) {
    return 'http://10.0.2.2:8000';
  }
  return 'http://localhost:8000';
}

/// Media URLs come back absolute from most endpoints, but make sure.
String? absoluteMediaUrl(String? url) {
  if (url == null || url.isEmpty) return null;
  if (url.startsWith('http')) return url;
  return '$apiBaseUrl$url';
}
