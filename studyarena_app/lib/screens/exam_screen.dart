import 'dart:async';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:provider/provider.dart';

import '../core/learning_models.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/celebration.dart';
import '../widgets/common.dart';
import '../widgets/game_widgets.dart';
import '../widgets/math_text.dart';
import '../widgets/question_view.dart';

/// Take an exam (navigator, timer, autosave), then review the results.
class ExamScreen extends StatefulWidget {
  const ExamScreen({super.key, required this.examId});

  final int examId;

  @override
  State<ExamScreen> createState() => _ExamScreenState();
}

class _ExamScreenState extends State<ExamScreen> {
  ExamDetail? _exam;
  Object? _error;
  int _index = 0;
  Timer? _ticker;
  Duration _left = Duration.zero;
  bool _submitting = false;
  final _numeric = TextEditingController();

  int get _profileId => context.read<Session>().activeProfile!.id;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _ticker?.cancel();
    _numeric.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final exam = await context.read<Session>().api.exam(
        _profileId,
        widget.examId,
      );
      setState(() {
        _exam = exam;
        _error = null;
      });
      _syncNumeric();
      if (!exam.submitted && exam.deadline != null) {
        _tick();
        _ticker = Timer.periodic(const Duration(seconds: 1), (_) => _tick());
      }
    } catch (e) {
      setState(() => _error = e);
    }
  }

  void _tick() {
    final left = _exam!.deadline!.difference(DateTime.now());
    if (left <= Duration.zero) {
      _ticker?.cancel();
      _submit(auto: true);
      return;
    }
    setState(() => _left = left);
  }

  void _syncNumeric() {
    final item = _exam!.items[_index];
    _numeric.text = item.answerText;
  }

  Future<void> _save(ExamItem item) async {
    try {
      await context.read<Session>().api.saveExamAnswer(
        _profileId,
        widget.examId,
        item,
      );
    } catch (_) {
      // Answers are saved again on submit; a dropped autosave is not fatal.
    }
  }

  void _go(int i) {
    final item = _exam!.items[_index];
    if (item.question.isNumeric && item.answerText != _numeric.text) {
      item.answerText = _numeric.text;
      _save(item);
    }
    setState(() => _index = i);
    _syncNumeric();
  }

  Future<void> _submit({bool auto = false}) async {
    final exam = _exam!;
    _go(_index); // flush the current numeric answer
    final blank = exam.items.where((i) => !i.answered).length;
    if (!auto) {
      final ok = await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: const Text('Submit exam?'),
          content: Text(
            blank == 0
                ? 'You have answered every question.'
                : '$blank question${blank == 1 ? '' : 's'} still blank. Blank answers score zero.',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Keep going'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Submit'),
            ),
          ],
        ),
      );
      if (ok != true || !mounted) return;
    }
    setState(() => _submitting = true);
    final session = context.read<Session>();
    final profileId = _profileId;
    try {
      for (final item in exam.items.where(
        (i) => i.question.isNumeric && i.answered,
      )) {
        await session.api.saveExamAnswer(profileId, widget.examId, item);
      }
      final result = await session.api.submitExam(profileId, widget.examId);
      _ticker?.cancel();
      session.refreshStats().catchError((_) => null);
      setState(() {
        _exam = result;
        _index = 0;
      });
      if (auto && mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text("Time's up! Your exam was submitted.")),
        );
      }
      if (result.celebrations.isNotEmpty && mounted) {
        await showCelebrations(context, result.celebrations);
      } else if (result.total > 0 && result.score * 10 >= result.total * 7) {
        Sounds.play('correct'); // a strong result; otherwise stay quiet
      }
    } catch (e) {
      if (mounted) showError(context, e);
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final exam = _exam;
    if (_error != null) {
      return Scaffold(
        appBar: AppBar(),
        body: ErrorView(message: '$_error', onRetry: _load),
      );
    }
    if (exam == null) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    return exam.submitted ? _results(exam) : _taking(exam);
  }

  // ------------------------------------------------------------ taking

  Widget _taking(ExamDetail exam) {
    final item = exam.items[_index];
    final text = Theme.of(context).textTheme;
    final wide = MediaQuery.sizeOf(context).width >= Breakpoints.expanded;
    final navigator = _Navigator(
      items: exam.items,
      current: _index,
      onTap: _go,
    );
    final lowTime = exam.deadline != null && _left.inMinutes < 2;
    return Scaffold(
      appBar: AppBar(
        title: Text(exam.title, overflow: TextOverflow.ellipsis),
        actions: [
          if (exam.deadline != null)
            Container(
              margin: const EdgeInsets.only(right: 8),
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
              decoration: BoxDecoration(
                color: (lowTime ? errorRed : brandBlue).withValues(alpha: 0.12),
                borderRadius: BorderRadius.circular(40),
              ),
              child: Row(
                children: [
                  Icon(
                    PhosphorIconsBold.timer,
                    size: 18,
                    color: lowTime ? errorRed : null,
                  ),
                  const SizedBox(width: 6),
                  Text(
                    _clock(_left),
                    style: text.titleMedium?.copyWith(
                      color: lowTime ? errorRed : null,
                    ),
                  ),
                ],
              ),
            ),
          Padding(
            padding: const EdgeInsets.only(right: 12),
            child: FilledButton(
              onPressed: _submitting ? null : () => _submit(),
              style: FilledButton.styleFrom(minimumSize: const Size(0, 40)),
              child: const Text('Submit'),
            ),
          ),
        ],
      ),
      body: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (wide)
            SizedBox(
              width: 260,
              child: SingleChildScrollView(
                padding: const EdgeInsets.all(16),
                child: navigator,
              ),
            ),
          Expanded(
            child: Column(
              children: [
                if (!wide)
                  Padding(
                    padding: const EdgeInsets.fromLTRB(16, 4, 16, 0),
                    child: navigator,
                  ),
                Expanded(
                  child: SingleChildScrollView(
                    padding: const EdgeInsets.all(20),
                    child: CenteredBody(
                      maxWidth: 720,
                      child: QuestionView(
                        key: ValueKey(item.order),
                        numberLabel:
                            'Question ${item.order} of ${exam.items.length}',
                        question: item.question,
                        selectedIndex: item.selectedIndex,
                        numericController: _numeric,
                        onSelect: (i) {
                          setState(() => item.selectedIndex = i);
                          _save(item);
                        },
                      ),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
      bottomNavigationBar: SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(20, 8, 20, 12),
          child: _Footer(
            child: Row(
              children: [
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: _index == 0 ? null : () => _go(_index - 1),
                    icon: const Icon(PhosphorIconsBold.caretLeft),
                    label: const Text('Previous'),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: _index == exam.items.length - 1
                      ? FilledButton(
                          onPressed: _submitting ? null : () => _submit(),
                          child: const Text('Finish'),
                        )
                      : FilledButton.icon(
                          onPressed: () => _go(_index + 1),
                          icon: const Icon(PhosphorIconsBold.caretRight),
                          label: const Text('Next'),
                        ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  static String _clock(Duration d) {
    final m = d.inMinutes.remainder(60).toString().padLeft(2, '0');
    final s = d.inSeconds.remainder(60).toString().padLeft(2, '0');
    return d.inHours > 0 ? '${d.inHours}:$m:$s' : '$m:$s';
  }

  // ------------------------------------------------------------ results

  Widget _results(ExamDetail exam) {
    final text = Theme.of(context).textTheme;
    final pct = exam.total == 0 ? 0 : (100 * exam.score / exam.total).round();
    final colour = pct >= 70
        ? successGreen
        : (pct >= 40 ? brandOrange : errorRed);
    return Scaffold(
      appBar: AppBar(title: const Text('Results')),
      body: CenteredBody(
        maxWidth: 760,
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  children: [
                    ProgressRing(
                      value: pct / 100,
                      size: 140,
                      stroke: 14,
                      color: colour,
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Text(
                            '$pct%',
                            style: text.headlineMedium?.copyWith(color: colour),
                          ),
                          Text(
                            '${exam.score}/${exam.total}',
                            style: text.titleMedium,
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 16),
                    Text(
                      pct >= 70
                          ? 'Excellent work!'
                          : (pct >= 40
                                ? 'Good effort. Keep practising!'
                                : "Let's revise and try again"),
                      style: text.titleLarge,
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: 8),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      alignment: WrapAlignment.center,
                      children: [
                        XpChip(xp: exam.xpEarned, prefix: '+'),
                        if (exam.isChallenge && exam.rank != null)
                          Chip(
                            avatar: const Icon(
                              PhosphorIconsFill.ranking,
                              size: 18,
                            ),
                            label: Text('Rank ${exam.rank} of ${exam.players}'),
                          ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 20),
            if (exam.answersNeedPlan) ...[
              Text('See where you lost marks', style: text.titleMedium),
              const SizedBox(height: 8),
              const Text(
                'A paid plan shows the working for every question in this exam.',
              ),
              const SizedBox(height: 12),
              FilledButton(
                onPressed: () => context.push('/plans'),
                child: const Text('See plans'),
              ),
            ] else ...[
              Text('Review answers', style: text.titleMedium),
              const SizedBox(height: 8),
            ],
            for (final item
                in exam.answersNeedPlan ? const <ExamItem>[] : exam.items)
              Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Card(
                  child: ExpansionTile(
                    shape: const Border(),
                    leading: Icon(
                      item.isCorrect == true
                          ? PhosphorIconsFill.checkCircle
                          : PhosphorIconsFill.xCircle,
                      color: item.isCorrect == true ? successGreen : errorRed,
                    ),
                    title: MathText(item.question.stem, style: text.titleSmall),
                    subtitle: item.answered ? null : const Text('Not answered'),
                    childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                    children: [
                      QuestionView(
                        question: item.question,
                        selectedIndex: item.selectedIndex,
                        onSelect: null,
                        numericController: TextEditingController(
                          text: item.answerText,
                        ),
                        reveal: item.question,
                      ),
                      if (item.question.explanation != null)
                        ExplanationPanel(
                          explanation: item.question.explanation!,
                        ),
                    ],
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

class _Navigator extends StatelessWidget {
  const _Navigator({
    required this.items,
    required this.current,
    required this.onTap,
  });

  final List<ExamItem> items;
  final int current;
  final ValueChanged<int> onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Wrap(
      spacing: 8,
      runSpacing: 8,
      children: [
        for (final (i, item) in items.indexed)
          InkWell(
            borderRadius: BorderRadius.circular(12),
            onTap: () => onTap(i),
            child: Container(
              width: 40,
              height: 40,
              alignment: Alignment.center,
              decoration: BoxDecoration(
                color: item.answered
                    ? scheme.primary
                    : scheme.surfaceContainerHighest,
                borderRadius: BorderRadius.circular(12),
                border: i == current
                    ? Border.all(color: brandOrange, width: 3)
                    : null,
              ),
              child: Text(
                '${i + 1}',
                style: TextStyle(
                  fontWeight: FontWeight.w800,
                  color: item.answered
                      ? scheme.onPrimary
                      : scheme.onSurfaceVariant,
                ),
              ),
            ),
          ),
      ],
    );
  }
}

/// Bottom bar content: centred and capped in width, but only as tall as it needs.
class _Footer extends StatelessWidget {
  const _Footer({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) => Center(
    heightFactor: 1,
    child: ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: 720),
      child: child,
    ),
  );
}
