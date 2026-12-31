import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:provider/provider.dart';

import '../core/models.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/brand.dart';
import '../widgets/common.dart';
import '../widgets/motion.dart';

/// Books and past papers: search on top, and one Filter button for class and subject.
class LibraryScreen extends StatefulWidget {
  const LibraryScreen({super.key});

  @override
  State<LibraryScreen> createState() => _LibraryScreenState();
}

class _LibraryScreenState extends State<LibraryScreen> {
  final _search = TextEditingController();
  ItemKind _kind = ItemKind.book;
  _Filter _filter = const _Filter();
  final Map<ItemKind, Future<List<LibraryItem>>> _items = {};

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  Future<List<LibraryItem>> get _current =>
      _items[_kind] ??= context.read<Session>().api.catalog(_kind);

  void _reload() => setState(() {
    _items.remove(_kind);
  });

  bool _found(LibraryItem i) {
    final words = _search.text.trim().toLowerCase().split(RegExp(r'\s+'));
    final text = '${i.title} ${i.author ?? ''} ${i.subject} ${i.gradeLabel}'
        .toLowerCase();
    return words.every(text.contains);
  }

  String get _noun => _kind == ItemKind.book ? 'book' : 'past paper';

  Future<void> _openFilter(List<LibraryItem> all) async {
    final chosen = await showModalBottomSheet<_Filter>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      constraints: const BoxConstraints(maxWidth: 640),
      builder: (_) => _FilterSheet(
        items: all.where(_found).toList(),
        start: _filter,
        noun: _noun,
        mine: context.read<Session>().activeProfile?.grade,
      ),
    );
    if (chosen != null && mounted) setState(() => _filter = chosen);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const ScreenTitle('Library'),
        actions: [
          TextButton.icon(
            style: TextButton.styleFrom(foregroundColor: Colors.white),
            onPressed: () => context.push('/shelf'),
            icon: const Icon(PhosphorIconsRegular.bookmarksSimple, size: 20),
            label: const Text('My shelf'),
          ),
          const SizedBox(width: 8),
        ],
      ),
      body: FutureBuilder<List<LibraryItem>>(
        future: _current,
        builder: (context, snap) {
          final all = snap.data ?? const <LibraryItem>[];
          final ready = snap.connectionState == ConnectionState.done;
          final shown = [
            for (final i in all)
              if (_filter.fits(i) && _found(i)) i,
          ];
          return CenteredBody(
            maxWidth: 1100,
            child: Column(
              children: [
                _controls(all, ready && !snap.hasError),
                const Divider(height: 1, color: lineBlue),
                Expanded(
                  child: !ready
                      ? const Center(child: CircularProgressIndicator())
                      : snap.hasError
                      ? ErrorView(message: '${snap.error}', onRetry: _reload)
                      : _grid(shown, all.isEmpty),
                ),
              ],
            ),
          );
        },
      ),
    );
  }

  Widget _controls(List<LibraryItem> all, bool ready) => Padding(
    padding: const EdgeInsets.fromLTRB(16, 14, 16, 12),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        TextField(
          controller: _search,
          textInputAction: TextInputAction.search,
          onChanged: (_) => setState(() {}),
          decoration: InputDecoration(
            isDense: true,
            hintText: 'Search the library',
            prefixIcon: const Icon(PhosphorIconsRegular.magnifyingGlass),
            suffixIcon: _search.text.isEmpty
                ? null
                : IconButton(
                    tooltip: 'Clear search',
                    icon: const Icon(PhosphorIconsRegular.x, size: 18),
                    onPressed: () => setState(_search.clear),
                  ),
          ),
        ),
        const SizedBox(height: 12),
        Row(
          children: [
            Expanded(
              child: SegmentedButton<ItemKind>(
                showSelectedIcon: false,
                segments: const [
                  ButtonSegment(value: ItemKind.book, label: Text('Books')),
                  ButtonSegment(
                    value: ItemKind.pastPaper,
                    label: Text('Past papers', maxLines: 1),
                  ),
                ],
                selected: {_kind},
                onSelectionChanged: (s) => setState(() {
                  _kind = s.first;
                  _filter = const _Filter();
                }),
              ),
            ),
            const SizedBox(width: 10),
            OutlinedButton.icon(
              style: OutlinedButton.styleFrom(
                minimumSize: const Size(0, 44),
                padding: const EdgeInsets.symmetric(horizontal: 14),
              ),
              onPressed: ready ? () => _openFilter(all) : null,
              icon: const Icon(
                PhosphorIconsRegular.slidersHorizontal,
                size: 20,
              ),
              label: Text(
                _filter.count == 0 ? 'Filter' : 'Filter (${_filter.count})',
              ),
            ),
          ],
        ),
        if (_filter.count > 0) ...[
          const SizedBox(height: 10),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              if (_filter.grade != null)
                InputChip(
                  label: Text('Grade ${_filter.grade}'),
                  backgroundColor: brandLime,
                  onDeleted: () => setState(
                    () => _filter = _Filter(subject: _filter.subject),
                  ),
                ),
              if (_filter.subject != null)
                InputChip(
                  label: Text(_filter.subject!),
                  backgroundColor: brandLime,
                  onDeleted: () =>
                      setState(() => _filter = _Filter(grade: _filter.grade)),
                ),
            ],
          ),
        ],
      ],
    ),
  );

  Widget _grid(List<LibraryItem> shown, bool none) {
    final profile = context.watch<Session>().activeProfile;
    return RefreshIndicator(
      onRefresh: () async {
        _reload();
        await _current.catchError((_) => <LibraryItem>[]);
      },
      child: shown.isEmpty
          ? ListView(
              padding: const EdgeInsets.only(top: 64),
              children: [
                EmptyView(
                  icon: PhosphorIconsRegular.books,
                  message: none
                      ? 'No ${_noun}s here yet.'
                      : 'No ${_noun}s match. Try another class or word.',
                  action: none
                      ? null
                      : FilledButton(
                          onPressed: () => setState(() {
                            _search.clear();
                            _filter = const _Filter();
                          }),
                          child: Text('Show all ${_noun}s'),
                        ),
                ),
              ],
            )
          : CustomScrollView(
              slivers: [
                SliverPadding(
                  padding: const EdgeInsets.fromLTRB(16, 14, 16, 0),
                  sliver: SliverToBoxAdapter(
                    child: Text(
                      '${shown.length} $_noun${shown.length == 1 ? '' : 's'}',
                      style: const TextStyle(
                        color: muted,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ),
                ),
                SliverPadding(
                  padding: const EdgeInsets.fromLTRB(16, 12, 16, 32),
                  sliver: SliverGrid.builder(
                    gridDelegate:
                        const SliverGridDelegateWithMaxCrossAxisExtent(
                          maxCrossAxisExtent: 200,
                          mainAxisExtent: 288,
                          crossAxisSpacing: 14,
                          mainAxisSpacing: 14,
                        ),
                    itemCount: shown.length,
                    itemBuilder: (context, i) => PressScale(
                      child: _ItemCard(
                        item: shown[i],
                        onTap: () =>
                            showItemDetails(context, shown[i], profile),
                      ),
                    ),
                  ),
                ),
              ],
            ),
    );
  }
}

class _Filter {
  const _Filter({this.grade, this.subject});

  final String? grade;
  final String? subject;

  int get count => (grade == null ? 0 : 1) + (subject == null ? 0 : 1);

  bool fits(LibraryItem i) =>
      (grade == null || i.grade == grade) &&
      (subject == null || i.subject == subject);
}

/// Classes grouped by school stage, then subjects. Classes with nothing in them are greyed out.
class _FilterSheet extends StatefulWidget {
  const _FilterSheet({
    required this.items,
    required this.start,
    required this.noun,
    required this.mine,
  });

  final List<LibraryItem> items;
  final _Filter start;
  final String noun;
  final String? mine;

  @override
  State<_FilterSheet> createState() => _FilterSheetState();
}

class _FilterSheetState extends State<_FilterSheet> {
  late _Filter _f = widget.start;

  static const _stages = [
    ('Primary', 1, 6),
    ('Junior school', 7, 9),
    ('Senior school', 10, 12),
  ];

  int _count(_Filter f) => widget.items.where(f.fits).length;

  @override
  Widget build(BuildContext context) {
    final n = _count(_f);
    final subjects = {for (final i in widget.items) i.subject}.toList()..sort();
    return SafeArea(
      child: ConstrainedBox(
        constraints: BoxConstraints(
          maxHeight: MediaQuery.sizeOf(context).height * .8,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 0, 8, 0),
              child: Row(
                children: [
                  Text('FILTER', style: displayStyle(28, color: brandNavy)),
                  const Spacer(),
                  TextButton(
                    onPressed: _f.count == 0
                        ? null
                        : () => setState(() => _f = const _Filter()),
                    child: const Text('Clear'),
                  ),
                ],
              ),
            ),
            Flexible(
              child: SingleChildScrollView(
                padding: const EdgeInsets.fromLTRB(20, 0, 20, 16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    for (final (name, from, to) in _stages)
                      _group(name, [
                        for (var g = from; g <= to; g++)
                          _chip(
                            'Grade $g',
                            _f.grade == '$g',
                            _Filter(grade: '$g', subject: _f.subject),
                            _Filter(subject: _f.subject),
                            mine: widget.mine == 'Grade $g',
                          ),
                      ]),
                    if (subjects.isNotEmpty)
                      _group('Subject', [
                        for (final s in subjects)
                          _chip(
                            s,
                            _f.subject == s,
                            _Filter(grade: _f.grade, subject: s),
                            _Filter(grade: _f.grade),
                          ),
                      ]),
                  ],
                ),
              ),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 8, 20, 16),
              child: FilledButton(
                onPressed: () => Navigator.pop(context, _f),
                child: Text('Show $n ${widget.noun}${n == 1 ? '' : 's'}'),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _group(String title, List<Widget> chips) => Padding(
    padding: const EdgeInsets.only(top: 16),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(title, style: Theme.of(context).textTheme.titleSmall),
        const SizedBox(height: 8),
        Wrap(spacing: 8, runSpacing: 8, children: chips),
      ],
    ),
  );

  Widget _chip(
    String label,
    bool on,
    _Filter pick,
    _Filter drop, {
    bool mine = false,
  }) => ChoiceChip(
    label: Text(mine ? '$label (yours)' : label),
    selected: on,
    showCheckmark: false,
    onSelected: on || _count(pick) > 0
        ? (_) => setState(() => _f = on ? drop : pick)
        : null,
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
