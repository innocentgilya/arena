import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:provider/provider.dart';

import '../core/api_client.dart';
import '../core/models.dart';
import '../core/screen_guard.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/common.dart';

/// Reads a book or past paper one page at a time.
///
/// The server sends pictures of pages marked with the reader's email, never the PDF.
/// Pages stay in memory only, and screenshots are blocked while this screen is open.
class ReaderScreen extends StatefulWidget {
  const ReaderScreen({super.key, required this.kind, required this.id});

  final ItemKind kind;
  final int id;

  @override
  State<ReaderScreen> createState() => _ReaderScreenState();
}

class _ReaderScreenState extends State<ReaderScreen> {
  static const _keep = 8; // pages held in memory

  late Future<(LibraryItem, List<double>)> _doc;
  final _turn = PageController();
  final Map<int, Future<Uint8List>> _pages = {};
  int _page = 0;
  bool _zoomed = false;

  @override
  void initState() {
    super.initState();
    _doc = _load();
  }

  Future<(LibraryItem, List<double>)> _load() async {
    final session = context.read<Session>();
    await ScreenGuard.on(); // before anything can be seen
    final item = await session.api.item(widget.kind, widget.id);
    final shapes = await session.api.pages(item);
    final profile = session.activeProfile;
    if (item.kind == ItemKind.book && profile != null) {
      // Shows up under "Continue reading" on the shelf; failure is harmless.
      session.api.markReading(profile.id, item.id).ignore();
    }
    return (item, shapes);
  }

  Future<Uint8List> _picture(LibraryItem item, int i) {
    if (_pages.length > _keep) {
      _pages.removeWhere((k, _) => (k - i).abs() > _keep ~/ 2);
    }
    final session = context.read<Session>();
    return _pages[i] ??= session.api.page(
      item,
      i + 1,
      small: session.dataSaver,
    );
  }

  @override
  void dispose() {
    ScreenGuard.off().ignore();
    _turn.dispose();
    super.dispose();
  }

  Future<void> _goTo(int count) async {
    final box = TextEditingController(text: '${_page + 1}');
    final n = await showDialog<int>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Go to page'),
        content: TextField(
          controller: box,
          autofocus: true,
          keyboardType: TextInputType.number,
          decoration: InputDecoration(helperText: '1 to $count'),
          onSubmitted: (v) => Navigator.pop(context, int.tryParse(v)),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, int.tryParse(box.text)),
            child: const Text('Go'),
          ),
        ],
      ),
    );
    if (n != null && mounted) _turn.jumpToPage(n.clamp(1, count) - 1);
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<(LibraryItem, List<double>)>(
      future: _doc,
      builder: (context, snap) {
        final doc = snap.data;
        return Scaffold(
          backgroundColor: blueWash,
          appBar: AppBar(
            title: Text(
              doc?.$1.title ?? (snap.hasError ? 'Could not open' : 'Opening…'),
              overflow: TextOverflow.ellipsis,
            ),
          ),
          body: snap.hasError
              ? _errorBody(snap.error!)
              : doc == null
              ? const Center(child: CircularProgressIndicator())
              : PageView.builder(
                  controller: _turn,
                  // a zoomed page is dragged around, not turned
                  physics: _zoomed
                      ? const NeverScrollableScrollPhysics()
                      : null,
                  itemCount: doc.$2.length,
                  onPageChanged: (i) => setState(() {
                    _page = i;
                    _zoomed = false;
                  }),
                  itemBuilder: (context, i) => _BookPage(
                    key: ValueKey(i),
                    number: i + 1,
                    height: doc.$2[i],
                    picture: () => _picture(doc.$1, i),
                    onRetry: () => _pages.remove(i),
                    onZoom: (z) {
                      if (z != _zoomed) setState(() => _zoomed = z);
                    },
                  ),
                ),
          bottomNavigationBar: doc == null ? null : _bar(doc.$2.length),
        );
      },
    );
  }

  Widget _bar(int count) {
    void turn(int by) => _turn.animateToPage(
      _page + by,
      duration: const Duration(milliseconds: 200),
      curve: Curves.easeOut,
    );
    return Material(
      color: Colors.white,
      child: SafeArea(
        top: false,
        child: Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            IconButton(
              tooltip: 'Previous page',
              iconSize: 28,
              icon: const Icon(PhosphorIconsRegular.caretLeft),
              onPressed: _page == 0 ? null : () => turn(-1),
            ),
            TextButton(
              onPressed: () => _goTo(count),
              child: Text('Page ${_page + 1} of $count'),
            ),
            IconButton(
              tooltip: 'Next page',
              iconSize: 28,
              icon: const Icon(PhosphorIconsRegular.caretRight),
              onPressed: _page == count - 1 ? null : () => turn(1),
            ),
          ],
        ),
      ),
    );
  }

  Widget _errorBody(Object error) {
    if (error is ApiException && error.isForbidden) {
      return EmptyView(
        icon: PhosphorIconsRegular.lockSimple,
        message: error.message,
        action: FilledButton(
          onPressed: () => context.push('/plans'),
          child: const Text('Your plan'),
        ),
      );
    }
    return ErrorView(
      message: switch (error) {
        ApiException(isOffline: true) =>
          'Books need internet. They are never stored on the phone.',
        ApiException() => error.message,
        _ => 'This phone could not protect the book, so it stays closed.',
      },
      onRetry: () => setState(() {
        _doc = _load();
      }),
    );
  }
}

class _BookPage extends StatefulWidget {
  const _BookPage({
    super.key,
    required this.number,
    required this.height,
    required this.picture,
    required this.onRetry,
    required this.onZoom,
  });

  final int number;
  final double height;
  final Future<Uint8List> Function() picture;
  final VoidCallback onRetry;
  final ValueChanged<bool> onZoom;

  @override
  State<_BookPage> createState() => _BookPageState();
}

class _BookPageState extends State<_BookPage> {
  final _view = TransformationController();
  late Future<Uint8List> _picture = widget.picture();

  @override
  void dispose() {
    _view.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => InteractiveViewer(
    transformationController: _view,
    maxScale: 5,
    onInteractionEnd: (_) =>
        widget.onZoom(_view.value.getMaxScaleOnAxis() > 1.05),
    child: Center(
      child: Padding(
        padding: const EdgeInsets.all(8),
        child: AspectRatio(
          aspectRatio: 1 / widget.height,
          child: ColoredBox(
            color: Colors.white,
            child: FutureBuilder<Uint8List>(
              future: _picture,
              builder: (context, snap) => snap.hasError
                  ? ErrorView(
                      message: '${snap.error}',
                      onRetry: () => setState(() {
                        widget.onRetry();
                        _picture = widget.picture();
                      }),
                    )
                  : snap.hasData
                  ? Image.memory(
                      snap.data!,
                      fit: BoxFit.contain,
                      semanticLabel: 'Page ${widget.number}',
                    )
                  : const Center(child: CircularProgressIndicator()),
            ),
          ),
        ),
      ),
    ),
  );
}
