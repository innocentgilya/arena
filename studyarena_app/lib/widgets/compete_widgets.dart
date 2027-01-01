import 'dart:async';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:provider/provider.dart';

import '../core/learning_models.dart';
import '../core/session.dart';
import '../core/theme.dart';
import 'celebration.dart';
import 'common.dart';
import 'net_picture.dart';

String minutesSeconds(int? seconds) => seconds == null
    ? ''
    : '${seconds ~/ 60}:${(seconds % 60).toString().padLeft(2, '0')}';

String closesIn(DateTime end) {
  final left = end.difference(DateTime.now());
  if (left.isNegative) return 'Closed';
  if (left.inDays > 0) return 'Closes in ${left.inDays}d ${left.inHours % 24}h';
  if (left.inHours > 0) {
    return 'Closes in ${left.inHours}h ${left.inMinutes % 60}m';
  }
  return 'Closes in ${left.inMinutes}m';
}

/// Starts (or resumes) the learner's one attempt and opens it.
Future<void> openChallenge(BuildContext context, ChallengeInfo c) async {
  final session = context.read<Session>();
  if (c.attemptExamId != null) {
    await context.push('/exams/${c.attemptExamId}');
    return;
  }
  final ok = await showDialog<bool>(
    context: context,
    builder: (context) => AlertDialog(
      title: Text(c.title),
      content: Text(
        '${c.questionCount} questions in ${c.timeLimitMinutes} minutes. '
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
  if (ok != true || !context.mounted) return;
  try {
    final exam = await session.api.startChallenge(
      session.activeProfile!.id,
      c.id,
    );
    if (context.mounted) await context.push('/exams/${exam.id}');
  } catch (e) {
    if (context.mounted) showError(context, e);
  }
}

/// The deep-blue weekly challenge card, used on Home and Compete.
class ChallengeCard extends StatefulWidget {
  const ChallengeCard({
    super.key,
    required this.challenge,
    this.onChanged,
    this.compact = false,
  });

  final ChallengeInfo challenge;
  final VoidCallback? onChanged;
  final bool compact;

  @override
  State<ChallengeCard> createState() => _ChallengeCardState();
}

class _ChallengeCardState extends State<ChallengeCard> {
  Timer? _tick;

  @override
  void initState() {
    super.initState();
    _tick = Timer.periodic(const Duration(seconds: 30), (_) => setState(() {}));
  }

  @override
  void dispose() {
    _tick?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final c = widget.challenge;
    final text = Theme.of(context).textTheme;
    final done = c.attemptSubmitted;
    return Card(
      clipBehavior: Clip.antiAlias,
      color: deepBlue,
      child: Ink(
        decoration: const BoxDecoration(gradient: deepGradient),
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    width: 44,
                    height: 44,
                    decoration: BoxDecoration(
                      color: glass,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: glassLine),
                    ),
                    child: Icon(
                      c.isMonthly
                          ? PhosphorIconsFill.calendarStar
                          : PhosphorIconsFill.lightning,
                      color: const Color(0xFFFFD45C),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          '${c.isMonthly ? 'MONTHLY EXAM' : 'WEEKLY CHALLENGE'}'
                          '${widget.compact ? '' : ' · ${c.curriculum}'}',
                          style: text.labelSmall?.copyWith(
                            color: brandLime,
                            letterSpacing: 1.4,
                          ),
                        ),
                        Text(
                          c.title,
                          style: text.titleMedium?.copyWith(
                            color: Colors.white,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              if (c.open) ...[
                const SizedBox(height: 12),
                Row(
                  children: [
                    const Icon(
                      PhosphorIconsFill.clock,
                      size: 16,
                      color: Color(0xFFFFD45C),
                    ),
                    const SizedBox(width: 6),
                    Text(
                      closesIn(c.closesAt),
                      style: text.labelLarge?.copyWith(
                        color: const Color(0xFFFFD45C),
                      ),
                    ),
                  ],
                ),
              ],
              const SizedBox(height: 14),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  GlassFact(
                    PhosphorIconsBold.listNumbers,
                    '${c.questionCount} questions',
                  ),
                  GlassFact(
                    PhosphorIconsBold.timer,
                    '${c.timeLimitMinutes} min',
                  ),
                  if (!widget.compact) ...[
                    const GlassFact(PhosphorIconsBold.target, 'One attempt'),
                    GlassFact(PhosphorIconsBold.lightning, '+${c.bonusXp} XP'),
                  ],
                  GlassFact(
                    PhosphorIconsBold.usersThree,
                    '${c.players} player${c.players == 1 ? '' : 's'}',
                  ),
                ],
              ),
              const SizedBox(height: 18),
              if (done)
                Wrap(
                  spacing: 10,
                  runSpacing: 10,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    _GlassStat('${c.attemptScore}/${c.attemptTotal}', 'Score'),
                    _GlassStat('#${c.myRank ?? '-'}', 'Rank'),
                    if (!widget.compact)
                      _GlassStat(minutesSeconds(c.attemptSeconds), 'Time'),
                    OutlinedButton(
                      style: OutlinedButton.styleFrom(
                        foregroundColor: Colors.white,
                        side: const BorderSide(color: glassLine),
                      ),
                      onPressed: () async {
                        await context.push('/exams/${c.attemptExamId}');
                        widget.onChanged?.call();
                      },
                      child: const Text('Review'),
                    ),
                  ],
                )
              else if (c.open || c.attemptExamId != null)
                Wrap(
                  spacing: 10,
                  runSpacing: 10,
                  children: [
                    FilledButton.icon(
                      style: FilledButton.styleFrom(
                        backgroundColor: Colors.white,
                        foregroundColor: brandBlueDark,
                      ),
                      onPressed: () async {
                        await openChallenge(context, c);
                        widget.onChanged?.call();
                      },
                      icon: const Icon(PhosphorIconsFill.play),
                      label: Text(
                        c.attemptExamId != null
                            ? 'Continue'
                            : widget.compact
                            ? 'Start'
                            : c.isMonthly
                            ? 'Start the exam'
                            : 'Start the challenge',
                      ),
                    ),
                    if (widget.compact)
                      OutlinedButton.icon(
                        style: OutlinedButton.styleFrom(
                          foregroundColor: Colors.white,
                          side: const BorderSide(color: glassLine),
                        ),
                        onPressed: () => context.go('/compete'),
                        icon: const Icon(PhosphorIconsBold.ranking),
                        label: const Text('Leaderboard'),
                      ),
                  ],
                )
              else
                Text(
                  c.isMonthly
                      ? 'This exam has closed. The next one opens on the 1st.'
                      : 'This challenge has closed. A new one opens on Monday.',
                  style: text.bodyMedium?.copyWith(color: Colors.white70),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

/// A small glass pill with an icon, for facts on deep-blue cards.
class GlassFact extends StatelessWidget {
  const GlassFact(this.icon, this.label, {super.key});

  final IconData icon;
  final String label;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 5),
    decoration: BoxDecoration(
      color: Colors.white.withValues(alpha: .07),
      borderRadius: BorderRadius.circular(99),
      border: Border.all(color: Colors.white.withValues(alpha: .1)),
    ),
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, size: 15, color: brandLime),
        const SizedBox(width: 6),
        Text(
          label,
          style: Theme.of(context).textTheme.labelMedium?.copyWith(
            color: Colors.white.withValues(alpha: .85),
          ),
        ),
      ],
    ),
  );
}

class _GlassStat extends StatelessWidget {
  const _GlassStat(this.value, this.label);

  final String value;
  final String label;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
      decoration: BoxDecoration(
        color: glass,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: glassLine),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            value,
            style: text.titleMedium?.copyWith(
              color: Colors.white,
              fontWeight: FontWeight.w900,
            ),
          ),
          Text(label, style: text.labelSmall?.copyWith(color: Colors.white60)),
        ],
      ),
    );
  }
}

/// One row on a leaderboard, with medals for the top three.
class BoardTile extends StatelessWidget {
  const BoardTile({super.key, required this.row, required this.trailing});

  final BoardRow row;
  final String trailing;

  static const _medals = [
    Color(0xFFE0A100),
    Color(0xFF8A97B1),
    Color(0xFFC2773A),
  ];

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final scheme = Theme.of(context).colorScheme;
    return Container(
      decoration: BoxDecoration(
        color: row.isMe ? blueWash : null,
        borderRadius: BorderRadius.circular(12),
      ),
      child: ListTile(
        leading: SizedBox(
          width: 76,
          child: Row(
            children: [
              SizedBox(
                width: 30,
                child: row.rank <= 3
                    ? Icon(
                        PhosphorIconsFill.medal,
                        color: _medals[row.rank - 1],
                        size: 24,
                      )
                    : Text(
                        '${row.rank}',
                        textAlign: TextAlign.center,
                        style: text.titleSmall?.copyWith(
                          color: scheme.onSurfaceVariant,
                        ),
                      ),
              ),
              const SizedBox(width: 8),
              CircleAvatar(
                radius: 18,
                backgroundColor: scheme.primaryContainer,
                foregroundImage: row.picture == null
                    ? null
                    : netPicture(row.picture!),
                child: Text(
                  row.name.isEmpty ? '?' : row.name[0].toUpperCase(),
                  style: TextStyle(
                    color: scheme.onPrimaryContainer,
                    fontWeight: FontWeight.w800,
                  ),
                ),
              ),
            ],
          ),
        ),
        title: Text(
          row.isMe ? '${row.name} (you)' : row.name,
          style: text.titleSmall?.copyWith(fontWeight: FontWeight.w800),
        ),
        subtitle: Text(
          [row.school, row.grade].where((s) => s.isNotEmpty).join(' · '),
        ),
        trailing: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (row.streak > 0) ...[
              const Icon(PhosphorIconsFill.flame, color: brandOrange, size: 16),
              Text(
                '${row.streak}',
                style: text.labelLarge?.copyWith(color: brandOrange),
              ),
              const SizedBox(width: 12),
            ],
            if (row.seconds != null) ...[
              Text(minutesSeconds(row.seconds), style: text.bodySmall),
              const SizedBox(width: 12),
            ],
            Text(
              trailing,
              style: text.titleSmall?.copyWith(
                fontWeight: FontWeight.w900,
                color: deepBlue,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// A medal-style trophy badge.
class TrophyBadge extends StatelessWidget {
  const TrophyBadge({super.key, required this.trophy, this.size = 72});

  final Trophy trophy;
  final double size;

  @override
  Widget build(BuildContext context) {
    final colour = Color(trophy.color);
    final diamond = trophy.tier == 'diamond';
    return Stack(
      clipBehavior: Clip.none,
      children: [
        Container(
          width: size,
          height: size,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            color: trophy.earned
                ? (diamond ? null : colour)
                : const Color(0xFFEEF2F8),
            gradient: trophy.earned && diamond
                ? const LinearGradient(
                    colors: [
                      Color(0xFF60A5FA),
                      Color(0xFF6366F1),
                      Color(0xFF22D3EE),
                    ],
                  )
                : null,
            border: Border.all(
              color: trophy.earned
                  ? colour.withValues(alpha: 0.25)
                  : const Color(0xFFF5F7FB),
              width: size / 14,
            ),
            boxShadow: trophy.earned
                ? [
                    BoxShadow(
                      color: colour.withValues(alpha: 0.35),
                      blurRadius: 18,
                      offset: const Offset(0, 8),
                    ),
                  ]
                : null,
          ),
          child: Icon(
            celebrationIcon(trophy.icon),
            color: trophy.earned ? Colors.white : const Color(0xFFB4BFD3),
            size: size * 0.45,
          ),
        ),
        if (!trophy.earned)
          Positioned(
            right: -2,
            bottom: -2,
            child: Container(
              width: size * 0.34,
              height: size * 0.34,
              decoration: const BoxDecoration(
                color: Colors.white,
                shape: BoxShape.circle,
                boxShadow: [BoxShadow(color: Color(0x22000000), blurRadius: 6)],
              ),
              child: Icon(
                PhosphorIconsFill.lockSimple,
                size: size * 0.18,
                color: const Color(0xFF64748B),
              ),
            ),
          ),
      ],
    );
  }
}
