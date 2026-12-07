<?php
/**
 * Request body policy.
 *
 * The gateway refuses request bodies containing statements the console never
 * needs to send. The list is matched against the raw body before it is handed
 * to the dashboard service.
 */
declare(strict_types=1);

namespace Gateway;

final class Filter
{
    private const BLOCKED = [
        'select',
        'union',
        'insert',
        'update',
        'delete',
        'drop',
        'sleep',
        'pg_sleep',
        'benchmark',
        'information_schema',
        '--',
        '/*',
    ];

    public static function blockedTerm(string $body): ?string
    {
        foreach (self::BLOCKED as $term) {
            if (strpos($body, $term) !== false) {
                return $term;
            }
        }

        return null;
    }
}