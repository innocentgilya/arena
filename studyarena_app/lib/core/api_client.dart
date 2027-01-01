import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';

import 'package:http/http.dart' as http;

import 'config.dart';
import 'key_store.dart';
import 'offline.dart';

class ApiException implements Exception {
  ApiException(this.statusCode, this.message);

  final int statusCode;
  final String message;

  bool get isUnauthorized => statusCode == 401;
  bool get isForbidden => statusCode == 403;

  /// The server could not be reached.
  bool get isOffline => statusCode == 0;

  @override
  String toString() => message;
}

/// Talks JSON to the Django REST API and keeps the JWT tokens fresh.
class ApiClient {
  ApiClient({KeyStore storage = const KeyStore(), http.Client? httpClient})
    : _storage = storage,
      _http = httpClient ?? http.Client();

  static const _accessKey = 'access_token';
  static const _refreshKey = 'refresh_token';

  final KeyStore _storage;
  final http.Client _http;
  final Offline store = Offline();

  /// True from the first request that can't reach the server until one that does.
  final ValueNotifier<bool> offline = ValueNotifier(false);
  String? _access;
  String? _refresh;

  /// Called when the refresh token is no longer accepted.
  void Function()? onSessionExpired;

  bool get hasSession => _refresh != null;

  Future<void> loadTokens() async {
    _access = await _storage.read(_accessKey);
    _refresh = await _storage.read(_refreshKey);
  }

  Future<void> saveTokens(String access, String refresh) async {
    _access = access;
    _refresh = refresh;
    await _storage.write(_accessKey, access);
    await _storage.write(_refreshKey, refresh);
  }

  Future<void> clearTokens() async {
    _access = null;
    _refresh = null;
    await _storage.delete(_accessKey);
    await _storage.delete(_refreshKey);
  }

  Uri _uri(String path, [Map<String, String>? query]) {
    final uri = Uri.parse('$apiBaseUrl/api/$path');
    return query == null || query.isEmpty
        ? uri
        : uri.replace(queryParameters: query);
  }

  Map<String, String> _headers({bool json = true}) => {
    'Accept': 'application/json',
    if (json) 'Content-Type': 'application/json',
    if (_access != null) 'Authorization': 'Bearer $_access',
  };

  // ------------------------------------------------------------ public verbs

  /// Without internet this returns the last copy, if there is one.
  Future<dynamic> get(String path, {Map<String, String>? query}) async {
    final key = Uri(queryParameters: query).query;
    try {
      final res = await _withRefresh(
        () => _http.get(_uri(path, query), headers: _headers()),
      );
      _throwIfError(res);
      final body = utf8.decode(res.bodyBytes);
      if (body.isEmpty) return null;
      await store.remember(path, key, body);
      return jsonDecode(body);
    } on ApiException catch (e) {
      if (!e.isOffline) rethrow;
      final copy = await store.recall(path, key);
      if (copy == null) rethrow;
      return copy;
    }
  }

  Future<dynamic> post(String path, [Object? body]) => _json(
    () => _http.post(
      _uri(path),
      headers: _headers(),
      body: jsonEncode(body ?? {}),
    ),
  );

  Future<dynamic> patch(String path, Object body) => _json(
    () => _http.patch(_uri(path), headers: _headers(), body: jsonEncode(body)),
  );

  Future<dynamic> delete(String path) =>
      _json(() => _http.delete(_uri(path), headers: _headers()));

  Future<Uint8List> getBytes(String path, {Map<String, String>? query}) async {
    final res = await _withRefresh(
      () => _http.get(_uri(path, query), headers: _headers(json: false)),
    );
    _throwIfError(res);
    return res.bodyBytes;
  }

  /// Multipart request, used for forms that carry an image.
  Future<dynamic> multipart(
    String method,
    String path, {
    required Map<String, String> fields,
    String? fileField,
    Uint8List? fileBytes,
    String? fileName,
  }) {
    return _json(() async {
      final req = http.MultipartRequest(method, _uri(path))
        ..headers.addAll(_headers(json: false))
        ..fields.addAll(fields);
      if (fileField != null && fileBytes != null) {
        req.files.add(
          http.MultipartFile.fromBytes(
            fileField,
            fileBytes,
            filename: fileName ?? 'upload.jpg',
          ),
        );
      }
      return http.Response.fromStream(await _http.send(req));
    });
  }

  // ------------------------------------------------------------ internals

  Future<dynamic> _json(Future<http.Response> Function() send) async {
    final res = await _withRefresh(send);
    _throwIfError(res);
    if (res.body.isEmpty) return null;
    return jsonDecode(utf8.decode(res.bodyBytes));
  }

  Future<http.Response> _withRefresh(
    Future<http.Response> Function() send,
  ) async {
    const wait = Duration(seconds: 20);
    try {
      var res = await send().timeout(wait);
      if (res.statusCode == 401 && _refresh != null && await _refreshAccess()) {
        res = await send().timeout(wait);
      }
      offline.value = false;
      return res;
    } catch (_) {
      offline.value = true;
      throw ApiException(0, 'No internet. Connect and try again.');
    }
  }

  Future<bool> _refreshAccess() async {
    final res = await _http
        .post(
          _uri('auth/refresh/'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'refresh': _refresh}),
        )
        .timeout(const Duration(seconds: 20));
    // a server problem is no reason to sign anyone out
    if (res.statusCode >= 500) return false;
    if (res.statusCode != 200) {
      await clearTokens();
      onSessionExpired?.call();
      return false;
    }
    final data = jsonDecode(res.body) as Map<String, dynamic>;
    _access = data['access'] as String;
    await _storage.write(_accessKey, _access);
    if (data['refresh'] is String) {
      _refresh = data['refresh'] as String;
      await _storage.write(_refreshKey, _refresh);
    }
    return true;
  }

  void _throwIfError(http.Response res) {
    if (res.statusCode < 400) return;
    throw ApiException(res.statusCode, _errorMessage(res));
  }

  /// Flattens DRF errors ({"detail": ...} or {"field": ["msg"]}) into one line.
  static String _errorMessage(http.Response res) {
    try {
      final data = jsonDecode(utf8.decode(res.bodyBytes));
      if (data is Map) {
        if (data['detail'] != null) return data['detail'].toString();
        return data.entries
            .map((e) {
              final value = e.value is List
                  ? (e.value as List).join(' ')
                  : e.value.toString();
              // "This password is too common." says enough; "This field is required." doesn't.
              return e.key != 'non_field_errors' && value.contains('This field')
                  ? '${e.key}: $value'
                  : value;
            })
            .join('\n');
      }
      if (data is List) return data.join('\n');
    } catch (_) {}
    return res.statusCode >= 500
        ? 'The StudyArena server had a problem. Try again in a minute.'
        : 'The StudyArena server refused this (error ${res.statusCode}). Tell us if it keeps happening.';
  }
}
