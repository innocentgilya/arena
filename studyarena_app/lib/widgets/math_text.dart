import 'package:flutter/material.dart';
import 'package:flutter_math_fork/flutter_math.dart';

/// Text with inline maths: anything between $...$ is rendered as LaTeX.
///
///     MathText(r'Simplify $\dfrac{x^{8}}{x^{3}}$.')
class MathText extends StatelessWidget {
  const MathText(
    this.source, {
    super.key,
    this.style,
    this.textAlign = TextAlign.start,
  });

  final String source;
  final TextStyle? style;
  final TextAlign textAlign;

  static final _pattern = RegExp(r'\$([^$]+)\$');

  @override
  Widget build(BuildContext context) {
    final base = DefaultTextStyle.of(context).style.merge(style);
    final spans = <InlineSpan>[];
    var last = 0;
    for (final m in _pattern.allMatches(source)) {
      if (m.start > last) {
        spans.add(TextSpan(text: source.substring(last, m.start)));
      }
      final tex = m.group(1)!;
      spans.add(
        WidgetSpan(
          alignment: PlaceholderAlignment.middle,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 1),
            child: Math.tex(
              tex,
              mathStyle: MathStyle.text,
              // Size and colour only: a bold text weight would make variables upright and heavy.
              textStyle: TextStyle(
                fontSize: (base.fontSize ?? 14) * 1.1,
                color: base.color,
                fontWeight: FontWeight.normal,
              ),
              onErrorFallback: (_) => Text(tex, style: base),
            ),
          ),
        ),
      );
      last = m.end;
    }
    if (last < source.length) spans.add(TextSpan(text: source.substring(last)));
    return Text.rich(
      TextSpan(children: spans, style: base),
      textAlign: textAlign,
    );
  }
}
