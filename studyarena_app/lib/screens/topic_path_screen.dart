import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:provider/provider.dart';

import '../core/learning_models.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/common.dart';
import '../widgets/game_widgets.dart';

/// A topic's levels as a winding path: mastered, open, locked.
class TopicPathScreen extends StatefulWidget {
  const TopicPathScreen({super.key, required this.topicId});

  final int topicId;

  @override
  State<TopicPathScreen> createState() => _TopicPathScreenState();
}

class _TopicPathScreenState extends State<TopicPathScreen> {
  late Future<TopicDetail> _topic;

  @override
  void initState() {
    super.initState();
    _load();
  }

  void _load() {
    final session = context.read<Session>();
    setState(
      () =>
          _topic = session.api.topic(session.activeProfile!.id, widget.topicId),
    );
  }

  Future<void> _open(StepInfo step) async {
    if (step.progress.state == LevelState.locked) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Master the level before this one to unlock it.'),
        ),
      );
      return;
    }
    if (step.questionCount == 0) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Questions for this level are still being reviewed.'),
        ),
      );
      return;
    }
    await context.push('/learn/topic/${widget.topicId}/practice/${step.id}');
    if (mounted) _load();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: FutureBuilder<TopicDetail>(
        future: _topic,
        builder: (context, snap) {
          if (snap.hasError) {
            return Scaffold(
              appBar: AppBar(),
              body: ErrorView(message: '${snap.error}', onRetry: _load),
            );
          }
          if (!snap.hasData) {
            return const Center(child: CircularProgressIndicator());
          }
          final topic = snap.data!;
          final mastered = topic.steps
              .where((s) => s.progress.state == LevelState.mastered)
              .length;
          final text = Theme.of(context).textTheme;
          return CustomScrollView(
            slivers: [
              SliverAppBar.large(
                title: Text(topic.name),
                actions: [
                  Padding(
                    padding: const EdgeInsets.only(right: 16),
                    child: Center(
                      child: Text(
                        '$mastered/${topic.steps.length}',
                        style: text.titleMedium,
                      ),
                    ),
                  ),
                ],
              ),
              SliverToBoxAdapter(
                child: CenteredBody(
                  maxWidth: 640,
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(20, 0, 20, 8),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          '${topic.curriculum} · ${topic.grade}',
                          style: text.labelLarge,
                        ),
                        if (topic.description.isNotEmpty) ...[
                          const SizedBox(height: 4),
                          Text(topic.description, style: text.bodyLarge),
                        ],
                        const SizedBox(height: 12),
                        FatProgressBar(
                          value: topic.steps.isEmpty
                              ? 0
                              : mastered / topic.steps.length,
                          color: successGreen,
                        ),
                      ],
                    ),
                  ),
                ),
              ),
              SliverList.builder(
                itemCount: topic.steps.length,
                itemBuilder: (context, i) => CenteredBody(
                  maxWidth: 640,
                  child: _LevelNode(
                    step: topic.steps[i],
                    // zig-zag the nodes for a "path" feel
                    offset: const [0.0, 0.35, 0.0, -0.35][i % 4],
                    isLast: i == topic.steps.length - 1,
                    onTap: () => _open(topic.steps[i]),
                  ),
                ),
              ),
              const SliverToBoxAdapter(child: SizedBox(height: 48)),
            ],
          );
        },
      ),
    );
  }
}

class _LevelNode extends StatelessWidget {
  const _LevelNode({
    required this.step,
    required this.offset,
    required this.isLast,
    required this.onTap,
  });

  final StepInfo step;
  final double offset;
  final bool isLast;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    final p = step.progress;
    final (colour, icon) = switch (p.state) {
      LevelState.mastered => (successGreen, PhosphorIconsFill.star),
      LevelState.open => (brandOrange, PhosphorIconsFill.play),
      LevelState.locked => (scheme.outline, PhosphorIconsFill.lockSimple),
    };
    final node = GestureDetector(
      onTap: onTap,
      child: Column(
        children: [
          ProgressRing(
            value: p.state == LevelState.mastered ? 1 : p.fill,
            size: 92,
            stroke: 8,
            color: colour,
            child: CircleAvatar(
              radius: 32,
              backgroundColor: p.state == LevelState.locked
                  ? scheme.surfaceContainerHighest
                  : colour,
              child: Icon(
                icon,
                color: p.state == LevelState.locked
                    ? scheme.outline
                    : Colors.white,
                size: 30,
              ),
            ),
          ),
          const SizedBox(height: 8),
          SizedBox(
            width: 220,
            child: Column(
              children: [
                Text(
                  'Level ${step.order}',
                  style: text.labelMedium?.copyWith(color: colour),
                ),
                Text(
                  step.title,
                  textAlign: TextAlign.center,
                  style: text.titleMedium,
                ),
                const SizedBox(height: 4),
                Text(
                  switch (p.state) {
                    LevelState.mastered => 'Mastered ✓',
                    LevelState.locked => 'Locked',
                    LevelState.open when p.answered == 0 => step.objective,
                    LevelState.open =>
                      '${p.answered}/${p.required} answered · ${p.accuracy}% right (need ${p.targetAccuracy}%)',
                  },
                  textAlign: TextAlign.center,
                  maxLines: 3,
                  overflow: TextOverflow.ellipsis,
                  style: text.bodySmall,
                ),
              ],
            ),
          ),
        ],
      ),
    );
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 12),
      child: Align(alignment: Alignment(offset, 0), child: node),
    );
  }
}
