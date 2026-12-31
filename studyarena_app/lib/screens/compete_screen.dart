import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:provider/provider.dart';

import '../core/learning_models.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/common.dart';
import '../widgets/compete_widgets.dart';
import '../widgets/game_widgets.dart';
import '../widgets/motion.dart';
import 'tournaments_screen.dart';
import '../widgets/brand.dart';

/// Weekly challenge, monthly exam, tournaments and the leaderboards.
class CompeteScreen extends StatefulWidget {
  const CompeteScreen({super.key});

  @override
  State<CompeteScreen> createState() => _CompeteScreenState();
}

class _CompeteScreenState extends State<CompeteScreen> {
  late Future<ChallengeInfo?> _weekly;
  late Future<ChallengeInfo?> _monthly;
  late Future<List<TournamentSummary>> _cups;
  late Future<XpBoard> _board;
  String _period = 'week';
  String _scope = 'all';
  String _ranking = 'weekly';

  @override
  void initState() {
    super.initState();
    _load();
  }

  void _load() {
    final session = context.read<Session>();
    final id = session.activeProfile!.id;
    setState(() {
      _weekly = session.api.currentChallenge(id, session.curriculum);
      _monthly = session.api.currentChallenge(
        id,
        session.curriculum,
        kind: 'monthly',
      );
      _cups = session.api.tournaments(id);
      _board = session.api.leaderboard(id, period: _period, scope: _scope);
    });
  }

  void _loadBoard() {
    final session = context.read<Session>();
    setState(
      () => _board = session.api.leaderboard(
        session.activeProfile!.id,
        period: _period,
        scope: _scope,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final width = MediaQuery.sizeOf(context).width;
    final wide = width >= Breakpoints.expanded;
    final weekly = FadeSlideIn(
      child: _ChallengeSlot(future: _weekly, monthly: false, onChanged: _load),
    );
    final monthly = FadeSlideIn(
      index: 1,
      child: _ChallengeSlot(future: _monthly, monthly: true, onChanged: _load),
    );
    final rankings = FadeSlideIn(index: 3, child: _rankingsCard(context));
    final board = FadeSlideIn(index: 4, child: _boardCard(context));
    return Scaffold(
      appBar: AppBar(
        title: const ScreenTitle('Compete'),
        actions: [
          TextButton.icon(
            style: TextButton.styleFrom(foregroundColor: brandLime),
            onPressed: () => context.push('/trophies'),
            icon: const Icon(PhosphorIconsBold.trophy),
            label: const Text('Trophies'),
          ),
          const SizedBox(width: 8),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async => _load(),
        child: CenteredBody(
          maxWidth: 1100,
          child: ListView(
            padding: const EdgeInsets.fromLTRB(16, 4, 16, 32),
            children: [
              if (width >= Breakpoints.medium)
                IntrinsicHeight(
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Expanded(child: weekly),
                      const SizedBox(width: 16),
                      Expanded(child: monthly),
                    ],
                  ),
                )
              else ...[
                weekly,
                const SizedBox(height: 16),
                monthly,
              ],
              FadeSlideIn(index: 2, child: _tournaments(context, width)),
              const SizedBox(height: 16),
              if (wide)
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(child: rankings),
                    const SizedBox(width: 16),
                    Expanded(child: board),
                  ],
                )
              else ...[
                rankings,
                const SizedBox(height: 16),
                board,
              ],
              const SizedBox(height: 16),
              Card(
                child: ListTile(
                  leading: const IconTile(
                    icon: PhosphorIconsFill.exam,
                    color: brandBlue,
                  ),
                  title: const Text('Custom exams'),
                  subtitle: const Text(
                    'Practise under exam conditions, at your own pace.',
                  ),
                  trailing: const Icon(PhosphorIconsBold.caretRight),
                  onTap: () => context.go('/exams'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _tournaments(BuildContext context, double width) {
    final text = Theme.of(context).textTheme;
    return FutureBuilder<List<TournamentSummary>>(
      future: _cups,
      builder: (context, snap) {
        final items = (snap.data ?? const <TournamentSummary>[])
            .where((t) => t.status != 'finished')
            .take(3)
            .toList();
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(4, 24, 0, 8),
              child: Row(
                children: [
                  Expanded(child: Text('Tournaments', style: text.titleLarge)),
                  TextButton(
                    onPressed: () async {
                      await context.push('/tournaments');
                      _load();
                    },
                    child: const Text('All tournaments'),
                  ),
                ],
              ),
            ),
            if (snap.connectionState != ConnectionState.done)
              const Padding(
                padding: EdgeInsets.all(16),
                child: Center(child: CircularProgressIndicator()),
              )
            else if (items.isEmpty)
              const Card(
                child: ListTile(
                  leading: IconTile(
                    icon: PhosphorIconsFill.flagBanner,
                    color: brandBlue,
                  ),
                  title: Text('No tournaments right now'),
                  subtitle: Text(
                    'Tournaments run in rounds: the best in each round go '
                    'through to the next. Watch this space.',
                  ),
                ),
              )
            else
              TournamentGrid(
                items: items,
                columns: width >= 1000
                    ? 3
                    : (width >= Breakpoints.medium ? 2 : 1),
                onChanged: _load,
              ),
          ],
        );
      },
    );
  }

  Widget _rankingsCard(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final monthly = _ranking == 'monthly';
    return Card(
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Wrap(
                alignment: WrapAlignment.spaceBetween,
                crossAxisAlignment: WrapCrossAlignment.center,
                runSpacing: 8,
                children: [
                  Text('Rankings', style: text.titleMedium),
                  SegmentedButton<String>(
                    showSelectedIcon: false,
                    segments: const [
                      ButtonSegment(value: 'weekly', label: Text('This week')),
                      ButtonSegment(
                        value: 'monthly',
                        label: Text('This month'),
                      ),
                    ],
                    selected: {_ranking},
                    onSelectionChanged: (s) =>
                        setState(() => _ranking = s.first),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 6),
            FutureBuilder<ChallengeInfo?>(
              future: monthly ? _monthly : _weekly,
              builder: (context, snap) {
                if (snap.connectionState != ConnectionState.done) {
                  return const Padding(
                    padding: EdgeInsets.all(24),
                    child: Center(child: CircularProgressIndicator()),
                  );
                }
                final c = snap.data;
                if (c == null || c.top.isEmpty) {
                  return Padding(
                    padding: const EdgeInsets.all(16),
                    child: Text(
                      monthly
                          ? "No one has finished this month's exam yet. Be the first!"
                          : "No one has finished this week's challenge yet. Be the first!",
                    ),
                  );
                }
                return Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    for (final (i, r) in c.top.indexed)
                      FadeSlideIn(
                        index: i,
                        offset: 8,
                        child: BoardTile(
                          row: r,
                          trailing: '${r.score}/${r.total}',
                        ),
                      ),
                    Padding(
                      padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
                      child: Text(
                        'Ranked by score, then by time taken.',
                        style: text.bodySmall,
                      ),
                    ),
                  ],
                );
              },
            ),
          ],
        ),
      ),
    );
  }

  Widget _boardCard(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Wrap(
                alignment: WrapAlignment.spaceBetween,
                crossAxisAlignment: WrapCrossAlignment.center,
                runSpacing: 8,
                children: [
                  Text('XP leaderboard', style: text.titleMedium),
                  SegmentedButton<String>(
                    showSelectedIcon: false,
                    segments: const [
                      ButtonSegment(value: 'week', label: Text('This week')),
                      ButtonSegment(value: 'all', label: Text('All time')),
                    ],
                    selected: {_period},
                    onSelectionChanged: (s) {
                      _period = s.first;
                      _loadBoard();
                    },
                  ),
                ],
              ),
            ),
            const SizedBox(height: 10),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Wrap(
                spacing: 8,
                children: [
                  for (final (key, label) in const [
                    ('all', 'Everyone'),
                    ('school', 'My school'),
                    ('grade', 'My grade'),
                  ])
                    ChoiceChip(
                      label: Text(label),
                      selected: _scope == key,
                      onSelected: (_) {
                        _scope = key;
                        _loadBoard();
                      },
                    ),
                ],
              ),
            ),
            const SizedBox(height: 6),
            FutureBuilder<XpBoard>(
              future: _board,
              builder: (context, snap) {
                if (snap.hasError) {
                  return ErrorView(
                    message: '${snap.error}',
                    onRetry: _loadBoard,
                  );
                }
                if (!snap.hasData) {
                  return const Padding(
                    padding: EdgeInsets.all(24),
                    child: Center(child: CircularProgressIndicator()),
                  );
                }
                final b = snap.data!;
                if (b.rows.isEmpty) {
                  return const Padding(
                    padding: EdgeInsets.all(20),
                    child: Text(
                      'No XP here yet. Answer a question to get on the board!',
                    ),
                  );
                }
                final meShown = b.rows.any((r) => r.isMe);
                return Column(
                  children: [
                    for (final (i, r) in b.rows.indexed)
                      FadeSlideIn(
                        index: i,
                        offset: 8,
                        child: BoardTile(row: r, trailing: '${r.xp} XP'),
                      ),
                    if (b.me != null && !meShown) ...[
                      const Divider(),
                      BoardTile(row: b.me!, trailing: '${b.me!.xp} XP'),
                    ],
                  ],
                );
              },
            ),
          ],
        ),
      ),
    );
  }
}

/// The weekly challenge or monthly exam card, with loading and empty states.
class _ChallengeSlot extends StatelessWidget {
  const _ChallengeSlot({
    required this.future,
    required this.monthly,
    required this.onChanged,
  });

  final Future<ChallengeInfo?> future;
  final bool monthly;
  final VoidCallback onChanged;

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<ChallengeInfo?>(
      future: future,
      builder: (context, snap) {
        if (snap.hasError) {
          return ErrorView(message: '${snap.error}', onRetry: onChanged);
        }
        if (snap.connectionState != ConnectionState.done) {
          return const Padding(
            padding: EdgeInsets.all(24),
            child: Center(child: CircularProgressIndicator()),
          );
        }
        final c = snap.data;
        if (c == null) {
          return Card(
            child: ListTile(
              leading: IconTile(
                icon: monthly
                    ? PhosphorIconsFill.calendarStar
                    : PhosphorIconsFill.lightning,
                color: monthly ? brandBlue : brandOrange,
              ),
              title: Text(monthly ? 'Monthly exam' : 'Weekly challenge'),
              subtitle: const Text(
                'It starts once questions are approved for your syllabus.',
              ),
            ),
          );
        }
        return ChallengeCard(challenge: c, onChanged: onChanged);
      },
    );
  }
}
