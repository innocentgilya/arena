import 'config.dart';

class Curriculum {
  Curriculum.fromJson(Map<String, dynamic> j)
    : id = j['id'] as int,
      code = j['code'] as String,
      name = j['name'] as String,
      shortName = j['short_name'] as String,
      description = (j['description'] ?? '') as String,
      grades = [
        for (final g in j['grades'] as List)
          GradeRef.fromJson(g as Map<String, dynamic>),
      ],
      subjects = [
        for (final s in j['subjects'] as List)
          SubjectRef.fromJson(s as Map<String, dynamic>),
      ];

  final int id;
  final String code;
  final String name;
  final String shortName;
  final String description;
  final List<GradeRef> grades;
  final List<SubjectRef> subjects;
}

class GradeRef {
  GradeRef.fromJson(Map<String, dynamic> j)
    : id = j['id'] as int,
      code = j['code'] as String,
      name = j['name'] as String;

  final int id;
  final String code;
  final String name;
}

class SubjectRef {
  SubjectRef.fromJson(Map<String, dynamic> j)
    : id = j['id'] as int,
      name = j['name'] as String,
      slug = j['slug'] as String;

  final int id;
  final String name;
  final String slug;
}

class TopicSummary {
  TopicSummary.fromJson(Map<String, dynamic> j)
    : id = j['id'] as int,
      name = j['name'] as String,
      strand = (j['strand'] ?? '') as String,
      description = (j['description'] ?? '') as String,
      grade = GradeRef.fromJson(j['grade'] as Map<String, dynamic>),
      stepCount = j['step_count'] as int,
      masteredSteps = j['mastered_steps'] as int,
      questionCount = j['question_count'] as int;

  final int id;
  final String name;
  final String strand;
  final String description;
  final GradeRef grade;
  final int stepCount;
  final int masteredSteps;
  final int questionCount;

  bool get hasPath => stepCount > 0;
  double get progress => stepCount == 0 ? 0 : masteredSteps / stepCount;
}

enum LevelState { locked, open, mastered }

class StepProgress {
  StepProgress.fromJson(Map<String, dynamic> j)
    : state = LevelState.values.byName(j['state'] as String),
      answered = j['answered'] as int,
      required = j['required'] as int,
      accuracy = j['accuracy'] as int,
      targetAccuracy = j['target_accuracy'] as int;

  final LevelState state;
  final int answered;
  final int required;
  final int accuracy;
  final int targetAccuracy;

  double get fill =>
      required == 0 ? 0 : (answered / required).clamp(0, 1).toDouble();
}

class StepInfo {
  StepInfo.fromJson(Map<String, dynamic> j)
    : id = j['id'] as int,
      order = j['order'] as int,
      title = j['title'] as String,
      objective = (j['objective'] ?? '') as String,
      xpReward = j['xp_reward'] as int,
      questionCount = j['question_count'] as int,
      progress = StepProgress.fromJson(j);

  final int id;
  final int order;
  final String title;
  final String objective;
  final int xpReward;
  final int questionCount;
  final StepProgress progress;
}

class TopicDetail {
  TopicDetail.fromJson(Map<String, dynamic> j)
    : id = j['id'] as int,
      name = j['name'] as String,
      description = (j['description'] ?? '') as String,
      grade = j['grade'] as String,
      curriculum = j['curriculum'] as String,
      steps = [
        for (final s in j['steps'] as List)
          StepInfo.fromJson(s as Map<String, dynamic>),
      ];

  final int id;
  final String name;
  final String description;
  final String grade;
  final String curriculum;
  final List<StepInfo> steps;
}

class PracticeQuestion {
  PracticeQuestion.fromJson(Map<String, dynamic> j)
    : id = j['id'] as int,
      isNumeric = j['kind'] == 'numeric',
      difficulty = j['difficulty'] as int,
      stem = j['stem'] as String,
      choices = [
        for (final c in (j['choices'] as List? ?? const [])) c as String,
      ],
      hint = (j['hint'] ?? '') as String,
      diagramUrl = absoluteMediaUrl(j['diagram'] as String?),
      source = j['source'] as String?,
      examYear = j['exam_year'] as int?,
      correctIndex = j['correct_index'] as int?,
      answer = j['answer'] as String?,
      explanation = j['explanation'] as String?;

  final int id;
  final bool isNumeric;
  final int difficulty;
  final String stem;
  final List<String> choices;
  final String hint;
  final String? diagramUrl;
  final String? source;
  final int? examYear;

  /// Only present once answered (or after an exam is submitted).
  final int? correctIndex;
  final String? answer;
  final String? explanation;

  String? get sourceLabel => source == null
      ? null
      : [source, if (examYear != null) '$examYear'].join(' ');
}

class LearnStats {
  LearnStats.fromJson(Map<String, dynamic> j)
    : xp = j['xp'] as int,
      level = j['level'] as int,
      levelStartXp = j['level_start_xp'] as int,
      nextLevelXp = j['next_level_xp'] as int,
      streak = j['streak'] as int,
      longestStreak = j['longest_streak'] as int,
      streakFreezes = j['streak_freezes'] as int,
      activeToday = j['active_today'] as bool,
      dailyGoal = j['daily_goal'] as int,
      answeredToday = j['answered_today'] as int,
      correctToday = j['correct_today'] as int,
      week = [
        for (final d in (j['week'] as List? ?? const []))
          (DateTime.parse(d['date'] as String), d['answered'] as int),
      ],
      hasHome = j.containsKey('next'),
      next = j['next'] == null
          ? null
          : NextLevel.fromJson(j['next'] as Map<String, dynamic>),
      nextExam = j['next_exam'] == null
          ? null
          : NextExam.fromJson(j['next_exam'] as Map<String, dynamic>),
      revising = (j['revising'] ?? '') as String,
      paid = (j['paid'] ?? false) as bool,
      recentTrophies = Trophy.listFrom(j['recent_trophies']),
      celebrations = Celebration.listFrom(j['celebrations']);

  final int xp;
  final int level;
  final int levelStartXp;
  final int nextLevelXp;
  final int streak;
  final int longestStreak;
  final int streakFreezes;
  final bool activeToday;
  final int dailyGoal;
  final int answeredToday;
  final int correctToday;
  List<(DateTime, int)> week;

  /// What Home shows. Only sent with the full stats, not after each answer.
  bool hasHome;
  NextLevel? next;
  NextExam? nextExam;
  String revising;
  bool paid;

  void keepHomeFrom(LearnStats? old) {
    if (hasHome || old == null) return;
    hasHome = old.hasHome;
    week = old.week;
    next = old.next;
    nextExam = old.nextExam;
    revising = old.revising;
    paid = old.paid;
  }

  final List<Trophy> recentTrophies;

  /// Special moments to celebrate once (e.g. a trophy won while away).
  final List<Celebration> celebrations;

  double get levelFill => ((xp - levelStartXp) / (nextLevelXp - levelStartXp))
      .clamp(0, 1)
      .toDouble();
  double get goalFill =>
      dailyGoal == 0 ? 0 : (answeredToday / dailyGoal).clamp(0, 1).toDouble();
}

/// The one level to do next.
class NextLevel {
  NextLevel.fromJson(Map<String, dynamic> j)
    : topicId = j['topic_id'] as int,
      topic = j['topic'] as String,
      stepId = j['step_id'] as int,
      step = j['step'] as String,
      number = j['number'] as int,
      choose = j['choose'] as bool,
      answered = j['answered'] as int,
      required = j['required'] as int,
      accuracy = (j['accuracy'] as num).round(),
      target = j['target'] as int,
      count = j['count'] as String,
      left = j['left'] as int,
      goal = j['goal'] as String,
      last = j['last'] as bool;

  final int topicId;
  final String topic;
  final int stepId;
  final String step;
  final int number;

  /// Opens once its topic is picked as the free one.
  final bool choose;
  final int answered;
  final int required;
  final int accuracy;
  final int target;

  /// "Two" questions left; empty when they alone would not be enough.
  final String count;
  final int left;

  /// "level 4" or "mastery".
  final String goal;
  final bool last;
}

/// The monthly exam: the open one, or the one coming.
class NextExam {
  NextExam.fromJson(Map<String, dynamic> j)
    : title = j['title'] as String,
      date = DateTime.parse(j['date'] as String),
      when = j['when'] as String,
      questions = j['questions'] as int,
      minutes = j['minutes'] as int,
      open = j['open'] as bool,
      examId = j['exam_id'] as int?;

  final String title;
  final DateTime date;
  final String when;
  final int questions;
  final int minutes;
  final bool open;

  /// Set once the learner has started it.
  final int? examId;
}

class AnswerResult {
  AnswerResult.fromJson(Map<String, dynamic> j)
    : correct = j['correct'] as bool,
      xpGained = j['xp_gained'] as int,
      masteredNow = j['mastered_now'] as bool,
      question = PracticeQuestion.fromJson(
        j['question'] as Map<String, dynamic>,
      ),
      progress = j['progress'] == null
          ? null
          : StepProgress.fromJson(j['progress'] as Map<String, dynamic>),
      stats = j['stats'] == null
          ? null
          : LearnStats.fromJson(j['stats'] as Map<String, dynamic>),
      offline = j['offline'] == true,
      celebrations = Celebration.listFrom(j['celebrations']);

  /// Marked on the phone; the server gets it later.
  final bool offline;
  final bool correct;
  final int xpGained;
  final bool masteredNow;
  final PracticeQuestion question;
  final StepProgress? progress;
  final LearnStats? stats;
  final List<Celebration> celebrations;
}

class ExamSummary {
  ExamSummary.fromJson(Map<String, dynamic> j)
    : id = j['id'] as int,
      title = j['title'] as String,
      startedAt = DateTime.parse(j['started_at'] as String),
      submitted = j['submitted_at'] != null,
      score = j['score'] as int,
      total = j['total'] as int,
      kind = (j['kind'] ?? 'custom') as String;

  /// custom, challenge (weekly), monthly or tournament.
  final String kind;
  bool get isChallenge => kind != 'custom';

  final int id;
  final String title;
  final DateTime startedAt;
  final bool submitted;
  final int score;
  final int total;
}

class ExamItem {
  ExamItem.fromJson(Map<String, dynamic> j)
    : order = j['order'] as int,
      selectedIndex = j['selected_index'] as int?,
      answerText = (j['answer_text'] ?? '') as String,
      isCorrect = j['is_correct'] as bool?,
      question = PracticeQuestion.fromJson(
        j['question'] as Map<String, dynamic>,
      );

  final int order;
  int? selectedIndex;
  String answerText;
  final bool? isCorrect;
  final PracticeQuestion question;

  bool get answered => selectedIndex != null || answerText.trim().isNotEmpty;
}

class ExamDetail {
  ExamDetail.fromJson(Map<String, dynamic> j)
    : id = j['id'] as int,
      title = j['title'] as String,
      timeLimitMinutes = j['time_limit_minutes'] as int?,
      deadline = j['deadline'] == null
          ? null
          : DateTime.parse(j['deadline'] as String),
      submitted = j['submitted_at'] != null,
      score = j['score'] as int,
      total = j['total'] as int,
      xpEarned = j['xp_earned'] as int,
      kind = (j['kind'] ?? 'custom') as String,
      tournamentRound = j['round'] as int?,
      seconds = j['seconds'] as int?,
      answersNeedPlan = j['answers_need_plan'] == true,
      rank = j['rank'] as int?,
      players = j['players'] as int?,
      celebrations = Celebration.listFrom(j['celebrations']),
      items = [
        for (final i in j['items'] as List)
          ExamItem.fromJson(i as Map<String, dynamic>),
      ];

  final int id;
  final String title;
  final int? timeLimitMinutes;
  final DateTime? deadline;
  final bool submitted;

  /// A finished monthly exam on the Free plan: the score shows, the answers don't.
  final bool answersNeedPlan;
  final int score;
  final int total;
  final int xpEarned;

  /// custom, challenge (weekly), monthly or tournament.
  final String kind;
  final int? tournamentRound;
  bool get isChallenge => kind != 'custom';
  final int? seconds;

  /// Only after submitting a challenge, monthly exam or tournament round.
  final int? rank;
  final int? players;
  final List<Celebration> celebrations;
  final List<ExamItem> items;
}

// ------------------------------------------------------------ celebrations, trophies, competing

/// A special moment: a trophy, a mastered level, a new XP level, a goal reached...
class Celebration {
  Celebration.fromJson(Map<String, dynamic> j)
    : kind = j['kind'] as String,
      title = j['title'] as String,
      message = (j['message'] ?? '') as String,
      icon = (j['icon'] ?? 'star') as String,
      tier = j['tier'] as String?,
      color = parseHex(j['color'] as String?);

  final String kind; // trophy, mastery, level, goal, streak, exam
  final String title;
  final String message;
  final String icon;
  final String? tier;
  final int? color;

  static List<Celebration> listFrom(Object? list) => [
    for (final c in (list as List? ?? const []))
      Celebration.fromJson(c as Map<String, dynamic>),
  ];
}

int? parseHex(String? hex) {
  if (hex == null || !hex.startsWith('#') || hex.length != 7) return null;
  return int.tryParse('FF${hex.substring(1)}', radix: 16);
}

class Trophy {
  Trophy.fromJson(Map<String, dynamic> j)
    : code = j['code'] as String,
      name = j['name'] as String,
      description = j['description'] as String,
      icon = j['icon'] as String,
      tier = j['tier'] as String,
      color = parseHex(j['color'] as String?) ?? 0xFFE0A100,
      group = j['group'] as String,
      earned = j['earned'] as bool,
      earnedAt = j['earned_at'] is String
          ? DateTime.tryParse(j['earned_at'] as String)
          : null,
      progress = j['progress'] as int?,
      target = (j['target'] ?? 1) as int;

  final String code;
  final String name;
  final String description;
  final String icon;
  final String tier;
  final int color;
  final String group;
  final bool earned;
  final DateTime? earnedAt;
  final int? progress;
  final int target;

  double get fill =>
      target == 0 ? 0 : ((progress ?? 0) / target).clamp(0, 1).toDouble();

  static List<Trophy> listFrom(Object? list) => [
    for (final t in (list as List? ?? const []))
      Trophy.fromJson(t as Map<String, dynamic>),
  ];
}

class TrophyCase {
  TrophyCase.fromJson(Map<String, dynamic> j)
    : earned = j['earned'] as int,
      total = j['total'] as int,
      trophies = Trophy.listFrom(j['trophies']),
      celebrations = Celebration.listFrom(j['celebrations']);

  final int earned;
  final int total;
  final List<Trophy> trophies;
  final List<Celebration> celebrations;
}

/// One line on a leaderboard (XP or weekly challenge).
class BoardRow {
  BoardRow.fromJson(Map<String, dynamic> j)
    : rank = j['rank'] as int,
      name = j['name'] as String,
      school = (j['school'] ?? '') as String,
      grade = (j['grade'] ?? '') as String,
      picture = j['picture'] as String?,
      isMe = (j['is_me'] ?? false) as bool,
      xp = j['xp'] as int?,
      streak = (j['streak'] ?? 0) as int,
      score = j['score'] as int?,
      total = j['total'] as int?,
      seconds = j['seconds'] as int?,
      through = (j['through'] ?? false) as bool;

  final int rank;
  final String name;
  final String school;
  final String grade;
  final String? picture;
  final bool isMe;
  final int? xp;
  final int streak;
  final int? score;
  final int? total;
  final int? seconds;

  /// In a tournament round: inside the places that go through.
  final bool through;

  static List<BoardRow> listFrom(Object? list) => [
    for (final r in (list as List? ?? const []))
      BoardRow.fromJson(r as Map<String, dynamic>),
  ];
}

class XpBoard {
  XpBoard.fromJson(Map<String, dynamic> j)
    : period = j['period'] as String,
      scope = j['scope'] as String,
      rows = BoardRow.listFrom(j['rows']),
      me = j['me'] == null
          ? null
          : BoardRow.fromJson(j['me'] as Map<String, dynamic>),
      players = j['players'] as int;

  final String period;
  final String scope;
  final List<BoardRow> rows;
  final BoardRow? me;
  final int players;
}

class ChallengeInfo {
  ChallengeInfo.fromJson(Map<String, dynamic> j)
    : id = j['id'] as int,
      title = j['title'] as String,
      curriculum = j['curriculum'] as String,
      kind = (j['kind'] ?? 'weekly') as String,
      closesAt = DateTime.parse(j['closes_at'] as String),
      open = j['open'] as bool,
      questionCount = j['question_count'] as int,
      timeLimitMinutes = j['time_limit_minutes'] as int,
      bonusXp = j['bonus_xp'] as int,
      players = j['players'] as int,
      myRank = j['my_rank'] as int?,
      attemptExamId = (j['attempt'] as Map?)?['exam_id'] as int?,
      attemptSubmitted =
          ((j['attempt'] as Map?)?['submitted'] ?? false) as bool,
      attemptScore = (j['attempt'] as Map?)?['score'] as int?,
      attemptTotal = (j['attempt'] as Map?)?['total'] as int?,
      attemptSeconds = (j['attempt'] as Map?)?['seconds'] as int?,
      top = BoardRow.listFrom(j['top']);

  final int id;
  final String title;
  final String curriculum;

  /// weekly or monthly.
  final String kind;
  bool get isMonthly => kind == 'monthly';
  final DateTime closesAt;
  final bool open;
  final int questionCount;
  final int timeLimitMinutes;
  final int bonusXp;
  final int players;
  final int? myRank;
  final int? attemptExamId;
  final bool attemptSubmitted;
  final int? attemptScore;
  final int? attemptTotal;
  final int? attemptSeconds;
  final List<BoardRow> top;
}

// ------------------------------------------------------------ tournaments

DateTime? _date(Object? v) => v == null ? null : DateTime.parse(v as String);

class TournamentSummary {
  TournamentSummary.fromJson(Map<String, dynamic> j)
    : id = j['id'] as int,
      title = j['title'] as String,
      curriculum = j['curriculum'] as String,
      forGrade = (j['for_grade'] ?? '') as String,
      prize = (j['prize'] ?? '') as String,
      status = j['status'] as String,
      startsAt = _date(j['starts_at']),
      endsAt = _date(j['ends_at']),
      rounds = j['rounds'] as int,
      entrants = j['entrants'] as int,
      joined = j['joined'] as bool,
      canJoin = j['can_join'] as bool,
      joinReason = (j['join_reason'] ?? '') as String,
      myStatus = (j['my_status'] ?? '') as String,
      currentRoundName = (j['current_round'] as Map?)?['name'] as String?,
      currentRoundOpen = (j['current_round'] as Map?)?['state'] == 'open',
      currentRoundOpensAt = _date((j['current_round'] as Map?)?['opens_at']),
      currentRoundClosesAt = _date((j['current_round'] as Map?)?['closes_at']);

  final int id;
  final String title;
  final String curriculum;
  final String forGrade;
  final String prize;

  /// upcoming, live or finished.
  final String status;
  final DateTime? startsAt;
  final DateTime? endsAt;
  final int rounds;
  final int entrants;
  final bool joined;
  final bool canJoin;
  final String joinReason;
  final String myStatus;
  final String? currentRoundName;
  final bool currentRoundOpen;
  final DateTime? currentRoundOpensAt;
  final DateTime? currentRoundClosesAt;

  static List<TournamentSummary> listFrom(Object? list) => [
    for (final t in (list as List? ?? const []))
      TournamentSummary.fromJson(t as Map<String, dynamic>),
  ];
}

class TournamentRoundInfo {
  TournamentRoundInfo.fromJson(Map<String, dynamic> j)
    : number = j['number'] as int,
      name = j['name'] as String,
      state = j['state'] as String,
      opensAt = DateTime.parse(j['opens_at'] as String),
      closesAt = DateTime.parse(j['closes_at'] as String),
      questionCount = j['question_count'] as int,
      timeLimitMinutes = j['time_limit_minutes'] as int,
      advance = j['advance'] as int?,
      players = j['players'] as int,
      canStart = j['can_start'] as bool,
      attemptExamId = (j['attempt'] as Map?)?['exam_id'] as int?,
      attemptSubmitted =
          ((j['attempt'] as Map?)?['submitted'] ?? false) as bool,
      attemptScore = (j['attempt'] as Map?)?['score'] as int?,
      attemptTotal = (j['attempt'] as Map?)?['total'] as int?,
      attemptSeconds = (j['attempt'] as Map?)?['seconds'] as int?,
      attemptRank = (j['attempt'] as Map?)?['rank'] as int?;

  final int number;
  final String name;

  /// upcoming, open or closed.
  final String state;
  final DateTime opensAt;
  final DateTime closesAt;
  final int questionCount;
  final int timeLimitMinutes;

  /// How many go through; null on the final.
  final int? advance;
  final int players;
  final bool canStart;
  final int? attemptExamId;
  final bool attemptSubmitted;
  final int? attemptScore;
  final int? attemptTotal;
  final int? attemptSeconds;
  final int? attemptRank;
}

class TournamentDetail {
  TournamentDetail.fromJson(Map<String, dynamic> j)
    : summary = TournamentSummary.fromJson(j),
      description = (j['description'] ?? '') as String,
      winnerXp = (j['winner_xp'] ?? 0) as int,
      rounds = [
        for (final r in j['round_list'] as List)
          TournamentRoundInfo.fromJson(r as Map<String, dynamic>),
      ],
      boardRound = (j['board'] as Map?)?['round'] as String?,
      boardAdvance = (j['board'] as Map?)?['advance'] as int?,
      board = BoardRow.listFrom((j['board'] as Map?)?['rows']),
      celebrations = Celebration.listFrom(j['celebrations']);

  final TournamentSummary summary;
  final String description;
  final int winnerXp;
  final List<TournamentRoundInfo> rounds;
  final String? boardRound;
  final int? boardAdvance;
  final List<BoardRow> board;
  final List<Celebration> celebrations;
}
