<?php
/**
 * studio-api bootstrap.
 */
declare(strict_types=1);

define('STUDIO_ROOT', dirname(__DIR__));

spl_autoload_register(function (string $class): void {
    $prefix = 'Studio\\';
    if (strncmp($class, $prefix, strlen($prefix)) !== 0) {
        return;
    }
    $relative = substr($class, strlen($prefix));
    $file = STUDIO_ROOT . '/app/' . str_replace('\\', '/', $relative) . '.php';
    if (is_file($file)) {
        require $file;
    }
});

/**
 * Configuration comes from the process environment, with a local file fallback
 * for development checkouts.
 */
function studio_env(string $key, string $default = ''): string
{
    static $file = null;

    $value = getenv($key);
    if ($value !== false && $value !== '') {
        return $value;
    }

    if ($file === null) {
        $file = [];
        $envFile = STUDIO_ROOT . '/public/.env';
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

function studio_config(): array
{
    return [
        'host'     => studio_env('APP_DB_HOST', 'pg-app'),
        'port'     => (int) studio_env('APP_DB_PORT', '5432'),
        'name'     => studio_env('APP_DB_NAME', 'console'),
        'user'     => studio_env('APP_DB_USER', 'console'),
        'password' => studio_env('APP_DB_PASS', 'console_pw_2026'),
    ];
}

function studio_db(): \PDO
{
    static $pdo = null;
    if ($pdo instanceof \PDO) {
        return $pdo;
    }

    $cfg = studio_config();
    $dsn = sprintf(
        'pgsql:host=%s;port=%d;dbname=%s',
        $cfg['host'],
        $cfg['port'],
        $cfg['name']
    );

    $pdo = new \PDO($dsn, $cfg['user'], $cfg['password'], [
        \PDO::ATTR_ERRMODE            => \PDO::ERRMODE_EXCEPTION,
        \PDO::ATTR_DEFAULT_FETCH_MODE => \PDO::FETCH_ASSOC,
        \PDO::ATTR_EMULATE_PREPARES   => false,
    ]);

    return $pdo;
}
