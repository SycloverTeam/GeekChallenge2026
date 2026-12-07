(function () {
    'use strict';

    var probe = document.getElementById('probe');
    if (!probe) {
        return;
    }

    // The shell leans on the gateway for every console call. Without a
    // signature the gateway answers 403 before the request is ever routed.
    probe.addEventListener('click', function () {
        var output = document.getElementById('probe-output');
        output.textContent = 'probing...';

        fetch('/api/session/login', {
            method: 'POST',
            credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json' },
            body: '{}'
        }).then(function (response) {
            return response.text().then(function (text) {
                output.textContent = 'HTTP ' + response.status + '\n' + text.slice(0, 2000);
            });
        }).catch(function (error) {
            output.textContent = 'request failed: ' + error;
        });
    });
})();
