import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:provider/provider.dart';

import '../core/session.dart';
import '../core/theme.dart';
import 'brand.dart';
import 'profile_avatar.dart';

class _Destination {
  const _Destination(this.path, this.label, this.icon, this.selectedIcon);

  final String path;
  final String label;
  final IconData icon;
  final IconData selectedIcon;
}

const _destinations = [
  _Destination(
    '/home',
    'Home',
    PhosphorIconsRegular.house,
    PhosphorIconsFill.house,
  ),
  _Destination(
    '/learn',
    'Learn',
    PhosphorIconsRegular.path,
    PhosphorIconsFill.path,
  ),
  _Destination(
    '/exams',
    'Exams',
    PhosphorIconsRegular.exam,
    PhosphorIconsFill.exam,
  ),
  _Destination(
    '/compete',
    'Compete',
    PhosphorIconsRegular.ranking,
    PhosphorIconsFill.ranking,
  ),
  _Destination(
    '/library',
    'Library',
    PhosphorIconsRegular.books,
    PhosphorIconsFill.books,
  ),
];

/// The same five places everywhere: along the bottom on phones, down the side on tablets.
/// Trophies, Community and Tournaments open from Compete and from the account screen.
class AdaptiveShell extends StatelessWidget {
  const AdaptiveShell({super.key, required this.location, required this.child});

  final String location;
  final Widget child;

  int get _index {
    if (location.startsWith('/trophies') || location.startsWith('/community')) {
      return _destinations.indexWhere((d) => d.path == '/compete');
    }
    final i = _destinations.indexWhere((d) => location.startsWith(d.path));
    return i < 0 ? 0 : i;
  }

  @override
  Widget build(BuildContext context) {
    void open(int i) => context.go(_destinations[i].path);

    if (MediaQuery.sizeOf(context).width < Breakpoints.medium) {
      return Scaffold(
        body: Column(
          children: [
            Expanded(child: child),
            const OfflineNote(),
          ],
        ),
        bottomNavigationBar: NavigationBar(
          selectedIndex: _index,
          onDestinationSelected: open,
          destinations: [
            for (final d in _destinations)
              NavigationDestination(
                icon: Icon(d.icon),
                selectedIcon: Icon(d.selectedIcon),
                label: d.label,
              ),
          ],
        ),
      );
    }

    final profile = context.watch<Session>().activeProfile;
    return Scaffold(
      body: Row(
        children: [
          NavigationRail(
            selectedIndex: _index,
            onDestinationSelected: open,
            labelType: NavigationRailLabelType.all,
            leading: const Padding(
              padding: EdgeInsets.only(top: 12, bottom: 16),
              child: Fan(width: 52),
            ),
            trailing: profile == null
                ? null
                : Expanded(
                    child: Align(
                      alignment: Alignment.bottomCenter,
                      child: Padding(
                        padding: const EdgeInsets.only(bottom: 16),
                        child: Tooltip(
                          message: 'Your account',
                          child: InkWell(
                            customBorder: const CircleBorder(),
                            onTap: () => context.push('/account'),
                            child: ProfileAvatar(profile: profile, radius: 20),
                          ),
                        ),
                      ),
                    ),
                  ),
            destinations: [
              for (final d in _destinations)
                NavigationRailDestination(
                  icon: Icon(d.icon),
                  selectedIcon: Icon(d.selectedIcon),
                  label: Text(d.label),
                  padding: const EdgeInsets.symmetric(vertical: 4),
                ),
            ],
          ),
          Expanded(
            child: Column(
              children: [
                Expanded(child: child),
                const OfflineNote(),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// One quiet line while there is no internet, or while saved answers wait to be sent.
class OfflineNote extends StatelessWidget {
  const OfflineNote({super.key});

  @override
  Widget build(BuildContext context) {
    final session = context.watch<Session>();
    final n = session.unsent;
    if (!session.offline) return const SizedBox.shrink();
    return Semantics(
      liveRegion: true,
      child: Container(
        width: double.infinity,
        color: brandNavy,
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(
              PhosphorIconsRegular.wifiSlash,
              color: brandLime,
              size: 18,
            ),
            const SizedBox(width: 8),
            Flexible(
              child: Text(
                n == 0
                    ? 'No internet. You can still practise.'
                    : 'No internet. $n answer${n == 1 ? '' : 's'} saved on this phone.',
                style: const TextStyle(color: Colors.white),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
