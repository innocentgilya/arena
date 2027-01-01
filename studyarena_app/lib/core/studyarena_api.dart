import 'dart:typed_data';

import 'api_client.dart';
import 'learning_models.dart';
import 'models.dart';
import 'offline.dart';

/// Typed wrappers around the Django endpoints under /api/.
class StudyArenaApi {
  StudyArenaApi(this.client);

  final ApiClient client;

  Offline get offline => client.store;

  // ------------------------------------------------------------ accounts

  Future<void> login(String email, String password) async {
    final data = await client.post('auth/login/', {
      'email': email,
      'password': password,
    });
    await client.saveTokens(
      data['access'] as String,
      data['refresh'] as String,
    );
  }

  Future<void> register(
    String email,
    String username,
    String password, {
    required String accountType,
  }) async {
    final data = await client.post('auth/register/', {
      'email': email,
      'username': username,
      'password': password,
      'account_type': accountType,
      // the sign-up form can't be sent until both boxes are ticked
      'accept_terms': true,
      'adult_or_allowed': true,
    });
    final tokens = data['tokens'] as Map<String, dynamic>;
    await client.saveTokens(
      tokens['access'] as String,
      tokens['refresh'] as String,
    );
  }

  Future<AppUser> me() async =>
      AppUser.fromJson(await client.get('auth/me/') as Map<String, dynamic>);

  // ------------------------------------------------------------ profiles

  Future<List<Profile>> profiles() async => [
    for (final p in await client.get('profiles/') as List)
      Profile.fromJson(p as Map<String, dynamic>),
  ];

  Future<Profile> saveProfile({
    int? id,
    required Map<String, String> fields,
    Uint8List? picture,
    String? pictureName,
  }) async {
    final data = await client.multipart(
      id == null ? 'POST' : 'PATCH',
      id == null ? 'profiles/' : 'profiles/$id/',
      fields: fields,
      fileField: picture == null ? null : 'profile_picture',
      fileBytes: picture,
      fileName: pictureName,
    );
    return Profile.fromJson(data as Map<String, dynamic>);
  }

  Future<void> deleteProfile(int id) => client.delete('profiles/$id/');

  // ------------------------------------------------------------ catalog

  Future<List<LibraryItem>> catalog(
    ItemKind kind, {
    String? grade,
    String? search,
  }) async {
    final path = kind == ItemKind.book ? 'books/' : 'past-papers/';
    final data =
        await client.get(
              path,
              query: {
                if (grade != null) 'grade': grade,
                if (search != null && search.isNotEmpty) 'search': search,
              },
            )
            as List;
    return [
      for (final j in data)
        LibraryItem.fromJson(j as Map<String, dynamic>, kind),
    ];
  }

  Future<LibraryItem> item(ItemKind kind, int id) async {
    final path = kind == ItemKind.book ? 'books' : 'past-papers';
    return LibraryItem.fromJson(
      await client.get('$path/$id/') as Map<String, dynamic>,
      kind,
    );
  }

  /// The height of every page for a width of 1. The PDF itself is never sent.
  Future<List<double>> pages(LibraryItem item) async => [
    for (final h
        in (await client.get('${item.apiPath}/${item.id}/pages/'))['pages']
            as List)
      (h as num).toDouble(),
  ];

  /// One page as a picture, marked with the reader's email.
  /// [small] is about half the data and a little less sharp.
  Future<Uint8List> page(LibraryItem item, int number, {bool small = false}) =>
      client.getBytes(
        '${item.apiPath}/${item.id}/pages/$number/',
        query: small ? const {'small': '1'} : null,
      );

  // ------------------------------------------------------------ shelf

  Future<List<ShelfItem>> shelf(int profileId) async => [
    for (final j in await client.get('profiles/$profileId/shelf/') as List)
      ShelfItem.fromJson(j as Map<String, dynamic>),
  ];

  Future<void> saveToShelf(int profileId, int bookId) =>
      client.post('profiles/$profileId/shelf/', {'book': bookId});

  Future<void> markReading(int profileId, int bookId) =>
      client.patch('profiles/$profileId/shelf/$bookId/', {'current': true});

  Future<void> removeFromShelf(int profileId, int bookId) =>
      client.delete('profiles/$profileId/shelf/$bookId/');

  // ------------------------------------------------------------ Q&A

  Future<List<Question>> questions({String? subject}) async => [
    for (final j
        in await client.get(
              'questions/',
              query: {if (subject != null) 'subject': subject},
            )
            as List)
      Question.fromJson(j as Map<String, dynamic>),
  ];

  Future<Question> question(int id) async => Question.fromJson(
    await client.get('questions/$id/') as Map<String, dynamic>,
  );

  Future<void> askQuestion(
    int profileId, {
    required String subject,
    required String topic,
    required String text,
  }) => client.post('questions/', {
    'profile': profileId,
    'subject': subject,
    'topic': topic,
    'question_text': text,
  });

  Future<void> answer(int profileId, int questionId, String text) =>
      client.post('questions/$questionId/answers/', {
        'profile': profileId,
        'answer_text': text,
      });

  // ------------------------------------------------------------ learning

  Future<List<Curriculum>> curricula() async => [
    for (final j in await client.get('learn/curricula/') as List)
      Curriculum.fromJson(j as Map<String, dynamic>),
  ];

  /// Runs [online]; without internet, answers from what is kept on the phone.
  Future<T> _orOffline<T>(
    Future<T> Function() online,
    Future<T?> Function() kept,
  ) async {
    try {
      return await online();
    } on ApiException catch (e) {
      if (!e.isOffline) rethrow;
      return await kept() ?? (throw e);
    }
  }

  Future<List<TopicSummary>> topics(
    int profileId, {
    required String curriculum,
  }) => _orOffline(
    () async {
      final data = await client.get(
        'learn/topics/',
        query: {
          'profile': '$profileId',
          'curriculum': curriculum,
          'subject': 'mathematics',
        },
      );
      // a copy from the phone doesn't know about answers that are still unsent
      if (client.offline.value) {
        final kept = await offline.topics(profileId, curriculum, null);
        if (kept != null) {
          final ids = {for (final t in kept) t['id']: t};
          return [
            for (final j in data as List)
              TopicSummary.fromJson(ids[j['id']] ?? j as Map<String, dynamic>),
          ];
        }
      }
      return [
        for (final j in data as List)
          TopicSummary.fromJson(j as Map<String, dynamic>),
      ];
    },
    () async {
      final kept = await offline.topics(profileId, curriculum, null);
      return kept == null
          ? null
          : [for (final t in kept) TopicSummary.fromJson(t)];
    },
  );

  Future<TopicDetail> topic(int profileId, int topicId) async {
    Map<String, dynamic>? data;
    ApiException? problem;
    try {
      data =
          await client.get(
                'learn/topics/$topicId/',
                query: {'profile': '$profileId'},
              )
              as Map<String, dynamic>;
    } on ApiException catch (e) {
      if (!e.isOffline) rethrow;
      problem = e;
    }
    if (client.offline.value) {
      data = await offline.topic(profileId, topicId) ?? data;
    }
    if (data == null) throw problem!;
    return TopicDetail.fromJson(data);
  }

  Future<(PracticeQuestion, StepProgress)> nextQuestion(
    int profileId,
    int stepId,
  ) => _orOffline(
    () async => _question(
      await client.get(
            'learn/steps/$stepId/next/',
            query: {'profile': '$profileId'},
          )
          as Map<String, dynamic>,
    ),
    () async {
      final data = await offline.nextQuestion(profileId, stepId);
      if (data == null) {
        throw ApiException(
          0,
          'This level needs internet. Try one you have already opened.',
        );
      }
      return _question(data);
    },
  );

  static (PracticeQuestion, StepProgress) _question(
    Map<String, dynamic> data,
  ) => (
    PracticeQuestion.fromJson(data['question'] as Map<String, dynamic>),
    StepProgress.fromJson(data['progress'] as Map<String, dynamic>),
  );

  Future<AnswerResult> answerQuestion(
    int profileId,
    int questionId, {
    required int stepId,
    required String curriculum,
    int? selectedIndex,
    String? answer,
    int? timeMs,
  }) {
    final body = {
      // sent again with this same id if the reply is lost, so it counts once
      'id': offline.newId(),
      'question': questionId,
      'step': stepId,
      if (selectedIndex != null) 'selected_index': selectedIndex,
      if (answer != null) 'answer': answer,
      if (timeMs != null) 'time_ms': timeMs,
    };
    return _orOffline(
      () async {
        final r = AnswerResult.fromJson(
          await client.post('learn/questions/$questionId/answer/', {
                ...body,
                'profile': profileId,
              })
              as Map<String, dynamic>,
        );
        await offline.noteAnswer(profileId, stepId, r.correct);
        return r;
      },
      () async {
        final r = await offline.answer(profileId, body, curriculum);
        return r == null ? null : AnswerResult.fromJson(r);
      },
    );
  }

  /// Sends answers saved offline, oldest first. Returns how many counted.
  Future<int> sendSaved(int profileId) async {
    var saved = 0;
    while (true) {
      final waiting = await offline.queue(profileId);
      if (waiting.isEmpty) return saved;
      final data = await client.post('learn/offline/sync/', {
        'profile': profileId,
        'answers': waiting.take(100).toList(),
      });
      final done = {for (final id in data['done'] as List) '$id'};
      if (done.isEmpty) return saved;
      await offline.sent(profileId, done);
      if ((data['refused'] as List).isNotEmpty) {
        await offline.expirePack(profileId);
      }
      saved += data['saved'] as int;
    }
  }

  Future<void> downloadPack(int profileId, String curriculum, bool paid) async {
    final data = await client.get(
      'learn/offline/',
      query: {'profile': '$profileId', 'curriculum': curriculum},
    );
    await offline.savePack(
      profileId,
      curriculum,
      paid,
      data as Map<String, dynamic>,
    );
  }

  Future<LearnStats> learnStats(int profileId, String curriculum) async {
    final data = await client.get(
      'learn/stats/',
      query: {'profile': '$profileId', 'curriculum': curriculum},
    );
    final kept = client.offline.value
        ? await offline.stats(profileId, curriculum)
        : null;
    return LearnStats.fromJson(kept ?? data as Map<String, dynamic>);
  }

  /// On the Free plan: opens every level of one topic.
  Future<void> chooseFreeTopic(int profileId, int topicId) => client.post(
    'learn/free-topic/',
    {'profile': profileId, 'topic': topicId},
  );

  Future<LearnStats> setDailyGoal(int profileId, int goal) async =>
      LearnStats.fromJson(
        await client.patch('learn/stats/', {
              'profile': profileId,
              'daily_goal': goal,
            })
            as Map<String, dynamic>,
      );

  Future<int> questionCount(List<int> topicIds) async {
    final data = await client.get(
      'learn/question-count/',
      query: {'topics': topicIds.join(',')},
    );
    return data['count'] as int;
  }

  Future<List<ExamSummary>> exams(int profileId) async => [
    for (final j
        in await client.get('learn/exams/', query: {'profile': '$profileId'})
            as List)
      ExamSummary.fromJson(j as Map<String, dynamic>),
  ];

  Future<ExamDetail> createExam(
    int profileId, {
    required List<int> topicIds,
    required int count,
    int? timeLimitMinutes,
  }) async => ExamDetail.fromJson(
    await client.post('learn/exams/', {
          'profile': profileId,
          'topics': topicIds,
          'count': count,
          if (timeLimitMinutes != null) 'time_limit_minutes': timeLimitMinutes,
        })
        as Map<String, dynamic>,
  );

  Future<ExamDetail> exam(int profileId, int examId) async =>
      ExamDetail.fromJson(
        await client.get(
              'learn/exams/$examId/',
              query: {'profile': '$profileId'},
            )
            as Map<String, dynamic>,
      );

  Future<void> saveExamAnswer(int profileId, int examId, ExamItem item) =>
      client.post('learn/exams/$examId/answer/', {
        'profile': profileId,
        'order': item.order,
        'selected_index': item.selectedIndex,
        'answer': item.answerText,
      });

  Future<ExamDetail> submitExam(int profileId, int examId) async =>
      ExamDetail.fromJson(
        await client.post('learn/exams/$examId/submit/', {'profile': profileId})
            as Map<String, dynamic>,
      );

  // ------------------------------------------------------------ compete and trophies

  /// This week's challenge (or this month's exam, with `kind: 'monthly'`),
  /// or null when there are no approved questions yet.
  Future<ChallengeInfo?> currentChallenge(
    int profileId,
    String curriculum, {
    String kind = 'weekly',
  }) async {
    try {
      return ChallengeInfo.fromJson(
        await client.get(
              'learn/challenges/current/',
              query: {
                'profile': '$profileId',
                'curriculum': curriculum,
                'kind': kind,
              },
            )
            as Map<String, dynamic>,
      );
    } on ApiException catch (e) {
      if (e.statusCode == 404) return null;
      rethrow;
    }
  }

  Future<ExamDetail> startChallenge(int profileId, int challengeId) async =>
      ExamDetail.fromJson(
        await client.post('learn/challenges/$challengeId/start/', {
              'profile': profileId,
            })
            as Map<String, dynamic>,
      );

  Future<List<TournamentSummary>> tournaments(int profileId) async =>
      TournamentSummary.listFrom(
        await client.get(
          'learn/tournaments/',
          query: {'profile': '$profileId'},
        ),
      );

  Future<TournamentDetail> tournament(int profileId, int id) async =>
      TournamentDetail.fromJson(
        await client.get(
              'learn/tournaments/$id/',
              query: {'profile': '$profileId'},
            )
            as Map<String, dynamic>,
      );

  Future<List<Celebration>> joinTournament(int profileId, int id) async {
    final res =
        await client.post('learn/tournaments/$id/join/', {'profile': profileId})
            as Map<String, dynamic>;
    return Celebration.listFrom(res['celebrations']);
  }

  Future<ExamDetail> startTournamentRound(
    int profileId,
    int id,
    int round,
  ) async => ExamDetail.fromJson(
    await client.post('learn/tournaments/$id/rounds/$round/start/', {
          'profile': profileId,
        })
        as Map<String, dynamic>,
  );

  Future<XpBoard> leaderboard(
    int profileId, {
    String period = 'week',
    String scope = 'all',
  }) async => XpBoard.fromJson(
    await client.get(
          'learn/leaderboard/',
          query: {'profile': '$profileId', 'period': period, 'scope': scope},
        )
        as Map<String, dynamic>,
  );

  Future<TrophyCase> trophies(int profileId) async => TrophyCase.fromJson(
    await client.get('learn/trophies/', query: {'profile': '$profileId'})
        as Map<String, dynamic>,
  );
}
