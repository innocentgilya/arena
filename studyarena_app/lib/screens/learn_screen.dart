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

/// Pick a syllabus (8-4-4 or CBC) and grade, then a topic to climb.
class LearnScreen extends StatefulWidget {
  const LearnScreen({super.key});

  @override
  State<LearnScreen> createState() => _LearnScreenState();
}

class _LearnScreenState extends State<LearnScreen> {
  late Future<List<Curriculum>> _curricula;
  Future<List<TopicSummary>>? _topics;
  String? _loadedFor;
  String? _grade;

  @override
  void initState() {
    super.initState();
    _curricula = context.read<Session>().api.curricula();
  }

  void _loadTopics(String curriculum) {
    final session = context.read<Session>();
    _loadedFor = curriculum;
    _topics = session.api.topics(
      session.activeProfile!.id,
      curriculum: curriculum,
    );
  }

  @override
  Widget build(BuildContext context) {
    final session = context.watch<Session>();
    if (_loadedFor != session.curriculum) {
      _grade = null;
      _loadTopics(session.curriculum);
    }
    return Scaffold(
      appBar: AppBar(
        title: const ScreenTitle('Learn'),
        actions: [
          if (session.stats != null)
            Padding(
              padding: const EdgeInsets.only(right: 16),
              child: StreakChip(
                days: session.stats!.streak,
                activeToday: session.stats!.activeToday,
              ),
            ),
        ],
      ),
      body: FutureBuilder<List<Curriculum>>(
        future: _curricula,
        builder: (context, snap) {
          if (snap.hasError) {
            return ErrorView(
              message: '${snap.error}',
              onRetry: () => setState(() {
                _curricula = session.api.curricula();
              }),
            );
          }
          if (!snap.hasData) {
            return const Center(child: CircularProgressIndicator());
          }
          final curricula = snap.data!;
          final current =
              curricula
                  .where((c) => c.code == session.curriculum)
                  .firstOrNull ??
              curricula.firstOrNull;
          if (current == null) {
            return const EmptyView(
              icon: PhosphorIconsRegular.books,
              message: 'No syllabus loaded yet.',
            );
          }
          return CenteredBody(
            maxWidth: 980,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
                  child: SegmentedButton<String>(
                    segments: [
                      for (final c in curricula)
                        ButtonSegment(
                          value: c.code,
                          label: Text(c.shortName),
                          icon: Icon(
                            c.code.contains('cbc')
                                ? PhosphorIconsRegular.puzzlePiece
                                : PhosphorIconsRegular.graduationCap,
                          ),
                        ),
                    ],
                    selected: {current.code},
                    onSelectionChanged: (s) => session.setCurriculum(s.first),
                  ),
                ),
                SizedBox(
                  height: 48,
                  child: ListView(
                    scrollDirection: Axis.horizontal,
                    padding: const EdgeInsets.symmetric(horizontal: 12),
                    children: [
                      _chip('All', null),
                      for (final g in current.grades) _chip(g.name, g.code),
                    ],
                  ),
                ),
                Expanded(child: _topicList(current)),
              ],
            ),
          );
        },
      ),
    );
  }

  Widget _chip(String label, String? code) => Padding(
    padding: const EdgeInsets.symmetric(horizontal: 4),
    child: ChoiceChip(
      label: Text(label),
      selected: _grade == code,
      onSelected: (_) => setState(() => _grade = code),
    ),
  );

  Widget _topicList(Curriculum curriculum) {
    return FutureBuilder<List<TopicSummary>>(
      future: _topics,
      builder: (context, snap) {
        if (snap.hasError) {
          return ErrorView(
            message: '${snap.error}',
            onRetry: () => setState(() => _loadTopics(curriculum.code)),
          );
        }
        if (!snap.hasData) {
          return const Center(child: CircularProgressIndicator());
        }
        var topics = snap.data!
            .where((t) => _grade == null || t.grade.code == _grade)
            .toList();
        // Topics with a learning path first, then the rest in syllabus order.
        topics = [
          ...topics.where((t) => t.hasPath),
          ...topics.where((t) => !t.hasPath),
        ];
        final ready = topics.where((t) => t.hasPath).toList();
        final later = topics.where((t) => !t.hasPath).toList();
        return RefreshIndicator(
          onRefresh: () async {
            setState(() => _loadTopics(curriculum.code));
            await _topics;
          },
          child: ListView(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
            children: [
              if (ready.isNotEmpty) ...[
                _header('Learning paths'),
                for (final (i, t) in ready.indexed)
                  FadeSlideIn(
                    index: i,
                    child: PressScale(child: _PathCard(topic: t)),
                  ),
              ],
              if (later.isNotEmpty) ...[
                _header('More topics'),
                Card(
                  child: Column(
                    children: [
                      for (final t in later)
                        ListTile(
                          leading: Icon(
                            PhosphorIconsRegular.lockSimple,
                            color: Theme.of(context).colorScheme.outline,
                          ),
                          title: Text(t.name),
                          subtitle: Text(
                            [
                              t.grade.name,
                              if (t.strand.isNotEmpty) t.strand,
                            ].join(' · '),
                          ),
                          trailing: Text(
                            t.questionCount > 0
                                ? '${t.questionCount} questions'
                                : 'Coming soon',
                            style: Theme.of(context).textTheme.bodySmall,
                          ),
                        ),
                    ],
                  ),
                ),
              ],
            ],
          ),
        );
      },
    );
  }

  Widget _header(String text) => Padding(
    padding: const EdgeInsets.fromLTRB(4, 16, 4, 10),
    child: Text(text, style: Theme.of(context).textTheme.titleMedium),
  );
}

class _PathCard extends StatelessWidget {
  const _PathCard({required this.topic});

  final TopicSummary topic;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final done = topic.masteredSteps == topic.stepCount;
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Card(
        child: InkWell(
          onTap: () => context.push('/learn/topic/${topic.id}'),
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Row(
              children: [
                ProgressRing(
                  value: topic.progress,
                  size: 64,
                  stroke: 7,
                  color: done ? successGreen : brandOrange,
                  child: Icon(
                    done
                        ? PhosphorIconsFill.sealCheck
                        : PhosphorIconsFill.mathOperations,
                    color: done
                        ? successGreen
                        : Theme.of(context).colorScheme.primary,
                  ),
                ),
                const SizedBox(width: 16),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(topic.name, style: text.titleMedium),
                      Text(topic.grade.name, style: text.bodySmall),
                      if (topic.description.isNotEmpty) ...[
                        const SizedBox(height: 4),
                        Text(
                          topic.description,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ],
                      const SizedBox(height: 8),
                      Text(
                        '${topic.masteredSteps} of ${topic.stepCount} levels mastered',
                        style: text.labelMedium,
                      ),
                    ],
                  ),
                ),
                const Icon(PhosphorIconsRegular.caretRight),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
