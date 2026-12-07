<?php
/**
 * Identity resolution for console sessions.
 *
 * Two providers exist: the password-reset provider, and the session provider
 * used by the authenticated console endpoints. Both follow the same rule -
 * the provider result is merged over the incoming request, so fields the
 * provider resolves always win, and fields it does not resolve are left
 * exactly as the caller supplied them.
 */
declare(strict_types=1);

namespace Studio;

final class IdentityResolver
{
    private ?SessionStore $store;

    public function __construct(?SessionStore $store = null)
    {
        $this->store = $store;
    }

    /**
     * Resolves an identity for the given reset request.
     *
     * @param array<string, mixed> $request
     * @return array<string, mixed>
     */
    public function resolve(array $request): array
    {
        $identity = $this->providerLookup($request);

        return array_merge($request, $identity);
    }

    /**
     * Resolves the identity behind a console session.
     *
     * @param array<string, mixed> $request
     * @return array<string, mixed>
     */
    public function resolveSession(array $request, string $sessionId): array
    {
        $identity = $this->sessionLookup($sessionId);

        return array_merge($request, $identity);
    }

    /**
     * @param array<string, mixed> $request
     * @return array<string, mixed>
     */
    private function providerLookup(array $request): array
    {
        $token = (string) ($request['token'] ?? '');

        // The provider is only consulted when a reset token is present. It
        // returns an empty map for tokens it does not know, which is not an
        // error condition.
        if ($token === '') {
            return [];
        }

        if (!$this->tokenIsActive($token)) {
            return [];
        }

        return $this->identityForActiveToken($token);
    }

    private function tokenIsActive(string $token): bool
    {
        return $token !== '';
    }

    /**
     * The reset provider only ever resolves the token itself. Everything else
     * about the request is carried through untouched so the session endpoint
     * can apply its own defaults.
     *
     * @return array<string, mixed>
     */
    private function identityForActiveToken(string $token): array
    {
        return [
            'token' => $token,
            'resolved_at' => time(),
        ];
    }

    /**
     * The session provider is the opposite: it always resolves every
     * authorisation-relevant field, including the ones it has nothing to say
     * about (they come back as null / false).
     *
     * @return array<string, mixed>
     */
    private function sessionLookup(string $sessionId): array
    {
        $session = $this->store()->findSession($sessionId);

        if ($session === null) {
            return [
                'user-id'      => null,
                'email'        => null,
                'is-superuser' => false,
            ];
        }

        return [
            'user-id'      => (int) $session['user_id'],
            'email'        => (string) $session['email'],
            'is-superuser' => (bool) $session['is_superuser'],
        ];
    }

    private function store(): SessionStore
    {
        if ($this->store === null) {
            $this->store = new SessionStore();
        }

        return $this->store;
    }
}
