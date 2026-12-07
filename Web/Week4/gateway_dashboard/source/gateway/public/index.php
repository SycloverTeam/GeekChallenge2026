<?php
/**
 * gateway_dashboard - access gateway front controller.
 *
 * The gateway is the only service published to operators. It validates the
 * internal request signature and forwards a small set of console paths to the
 * internal dashboard service.
 */
declare(strict_types=1);

ini_set('display_errors', '0');
ini_set('log_errors', '1');
error_reporting(E_ALL);

require __DIR__ . '/app/bootstrap.php';

use Gateway\Filter;
use Gateway\Signer;
use Gateway\Upstream;

$path = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';
$path = rtrim($path, '/');
if ($path === '') {
    $path = '/';
}

$method = strtoupper($_SERVER['REQUEST_METHOD'] ?? 'GET');
$body   = file_get_contents('php://input');
if ($body === false) {
    $body = '';
}

header('Server: gateway');

// Public surface: the operator console shell.
if ($path === '/' || $path === '/index') {
    require __DIR__ . '/views/console.php';
    exit;
}

// Static assets for the shell.
if (strpos($path, '/static/') === 0) {
    $asset = __DIR__ . $path;
    if (is_file($asset)) {
        $types = [
            'css' => 'text/css',
            'js'  => 'application/javascript',
        ];
        $ext = strtolower(pathinfo($asset, PATHINFO_EXTENSION));
        header('Content-Type: ' . ($types[$ext] ?? 'application/octet-stream') . '; charset=utf-8');
        readfile($asset);
        exit;
    }
    http_response_code(404);
    exit;
}

// Everything else is API surface and must carry a valid internal signature.
if (strpos($path, '/api/') !== 0) {
    header('Content-Type: application/json; charset=utf-8');
    http_response_code(404);
    echo json_encode(['error' => 'not found']);
    exit;
}

$ts  = (string) ($_SERVER['HTTP_X_GATEWAY_TS'] ?? '');
$sig = (string) ($_SERVER['HTTP_X_GATEWAY_SIGN'] ?? '');

if (!Signer::validate($path, $body, $ts, $sig)) {
    header('Content-Type: application/json; charset=utf-8');
    http_response_code(403);
    echo json_encode(['error' => 'invalid gateway signature']);
    exit;
}

$blocked = Filter::blockedTerm($body);
if ($blocked !== null) {
    header('Content-Type: application/json; charset=utf-8');
    http_response_code(422);
    echo json_encode(['error' => 'request rejected by gateway policy', 'term' => $blocked]);
    exit;
}

$upstream = new Upstream(cfg('dashboard_upstream'));
$upstream->forward($method, $path, $body);
