import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:go_router/go_router.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:provider/provider.dart';

import '../core/learning_models.dart';
import '../core/models.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/brand.dart';
import '../widgets/celebration.dart';
import '../widgets/common.dart';
import '../widgets/game_widgets.dart';
import '../widgets/motion.dart';
import '../widgets/profile_avatar.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  Object? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final session = context.read<Session>();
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

  Future<void> _start(NextLevel n) async {
    final session = context.read<Session>();
    if (n.choose) {
      final ok = await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: Text('Make ${n.topic} your free topic?'),
          content: const Text(
            'The Free plan opens every level of one topic. Once you start its '
            'second level, you can no longer change it.',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Not yet'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Yes, open it'),
            ),
          ],
        ),
      );
      if (ok != true || !mounted) return;
      try {
        await session.api.chooseFreeTopic(session.activeProfile!.id, n.topicId);
      } catch (e) {
        if (mounted) showError(context, e);
        return;
      }
      if (!mounted) return;
    }
    await context.push('/learn/topic/${n.topicId}/practice/${n.stepId}');
    if (mounted) _load();
  }

  @override
  Widget build(BuildContext context) {
    final session = context.watch<Session>();
    final profile = session.activeProfile!;
    final stats = (session.stats?.hasHome ?? false) ? session.stats : null;
    final wide = MediaQuery.sizeOf(context).width >= Breakpoints.expanded;
    final exam = stats?.nextExam;

    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.light,
      child: Scaffold(
        body: RefreshIndicator(
          onRefresh: _load,
          child: ListView(
            padding: EdgeInsets.zero,
            physics: const AlwaysScrollableScrollPhysics(),
            children: [
              _Hero(profile: profile, stats: stats, onStart: _start),
              CenteredBody(
                maxWidth: 1100,
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(20, 20, 20, 32),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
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
                            child: RenewalBanner(
                              renewal: session.user!.renewal,
                            ),
                          ),
                        if (wide && exam != null)
                          IntrinsicHeight(
                            child: Row(
                              crossAxisAlignment: CrossAxisAlignment.stretch,
                              children: [
                                Expanded(
                                  child: _GoalCard(
                                    stats: stats,
                                    onEdit: () => _editGoal(stats),
                                  ),
                                ),
                                const SizedBox(width: 16),
                                Expanded(child: _ExamCard(exam: exam)),
                              ],
                            ),
                          )
                        else ...[
                          FadeSlideIn(
                            child: _GoalCard(
                              stats: stats,
                              onEdit: () => _editGoal(stats),
                            ),
                          ),
                          if (exam != null) ...[
                            const SizedBox(height: 16),
                            FadeSlideIn(index: 1, child: _ExamCard(exam: exam)),
                          ],
                        ],
                      ],
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Navy, across the whole top: who you are, how far the next level is, one big button.
class _Hero extends StatelessWidget {
  const _Hero({
    required this.profile,
    required this.stats,
    required this.onStart,
  });

  final Profile profile;
  final LearnStats? stats;
  final ValueChanged<NextLevel> onStart;

  static String get _greeting {
    final h = DateTime.now().hour;
    return h < 12
        ? 'Good morning'
        : h < 17
        ? 'Good afternoon'
        : 'Good evening';
  }

  @override
  Widget build(BuildContext context) {
    final width = MediaQuery.sizeOf(context).width;
    final phone = width < Breakpoints.medium;
    final s = stats;
    final n = s?.next;
    final day = s == null ? '' : 'Day ${s.streak < 1 ? 1 : s.streak}. ';
    return Container(
      color: brandNavy,
      child: Stack(
        children: [
          Positioned.fill(
            left: phone ? 0 : width * .45,
            child: ShaderMask(
              // the photo fades into the navy
              blendMode: BlendMode.dstIn,
              shaderCallback: (r) => LinearGradient(
                begin: phone ? Alignment.topRight : Alignment.centerRight,
                end: phone ? Alignment.bottomLeft : Alignment.centerLeft,
                colors: [
                  Colors.white.withValues(alpha: phone ? .3 : .75),
                  Colors.transparent,
                ],
                stops: [phone ? 0 : .3, phone ? .6 : 1],
              ).createShader(r),
              child: Image.asset(
                'assets/images/desk.jpg',
                fit: BoxFit.cover,
                excludeFromSemantics: true,
              ),
            ),
          ),
          SafeArea(
            bottom: false,
            child: CenteredBody(
              maxWidth: 1100,
              child: Padding(
                padding: EdgeInsets.fromLTRB(20, 12, 20, phone ? 28 : 40),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        // tablets have the fan in the side bar
                        if (phone) const Logo(size: 24),
                        const Spacer(),
                        if (s != null)
                          StreakChip(
                            days: s.streak,
                            activeToday: s.activeToday,
                          ),
                        const SizedBox(width: 10),
                        Semantics(
                          button: true,
                          label: 'Your account',
                          child: InkWell(
                            customBorder: const CircleBorder(),
                            onTap: () => context.push('/account'),
                            child: ProfileAvatar(profile: profile, radius: 22),
                          ),
                        ),
                      ],
                    ),
                    SizedBox(height: phone ? 28 : 36),
                    Text(
                      '$_greeting, ${profile.name.trim().split(' ').first}'
                          .toUpperCase(),
                      style: displayStyle(
                        phone ? 18 : 20,
                        color: brandLime,
                      ).copyWith(letterSpacing: 1.6),
                    ),
                    const SizedBox(height: 8),
                    ConstrainedBox(
                      constraints: BoxConstraints(
                        maxWidth: phone ? 420 : 560,
                        minHeight: 120,
                      ),
                      child: s == null
                          ? null
                          : FadeSlideIn(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: _next(context, s, n, day, phone),
                              ),
                            ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  List<Widget> _next(
    BuildContext context,
    LearnStats s,
    NextLevel? n,
    String day,
    bool phone,
  ) {
    final size = phone ? 44.0 : 60.0;
    if (n == null) {
      return [
        Headline('$day{Well} [done]', size: size, color: Colors.white),
        _lead(
          s.paid
              ? 'You have finished every level that is ready. Practise any of them again while we write more.'
              : 'You have finished everything ready on the Free plan. A paid plan opens every level.',
        ),
        _button(
          phone,
          s.paid ? 'See the topics' : 'See plans',
          () => s.paid ? context.go('/learn') : context.push('/plans'),
        ),
      ];
    }
    final target =
        'Get ${n.target}% right to '
        '${n.last ? 'master the topic' : 'unlock the next level'}.';
    return [
      Headline(
        n.count.isEmpty
            ? '$day{Keep going} to [${n.goal}]'
            : '$day{${n.count} question${n.left == 1 ? '' : 's'}} from [${n.goal}]',
        size: size,
        color: Colors.white,
      ),
      if (s.revising.isNotEmpty)
        _lead(
          'Topics for ${profile.grade} are being written, so here is ${s.revising} to revise.',
        ),
      _lead(
        n.choose
            ? 'You passed level ${n.number - 1} of ${n.topic}. The Free plan has one topic with every level, and it can be this one.'
            : n.answered > 0
            ? '${n.topic}: ${n.step}. ${n.answered} of ${n.required} answered, ${n.accuracy}% right. $target'
            : 'Next up in ${n.topic}: ${n.step}. $target',
      ),
      if (!n.choose) ...[
        const SizedBox(height: 16),
        ExcludeSemantics(
          child: Row(
            children: [
              for (var i = 0; i < n.required; i++)
                Expanded(
                  child: Container(
                    height: 8,
                    margin: EdgeInsets.only(right: i == n.required - 1 ? 0 : 4),
                    decoration: BoxDecoration(
                      color: i < n.answered
                          ? brandLime
                          : const Color(0xFF3A4B8C),
                      borderRadius: BorderRadius.circular(2),
                    ),
                  ),
                ),
            ],
          ),
        ),
      ],
      _button(
        phone,
        '${n.choose
            ? 'Open'
            : n.answered > 0
            ? 'Continue'
            : 'Start'} level ${n.number}',
        () => onStart(n),
      ),
    ];
  }

  Widget _lead(String text) => Padding(
    padding: const EdgeInsets.only(top: 12),
    child: Text(
      text,
      style: const TextStyle(color: onNavy, fontSize: 16, height: 1.4),
    ),
  );

  Widget _button(bool phone, String label, VoidCallback onPressed) => Padding(
    padding: const EdgeInsets.only(top: 22),
    child: SizedBox(
      width: phone ? double.infinity : null,
      height: 56,
      child: FilledButton.icon(
        style: const ButtonStyle(
          padding: WidgetStatePropertyAll(EdgeInsets.symmetric(horizontal: 32)),
        ),
        onPressed: onPressed,
        icon: const Icon(PhosphorIconsFill.play, size: 18),
        label: Text(label),
      ),
    ),
  );
}

/// Today's questions, the last seven days, and the goal itself.
class _GoalCard extends StatelessWidget {
  const _GoalCard({required this.stats, required this.onEdit});

  final LearnStats stats;
  final VoidCallback onEdit;

  static const _days = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];

  @override
  Widget build(BuildContext context) {
    final left = (stats.dailyGoal - stats.answeredToday).clamp(0, 999);
    final done = left == 0;
    final s = stats.streak == 1 ? '' : 's';
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              done
                  ? "TODAY'S GOAL IS DONE"
                  : "TODAY'S GOAL: $left MORE QUESTION${left == 1 ? '' : 'S'}",
              semanticsLabel: done
                  ? "Today's goal is done"
                  : "Today's goal: $left more question${left == 1 ? '' : 's'}",
              style: displayStyle(26, color: brandNavy),
            ),
            const SizedBox(height: 4),
            Text(
              stats.streak == 0
                  ? 'Start your streak today'
                  : stats.activeToday
                  ? '${stats.streak} day$s in a row'
                  : 'Answer 1 to keep your ${stats.streak}-day streak',
              style: const TextStyle(color: muted, fontSize: 15),
            ),
            const SizedBox(height: 14),
            Semantics(
              label:
                  '${stats.answeredToday} of ${stats.dailyGoal} questions answered today',
              child: FatProgressBar(value: stats.goalFill),
            ),
            const SizedBox(height: 18),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                for (final (i, (date, n)) in stats.week.indexed)
                  _Day(
                    label: _days[date.weekday - 1],
                    answered: n,
                    met: n >= stats.dailyGoal,
                    today: i == stats.week.length - 1,
                  ),
              ],
            ),
            const SizedBox(height: 8),
            TextButton(
              style: TextButton.styleFrom(padding: EdgeInsets.zero),
              onPressed: onEdit,
              child: const Text('Change daily goal'),
            ),
          ],
        ),
      ),
    );
  }
}

class _Day extends StatelessWidget {
  const _Day({
    required this.label,
    required this.answered,
    required this.met,
    required this.today,
  });

  final String label;
  final int answered;
  final bool met;
  final bool today;

  @override
  Widget build(BuildContext context) => Semantics(
    label: '$answered answered${met ? ', goal met' : ''}',
    excludeSemantics: true,
    child: Column(
      children: [
        Container(
          width: 34,
          height: 34,
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: met ? brandLime : blueWash,
            borderRadius: BorderRadius.circular(8),
            border: today ? Border.all(color: brandBlue, width: 2) : null,
          ),
          child: met
              ? const Icon(PhosphorIconsBold.check, size: 16, color: brandNavy)
              : answered > 0
              ? Text(
                  '$answered',
                  style: const TextStyle(fontWeight: FontWeight.w800),
                )
              : null,
        ),
        const SizedBox(height: 4),
        Text(
          label,
          style: TextStyle(
            color: today ? brandBlue : muted,
            fontWeight: FontWeight.w800,
            fontSize: 13,
          ),
        ),
      ],
    ),
  );
}

/// The next monthly exam, on navy with its date.
class _ExamCard extends StatelessWidget {
  const _ExamCard({required this.exam});

  final NextExam exam;

  static const _months = [
    'JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', //
    'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC',
  ];

  @override
  Widget build(BuildContext context) {
    final started = exam.examId != null;
    return Card(
      color: brandNavy,
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  width: 64,
                  padding: const EdgeInsets.symmetric(vertical: 8),
                  decoration: BoxDecoration(
                    color: brandLime,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Column(
                    children: [
                      Text(
                        '${exam.date.day}',
                        style: displayStyle(34, color: brandNavy, height: 1),
                      ),
                      Text(
                        _months[exam.date.month - 1],
                        style: displayStyle(17, color: brandNavy),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 16),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        '${exam.open ? 'Monthly exam' : 'Exam coming'}, ${exam.when}',
                        style: const TextStyle(
                          color: onNavy,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        exam.title.toUpperCase(),
                        semanticsLabel: exam.title,
                        style: displayStyle(26, color: Colors.white),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        '${exam.questions} questions, ${exam.minutes} minutes, one attempt.'
                        '${started ? ' You have started, and the timer is running.' : ''}',
                        style: const TextStyle(color: onNavy),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),
            if (exam.open)
              FilledButton(
                onPressed: () => started
                    ? context.push('/exams/${exam.examId}')
                    : context.go('/compete'),
                child: Text(started ? 'Carry on' : 'See the paper'),
              )
            else
              OutlinedButton(
                style: OutlinedButton.styleFrom(
                  foregroundColor: Colors.white,
                  side: const BorderSide(color: Color(0xFF8B9AC2)),
                ),
                onPressed: () => context.go('/learn'),
                child: const Text('Practise for it'),
              ),
          ],
        ),
      ),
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
            'You are on the Free plan now, and your progress is saved. Renew to open every level.',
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
        color: renewal.expired ? blueWash : Colors.white,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: renewal.expired ? brandBlue : lineBlue),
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
