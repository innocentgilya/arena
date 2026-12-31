import 'package:flutter/material.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:provider/provider.dart';

import '../core/api_client.dart';
import '../core/learning_models.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/celebration.dart';
import '../widgets/common.dart';
import '../widgets/game_widgets.dart';
import '../widgets/motion.dart';
import '../widgets/question_view.dart';

/// One level's practice: answer, see the worked solution, keep going until mastered.
class PracticeScreen extends StatefulWidget {
  const PracticeScreen({super.key, required this.stepId});

  final int stepId;

  @override
  State<PracticeScreen> createState() => _PracticeScreenState();
}

class _PracticeScreenState extends State<PracticeScreen> {
  final _numeric = TextEditingController();
  PracticeQuestion? _question;
  StepProgress? _progress;
  AnswerResult? _result;
  int? _selected;
  bool _busy = false;
  bool _showHint = false;
  Object? _error;
  int _sessionXp = 0;
  int _sessionCorrect = 0;
  int _sessionAnswered = 0;
  late DateTime _shownAt;

  @override
  void initState() {
    super.initState();
    Sounds.warmUp(const ['correct', 'wrong']);
    _next();
  }

  @override
  void dispose() {
    _numeric.dispose();
    super.dispose();
  }

  int get _profileId => context.read<Session>().activeProfile!.id;

  Future<void> _next() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final (q, progress) = await context.read<Session>().api.nextQuestion(
        _profileId,
        widget.stepId,
      );
      if (!mounted) return;
      setState(() {
        _question = q;
        _progress = progress;
        _result = null;
        _selected = null;
        _showHint = false;
        _numeric.clear();
        _shownAt = DateTime.now();
      });
    } catch (e) {
      if (mounted) setState(() => _error = e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  bool get _canCheck =>
      !_busy &&
      _question != null &&
      (_question!.isNumeric
          ? _numeric.text.trim().isNotEmpty
          : _selected != null);

  Future<void> _check() async {
    final q = _question!;
    final session = context.read<Session>();
    setState(() => _busy = true);
    try {
      final r = await session.api.answerQuestion(
        _profileId,
        q.id,
        stepId: widget.stepId,
        curriculum: session.curriculum,
        selectedIndex: q.isNumeric ? null : _selected,
        answer: q.isNumeric ? _numeric.text.trim() : null,
        timeMs: DateTime.now().difference(_shownAt).inMilliseconds,
      );
      if (r.stats != null) session.updateStats(r.stats!);
      if (!mounted) return;
      setState(() {
        _result = r;
        _progress = r.progress ?? _progress;
        _sessionXp += r.xpGained;
        _sessionAnswered += 1;
        _sessionCorrect += r.correct ? 1 : 0;
      });
      Sounds.play(r.correct ? 'correct' : 'wrong');
      final special = r.celebrations.where((c) => c.kind != 'mastery').toList();
      if (special.isNotEmpty && mounted) {
        await Future<void>.delayed(const Duration(milliseconds: 500));
        if (mounted) await showCelebrations(context, special);
      }
      if (r.masteredNow && mounted) await _celebrate(r);
    } catch (e) {
      if (mounted) showError(context, e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _celebrate(AnswerResult r) async {
    Sounds.play('levelup');
    final leave = await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (context) => Stack(
        children: [
          const Positioned.fill(child: IgnorePointer(child: Confetti())),
          AlertDialog(
            icon: const Icon(PhosphorIconsFill.trophy, color: xpGold, size: 64),
            title: const Text('Level mastered!'),
            content: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Text(
                  'You have unlocked the next level.',
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 16),
                XpChip(xp: _sessionXp, prefix: '+'),
              ],
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.pop(context, false),
                child: const Text('Keep practising'),
              ),
              FilledButton(
                onPressed: () => Navigator.pop(context, true),
                child: const Text('Next level'),
              ),
            ],
          ),
        ],
      ),
    );
    if (leave == true && mounted) Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    final p = _progress;
    final text = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(
        leading: IconButton(
          tooltip: 'End practice',
          icon: const Icon(PhosphorIconsBold.x),
          onPressed: () => Navigator.of(context).pop(),
        ),
        titleSpacing: 0,
        title: p == null
            ? null
            : Row(
                children: [
                  Expanded(
                    child: FatProgressBar(
                      value: p.state == LevelState.mastered ? 1 : p.fill,
                      color: p.state == LevelState.mastered
                          ? successGreen
                          : brandOrange,
                    ),
                  ),
                  const SizedBox(width: 12),
                  XpChip(xp: _sessionXp, prefix: '+'),
                  const SizedBox(width: 12),
                ],
              ),
      ),
      body: _body(text),
      bottomNavigationBar: _question == null ? null : _footer(),
    );
  }

  Widget _body(TextTheme text) {
    if (_error != null && _question == null) {
      final locked =
          _error is ApiException && (_error as ApiException).isForbidden;
      return EmptyView(
        icon: locked
            ? PhosphorIconsRegular.lockSimple
            : PhosphorIconsRegular.cloudX,
        message: _error.toString(),
        action: locked
            ? null
            : FilledButton(onPressed: _next, child: const Text('Try again')),
      );
    }
    final q = _question;
    if (q == null) return const Center(child: CircularProgressIndicator());
    final p = _progress;
    return SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
      child: CenteredBody(
        maxWidth: 720,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (p != null && p.state != LevelState.mastered)
              Text(
                'Mastery: ${p.answered}/${p.required} answered · ${p.accuracy}% right · need ${p.targetAccuracy}%',
                style: text.labelMedium,
              ),
            if (p?.state == LevelState.mastered)
              Text(
                'Mastered · practising to stay sharp',
                style: text.labelMedium?.copyWith(color: successGreen),
              ),
            const SizedBox(height: 16),
            // Each new question fades and rises in gently.
            FadeSlideIn(
              key: ValueKey(q.id),
              offset: 10,
              child: QuestionView(
                question: q,
                selectedIndex: _selected,
                onSelect: _result == null
                    ? (i) => setState(() => _selected = i)
                    : null,
                numericController: _numeric,
                reveal: _result?.question,
              ),
            ),
            if (_result == null && q.hint.isNotEmpty)
              Align(
                alignment: Alignment.centerLeft,
                child: TextButton.icon(
                  icon: const Icon(PhosphorIconsRegular.lightbulb),
                  label: Text(_showHint ? q.hint : 'Show a hint'),
                  onPressed: () => setState(() => _showHint = true),
                ),
              ),
            if (_result?.question.explanation != null) ...[
              const SizedBox(height: 8),
              ExplanationPanel(explanation: _result!.question.explanation!),
            ],
          ],
        ),
      ),
    );
  }

  Widget _footer() {
    final r = _result;
    final colour = r == null ? null : (r.correct ? successGreen : errorRed);
    return AnimatedContainer(
      duration: const Duration(milliseconds: 200),
      color: colour?.withValues(alpha: 0.12),
      child: SafeArea(
        top: false,
        child: _Footer(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(20, 12, 20, 12),
            child: Row(
              children: [
                if (r != null) ...[
                  Icon(
                    r.correct
                        ? PhosphorIconsFill.checkCircle
                        : PhosphorIconsFill.xCircle,
                    color: colour,
                    size: 36,
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          r.correct ? _praise() : 'Not quite',
                          style: Theme.of(
                            context,
                          ).textTheme.titleLarge?.copyWith(color: colour),
                        ),
                        Text(
                          r.offline
                              ? '+${r.xpGained} XP, saved on this phone'
                              : '+${r.xpGained} XP · $_sessionCorrect/$_sessionAnswered right this session',
                        ),
                      ],
                    ),
                  ),
                  FilledButton(
                    style: FilledButton.styleFrom(backgroundColor: colour),
                    onPressed: _busy ? null : _next,
                    child: const Text('Continue'),
                  ),
                ] else
                  Expanded(
                    child: ListenableBuilder(
                      listenable: _numeric,
                      builder: (context, _) => FilledButton(
                        onPressed: _canCheck ? _check : null,
                        child: _busy
                            ? const SizedBox.square(
                                dimension: 22,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2.5,
                                ),
                              )
                            : const Text('Check'),
                      ),
                    ),
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  String _praise() => const [
    'Correct!',
    'Nice one!',
    'Sawa sawa!',
    'Great work!',
    'Spot on!',
  ][_sessionAnswered % 5];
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
