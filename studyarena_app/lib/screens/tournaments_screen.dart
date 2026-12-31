import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:provider/provider.dart';

import '../core/learning_models.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/celebration.dart';
import '../widgets/common.dart';
import '../widgets/compete_widgets.dart';
import '../widgets/game_widgets.dart';
import '../widgets/motion.dart';
import '../widgets/brand.dart';

const _months = [
  'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', //
  'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
];
const _days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

String shortDate(DateTime d) {
  final l = d.toLocal();
  return '${l.day} ${_months[l.month - 1]}';
}

String dayTime(DateTime d) {
  final l = d.toLocal();
  final hh = l.hour.toString().padLeft(2, '0');
  final mm = l.minute.toString().padLeft(2, '0');
  return '${_days[l.weekday - 1]} ${shortDate(l)}, $hh:$mm';
}

const _liveGreen = Color(0xFF137A3C);

/// Live / Starts 11 Jan / Finished.
class TournamentStatusChip extends StatelessWidget {
  const TournamentStatusChip({super.key, required this.t});

  final TournamentSummary t;

  @override
  Widget build(BuildContext context) {
    final (label, fg, bg) = switch (t.status) {
      'live' => ('Live', _liveGreen, const Color(0xFFE7F8EE)),
      'upcoming' => (
        t.startsAt == null ? 'Soon' : 'Starts ${shortDate(t.startsAt!)}',
        brandBlueDark,
        blueWash,
      ),
      _ => ('Finished', Colors.blueGrey, const Color(0xFFF1F3F8)),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(99),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (t.status == 'live') ...[
            const Icon(Icons.circle, size: 8, color: _liveGreen),
            const SizedBox(width: 6),
          ],
          Text(
            label,
            style: Theme.of(context).textTheme.labelMedium?.copyWith(
              color: fg,
              fontWeight: FontWeight.w800,
            ),
          ),
        ],
      ),
    );
  }
}

/// A tournament in a list: tap to open it.
class TournamentCard extends StatelessWidget {
  const TournamentCard({super.key, required this.t, this.onChanged});

  final TournamentSummary t;
  final VoidCallback? onChanged;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final scheme = Theme.of(context).colorScheme;
    final round = t.currentRoundName;
    return PressScale(
      child: Card(
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: () async {
            await context.push('/tournaments/${t.id}');
            onChanged?.call();
          },
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const IconTile(
                      icon: PhosphorIconsFill.flagBanner,
                      color: brandBlue,
                      size: 40,
                    ),
                    const Spacer(),
                    TournamentStatusChip(t: t),
                  ],
                ),
                const SizedBox(height: 12),
                Text(t.title, style: text.titleMedium),
                const SizedBox(height: 4),
                Text(
                  [
                    t.curriculum,
                    if (t.forGrade.isNotEmpty) t.forGrade,
                    '${t.rounds} round${t.rounds == 1 ? '' : 's'}',
                    '${t.entrants} joined',
                  ].join(' · '),
                  style: text.bodySmall?.copyWith(
                    color: scheme.onSurfaceVariant,
                  ),
                ),
                if (t.prize.isNotEmpty) ...[
                  const SizedBox(height: 8),
                  Row(
                    children: [
                      const Icon(
                        PhosphorIconsFill.gift,
                        size: 16,
                        color: Color(0xFFE0A100),
                      ),
                      const SizedBox(width: 6),
                      Expanded(
                        child: Text(
                          t.prize,
                          style: text.labelLarge,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                    ],
                  ),
                ],
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      child: t.joined
                          ? Text(
                              t.myStatus,
                              style: text.labelLarge?.copyWith(
                                color: brandBlue,
                              ),
                            )
                          : Text(
                              t.canJoin ? 'Open to join' : t.joinReason,
                              style: text.bodySmall?.copyWith(
                                color: scheme.onSurfaceVariant,
                              ),
                            ),
                    ),
                    if (round != null && t.status != 'finished')
                      Text(
                        t.currentRoundOpen
                            ? '$round closes ${shortDate(t.currentRoundClosesAt!)}'
                            : '$round opens ${shortDate(t.currentRoundOpensAt!)}',
                        style: text.bodySmall?.copyWith(
                          color: scheme.onSurfaceVariant,
                        ),
                      ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Every published tournament: live, coming up and finished.
class TournamentsScreen extends StatefulWidget {
  const TournamentsScreen({super.key});

  @override
  State<TournamentsScreen> createState() => _TournamentsScreenState();
}

class _TournamentsScreenState extends State<TournamentsScreen> {
  late Future<List<TournamentSummary>> _items;

  @override
  void initState() {
    super.initState();
    _load();
  }

  void _load() {
    final session = context.read<Session>();
    setState(() {
      _items = session.api.tournaments(session.activeProfile!.id);
    });
  }

  @override
  Widget build(BuildContext context) {
    final width = MediaQuery.sizeOf(context).width;
    final columns = width >= 1000 ? 3 : (width >= Breakpoints.medium ? 2 : 1);
    return Scaffold(
      appBar: AppBar(title: const ScreenTitle('Tournaments')),
      body: FutureBuilder<List<TournamentSummary>>(
        future: _items,
        builder: (context, snap) {
          if (snap.hasError) {
            return ErrorView(message: '${snap.error}', onRetry: _load);
          }
          if (!snap.hasData) {
            return const Center(child: CircularProgressIndicator());
          }
          final all = snap.data!;
          if (all.isEmpty) {
            return const EmptyView(
              icon: PhosphorIconsRegular.flagBanner,
              message:
                  'No tournaments yet. When one is announced, it will appear here.',
            );
          }
          final groups = [
            ('Live now', all.where((t) => t.status == 'live').toList()),
            ('Coming up', all.where((t) => t.status == 'upcoming').toList()),
            ('Finished', all.where((t) => t.status == 'finished').toList()),
          ];
          return RefreshIndicator(
            onRefresh: () async => _load(),
            child: CenteredBody(
              maxWidth: 1100,
              child: ListView(
                padding: const EdgeInsets.fromLTRB(16, 4, 16, 32),
                children: [
                  Text(
                    'Knockout competitions in rounds. Join before the first '
                    'round closes, sit each round once, and the best go through.',
                    style: Theme.of(context).textTheme.bodyMedium,
                  ),
                  for (final (title, items) in groups)
                    if (items.isNotEmpty) ...[
                      Padding(
                        padding: const EdgeInsets.fromLTRB(4, 24, 4, 10),
                        child: Text(
                          title,
                          style: Theme.of(context).textTheme.titleLarge,
                        ),
                      ),
                      TournamentGrid(
                        items: items,
                        columns: columns,
                        onChanged: _load,
                      ),
                    ],
                ],
              ),
            ),
          );
        },
      ),
    );
  }
}

/// Tournament cards in even columns.
class TournamentGrid extends StatelessWidget {
  const TournamentGrid({
    super.key,
    required this.items,
    required this.columns,
    this.onChanged,
  });

  final List<TournamentSummary> items;
  final int columns;
  final VoidCallback? onChanged;

  @override
  Widget build(BuildContext context) {
    final rows = <Widget>[];
    for (var i = 0; i < items.length; i += columns) {
      rows.add(
        IntrinsicHeight(
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              for (var j = i; j < i + columns; j++) ...[
                if (j > i) const SizedBox(width: 12),
                Expanded(
                  child: j < items.length
                      ? FadeSlideIn(
                          index: j,
                          child: TournamentCard(
                            t: items[j],
                            onChanged: onChanged,
                          ),
                        )
                      : const SizedBox(),
                ),
              ],
            ],
          ),
        ),
      );
      rows.add(const SizedBox(height: 12));
    }
    return Column(children: rows);
  }
}

/// One tournament: join, sit rounds, see who goes through.
class TournamentScreen extends StatefulWidget {
  const TournamentScreen({super.key, required this.id});

  final int id;

  @override
  State<TournamentScreen> createState() => _TournamentScreenState();
}

class _TournamentScreenState extends State<TournamentScreen> {
  late Future<TournamentDetail> _detail;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  void _load() {
    final session = context.read<Session>();
    setState(() {
      _detail = session.api.tournament(session.activeProfile!.id, widget.id);
    });
    _detail.then((d) {
      if (mounted && d.celebrations.isNotEmpty) {
        showCelebrations(context, d.celebrations);
      }
    }, onError: (_) {});
  }

  Future<void> _join() async {
    final session = context.read<Session>();
    setState(() => _busy = true);
    try {
      final party = await session.api.joinTournament(
        session.activeProfile!.id,
        widget.id,
      );
      if (mounted && party.isNotEmpty) await showCelebrations(context, party);
    } catch (e) {
      if (mounted) showError(context, e);
    }
    if (mounted) {
      setState(() => _busy = false);
      _load();
    }
  }

  Future<void> _start(TournamentRoundInfo r) async {
    final session = context.read<Session>();
    if (r.attemptExamId != null) {
      await context.push('/exams/${r.attemptExamId}');
      _load();
      return;
    }
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(r.name),
        content: Text(
          '${r.questionCount} questions in ${r.timeLimitMinutes} minutes. '
          'You get one attempt and the timer starts now. Ready?',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Not yet'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Start'),
          ),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    try {
      final exam = await session.api.startTournamentRound(
        session.activeProfile!.id,
        widget.id,
        r.number,
      );
      if (mounted) await context.push('/exams/${exam.id}');
    } catch (e) {
      if (mounted) showError(context, e);
    }
    if (mounted) _load();
  }

  @override
  Widget build(BuildContext context) {
    final wide = MediaQuery.sizeOf(context).width >= Breakpoints.expanded;
    return Scaffold(
      appBar: AppBar(title: const ScreenTitle('Tournament')),
      body: FutureBuilder<TournamentDetail>(
        future: _detail,
        builder: (context, snap) {
          if (snap.hasError) {
            return ErrorView(message: '${snap.error}', onRetry: _load);
          }
          if (!snap.hasData) {
            return const Center(child: CircularProgressIndicator());
          }
          final d = snap.data!;
          final rounds = FadeSlideIn(index: 1, child: _roundsCard(d));
          final board = FadeSlideIn(index: 2, child: _boardCard(d));
          return RefreshIndicator(
            onRefresh: () async => _load(),
            child: CenteredBody(
              maxWidth: 1100,
              child: ListView(
                padding: const EdgeInsets.fromLTRB(16, 4, 16, 32),
                children: [
                  FadeSlideIn(child: _hero(d)),
                  const SizedBox(height: 16),
                  if (wide)
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Expanded(child: rounds),
                        const SizedBox(width: 16),
                        Expanded(child: board),
                      ],
                    )
                  else ...[
                    rounds,
                    const SizedBox(height: 16),
                    board,
                  ],
                ],
              ),
            ),
          );
        },
      ),
    );
  }

  Widget _hero(TournamentDetail d) {
    final t = d.summary;
    final text = Theme.of(context).textTheme;
    final cta = t.joined
        ? Container(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
            decoration: BoxDecoration(
              color: glass,
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: glassLine),
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(
                  t.myStatus == 'Champion'
                      ? PhosphorIconsFill.trophy
                      : t.myStatus.startsWith('Out')
                      ? PhosphorIconsFill.flag
                      : PhosphorIconsFill.checkCircle,
                  color: const Color(0xFFFFD45C),
                ),
                const SizedBox(width: 8),
                Text(
                  t.myStatus,
                  style: text.titleSmall?.copyWith(color: Colors.white),
                ),
              ],
            ),
          )
        : t.canJoin
        ? FilledButton.icon(
            style: FilledButton.styleFrom(
              backgroundColor: Colors.white,
              foregroundColor: brandBlueDark,
            ),
            onPressed: _busy ? null : _join,
            icon: const Icon(PhosphorIconsBold.userPlus),
            label: const Text('Join the tournament'),
          )
        : Text(
            t.joinReason,
            style: text.bodyMedium?.copyWith(color: Colors.white70),
          );
    return Card(
      clipBehavior: Clip.antiAlias,
      color: deepBlue,
      child: Ink(
        decoration: const BoxDecoration(gradient: deepGradient),
        child: Padding(
          padding: const EdgeInsets.all(22),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                [
                  'TOURNAMENT',
                  t.curriculum,
                  if (t.forGrade.isNotEmpty) t.forGrade.toUpperCase(),
                ].join(' · '),
                style: text.labelSmall?.copyWith(
                  color: brandLime,
                  letterSpacing: 1.4,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                t.title,
                style: text.headlineSmall?.copyWith(color: Colors.white),
              ),
              if (d.description.isNotEmpty) ...[
                const SizedBox(height: 6),
                Text(
                  d.description,
                  style: text.bodyMedium?.copyWith(color: Colors.white70),
                ),
              ],
              const SizedBox(height: 14),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  GlassFact(
                    PhosphorIconsBold.stack,
                    '${t.rounds} round${t.rounds == 1 ? '' : 's'}',
                  ),
                  GlassFact(
                    PhosphorIconsBold.usersThree,
                    '${t.entrants} joined',
                  ),
                  if (t.startsAt != null && t.endsAt != null)
                    GlassFact(
                      PhosphorIconsBold.calendarBlank,
                      '${shortDate(t.startsAt!)} – ${shortDate(t.endsAt!)}',
                    ),
                  GlassFact(
                    PhosphorIconsBold.lightning,
                    '${d.winnerXp} XP to the winner',
                  ),
                  if (t.prize.isNotEmpty)
                    GlassFact(PhosphorIconsBold.gift, t.prize),
                ],
              ),
              const SizedBox(height: 18),
              cta,
            ],
          ),
        ),
      ),
    );
  }

  Widget _roundsCard(TournamentDetail d) {
    final text = Theme.of(context).textTheme;
    final scheme = Theme.of(context).colorScheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 14, 16, 6),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('Rounds', style: text.titleMedium),
            for (final (i, r) in d.rounds.indexed) ...[
              if (i > 0) const Divider(height: 1),
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 14),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    _RoundNumber(r: r),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            children: [
                              Text(r.name, style: text.titleSmall),
                              if (r.state == 'open') ...[
                                const SizedBox(width: 8),
                                Text(
                                  '● Open',
                                  style: text.labelMedium?.copyWith(
                                    color: _liveGreen,
                                  ),
                                ),
                              ],
                            ],
                          ),
                          const SizedBox(height: 2),
                          Text(
                            '${dayTime(r.opensAt)} – ${dayTime(r.closesAt)}',
                            style: text.bodySmall?.copyWith(
                              color: scheme.onSurfaceVariant,
                            ),
                          ),
                          Text(
                            [
                              '${r.questionCount} questions',
                              '${r.timeLimitMinutes} min',
                              r.advance == null
                                  ? 'the final'
                                  : 'top ${r.advance} go through',
                              if (r.players > 0) '${r.players} sat it',
                            ].join(' · '),
                            style: text.bodySmall?.copyWith(
                              color: scheme.onSurfaceVariant,
                            ),
                          ),
                          if (r.attemptSubmitted) ...[
                            const SizedBox(height: 10),
                            Wrap(
                              spacing: 10,
                              crossAxisAlignment: WrapCrossAlignment.center,
                              children: [
                                Chip(
                                  avatar: const Icon(
                                    PhosphorIconsFill.checkCircle,
                                    size: 16,
                                  ),
                                  label: Text(
                                    [
                                      '${r.attemptScore}/${r.attemptTotal}',
                                      if (r.attemptRank != null)
                                        '#${r.attemptRank}',
                                      minutesSeconds(r.attemptSeconds),
                                    ].join(' · '),
                                  ),
                                ),
                                TextButton(
                                  onPressed: () => _start(r),
                                  child: const Text('Review'),
                                ),
                              ],
                            ),
                          ] else if (r.attemptExamId != null || r.canStart) ...[
                            const SizedBox(height: 10),
                            FilledButton.icon(
                              onPressed: () => _start(r),
                              icon: const Icon(PhosphorIconsFill.play),
                              label: Text(
                                r.attemptExamId != null
                                    ? 'Continue'
                                    : 'Start ${r.name}',
                              ),
                            ),
                          ],
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _boardCard(TournamentDetail d) {
    final text = Theme.of(context).textTheme;
    final start = d.summary.startsAt;
    return Card(
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 2, 16, 6),
              child: Row(
                children: [
                  Expanded(
                    child: Text(
                      d.boardRound == null
                          ? 'Ranking'
                          : '${d.boardRound} ranking',
                      style: text.titleMedium,
                    ),
                  ),
                  if (d.boardAdvance != null)
                    Text(
                      'Top ${d.boardAdvance} go through',
                      style: text.bodySmall,
                    ),
                ],
              ),
            ),
            if (d.boardRound == null)
              Padding(
                padding: const EdgeInsets.all(16),
                child: Text(
                  start == null
                      ? 'The ranking appears once the first round opens.'
                      : 'The ranking appears once the first round opens on ${shortDate(start)}.',
                ),
              )
            else if (d.board.isEmpty)
              Padding(
                padding: const EdgeInsets.all(16),
                child: Text(
                  'No one has finished the ${d.boardRound!.toLowerCase()} yet.',
                ),
              )
            else
              for (final r in d.board)
                BoardTile(
                  row: r,
                  trailing: r.through
                      ? '${r.score}/${r.total} ↑'
                      : '${r.score}/${r.total}',
                ),
          ],
        ),
      ),
    );
  }
}

class _RoundNumber extends StatelessWidget {
  const _RoundNumber({required this.r});

  final TournamentRoundInfo r;

  @override
  Widget build(BuildContext context) {
    final (bg, fg) = switch (r.state) {
      'open' => (brandBlue, Colors.white),
      'closed' => (const Color(0xFFE7F8EE), _liveGreen),
      _ => (blueWash, brandBlueDark),
    };
    return Container(
      width: 34,
      height: 34,
      alignment: Alignment.center,
      decoration: BoxDecoration(color: bg, shape: BoxShape.circle),
      child: r.state == 'closed'
          ? Icon(PhosphorIconsBold.check, size: 16, color: fg)
          : Text(
              '${r.number}',
              style: TextStyle(color: fg, fontWeight: FontWeight.w900),
            ),
    );
  }
}
