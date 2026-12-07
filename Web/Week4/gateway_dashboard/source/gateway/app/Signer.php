<?php
/**
 * Request signing used between the operator console and the gateway.
 */
declare(strict_types=1);

namespace Gateway;

final class Signer
{
    /**
     * Signatures are valid for a short window to limit replay.
     */
    public const MAX_DRIFT = 300;

    /**
     * signature = base64url(HMAC_SHA256(ts . "\n" . path . "\n" . rawBody, secret))
     *
     * The body is hashed exactly as it arrived on the wire: the gateway does not
     * reformat JSON before validating, so the byte sequence sent by the client is
     * what counts.
     */
    public static function compute(string $path, string $body, string $ts, string $secret): string
    {
        $mac = hash_hmac('sha256', $ts . "\n" . $path . "\n" . $body, $secret, true);
        return rtrim(strtr(base64_encode($mac), '+/', '-_'), '=');
    }

    public static function validate(string $path, string $body, string $ts, string $sig): bool
    {
        if ($ts === '' || $sig === '' || !ctype_digit($ts)) {
            return false;
        }

        if (abs(time() - (int) $ts) > self::MAX_DRIFT) {
            return false;
        }

        $secret = cfg('gateway_secret');
        if ($secret === '') {
            return false;
        }

        return hash_equals(self::compute($path, $body, $ts, $secret), $sig);
    }
}
