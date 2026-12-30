import 'package:flutter/material.dart';
import '../core/theme.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../core/config.dart';
import '../core/session.dart';
import '../widgets/common.dart';

/// Sign in and sign up share one screen; [register] picks the mode.
class AuthScreen extends StatefulWidget {
  const AuthScreen({super.key, required this.register});

  final bool register;

  @override
  State<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends State<AuthScreen> {
  final _form = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _username = TextEditingController();
  final _password = TextEditingController();
  bool _busy = false;
  bool _hidePassword = true;
  String? _error;

  @override
  void dispose() {
    _email.dispose();
    _username.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    final session = context.read<Session>();
    try {
      if (widget.register) {
        await session.register(_email.text, _username.text, _password.text);
      } else {
        await session.signIn(_email.text, _password.text);
      }
      // The router redirects once the session is signed in.
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final register = widget.register;
    return Scaffold(
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: CenteredBody(
            maxWidth: 420,
            child: Form(
              key: _form,
              child: AutofillGroup(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const SizedBox(height: 32),
                    Text(
                      'StudyArena',
                      textAlign: TextAlign.center,
                      style: logoStyle(size: 30, color: deepBlue),
                    ),
                    Text(
                      'Read, study and expand your brain',
                      textAlign: TextAlign.center,
                      style: theme.textTheme.bodyMedium,
                    ),
                    const SizedBox(height: 32),
                    Text(
                      register ? 'Create your account' : 'Sign in',
                      style: theme.textTheme.titleLarge,
                    ),
                    const SizedBox(height: 16),
                    TextFormField(
                      controller: _email,
                      keyboardType: TextInputType.emailAddress,
                      autofillHints: const [AutofillHints.email],
                      decoration: const InputDecoration(labelText: 'Email'),
                      validator: (v) => v != null && v.contains('@')
                          ? null
                          : 'Enter a valid email',
                    ),
                    if (register) ...[
                      const SizedBox(height: 12),
                      TextFormField(
                        controller: _username,
                        autofillHints: const [AutofillHints.username],
                        decoration: const InputDecoration(
                          labelText: 'Your name',
                        ),
                        validator: (v) => v != null && v.trim().isNotEmpty
                            ? null
                            : 'Required',
                      ),
                    ],
                    const SizedBox(height: 12),
                    TextFormField(
                      controller: _password,
                      obscureText: _hidePassword,
                      autofillHints: [
                        register
                            ? AutofillHints.newPassword
                            : AutofillHints.password,
                      ],
                      decoration: InputDecoration(
                        labelText: 'Password',
                        suffixIcon: IconButton(
                          icon: Icon(
                            _hidePassword
                                ? Icons.visibility
                                : Icons.visibility_off,
                          ),
                          onPressed: () =>
                              setState(() => _hidePassword = !_hidePassword),
                        ),
                      ),
                      validator: (v) => v == null || v.isEmpty
                          ? 'Required'
                          : register && v.length < 8
                          ? 'Use at least 8 characters'
                          : null,
                      onFieldSubmitted: (_) => _submit(),
                    ),
                    if (register) ...[
                      const SizedBox(height: 12),
                      const _Agree(
                        text: 'I accept the terms of use and privacy policy.',
                        error: 'Please accept them to create an account',
                      ),
                      Wrap(
                        children: [
                          for (final (label, path) in const [
                            ('Read the terms', 'terms'),
                            ('Read the privacy policy', 'privacy'),
                          ])
                            TextButton(
                              onPressed: () => launchUrl(
                                Uri.parse('$apiBaseUrl/$path/'),
                                mode: LaunchMode.externalApplication,
                              ),
                              child: Text(label),
                            ),
                        ],
                      ),
                      const _Agree(
                        text:
                            'I am 18 or older, or my parent or guardian agrees to this account.',
                        error: 'If you are under 18, ask them first',
                      ),
                    ],
                    if (_error != null) ...[
                      const SizedBox(height: 12),
                      Text(
                        _error!,
                        style: TextStyle(color: theme.colorScheme.error),
                      ),
                    ],
                    const SizedBox(height: 20),
                    FilledButton(
                      onPressed: _busy ? null : _submit,
                      child: Padding(
                        padding: const EdgeInsets.symmetric(vertical: 12),
                        child: _busy
                            ? const SizedBox.square(
                                dimension: 20,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2,
                                ),
                              )
                            : Text(register ? 'Create account' : 'Sign in'),
                      ),
                    ),
                    const SizedBox(height: 12),
                    TextButton(
                      onPressed: () =>
                          context.go(register ? '/login' : '/register'),
                      child: Text(
                        register
                            ? 'Already have an account? Sign in'
                            : 'New to StudyArena? Create an account',
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// A box that must be ticked before the form can be sent.
class _Agree extends StatelessWidget {
  const _Agree({required this.text, required this.error});

  final String text;
  final String error;

  @override
  Widget build(BuildContext context) => FormField<bool>(
    initialValue: false,
    validator: (v) => v == true ? null : error,
    builder: (field) => CheckboxListTile(
      value: field.value,
      onChanged: field.didChange,
      controlAffinity: ListTileControlAffinity.leading,
      contentPadding: EdgeInsets.zero,
      title: Text(text, style: Theme.of(context).textTheme.bodyMedium),
      subtitle: field.hasError
          ? Text(
              field.errorText!,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            )
          : null,
    ),
  );
}
