<?php
/**
 * Datasource endpoints for the operator console.
 *
 * Operators attach reporting databases from the console. Before a datasource
 * is saved the shell asks this service to open a connection to the host it is
 * about to store, so a typo is caught in the UI instead of at the first query.
 */
declare(strict_types=1);

namespace Studio;

final class DatasourceEndpoint
{
    private IdentityResolver $resolver;

    public function __construct(?IdentityResolver $resolver = null)
    {
        $this->resolver = $resolver ?? new IdentityResolver();
    }

    /**
     * Probes a candidate datasource host and reports what came back.
     *
     * @param array<string, mixed> $payload
     */
    public function test(array $payload): void
    {
        $sessionId = (string) ($_SERVER['HTTP_X_METABASE_SESSION'] ?? '');
        $identity  = $this->resolver->resolveSession($payload, $sessionId);

        if (!($identity['is-superuser'] ?? false)) {
            $this->fail(403, 'An administrator session is required to probe datasources.');
            return;
        }

        $host = (string) ($payload['host'] ?? '');
        $port = (int) ($payload['port'] ?? 0);
        $path = (string) ($payload['path'] ?? '/');

        if (!preg_match('/^[A-Za-z0-9][A-Za-z0-9._-]*$/', $host) || $port < 1 || $port > 65535) {
            $this->fail(400, 'host must be a plain hostname and port must be 1-65535.');
            return;
        }

        if ($path === '') {
            $path = '/';
        }

        if ($path[0] !== '/' || strpos($path, '..') !== false) {
            $this->fail(400, 'path must be an absolute path without traversal sequences.');
            return;
        }

        $url = sprintf('http://%s:%d%s', $host, $port, $path);

        $result = $this->probe($url);

        $this->ok([
            'target' => $url,
            'ok'     => $result['status'] > 0,
            'status' => $result['status'],
            'body'   => $result['body'],
            'error'  => $result['error'],
        ]);
    }

    /**
     * @return array{status: int, body: string, error: string}
     */
    private function probe(string $url): array
    {
        $ch = curl_init($url);

        $options = [
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_HEADER         => false,
            CURLOPT_FOLLOWLOCATION => false,
            CURLOPT_CONNECTTIMEOUT => 5,
            CURLOPT_TIMEOUT        => 10,
            CURLOPT_USERAGENT      => 'studio-api/datasource-probe',
        ];

        // The console only ever talks to reporting databases over plain HTTP,
        // so no other scheme is allowed to leave this process.
        if (defined('CURLOPT_PROTOCOLS') && defined('CURLPROTO_HTTP')) {
            $options[CURLOPT_PROTOCOLS] = CURLPROTO_HTTP;
        }

        curl_setopt_array($ch, $options);

        $body   = curl_exec($ch);
        $status = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
        $error  = curl_error($ch);
        curl_close($ch);

        if ($body === false) {
            return ['status' => 0, 'body' => '', 'error' => $error];
        }

        return [
            'status' => $status,
            'body'   => substr((string) $body, 0, 4096),
            'error'  => '',
        ];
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
        echo json_encode(['errors' => ['datasource' => $message]]);
    }
}
