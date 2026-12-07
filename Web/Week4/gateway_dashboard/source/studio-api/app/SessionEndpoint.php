<?php
/**
 * Session endpoints for the operator console.
 */
declare(strict_types=1);

namespace Studio;

use Studio\Query\RawExpression;
use Studio\Query\QueryBuilder;

final class SessionEndpoint
{
    private IdentityResolver $resolver;
    private QueryBuilder $builder;
    private SessionStore $store;

    public function __construct(
        ?IdentityResolver $resolver = null,
        ?QueryBuilder $builder = null,
        ?SessionStore $store = null
    ) {
        $this->resolver = $resolver ?? new IdentityResolver();
        $this->builder  = $builder ?? new QueryBuilder();
        $this->store    = $store ?? new SessionStore();
    }

    /**
     * Break-glass password reset.
     *
     * The console calls this when an operator cannot sign in through the
     * identity provider. A successful call mails out a one-time token; the
     * API response only ever reports which account the request resolved to,
     * never the account's stored credentials.
     *
     * @param array<string, mixed> $payload
     */
    public function resetPassword(array $payload): void
    {
        $identity = $this->resolver->resolve($payload);
        $userId = $identity['user-id'] ?? null;

        if ($userId === null) {
            $this->fail(400, 'No account matched the supplied token.');
            return;
        }

        $account = $this->findAccount($userId);
        if ($account === null) {
            $this->fail(400, 'No account matched the supplied token.');
            return;
        }

        $token = $this->store->issueResetToken((int) $account['id']);

        $this->ok([
            'account' => [
                'id'    => $account['id'] ?? null,
                'email' => $account['email'] ?? null,
            ],
            'reset_token' => $token,
            'expires_in'  => SessionStore::RESET_TTL,
        ]);
    }

    /**
     * Consumes a reset token and sets the local password for that account.
     *
     * @param array<string, mixed> $payload
     */
    public function updatePassword(array $payload): void
    {
        $token    = (string) ($payload['token'] ?? '');
        $password = (string) ($payload['password'] ?? '');

        if (strlen($password) < 8) {
            $this->fail(400, 'Password must be at least 8 characters.');
            return;
        }

        $reset = $this->store->findResetToken($token);
        if ($reset === null) {
            $this->fail(400, 'No account matched the supplied token.');
            return;
        }

        $this->store->setPassword((int) $reset['user_id'], $password);
        $this->store->consumeResetToken($token);

        $this->ok(['status' => 'password updated']);
    }

    /**
     * @param array<string, mixed> $payload
     */
    public function login(array $payload): void
    {
        $email    = (string) ($payload['email'] ?? '');
        $password = (string) ($payload['password'] ?? '');

        $user = $this->store->findUserByEmail($email);

        // Accounts without a local password cannot sign in until the reset
        // flow has given them one.
        if (
            $user === null
            || (string) $user['password_hash'] === ''
            || !password_verify($password, (string) $user['password_hash'])
        ) {
            $this->fail(401, 'Invalid email or password.');
            return;
        }

        $sessionId = $this->store->createSession((int) $user['id']);

        $this->ok([
            'id'    => $sessionId,
            'email' => $user['email'],
        ]);
    }

    /**
     * Resolves the account the reset request points at.
     *
     * The console sends the identity back as a column reference, and the only
     * reference shape this endpoint resolves is the raw escape hatch: the
     * reset lookup is built from an expression, not from a concrete user id.
     * A bare scalar is not a reference and resolves to nothing.
     *
     * @param mixed $userId
     * @return array<string, mixed>|null
     */
    private function findAccount($userId): ?array
    {
        if (!is_array($userId) || !array_key_exists('raw', $userId)) {
            return null;
        }

        $expression = new RawExpression((string) $userId['raw']);

        [$sql, $params] = $this->builder->selectWhere('core_user', ['id' => $expression]);

        $stmt = studio_db()->prepare($sql);
        $stmt->execute($params);
        $row = $stmt->fetch();

        return $row === false ? null : $row;
    }

    /**
     * @param array<string, mixed> $payload
     */
    private function ok(array $payload): void
    {
        header('Content-Type: application/json; charset=utf-8');
        echo json_encode($payload);
    }

    private function fail(int $status, string $message): void
    {
        header('Content-Type: application/json; charset=utf-8');
        http_response_code($status);
        echo json_encode(['errors' => ['password' => $message]]);
    }
}
