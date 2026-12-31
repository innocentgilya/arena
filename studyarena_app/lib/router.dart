import 'package:go_router/go_router.dart';

import 'core/models.dart';
import 'core/session.dart';
import 'screens/account_screen.dart';
import 'screens/auth_screen.dart';
import 'screens/catalog_screen.dart';
import 'screens/compete_screen.dart';
import 'screens/exam_screen.dart';
import 'screens/exams_screen.dart';
import 'screens/home_screen.dart';
import 'screens/learn_screen.dart';
import 'screens/practice_screen.dart';
import 'screens/topic_path_screen.dart';
import 'screens/plans_screen.dart';
import 'screens/profile_form_screen.dart';
import 'screens/profiles_screen.dart';
import 'screens/questions_screen.dart';
import 'screens/reader_screen.dart';
import 'screens/shelf_screen.dart';
import 'screens/splash_screen.dart';
import 'screens/tournaments_screen.dart';
import 'screens/trophies_screen.dart';
import 'widgets/adaptive_shell.dart';
import 'widgets/motion.dart';

const _publicPaths = {'/login', '/register'};

/// Screens that work without a chosen profile.
const _accountPaths = ['/profiles', '/plans'];

GoRouter buildRouter(Session session) {
  return GoRouter(
    initialLocation: '/home',
    refreshListenable: session,
    redirect: (context, state) {
      final path = state.uri.path;
      if (!session.introDone) return path == '/splash' ? null : '/splash';
      switch (session.status) {
        case AuthStatus.starting:
          return path == '/splash' ? null : '/splash';
        case AuthStatus.signedOut:
          return _publicPaths.contains(path) ? null : '/login';
        case AuthStatus.signedIn:
          if (_publicPaths.contains(path) || path == '/splash') {
            return session.activeProfile == null ? '/profiles' : '/home';
          }
          final needsProfile = !_accountPaths.any(path.startsWith);
          if (needsProfile && session.activeProfile == null) return '/profiles';
          return null;
      }
    },
    routes: [
      GoRoute(path: '/splash', builder: (_, __) => const SplashScreen()),
      GoRoute(
        path: '/login',
        pageBuilder: (_, s) =>
            fadePage(const AuthScreen(register: false), key: s.pageKey),
      ),
      GoRoute(
        path: '/register',
        pageBuilder: (_, s) =>
            fadePage(const AuthScreen(register: true), key: s.pageKey),
      ),
      GoRoute(path: '/plans', builder: (_, __) => const PlansScreen()),
      GoRoute(
        path: '/profiles',
        builder: (_, __) => const ProfilesScreen(),
        routes: [
          GoRoute(path: 'new', builder: (_, __) => const ProfileFormScreen()),
          GoRoute(
            path: ':id/edit',
            builder: (_, s) => ProfileFormScreen(
              profileId: int.parse(s.pathParameters['id']!),
            ),
          ),
        ],
      ),
      GoRoute(
        path: '/read/:kind/:id',
        builder: (_, s) => ReaderScreen(
          kind: s.pathParameters['kind'] == 'paper'
              ? ItemKind.pastPaper
              : ItemKind.book,
          id: int.parse(s.pathParameters['id']!),
        ),
      ),
      GoRoute(path: '/account', builder: (_, __) => const AccountScreen()),
      GoRoute(path: '/shelf', builder: (_, __) => const ShelfScreen()),
      GoRoute(
        path: '/learn/topic/:id',
        builder: (_, s) =>
            TopicPathScreen(topicId: int.parse(s.pathParameters['id']!)),
        routes: [
          GoRoute(
            path: 'practice/:step',
            builder: (_, s) =>
                PracticeScreen(stepId: int.parse(s.pathParameters['step']!)),
          ),
        ],
      ),
      GoRoute(
        path: '/tournaments',
        builder: (_, __) => const TournamentsScreen(),
        routes: [
          GoRoute(
            path: ':id',
            builder: (_, s) =>
                TournamentScreen(id: int.parse(s.pathParameters['id']!)),
          ),
        ],
      ),
      GoRoute(
        path: '/exams/:id',
        builder: (_, s) =>
            ExamScreen(examId: int.parse(s.pathParameters['id']!)),
      ),
      ShellRoute(
        builder: (_, state, child) =>
            AdaptiveShell(location: state.uri.path, child: child),
        routes: [
          GoRoute(
            path: '/home',
            pageBuilder: (_, s) => fadePage(const HomeScreen(), key: s.pageKey),
          ),
          GoRoute(
            path: '/learn',
            pageBuilder: (_, s) =>
                fadePage(const LearnScreen(), key: s.pageKey),
          ),
          GoRoute(
            path: '/exams',
            pageBuilder: (_, s) =>
                fadePage(const ExamsScreen(), key: s.pageKey),
          ),
          GoRoute(
            path: '/compete',
            pageBuilder: (_, s) =>
                fadePage(const CompeteScreen(), key: s.pageKey),
          ),
          GoRoute(
            path: '/trophies',
            pageBuilder: (_, s) =>
                fadePage(const TrophiesScreen(), key: s.pageKey),
          ),
          GoRoute(
            path: '/library',
            pageBuilder: (_, s) =>
                fadePage(const LibraryScreen(), key: s.pageKey),
          ),
          GoRoute(
            path: '/community',
            pageBuilder: (_, s) =>
                fadePage(const QuestionsScreen(), key: s.pageKey),
          ),
        ],
      ),
    ],
  );
}
