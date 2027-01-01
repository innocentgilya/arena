import 'package:flutter/material.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';

import '../core/learning_models.dart';
import '../core/theme.dart';
import 'game_widgets.dart';
import 'math_text.dart';
import 'net_picture.dart';

/// The stem, diagram and answer options for one question.
///
/// Before marking, [reveal] is null and options are selectable. After marking,
/// pass the answered question as [reveal] to colour right and wrong options.
class QuestionView extends StatelessWidget {
  const QuestionView({
    super.key,
    required this.question,
    required this.selectedIndex,
    required this.onSelect,
    this.numericController,
    this.reveal,
    this.numberLabel,
  });

  final PracticeQuestion question;
  final int? selectedIndex;
  final ValueChanged<int>? onSelect;
  final TextEditingController? numericController;
  final PracticeQuestion? reveal;
  final String? numberLabel;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final scheme = Theme.of(context).colorScheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            if (numberLabel != null) ...[
              Text(
                numberLabel!,
                style: text.labelLarge?.copyWith(color: scheme.primary),
              ),
              const SizedBox(width: 12),
            ],
            DifficultyBars(level: question.difficulty),
            const Spacer(),
            if (question.sourceLabel != null)
              Chip(
                visualDensity: VisualDensity.compact,
                avatar: const Icon(PhosphorIconsRegular.scroll, size: 16),
                label: Text(question.sourceLabel!),
              ),
          ],
        ),
        const SizedBox(height: 16),
        MathText(
          question.stem,
          style: text.headlineSmall?.copyWith(
            fontWeight: FontWeight.w700,
            height: 1.35,
          ),
        ),
        if (question.diagramUrl != null) ...[
          const SizedBox(height: 16),
          ClipRRect(
            borderRadius: BorderRadius.circular(16),
            child: Image(image: netPicture(question.diagramUrl!)),
          ),
        ],
        const SizedBox(height: 24),
        if (question.isNumeric)
          _NumericInput(controller: numericController, reveal: reveal)
        else
          for (var i = 0; i < question.choices.length; i++)
            Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: _Option(
                letter: String.fromCharCode(65 + i),
                label: question.choices[i],
                selected: selectedIndex == i,
                state: reveal == null
                    ? _OptionState.idle
                    : i == reveal!.correctIndex
                    ? _OptionState.right
                    : (i == selectedIndex
                          ? _OptionState.wrong
                          : _OptionState.faded),
                onTap: onSelect == null ? null : () => onSelect!(i),
              ),
            ),
      ],
    );
  }
}

enum _OptionState { idle, right, wrong, faded }

class _Option extends StatelessWidget {
  const _Option({
    required this.letter,
    required this.label,
    required this.selected,
    required this.state,
    required this.onTap,
  });

  final String letter;
  final String label;
  final bool selected;
  final _OptionState state;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final (border, fill, badge) = switch (state) {
      _OptionState.right => (
        successGreen,
        successGreen.withValues(alpha: 0.12),
        successGreen,
      ),
      _OptionState.wrong => (
        errorRed,
        errorRed.withValues(alpha: 0.10),
        errorRed,
      ),
      _OptionState.faded => (
        scheme.outlineVariant,
        Colors.transparent,
        scheme.outline,
      ),
      _OptionState.idle when selected => (
        scheme.primary,
        scheme.primaryContainer.withValues(alpha: 0.5),
        scheme.primary,
      ),
      _OptionState.idle => (
        scheme.outlineVariant,
        Theme.of(context).cardTheme.color ?? scheme.surface,
        scheme.outline,
      ),
    };
    return AnimatedContainer(
      duration: const Duration(milliseconds: 180),
      decoration: BoxDecoration(
        color: fill,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(
          color: border,
          width: selected || state != _OptionState.idle ? 2.5 : 1.5,
        ),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(18),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
          child: Row(
            children: [
              Container(
                width: 34,
                height: 34,
                alignment: Alignment.center,
                decoration: BoxDecoration(
                  color: badge.withValues(
                    alpha: selected || state == _OptionState.right ? 1 : 0.12,
                  ),
                  borderRadius: BorderRadius.circular(10),
                ),
                child: switch (state) {
                  _OptionState.right => const Icon(
                    PhosphorIconsBold.check,
                    color: Colors.white,
                    size: 18,
                  ),
                  _OptionState.wrong => const Icon(
                    PhosphorIconsBold.x,
                    color: Colors.white,
                    size: 18,
                  ),
                  _ => Text(
                    letter,
                    style: TextStyle(
                      fontWeight: FontWeight.w900,
                      color: selected ? Colors.white : badge,
                    ),
                  ),
                },
              ),
              const SizedBox(width: 14),
              Expanded(
                child: MathText(
                  label,
                  style: Theme.of(context).textTheme.titleMedium,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _NumericInput extends StatelessWidget {
  const _NumericInput({required this.controller, required this.reveal});

  final TextEditingController? controller;
  final PracticeQuestion? reveal;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        TextField(
          controller: controller,
          enabled: reveal == null,
          keyboardType: const TextInputType.numberWithOptions(
            decimal: true,
            signed: true,
          ),
          style: Theme.of(context).textTheme.headlineSmall,
          decoration: const InputDecoration(
            labelText: 'Your answer',
            hintText: 'e.g. 12, -0.5 or 2/3',
            prefixIcon: Icon(PhosphorIconsRegular.calculator),
          ),
        ),
        if (reveal?.answer != null) ...[
          const SizedBox(height: 12),
          Text(
            'Correct answer: ${reveal!.answer}',
            style: Theme.of(
              context,
            ).textTheme.titleMedium?.copyWith(color: successGreen),
          ),
        ],
      ],
    );
  }
}

/// The worked solution shown after answering.
class ExplanationPanel extends StatelessWidget {
  const ExplanationPanel({super.key, required this.explanation});

  final String explanation;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: scheme.secondaryContainer.withValues(alpha: 0.5),
        borderRadius: BorderRadius.circular(16),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(PhosphorIconsFill.lightbulb, color: scheme.secondary),
          const SizedBox(width: 12),
          Expanded(
            child: MathText(
              explanation,
              style: Theme.of(context).textTheme.bodyLarge,
            ),
          ),
        ],
      ),
    );
  }
}
