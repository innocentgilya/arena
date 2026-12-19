import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import 'core/api_client.dart';
import 'core/session.dart';
import 'core/studyarena_api.dart';
import 'core/theme.dart';
import 'router.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  final session = Session(StudyArenaApi(ApiClient()))..start();
  runApp(StudyArenaApp(session: session));
}

class StudyArenaApp extends StatefulWidget {
  const StudyArenaApp({super.key, required this.session});

  final Session session;

  @override
  State<StudyArenaApp> createState() => _StudyArenaAppState();
}

class _StudyArenaAppState extends State<StudyArenaApp> {
  late final GoRouter _router = buildRouter(widget.session);

  @override
  void dispose() {
    _router.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ChangeNotifierProvider.value(
      value: widget.session,
      child: MaterialApp.router(
        title: 'StudyArena',
        debugShowCheckedModeBanner: false,
        theme: buildTheme(Brightness.light),
        themeMode: ThemeMode.light, // white pages, as on the website
        darkTheme: buildTheme(Brightness.dark),
        routerConfig: _router,
      ),
    );
  }
}
