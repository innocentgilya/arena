import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../core/api_client.dart';
import '../core/models.dart';
import '../core/session.dart';
import '../widgets/common.dart';
import '../widgets/brand.dart';

/// Subscription plans, paid through Paystack's hosted checkout.
///
/// Flow: the server creates the transaction and returns a checkout URL,
/// the app opens it in the browser, then asks the server to verify the
/// reference with Paystack. Only the server talks to Paystack's secret API.
class PlansScreen extends StatefulWidget {
  const PlansScreen({super.key});

  @override
  State<PlansScreen> createState() => _PlansScreenState();
}

class _PlansScreenState extends State<PlansScreen> with WidgetsBindingObserver {
  late Future<List<Plan>> _plans;
  String? _pendingReference;
  int? _busyPlan;
  bool _verifying = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _plans = context.read<Session>().api.plans();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  /// Coming back from the checkout page: check quietly once.
  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed &&
        _pendingReference != null &&
        !_verifying) {
      _verify(quiet: true);
    }
  }

  Future<void> _subscribe(Plan plan) async {
    setState(() => _busyPlan = plan.id);
    try {
      final (reference, url) = await context.read<Session>().api.startPayment(
        plan.id,
      );
      setState(() => _pendingReference = reference);
      await launchUrl(Uri.parse(url), mode: LaunchMode.externalApplication);
    } catch (e) {
      if (mounted) showError(context, e);
    } finally {
      if (mounted) setState(() => _busyPlan = null);
    }
  }

  Future<void> _verify({bool quiet = false}) async {
    final session = context.read<Session>();
    setState(() => _verifying = true);
    try {
      final user = await session.api.verifyPayment(_pendingReference!);
      session.updateUser(user);
      if (!mounted) return;
      setState(() => _pendingReference = null);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            'You are subscribed to ${user.subscription?.plan.name ?? 'your plan'}!',
          ),
        ),
      );
      Navigator.of(context).maybePop();
    } on ApiException catch (e) {
      if (mounted && !quiet) showError(context, e);
    } finally {
      if (mounted) setState(() => _verifying = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final current = context.watch<Session>().user?.subscription;
    return Scaffold(
      appBar: AppBar(title: const ScreenTitle('Plans')),
      body: FutureBuilder<List<Plan>>(
        future: _plans,
        builder: (context, snap) {
          if (snap.connectionState != ConnectionState.done) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snap.hasError) {
            return ErrorView(
              message: '${snap.error}',
              onRetry: () =>
                  setState(() => _plans = context.read<Session>().api.plans()),
            );
          }
          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              if (current != null)
                Card(
                  child: ListTile(
                    leading: const Icon(Icons.verified),
                    title: Text('Current plan: ${current.plan.name}'),
                    subtitle: Text('Active until ${_date(current.validUntil)}'),
                  ),
                ),
              if (_pendingReference != null) _pendingCard(),
              const SizedBox(height: 8),
              Wrap(
                alignment: WrapAlignment.center,
                spacing: 16,
                runSpacing: 16,
                children: [for (final p in snap.data!) _planCard(p, current)],
              ),
            ],
          );
        },
      ),
    );
  }

  Widget _pendingCard() => Card(
    color: Theme.of(context).colorScheme.secondaryContainer,
    child: Padding(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Finish paying in the browser window, then come back and confirm.',
          ),
          const SizedBox(height: 12),
          FilledButton.icon(
            icon: _verifying
                ? const SizedBox.square(
                    dimension: 16,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : const Icon(Icons.check),
            label: const Text("I've paid"),
            onPressed: _verifying ? null : _verify,
          ),
        ],
      ),
    ),
  );

  Widget _planCard(Plan p, Subscription? current) {
    final text = Theme.of(context).textTheme;
    final isCurrent = current?.plan.id == p.id;
    return SizedBox(
      width: 300,
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(p.name, style: text.titleLarge),
              const SizedBox(height: 4),
              Text(
                'KSh ${p.price.toStringAsFixed(0)} / ${p.durationDays} days',
                style: text.headlineSmall,
              ),
              const SizedBox(height: 12),
              if (p.description.isNotEmpty) ...[
                Text(p.description),
                const SizedBox(height: 12),
              ],
              _feature(
                '${p.maxProfiles} learner profile${p.maxProfiles == 1 ? '' : 's'}',
              ),
              _feature('${p.maxDevices} device${p.maxDevices == 1 ? '' : 's'}'),
              _feature('All books and past papers'),
              const SizedBox(height: 16),
              SizedBox(
                width: double.infinity,
                child: FilledButton(
                  onPressed: _busyPlan != null ? null : () => _subscribe(p),
                  child: _busyPlan == p.id
                      ? const SizedBox.square(
                          dimension: 18,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : Text(isCurrent ? 'Renew' : 'Choose ${p.name}'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _feature(String text) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 2),
    child: Row(
      children: [
        const Icon(Icons.check_circle_outline, size: 18),
        const SizedBox(width: 8),
        Expanded(child: Text(text)),
      ],
    ),
  );

  static String _date(DateTime d) =>
      '${d.day.toString().padLeft(2, '0')}/${d.month.toString().padLeft(2, '0')}/${d.year}';
}
