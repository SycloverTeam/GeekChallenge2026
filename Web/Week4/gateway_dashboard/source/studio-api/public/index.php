<?php
/**
 * studio-api - internal session service.
 *
 * Mirrors the identity/query plumbing the operator console relies on:
 * request maps are merged into resolved identity maps, and the query helper
 * understands a "raw" fragment escape hatch for expressions the builder cannot
 * express.
 */
declare(strict_types=1);

ini_set('display_errors', '0');
ini_set('log_errors', '1');
error_reporting(E_ALL);

require __DIR__ . '/app/bootstrap.php';

use Studio\DatasourceEndpoint;
use Studio\SessionEndpoint;

$path   = rtrim(parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/', '/');
$method = strtoupper($_SERVER['REQUEST_METHOD'] ?? 'GET');
if ($path === '') {
    $path = '/';
}

header('Server: studio');

$routes = [
    '/api/session/reset_password' => [SessionEndpoint::class, 'resetPassword'],
    '/api/session/password'       => [SessionEndpoint::class, 'updatePassword'],
    '/api/session/login'          => [SessionEndpoint::class, 'login'],
    '/api/datasource/test'        => [DatasourceEndpoint::class, 'test'],
];

if (!isset($routes[$path])) {
    header('Content-Type: application/json; charset=utf-8');
    http_response_code(404);
    echo json_encode(['error' => 'not found']);
    exit;
}

if ($method !== 'POST') {
    header('Content-Type: application/json; charset=utf-8');
    header('Allow: POST');
    http_response_code(405);
    echo json_encode(['error' => 'method not allowed']);
    exit;
}

$body = file_get_contents('php://input');
$payload = json_decode($body === false ? '' : $body, true);
if (!is_array($payload)) {
    header('Content-Type: application/json; charset=utf-8');
    http_response_code(400);
    echo json_encode(['error' => 'invalid request body']);
    exit;
}

[$endpointClass, $handler] = $routes[$path];
$endpoint = new $endpointClass();
$endpoint->$handler($payload);
