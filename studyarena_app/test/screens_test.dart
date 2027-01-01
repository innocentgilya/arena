import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:studyarena/core/models.dart';
import 'package:studyarena/core/session.dart';
import 'package:studyarena/screens/account_screen.dart';
import 'package:studyarena/screens/catalog_screen.dart';
import 'package:studyarena/screens/compete_screen.dart';
import 'package:studyarena/screens/exams_screen.dart';
import 'package:studyarena/screens/home_screen.dart';
import 'package:studyarena/screens/learn_screen.dart';
import 'package:studyarena/screens/plans_screen.dart';
import 'package:studyarena/screens/profiles_screen.dart';
import 'package:studyarena/screens/questions_screen.dart';
import 'package:studyarena/screens/reader_screen.dart';
import 'package:studyarena/screens/shelf_screen.dart';
import 'package:studyarena/screens/topic_path_screen.dart';
import 'package:studyarena/screens/tournaments_screen.dart';
import 'package:studyarena/screens/trophies_screen.dart';
import 'package:studyarena/widgets/brand.dart';
import 'package:studyarena/widgets/net_picture.dart';

import 'support.dart';

void main() {
  late FakeServer server;
  setUp(() => server = FakeServer());

  Future<Session> open(
    WidgetTester tester,
    Widget screen, {
    Size size = const Size(390, 844),
  }) async {
    tester.view.physicalSize = size;
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final session = await server.session();
    await tester.pumpWidget(host(session, screen));
    for (var i = 0; i < 12; i++) {
      await tester.pump(const Duration(milliseconds: 200));
    }
    return session;
  }

  final screens = <String, Widget Function()>{
    'Home': () => const HomeScreen(),
    'Learn': () => const LearnScreen(),
    'Topic': () => const TopicPathScreen(topicId: 25),
    'Exams': () => const ExamsScreen(),
    'Compete': () => const CompeteScreen(),
    'Library': () => const LibraryScreen(),
    'Shelf': () => const ShelfScreen(),
    'Community': () => const QuestionsScreen(),
    'Tournaments': () => const TournamentsScreen(),
    'Trophies': () => const TrophiesScreen(),
    'Your plan': () => const PlansScreen(),
    'Account': () => const AccountScreen(),
    'Profiles': () => const ProfilesScreen(),
  };
  for (final e in screens.entries) {
    for (final size in const [Size(360, 740), Size(1100, 800)]) {
      testWidgets('${e.key} opens at ${size.width.round()} wide', (
        tester,
      ) async {
        await open(tester, e.value(), size: size);
        expect(tester.takeException(), isNull);
        expect(find.byType(CircularProgressIndicator), findsNothing);
        expect(find.text('Try again'), findsNothing);
      });
    }
  }

  testWidgets('Try again works after a failed load', (tester) async {
    for (final screen in [
      () => const ExamsScreen(),
      () => const LearnScreen(),
      () => const TopicPathScreen(topicId: 999),
      () => const ShelfScreen(),
      () => const LibraryScreen(),
    ]) {
      server = FakeServer();
      final kept = {...server.replies};
      for (final p in [
        'learn/exams/',
        'learn/curricula/',
        'profiles/1/shelf/',
        'books/',
      ]) {
        server.replies.remove(p);
      }
      await open(tester, screen(), size: const Size(390, 1800));
      server.replies.addAll(kept);
      server.replies['learn/topics/999/'] = kept['learn/topics/25/'];
      await tester.ensureVisible(find.text('Try again').first);
      await tester.tap(find.text('Try again').first);
      for (var i = 0; i < 6; i++) {
        await tester.pump(const Duration(milliseconds: 200));
      }
      expect(tester.takeException(), isNull);
      expect(find.text('Try again'), findsNothing);
      await tester.pumpWidget(const SizedBox());
    }
  });

  testWidgets("Home's top bar stays while the page scrolls", (tester) async {
    await open(tester, const HomeScreen(), size: const Size(360, 560));
    final before = tester.getTopLeft(find.byType(Logo));
    final headline = tester.getTopLeft(find.byType(Headline)).dy;
    await tester.drag(find.byType(ListView).first, const Offset(0, -300));
    await tester.pump(const Duration(seconds: 1));
    expect(tester.getTopLeft(find.byType(Logo)), before);
    expect(
      find.byType(Headline).evaluate().isEmpty ||
          tester.getTopLeft(find.byType(Headline)).dy < headline,
      isTrue,
    );
  });

  testWidgets('the Library filters by class and subject', (tester) async {
    await open(tester, const LibraryScreen());
    expect(find.text('11 books'), findsOneWidget);
    await tester.tap(find.text('Filter'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Grade 8'));
    await tester.pumpAndSettle();
    expect(find.text('Show 2 books'), findsOneWidget);
    await tester.ensureVisible(find.widgetWithText(ChoiceChip, 'English'));
    await tester.tap(find.widgetWithText(ChoiceChip, 'English'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Show 1 book'));
    await tester.pumpAndSettle();
    expect(find.text('Filter (2)'), findsOneWidget);
    expect(find.text('Everyday English'), findsOneWidget);
    expect(find.text('Physics Practicals'), findsNothing);
    // search for something the filter hides, then show everything again
    await tester.enterText(find.byType(TextField), 'physics');
    await tester.pumpAndSettle();
    await tester.tap(find.text('Show all books'));
    await tester.pumpAndSettle();
    expect(find.text('11 books'), findsOneWidget);
  });

  group('the reader', () {
    const channel = MethodChannel('screen_protector');
    final asked = <String>[];
    var allowed = true;
    setUp(() {
      asked.clear();
      allowed = true;
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
          .setMockMethodCallHandler(channel, (call) async {
            asked.add('${call.method} after ${server.calls.length} calls');
            return allowed;
          });
    });

    testWidgets('blocks screenshots before a page is fetched', (tester) async {
      server.replies['books/1/'] = (server.replies['books/'] as List).first;
      server.replies['books/${server.replies['books/1/']['id']}/pages/'] = {
        'pages': [1.41, 1.41, 1.3],
      };
      await open(tester, const ReaderScreen(kind: ItemKind.book, id: 1));
      expect(asked.first, startsWith('preventScreenshotOn'));
      final before = int.parse(asked.first.split(' ')[2]);
      expect(
        server.calls.indexWhere((c) => c.startsWith('books/')),
        greaterThanOrEqualTo(before),
      );
      expect(find.text('Page 1 of 3'), findsOneWidget);
      await tester.tap(find.byTooltip('Next page'));
      await tester.pumpAndSettle();
      expect(find.text('Page 2 of 3'), findsOneWidget);
      await tester.pumpWidget(const SizedBox());
      expect(asked.last, startsWith('preventScreenshotOff'));
    });

    testWidgets('stays closed when screenshots cannot be blocked', (
      tester,
    ) async {
      allowed = false;
      await open(tester, const ReaderScreen(kind: ItemKind.book, id: 1));
      expect(find.textContaining('could not protect the book'), findsOneWidget);
      expect(server.calls.where((c) => c.startsWith('books/')), isEmpty);
    });
  });

  test('pictures are remembered by address, whatever the signed link says', () {
    final a = netPicture('https://x.co/covers/a.webp?Signature=1');
    final b = netPicture('https://x.co/covers/a.webp?Signature=2');
    expect(a, b);
    expect(netPicture('https://x.co/covers/b.webp'), isNot(b));
    // book pages must never be stored
    expect(
      File('lib/screens/reader_screen.dart').readAsStringSync(),
      isNot(contains('netPicture')),
    );
  });

  test('the app never sells: no prices, no pay links, no "renew"', () {
    // Apple and Google can reject an app that does (see plans_screen.dart).
    final selling = RegExp(
      r'KSh|Paystack|payments/|See plans|\bRenew\b|Upgrade|Subscribe\b',
    );
    for (final f in Directory('lib').listSync(recursive: true)) {
      if (f is File && f.path.endsWith('.dart')) {
        final text = f.readAsLinesSync().where(
          (l) => !l.trimLeft().startsWith('//'),
        );
        expect(text.where(selling.hasMatch), isEmpty, reason: f.path);
      }
    }
  });
}
