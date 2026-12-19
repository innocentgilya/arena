import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';

import '../core/theme.dart';

/// 🔥 12: the streak, glowing when today's practice is done.
class StreakChip extends StatelessWidget {
  const StreakChip({super.key, required this.days, required this.activeToday});

  final int days;
  final bool activeToday;

  @override
  Widget build(BuildContext context) {
    final colour = activeToday
        ? brandOrange
        : Theme.of(context).colorScheme.outline;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
      decoration: BoxDecoration(
        color: colour.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(40),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(PhosphorIconsFill.flame, color: colour, size: 20),
          const SizedBox(width: 4),
          Text(
            '$days',
            style: TextStyle(
              fontWeight: FontWeight.w900,
              color: colour,
              fontSize: 16,
            ),
          ),
        ],
      ),
    );
  }
}

class XpChip extends StatelessWidget {
  const XpChip({super.key, required this.xp, this.prefix = ''});

  final int xp;
  final String prefix;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
    decoration: BoxDecoration(
      color: xpGold.withValues(alpha: 0.16),
      borderRadius: BorderRadius.circular(40),
    ),
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        const Icon(
          PhosphorIconsFill.lightning,
          color: Color(0xFFD99A00),
          size: 18,
        ),
        const SizedBox(width: 4),
        Text(
          '$prefix$xp XP',
          style: const TextStyle(
            fontWeight: FontWeight.w900,
            color: Color(0xFFB07C00),
          ),
        ),
      ],
    ),
  );
}

/// A ring that fills as progress goes from 0 to 1.
class ProgressRing extends StatelessWidget {
  const ProgressRing({
    super.key,
    required this.value,
    required this.child,
    this.size = 96,
    this.stroke = 10,
    this.color,
  });

  final double value;
  final Widget child;
  final double size;
  final double stroke;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return SizedBox.square(
      dimension: size,
      child: TweenAnimationBuilder<double>(
        tween: Tween(begin: 0, end: value),
        duration: const Duration(milliseconds: 700),
        curve: Curves.easeOutCubic,
        builder: (context, v, _) => CustomPaint(
          painter: _RingPainter(
            v,
            stroke,
            color ?? scheme.primary,
            scheme.surfaceContainerHighest,
          ),
          child: Center(child: child),
        ),
      ),
    );
  }
}

class _RingPainter extends CustomPainter {
  _RingPainter(this.value, this.stroke, this.color, this.track);

  final double value;
  final double stroke;
  final Color color;
  final Color track;

  @override
  void paint(Canvas canvas, Size size) {
    final rect = Offset.zero & size;
    final paint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = stroke
      ..strokeCap = StrokeCap.round;
    canvas.drawArc(
      rect.deflate(stroke / 2),
      0,
      2 * math.pi,
      false,
      paint..color = track,
    );
    if (value > 0) {
      canvas.drawArc(
        rect.deflate(stroke / 2),
        -math.pi / 2,
        2 * math.pi * value,
        false,
        paint..color = color,
      );
    }
  }

  @override
  bool shouldRepaint(_RingPainter old) =>
      old.value != value || old.color != color;
}

/// Thick rounded progress bar.
class FatProgressBar extends StatelessWidget {
  const FatProgressBar({
    super.key,
    required this.value,
    this.color,
    this.height = 12,
  });

  final double value;
  final Color? color;
  final double height;

  @override
  Widget build(BuildContext context) => ClipRRect(
    borderRadius: BorderRadius.circular(height),
    child: TweenAnimationBuilder<double>(
      tween: Tween(begin: 0, end: value),
      duration: const Duration(milliseconds: 500),
      curve: Curves.easeOutCubic,
      builder: (context, v, _) => LinearProgressIndicator(
        value: v,
        minHeight: height,
        color: color ?? Theme.of(context).colorScheme.primary,
        backgroundColor: Theme.of(context).colorScheme.surfaceContainerHighest,
      ),
    ),
  );
}

/// Difficulty as 1–5 small bars.
class DifficultyBars extends StatelessWidget {
  const DifficultyBars({super.key, required this.level});

  final int level;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Tooltip(
      message: 'Difficulty $level of 5',
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          for (var i = 1; i <= 5; i++)
            Container(
              width: 6,
              height: 6.0 + i * 2,
              margin: const EdgeInsets.only(right: 2),
              decoration: BoxDecoration(
                color: i <= level ? brandOrange : scheme.outlineVariant,
                borderRadius: BorderRadius.circular(2),
              ),
            ),
        ],
      ),
    );
  }
}

/// Rounded tile icon used on cards.
class IconTile extends StatelessWidget {
  const IconTile({
    super.key,
    required this.icon,
    required this.color,
    this.size = 44,
  });

  final IconData icon;
  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) => Container(
    width: size,
    height: size,
    decoration: BoxDecoration(
      color: color.withValues(alpha: 0.14),
      borderRadius: BorderRadius.circular(size * 0.32),
    ),
    child: Icon(icon, color: color, size: size * 0.55),
  );
}
