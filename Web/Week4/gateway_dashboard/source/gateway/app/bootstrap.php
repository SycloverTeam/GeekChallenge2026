<?php
/**
 * gateway_dashboard - bootstrap.
 */
declare(strict_types=1);

define('GATEWAY_ROOT', dirname(__DIR__));

/**
 * Minimal PSR-4 style autoloader for the Gateway namespace.
 */
spl_autoload_register(function (string $class): void {
    $prefix = 'Gateway\\';
    if (strncmp($class, $prefix, strlen($prefix)) !== 0) {
        return;
    }
    $relative = substr($class, strlen($prefix));
    $file = GATEWAY_ROOT . '/app/' . str_replace('\\', '/', $relative) . '.php';
    if (is_file($file)) {
        require $file;
    }
});

/**
 * Reads configuration from the process environment, falling back to the
 * local development file when present.
 */
function gateway_env(string $key, string $default = ''): string
{
    static $file = null;

    $value = getenv($key);
    if ($value !== false && $value !== '') {
        return $value;
    }

    if ($file === null) {
        $file = [];
        $envFile = GATEWAY_ROOT . '/public/.env';
        if (is_file($envFile)) {
            foreach (file($envFile, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) as $line) {
                if ($line === '' || $line[0] === '#' || strpos($line, '=') === false) {
                    continue;
                }
                [$k, $v] = explode('=', $line, 2);
                $file[trim($k)] = trim($v);
            }
        }
    }

    return $file[$key] ?? $default;
}

function cfg(string $key, string $default = ''): string
{
    $map = [
        'gateway_secret'     => gateway_env('GATEWAY_SECRET', ''),
        'dashboard_upstream' => gateway_env('DASHBOARD_UPSTREAM', 'http://dashboard:3000'),
    ];

    return $map[$key] ?? $default;
}
