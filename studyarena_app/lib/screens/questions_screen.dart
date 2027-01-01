import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/models.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/common.dart';
import '../widgets/brand.dart';
import '../widgets/net_picture.dart';

/// Students ask questions and answer each other's.
/// On wide screens the list and the open question sit side by side.
class QuestionsScreen extends StatefulWidget {
  const QuestionsScreen({super.key});

  @override
  State<QuestionsScreen> createState() => _QuestionsScreenState();
}

class _QuestionsScreenState extends State<QuestionsScreen> {
  late Future<List<Question>> _questions;
  int? _selectedId;

  @override
  void initState() {
    super.initState();
    _load();
  }

  void _load() => setState(() {
    _questions = context.read<Session>().api.questions();
  });

  Future<void> _ask() async {
    final posted = await showDialog<bool>(
      context: context,
      builder: (_) => const _AskDialog(),
    );
    if (posted == true) _load();
  }

  @override
  Widget build(BuildContext context) {
    final wide = MediaQuery.sizeOf(context).width >= Breakpoints.expanded;
    return Scaffold(
      appBar: AppBar(title: const ScreenTitle('Questions & answers')),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _ask,
        icon: const Icon(Icons.edit),
        label: const Text('Ask'),
      ),
      body: FutureBuilder<List<Question>>(
        future: _questions,
        builder: (context, snap) {
          if (snap.connectionState != ConnectionState.done) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snap.hasError) {
            return ErrorView(message: '${snap.error}', onRetry: _load);
          }
          final questions = snap.data!;
          if (questions.isEmpty) {
            return const EmptyView(
              icon: Icons.forum_outlined,
              message: 'No questions yet. Be the first to ask!',
            );
          }
          final list = ListView.separated(
            padding: const EdgeInsets.only(bottom: 88),
            itemCount: questions.length,
            separatorBuilder: (_, __) => const Divider(height: 1),
            itemBuilder: (context, i) {
              final q = questions[i];
              return ListTile(
                selected: wide && q.id == _selectedId,
                title: Text(
                  q.topic,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                ),
                subtitle: Text(
                  '${q.subject} · ${q.inquirerName}\n${q.text}',
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                ),
                isThreeLine: true,
                trailing: Chip(
                  avatar: const Icon(Icons.question_answer_outlined, size: 16),
                  label: Text('${q.answers.length}'),
                ),
                onTap: () {
                  if (wide) {
                    setState(() => _selectedId = q.id);
                  } else {
                    Navigator.of(context)
                        .push(
                          MaterialPageRoute(
                            builder: (_) => Scaffold(
                              appBar: AppBar(title: Text(q.subject)),
                              body: QuestionDetail(questionId: q.id),
                            ),
                          ),
                        )
                        .then((_) => _load());
                  }
                },
              );
            },
          );
          if (!wide) return list;
          return Row(
            children: [
              SizedBox(width: 380, child: list),
              const VerticalDivider(width: 1),
              Expanded(
                child: _selectedId == null
                    ? const EmptyView(
                        icon: Icons.touch_app_outlined,
                        message: 'Pick a question',
                      )
                    : QuestionDetail(
                        key: ValueKey(_selectedId),
                        questionId: _selectedId!,
                        onAnswered: _load,
                      ),
              ),
            ],
          );
        },
      ),
    );
  }
}

class QuestionDetail extends StatefulWidget {
  const QuestionDetail({super.key, required this.questionId, this.onAnswered});

  final int questionId;
  final VoidCallback? onAnswered;

  @override
  State<QuestionDetail> createState() => _QuestionDetailState();
}

class _QuestionDetailState extends State<QuestionDetail> {
  final _answer = TextEditingController();
  late Future<Question> _question;
  bool _sending = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _answer.dispose();
    super.dispose();
  }

  void _load() => setState(() {
    _question = context.read<Session>().api.question(widget.questionId);
  });

  Future<void> _send() async {
    final text = _answer.text.trim();
    if (text.isEmpty) return;
    final session = context.read<Session>();
    setState(() => _sending = true);
    try {
      await session.api.answer(
        session.activeProfile!.id,
        widget.questionId,
        text,
      );
      _answer.clear();
      _load();
      widget.onAnswered?.call();
    } catch (e) {
      if (mounted) showError(context, e);
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return FutureBuilder<Question>(
      future: _question,
      builder: (context, snap) {
        if (snap.hasError) {
          return ErrorView(message: '${snap.error}', onRetry: _load);
        }
        if (!snap.hasData) {
          return const Center(child: CircularProgressIndicator());
        }
        final q = snap.data!;
        return Column(
          children: [
            Expanded(
              child: ListView(
                padding: const EdgeInsets.all(20),
                children: [
                  Text(q.topic, style: text.headlineSmall),
                  const SizedBox(height: 4),
                  Text(
                    '${q.subject} · asked by ${q.inquirerName}',
                    style: text.bodySmall,
                  ),
                  const SizedBox(height: 16),
                  Text(q.text, style: text.bodyLarge),
                  if (q.diagramUrl != null) ...[
                    const SizedBox(height: 12),
                    ClipRRect(
                      borderRadius: BorderRadius.circular(8),
                      child: Image(image: netPicture(q.diagramUrl!)),
                    ),
                  ],
                  if (q.explanation.isNotEmpty) ...[
                    const SizedBox(height: 12),
                    Text(q.explanation),
                  ],
                  const SizedBox(height: 24),
                  Text(
                    '${q.answers.length} answer${q.answers.length == 1 ? '' : 's'}',
                    style: text.titleMedium,
                  ),
                  for (final a in q.answers)
                    Card(
                      margin: const EdgeInsets.only(top: 12),
                      child: Padding(
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(a.responderName, style: text.labelLarge),
                            const SizedBox(height: 6),
                            Text(a.text),
                            if (a.explanation.isNotEmpty) ...[
                              const SizedBox(height: 6),
                              Text(a.explanation, style: text.bodySmall),
                            ],
                          ],
                        ),
                      ),
                    ),
                ],
              ),
            ),
            SafeArea(
              top: false,
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Row(
                  children: [
                    Expanded(
                      child: TextField(
                        controller: _answer,
                        minLines: 1,
                        maxLines: 4,
                        decoration: const InputDecoration(
                          hintText: 'Write an answer…',
                        ),
                      ),
                    ),
                    const SizedBox(width: 8),
                    IconButton.filled(
                      tooltip: 'Send answer',
                      onPressed: _sending ? null : _send,
                      icon: const Icon(Icons.send),
                    ),
                  ],
                ),
              ),
            ),
          ],
        );
      },
    );
  }
}

class _AskDialog extends StatefulWidget {
  const _AskDialog();

  @override
  State<_AskDialog> createState() => _AskDialogState();
}

class _AskDialogState extends State<_AskDialog> {
  final _form = GlobalKey<FormState>();
  final _subject = TextEditingController();
  final _topic = TextEditingController();
  final _text = TextEditingController();
  bool _busy = false;

  @override
  void dispose() {
    _subject.dispose();
    _topic.dispose();
    _text.dispose();
    super.dispose();
  }

  Future<void> _post() async {
    if (!_form.currentState!.validate()) return;
    final session = context.read<Session>();
    setState(() => _busy = true);
    try {
      await session.api.askQuestion(
        session.activeProfile!.id,
        subject: _subject.text.trim(),
        topic: _topic.text.trim(),
        text: _text.text.trim(),
      );
      if (mounted) Navigator.pop(context, true);
    } catch (e) {
      if (mounted) showError(context, e);
      setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    String? required(String? v) =>
        v != null && v.trim().isNotEmpty ? null : 'Required';
    return AlertDialog(
      title: const Text('Ask a question'),
      content: SizedBox(
        width: 480,
        child: Form(
          key: _form,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextFormField(
                  controller: _subject,
                  decoration: const InputDecoration(labelText: 'Subject'),
                  maxLength: 100,
                  validator: required,
                ),
                TextFormField(
                  controller: _topic,
                  decoration: const InputDecoration(labelText: 'Topic'),
                  maxLength: 200,
                  validator: required,
                ),
                const SizedBox(height: 8),
                TextFormField(
                  controller: _text,
                  decoration: const InputDecoration(labelText: 'Your question'),
                  minLines: 3,
                  maxLines: 8,
                  validator: required,
                ),
              ],
            ),
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: _busy ? null : _post,
          child: const Text('Post'),
        ),
      ],
    );
  }
}
