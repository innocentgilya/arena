import 'package:flutter/material.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:provider/provider.dart';

import '../core/learning_models.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/motion.dart';
import '../widgets/celebration.dart';
import '../widgets/common.dart';
import '../widgets/compete_widgets.dart';
import '../widgets/brand.dart';

/// Every trophy: earned ones in colour, the rest with progress.
class TrophiesScreen extends StatefulWidget {
  const TrophiesScreen({super.key});

  @override
  State<TrophiesScreen> createState() => _TrophiesScreenState();
}

class _TrophiesScreenState extends State<TrophiesScreen> {
  late Future<TrophyCase> _case;

  @override
  void initState() {
    super.initState();
    _load();
  }

  void _load() {
    final session = context.read<Session>();
    setState(() {
      _case = session.api.trophies(session.activeProfile!.id).then((c) {
        if (c.celebrations.isNotEmpty && mounted) {
          WidgetsBinding.instance.addPostFrameCallback((_) {
            if (mounted) showCelebrations(context, c.celebrations);
          });
        }
        return c;
      });
    });
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: const ScreenTitle('Trophies')),
      body: FutureBuilder<TrophyCase>(
        future: _case,
        builder: (context, snap) {
          if (snap.hasError) {
            return ErrorView(message: '${snap.error}', onRetry: _load);
          }
          if (!snap.hasData) {
            return const Center(child: CircularProgressIndicator());
          }
          final tc = snap.data!;
          final groups = <String, List<Trophy>>{};
          for (final t in tc.trophies) {
            groups.putIfAbsent(t.group, () => []).add(t);
          }
          return CenteredBody(
            maxWidth: 1100,
            child: CustomScrollView(
              slivers: [
                SliverPadding(
                  padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
                  sliver: SliverToBoxAdapter(
                    child: _Header(earned: tc.earned, total: tc.total),
                  ),
                ),
                for (final entry in groups.entries) ...[
                  SliverPadding(
                    padding: const EdgeInsets.fromLTRB(16, 18, 16, 10),
                    sliver: SliverToBoxAdapter(
                      child: Text(entry.key, style: text.titleMedium),
                    ),
                  ),
                  SliverPadding(
                    padding: const EdgeInsets.symmetric(horizontal: 16),
                    sliver: SliverGrid.builder(
                      gridDelegate:
                          const SliverGridDelegateWithMaxCrossAxisExtent(
                            maxCrossAxisExtent: 210,
                            mainAxisExtent: 214,
                            crossAxisSpacing: 12,
                            mainAxisSpacing: 12,
                          ),
                      itemCount: entry.value.length,
                      itemBuilder: (_, i) => FadeSlideIn(
                        index: i,
                        child: _TrophyCard(trophy: entry.value[i]),
                      ),
                    ),
                  ),
                ],
                const SliverToBoxAdapter(child: SizedBox(height: 32)),
              ],
            ),
          );
        },
      ),
    );
  }
}

class _Header extends StatelessWidget {
  const _Header({required this.earned, required this.total});

  final int earned;
  final int total;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Card(
      clipBehavior: Clip.antiAlias,
      child: Ink(
        decoration: const BoxDecoration(gradient: deepGradient),
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Row(
            children: [
              Container(
                width: 72,
                height: 72,
                decoration: BoxDecoration(
                  color: glass,
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(color: glassLine),
                ),
                child: const Icon(
                  PhosphorIconsFill.trophy,
                  color: Color(0xFFFFD45C),
                  size: 40,
                ),
              ),
              const SizedBox(width: 16),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'YOUR COLLECTION',
                      style: text.labelSmall?.copyWith(
                        color: brandLime,
                        letterSpacing: 1.4,
                      ),
                    ),
                    Text(
                      '$earned of $total trophies',
                      style: text.headlineSmall?.copyWith(
                        color: Colors.white,
                        fontWeight: FontWeight.w900,
                      ),
                    ),
                    const SizedBox(height: 10),
                    ClipRRect(
                      borderRadius: BorderRadius.circular(99),
                      child: LinearProgressIndicator(
                        value: total == 0 ? 0 : earned / total,
                        minHeight: 10,
                        backgroundColor: Colors.white24,
                        color: const Color(0xFFFFD45C),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _TrophyCard extends StatelessWidget {
  const _TrophyCard({required this.trophy});

  final Trophy trophy;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final t = trophy;
    return Card(
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(12, 16, 12, 12),
        child: Column(
          children: [
            TrophyBadge(trophy: t, size: 64),
            const SizedBox(height: 10),
            Text(
              t.name,
              textAlign: TextAlign.center,
              style: text.titleSmall?.copyWith(
                fontWeight: FontWeight.w800,
                color: t.earned
                    ? null
                    : Theme.of(context).colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 4),
            Expanded(
              child: Text(
                t.description,
                textAlign: TextAlign.center,
                maxLines: 3,
                overflow: TextOverflow.ellipsis,
                style: text.bodySmall,
              ),
            ),
            if (t.earned)
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  const Icon(
                    PhosphorIconsFill.checkCircle,
                    color: successGreen,
                    size: 16,
                  ),
                  const SizedBox(width: 4),
                  Text(
                    'Earned',
                    style: text.labelMedium?.copyWith(color: successGreen),
                  ),
                ],
              )
            else if (t.target > 1) ...[
              ClipRRect(
                borderRadius: BorderRadius.circular(99),
                child: LinearProgressIndicator(value: t.fill, minHeight: 6),
              ),
              const SizedBox(height: 4),
              Text('${t.progress ?? 0} / ${t.target}', style: text.labelSmall),
            ],
          ],
        ),
      ),
    );
  }
}
