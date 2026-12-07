<?php
/**
 * Forwards an authorised request to the internal dashboard service and relays
 * the response back to the caller.
 */
declare(strict_types=1);

namespace Gateway;

final class Upstream
{
    private string $baseUrl;

    public function __construct(string $baseUrl)
    {
        $this->baseUrl = rtrim($baseUrl, '/');
    }

    public function forward(string $method, string $path, string $body): void
    {
        $url = $this->baseUrl . $path;

        $headers = ['Content-Type: application/json'];
        foreach (['HTTP_X_METABASE_SESSION', 'HTTP_COOKIE', 'HTTP_ACCEPT'] as $serverKey) {
            if (!empty($_SERVER[$serverKey])) {
                $name = str_replace('_', '-', substr($serverKey, 5));
                $headers[] = $name . ': ' . $_SERVER[$serverKey];
            }
        }

        $ch = curl_init($url);
        curl_setopt_array($ch, [
            CURLOPT_CUSTOMREQUEST  => $method,
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_HEADER         => true,
            CURLOPT_HTTPHEADER     => $headers,
            CURLOPT_TIMEOUT        => 120,
            CURLOPT_CONNECTTIMEOUT => 10,
        ]);

        if ($body !== '') {
            curl_setopt($ch, CURLOPT_POSTFIELDS, $body);
        }

        $response = curl_exec($ch);
        if ($response === false) {
            $this->emit(502, ['error' => 'dashboard unreachable']);
            return;
        }

        $headerSize = (int) curl_getinfo($ch, CURLINFO_HEADER_SIZE);
        $status     = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
        $rawHeaders = substr($response, 0, $headerSize);
        $payload    = substr($response, $headerSize);
        curl_close($ch);

        $contentType = 'application/json';
        foreach (preg_split('/\r\n/', $rawHeaders) ?: [] as $line) {
            if (stripos($line, 'content-type:') === 0) {
                $contentType = trim(substr($line, strlen('content-type:')));
            }
        }

        http_response_code($status);
        header('Content-Type: ' . $contentType);
        echo $payload;
    }

    /**
     * @param array<string, mixed> $payload
     */
    private function emit(int $status, array $payload): void
    {
        http_response_code($status);
        header('Content-Type: application/json; charset=utf-8');
        echo json_encode($payload);
    }
}
