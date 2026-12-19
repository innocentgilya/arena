import 'dart:async';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import '../core/models.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/motion.dart';
import '../widgets/common.dart';

/// Browse books or past papers: search, filter by grade, open or save.
class CatalogScreen extends StatefulWidget {
  const CatalogScreen({super.key, required this.kind, this.onKindChanged});

  final ItemKind kind;

  /// When set, the title becomes a Books / Past papers switch.
  final ValueChanged<ItemKind>? onKindChanged;

  @override
  State<CatalogScreen> createState() => _CatalogScreenState();
}

class _CatalogScreenState extends State<CatalogScreen> {
  final _search = TextEditingController();
  Timer? _debounce;
  String? _grade;
  late Future<List<LibraryItem>> _items;

  bool get _isBooks => widget.kind == ItemKind.book;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void didUpdateWidget(CatalogScreen old) {
    super.didUpdateWidget(old);
    if (old.kind != widget.kind) {
      _search.clear();
      _grade = null;
      _load();
    }
  }

  @override
  void dispose() {
    _debounce?.cancel();
    _search.dispose();
    super.dispose();
  }

  void _load() {
    setState(() {
      _items = context.read<Session>().api.catalog(
        widget.kind,
        grade: _grade,
        search: _search.text.trim(),
      );
    });
  }

  void _onSearchChanged(String _) {
    _debounce?.cancel();
    _debounce = Timer(const Duration(milliseconds: 350), _load);
  }

  @override
  Widget build(BuildContext context) {
    final profile = context.watch<Session>().activeProfile;
    return Scaffold(
      appBar: AppBar(
        title: widget.onKindChanged == null
            ? Text(_isBooks ? 'Books' : 'Past papers')
            : SegmentedButton<ItemKind>(
                segments: const [
                  ButtonSegment(value: ItemKind.book, label: Text('Books')),
                  ButtonSegment(
                    value: ItemKind.pastPaper,
                    label: Text('Past papers'),
                  ),
                ],
                selected: {widget.kind},
                showSelectedIcon: false,
                onSelectionChanged: (s) => widget.onKindChanged!(s.first),
              ),
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(112),
          child: Column(
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 0, 16, 8),
                child: SearchBar(
                  controller: _search,
                  hintText: _isBooks
                      ? 'Search title, author or subject'
                      : 'Search title or subject',
                  leading: const Icon(Icons.search),
                  elevation: const WidgetStatePropertyAll(0),
                  onChanged: _onSearchChanged,
                  trailing: [
                    if (_search.text.isNotEmpty)
                      IconButton(
                        icon: const Icon(Icons.clear),
                        onPressed: () {
                          _search.clear();
                          _load();
                        },
                      ),
                  ],
                ),
              ),
              SizedBox(
                height: 48,
                child: ListView(
                  scrollDirection: Axis.horizontal,
                  padding: const EdgeInsets.symmetric(horizontal: 12),
                  children: [
                    _gradeChip(null, 'All grades'),
                    for (final g in bookGrades) _gradeChip(g, 'Grade $g'),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          _load();
          await _items.catchError((_) => <LibraryItem>[]);
        },
        child: FutureBuilder<List<LibraryItem>>(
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
              return ListView(
                children: [
                  const SizedBox(height: 80),
                  EmptyView(
                    icon: Icons.search_off,
                    message: _isBooks
                        ? 'No books found.'
                        : 'No past papers found.',
                  ),
                ],
              );
            }
            return GridView.builder(
              padding: const EdgeInsets.all(16),
              gridDelegate: const SliverGridDelegateWithMaxCrossAxisExtent(
                maxCrossAxisExtent: 200,
                childAspectRatio: 0.6,
                crossAxisSpacing: 16,
                mainAxisSpacing: 16,
              ),
              itemCount: items.length,
              itemBuilder: (context, i) => FadeSlideIn(
                index: i,
                child: PressScale(
                  child: _ItemCard(
                    item: items[i],
                    onTap: () => showItemDetails(context, items[i], profile),
                  ),
                ),
              ),
            );
          },
        ),
      ),
    );
  }

  Widget _gradeChip(String? value, String label) => Padding(
    padding: const EdgeInsets.symmetric(horizontal: 4),
    child: ChoiceChip(
      label: Text(label),
      selected: _grade == value,
      onSelected: (_) {
        _grade = value;
        _load();
      },
    ),
  );
}

class _ItemCard extends StatelessWidget {
  const _ItemCard({required this.item, required this.onTap});

  final LibraryItem item;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Card(
      child: InkWell(
        onTap: onTap,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Expanded(child: CoverImage(item: item)),
            Padding(
              padding: const EdgeInsets.all(10),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    item.title,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: text.titleSmall,
                  ),
                  const SizedBox(height: 2),
                  Text(
                    '${item.subject} · ${item.gradeLabel}',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: text.bodySmall,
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

/// Bottom sheet on phones, dialog on tablets and the web.
Future<void> showItemDetails(
  BuildContext context,
  LibraryItem item,
  Profile? profile,
) {
  final wide = MediaQuery.sizeOf(context).width >= Breakpoints.medium;
  final body = _ItemDetails(item: item, profile: profile);
  if (wide) {
    return showDialog(
      context: context,
      builder: (_) => Dialog(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 560),
          child: body,
        ),
      ),
    );
  }
  return showModalBottomSheet(
    context: context,
    showDragHandle: true,
    builder: (_) => body,
  );
}

class _ItemDetails extends StatelessWidget {
  const _ItemDetails({required this.item, required this.profile});

  final LibraryItem item;
  final Profile? profile;

  Future<void> _save(BuildContext context) async {
    final messenger = ScaffoldMessenger.of(context);
    try {
      await context.read<Session>().api.saveToShelf(profile!.id, item.id);
      messenger.showSnackBar(
        SnackBar(content: Text('Saved "${item.title}" to your shelf')),
      );
      if (context.mounted) Navigator.pop(context);
    } catch (e) {
      if (context.mounted) showError(context, e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            ClipRRect(
              borderRadius: BorderRadius.circular(8),
              child: SizedBox(
                width: 110,
                height: 160,
                child: CoverImage(item: item),
              ),
            ),
            const SizedBox(width: 20),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(item.title, style: text.titleLarge),
                  if (item.author != null) ...[
                    const SizedBox(height: 4),
                    Text('by ${item.author}', style: text.bodyMedium),
                  ],
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      Chip(label: Text(item.subject)),
                      Chip(label: Text(item.gradeLabel)),
                    ],
                  ),
                  const SizedBox(height: 16),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      FilledButton.icon(
                        icon: const Icon(Icons.chrome_reader_mode),
                        label: const Text('Read'),
                        onPressed: () {
                          Navigator.pop(context);
                          context.push('/read/${item.routeKind}/${item.id}');
                        },
                      ),
                      if (item.kind == ItemKind.book && profile != null)
                        OutlinedButton.icon(
                          icon: const Icon(Icons.bookmark_add_outlined),
                          label: const Text('Save to shelf'),
                          onPressed: () => _save(context),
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

/// Books and past papers in one tab.
class LibraryScreen extends StatefulWidget {
  const LibraryScreen({super.key});

  @override
  State<LibraryScreen> createState() => _LibraryScreenState();
}

class _LibraryScreenState extends State<LibraryScreen> {
  ItemKind _kind = ItemKind.book;

  @override
  Widget build(BuildContext context) => CatalogScreen(
    kind: _kind,
    onKindChanged: (k) => setState(() => _kind = k),
  );
}
