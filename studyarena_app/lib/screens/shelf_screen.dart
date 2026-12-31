import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import '../core/models.dart';
import '../core/session.dart';
import '../widgets/common.dart';

/// The active profile's saved books, with the ones being read on top.
class ShelfScreen extends StatefulWidget {
  const ShelfScreen({super.key});

  @override
  State<ShelfScreen> createState() => _ShelfScreenState();
}

class _ShelfScreenState extends State<ShelfScreen> {
  late Future<List<ShelfItem>> _items;

  @override
  void initState() {
    super.initState();
    _load();
  }

  void _load() {
    final session = context.read<Session>();
    setState(() {
      _items = session.api.shelf(session.activeProfile!.id);
    });
  }

  Future<void> _remove(ShelfItem item) async {
    final session = context.read<Session>();
    try {
      await session.api.removeFromShelf(
        session.activeProfile!.id,
        item.book.id,
      );
      _load();
    } catch (e) {
      if (mounted) showError(context, e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final profile = context.watch<Session>().activeProfile!;
    return Scaffold(
      appBar: AppBar(title: Text("${profile.name}'s shelf")),
      body: FutureBuilder<List<ShelfItem>>(
        future: _items,
        builder: (context, snap) {
          if (snap.connectionState != ConnectionState.done) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snap.hasError) {
            return ErrorView(message: '${snap.error}', onRetry: _load);
          }
          final items = snap.data!;
          if (items.isEmpty) {
            return EmptyView(
              icon: Icons.bookmarks_outlined,
              message:
                  'Nothing saved yet.\nOpen a book and tap "Save to shelf".',
              action: FilledButton(
                onPressed: () => context.go('/library'),
                child: const Text('Browse books'),
              ),
            );
          }
          final reading = items.where((i) => i.current).toList();
          final saved = items.where((i) => !i.current).toList();
          return RefreshIndicator(
            onRefresh: () async {
              _load();
              await _items.catchError((_) => <ShelfItem>[]);
            },
            child: CenteredBody(
              maxWidth: 900,
              child: ListView(
                padding: const EdgeInsets.symmetric(vertical: 8),
                children: [
                  if (reading.isNotEmpty) ...[
                    _header(context, 'Continue reading'),
                    for (final i in reading) _tile(i),
                  ],
                  if (saved.isNotEmpty) ...[
                    _header(context, 'Saved'),
                    for (final i in saved) _tile(i),
                  ],
                ],
              ),
            ),
          );
        },
      ),
    );
  }

  Widget _header(BuildContext context, String text) => Padding(
    padding: const EdgeInsets.fromLTRB(16, 16, 16, 8),
    child: Text(text, style: Theme.of(context).textTheme.titleMedium),
  );

  Widget _tile(ShelfItem i) => ListTile(
    leading: ClipRRect(
      borderRadius: BorderRadius.circular(4),
      child: SizedBox(width: 44, height: 60, child: CoverImage(item: i.book)),
    ),
    title: Text(i.book.title),
    subtitle: Text('${i.book.subject} · ${i.book.gradeLabel}'),
    onTap: () => context.push('/read/book/${i.book.id}').then((_) => _load()),
    trailing: IconButton(
      tooltip: 'Remove from shelf',
      icon: const Icon(Icons.bookmark_remove_outlined),
      onPressed: () => _remove(i),
    ),
  );
}
