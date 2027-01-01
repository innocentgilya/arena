import 'package:flutter_test/flutter_test.dart';
import 'package:studyarena/core/api_client.dart';
import 'package:studyarena/core/learning_models.dart';
import 'package:studyarena/core/offline.dart';
import 'package:studyarena/core/session.dart';

import 'support.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  late FakeServer server;
  late Session session;

  setUp(() async {
    server = FakeServer();
    session = await server.session();
    await session.refreshStats();
  });

  /// The recorded question with its answer, from the pack.
  Map<String, dynamic> full(int step, int id) =>
      ((server.replies['learn/offline/']['topics'][0]['questions']
                  as Map)['$step']
              as List)
          .cast<Map<String, dynamic>>()
          .firstWhere((q) => q['id'] == id);

  Future<AnswerResult> practise(int step, {bool right = true}) async {
    final (q, _) = await session.api.nextQuestion(1, step);
    expect(q.explanation, isNull); // not shown before answering
    final a = full(step, q.id);
    return session.api.answerQuestion(
      1,
      q.id,
      stepId: step,
      curriculum: session.curriculum,
      selectedIndex: q.isNumeric
          ? null
          : right
          ? a['correct_index'] as int
          : ((a['correct_index'] as int) + 1) % q.choices.length,
      answer: q.isNumeric
          ? right
                ? '${a['answer']}'
                : '987654'
          : null,
    );
  }

  test('practising offline counts, unlocks levels and is sent once', () async {
    server.online = false;
    final before = session.stats!;
    await session.refreshStats();
    expect(session.offline, isTrue);

    final first = await practise(3); // 7 of 8 done, so this one finishes it
    expect(first.offline, isTrue);
    expect(first.correct, isTrue);
    expect(first.masteredNow, isTrue);
    expect(first.question.explanation, isNotNull);
    expect(first.stats!.answeredToday, before.answeredToday + 1);
    expect(first.stats!.xp, before.xp + first.xpGained);
    expect(first.stats!.next!.stepId, 4);

    final topic = await session.api.topic(1, 25);
    expect(topic.steps[2].progress.state, LevelState.mastered);
    expect(topic.steps[3].progress.state, LevelState.open);
    final wrong = await practise(4, right: false);
    expect(wrong.correct, isFalse);
    expect(wrong.xpGained, 2);

    server.online = true;
    await session.catchUp();
    expect(session.offline, isFalse);
    expect(session.unsent, 0);
    expect(server.synced, hasLength(1));
    final sent = (server.synced.single['answers'] as List);
    expect(sent.map((a) => a['step']), [3, 4]);
    expect(sent.map((a) => a['id']).toSet(), hasLength(2));
    await session.catchUp();
    expect(server.synced, hasLength(1)); // nothing left to send
  });

  test('the app starts without internet, with the last profile', () async {
    server.online = false;
    final again = Session(session.api);
    await again.start();
    expect(again.status, AuthStatus.signedIn);
    expect(again.activeProfile?.id, 1);
    expect(await again.api.topics(1, curriculum: 'ke-844'), isNotEmpty);
  });

  test('unsent answers outlive signing out, but saved pages do not', () async {
    server.online = false;
    await session.refreshStats();
    await practise(3);
    await session.signOut();
    expect(await session.api.offline.queue(1), hasLength(1));
    expect(await session.api.offline.pack(1), isNull);
    expect(session.api.me(), throwsA(isA<ApiException>()));
  });

  test('a level that is not on the phone says it needs internet', () async {
    server.online = false;
    expect(
      session.api.nextQuestion(1, 9999),
      throwsA(
        isA<ApiException>().having(
          (e) => e.message,
          'message',
          contains('needs internet'),
        ),
      ),
    );
  });

  test('Data saver waits for Wi-Fi, unless asked by hand', () async {
    int downloads() => server.calls.where((c) => c == 'learn/offline/').length;
    var wifi = false;
    session.onWifi = () async => wifi;
    await session.setDataSaver(true);
    await session.api.offline.expirePack(1);
    final before = downloads();
    await session.catchUp();
    expect(downloads(), before);
    await session.downloadQuestions();
    expect(downloads(), before + 1);
    await session.api.offline.expirePack(1);
    wifi = true;
    await session.catchUp();
    expect(downloads(), before + 2);

    final again = Session(session.api); // the choice is remembered
    await again.start();
    expect(again.dataSaver, isTrue);
  });

  test('typed answers are marked as the server marks them', () {
    final q = {'kind': 'numeric', 'answer': '0.75', 'tolerance': 0.001};
    expect(Offline.isCorrect(q, null, '3/4'), isTrue);
    expect(Offline.isCorrect(q, null, ' 0.7505 '), isTrue);
    expect(Offline.isCorrect(q, null, '0.8'), isFalse);
    expect(Offline.isCorrect(q, null, '3/0'), isFalse);
    final big = {'kind': 'numeric', 'answer': '1,200', 'tolerance': 0};
    expect(Offline.isCorrect(big, null, '1200'), isTrue);
    expect(Offline.isCorrect(big, null, ''), isFalse);
  });
}
