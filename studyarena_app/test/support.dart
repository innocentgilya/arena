import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:go_router/go_router.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:studyarena/core/api_client.dart';
import 'package:studyarena/core/session.dart';
import 'package:studyarena/core/studyarena_api.dart';
import 'package:studyarena/core/theme.dart';

/// A stand-in server that gives real replies recorded from Django (made-up learners).
class FakeServer {
  FakeServer()
    : replies =
          jsonDecode(File('test/fixtures/api.json').readAsStringSync())
              as Map<String, dynamic> {
    // no trophy pop-up over the screen being tested
    (replies['learn/stats/'] as Map)['celebrations'] = [];
    // the recorded week always ends today
    final week = (replies['learn/stats/'] as Map)['week'] as List;
    for (final (i, d) in week.indexed) {
      final day = DateTime.now().subtract(Duration(days: week.length - 1 - i));
      (d as Map)['date'] = day.toIso8601String().substring(0, 10);
    }
  }

  final Map<String, dynamic> replies;
  final List<String> calls = [];

  /// Every body posted to the offline sync address.
  final List<Map<String, dynamic>> synced = [];
  bool online = true;

  Future<http.Response> handle(http.Request r) async {
    if (!online) throw const SocketException('no internet');
    final path = r.url.path.replaceFirst('/api/', '');
    calls.add(path);
    if (path == 'learn/offline/sync/') {
      final body = jsonDecode(r.body) as Map<String, dynamic>;
      synced.add(body);
      final ids = [for (final a in body['answers'] as List) a['id']];
      return _json({'done': ids, 'saved': ids.length, 'refused': []});
    }
    final reply = replies[path];
    return reply == null && !replies.containsKey(path)
        ? http.Response('{"detail": "Not found: $path"}', 404)
        : _json(reply);
  }

  static http.Response _json(Object? data) => http.Response.bytes(
    utf8.encode(jsonEncode(data)),
    200,
    headers: {'content-type': 'application/json'},
  );

  /// Signed in, with the first profile studying.
  Future<Session> session() async {
    FlutterSecureStorage.setMockInitialValues({
      'access_token': 'a',
      'refresh_token': 'r',
      'active_profile_id': '1',
    });
    SharedPreferences.setMockInitialValues({});
    final s = Session(StudyArenaApi(ApiClient(httpClient: MockClient(handle))));
    await s.start();
    await s.catchUp();
    return s;
  }
}

Widget host(Session session, Widget screen) => ChangeNotifierProvider.value(
  value: session,
  child: MaterialApp.router(
    debugShowCheckedModeBanner: false,
    theme: buildTheme(),
    routerConfig: GoRouter(
      routes: [GoRoute(path: '/', builder: (_, __) => screen)],
      errorBuilder: (_, s) => Scaffold(body: Text('went to ${s.uri}')),
    ),
  ),
);
