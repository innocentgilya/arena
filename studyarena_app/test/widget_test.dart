import 'package:flutter/material.dart';
import 'package:flutter_math_fork/flutter_math.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:provider/provider.dart';
import 'package:studyarena/core/api_client.dart';
import 'package:studyarena/core/learning_models.dart';
import 'package:studyarena/core/models.dart';
import 'package:studyarena/core/session.dart';
import 'package:studyarena/core/studyarena_api.dart';
import 'package:studyarena/screens/auth_screen.dart';
import 'package:studyarena/screens/home_screen.dart';
import 'package:studyarena/screens/splash_screen.dart';
import 'package:studyarena/screens/tournaments_screen.dart';
import 'package:studyarena/widgets/adaptive_shell.dart';
import 'package:studyarena/widgets/celebration.dart';
import 'package:studyarena/widgets/compete_widgets.dart';
import 'package:studyarena/widgets/math_text.dart';
import 'package:studyarena/widgets/question_view.dart';

Widget _wrap(Widget child, {Size size = const Size(400, 800)}) {
  return ChangeNotifierProvider(
    create: (_) => Session(StudyArenaApi(ApiClient())),
    child: MediaQuery(
      data: MediaQueryData(size: size),
      child: MaterialApp(home: child),
    ),
  );
}

void main() {
  testWidgets('sign-up form validates before calling the server', (
    tester,
  ) async {
    await tester.pumpWidget(_wrap(const AuthScreen(register: true)));

    await tester.tap(find.text('Form 2'));
    final next = find.widgetWithText(FilledButton, 'Continue');
    await tester.ensureVisible(next);
    await tester.tap(next);
    await tester.pump();
    final create = find.widgetWithText(FilledButton, 'Create account');
    await tester.ensureVisible(create);
    await tester.tap(create);
    await tester.pump();

    expect(find.text('Enter a valid email'), findsOneWidget);
    expect(find.text('Required'), findsNWidgets(2));
    expect(
      find.text('Please accept them to create an account'),
      findsOneWidget,
    );
    expect(find.text('If you are under 18, ask them first'), findsOneWidget);
  });

  testWidgets('phones get a bottom navigation bar', (tester) async {
    tester.view.physicalSize = const Size(400, 800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);

    await tester.pumpWidget(
      _wrap(const AdaptiveShell(location: '/trophies', child: SizedBox())),
    );
    expect(find.byType(NavigationBar), findsOneWidget);
    expect(find.byType(NavigationRail), findsNothing);
    final bar = tester.widget<NavigationBar>(find.byType(NavigationBar));
    expect(bar.destinations.length, 5); // Home, Learn, Exams, Compete, Library
    expect(bar.selectedIndex, 3); // trophies live under Compete
  });

  testWidgets('tablets and the web get a navigation rail', (tester) async {
    tester.view.physicalSize = const Size(1200, 800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);

    await tester.pumpWidget(
      _wrap(
        const AdaptiveShell(location: '/exams', child: SizedBox()),
        size: const Size(1200, 800),
      ),
    );
    expect(find.byType(NavigationRail), findsOneWidget);
    expect(find.byType(NavigationBar), findsNothing);
    final rail = tester.widget<NavigationRail>(find.byType(NavigationRail));
    expect(rail.selectedIndex, 2);
  });

  testWidgets('the start-up animation plays, then lets the app in', (
    tester,
  ) async {
    final session = Session(StudyArenaApi(ApiClient()));
    await tester.pumpWidget(
      ChangeNotifierProvider.value(
        value: session,
        child: const MaterialApp(home: SplashScreen()),
      ),
    );
    // It begins in the exact middle, where the phone's own start-up picture is.
    final middle = tester.getCenter(find.byType(Scaffold));
    final fan = find.byKey(const Key('splash-fan'));
    expect(tester.getCenter(fan), offsetMoreOrLessEquals(middle, epsilon: 1));
    await tester.pump(const Duration(milliseconds: 500));
    expect(session.introDone, isFalse);
    await tester.pump(const Duration(seconds: 2));
    await tester.pump();
    // At the end the fan and the name are centred together.
    final line = find.text('Practice makes perfect');
    final logo = tester.getRect(fan).expandToInclude(tester.getRect(line));
    expect(logo.center, offsetMoreOrLessEquals(middle, epsilon: 6));
    expect(tester.getCenter(line).dx, moreOrLessEquals(middle.dx, epsilon: 1));
    expect(session.introDone, isTrue);
    expect(find.text('Practice makes perfect'), findsOneWidget);
  });

  testWidgets('maths between dollar signs renders as formulas', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(body: MathText(r'Solve $2^{x} = 32$ now.')),
      ),
    );
    expect(find.byType(Math), findsOneWidget);
    expect(find.textContaining('Solve'), findsOneWidget);
  });

  testWidgets('multiple-choice options can be picked', (tester) async {
    int? picked;
    final q = PracticeQuestion.fromJson({
      'id': 1,
      'kind': 'mcq',
      'difficulty': 2,
      'stem': r'Evaluate $\log_{10} 100$.',
      'choices': ['10', '2', '100', '1'],
      'hint': '',
    });
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SingleChildScrollView(
            child: QuestionView(
              question: q,
              selectedIndex: null,
              onSelect: (i) => picked = i,
            ),
          ),
        ),
      ),
    );
    await tester.tap(find.text('2'));
    expect(picked, 1);
  });

  testWidgets('trophies show earned and locked states', (tester) async {
    final earned = Trophy.fromJson({
      'code': 'streak-7',
      'name': 'Week warrior',
      'description': 'Keep a 7-day streak.',
      'icon': 'flame',
      'tier': 'silver',
      'color': '#7b8aa8',
      'group': 'Streaks',
      'earned': true,
      'earned_at': '2026-12-19T10:00:00Z',
      'progress': 7,
      'target': 7,
    });
    final locked = Trophy.fromJson({
      'code': 'answers-100',
      'name': 'Century',
      'description': 'Answer 100 questions.',
      'icon': 'target',
      'tier': 'bronze',
      'color': '#c2773a',
      'group': 'Practice',
      'earned': false,
      'earned_at': null,
      'progress': 25,
      'target': 100,
    });
    expect(earned.color, 0xFF7B8AA8);
    expect(locked.fill, 0.25);
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: Row(
            children: [
              TrophyBadge(trophy: earned),
              TrophyBadge(trophy: locked),
            ],
          ),
        ),
      ),
    );
    expect(find.byIcon(celebrationIcon('flame')), findsOneWidget);
    expect(find.byType(Icon), findsNWidgets(3)); // two medals and one lock
  });

  testWidgets('celebrations show one card at a time', (tester) async {
    final items = Celebration.listFrom([
      {
        'kind': 'trophy',
        'title': 'Trophy unlocked: Champion',
        'message': 'Win a weekly challenge.',
        'icon': 'trophy',
        'tier': 'diamond',
        'color': '#3b82f6',
      },
      {
        'kind': 'goal',
        'title': 'Daily goal reached!',
        'message': '10 questions today.',
        'icon': 'check-circle',
      },
    ]);
    await tester.pumpWidget(
      MaterialApp(
        home: Builder(
          builder: (context) => Scaffold(
            body: TextButton(
              onPressed: () => showCelebrations(context, items),
              child: const Text('go'),
            ),
          ),
        ),
      ),
    );
    await tester.tap(find.text('go'));
    await tester.pump(const Duration(seconds: 1));
    expect(find.text('Trophy unlocked: Champion'), findsOneWidget);
    expect(find.text('1 of 2'), findsOneWidget);
    await tester.tap(find.text('Next'));
    await tester.pump(const Duration(seconds: 1));
    expect(find.text('Daily goal reached!'), findsOneWidget);
    await tester.tap(find.text('Awesome!'));
    await tester.pumpAndSettle(const Duration(seconds: 4));
    expect(find.text('Daily goal reached!'), findsNothing);
  });

  testWidgets('tournament and monthly exam data show the right labels', (
    tester,
  ) async {
    final soon = DateTime.now().add(const Duration(days: 3));
    final t = TournamentSummary.fromJson({
      'id': 1,
      'title': 'Form 3 Maths Cup',
      'curriculum': '8-4-4',
      'for_grade': 'Grade 11',
      'prize': 'Certificate',
      'status': 'live',
      'starts_at': DateTime.now().toIso8601String(),
      'ends_at': soon.toIso8601String(),
      'rounds': 3,
      'entrants': 12,
      'joined': true,
      'can_join': false,
      'join_reason': 'You have already joined.',
      'my_status': 'Still in',
      'current_round': {
        'name': 'Qualifier',
        'state': 'open',
        'opens_at': DateTime.now().toIso8601String(),
        'closes_at': soon.toIso8601String(),
      },
    });
    await tester.pumpWidget(_wrap(Scaffold(body: TournamentCard(t: t))));
    await tester.pumpAndSettle();
    expect(find.text('Form 3 Maths Cup'), findsOneWidget);
    expect(find.text('Live'), findsOneWidget);
    expect(find.text('Still in'), findsOneWidget);
    expect(find.textContaining('Qualifier closes'), findsOneWidget);

    final monthly = ChallengeInfo.fromJson({
      'id': 2,
      'title': 'January 2027 exam',
      'curriculum': '8-4-4',
      'kind': 'monthly',
      'closes_at': soon.toIso8601String(),
      'open': true,
      'question_count': 40,
      'time_limit_minutes': 60,
      'bonus_xp': 75,
      'players': 4,
      'attempt': null,
      'top': [],
    });
    await tester.pumpWidget(
      _wrap(Scaffold(body: ChallengeCard(challenge: monthly))),
    );
    await tester.pump();
    expect(find.textContaining('MONTHLY EXAM'), findsOneWidget);
    expect(find.text('40 questions'), findsOneWidget);
    expect(find.text('Start the exam'), findsOneWidget);
  });

  testWidgets('renewal banner explains when the plan ends', (tester) async {
    Widget banner(Map<String, dynamic> json) => MaterialApp(
      home: Scaffold(body: RenewalBanner(renewal: Renewal.fromJson(json))),
    );

    final ending = {
      'state': 'ending',
      'days_left': 2,
      'plan': 'Oak',
      'valid_until': '2027-01-10',
    };
    expect(Renewal.fromJson(ending).needsAttention, isTrue);
    await tester.pumpWidget(banner(ending));
    expect(find.text('Your Oak plan ends in 2 days'), findsOneWidget);

    await tester.pumpWidget(banner({...ending, 'days_left': 0}));
    expect(find.text('Your Oak plan ends today'), findsOneWidget);

    await tester.pumpWidget(
      banner({...ending, 'state': 'expired', 'days_left': -3}),
    );
    expect(find.text('Your Oak plan has ended'), findsOneWidget);
    expect(find.text('Details'), findsOneWidget);
    expect(find.textContaining('enew'), findsNothing);

    expect(
      Renewal.fromJson({'state': 'active', 'days_left': 20}).needsAttention,
      isFalse,
    );
  });
}
