import 'dart:convert';
import 'dart:math';

import 'package:shared_preferences/shared_preferences.dart';

typedef Json = Map<String, dynamic>;

/// Keeps what is needed to practise without internet:
///  * copies of pages already seen (profile, topics, stats),
///  * a pack of questions for every level the plan opens,
///  * answers given offline, until the server has them.
///
/// The server marks every answer again when it arrives. Each answer has its own
/// id, so one that is sent twice counts once.
class Offline {
  static const _cache = 'cache:';
  static const _pack = 'pack:';
  static const _queue = 'queue:';

  final _random = Random();
  final Map<int, Json> _packs = {};
  final Map<int, List<int>> _seen = {}; // recent question ids by level

  Future<SharedPreferences> get _prefs => SharedPreferences.getInstance();

  // ------------------------------------------------------------ pages seen

  /// Exams in progress and next questions must always be fresh.
  static bool _keeps(String path) =>
      !path.endsWith('/next/') &&
      !path.contains('/pages/') &&
      !path.startsWith('learn/offline/') &&
      !RegExp(r'^learn/exams/\d').hasMatch(path);

  Future<void> remember(String path, String query, String body) async {
    if (_keeps(path)) {
      await (await _prefs).setString('$_cache$path?$query', body);
    }
  }

  Future<dynamic> recall(String path, String query) async {
    final body = (await _prefs).getString('$_cache$path?$query');
    return body == null ? null : jsonDecode(body);
  }

  /// On signing out. Unsent answers stay until their owner signs in again.
  Future<void> forget() async {
    final prefs = await _prefs;
    _packs.clear();
    _seen.clear();
    for (final k in prefs.getKeys().toList()) {
      if (k.startsWith(_cache) || k.startsWith(_pack)) await prefs.remove(k);
    }
  }

  // ------------------------------------------------------------ the pack

  Future<Json?> pack(int profile) async {
    if (_packs[profile] != null) return _packs[profile];
    final body = (await _prefs).getString('$_pack$profile');
    if (body == null) return null;
    return _packs[profile] = jsonDecode(body) as Json;
  }

  Future<bool> packIsOld(int profile, String curriculum, bool paid) async {
    final p = await pack(profile);
    return p == null ||
        p['curriculum'] != curriculum ||
        p['paid'] != paid ||
        DateTime.now().difference(DateTime.parse(p['saved_at'] as String)) >
            const Duration(hours: 12);
  }

  Future<DateTime?> packSavedAt(int profile) async {
    final at = (await pack(profile))?['saved_at'] as String?;
    return at == null ? null : DateTime.parse(at);
  }

  Future<void> savePack(
    int profile,
    String curriculum,
    bool paid,
    Json data,
  ) async {
    _packs[profile] = {
      ...data,
      'curriculum': curriculum,
      'paid': paid,
      'saved_at': DateTime.now().toIso8601String(),
    };
    await _writePack(profile);
  }

  Future<void> _writePack(int profile) async =>
      (await _prefs).setString('$_pack$profile', jsonEncode(_packs[profile]));

  static Iterable<Json> _topics(Json pack) =>
      (pack['topics'] as List).cast<Json>();

  static List<Json> _steps(Json topic) =>
      ((topic['detail'] as Json)['steps'] as List).cast<Json>();

  static (Json, Json)? _find(Json? pack, int stepId) {
    if (pack == null) return null;
    for (final t in _topics(pack)) {
      for (final s in _steps(t)) {
        if (s['id'] == stepId) return (t, s);
      }
    }
    return null;
  }

  // ------------------------------------------------------------ unsent answers

  Future<List<Json>> queue(int profile) async {
    final body = (await _prefs).getString('$_queue$profile');
    return body == null ? [] : (jsonDecode(body) as List).cast<Json>();
  }

  Future<void> _saveQueue(int profile, List<Json> items) async {
    final prefs = await _prefs;
    items.isEmpty
        ? await prefs.remove('$_queue$profile')
        : await prefs.setString('$_queue$profile', jsonEncode(items));
  }

  String newId() => [
    DateTime.now().microsecondsSinceEpoch.toRadixString(36),
    for (var i = 0; i < 3; i++) _random.nextInt(1 << 30).toRadixString(36),
  ].join('-');

  /// The server has these now: they become part of the learner's saved progress.
  Future<void> sent(int profile, Set<String> ids) async {
    final all = await queue(profile);
    for (final a in all.where((a) => ids.contains(a['id']))) {
      await noteAnswer(profile, a['step'] as int, a['correct'] == true);
    }
    // read again: another answer may have been saved meanwhile
    final left = await queue(profile);
    await _saveQueue(profile, [
      for (final a in left)
        if (!ids.contains(a['id'])) a,
    ]);
  }

  /// The server didn't count something, so its numbers are fetched afresh.
  Future<void> expirePack(int profile) async {
    final p = await pack(profile);
    if (p == null) return;
    p['saved_at'] = DateTime(2000).toIso8601String();
    await _writePack(profile);
  }

  /// Keeps the pack in step with an answer the server has marked.
  Future<void> noteAnswer(int profile, int stepId, bool correct) async {
    final found = _find(await pack(profile), stepId);
    if (found == null) return;
    final step = found.$2;
    final recent = [correct, ...(step['recent'] as List)];
    final required = step['required'] as int;
    step['recent'] = recent.take(required).toList();
    if (_passed(step['recent'] as List, step)) step['state'] = 'mastered';
    await _writePack(profile);
  }

  // ------------------------------------------------------------ progress

  static bool _passed(List recent, Json step) {
    final n = step['required'] as int;
    return recent.length >= n && _accuracy(recent) >= step['target_accuracy'];
  }

  static int _accuracy(List recent) => recent.isEmpty
      ? 0
      : (100 * recent.where((r) => r == true).length / recent.length).round();

  /// A topic's levels with the unsent answers counted in.
  static List<Json> _levels(Json topic, List<Json> queue) {
    var opened = true;
    return [
      for (final s in _steps(topic))
        () {
          final required = s['required'] as int;
          var recent = [...(s['recent'] as List)];
          var mastered = s['state'] == 'mastered';
          for (final a in queue.where((a) => a['step'] == s['id'])) {
            recent = [a['correct'] == true, ...recent].take(required).toList();
            mastered = mastered || _passed(recent, s);
          }
          final level = <String, dynamic>{
            ...s,
            'state': mastered
                ? 'mastered'
                : opened
                ? 'open'
                : 'locked',
            'answered': recent.length,
            'accuracy': _accuracy(recent),
          };
          opened = mastered;
          return level;
        }(),
    ];
  }

  Future<List<Json>?> topics(
    int profile,
    String curriculum,
    String? grade,
  ) async {
    final p = await pack(profile);
    if (p == null || p['curriculum'] != curriculum) return null;
    final q = await queue(profile);
    return [
      for (final t in _topics(p))
        if (grade == null || (t['grade'] as Json)['code'] == grade)
          {
            ...t,
            'mastered_steps': _levels(
              t,
              q,
            ).where((s) => s['state'] == 'mastered').length,
          },
    ];
  }

  Future<Json?> topic(int profile, int id) async {
    final p = await pack(profile);
    final t = p == null
        ? null
        : _topics(p).where((t) => t['id'] == id).firstOrNull;
    if (t == null) return null;
    return {
      ...(t['detail'] as Json),
      'steps': _levels(t, await queue(profile)),
    };
  }

  Future<Json?> _level(int profile, int stepId) async {
    final found = _find(await pack(profile), stepId);
    if (found == null) return null;
    return _levels(
      found.$1,
      await queue(profile),
    ).firstWhere((s) => s['id'] == stepId);
  }

  // ------------------------------------------------------------ practising

  /// {question, progress}, or null when this level isn't on the phone.
  Future<Json?> nextQuestion(int profile, int stepId) async {
    final found = _find(await pack(profile), stepId);
    final level = await _level(profile, stepId);
    if (found == null || level == null || level['state'] == 'locked') {
      return null;
    }
    final all = ((found.$1['questions'] as Json)['$stepId'] as List? ?? [])
        .cast<Json>();
    if (all.isEmpty) return null;
    final seen = _seen[stepId] ??= [];
    var fresh = all.where((q) => !seen.contains(q['id'])).toList();
    if (fresh.isEmpty) fresh = all;
    final q = fresh[_random.nextInt(fresh.length)];
    seen.add(q['id'] as int);
    if (seen.length > all.length ~/ 2 + 1) seen.removeAt(0);
    return {
      'question': {
        for (final e in q.entries)
          if (!const {'correct_index', 'answer', 'explanation'}.contains(e.key))
            e.key: e.value,
      },
      'progress': level,
    };
  }

  /// Marks an answer on the phone and keeps it for the server.
  /// Null when the question isn't on the phone.
  Future<Json?> answer(int profile, Json sent, String curriculum) async {
    final stepId = sent['step'] as int?;
    final found = stepId == null ? null : _find(await pack(profile), stepId);
    final question = found == null
        ? null
        : ((found.$1['questions'] as Json)['$stepId'] as List? ?? [])
              .cast<Json>()
              .where((q) => q['id'] == sent['question'])
              .firstOrNull;
    if (question == null) return null;
    final before = (await _level(profile, stepId!))!;
    final correct = isCorrect(
      question,
      sent['selected_index'] as int?,
      sent['answer'] as String?,
    );
    var xp = correct ? 10 + 2 * ((question['difficulty'] as int) - 1) : 2;
    final items = await queue(profile);
    final entry = <String, dynamic>{
      ...sent,
      'at': DateTime.now().toUtc().toIso8601String(),
      'correct': correct,
      'xp': xp,
    };
    await _saveQueue(profile, [...items, entry]);
    final after = (await _level(profile, stepId))!;
    final mastered =
        before['state'] != 'mastered' && after['state'] == 'mastered';
    if (mastered) {
      xp += after['xp_reward'] as int;
      entry['xp'] = xp;
      await _saveQueue(profile, [...items, entry]);
    }
    return {
      'correct': correct,
      'xp_gained': xp,
      'mastered_now': mastered,
      'question': question,
      'progress': after,
      'offline': true,
      'stats': await stats(profile, curriculum),
      'celebrations': const [],
    };
  }

  static double? _number(String text) {
    final t = text.replaceAll(' ', '').replaceAll(',', '');
    final parts = t.split('/');
    if (parts.length > 2) return null;
    final top = double.tryParse(parts[0]);
    final bottom = parts.length == 2 ? double.tryParse(parts[1]) : 1.0;
    return top == null || bottom == null || bottom == 0 ? null : top / bottom;
  }

  /// The same marking as learning/engine.py.
  static bool isCorrect(Json q, int? selected, String? typed) {
    if (q['kind'] != 'numeric') return selected == q['correct_index'];
    final right = '${q['answer']}', given = typed ?? '';
    final a = _number(given), b = _number(right);
    if (a != null && b != null) {
      return (a - b).abs() <= max((q['tolerance'] as num? ?? 0), 1e-9);
    }
    return given.trim().toLowerCase() == right.trim().toLowerCase();
  }

  // ------------------------------------------------------------ Home

  static DateTime _day(DateTime d) => DateTime.utc(d.year, d.month, d.day);

  /// The last numbers from the server, brought up to today with the unsent answers.
  Future<Json?> stats(int profile, String curriculum) async {
    final saved =
        await recall('learn/stats/', statsQuery(profile, curriculum)) as Json?;
    if (saved == null) return null;
    final q = await queue(profile);
    final today = _day(DateTime.now());
    final week = {
      for (final d in (saved['week'] as List).cast<Json>())
        _day(DateTime.parse(d['date'] as String)): d['answered'] as int,
    };
    final savedOn = week.keys.isEmpty
        ? today
        : week.keys.reduce((a, b) => a.isAfter(b) ? a : b);
    var streak = saved['streak'] as int;
    var last = saved['active_today'] == true
        ? savedOn
        : savedOn.subtract(const Duration(days: 1));
    var xp = saved['xp'] as int;
    var right = savedOn == today ? saved['correct_today'] as int : 0;
    for (final a in q) {
      final day = _day(DateTime.parse(a['at'] as String).toLocal());
      xp += a['xp'] as int;
      week[day] = (week[day] ?? 0) + 1;
      if (day == today && a['correct'] == true) right++;
      final gap = day.difference(last).inDays;
      if (gap > 0) {
        streak = gap == 1 ? streak + 1 : 1;
        last = day;
      } else if (streak == 0) {
        streak = 1;
      }
    }
    if (today.difference(last).inDays > 1) streak = 0;
    var level = 1, need = 50;
    while (xp >= need) {
      level++;
      need += 50 * level;
    }
    return {
      ...saved,
      'xp': xp,
      'level': level,
      'level_start_xp': need - 50 * level,
      'next_level_xp': need,
      'streak': streak,
      'longest_streak': max(streak, saved['longest_streak'] as int),
      'active_today': streak > 0 && last == today,
      'answered_today': week[today] ?? 0,
      'correct_today': right,
      'week': [
        for (var i = 6; i >= 0; i--)
          () {
            final d = today.subtract(Duration(days: i));
            return {
              'date': d.toIso8601String().substring(0, 10),
              'answered': week[d] ?? 0,
            };
          }(),
      ],
      'celebrations': const [],
      'next': await _next(profile, saved['next'] as Json?, q),
    };
  }

  static String statsQuery(int profile, String curriculum) => Uri(
    queryParameters: {'profile': '$profile', 'curriculum': curriculum},
  ).query;

  static const _words = ['', 'One', 'Two', 'Three', 'Four', 'Five'];

  /// Home's next level, moved on by the answers given offline.
  Future<Json?> _next(int profile, Json? next, List<Json> queue) async {
    if (next == null || next['choose'] == true) return next;
    final p = await pack(profile);
    final topic = p == null
        ? null
        : _topics(p).where((t) => t['id'] == next['topic_id']).firstOrNull;
    if (topic == null) return next;
    final levels = _levels(topic, queue);
    var i = levels.indexWhere((s) => s['id'] == next['step_id']);
    if (i < 0) return next;
    if (levels[i]['state'] == 'mastered' &&
        i + 1 < levels.length &&
        ((topic['questions'] as Json)['${levels[i + 1]['id']}'] as List? ?? [])
            .isNotEmpty) {
      i++;
    }
    final s = levels[i];
    final answered = s['answered'] as int, required = s['required'] as int;
    final left = max(0, required - answered);
    final right = ((s['accuracy'] as int) * answered / 100).round();
    final enough =
        left > 0 &&
        100 * (right + left) >= (s['target_accuracy'] as int) * required;
    final last = i == levels.length - 1;
    return {
      ...next,
      'step_id': s['id'],
      'step': s['title'],
      'number': i + 1,
      'answered': answered,
      'accuracy': s['accuracy'],
      'left': left,
      'count': !enough
          ? ''
          : left < _words.length
          ? _words[left]
          : '$left',
      'goal': last ? 'mastery' : 'level ${i + 2}',
      'last': last,
    };
  }
}
