import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:provider/provider.dart';

import '../core/learning_models.dart';
import '../core/models.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/motion.dart';
import '../widgets/celebration.dart';
import '../widgets/common.dart';
import '../widgets/compete_widgets.dart';
import '../widgets/game_widgets.dart';
import '../widgets/profile_avatar.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  Object? _error;
  Future<ChallengeInfo?>? _challenge;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final session = context.read<Session>();
    setState(
      () => _challenge = session.api.currentChallenge(
        session.activeProfile!.id,
        session.curriculum,
      ),
    );
    try {
      final stats = await session.refreshStats();
      if (mounted) setState(() => _error = null);
      // Trophies won while away, e.g. a weekly challenge placing.
      if (stats != null && stats.celebrations.isNotEmpty && mounted) {
        await showCelebrations(context, stats.celebrations);
      }
    } catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  Future<void> _editGoal(LearnStats stats) async {
    final goal = await showDialog<int>(
      context: context,
      builder: (context) => SimpleDialog(
        title: const Text('Daily goal'),
        children: [
          for (final (n, label) in const [
            (5, 'Casual'),
            (10, 'Regular'),
            (20, 'Serious'),
            (40, 'Intense'),
          ])
            ListTile(
              leading: Icon(
                n == stats.dailyGoal
                    ? PhosphorIconsFill.checkCircle
                    : PhosphorIconsRegular.circle,
              ),
              title: Text('$n questions a day'),
              subtitle: Text(label),
              onTap: () => Navigator.pop(context, n),
            ),
        ],
      ),
    );
    if (goal == null || !mounted) return;
    final session = context.read<Session>();
    try {
      await session.api.setDailyGoal(session.activeProfile!.id, goal);
      await session.refreshStats();
    } catch (e) {
      if (mounted) showError(context, e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final session = context.watch<Session>();
    final profile = session.activeProfile!;
    final stats = session.stats;
    final text = Theme.of(context).textTheme;
    final width = MediaQuery.sizeOf(context).width;
    final columns = width >= 1100 ? 3 : (width >= Breakpoints.medium ? 2 : 1);

    return Scaffold(
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: _load,
          child: ListView(
            padding: const EdgeInsets.fromLTRB(20, 16, 20, 32),
            children: [
              Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Habari, ${profile.name.split(' ').first} 👋',
                          style: text.headlineSmall,
                        ),
                        Text(_greeting(stats), style: text.bodyLarge),
                      ],
                    ),
                  ),
                  if (stats != null)
                    StreakChip(
                      days: stats.streak,
                      activeToday: stats.activeToday,
                    ),
                  const SizedBox(width: 8),
                  InkWell(
                    customBorder: const CircleBorder(),
                    onTap: () => context.push('/account'),
                    child: ProfileAvatar(profile: profile, radius: 22),
                  ),
                ],
              ),
              const SizedBox(height: 20),
              if (stats == null && _error != null)
                ErrorView(message: '$_error', onRetry: _load)
              else if (stats == null)
                const Padding(
                  padding: EdgeInsets.all(48),
                  child: Center(child: CircularProgressIndicator()),
                )
              else ...[
                if (session.user?.renewal.needsAttention ?? false)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 16),
                    child: FadeSlideIn(
                      child: RenewalBanner(renewal: session.user!.renewal),
                    ),
                  ),
                FadeSlideIn(
                  child: PressScale(child: _ContinueCard(stats: stats)),
                ),
                const SizedBox(height: 16),
                FadeSlideIn(
                  index: 1,
                  child: GridView.count(
                    crossAxisCount: columns,
                    shrinkWrap: true,
                    physics: const NeverScrollableScrollPhysics(),
                    mainAxisSpacing: 16,
                    crossAxisSpacing: 16,
                    childAspectRatio: columns == 1 ? 2.4 : 1.6,
                    children: [
                      _GoalCard(stats: stats, onEdit: () => _editGoal(stats)),
                      _StreakCard(stats: stats),
                      _LevelCard(stats: stats),
                    ],
                  ),
                ),
                const SizedBox(height: 16),
                if (width >= Breakpoints.expanded)
                  FadeSlideIn(
                    index: 2,
                    child: IntrinsicHeight(
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          Expanded(flex: 3, child: _WeekCard(stats: stats)),
                          const SizedBox(width: 16),
                          Expanded(
                            flex: 2,
                            child: _HomeChallenge(
                              future: _challenge,
                              onChanged: _load,
                            ),
                          ),
                        ],
                      ),
                    ),
                  )
                else ...[
                  FadeSlideIn(index: 2, child: _WeekCard(stats: stats)),
                  const SizedBox(height: 16),
                  FadeSlideIn(
                    index: 3,
                    child: _HomeChallenge(future: _challenge, onChanged: _load),
                  ),
                ],
                const SizedBox(height: 20),
                FadeSlideIn(
                  index: 4,
                  child: _TrophyStrip(trophies: stats.recentTrophies),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }

  static String _greeting(LearnStats? s) {
    if (s == null) return 'Ready to learn?';
    if (s.answeredToday >= s.dailyGoal) {
      return 'Daily goal smashed. Keep the fire going!';
    }
    if (!s.activeToday && s.streak > 0) {
      return "Keep your ${s.streak}-day streak alive today.";
    }
    if (s.answeredToday > 0) {
      return '${s.dailyGoal - s.answeredToday} more to reach today\'s goal.';
    }
    return 'Ready for today\'s practice?';
  }
}

class _ContinueCard extends StatelessWidget {
  const _ContinueCard({required this.stats});

  final LearnStats stats;

  @override
  Widget build(BuildContext context) {
    final c = stats.continueWith;
    final scheme = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    return Card(
      color: deepBlue,
      child: Ink(
        decoration: const BoxDecoration(gradient: deepGradient),
        child: InkWell(
          onTap: () => c == null
              ? context.go('/learn')
              : context.push('/learn/topic/${c.topicId}/practice/${c.stepId}'),
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        c == null ? 'START LEARNING' : 'CONTINUE',
                        style: text.labelMedium?.copyWith(
                          color: Colors.white70,
                          letterSpacing: 1.2,
                        ),
                      ),
                      const SizedBox(height: 6),
                      Text(
                        c?.topic ?? 'Pick a topic and climb its levels',
                        style: text.titleLarge?.copyWith(color: Colors.white),
                      ),
                      if (c != null)
                        Text(
                          'Level ${c.stepOrder}: ${c.step}',
                          style: text.bodyLarge?.copyWith(
                            color: Colors.white70,
                          ),
                        ),
                    ],
                  ),
                ),
                CircleAvatar(
                  radius: 28,
                  backgroundColor: brandOrange,
                  child: Icon(
                    PhosphorIconsFill.play,
                    color: scheme.onSecondary,
                    size: 26,
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _GoalCard extends StatelessWidget {
  const _GoalCard({required this.stats, required this.onEdit});

  final LearnStats stats;
  final VoidCallback onEdit;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final done = stats.answeredToday >= stats.dailyGoal;
    return Card(
      child: InkWell(
        onTap: onEdit,
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Row(
            children: [
              ProgressRing(
                value: stats.goalFill,
                size: 84,
                color: done ? successGreen : null,
                child: done
                    ? const Icon(
                        PhosphorIconsFill.checkCircle,
                        color: successGreen,
                        size: 34,
                      )
                    : Text(
                        '${stats.answeredToday}/${stats.dailyGoal}',
                        style: text.titleMedium,
                      ),
              ),
              const SizedBox(width: 16),
              Expanded(
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('Daily goal', style: text.titleMedium),
                    Text(
                      done
                          ? 'Done for today!'
                          : '${stats.dailyGoal} questions a day',
                      style: text.bodyMedium,
                    ),
                    Text('Tap to change', style: text.bodySmall),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _StreakCard extends StatelessWidget {
  const _StreakCard({required this.stats});

  final LearnStats stats;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Row(
          children: [
            IconTile(
              icon: PhosphorIconsFill.flame,
              color: stats.activeToday
                  ? brandOrange
                  : Theme.of(context).colorScheme.outline,
              size: 72,
            ),
            const SizedBox(width: 16),
            Expanded(
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('${stats.streak}-day streak', style: text.titleMedium),
                  Text(
                    'Best: ${stats.longestStreak} days',
                    style: text.bodyMedium,
                  ),
                  Row(
                    children: [
                      const Icon(
                        PhosphorIconsFill.snowflake,
                        size: 16,
                        color: Color(0xFF4AA8FF),
                      ),
                      const SizedBox(width: 4),
                      Text(
                        '${stats.streakFreezes} streak freeze${stats.streakFreezes == 1 ? '' : 's'}',
                        style: text.bodySmall,
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _LevelCard extends StatelessWidget {
  const _LevelCard({required this.stats});

  final LearnStats stats;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const IconTile(
                  icon: PhosphorIconsFill.crown,
                  color: Color(0xFFD99A00),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Text('Level ${stats.level}', style: text.titleLarge),
                ),
                XpChip(xp: stats.xp),
              ],
            ),
            const SizedBox(height: 14),
            FatProgressBar(value: stats.levelFill, color: xpGold),
            const SizedBox(height: 6),
            Text(
              '${stats.nextLevelXp - stats.xp} XP to level ${stats.level + 1}',
              style: text.bodySmall,
            ),
          ],
        ),
      ),
    );
  }
}

class _WeekCard extends StatelessWidget {
  const _WeekCard({required this.stats});

  final LearnStats stats;

  static const _days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    final top = stats.week.fold<int>(
      stats.dailyGoal,
      (m, d) => d.$2 > m ? d.$2 : m,
    );
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('This week', style: text.titleMedium),
            const SizedBox(height: 16),
            SizedBox(
              height: 120,
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  for (final (day, n) in stats.week)
                    Expanded(
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.end,
                        children: [
                          Text(n == 0 ? '' : '$n', style: text.labelSmall),
                          const SizedBox(height: 4),
                          AnimatedContainer(
                            duration: const Duration(milliseconds: 500),
                            height: 4 + 76 * (n / top),
                            margin: const EdgeInsets.symmetric(horizontal: 6),
                            decoration: BoxDecoration(
                              color: n >= stats.dailyGoal
                                  ? successGreen
                                  : (n > 0
                                        ? scheme.primary
                                        : scheme.surfaceContainerHighest),
                              borderRadius: BorderRadius.circular(8),
                            ),
                          ),
                          const SizedBox(height: 6),
                          Text(_days[day.weekday - 1], style: text.labelSmall),
                        ],
                      ),
                    ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _HomeChallenge extends StatelessWidget {
  const _HomeChallenge({required this.future, required this.onChanged});

  final Future<ChallengeInfo?>? future;
  final Future<void> Function() onChanged;

  @override
  Widget build(BuildContext context) => FutureBuilder<ChallengeInfo?>(
    future: future,
    builder: (context, snap) {
      final c = snap.data;
      if (c == null) {
        return Card(
          child: ListTile(
            leading: const IconTile(
              icon: PhosphorIconsFill.ranking,
              color: brandBlue,
            ),
            title: const Text('Compete'),
            subtitle: const Text('Weekly challenges and leaderboards'),
            trailing: const Icon(PhosphorIconsBold.caretRight),
            onTap: () => context.go('/compete'),
          ),
        );
      }
      return ChallengeCard(challenge: c, compact: true, onChanged: onChanged);
    },
  );
}

class _TrophyStrip extends StatelessWidget {
  const _TrophyStrip({required this.trophies});

  final List<Trophy> trophies;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            Expanded(child: Text('Trophies', style: text.titleMedium)),
            TextButton(
              onPressed: () => context.push('/trophies'),
              child: const Text('See all'),
            ),
          ],
        ),
        const SizedBox(height: 6),
        if (trophies.isEmpty)
          Card(
            child: ListTile(
              leading: const IconTile(
                icon: PhosphorIconsFill.trophy,
                color: xpGold,
              ),
              title: const Text('Win your first trophy'),
              subtitle: const Text(
                'Answer a question, keep a streak or finish an exam to start your collection.',
              ),
              trailing: const Icon(PhosphorIconsBold.caretRight),
              onTap: () => context.push('/trophies'),
            ),
          )
        else
          Wrap(
            spacing: 12,
            runSpacing: 12,
            children: [
              for (final t in trophies)
                SizedBox(
                  width: 240,
                  child: Card(
                    margin: EdgeInsets.zero,
                    child: ListTile(
                      contentPadding: const EdgeInsets.symmetric(
                        horizontal: 12,
                        vertical: 6,
                      ),
                      leading: TrophyBadge(trophy: t, size: 44),
                      title: Text(
                        t.name,
                        style: text.titleSmall?.copyWith(
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                      subtitle: Text(
                        '${t.tier[0].toUpperCase()}${t.tier.substring(1)}',
                      ),
                      onTap: () => context.push('/trophies'),
                    ),
                  ),
                ),
            ],
          ),
      ],
    );
  }
}

/// "Your plan ends in 2 days" / "Your plan has ended", with a Renew button.
class RenewalBanner extends StatelessWidget {
  const RenewalBanner({super.key, required this.renewal});

  final Renewal renewal;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final days = renewal.daysLeft ?? 0;
    final plan = renewal.plan.isEmpty
        ? 'Your plan'
        : 'Your ${renewal.plan} plan';
    final (title, detail) = renewal.expired
        ? (
            '$plan has ended',
            'Your streaks, levels and trophies are saved. Renew to keep going.',
          )
        : days == 0
        ? ('$plan ends today', 'Renew now so tomorrow\'s practice carries on.')
        : (
            '$plan ends in $days day${days == 1 ? '' : 's'}',
            'Renewing early adds the new days after the ones you have.',
          );
    return Container(
      padding: const EdgeInsets.fromLTRB(16, 14, 12, 14),
      decoration: BoxDecoration(
        color: renewal.expired ? blueWash : const Color(0xFFF4F8FF),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(
          color: renewal.expired
              ? const Color(0xFF93C5FD)
              : const Color(0xFFC7DCFF),
        ),
      ),
      child: Row(
        children: [
          Icon(
            renewal.expired
                ? PhosphorIconsFill.hourglassSimpleLow
                : PhosphorIconsFill.hourglassSimpleMedium,
            color: renewal.expired ? brandBlueDark : brandBlue,
            size: 28,
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: text.titleSmall?.copyWith(fontWeight: FontWeight.w800),
                ),
                const SizedBox(height: 2),
                Text(detail, style: text.bodySmall),
              ],
            ),
          ),
          const SizedBox(width: 8),
          renewal.expired
              ? FilledButton(
                  onPressed: () => context.push('/plans'),
                  child: const Text('Renew'),
                )
              : OutlinedButton(
                  onPressed: () => context.push('/plans'),
                  child: const Text('Renew'),
                ),
        ],
      ),
    );
  }
}
