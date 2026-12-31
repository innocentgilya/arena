import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:provider/provider.dart';

import '../core/learning_models.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/motion.dart';
import '../widgets/common.dart';
import '../widgets/game_widgets.dart';
import '../widgets/brand.dart';

/// Custom exams, plus links to the weekly challenge and monthly exam.
class ExamsScreen extends StatefulWidget {
  const ExamsScreen({super.key});

  @override
  State<ExamsScreen> createState() => _ExamsScreenState();
}

class _ExamsScreenState extends State<ExamsScreen> {
  late Future<List<ExamSummary>> _history;

  @override
  void initState() {
    super.initState();
    _load();
  }

  void _load() {
    final session = context.read<Session>();
    setState(() {
      _history = session.api.exams(session.activeProfile!.id);
    });
  }

  Future<void> _newExam() async {
    final examId = await Navigator.of(context).push<int>(
      MaterialPageRoute(
        fullscreenDialog: true,
        builder: (_) => const ExamBuilderScreen(),
      ),
    );
    if (examId != null && mounted) {
      await context.push('/exams/$examId');
      _load();
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final wide = MediaQuery.sizeOf(context).width >= Breakpoints.medium;
    final cards = [
      _ModeCard(
        icon: PhosphorIconsFill.shuffle,
        color: Theme.of(context).colorScheme.primary,
        title: 'Custom exam',
        subtitle:
            'Pick topics and a question count. We shuffle questions from the bank.',
        action: FilledButton.icon(
          onPressed: _newExam,
          icon: const Icon(PhosphorIconsBold.plus),
          label: const Text('New exam'),
        ),
      ),
      _ModeCard(
        icon: PhosphorIconsFill.lightning,
        color: brandOrange,
        title: 'Weekly challenge',
        subtitle:
            'Same questions for everyone, one attempt, ranked by score and speed. New every Monday.',
        action: FilledButton.tonalIcon(
          onPressed: () => context.go('/compete'),
          icon: const Icon(PhosphorIconsBold.ranking),
          label: const Text('Compete'),
        ),
      ),
      _ModeCard(
        icon: PhosphorIconsFill.calendarStar,
        color: const Color(0xFF7C4DFF),
        title: 'Monthly exam',
        subtitle:
            'A full 40-question mock paper, one attempt, with a leaderboard. New on the 1st.',
        action: FilledButton.tonalIcon(
          onPressed: () => context.go('/compete'),
          icon: const Icon(PhosphorIconsBold.ranking),
          label: const Text('Compete'),
        ),
      ),
    ];
    return Scaffold(
      appBar: AppBar(title: const ScreenTitle('Exams')),
      body: RefreshIndicator(
        onRefresh: () async => _load(),
        child: CenteredBody(
          maxWidth: 980,
          child: ListView(
            padding: const EdgeInsets.fromLTRB(16, 4, 16, 32),
            children: [
              if (wide)
                IntrinsicHeight(
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      for (final (i, c) in cards.indexed) ...[
                        if (i > 0) const SizedBox(width: 12),
                        Expanded(
                          child: FadeSlideIn(index: i, child: c),
                        ),
                      ],
                    ],
                  ),
                )
              else
                for (final (i, c) in cards.indexed)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 12),
                    child: FadeSlideIn(index: i, child: c),
                  ),
              const SizedBox(height: 20),
              Text('Your exams', style: text.titleMedium),
              const SizedBox(height: 10),
              FutureBuilder<List<ExamSummary>>(
                future: _history,
                builder: (context, snap) {
                  if (snap.hasError) {
                    return ErrorView(message: '${snap.error}', onRetry: _load);
                  }
                  if (!snap.hasData) {
                    return const Center(child: CircularProgressIndicator());
                  }
                  if (snap.data!.isEmpty) {
                    return const Card(
                      child: Padding(
                        padding: EdgeInsets.all(24),
                        child: Text(
                          'No exams yet. Start a custom exam to test yourself.',
                        ),
                      ),
                    );
                  }
                  return Card(
                    child: Column(
                      children: [
                        for (final e in snap.data!)
                          ListTile(
                            leading: e.submitted
                                ? ProgressRing(
                                    value: e.total == 0 ? 0 : e.score / e.total,
                                    size: 44,
                                    stroke: 5,
                                    color: _scoreColour(e.score, e.total),
                                    child: Text(
                                      '${e.total == 0 ? 0 : (100 * e.score / e.total).round()}',
                                      style: text.labelSmall,
                                    ),
                                  )
                                : const IconTile(
                                    icon: PhosphorIconsFill.hourglassMedium,
                                    color: brandOrange,
                                  ),
                            title: Text(
                              e.title,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                            subtitle: Text(
                              e.submitted
                                  ? '${e.score}/${e.total} · ${_date(e.startedAt)}'
                                  : 'In progress · ${e.total} questions',
                            ),
                            trailing: const Icon(
                              PhosphorIconsRegular.caretRight,
                            ),
                            onTap: () => context
                                .push('/exams/${e.id}')
                                .then((_) => _load()),
                          ),
                      ],
                    ),
                  );
                },
              ),
            ],
          ),
        ),
      ),
    );
  }

  static String _date(DateTime d) {
    final l = d.toLocal();
    return '${l.day}/${l.month}/${l.year}';
  }
}

Color _scoreColour(int score, int total) {
  final pct = total == 0 ? 0 : score / total;
  return pct >= 0.7 ? successGreen : (pct >= 0.4 ? brandOrange : errorRed);
}

class _ModeCard extends StatelessWidget {
  const _ModeCard({
    required this.icon,
    required this.color,
    required this.title,
    required this.subtitle,
    this.action,
  });

  final IconData icon;
  final Color color;
  final String title;
  final String subtitle;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            IconTile(icon: icon, color: color, size: 52),
            const SizedBox(height: 14),
            Text(title, style: text.titleLarge),
            const SizedBox(height: 4),
            Text(subtitle, style: text.bodyMedium),
            if (action != null) ...[const SizedBox(height: 16), action!],
          ],
        ),
      ),
    );
  }
}

/// Choose topics, how many questions, and an optional timer.
class ExamBuilderScreen extends StatefulWidget {
  const ExamBuilderScreen({super.key});

  @override
  State<ExamBuilderScreen> createState() => _ExamBuilderScreenState();
}

class _ExamBuilderScreenState extends State<ExamBuilderScreen> {
  late Future<List<TopicSummary>> _topics;
  final _chosen = <int>{};
  double _count = 10;
  int? _minutes = 20;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    final session = context.read<Session>();
    _topics = session.api.topics(
      session.activeProfile!.id,
      curriculum: session.curriculum,
    );
  }

  Future<void> _start(int available) async {
    final session = context.read<Session>();
    setState(() => _busy = true);
    try {
      final exam = await session.api.createExam(
        session.activeProfile!.id,
        topicIds: _chosen.toList(),
        count: _count.round().clamp(1, available),
        timeLimitMinutes: _minutes,
      );
      if (mounted) Navigator.of(context).pop(exam.id);
    } catch (e) {
      if (mounted) showError(context, e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: const ScreenTitle('New custom exam')),
      body: FutureBuilder<List<TopicSummary>>(
        future: _topics,
        builder: (context, snap) {
          if (snap.hasError) return ErrorView(message: '${snap.error}');
          if (!snap.hasData) {
            return const Center(child: CircularProgressIndicator());
          }
          final topics = snap.data!.where((t) => t.questionCount > 0).toList();
          final available = topics
              .where((t) => _chosen.contains(t.id))
              .fold<int>(0, (s, t) => s + t.questionCount);
          if (topics.isEmpty) {
            return const EmptyView(
              icon: PhosphorIconsRegular.hourglass,
              message:
                  'No approved questions in this syllabus yet.\nCheck back soon.',
            );
          }
          final maxCount = available.clamp(1, 60).toDouble();
          final count = _count.clamp(1, maxCount);
          return CenteredBody(
            maxWidth: 720,
            child: ListView(
              padding: const EdgeInsets.all(20),
              children: [
                Text('1. Topics', style: text.titleMedium),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    for (final t in topics)
                      FilterChip(
                        label: Text('${t.name} · ${t.grade.name}'),
                        selected: _chosen.contains(t.id),
                        onSelected: (on) => setState(
                          () => on ? _chosen.add(t.id) : _chosen.remove(t.id),
                        ),
                      ),
                  ],
                ),
                const SizedBox(height: 24),
                Text(
                  '2. Number of questions: ${count.round()}',
                  style: text.titleMedium,
                ),
                Slider(
                  value: count.toDouble(),
                  min: 1,
                  max: maxCount < 2 ? 2 : maxCount,
                  divisions: maxCount < 2 ? 1 : (maxCount - 1).round(),
                  label: '${count.round()}',
                  onChanged: _chosen.isEmpty
                      ? null
                      : (v) => setState(() => _count = v),
                ),
                Text(
                  _chosen.isEmpty
                      ? 'Choose at least one topic.'
                      : '$available questions available',
                  style: text.bodySmall,
                ),
                const SizedBox(height: 24),
                Text('3. Timer', style: text.titleMedium),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  children: [
                    for (final m in const [null, 10, 20, 30, 60])
                      ChoiceChip(
                        label: Text(m == null ? 'No timer' : '$m min'),
                        selected: _minutes == m,
                        onSelected: (_) => setState(() => _minutes = m),
                      ),
                  ],
                ),
                const SizedBox(height: 32),
                FilledButton.icon(
                  icon: const Icon(PhosphorIconsBold.play),
                  label: const Text('Start exam'),
                  onPressed: _chosen.isEmpty || _busy
                      ? null
                      : () => _start(available),
                ),
              ],
            ),
          );
        },
      ),
    );
  }
}
