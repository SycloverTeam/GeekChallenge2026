<?php
/**
 * Persistence for console identities, password resets and sessions.
 */
declare(strict_types=1);

namespace Studio;

final class SessionStore
{
    /** Password reset tokens are valid for fifteen minutes. */
    public const RESET_TTL = 900;

    /** Sessions live for twelve hours. */
    public const SESSION_TTL = 43200;

    /**
     * @return array<string, mixed>|null
     */
    public function findUser(int $id): ?array
    {
        $stmt = studio_db()->prepare(
            'SELECT id, email, display_name, is_superuser, is_active, password_hash'
            . ' FROM core_user WHERE id = :id'
        );
        $stmt->execute(['id' => $id]);
        $row = $stmt->fetch();

        return $row === false ? null : $row;
    }

    /**
     * @return array<string, mixed>|null
     */
    public function findUserByEmail(string $email): ?array
    {
        if ($email === '') {
            return null;
        }

        $stmt = studio_db()->prepare(
            'SELECT id, email, display_name, is_superuser, is_active, password_hash'
            . ' FROM core_user WHERE email = :email'
        );
        $stmt->execute(['email' => $email]);
        $row = $stmt->fetch();

        return $row === false ? null : $row;
    }

    /**
     * Hands out a single-use reset token for the given account.
     */
    public function issueResetToken(int $userId): string
    {
        $token = bin2hex(random_bytes(24));

        $stmt = studio_db()->prepare(
            'INSERT INTO password_reset (token, user_id, created_at)'
            . ' VALUES (:token, :user_id, :created_at)'
        );
        $stmt->execute([
            'token'      => $token,
            'user_id'    => $userId,
            'created_at' => time(),
        ]);

        return $token;
    }

    /**
     * @return array<string, mixed>|null
     */
    public function findResetToken(string $token): ?array
    {
        if ($token === '') {
            return null;
        }

        $stmt = studio_db()->prepare(
            'SELECT token, user_id, created_at FROM password_reset'
            . ' WHERE token = :token AND used_at IS NULL AND created_at > :cutoff'
        );
        $stmt->execute([
            'token'  => $token,
            'cutoff' => time() - self::RESET_TTL,
        ]);
        $row = $stmt->fetch();

        return $row === false ? null : $row;
    }

    public function consumeResetToken(string $token): void
    {
        $stmt = studio_db()->prepare(
            'UPDATE password_reset SET used_at = :now WHERE token = :token'
        );
        $stmt->execute(['now' => time(), 'token' => $token]);
    }

    public function setPassword(int $userId, string $password): void
    {
        $stmt = studio_db()->prepare(
            'UPDATE core_user SET password_hash = :hash WHERE id = :id'
        );
        $stmt->execute([
            'hash' => password_hash($password, PASSWORD_BCRYPT),
            'id'   => $userId,
        ]);
    }

    public function createSession(int $userId): string
    {
        $sessionId = bin2hex(random_bytes(24));
        $now       = time();

        $stmt = studio_db()->prepare(
            'INSERT INTO core_session (id, user_id, created_at, expires_at)'
            . ' VALUES (:id, :user_id, :created_at, :expires_at)'
        );
        $stmt->execute([
            'id'         => $sessionId,
            'user_id'    => $userId,
            'created_at' => $now,
            'expires_at' => $now + self::SESSION_TTL,
        ]);

        return $sessionId;
    }

    /**
     * @return array<string, mixed>|null
     */
    public function findSession(string $sessionId): ?array
    {
        if ($sessionId === '') {
            return null;
        }

        $stmt = studio_db()->prepare(
            'SELECT s.id, s.user_id, s.expires_at, u.email, u.is_superuser, u.is_active'
            . ' FROM core_session s JOIN core_user u ON u.id = s.user_id'
            . ' WHERE s.id = :id AND s.expires_at > :now'
        );
        $stmt->execute(['id' => $sessionId, 'now' => time()]);
        $row = $stmt->fetch();

        if ($row === false || !(bool) $row['is_active']) {
            return null;
        }

        return $row;
    }
}
