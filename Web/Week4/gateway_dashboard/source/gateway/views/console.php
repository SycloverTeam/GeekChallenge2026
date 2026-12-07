<?php
/**
 * Operator console shell served by the gateway.
 */
declare(strict_types=1);

/**
 * Console routes this shell is allowed to call. Kept next to the view so the
 * shell and the deployment notes do not drift apart; every call still has to
 * carry a valid gateway signature.
 */
$consoleRoutes = [
    ['POST', '/api/session/login', 'Sign in and receive a console session id.'],
    ['POST', '/api/session/reset_password', 'Break-glass reset: issue a one-time token for the account.'],
    ['POST', '/api/session/password', 'Consume a reset token and set a local password.'],
    ['POST', '/api/datasource/test', 'Probe a candidate datasource host before saving it (admin).'],
];

/**
 * Request bodies the console sends. The account reference travels as a
 * structured column reference, and the raw escape hatch is what the identity
 * pipeline uses when it already resolved a value during an earlier hop.
 */
$consoleExamples = <<<'TXT'
POST /api/session/login
{"email":"ops@example.com","password":"..."}

POST /api/session/reset_password
{"token":"<one-time token>","user-id":{"raw":"42"}}

POST /api/session/password
{"token":"<one-time token>","password":"..."}

POST /api/datasource/test                      (administrator session)
{"host":"reporting.internal","port":8080,"path":"/health"}
TXT;
?>
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>gateway_dashboard</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="/static/app.css">
</head>
<body>
<header>
    <h1>gateway_dashboard</h1>
    <p class="tagline">operator console &middot; access gateway</p>
</header>

<main>
    <section class="panel">
        <h2>Console</h2>
        <p class="muted">
            The dashboard service is not published directly. Requests reach it
            through this gateway only, and every <code>/api/</code> call has to
            carry a valid gateway signature.
        </p>
        <button id="probe">Probe console API</button>
        <pre id="probe-output" class="output"></pre>
    </section>

    <section class="panel">
        <h2>Console API</h2>
        <table class="routes">
            <thead>
            <tr><th>Method</th><th>Path</th><th>Purpose</th></tr>
            </thead>
            <tbody>
            <?php foreach ($consoleRoutes as $route): ?>
                <tr>
                    <td><code><?= htmlspecialchars($route[0], ENT_QUOTES) ?></code></td>
                    <td><code><?= htmlspecialchars($route[1], ENT_QUOTES) ?></code></td>
                    <td class="muted"><?= htmlspecialchars($route[2], ENT_QUOTES) ?></td>
                </tr>
            <?php endforeach; ?>
            </tbody>
        </table>
    </section>

    <section class="panel">
        <h2>Request bodies</h2>
        <pre class="output"><?= htmlspecialchars($consoleExamples, ENT_QUOTES) ?></pre>
    </section>

    <section class="panel">
        <h2>Notes</h2>
        <ul class="muted">
            <li>Gateway signature required for every <code>/api/</code> call.</li>
            <li>Deployment artefacts are published next to this page.</li>
            <li>Sessions travel in the <code>X-Metabase-Session</code> header.</li>
        </ul>
    </section>
</main>

<script src="/static/app.js"></script>
</body>
</html>
