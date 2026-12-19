import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';
import 'package:syncfusion_flutter_pdfviewer/pdfviewer.dart';

import '../core/api_client.dart';
import '../core/models.dart';
import '../core/session.dart';
import '../widgets/common.dart';

/// Full-screen PDF reader. The PDF is fetched with the user's token,
/// so files are never exposed through a public link.
class ReaderScreen extends StatefulWidget {
  const ReaderScreen({super.key, required this.kind, required this.id});

  final ItemKind kind;
  final int id;

  @override
  State<ReaderScreen> createState() => _ReaderScreenState();
}

class _ReaderScreenState extends State<ReaderScreen> {
  final _viewer = PdfViewerController();
  late Future<(LibraryItem, Uint8List)> _doc;
  int _page = 1;
  int _pages = 0;
  String? _loadError;

  @override
  void initState() {
    super.initState();
    _doc = _load();
  }

  Future<(LibraryItem, Uint8List)> _load() async {
    final session = context.read<Session>();
    final item = await session.api.item(widget.kind, widget.id);
    final bytes = await session.api.pdf(item);
    final profile = session.activeProfile;
    if (item.kind == ItemKind.book && profile != null) {
      // Shows up under "Continue reading" on the shelf; failure is harmless.
      session.api.markReading(profile.id, item.id).catchError((_) {});
    }
    return (item, bytes);
  }

  @override
  void dispose() {
    _viewer.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<(LibraryItem, Uint8List)>(
      future: _doc,
      builder: (context, snap) {
        final title =
            snap.data?.$1.title ??
            (snap.hasError ? 'Could not open' : 'Opening…');
        return Scaffold(
          appBar: AppBar(
            title: Text(title, overflow: TextOverflow.ellipsis),
            actions: [
              if (snap.hasData && _pages > 0) ...[
                Center(child: Text('$_page / $_pages')),
                IconButton(
                  tooltip: 'Previous page',
                  icon: const Icon(Icons.keyboard_arrow_up),
                  onPressed: _viewer.previousPage,
                ),
                IconButton(
                  tooltip: 'Next page',
                  icon: const Icon(Icons.keyboard_arrow_down),
                  onPressed: _viewer.nextPage,
                ),
              ],
            ],
          ),
          body: switch (snap) {
            AsyncSnapshot(:final error?) => _errorBody(error),
            _ when _loadError != null => ErrorView(message: _loadError!),
            AsyncSnapshot(:final data?) => SfPdfViewer.memory(
              data.$2,
              controller: _viewer,
              canShowScrollHead: true,
              onDocumentLoadFailed: (d) => setState(
                () => _loadError =
                    'This document could not be opened.\n${d.description}',
              ),
              onDocumentLoaded: (d) =>
                  setState(() => _pages = d.document.pages.count),
              onPageChanged: (d) => setState(() => _page = d.newPageNumber),
            ),
            _ => const Center(child: CircularProgressIndicator()),
          },
        );
      },
    );
  }

  Widget _errorBody(Object error) {
    if (error is ApiException && error.isForbidden) {
      return EmptyView(
        icon: Icons.lock_outline,
        message: error.message,
        action: FilledButton(
          onPressed: () => context.push('/plans'),
          child: const Text('See plans'),
        ),
      );
    }
    return ErrorView(
      message: error.toString(),
      onRetry: () => setState(() => _doc = _load()),
    );
  }
}
