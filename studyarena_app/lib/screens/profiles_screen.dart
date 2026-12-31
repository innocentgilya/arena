import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import '../core/models.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/profile_avatar.dart';
import '../widgets/brand.dart';

/// "Who's studying?" One account can hold several learner profiles.
class ProfilesScreen extends StatefulWidget {
  const ProfilesScreen({super.key});

  @override
  State<ProfilesScreen> createState() => _ProfilesScreenState();
}

class _ProfilesScreenState extends State<ProfilesScreen> {
  bool _editing = false;

  @override
  void initState() {
    super.initState();
    // Pick up profiles or a subscription added on another device.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<Session>().refresh().catchError((_) {});
    });
  }

  Future<void> _open(Profile p) async {
    if (_editing) {
      context.push('/profiles/${p.id}/edit');
      return;
    }
    await context.read<Session>().selectProfile(p);
    if (mounted) context.go('/home');
  }

  @override
  Widget build(BuildContext context) {
    final session = context.watch<Session>();
    final user = session.user;
    final theme = Theme.of(context);
    final subscribed = user?.isSubscribed ?? false;
    // the Free plan has one profile
    final limit = user?.subscription?.plan.maxProfiles ?? 1;
    final canAdd = session.profiles.length < limit;

    return Scaffold(
      appBar: AppBar(
        title: const Logo(size: 22),
        actions: [
          if (session.profiles.isNotEmpty)
            TextButton(
              style: TextButton.styleFrom(foregroundColor: brandLime),
              onPressed: () => setState(() => _editing = !_editing),
              child: Text(_editing ? 'Done' : 'Manage'),
            ),
          IconButton(
            tooltip: 'Sign out',
            icon: const Icon(Icons.logout),
            onPressed: session.signOut,
          ),
        ],
      ),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  session.profiles.isEmpty
                      ? 'Create your first profile'
                      : "Who's studying?",
                  style: theme.textTheme.headlineSmall,
                ),
                const SizedBox(height: 24),
                if (!subscribed && session.profiles.isNotEmpty) ...[
                  _SubscribeBanner(onTap: () => context.push('/plans')),
                  const SizedBox(height: 24),
                ],
                Wrap(
                  spacing: 24,
                  runSpacing: 24,
                  alignment: WrapAlignment.center,
                  children: [
                    for (final p in session.profiles)
                      _ProfileTile(
                        label: p.name,
                        subtitle: p.grade,
                        editing: _editing,
                        avatar: ProfileAvatar(profile: p, radius: 44),
                        onTap: () => _open(p),
                      ),
                    if (canAdd)
                      _ProfileTile(
                        label: 'Add profile',
                        subtitle: '${session.profiles.length} of $limit',
                        avatar: CircleAvatar(
                          radius: 44,
                          backgroundColor:
                              theme.colorScheme.surfaceContainerHighest,
                          child: const Icon(Icons.add, size: 36),
                        ),
                        onTap: () => context.push('/profiles/new'),
                      ),
                  ],
                ),
                if (subscribed && !canAdd && session.profiles.isNotEmpty) ...[
                  const SizedBox(height: 24),
                  TextButton(
                    onPressed: () => context.push('/plans'),
                    child: Text(
                      'Your plan allows $limit profile(s). Upgrade for more.',
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _ProfileTile extends StatelessWidget {
  const _ProfileTile({
    required this.label,
    required this.avatar,
    required this.onTap,
    this.subtitle,
    this.editing = false,
  });

  final String label;
  final String? subtitle;
  final Widget avatar;
  final VoidCallback onTap;
  final bool editing;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      borderRadius: BorderRadius.circular(16),
      onTap: onTap,
      child: SizedBox(
        width: 120,
        child: Padding(
          padding: const EdgeInsets.all(8),
          child: Column(
            children: [
              Stack(
                children: [
                  avatar,
                  if (editing)
                    const Positioned(
                      right: 0,
                      bottom: 0,
                      child: CircleAvatar(
                        radius: 14,
                        child: Icon(Icons.edit, size: 16),
                      ),
                    ),
                ],
              ),
              const SizedBox(height: 8),
              Text(
                label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: Theme.of(context).textTheme.titleMedium,
              ),
              if (subtitle != null)
                Text(subtitle!, style: Theme.of(context).textTheme.bodySmall),
            ],
          ),
        ),
      ),
    );
  }
}

class _SubscribeBanner extends StatelessWidget {
  const _SubscribeBanner({required this.onTap});

  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: 480),
      child: Card(
        color: scheme.secondaryContainer,
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            children: [
              Icon(
                Icons.workspace_premium,
                size: 40,
                color: scheme.onSecondaryContainer,
              ),
              const SizedBox(height: 8),
              const Text(
                'You are on the Free plan: level 1 of every topic, challenges and tournaments. A paid plan opens every level.',
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 12),
              FilledButton(onPressed: onTap, child: const Text('See plans')),
            ],
          ),
        ),
      ),
    );
  }
}
